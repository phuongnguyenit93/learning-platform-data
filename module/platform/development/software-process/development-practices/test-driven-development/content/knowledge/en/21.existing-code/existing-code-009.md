# Keeping Changes Small Instead of Rewriting Everything for Testability

When working with legacy code, one of the biggest obstacles to Test-Driven Development (TDD) is that the system was not designed for easy testing. A class may read data, perform calculations, and call external APIs all at once; dependencies may be instantiated directly inside methods; business rules may be mixed with SQL or user-interface code. Faced with that situation, a full rewrite can sometimes seem like the fastest way to get a "clean" and testable design.

However, a large rewrite changes many behaviors simultaneously. The team must rediscover rules accumulated over years, handle undocumented edge cases, and maintain compatibility with existing data, integrations, and users. During the transition, the organization may have to maintain two versions and bear cutover risks.

A safer approach is to keep change scope small: understand one specific flow, protect current behavior with appropriate tests, create a small separation point where changes are needed, and improve the design step by step. TDD can start right inside a small corner of an existing system. You do not have to wait for the entire architecture to be rebuilt before writing tests.

## Learning Objectives

After this lesson, you will be able to:

- Explain why rewriting all legacy code usually increases risk and testing scope.
- Choose a small change slice that can be completed and verified independently.
- Use characterization tests to record current behavior before refactoring.
- Distinguish behavior to keep from bugs to fix, avoiding turning bugs into long-term contracts.
- Create seams to swap a hard-to-control dependency without redesigning the entire system.
- Extract a pure rule from I/O and test it with JUnit.
- Use small refactorings, adapters, and constructor overloads to maintain compatibility.
- Determine when to expand a change and when a piece of code should be replaced separately.
- Organize Red–Green–Refactor in steps that can be reviewed and rolled back.

## 1. Why Is a Full Rewrite a Risky Choice?

Legacy code often contains many behaviors that documentation does not fully describe. There may be rules for money rounding, processing order, default values, historical data, access permissions, or how external systems respond. A new design may look simpler yet accidentally change one of those behaviors.

### Risks of a Large Big-Bang Replacement

- **Losing implicit behavior:** a rarely taken branch or legacy data format goes unnoticed during redesign.
- **Hard to isolate failure causes:** when many classes, flows, and data structures change together, failing tests do not pinpoint which edit caused the issue.
- **Overly wide review scope:** reviewers struggle to verify every decision and miss unintended changes.
- **Delayed feedback:** many parts must be finished before a meaningful flow can run.
- **Higher migration cost:** you may need to sync data, maintain two systems, or shift traffic between two versions.
- **Delayed value:** users must wait until the rewrite is complete enough before receiving improvements.

A rewrite can still be a reasonable choice when a component is end-of-life, no longer meets foundational requirements, or costs more to maintain than replace. Even then, that decision should rest on clear boundaries and a migration plan. Being hard to test alone is not sufficient reason to rewrite everything.

### Small Changes Produce Clearer Evidence

A small change typically has:

- One user behavior or one rule needing modification.
- A narrow code area responsible for that behavior.
- One or a few tests expressing the expected outcome.
- An implementation step that can be reviewed independently.
- A way to verify that related flows remain unaffected.

When every step has evidence, the team can continue extending changes while still knowing what has been verified.

## 2. Starting by Understanding the Existing Flow

Before modifying code, trace one behavior from input to final effect. You do not need to read the entire repository at once. Pick one specific flow—such as invoice pricing, order placement, subscription renewal, or data import.

For that flow, investigate:

1. Where do inputs come from and where are they validated?
2. Which business rules determine the outcome?
3. Which components read or write data?
4. Are there network calls, system clock reads, files, or global state involved?
5. What results can users or other systems observe?
6. Which special cases are being handled?

### Mapping a Small Flow

For instance, an invoice issuance flow might pass through:

```mermaid
flowchart LR
    Request[Invoice request]
    Service[LegacyInvoiceService]
    Customer[Customer database]
    Pricing[Tax and discount rules]
    Store[Invoice database]
    Mail[Email provider]
    Result[Invoice response]
    Request --> Service
    Service --> Customer
    Service --> Pricing
    Service --> Store
    Service --> Mail
    Service --> Result
```

The diagram shows the service has many responsibilities and dependencies. Yet you do not need to separate everything in one shot. If the current change only affects total calculation, start in the pricing area. If the change affects sending emails, focus on the email boundary.

### Finding the Right Place to Change

Locate the spot that the new requirement actually affects. Do not opportunistically restructure all surrounding classes if doing so does not help complete the behavior. Refactoring should only expand scope when it makes the current change safer or enables writing tests for the rule being modified.

## 3. Recording Current Behavior with Characterization Tests

A **characterization test** is a test used to record how the system currently operates. It is especially useful when legacy code lacks reliable specifications. Rather than guessing what the system must do, you feed in representative examples, observe current outputs, and record behaviors to preserve.

For example, a shipping fee calculator may have existing undocumented rules:

- Orders meeting the free-shipping threshold.
- Orders in remote regions having a dedicated rate.
- Orders below the threshold using the standard rate.
- Zero inputs or empty item lists handled in a specific manner.

Before changing the function's structure, write tests for these cases.

### Example with JUnit 5

Suppose legacy code looks like this:

```java
import java.math.BigDecimal;

public class LegacyShippingCalculator {
    public BigDecimal fee(BigDecimal orderTotal, String region) {
        if (orderTotal.compareTo(new BigDecimal("1000000")) >= 0) {
            return BigDecimal.ZERO;
        }
        if ("REMOTE".equals(region)) {
            return new BigDecimal("50000");
        }
        return new BigDecimal("25000");
    }
}
```

You can record current behavior:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class LegacyShippingCalculatorTest {
    private final LegacyShippingCalculator calculator =
            new LegacyShippingCalculator();

    @Test
    void waivesFeeAtTheFreeShippingThreshold() {
        assertEquals(
                new BigDecimal("0"),
                calculator.fee(new BigDecimal("1000000"), "STANDARD"));
    }

    @Test
    void chargesRemoteRegionRateBelowTheThreshold() {
        assertEquals(
                new BigDecimal("50000"),
                calculator.fee(new BigDecimal("999999"), "REMOTE"));
    }

    @Test
    void chargesStandardRateBelowTheThreshold() {
        assertEquals(
                new BigDecimal("25000"),
                calculator.fee(new BigDecimal("999999"), "STANDARD"));
    }
}
```

These tests capture existing branches. Afterward, if you extract functions, rename variables, or move rules to another class, the tests still confirm outputs did not change.

### Characterization Tests Do Not Mean Freezing Every Bug

It is important to distinguish:

- **Compatibility behavior:** users or other systems rely on that outcome.
- **Unwanted behavior:** a confirmed bug that needs fixing.
- **Unclear behavior:** unknown whether it is a rule or a bug; ask the product owner or gather evidence before deciding.

If you discover a bug, do not write a characterization test asserting the bug is the right result forever. Instead, write a test expressing the desired outcome and let it fail before fixing. You can keep tests for adjacent behaviors that must be preserved.

For instance, if the free-shipping threshold is supposed to be "greater than 1,000,000" instead of "greater than or equal to," confirm the rule with the business owner and then write a test for the right boundary. Never let current output automatically become the specification.

## 4. Finding a Seam Instead of Restructuring the Whole System

A **seam** is a point in a program where you can alter behavior without editing the rest of the codebase. In legacy code, a seam might be an overridable method, an interface, an injected parameter, an adapter, or a module boundary.

Seams allow tests to replace hard-to-control dependencies with fakes or stubs. You only need to create a seam where tests are currently blocked.

### Example of a Hard-to-Test Static Dependency

Suppose a legacy service calls a static class directly to look up a tax rate:

```java
import java.math.BigDecimal;

public class LegacyInvoiceService {
    public BigDecimal totalFor(BigDecimal subtotal, String region) {
        BigDecimal taxRate = TaxTable.lookup(region);
        return subtotal.add(subtotal.multiply(taxRate));
    }
}
```

`TaxTable.lookup` may read a config file or real database. Tests for `LegacyInvoiceService` then depend on the environment. If the current change only affects total calculation, you do not need to replace the entire service. You can create a small seam around fetching the tax rate.

### Step 1: Define a Small Contract

```java
import java.math.BigDecimal;

@FunctionalInterface
public interface TaxRateProvider {
    BigDecimal rateFor(String region);
}
```

### Step 2: Keep the Old Constructor for Compatibility

```java
import java.math.BigDecimal;

public class LegacyInvoiceService {
    private final TaxRateProvider taxRateProvider;

    public LegacyInvoiceService() {
        this(TaxTable::lookup);
    }

    LegacyInvoiceService(TaxRateProvider taxRateProvider) {
        this.taxRateProvider = taxRateProvider;
    }

    public BigDecimal totalFor(BigDecimal subtotal, String region) {
        BigDecimal taxRate = taxRateProvider.rateFor(region);
        return subtotal.add(subtotal.multiply(taxRate));
    }
}
```

The zero-argument constructor still builds the service the old way. The new constructor provides a seam for tests. If the class is instantiated directly in many places, this change can be introduced gradually without migrating every caller to a dependency injection framework yet.

### Step 3: Test the Rule with a Deterministic Provider

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class LegacyInvoiceServiceTest {
    @Test
    void calculatesTotalUsingProvidedTaxRate() {
        TaxRateProvider provider = region -> new BigDecimal("0.10");
        LegacyInvoiceService service = new LegacyInvoiceService(provider);

        BigDecimal total = service.totalFor(
                new BigDecimal("100.00"), "VN");

        assertEquals(new BigDecimal("110.0000"), total);
    }
}
```

The test controls the tax rate and verifies the calculation. It needs no database, config files, or external services. The default constructor preserves legacy integration behavior for unmigrated call sites.

This seam solves only the tax dependency. If the service also sends emails and saves to a database, there is no need to swap those dependencies in the same change unless they block testing the behavior being modified.

## 5. Separating Pure Rules from I/O Step by Step

An effective way to make legacy code testable is separating pure calculations from input/output (I/O) operations. Pure functions take inputs, return results, and do not read system time, global variables, files, networks, or databases.

### Before Extraction

```java
public BigDecimal invoiceTotal(Invoice invoice) {
    BigDecimal subtotal = invoice.lines().stream()
            .map(line -> line.unitPrice().multiply(BigDecimal.valueOf(line.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);

    BigDecimal taxRate = TaxTable.lookup(invoice.region());
    BigDecimal tax = subtotal.multiply(taxRate);

    LegacyInvoiceDatabase.save(invoice.id(), subtotal, tax);
    return subtotal.add(tax);
}
```

The method calculates amounts, accesses the tax table, and saves data. When testing, these effects are tangled together.

### After Extracting the Calculation

```java
import java.math.BigDecimal;

public final class InvoiceTotals {
    public BigDecimal calculate(BigDecimal subtotal, BigDecimal taxRate) {
        BigDecimal tax = subtotal.multiply(taxRate);
        return subtotal.add(tax);
    }
}
```

Test the rule:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class InvoiceTotalsTest {
    private final InvoiceTotals totals = new InvoiceTotals();

    @Test
    void addsTaxToSubtotal() {
        assertEquals(
                new BigDecimal("110.0000"),
                totals.calculate(
                        new BigDecimal("100.00"),
                        new BigDecimal("0.10")));
    }
}
```

Then the old service simply coordinates the steps:

This is an illustrative method body; `invoiceTotals` is an `InvoiceTotals` instance supplied to the service, and `subtotalOf` is an existing helper that sums line items.

```java
public BigDecimal invoiceTotal(Invoice invoice) {
    BigDecimal subtotal = subtotalOf(invoice.lines());
    BigDecimal taxRate = TaxTable.lookup(invoice.region());
    BigDecimal total = invoiceTotals.calculate(subtotal, taxRate);

    LegacyInvoiceDatabase.save(invoice.id(), subtotal, total.subtract(subtotal));
    return total;
}
```

This is a small refactoring step: the calculation is extracted and has its own tests, while tax lookup and persistence remain unchanged. If the next requirement involves the database, you can introduce a database seam in a separate change.

### Note on Money and Rounding

The example above only illustrates extracting a rule. Real systems must define scale, currency, rounding mode, and when rounding occurs. `BigDecimal.equals` distinguishes scale, so tests must use values with matching scale or compare according to agreed monetary rules. Never accidentally change rounding behavior when extracting a function.

## 6. Using Characterization Tests Before Changing Structure

When a large method is hard to understand, record several key behaviors before moving code. Pick tests representing:

- The most common path.
- Key conditional branches.
- Input boundaries and edge cases.
- Meaningful errors or exceptions.
- Observable effects such as saved data, sent messages, or returned status.

You do not need to test every line before starting refactoring. Prioritize the area about to change and behaviors that could be affected. When tests are missing in a high-risk area, add tests before editing that area.

### Several Forms of Characterization Tests

| Form | What it records |
|---|---|
| Golden master / approval test | Current output of a large flow or complex document |
| Concrete example test | Outcomes for representative inputs |
| Integration test | Interactions with a test database, file, or API |
| Contract test | Contracts relied on by callers or external systems |
| Selective snapshot | Output structure needing compatibility, with unstable parts removed |

Golden masters help when output is too large to describe assertion by assertion, yet diffs must be inspected carefully before updating snapshots. Do not auto-accept a new snapshot without understanding why the output changed.

### Avoiding Tests Too Coupled to Implementation

A good characterization test observes meaningful behavior—such as invoice totals, order status, or data sent to a provider. Avoid locking local variable names, private helper call counts, or internal method ordering if they are not part of the contract. If a test fails merely because you reorganized how functions are split without changing results, that test is obstructing refactoring.

## 7. Implementing a Change in Small Slices

A change slice should be small enough to test, review, and finish in one working cycle. For instance, a requirement to "add a member discount" can be broken down into:

1. Record how invoices are currently calculated.
2. Confirm the discount rule and edge cases with the business.
3. Extract total calculation from invoice saving.
4. Add tests for the new discount policy.
5. Implement the new rule in a small policy.
6. Wire the policy into the existing flow.
7. Run integration tests confirming invoices are saved with the new total.

You do not need to replace the database, email system, controllers, or entire invoice model to add a discount rule.

### Example Extracting a Policy Instead of Rewriting the Service

Minimal domain model used in the example:

```java
record Customer(String id, boolean member) {
    static Customer member(String id) {
        return new Customer(id, true);
    }

    boolean isMember() {
        return member;
    }
}
```

```java
import java.math.BigDecimal;

@FunctionalInterface
public interface DiscountPolicy {
    BigDecimal discountFor(Customer customer, BigDecimal subtotal);
}
```

In the example, `Customer` is an existing domain model providing `isMember()`:

```java
import java.math.BigDecimal;

public final class MemberDiscountPolicy implements DiscountPolicy {
    @Override
    public BigDecimal discountFor(Customer customer, BigDecimal subtotal) {
        if (!customer.isMember()) {
            return BigDecimal.ZERO;
        }
        return subtotal.multiply(new BigDecimal("0.05"));
    }
}
```

The new policy can be tested independently:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class MemberDiscountPolicyTest {
    @Test
    void givesFivePercentDiscountToMembers() {
        DiscountPolicy policy = new MemberDiscountPolicy();
        Customer member = Customer.member("CUS-9");

        BigDecimal discount = policy.discountFor(
                member, new BigDecimal("200.00"));

        assertEquals(new BigDecimal("10.0000"), discount);
    }
}
```

Then the existing service can accept the policy via a new constructor while the old constructor uses a default policy. This is a controllable transition step. You do not need to touch invoice saving or email sending if they are unrelated to the discount policy.

## 8. Using Adapters to Isolate Legacy Dependencies

Many legacy systems call third-party libraries or APIs directly. Rather than letting business rules depend on concrete library types, place a thin adapter at the boundary.

For example, if legacy code calls a static mailer:

```java
LegacyMailer.send(customer.email(), subject, body);
```

You can define a contract:

```java
public interface EmailSender {
    void send(String recipient, String subject, String body);
}
```

The production adapter calls the existing static mailer:

```java
public final class LegacyEmailSender implements EmailSender {
    @Override
    public void send(String recipient, String subject, String body) {
        LegacyMailer.send(recipient, subject, body);
    }
}
```

Tests use a fake:

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingEmailSender implements EmailSender {
    private final List<String> recipients = new ArrayList<>();

    @Override
    public void send(String recipient, String subject, String body) {
        recipients.add(recipient);
    }

    List<String> recipients() {
        return List.copyOf(recipients);
    }
}
```

The service can receive `EmailSender` via its constructor. This creates a substitution point for one dependency without replacing the email library or infrastructure configuration. When needed, the real adapter can be tested separately with integration tests.

### Do Not Create Abstractions Just to Add More Interfaces

An interface is useful when it represents a swappable boundary, helps control a dependency, or describes a contract shared by multiple implementations. If there is only a small pure calculation with no reason to substitute it, adding extra intermediate layers can make code harder to follow.

## 9. Maintaining Compatibility During Transition

In a running system, a class may be instantiated across many modules. Changing a constructor or public signature can force many callers to change at once. You can migrate gradually by:

- Keeping the old constructor and delegating to a new constructor taking dependencies.
- Keeping existing public methods while delegating execution to a new collaborator.
- Creating a compatibility adapter between the old API and the new API.
- Migrating callers one by one to the new interface in small changes.
- Removing the old path only after verifying no callers remain and having a suitable release plan.

### Constructor Overloads for Gradual Migration

```java
import java.time.Clock;

// ReportRepository and Report are existing types in the application.
public class LegacyReportService {
    private final ReportRepository repository;
    private final Clock clock;

    public LegacyReportService() {
        this(new JdbcReportRepository(), Clock.systemUTC());
    }

    LegacyReportService(ReportRepository repository, Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    public Report createReport() {
        return new Report(clock.instant(), repository.loadRows());
    }
}
```

Legacy callers continue using the default constructor. Tests can pass a fake repository and fixed clock. Later, once the system has a composition root or dependency injection, instantiation can be migrated without doing everything in the same PR.

If an old constructor cannot be maintained long-term, locate and migrate callers with a plan, tests, and a clear removal milestone. Do not let two instantiation paths live indefinitely without understanding the difference.

## 10. Using Test Doubles in the Right Places to Keep Scope Small

Test doubles replace external dependencies or collaborators so tests do not need to spin them up for real. In legacy code, they are especially helpful when a component directly accesses databases, networks, time, or filesystems.

| Test double | Use when | Example |
|---|---|---|
| Stub | You need to control responses | Tax provider returns a 10% rate |
| Fake | You need a simple working implementation with state | Repository stores records in memory |
| Mock | You need to verify a contract interaction | Email sender is called only after saving succeeds |
| Spy | You need to observe a real object in special cases | Tracking calls to a legacy adapter |

You do not need to mock every object. Use real domain objects when they are pure and easy to construct. Replace dependencies that have I/O or hard-to-control state. If a test must mock deep into internal structure, that may be a sign you need a clearer seam.

### A Small Fake Repository

Suppose the existing repository contract is:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

interface CustomerRepository {
    Optional<Customer> findById(String id);
    void save(Customer customer);
}

final class InMemoryCustomerRepository implements CustomerRepository {
    private final Map<String, Customer> customers = new HashMap<>();

    @Override
    public Optional<Customer> findById(String id) {
        return Optional.ofNullable(customers.get(id));
    }

    @Override
    public void save(Customer customer) {
        customers.put(customer.id(), customer);
    }
}
```

This fake enables fast service tests. It does not prove real database SQL, transactions, or constraints. The repository adapter still needs separate integration tests at the storage boundary.

## 11. A Red–Green–Refactor Workflow Suited to Legacy Code

In a codebase without tests, the TDD cycle can start with characterization tests and then focus on the part changing.

### Red

- Write a test expressing the behavior to change or rule to protect.
- Run the test and confirm it fails because the behavior is not yet met.
- If the code cannot be invoked due to hardwired dependencies, create a small seam so the test can observe behavior.
- Do not treat setup, environment, or compile errors as a business Red signal.

### Green

- Write the minimal implementation for the new test.
- Keep old APIs working if there is no plan yet to update callers.
- Run the new test and related tests.
- Avoid opportunistically modifying unrelated branches.

### Refactor

- Extract a responsibility, rename, or clarify dependencies.
- Keep observable results identical unless tests describe an intentional business change.
- Rerun tests after every small step.
- If refactoring makes tests harder, revisit seams and boundaries instead of adding more mocks.

```mermaid
flowchart TD
    A[Choose one behavior in legacy code] --> B[Survey flow and dependencies]
    B --> C[Write characterization or behavior test]
    C --> D[Run test and verify signal]
    D --> E{Can test isolate behavior?}
    E -- Not yet --> F[Create a small seam]
    F --> C
    E -- Yes --> G[Implement minimal change]
    G --> H[Run new and related tests]
    H --> I[Refactor in one small step]
    I --> J[Rerun tests]
    J --> K{Is behavior stable?}
    K -- Not yet --> G
    K -- Yes --> L[Review and release slice]
```

The diagram shows that creating a seam is a supporting step to test a specific behavior. It is not an invitation to restructure the entire system before starting.

## 12. Scoping Changes and Controlling Risk

A change can be scoped along these criteria:

| Criterion | Suitable small scope |
|---|---|
| Behavior | One business rule or one branch |
| Data | One record type or one aggregate |
| Integration | One adapter or one provider |
| API | One endpoint or one compatible method |
| Refactoring | One responsibility or one seam |
| Testing | One test group protecting affected behavior |

### When a Change Touches Multiple Layers

A feature may require UI, service, database, and external API edits. You do not have to do everything at once. Pick one valuable vertical slice, protect inputs/outputs, and then implement the next part. If schema changes are needed, use phased backward-compatible migrations so old and new code work together during the transition.

### When a Large Component Must Be Replaced

If a component is too hard to fix, establish a clear boundary and replace inside that boundary. You can deploy the new implementation side by side, compare results on test data, or shift traffic by cohort. Define how to roll back and how to handle data written by each version.

The strangler pattern can help when gradually replacing a large system: new requests are routed to the new component scope by scope, while the old part keeps serving unmigrated flows. However, you must manage the canonical data source, state synchronization, and rollback boundaries. This is a planned replacement strategy, not an excuse to rewrite everything before having tests.

## 13. Reviewing a Small Change in Legacy Code

A good pull request helps reviewers understand:

- Which behavior is being fixed or added?
- Which tests describe that behavior?
- Which characterization tests protect legacy behavior?
- Which seam was created and why was it needed?
- Which parts were refactored and which remained untouched?
- Which tests ran, at unit or integration level?
- Are there any API, schema, or data compatibility changes?
- If deployment fails, how can it be rolled back or feature-toggled off?

Keeping diffs focused helps reviewers evaluate accurately. If a change requires a large refactor to become testable, split the refactor into independently verifiable steps when possible.

### Do Not Hide Behavior Changes Inside Refactorings

Refactoring strictly means changing structure without changing observable behavior. If you both refactor and alter rules, separate tests and clearly state which part is a business change. That way, when a test fails, you know whether you are verifying structure or a new requirement.

## 14. When Might a Rewrite Be Reasonable?

Keeping legacy code is not always right. There are cases where replacing a distinct component is the sensible choice:

- The component depends on an unsupported runtime or platform.
- There are security vulnerabilities or foundational design flaws that cannot be fixed safely with small edits.
- The data model or protocol has changed fundamentally.
- Maintenance cost and modification risk of current code have been measured and exceed replacement cost.
- Clear boundaries, migratable data, and feasible traffic-cutover/rollback plans exist.

Even when a rewrite is chosen, TDD still reduces risk:

1. Document input/output contracts of the old component.
2. Create compatibility tests for behaviors that must remain.
3. Define how data and state will migrate.
4. Write the new implementation in small slices.
5. Compare old and new outputs on representative data when appropriate.
6. Migrate callers or traffic cohorts incrementally.
7. Monitor errors and maintain a rollback plan.
8. Remove the old component only after confirming no dependencies remain.

That way, a rewrite decision is still executed through evidence-backed steps rather than an uncontrolled big-bang replacement.

## 15. Common Mistakes

- **Rewriting because old code is hard to test:** scope grows before having behavioral evidence. Create a small seam where tests are blocked.
- **Refactoring before understanding rules:** editing code by intuition and losing implicit behaviors. Survey the flow and write characterization tests first.
- **Freezing bugs into specifications:** new tests assert wrong outputs simply because the system currently produces them. Distinguish behavior to keep from confirmed bugs.
- **Creating interfaces for every class:** adds complexity without useful boundaries. Only introduce abstractions when swapping or controlling collaborators is needed.
- **Mocking everything:** tests couple to internal details. Use real domain objects and swap dependencies with I/O.
- **Changing public APIs broadly:** forces many callers to change at once. Keep compatibility adapters or constructors during transition.
- **Bundling refactoring with large features:** hard to isolate root causes when tests fail. Separate structural edits from behavioral edits when possible.
- **Running only unit tests:** misses SQL, config, or protocol errors. Add integration tests at affected boundaries.
- **Using golden masters without reviewing diffs:** new snapshots may silently accept regressions. Inspect meaningful differences before updating.
- **Having no rollback plan:** even small edits can impact data or callers. Define recovery steps before changing critical boundaries.

## 16. Checklist for Keeping Changes Small and Testable

Before editing an area of legacy code, verify:

- [ ] A specific behavior or rule has been selected.
- [ ] Input flow, rules, dependencies, and effects have been traced.
- [ ] Current behaviors to keep have been recorded with appropriate tests.
- [ ] Known bugs are distinguished from compatibility behavior to protect.
- [ ] Change scope is small enough to review and verify independently.
- [ ] Seams are created only at dependencies blocking testing.
- [ ] Pure rules are separated from I/O when separation makes tests clearer.
- [ ] Legacy APIs or existing callers maintain compatibility when needed.
- [ ] New tests fail because the desired behavior is not yet met.
- [ ] Implementation changes only what is needed for tests.
- [ ] Refactoring happens step by step with tests rerun after each step.
- [ ] Integration tests are added for affected storage or communication boundaries.
- [ ] Diff and PR description clearly explain behavior, tests, and migration risks.
- [ ] There is a way to roll back or disable the change if deployment runs into issues.

Keeping change scope small helps the team see clearly what is changing and gather evidence for each step. In legacy code, start with one specific behavior, record what must be preserved, create just enough seams to test, and improve design slice by slice. TDD then becomes a way of working right inside the existing system: reducing risk, maintaining compatibility, and paving the way to replace what genuinely needs replacing once understanding and clear plans are in place.
