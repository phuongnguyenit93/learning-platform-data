# Using JUnit Parameterized Tests to Cover Valid Combinations

Bridge separates the **Abstraction** from the **Implementor** so both dimensions of variation can evolve independently. In Java, the Abstraction typically holds a reference to the Implementor interface via composition, while the client chooses the ConcreteImplementor at instantiation time. Because multiple variants on both sides can be combined, testing individual classes in isolation is not enough: you must verify that **supported abstraction–implementation pairs** work properly when combined.

JUnit Jupiter provides `@ParameterizedTest` and `@MethodSource` to run the same test across multiple parameter sets. You can explicitly define the matrix of valid combinations, construct fresh objects for each row, and verify Bridge's delegation behavior. This reduces duplicate test code and lets maintainers see immediately which combinations have been verified.

## 1. Define the Compatibility Matrix Before Writing Tests

Suppose the system has two report types:

- `PublicReport`: public report, which can be stored on a standard backend.
- `ConfidentialReport`: confidential report, requiring a backend capable of encryption at rest.

The system has two storage options:

- `LocalReportStore`: local storage, guaranteeing only write capability.
- `SecureReportStore`: secure storage, guaranteeing both write capability and encryption at rest.

We have the two dimensions of Bridge: report type as the Abstraction dimension and storage backend as the Implementor dimension. However, not every pair is permitted:

| Report Type | `LocalReportStore` | `SecureReportStore` |
|---|---|---|
| `PublicReport` | Valid | Valid |
| `ConfidentialReport` | Invalid: lacks encryption at rest | Valid |

Thus there are three valid combinations and one invalid combination. Tests should reflect this rule directly: positive parameterized tests for the three valid pairs; rejection tests for the remaining pair. Do not blindly generate the full Cartesian product and assume every pair works.

As Bridge evolves, the compatibility matrix is part of the design contract. It scopes testing without hiding the business or technical constraints of individual backends.

## 2. Sample Java Code: Independently Testable Abstraction and Implementor

The example below focuses on the Bridge relationship. Both ConcreteImplementors use a `Consumer<String>` to record output so tests can observe save operations without needing a filesystem or external service. The `LOCAL|` and `SECURE|` prefixes merely distinguish execution paths in the example; **the `SECURE|` prefix is not an encryption mechanism**.

```java
import java.util.Objects;
import java.util.Set;
import java.util.function.Consumer;

enum StoreCapability {
    WRITE,
    ENCRYPTION_AT_REST
}

interface ReportStore {
    Set<StoreCapability> capabilities();
    void save(String content);
}

final class LocalReportStore implements ReportStore {
    private final Consumer<String> output;

    LocalReportStore(Consumer<String> output) {
        this.output = Objects.requireNonNull(output, "output");
    }

    @Override
    public Set<StoreCapability> capabilities() {
        return Set.of(StoreCapability.WRITE);
    }

    @Override
    public void save(String content) {
        output.accept("LOCAL|" + content);
    }
}

final class SecureReportStore implements ReportStore {
    private final Consumer<String> output;

    SecureReportStore(Consumer<String> output) {
        this.output = Objects.requireNonNull(output, "output");
    }

    @Override
    public Set<StoreCapability> capabilities() {
        return Set.of(
                StoreCapability.WRITE,
                StoreCapability.ENCRYPTION_AT_REST);
    }

    @Override
    public void save(String content) {
        output.accept("SECURE|" + content);
    }
}

abstract class Report {
    private final ReportStore store;

    protected Report(ReportStore store, boolean requiresEncryption) {
        this.store = Objects.requireNonNull(store, "store");
        if (!store.capabilities().contains(StoreCapability.WRITE)) {
            throw new IllegalArgumentException("Store must support writing");
        }
        if (requiresEncryption && !store.capabilities().contains(
                StoreCapability.ENCRYPTION_AT_REST)) {
            throw new IllegalArgumentException(
                    "Store must support encryption at rest");
        }
    }

    protected abstract String format(String content);

    public final void publish(String content) {
        Objects.requireNonNull(content, "content");
        store.save(format(content));
    }
}

final class PublicReport extends Report {
    PublicReport(ReportStore store) {
        super(store, false);
    }

    @Override
    protected String format(String content) {
        return "[PUBLIC] " + content;
    }
}

final class ConfidentialReport extends Report {
    ConfidentialReport(ReportStore store) {
        super(store, true);
    }

    @Override
    protected String format(String content) {
        return "[CONFIDENTIAL] " + content;
    }
}
```

`Report` is the Abstraction: it validates required capabilities, formats content via subclasses, and calls `store.save()`. `PublicReport` and `ConfidentialReport` are RefinedAbstractions. `ReportStore` is the Implementor; the two backends implement this contract. Constructor injection keeps the Abstraction independent of concrete backend names or types.

In a real application, `SecureReportStore` must genuinely perform encryption, key management, and storage access controls. The simulated code here serves only to test pairing logic and delegation. **Matrix testing does not replace integration tests for backend security.**

## 3. Using `@MethodSource` for Valid Combinations

We want to run the same check three times, corresponding to the three valid cells in the table. `@MethodSource` lets us supply a `Stream<Arguments>` containing the report kind, backend kind, and expected output.

The example below is a JUnit Jupiter test class. Place it in the same package as the example classes, for instance in `BridgeCombinationTest.java`. The project needs JUnit Jupiter and the parameterization module `junit-jupiter-params` on the test classpath.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.EnumSource;
import org.junit.jupiter.params.provider.MethodSource;

class BridgeCombinationTest {
    enum ReportKind { PUBLIC, CONFIDENTIAL }
    enum StoreKind { LOCAL, SECURE }

    private static ReportStore newStore(
            StoreKind kind, Consumer<String> output) {
        switch (kind) {
            case LOCAL:
                return new LocalReportStore(output);
            case SECURE:
                return new SecureReportStore(output);
            default:
                throw new AssertionError("Unexpected store: " + kind);
        }
    }

    private static Report newReport(ReportKind kind, ReportStore store) {
        switch (kind) {
            case PUBLIC:
                return new PublicReport(store);
            case CONFIDENTIAL:
                return new ConfidentialReport(store);
            default:
                throw new AssertionError("Unexpected report: " + kind);
        }
    }

    private static Stream<Arguments> validPairs() {
        return Stream.of(
            Arguments.of(ReportKind.PUBLIC, StoreKind.LOCAL,
                    "LOCAL|[PUBLIC] Total revenue"),
            Arguments.of(ReportKind.PUBLIC, StoreKind.SECURE,
                    "SECURE|[PUBLIC] Total revenue"),
            Arguments.of(ReportKind.CONFIDENTIAL, StoreKind.SECURE,
                    "SECURE|[CONFIDENTIAL] Total revenue")
        );
    }

    @ParameterizedTest(name = "{index}: {0} + {1}")
    @MethodSource("validPairs")
    void publishesWithEverySupportedPair(
            ReportKind reportKind,
            StoreKind storeKind,
            String expectedOutput) {

        List<String> actualOutput = new ArrayList<>();
        ReportStore store = newStore(storeKind, actualOutput::add);
        Report report = newReport(reportKind, store);

        report.publish("Total revenue");

        assertEquals(List.of(expectedOutput), actualOutput);
    }

    private static Stream<Arguments> invalidPairs() {
        return Stream.of(
            Arguments.of(ReportKind.CONFIDENTIAL, StoreKind.LOCAL)
        );
    }

    @ParameterizedTest(name = "reject: {0} + {1}")
    @MethodSource("invalidPairs")
    void rejectsUnsupportedPairsBeforePublishing(
            ReportKind reportKind, StoreKind storeKind) {

        List<String> actualOutput = new ArrayList<>();
        ReportStore store = newStore(storeKind, actualOutput::add);

        assertThrows(IllegalArgumentException.class,
                () -> newReport(reportKind, store));
        assertTrue(actualOutput.isEmpty());
    }

    @ParameterizedTest(name = "store contract: {0}")
    @EnumSource(StoreKind.class)
    void everyStoreSupportsBasicWrite(StoreKind storeKind) {
        List<String> actualOutput = new ArrayList<>();
        ReportStore store = newStore(storeKind, actualOutput::add);

        assertTrue(store.capabilities().contains(StoreCapability.WRITE));
        store.save("probe");

        assertEquals(1, actualOutput.size());
        assertTrue(actualOutput.get(0).endsWith("|probe"));
    }
}
```

The three test methods have distinct roles:

1. `publishesWithEverySupportedPair()` runs three times. Each run constructs a fresh `ReportStore` and `Report`, calls `publish()`, and compares the exact content sent to the backend.
2. `rejectsUnsupportedPairsBeforePublishing()` runs on forbidden pairs. It verifies the system rejects the pairing at construction time before writing any data.
3. `everyStoreSupportsBasicWrite()` runs once per `StoreKind` value. This is a basic contract test on the Implementor side, separate from the Bridge matrix.

JUnit pulls each parameter set from `validPairs()` to invoke the test method. The `name = "{index}: {0} + {1}"` attribute makes test reports clearly display which pair ran. When a pair fails, you can immediately see whether the failure is in `PUBLIC + LOCAL`, `PUBLIC + SECURE`, or `CONFIDENTIAL + SECURE`.

## 4. Why Put Test Data in `@MethodSource`?

For two simple string or numeric parameters, `@CsvSource` may suffice. However, Bridge tests often require enums, factories, configurations, expected outcomes, and invalid pairs. `@MethodSource` fits well because each combination can be expressed as `Arguments` without forcing everything into CSV strings.

In this example, `ReportKind` and `StoreKind` are enums dedicated to the test suite. The helper methods `newReport()` and `newStore()` perform wiring at the test composition root. They are not part of the Abstraction. This keeps `Report` coupled only to the `ReportStore` interface.

Do not pass prebuilt `Report` instances from `validPairs()` if those instances hold shared state. When JUnit runs multiple parameter sets—especially with parallel execution enabled—tests need isolated data. Constructing fresh objects inside each test invocation, as shown above, prevents output or state from one combination from leaking into another.

### How to Choose Expected Data

Each row in `validPairs()` carries enough information to verify the expected outcome. Avoid checking only `assertDoesNotThrow()` or `assertNotNull()`: those assertions do not prove the Abstraction formatted content properly or delegated properly to the ConcreteImplementor.

The assertion `assertEquals(List.of(expectedOutput), actualOutput)` simultaneously confirms that:

- Only a single save operation was invoked.
- The simulated backend identity matches via the `LOCAL|` or `SECURE|` prefix.
- The RefinedAbstraction produced the right content prefix, `[PUBLIC]` or `[CONFIDENTIAL]`.
- The original content was preserved and passed through to the Implementor.

In a real system, assert contract-meaningful results: document names, stored payloads, transaction statuses, or result metadata, depending on the Bridge under test. Avoid forcing abstraction-level tests to depend on the internal details of a particular SDK.

## 5. Testing Invalid Pairs Is Part of Coverage

A common mistake is running tests only over the valid matrix while ignoring forbidden pairs. With Bridge, rejection testing matters because composition lets clients pass different implementations into constructors. Without compatibility checks, a `ConfidentialReport` could receive a backend that fails confidential storage policies.

In this example, `Report`'s constructor checks capabilities before saving, so `CONFIDENTIAL + LOCAL` must throw `IllegalArgumentException`. Checking `actualOutput.isEmpty()` confirms no write side effects occurred. For systems accepting per-request parameters, also validate context-dependent rules such as tenant, storage region, or quota right before side-effecting operations.

Do not replace `invalidPairs()` with a static list of class names checked via `instanceof` inside the Abstraction. Compatibility rules should rely on meaningful capabilities or policies. The test list is simply an enumeration of cases to verify, not a source of truth replacing business rules.

## 6. Matrix Tests Alone Are Not Enough to Verify the Full Backend

Parameterized testing on simulated implementations verifies that both dimensions wire together properly and honor the `publish()` contract. It does not prove that `SecureReportStore` actually encrypts data, manages encryption keys properly, or withstands network failures.

Separate the testing layers:

| Testing Level | Purpose | Example |
|---|---|---|
| Abstraction unit tests | Verify formatting rules and delegation through the interface | `PublicReport` sends the right content to a fake store |
| Implementor contract tests | Verify every backend obeys the same contract | Each store saves content once and reports errors consistently |
| Parameterized combination tests | Verify valid pairs work when combined | The three rows in `validPairs()` |
| Negative compatibility tests | Block invalid pairs before side effects | `ConfidentialReport + LocalReportStore` is rejected |
| Backend integration tests | Verify behavior against real libraries and infrastructure | Confidential data is encrypted, persisted, and read back accurately |

Thanks to this separation, when a parameterized test fails, pinpointing what to investigate is straightforward. Formatting bugs typically belong to a RefinedAbstraction; backend invocation bugs belong to a ConcreteImplementor; accepting invalid pairs belongs to capability checks or wiring policies.

## 7. Managing the Matrix When Adding Variants

Suppose you add `ArchiveReport` or `RemoteReportStore`. Define the valid pairs clearly before adding rows to `@MethodSource`:

1. Document the new variant's requirements: which operations or capabilities does it need?
2. Compare those requirements against existing Implementors.
3. Add each valid pair to `validPairs()` with explicit expected outcomes.
4. Add forbidden pairs to `invalidPairs()` and verify fail-fast rejection.
5. Add contract tests for any new ConcreteImplementor, including error cases and resource lifecycles.
6. Re-check the pairs actually used in production configuration or composition roots.

Having `@MethodSource` does not automatically guarantee complete test data. If you forget to add a pair to the parameter source, JUnit cannot detect the missing combination on its own. For large matrices, you can maintain a structured compatibility model shared by configuration and tests, while avoiding having tests mechanically mirror production code output. Expectations must come independently from business specifications.

When all pairs are valid, you can generate the Cartesian product in the parameter source. When only a subset is valid, filter according to published rules or explicitly list supported pairs. Never use `@EnumSource` over a single dimension and assume you have covered two-dimensional combinations.

## 8. Common Mistakes with Bridge Parameterized Testing

| Mistake | Consequence | Fix |
|---|---|---|
| Testing each Abstraction only once | Misses bugs triggered when paired with another backend | Use a parameter source covering each valid pair |
| Taking the Cartesian product of all classes | Runs unsupported pairs | Build the compatibility matrix first |
| Asserting only that no exception is thrown | Fails to catch wrong formatting or wrong delegation | Assert output data and invocation counts |
| Sharing mutable objects across test rows | Cross-test interference or flakiness under parallel runs | Create fresh objects in each test invocation |
| Testing only valid pairs | Misconfigurations can slip into runtime | Add a parameter source for pairs that must be rejected |
| Asserting concrete class names inside the Abstraction | Locks the design to concrete implementations | Verify behavior through interfaces and capabilities |
| Treating mocks/fakes as proof of backend safety | Misses encryption, I/O, or real integration bugs | Add integration/contract tests against real backends |
| Parameter source not updated when adding variants | Actual matrix and test matrix drift apart | Review parameter sources whenever adding an Abstraction or Implementor |

## 9. Test Completion Checklist

- [ ] Both Bridge dimensions of variation and supported pairs are identified.
- [ ] A `@MethodSource` lists valid combinations with independent expectations.
- [ ] Each `@ParameterizedTest` execution creates fresh Abstraction and Implementor instances.
- [ ] Assertions verify actual outcomes and delegation behavior, not just absence of exceptions.
- [ ] Incompatible pairs are tested for rejection before side effects occur.
- [ ] ConcreteImplementors have dedicated contract tests, including failure cases.
- [ ] Critical guarantees such as encryption, transactions, or resources are tested against real implementations.
- [ ] Test data sources are updated whenever a dimension of variation is added or modified.
- [ ] Test reports clearly show which parameter pair failed for fast diagnosis.

JUnit parameterized tests turn the Bridge pairing matrix into readable, extensible test cases. Their value lies in verifying **the exact permitted pairs**, confirming the Abstraction delegates properly through the Implementor, and rejecting unsuitable pairs. Combined with per-backend contract tests and integration tests, you preserve Bridge's substitutability while verifying both technical and business guarantees across the system.
