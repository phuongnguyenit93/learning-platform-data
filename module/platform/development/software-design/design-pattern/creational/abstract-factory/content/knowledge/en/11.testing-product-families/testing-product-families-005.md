# Integration Testing for Product Pairs Requiring Semantic Compatibility

In **Abstract Factory**, each concrete factory creates a **family of products** designed to collaborate. However, the fact that a factory returns objects with the right interfaces does not prove that they **agree on format, units, version, state, or business context**. A pair of products can compile cleanly yet exchange data incorrectly, return wrong results, or fail only after several steps have executed.

Therefore, the **Testing** section of the Abstract Factory topic needs **integration testing for product pairs requiring semantic compatibility**. The goal is to instantiate real products through a concrete factory, let them **interact across a real boundary**, and verify outcomes, intermediate data, and error scenarios against a unified contract.

This lesson uses the example of two `ReceiptWriter` and `ReceiptReader` pairs for the V1/V2 protocol. They write and read receipts via **real files**; tests use JUnit 5 and a temporary directory managed by JUnit. From this example, the same mindset applies to payment adapters, data access layers, UI components, or other product suites.

## 1. Why Is Testing Each Product Individually Not Enough?

Suppose the system has two interfaces:

```java
interface ReceiptWriter {
    void write(Path file, Receipt receipt) throws IOException;
}

interface ReceiptReader {
    Receipt read(Path file) throws IOException;
}
```

If `V1Writer` writes a file and `V1Reader` reads that file back, they must **agree on the format** and **preserve data meaning**. For example, the value `amountMinor = 125075` must be interpreted as **125,075 minor units of the currency**, not an amount that has been scaled up or down.

Independent unit tests can prove that `V1Writer` can invoke `write(...)` and `V1Reader` can invoke `read(...)` with mocked data. Yet when integrated, the two products must also satisfy a shared contract:

| Layer to Verify | Example | How to Catch Issues |
| --- | --- | --- |
| **Type compatibility** | `write(Path, Receipt)` and `read(Path)` have matching signatures | Compiler, interface checks |
| **Format compatibility** | Reader recognizes the version and field order written by Writer | Testing over real files/transmitted data |
| **Semantic compatibility** | ID, minor-unit amount, and currency code retain their exact meaning | Comparing against independent expected values |
| **Error contract** | Reader rejects wrong-version, truncated, or trailing-data files | Negative testing |
| **Per-family compatibility** | Two products created from the same factory actually collaborate | Running the same test suite for **every concrete factory** |

In Abstract Factory, **the factory is the family selection point**, while **integration testing is where we verify that products of that family truly collaborate properly**. Behavior must be tested through the abstract interfaces used by the client, not solely by checking concrete class names.

## 2. Defining the Integration Contract and Product-Pair Matrix

Suppose the system stores receipts with three fields:

- `id`: receipt identifier, which may contain Unicode characters.
- `amountMinor`: **integer amount in minor units** (not floating-point).
- `currency`: three-uppercase-letter currency code, e.g., `VND`.

Both V1 and V2 must recover **these exact three values**. The difference lies in the file layout:

| Attribute | V1 Family | V2 Family |
| --- | --- | --- |
| Magic identifier | Integer `0x52563121` (corresponding to "RV1!" in ASCII bytes) | `0x52563221` ("RV2!") |
| Field order | `id` → `amountMinor` → `currency` | `currency` → `id` → `amountMinor` |
| String encoding in Java example | `DataOutputStream.writeUTF` | `DataOutputStream.writeUTF` |
| Products created by factory | `V1ReceiptWriter` + `V1ReceiptReader` | `V2ReceiptWriter` + `V2ReceiptReader` |
| Wrong-version read contract | Rejects V2 files | Rejects V1 files |

**Encoding note:** `DataOutputStream.writeUTF` uses Java's own **modified UTF-8** with a length prefix, rather than a standard plain UTF-8 text file. In the example, both sides use this exact format. Systems interoperating with other languages need a more explicitly specified data-interchange standard.

From the contract above, build a **compatibility test matrix**:

| Writer ↓ / Reader → | Reader V1 | Reader V2 |
| --- | --- | --- |
| Writer V1 | **Succeeds:** preserves receipt | **Rejects:** wrong version |
| Writer V2 | **Rejects:** wrong version | **Succeeds:** preserves receipt |

This matrix makes sense **because the example's contract intentionally disallows cross-version compatibility**. For a protocol with a backward-compatibility policy, the `Writer V1 → Reader V2` cell might need to **succeed**; in that case, tests must express that backward-compatibility policy. Do not assume "different families must fail" in every system.

```mermaid
flowchart TB
    F[Select ReceiptFactory] --> W[createWriter]
    F --> R[createReader]
    W --> IO[(Real file in temp directory)]
    IO --> R
    R --> A{Compare result with contract}
    A -->|Same family and accurate data| P[PASS]
    A -->|Wrong content or fails to reject wrong version| X[FAIL]
```

## 3. Semantic Invariants Must Be Stated Before Writing Tests

Do not just write `assertNotNull(reader.read(file))` or `assertInstanceOf(...)`. Before testing, you need **observable business assertions**:

1. **Data preservation:** For any valid receipt `r`, reading back a file written by a **same-family** writer must yield a receipt whose `id`, `amountMinor`, and `currency` equal `r`.
2. **Unit preservation:** `amountMinor` is not converted from minor units to major units, rounded, or converted to a floating-point type outside the contract.
3. **Format recognition:** Each reader accepts files of its supported version and rejects data not belonging to that version.
4. **Data completeness:** Missing fields or extra bytes outside the specified layout must raise an error, if the contract requires rejection.
5. **No resource leaks:** Writer and Reader close file streams even when errors occur. Tests use independent temporary files to control state across runs.
6. **Factory substitutability:** The same contract checks can run for both `V1ReceiptFactory` and `V2ReceiptFactory` without changing test logic.

A simple contract check can be expressed as:

```text
For every concrete factory F and valid receipt r:
  F.createWriter().write(file, r)
  actual = F.createReader().read(file)
  actual.id == r.id
  actual.amountMinor == r.amountMinor
  actual.currency == r.currency
```

**Limitation of round-trip tests:** Writer and Reader can suffer from **the exact same symmetric bug** while the test still passes. For instance, if Writer multiplies the amount by 100 and Reader divides by 100, the final result matches the original, yet the file violates the interoperability contract. Therefore, you also need **independent file-structure verification against a published spec** or a **golden fixture** produced by a trusted system/spec.

## 4. Java Example: Real Product Suite for Integration Testing

The code below defines two product families, the interfaces, sample data, and JUnit 5 tests in a single file `ReceiptFamilyIntegrationTest.java`. Keeping helper classes inside the test makes the example **self-contained**; in a real project, implementations belong in production code and tests simply import them.

The products read/write via real `java.nio.file.Files` and `DataInputStream`/`DataOutputStream`, without mocking I/O operations. Consequently, the tests observe the **writer → file → reader flow**, a concrete integration boundary. A test on the local filesystem still does not prove integration with remote servers, cloud storage, databases, or external partners.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

import static org.junit.jupiter.api.Assertions.*;

class ReceiptFamilyIntegrationTest {
    @TempDir
    Path directory;

    static final int V1_MAGIC = 0x52563121;
    static final int V2_MAGIC = 0x52563221;

    // Business data: amount is always in minor units.
    static final class Receipt {
        final String id;
        final long amountMinor;
        final String currency;

        Receipt(String id, long amountMinor, String currency) {
            if (id == null || id.trim().isEmpty()) {
                throw new IllegalArgumentException("Invalid ID");
            }
            if (amountMinor < 0) {
                throw new IllegalArgumentException("Negative amount");
            }
            if (currency == null || !currency.matches("[A-Z]{3}")) {
                throw new IllegalArgumentException("Invalid currency code");
            }
            this.id = id;
            this.amountMinor = amountMinor;
            this.currency = currency;
        }

        @Override
        public boolean equals(Object value) {
            if (this == value) return true;
            if (!(value instanceof Receipt)) return false;
            Receipt other = (Receipt) value;
            return amountMinor == other.amountMinor
                    && id.equals(other.id)
                    && currency.equals(other.currency);
        }

        @Override
        public int hashCode() {
            return Objects.hash(id, amountMinor, currency);
        }
    }

    // Abstract products and Abstract Factory.
    interface ReceiptWriter {
        void write(Path file, Receipt receipt) throws IOException;
    }

    interface ReceiptReader {
        Receipt read(Path file) throws IOException;
    }

    interface ReceiptFactory {
        String family();
        ReceiptWriter createWriter();
        ReceiptReader createReader();
    }

    static final class V1ReceiptFactory implements ReceiptFactory {
        public String family() { return "V1"; }
        public ReceiptWriter createWriter() { return new V1ReceiptWriter(); }
        public ReceiptReader createReader() { return new V1ReceiptReader(); }
    }

    static final class V2ReceiptFactory implements ReceiptFactory {
        public String family() { return "V2"; }
        public ReceiptWriter createWriter() { return new V2ReceiptWriter(); }
        public ReceiptReader createReader() { return new V2ReceiptReader(); }
    }

    static final class V1ReceiptWriter implements ReceiptWriter {
        public void write(Path file, Receipt receipt) throws IOException {
            Objects.requireNonNull(receipt);
            try (DataOutputStream out = new DataOutputStream(
                    new BufferedOutputStream(Files.newOutputStream(
                            file, StandardOpenOption.CREATE_NEW)))) {
                out.writeInt(V1_MAGIC);
                out.writeUTF(receipt.id);
                out.writeLong(receipt.amountMinor);
                out.writeUTF(receipt.currency);
            }
        }
    }

    static final class V2ReceiptWriter implements ReceiptWriter {
        public void write(Path file, Receipt receipt) throws IOException {
            Objects.requireNonNull(receipt);
            try (DataOutputStream out = new DataOutputStream(
                    new BufferedOutputStream(Files.newOutputStream(
                            file, StandardOpenOption.CREATE_NEW)))) {
                out.writeInt(V2_MAGIC);
                out.writeUTF(receipt.currency);
                out.writeUTF(receipt.id);
                out.writeLong(receipt.amountMinor);
            }
        }
    }

    static final class V1ReceiptReader implements ReceiptReader {
        public Receipt read(Path file) throws IOException {
            try (DataInputStream in = new DataInputStream(
                    new BufferedInputStream(Files.newInputStream(file)))) {
                requireVersion(in.readInt(), V1_MAGIC);
                String id = in.readUTF();
                long amountMinor = in.readLong();
                String currency = in.readUTF();
                requireEndOfFile(in);
                return validReceipt(id, amountMinor, currency);
            }
        }
    }

    static final class V2ReceiptReader implements ReceiptReader {
        public Receipt read(Path file) throws IOException {
            try (DataInputStream in = new DataInputStream(
                    new BufferedInputStream(Files.newInputStream(file)))) {
                requireVersion(in.readInt(), V2_MAGIC);
                String currency = in.readUTF();
                String id = in.readUTF();
                long amountMinor = in.readLong();
                requireEndOfFile(in);
                return validReceipt(id, amountMinor, currency);
            }
        }
    }

    static void requireVersion(int actual, int expected) throws IOException {
        if (actual != expected) {
            throw new IOException("Invalid receipt format version");
        }
    }

    static void requireEndOfFile(DataInputStream in) throws IOException {
        if (in.read() != -1) {
            throw new IOException("Trailing data after receipt");
        }
    }

    static Receipt validReceipt(
            String id, long amountMinor, String currency) throws IOException {
        try {
            return new Receipt(id, amountMinor, currency);
        } catch (IllegalArgumentException error) {
            throw new IOException("Invalid receipt data", error);
        }
    }

    static List<ReceiptFactory> allFactories() {
        return Arrays.asList(
                new V1ReceiptFactory(),
                new V2ReceiptFactory());
    }

    // Test 1: writer -> real file -> same-family reader integration.
    @Test
    void allFamiliesPreserveReceiptSemantics() throws IOException {
        List<Receipt> samples = Arrays.asList(
                new Receipt("HD-001", 125075L, "VND"),
                new Receipt("ĐƠN-đặc-biệt", 0L, "VND"),
                new Receipt("PAY-42", 999999999L, "USD"));

        for (ReceiptFactory factory : allFactories()) {
            int index = 0;
            for (Receipt expected : samples) {
                Path file = directory.resolve(
                        factory.family() + "-" + index++ + ".bin");
                factory.createWriter().write(file, expected);

                assertTrue(Files.size(file) > 0, factory.family());
                Receipt actual = factory.createReader().read(file);
                assertEquals(expected.id, actual.id);
                assertEquals(expected.amountMinor, actual.amountMinor);
                assertEquals(expected.currency, actual.currency);
                assertEquals(expected, actual, factory.family());
            }
        }
    }

    // Test 2: independent check of V1 on-disk schema.
    @Test
    void v1WriterFollowsPublishedWireContract() throws IOException {
        Path file = directory.resolve("v1-contract.bin");
        new V1ReceiptFactory().createWriter()
                .write(file, new Receipt("HD-001", 125075L, "VND"));

        try (DataInputStream raw = new DataInputStream(
                Files.newInputStream(file))) {
            assertEquals(V1_MAGIC, raw.readInt());
            assertEquals("HD-001", raw.readUTF());
            assertEquals(125075L, raw.readLong());
            assertEquals("VND", raw.readUTF());
            assertEquals(-1, raw.read());
        }
    }

    // Test 3: independent check of V2 on-disk schema.
    @Test
    void v2WriterFollowsPublishedWireContract() throws IOException {
        Path file = directory.resolve("v2-contract.bin");
        new V2ReceiptFactory().createWriter()
                .write(file, new Receipt("HD-001", 125075L, "VND"));

        try (DataInputStream raw = new DataInputStream(
                Files.newInputStream(file))) {
            assertEquals(V2_MAGIC, raw.readInt());
            assertEquals("VND", raw.readUTF());
            assertEquals("HD-001", raw.readUTF());
            assertEquals(125075L, raw.readLong());
            assertEquals(-1, raw.read());
        }
    }

    // Test 4: must reject cross-version pairing.
    @Test
    void crossFamilyReadersRejectUnsupportedFiles() throws IOException {
        Receipt sample = new Receipt("HD-001", 125075L, "VND");
        ReceiptFactory v1 = new V1ReceiptFactory();
        ReceiptFactory v2 = new V2ReceiptFactory();

        Path v1File = directory.resolve("from-v1.bin");
        v1.createWriter().write(v1File, sample);
        assertThrows(IOException.class,
                () -> v2.createReader().read(v1File));

        Path v2File = directory.resolve("from-v2.bin");
        v2.createWriter().write(v2File, sample);
        assertThrows(IOException.class,
                () -> v1.createReader().read(v2File));
    }

    // Test 5: reject truncated files and files with trailing data.
    @Test
    void damagedWireDataDoesNotBecomeValidReceipt() throws IOException {
        Path truncated = directory.resolve("truncated.bin");
        try (DataOutputStream out = new DataOutputStream(
                Files.newOutputStream(truncated))) {
            out.writeInt(V1_MAGIC); // Missing id, amount, currency.
        }
        assertThrows(IOException.class,
                () -> new V1ReceiptReader().read(truncated));

        Path trailing = directory.resolve("trailing.bin");
        new V1ReceiptWriter().write(
                trailing, new Receipt("HD-001", 125075L, "VND"));
        Files.write(trailing, new byte[] {42}, StandardOpenOption.APPEND);
        assertThrows(IOException.class,
                () -> new V1ReceiptReader().read(trailing));
    }
}
```

Place the file in `src/test/java/` of a Java project configured with **JUnit Jupiter (JUnit 5)**. With Maven and a configured JUnit 5 runner plugin, you can run this test class alone using:

```bash
mvn -Dtest=ReceiptFamilyIntegrationTest test
```

The example uses Java APIs available in Java 8 and later; JUnit Jupiter configuration, build tools, and the JDK version must match your project. There is no need to create sample files manually because `@TempDir` provides a dedicated directory for each test run managed by JUnit's lifecycle.

**Core takeaway of this integration test:** each concrete factory creates **two real products**; the writer writes data to a **real file**, and the reader reads it back; tests verify **business values**, **on-disk schema**, and **rejection of contract-violating data**. Implementing the interfaces alone is not enough to make these tests pass.

## 5. Do Not Skip Checks Based on an Independent Expectation Source

A notable bug when testing writer/reader pairs is when **both products misinterpret the contract in the exact same way**. For example:

```text
Contract: amountMinor = 125075 must be written directly.
Buggy Writer: writes 125075 * 100.
Buggy Reader: reads the data then divides by 100.
Round-trip: still returns 125075, so a test checking only output can PASS.
Actual file: does not conform to the agreed format.
```

Therefore, **Test 2 and Test 3** do not read the file with the reader under test; they use `DataInputStream` to check each field against the published format. This is a form of **independent structural oracle**, reducing the risk that both sides are wrong and "confirm" each other.

When integrating with other systems, you can use:

| Oracle Type | Expectation Source | When to Use? |
| --- | --- | --- |
| **Golden fixture** | Reference file verified from protocol docs or partner side | When a stable byte/JSON/schema spec exists |
| **Field comparison** | Original business data table vs. parsed result | When codes, units, statuses, and identifiers must be checked |
| **Reference implementation** | Independently verified reader/writer | When multiple implementations must interoperate |
| **External contract testing** | Partner sandbox or real service | When the system depends on external APIs, auth, or state |
| **End-to-end invariant** | Verifiable business rule, e.g., total amount never increases on refund | Flows spanning multiple related operations |

The more an oracle depends on **the exact same code** shared by both writer and reader, the higher the risk of "both wrong yet passing." A meaningful test must verify intermediate data and results against a contract agreed upon **outside the two implementations under test**.

## 6. Designing a Reusable Contract Test Suite for All Product Families

Adding a new concrete factory should not mean rewriting every test. The example in section 4 loops over `allFactories()`, obtaining each pair of products via **`ReceiptFactory`** to verify the same contract.

When a project has multiple families, tests can be organized into two layers:

1. **Shared contract suite:** verifies every factory provides the right pair of products, preserves business data, handles valid input, and reports required errors.
2. **Variant-specific tests:** verify format, features, configuration, or errors unique to a specific provider/version.

For example, when adding `V3ReceiptFactory`, add it to the factory provider list and add oracles for the V3 schema. If V3 is required to read V2 as well, update the **compatibility matrix** to show V2 → V3 succeeding, and add that test case.

Some projects use `@ParameterizedTest` or `@TestFactory` in JUnit 5 to produce independent reports per variant. That is a way of structuring tests; **the real value of tests still lies in semantic invariants**, real data, error conditions, and verification oracles.

```mermaid
flowchart LR
    C[Contract suite] --> F1[V1ReceiptFactory]
    C --> F2[V2ReceiptFactory]
    C --> F3[New factory]
    F1 --> R1[Run via real writer and reader]
    F2 --> R2[Run via real writer and reader]
    F3 --> R3[Run via real writer and reader]
    R1 --> O[Compare against business contract]
    R2 --> O
    R3 --> O
```

### When There Is Only One Interface with Multiple Classes

If an application only needs a `ReceiptWriter` and has no other product to coordinate with, Simple Factory or dependency injection may suffice. **Product-pair testing** becomes essential when there are at least two product types where the behavior of one serves as input, state, or a precondition for the other.

## 7. Real-World Integration Scenarios Requiring Additional Testing

For product pairs working with databases, message brokers, REST APIs, or transactions, the contract extends beyond reading data back:

| Product Pair | Semantic Invariants to Verify | Appropriate Integration Boundary |
| --- | --- | --- |
| `ChargeGateway` + `RefundGateway` | Refunds the right transaction, currency, amount, merchant, and status; never exceeds allowed amount | Provider sandbox or integration test environment supporting real state |
| `DataWriter` + `DataReader` | Schema, timezone, encoding, precision, and transaction visibility remain consistent | Real database/driver in test environment |
| `EventPublisher` + `EventConsumer` | Event type, schema version, ordering, idempotency, and correlation ID match | Real broker and serializer/consumer |
| `UiButton` + `UiDialog` | Theme, disabled state, focus, accessibility, and interaction behavior match | Component/integration test in UI environment |
| `RequestSigner` + `RequestVerifier` | Canonicalization rules, algorithm, key ID, timestamp, and signing scope match | Real signing and verification flow with test keys |

For **payment adapters**, for example, merely asserting that `refund(transactionId)` returns success is insufficient. You must use a charge created through the matching product pair, verify currency/amount/account, and reconcile state against the sandbox or reference data source. Conditions such as network failures, timeouts, retries, and duplicate requests must have their own test rules.

For **asynchronous systems**, avoid long `Thread.sleep(...)` calls hoping an event appears. Use synchronization utilities, bounded polling with timeouts, and clear completion conditions. Tests must verify **final state** and business invariants, not just that an API accepted a request.

## 8. Separating Unit, Integration, and End-to-End Tests

| Test Level | What Runs for Real? | What Question Does It Answer? |
| --- | --- | --- |
| Unit test | A single writer, reader, or factory; dependencies may be mocked | Is the local logic of a single product right? |
| **Integration test** | **Two or more real products** working together across file, database, broker, API, or observable boundary | Do the products collaborate properly according to the semantic contract? |
| End-to-end test | Business flow from entry point to key system outputs | Does the entire system meet user requirements? |

The JUnit example in section 4 is an **integration test scoped to local file I/O**. It is not an end-to-end test for a complete receipt-issuing system, nor does it replace testing interactions with real partners.

If you replace both writer and reader with mocks returning scripted results, the test only proves **how the client calls the mocks**, not that the two implementations are actually compatible. You may mock dependencies **unrelated** to the interaction under evaluation, such as telemetry or sending emails, to keep tests focused and reliable.

## 9. Stability, Test Data, and Environment Cleanup

Integration tests easily become *flaky* if they share state, depend on timing, or rely on external resources. Key principles:

- **Isolate data:** use temporary directories, dedicated test schemas/databases, or unique IDs; never share a transaction being modified by another test.
- **Choose representative fixtures:** besides normal data, test Unicode, valid empty values, large monetary amounts, malformed formats, and specified limits. For money, use integer minor units whenever the contract specifies so.
- **Control lifecycles:** use `try-with-resources` to close streams, connections, and sessions; use fixtures/teardown to reclaim resources according to ownership.
- **Avoid order dependencies:** each test sets up its own state without waiting for another test to run first.
- **Explicit timeouts:** for network/async systems, wait with bounded timeouts and diagnostic error messages.
- **Distinguish product bugs from environment failures:** sandbox outages, certificates, DNS, or permission errors should be logged with proper checks; do not ignore every failure as "flaky tests."

In the sample code, `@TempDir` prevents test files from an earlier run from affecting subsequent runs. For real databases or brokers, the equivalent strategy is creating separate schemas/topics, using test containers, and cleaning up afterward. These cleanup operations must be scoped so they never touch production data.

## 10. Common Mistakes When Testing Semantic Compatibility

### Asserting Only That Returned Classes Match the Type

`assertTrue(factory.createReader() instanceof ReceiptReader)` checks only the interface. It does not prove the reader understands files created by the writer from the same factory. You must execute the **collaboration flow** and verify outcomes against the contract.

### Running Only a Round-Trip and Concluding Standard Compliance

Two buggy products can recover internal data yet fail to interoperate with external systems. Add golden fixtures, schema-level oracles, and verification against a reference implementation if available.

### Mocking the Entire Product Pair Under Test

Mocking `ReceiptWriter` and `ReceiptReader` tests client orchestration logic, not format compatibility or real data transfer. In integration tests, keep **the products in the pair under evaluation as real implementations**.

### Assuming Every Cross-Family Pair Must Fail

Some protocols require backward compatibility; pairs from different versions may still be valid. Define the compatibility policy first, then build the expected PASS/REJECT matrix. Do not hardcode conclusions based on class names.

### Skipping Failure Cases

A product pair might work on valid input yet silently ignore trailing data, misdecode characters, or return objects missing fields. Negative-path tests must follow explicit requirements and verify error types useful for diagnostics.

### Relying on Shared Infrastructure Without Managing State

Leftover data from previous runs, system clocks, retries, or external environments can yield erratic results. Scope tests independently, clean up thoroughly, and use deterministic wait conditions.

## 11. Applied Exercise: Charge and Refund Pair

An e-commerce platform supports two providers: **Provider A** and **Provider B**. Each concrete `PaymentFactory` creates:

- `ChargeGateway`: creates a charge transaction.
- `RefundGateway`: refunds a previously captured charge.

Both interfaces take a `String` transaction ID and a `long` amount, yet transactions from A **must not** be refunded through B. Amounts in the contract are in **minor units**, and every transaction is tied to a **merchant account** and an **environment**.

Design an integration test suite covering these scenarios:

1. Use the same factory to charge and then issue a partial refund; verify the transaction, remaining amount, currency, and merchant account.
2. Attempt using A's `ChargeGateway` with B's `RefundGateway`; verify rejection according to business policy.
3. Attempt refunding twice with the same request ID; verify the provider's **idempotency rule** (if supported) rather than assuming a behavior.
4. Simulate timeout/ambiguous responses; test status-query mechanisms and prevention of accidental duplicate refunds.
5. Reconcile amounts against a **trusted source of truth** from the sandbox, rather than relying solely on two adapters that might both use wrong units.

**Solution guide:** create test transactions through A's or B's `PaymentFactory`, let real gateways interact in a sandbox where state can be inspected, record ID/amount/currency/merchant, reconcile after each operation, and clean up data per sandbox policy. Reuse a shared contract suite for both concrete factories; add dedicated tests for provider-specific rules. This approach tests **collaborative behavior**, not just type substitutability.

## 12. Checklist Before Finishing Integration Tests

1. Have you identified the **product pair or group that must collaborate** and the **family scope** chosen?
2. Have you clearly documented the promised **data units, format, version, state, context, and error contract**?
3. Do tests create **real products via the concrete factory**, rather than verifying only mocks or class names?
4. Do tests cross the **real integration boundary** of the task (file, database, broker, API, UI)?
5. Are both **final business outcomes** and **intermediate data** verified with an independent oracle?
6. Do tests cover wrong-family pairings, corrupted data, invalid states, and timeouts/retries **per supported policy**?
7. Does a single **contract suite** apply to every factory alongside dedicated tests when variants require them?
8. Are fixtures isolated, resources managed, and cleanup handled so tests repeat reliably?

## Summary

In Abstract Factory, products of the **same type** may not share the **same semantics**. Integration tests must have real products created by a factory **exchange data or state across a real boundary**, then compare results against both the business and format contracts.

A solid test suite combines **successful round-trips or collaboration flows**, **independent oracles** to catch two-sided symmetric bugs, a **compatibility matrix** for same/cross-family pairs, and **failure-case tests**. Keeping these tests as a shared contract across every concrete factory makes adding new product families safer: clients can swap factories with empirical evidence that products in the new family collaborate properly.
