# Wiring the Same Business Logic with Two Infrastructure Adapters in Plain Java

## 1. Practice Goals and Expected Outcomes

**Dependency Injection (DI)** separates the class that uses a dependency from creating and wiring that dependency. Under **Inversion of Control (IoC)**, the authority to choose which implementation to use is moved outside the business class, usually centralized in the **composition root**. This practice exercise applies those concepts in plain Java, without Spring or a DI container.

We will build a simple checkout feature: given an order ID and merchandise subtotal, the system determines the shipping fee, calculates the total amount, creates a receipt, and saves the receipt.

**The exact same `CheckoutService` must work with two infrastructure adapters:**

1. **`InMemoryOrderStore`:** stores receipts in memory, suitable for demonstration and fast testing.
2. **`CsvFileOrderStore`:** saves receipts into a UTF-8 CSV file; requires managing file opening, writing, reading back, and closing.

Both implement the `OrderStore` contract. `CheckoutService` does not know whether it is saving to an `ArrayList` or a file.

After this lesson, you should be able to:

- Draw the object graph and distinguish **business core**, **port**, **adapter**, and **composition root**.
- Write constructor injection for required dependencies while validating configuration and data.
- Wire **one piece of business logic with two infrastructure implementations** without adapter-branching logic inside the service.
- Identify where resources are created, where references are held, and where resources are closed.
- Write unit/contract/integration tests in plain Java for both adapters.
- Recognize the limitations of the demo before moving to a database, a multi-request server, or a DI container.

**Scope:** Java 11 or later, sequential execution, no external libraries beyond the JDK. This is an exercise in DI and wiring, not a production payment processing system.

## 2. Business Problem and Acceptance Criteria

Given an order with two input values:

- `orderId`: a string of uppercase letters, digits, and hyphens, e.g. `ORDER-001`.
- `subtotalVnd`: merchandise amount in VND, which must be greater than 0.

Fee policy:

- When `subtotalVnd >= 200_000`: **free shipping**.
- When `subtotalVnd < 200_000`: shipping fee is **20,000 VND**.
- Total payment = subtotal + shipping fee, using `Math.addExact` to detect `long` overflow.
- When creating a receipt, obtain the timestamp from an externally supplied `Clock` rather than calling `Instant.now()` directly inside business logic.
- Only after inputs and computed results are valid, call `OrderStore.save(receipt)`.
- `checkout(...)` returns the receipt that was successfully saved according to the adapter's contract.

Business code **must not**:

- Call `new CsvFileOrderStore(...)` inside `CheckoutService`.
- Select the adapter using `if (mode.equals("file"))` inside the service.
- Read environment variables or file paths inside the `checkout` method.
- Close a shared repository itself after processing a single order.
- Depend on any DI framework API.

### Expected Results

For two orders:

| Order ID | Subtotal | Shipping Fee | Total |
| --- | ---: | ---: | ---: |
| `ORDER-001` | 150,000 VND | 20,000 VND | 170,000 VND |
| `ORDER-002` | 250,000 VND | 0 VND | 250,000 VND |

When run with either the **in-memory adapter** or the **file adapter**, the business results must be identical. The only difference is **how the data is stored and how long the data persists**.

## 3. Object Graph Design: One Port, Two Swappable Adapters

We define `OrderStore` as an **outbound port** of the business layer. Both adapters implement the same port, so the consumer does not need to know storage details.

~~~mermaid
flowchart TB
    Root["Composition root: main()"]
    Service["CheckoutService"]
    Clock["Clock"]
    Store["OrderStore (port)"]
    Memory["InMemoryOrderStore"]
    File["CsvFileOrderStore"]

    Root -->|"creates and injects"| Service
    Root -->|"supplies time"| Clock
    Root -->|"selects one adapter"| Memory
    Root -->|"or selects one adapter"| File
    Service -->|"constructor injection"| Store
    Service --> Clock
    Memory -.->|"implements"| Store
    File -.->|"implements"| Store
~~~

Roles:

| Role | Component | Responsibility |
| --- | --- | --- |
| Business core | `CheckoutService` | Validates input, applies fee policy, creates receipt |
| Business result | `OrderReceipt` | Represents a valid receipt, immutable after creation |
| Port | `OrderStore` | Defines `save` and `findAll` required by core/application |
| Adapter A | `InMemoryOrderStore` | Stores a list of receipts in memory |
| Adapter B | `CsvFileOrderStore` | Converts receipts to CSV lines and reads them back |
| Composition root | `AdapterPracticeDemo.main` | Chooses the adapter based on run mode and manages lifecycle |
| Time seam | `Clock` | Supplies timestamps; tests can use a fixed clock |

**Source code dependency direction:** `CheckoutService` depends on `OrderStore`; it does not import or directly instantiate either adapter. `main` knows the adapters to decide how to wire them. This is the key point of DI.

### The graph has two wiring configurations, not two sets of business rules

~~~mermaid
flowchart LR
    A["Run mode=memory"] --> M["InMemoryOrderStore"]
    B["Run mode=file"] --> F["CsvFileOrderStore"]
    M --> Port["OrderStore"]
    F --> Port
    Port --> Core["Same CheckoutService"]
    Core --> Result["Same fee rules and receipts"]
~~~

Two adapters **must not be created just to change the fee calculation algorithm**: they change the **storage mechanism**, while the calculation still belongs to the use case.

## 4. Minimal Source Code Structure

So learners can copy and run it immediately, the example uses two Java files in the same directory:

~~~text
adapter-practice/
├── AdapterPracticeDemo.java
└── AdapterPracticeDemoTest.java
~~~

`AdapterPracticeDemo.java` uses small nested classes to avoid package/build-tool configuration. In a real project, you can separate them into files following a structure such as:

~~~text
application/
    CheckoutService.java
domain/
    OrderReceipt.java
ports/
    OrderStore.java
adapters/
    InMemoryOrderStore.java
    CsvFileOrderStore.java
bootstrap/
    Main.java
~~~

The directory structure above is **only a suggestion**, not a prerequisite for DI. Clear responsibility boundaries matter more than the number of folders.

## 5. Complete Java Example: Same `CheckoutService`, Two Adapters

Save all of the following into **`AdapterPracticeDemo.java`**. The program compiles with JDK 11 or later.

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class AdapterPracticeDemo {

    // Port needed by business logic: no filenames or JDBC classes here.
    public interface OrderStore {
        void save(OrderReceipt receipt);
        List<OrderReceipt> findAll();
    }

    // Port exception: file adapter can translate IOException into this error.
    public static final class StorageException extends RuntimeException {
        public StorageException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    // Value object: does not depend on file, DB, HTTP, or DI container.
    public static final class OrderReceipt {
        private final String orderId;
        private final long subtotalVnd;
        private final long shippingFeeVnd;
        private final long totalVnd;
        private final Instant createdAt;

        public OrderReceipt(
                String orderId,
                long subtotalVnd,
                long shippingFeeVnd,
                long totalVnd,
                Instant createdAt) {
            if (orderId == null || !orderId.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("Invalid orderId");
            }
            if (subtotalVnd <= 0 || shippingFeeVnd < 0) {
                throw new IllegalArgumentException("Invalid amounts");
            }
            if (totalVnd != Math.addExact(subtotalVnd, shippingFeeVnd)) {
                throw new IllegalArgumentException("Total amount mismatch");
            }

            this.orderId = orderId;
            this.subtotalVnd = subtotalVnd;
            this.shippingFeeVnd = shippingFeeVnd;
            this.totalVnd = totalVnd;
            this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
        }

        public String orderId() {
            return orderId;
        }

        public long subtotalVnd() {
            return subtotalVnd;
        }

        public long shippingFeeVnd() {
            return shippingFeeVnd;
        }

        public long totalVnd() {
            return totalVnd;
        }

        public Instant createdAt() {
            return createdAt;
        }
    }

    // Same business logic for both adapters.
    public static final class CheckoutService {
        private final OrderStore store;
        private final Clock clock;
        private final long freeShippingFromVnd;
        private final long standardShippingFeeVnd;

        public CheckoutService(
                OrderStore store,
                Clock clock,
                long freeShippingFromVnd,
                long standardShippingFeeVnd) {
            this.store = Objects.requireNonNull(store, "store");
            this.clock = Objects.requireNonNull(clock, "clock");

            if (freeShippingFromVnd <= 0 || standardShippingFeeVnd < 0) {
                throw new IllegalArgumentException(
                        "Invalid shipping configuration");
            }
            this.freeShippingFromVnd = freeShippingFromVnd;
            this.standardShippingFeeVnd = standardShippingFeeVnd;
        }

        public OrderReceipt checkout(String orderId, long subtotalVnd) {
            if (orderId == null || !orderId.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("Invalid orderId");
            }
            if (subtotalVnd <= 0) {
                throw new IllegalArgumentException(
                        "subtotalVnd must be positive");
            }

            long shippingFeeVnd = subtotalVnd >= freeShippingFromVnd
                    ? 0 : standardShippingFeeVnd;
            long totalVnd = Math.addExact(subtotalVnd, shippingFeeVnd);

            OrderReceipt receipt = new OrderReceipt(
                    orderId, subtotalVnd, shippingFeeVnd,
                    totalVnd, clock.instant());

            // Does not know whether data goes to ArrayList or CSV.
            store.save(receipt);
            return receipt;
        }
    }

    // Adapter A: data lives for the lifetime of the instance.
    public static final class InMemoryOrderStore implements OrderStore {
        private final List<OrderReceipt> receipts = new ArrayList<>();

        @Override
        public void save(OrderReceipt receipt) {
            receipts.add(Objects.requireNonNull(receipt, "receipt"));
        }

        @Override
        public List<OrderReceipt> findAll() {
            return List.copyOf(receipts);
        }
    }

    // Adapter B: appends to a UTF-8 file, keeping one writer open for app lifetime.
    public static final class CsvFileOrderStore
            implements OrderStore, AutoCloseable {
        private final Path file;
        private final BufferedWriter writer;
        private boolean closed;

        public CsvFileOrderStore(Path file) throws IOException {
            this.file = Objects.requireNonNull(file, "file");
            this.writer = Files.newBufferedWriter(
                    file,
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND);
        }

        @Override
        public void save(OrderReceipt receipt) {
            ensureOpen();
            Objects.requireNonNull(receipt, "receipt");

            // orderId only contains A-Z, 0-9, and '-', so there are no commas.
            String line = receipt.orderId() + ","
                    + receipt.subtotalVnd() + ","
                    + receipt.shippingFeeVnd() + ","
                    + receipt.totalVnd() + ","
                    + receipt.createdAt();

            try {
                writer.write(line);
                writer.newLine();
                writer.flush();
            } catch (IOException failure) {
                throw new StorageException(
                        "Unable to write receipt to CSV", failure);
            }
        }

        @Override
        public List<OrderReceipt> findAll() {
            ensureOpen();
            List<OrderReceipt> result = new ArrayList<>();

            try {
                for (String line : Files.readAllLines(
                        file, StandardCharsets.UTF_8)) {
                    try {
                        String[] parts = line.split(",", -1);
                        if (parts.length != 5) {
                            throw new IllegalArgumentException(
                                    "Invalid CSV column count");
                        }

                        result.add(new OrderReceipt(
                                parts[0],
                                Long.parseLong(parts[1]),
                                Long.parseLong(parts[2]),
                                Long.parseLong(parts[3]),
                                Instant.parse(parts[4])));
                    } catch (RuntimeException invalidRow) {
                        throw new StorageException(
                                "Invalid CSV data", invalidRow);
                    }
                }
            } catch (IOException failure) {
                throw new StorageException(
                        "Unable to read receipts from CSV", failure);
            }

            return List.copyOf(result);
        }

        private void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("CSV store is already closed");
            }
        }

        @Override
        public void close() throws IOException {
            if (!closed) {
                closed = true;
                writer.close();
            }
        }
    }

    // Use a fixed Clock so both wiring modes are easy to compare.
    private static Clock demoClock() {
        return Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                java.time.ZoneOffset.UTC);
    }

    // Business flow stays identical without knowing the adapter type.
    private static void runScenario(OrderStore store) {
        CheckoutService checkout = new CheckoutService(
                store, demoClock(), 200_000, 20_000);

        OrderReceipt first = checkout.checkout("ORDER-001", 150_000);
        OrderReceipt second = checkout.checkout("ORDER-002", 250_000);

        System.out.println("CREATED " + first.orderId()
                + ": fee=" + first.shippingFeeVnd()
                + ", total=" + first.totalVnd());
        System.out.println("CREATED " + second.orderId()
                + ": fee=" + second.shippingFeeVnd()
                + ", total=" + second.totalVnd());
        System.out.println("STORED COUNT " + store.findAll().size());
    }

    public static void main(String[] args) throws IOException {
        String mode = args.length == 0 ? "memory" : args[0];

        if ("memory".equals(mode)) {
            // A separate in-memory instance for this run.
            InMemoryOrderStore store = new InMemoryOrderStore();
            runScenario(store);
            return;
        }

        if ("file".equals(mode)) {
            Path file = args.length >= 2
                    ? Path.of(args[1])
                    : Path.of("di-practice-orders.csv");

            // Composition root owns and closes the adapter holding the file writer.
            try (CsvFileOrderStore store = new CsvFileOrderStore(file)) {
                runScenario(store);
            }
            return;
        }

        throw new IllegalArgumentException(
                "Mode must be 'memory' or 'file'");
    }
}
~~~

### Compile and Run the In-Memory Adapter

~~~bash
javac AdapterPracticeDemo.java
java AdapterPracticeDemo memory
~~~

Output:

~~~text
CREATED ORDER-001: fee=20000, total=170000
CREATED ORDER-002: fee=0, total=250000
STORED COUNT 2
~~~

Data only lives in the running `InMemoryOrderStore`. When you run the command again, Java creates a **new in-memory instance** without data from the previous process.

### Run the Same Business Logic with the File Adapter

~~~bash
java AdapterPracticeDemo file di-practice-orders.csv
~~~

On the first run with a file that **does not yet exist**, the console output matches the memory branch:

~~~text
CREATED ORDER-001: fee=20000, total=170000
CREATED ORDER-002: fee=0, total=250000
STORED COUNT 2
~~~

Contents of `di-practice-orders.csv`:

~~~text
ORDER-001,150000,20000,170000,2026-01-01T00:00:00Z
ORDER-002,250000,0,250000,2026-01-01T00:00:00Z
~~~

If you run the command again with the **same file**, `APPEND` mode adds two more lines, so `STORED COUNT` increases to 4. That is intentional to demonstrate the persistence of the file adapter; do not interpret it as a DI bug.

**Key observation:** to change the storage mechanism, only change how `OrderStore` is created in `main`. There is no need to edit `CheckoutService`, the fee formula, or the structure of `OrderReceipt`.

## 6. Reading the Code by Dependency Direction and Creation Site

The DI-related code sits at the following points:

**Step 1 — Define the contract.** `OrderStore` only describes the `save`/`findAll` needs. It does not mention file paths, encoding, or in-memory structures.

**Step 2 — Write the consumer.** The constructor `CheckoutService(OrderStore store, Clock clock, ...)` declares all required dependencies and policy configuration. `Objects.requireNonNull` detects missing dependencies immediately at wiring time.

**Step 3 — Create the adapter at the composition root.** `new InMemoryOrderStore()` or `new CsvFileOrderStore(path)` lives in `main`, not inside business methods.

**Step 4 — Constructor injection.** `new CheckoutService(store, clock, ...)` receives the chosen instance.

**Step 5 — Execute business logic.** `checkout` constructs the value object `OrderReceipt` with `new` — this **does not violate DI**, because the receipt is a business result, not a hidden adapter.

**Step 6 — Lifecycle cleanup.** For the file adapter, `main` uses `try-with-resources`; for the in-memory adapter holding no OS resources, `close()` is unnecessary.

There is no reason to add a `CheckoutServiceInterface` or a factory for `OrderReceipt` merely to make the example look "more fully DI."

## 7. Testing the Same Contract Against Both Adapters

A convincing practice exercise must prove not only that the code compiles, but that **the same consumer works with both implementations**.

We write a **reusable contract test suite**: the `exerciseStore(...)` method accepts an `OrderStore`, runs the exact same two orders, and checks the behaviors promised by the port. Then we call it with `InMemoryOrderStore` and `CsvFileOrderStore`.

Save the following as **`AdapterPracticeDemoTest.java`** next to the demo file:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;

public final class AdapterPracticeDemoTest {

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static Clock fixedClock() {
        return Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC);
    }

    // Same expected behavior set for every OrderStore implementation.
    private static void exerciseStore(AdapterPracticeDemo.OrderStore store) {
        check(store.findAll().isEmpty(), "New store must be empty");

        AdapterPracticeDemo.CheckoutService checkout =
                new AdapterPracticeDemo.CheckoutService(
                        store, fixedClock(), 200_000, 20_000);

        AdapterPracticeDemo.OrderReceipt first =
                checkout.checkout("ORDER-001", 150_000);
        AdapterPracticeDemo.OrderReceipt second =
                checkout.checkout("ORDER-002", 250_000);

        check(first.shippingFeeVnd() == 20_000, "Wrong fee for first order");
        check(first.totalVnd() == 170_000, "Wrong total for first order");
        check(second.shippingFeeVnd() == 0, "At threshold must be free shipping");
        check(second.totalVnd() == 250_000, "Wrong total for second order");
        check(first.createdAt().equals(
                Instant.parse("2026-01-01T00:00:00Z")),
                "Fixed clock must produce deterministic timestamp");

        List<AdapterPracticeDemo.OrderReceipt> saved = store.findAll();
        check(saved.size() == 2, "Must have exactly two records");
        check("ORDER-001".equals(saved.get(0).orderId()),
                "Wrong save order for first order");
        check(saved.get(0).subtotalVnd() == 150_000,
                "Wrong saved subtotal");
        check(saved.get(0).totalVnd() == 170_000,
                "Wrong saved total");
        check("ORDER-002".equals(saved.get(1).orderId()),
                "Wrong save order for second order");
        check(saved.get(1).shippingFeeVnd() == 0,
                "Free shipping result was not preserved");
        check(saved.get(1).createdAt().equals(second.createdAt()),
                "Saved timestamp was not preserved");
    }

    private static void testInMemoryAdapter() {
        AdapterPracticeDemo.InMemoryOrderStore store =
                new AdapterPracticeDemo.InMemoryOrderStore();
        exerciseStore(store);
    }

    private static void testFileAdapterAndReopen() throws IOException {
        Path directory = Files.createTempDirectory("di-two-adapters-");
        Path file = directory.resolve("orders.csv");

        try {
            // Fresh file ensures exerciseStore() starts from an empty state.
            try (AdapterPracticeDemo.CsvFileOrderStore store =
                    new AdapterPracticeDemo.CsvFileOrderStore(file)) {
                exerciseStore(store);
            }

            // Prove data persists after closing and reopening the adapter.
            try (AdapterPracticeDemo.CsvFileOrderStore reopened =
                    new AdapterPracticeDemo.CsvFileOrderStore(file)) {
                List<AdapterPracticeDemo.OrderReceipt> persisted =
                        reopened.findAll();
                check(persisted.size() == 2,
                        "Two records must remain after reopening");
                check("ORDER-002".equals(persisted.get(1).orderId()),
                        "Wrong record after reopening");
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }
    }

    private static void testInvalidInputsBeforeSideEffect() {
        AdapterPracticeDemo.InMemoryOrderStore store =
                new AdapterPracticeDemo.InMemoryOrderStore();
        AdapterPracticeDemo.CheckoutService checkout =
                new AdapterPracticeDemo.CheckoutService(
                        store, fixedClock(), 200_000, 20_000);

        boolean invalidIdRejected = false;
        try {
            checkout.checkout("bad id", 150_000);
        } catch (IllegalArgumentException expected) {
            invalidIdRejected = true;
        }
        check(invalidIdRejected, "Invalid orderId must be rejected");

        boolean invalidAmountRejected = false;
        try {
            checkout.checkout("ORDER-003", 0);
        } catch (IllegalArgumentException expected) {
            invalidAmountRejected = true;
        }
        check(invalidAmountRejected, "Invalid amount must be rejected");
        check(store.findAll().isEmpty(),
                "Invalid input must not cause side effects");
    }

    private static void testStorageFailurePropagates() {
        AdapterPracticeDemo.OrderStore broken =
                new AdapterPracticeDemo.OrderStore() {
                    @Override
                    public void save(AdapterPracticeDemo.OrderReceipt receipt) {
                        throw new AdapterPracticeDemo.StorageException(
                                "Simulated save failure",
                                new IOException("Disk unavailable"));
                    }

                    @Override
                    public List<AdapterPracticeDemo.OrderReceipt> findAll() {
                        return List.of();
                    }
                };

        AdapterPracticeDemo.CheckoutService checkout =
                new AdapterPracticeDemo.CheckoutService(
                        broken, fixedClock(), 200_000, 20_000);

        boolean failed = false;
        try {
            checkout.checkout("ORDER-004", 150_000);
        } catch (AdapterPracticeDemo.StorageException expected) {
            failed = true;
        }
        check(failed, "Adapter failure must propagate to caller");
    }

    public static void main(String[] args) throws IOException {
        testInMemoryAdapter();
        testFileAdapterAndReopen();
        testInvalidInputsBeforeSideEffect();
        testStorageFailurePropagates();
        System.out.println("All tests passed.");
    }
}
~~~

Compile and run:

~~~bash
javac AdapterPracticeDemo.java AdapterPracticeDemoTest.java
java AdapterPracticeDemoTest
~~~

Expected output:

~~~text
All tests passed.
~~~

The tests use no framework. The `exerciseStore` method is a simple **contract test** example: it runs a shared set of expectations across multiple adapters. The file test also verifies that data persists after closing and reopening, which cannot be expected from the in-memory adapter.

### Why do we need both unit tests and adapter tests?

- **Business unit tests** use in-memory or fake implementations to check fees, totals, invalid inputs, and call ordering without depending on the filesystem.
- **Contract tests** protect shared `OrderStore` assumptions: saving the exact result and reading back in order within the lesson's context.
- **Adapter integration tests** verify file-specific behavior: data encoding, I/O, and reopening persistence.

Two adapters implementing the same interface only guarantees **matching Java signatures**. Both must uphold the **same contract semantics** to be truly interchangeable.

## 8. Resource Lifecycle: Same Port Does Not Mean Same Closing Mechanism

`InMemoryOrderStore` does not open files, sockets, or connections; when the application holds no remaining references, memory can be reclaimed by the JVM. For this demo, it does not need `AutoCloseable`.

`CsvFileOrderStore` opens a `BufferedWriter` in its constructor, keeps it for the adapter's lifetime, and must close it when no longer used. Usage code:

~~~java
try (AdapterPracticeDemo.CsvFileOrderStore store =
        new AdapterPracticeDemo.CsvFileOrderStore(path)) {
    AdapterPracticeDemo.CheckoutService service =
            new AdapterPracticeDemo.CheckoutService(
                    store, clock, 200_000, 20_000);
    service.checkout("ORDER-005", 150_000);
}
~~~

This snippet illustrates usage assuming `path` and `clock` are already declared in the application. `try-with-resources` guarantees `close()` is called on scope exit, even if processing an order throws an exception.

Distinguish clearly:

- **The business class uses the resource but does not own it.** `CheckoutService` only receives `OrderStore` and does not call `close()` because other consumers may still exist.
- **The composition root owns the file adapter** in the demo and is responsible for closing it.
- **The file adapter owns the writer** because it opened the writer in its constructor.
- **If opening the resource fails before the adapter is constructed**, the constructor/factory must not leak a partially opened resource. The example opens only one writer via a JDK API.
- **Reads/writes after closing** are rejected with `IllegalStateException` to catch lifecycle mistakes early.

With multiple resources, close them in reverse order of opening, still attempt to close remaining resources if one close fails, and preserve the primary error along with suppressed exceptions as appropriate.

~~~mermaid
sequenceDiagram
    participant Root as Composition root
    participant Store as CsvFileOrderStore
    participant Service as CheckoutService
    participant Writer as BufferedWriter
    Root->>Store: new CsvFileOrderStore(path)
    Store->>Writer: Open writer
    Root->>Service: new CheckoutService(store,...)
    Root->>Service: checkout(orderId,subtotal)
    Service->>Store: save(receipt)
    Store->>Writer: write / flush
    Store-->>Service: save completed
    Service-->>Root: return receipt
    Root->>Store: close on try exit
    Store->>Writer: close
~~~

**Do not force the business port `OrderStore` to extend `AutoCloseable` just because one adapter needs closing.** That might be a choice in another application, but here resource management belongs to the composition root and the concrete adapter. The core only needs the two business capabilities `save` and `findAll`.

## 9. When an Adapter Fails: Who Handles It and What Happened?

Failures can arise at multiple layers:

| Error Source | Example | Expected Reaction |
| --- | --- | --- |
| Business input | Invalid ID, subtotal of 0 | `IllegalArgumentException` before saving |
| Result invariant | `long` overflow when adding fee | Throw before calling store |
| File open failure | Invalid path / permissions | `IOException` when composition root creates the adapter |
| File write/read failure | Disk full, read permission lost | Adapter throws `StorageException` preserving the cause |
| Corrupted CSV file | Row missing columns, invalid number | Adapter throws `StorageException`, does not silently skip rows |
| Wrong lifecycle | Using an already closed adapter | `IllegalStateException` |

In the code, `CheckoutService.checkout(...)` returns the receipt **only after** `store.save(...)` returns normally. If the adapter throws `StorageException`, the method also fails and does not report a successful save.

However, **an I/O exception does not prove that zero bytes were written**. Writing might have partially succeeded before the error occurred. The CSV exercise has no transactions or exactly-once guarantees. Retrying `checkout` after an error risks writing duplicate records.

In a real system, you must define idempotency, `orderId` uniqueness, transactional storage, or appropriate retry mechanisms. **DI makes dependencies replaceable; it does not create atomicity or data consistency.**

## 10. Infrastructure Limitations of the Two Adapters

The two adapters share the same contract **within the scope of this exercise**, but differ in important technical properties:

| Property | `InMemoryOrderStore` | `CsvFileOrderStore` |
| --- | --- | --- |
| Storage location | `ArrayList` in process | UTF-8 CSV file |
| Survives restart | No | Yes, if the file remains |
| Resource requiring close | None in demo | `BufferedWriter` |
| Testability | Fast, isolated, minimal environment dependencies | Needs temp directory, I/O, and cleanup |
| Concurrent writes | **Not** thread-safe | **No** synchronization/locking across threads or processes |
| Transaction guarantee | None | None |
| Duplicate ID prevention | None | None |
| High volume | Limited by memory | Reads entire file on every `findAll`, unsuitable at scale |

**Note on CSV:** because order IDs only use uppercase letters, digits, and hyphens, and numeric/timestamp fields contain no commas, the demo can use simple string concatenation. This is **not a general-purpose CSV parser**; if you add customer names, addresses, or free-form strings, you must implement proper escaping/quoting or use an appropriate library.

**Note on concurrency:** `InMemoryOrderStore` uses an `ArrayList`, and `CsvFileOrderStore` uses an unsynchronized writer and `closed` flag. Do not use these two implementations as-is for concurrent requests. When scaling up, design thread safety, resource bounds, and dedicated transactional storage.

**Note on paths:** the demo CLI accepts a file path. In a real server, do not pass arbitrary client-supplied paths directly to the adapter; use trusted configuration and enforce access/path validation.

## 11. When Is Swapping an Adapter a DI Decision vs. a Business Decision?

**Choosing at the composition root** is sufficient when one deployment of the application needs a single storage target. For example:

- Development uses `InMemoryOrderStore`.
- Local CLI demo runs use `CsvFileOrderStore`.
- Production can use `JdbcOrderStore` implementing the same `OrderStore` if the contract fits.

If each request chooses its own storage target, that is a **runtime** decision and must have a clear business or architectural reason. Do not put `if/else` branches by adapter type inside `CheckoutService` just to support a run mode. You can use a router/factory outside the core when dynamic selection is genuinely required, while defining scope and security rules.

### Adding a Third Adapter

Suppose you want to add `JdbcOrderStore`. Keeping the current port, that class would need to provide:

~~~java
// Sketch of a future adapter interface, not full JDBC code.
final class JdbcOrderStore implements AdapterPracticeDemo.OrderStore {
    @Override
    public void save(AdapterPracticeDemo.OrderReceipt receipt) {
        // Execute INSERT per contract via JDBC.
    }

    @Override
    public java.util.List<AdapterPracticeDemo.OrderReceipt> findAll() {
        // Execute SELECT and map results.
        return java.util.List.of();
    }
}
~~~

This snippet only illustrates where an adapter plugs in: `findAll` returns an empty list so it **does not yet fulfill the real contract** and must not be used as a production implementation. When building it for real, the adapter must return persisted records, protect schema/mapping, and pass the corresponding contract tests.

The same `CheckoutService` continues to be used without importing `java.sql`. This is an **intentional extension point** and a sound justification for keeping the `OrderStore` port.

## 12. Common Mistakes When Completing This Exercise

| Mistake | Symptom | Fix |
| --- | --- | --- |
| `CheckoutService` creates `CsvFileOrderStore` itself | Consumer depends on file paths and I/O | Create the adapter at the composition root |
| Using `if (fileMode)` inside `checkout` | Business logic mixed with infrastructure choice | Choose before constructor injection |
| Testing only one adapter | Second adapter may interpret the port differently | Run one contract test against both |
| Testing file adapter with a pre-existing file | Results depend on data from previous runs | Use a fresh temporary directory/file |
| Forgetting to close `CsvFileOrderStore` | Writer stays open too long, file lock issues | `try-with-resources` at the owner |
| `CheckoutService` calling `store.close()` | Service may close a resource it does not own | Move closing responsibility to composition root |
| Storing a real request context in a singleton | Captive dependency, stale request data | Pass via method or assign the right scope |
| Using `Clock.systemUTC()` inside the service | Tests depend on wall-clock time | Inject `Clock`, use `Clock.fixed` in tests |
| Assuming two adapters are automatically equivalent | Same interface, different semantics | Define the contract and run contract tests |
| Catching all errors and returning "saved successfully" | Hides adapter failure | Propagate/translate errors clearly and manage retries |
| Assuming `APPEND` prevents duplicate records | Reruns produce duplicate records | Design uniqueness/idempotency if needed |
| Creating a pointless factory for every value object | Adds unnecessary abstraction layers | Use `new OrderReceipt` in business logic |
| Treating the demo CSV as a production database | Lacks transactions/concurrency/indexes/locks | Choose appropriate storage when scaling |

## 13. Tiered Extension Exercises

**Exercise 1 — Swap adapters without changing business logic.** Run both `memory` and `file` modes; observe the fee and total outputs. Point to the exact line that changes the object injected into the constructor, and prove there is no adapter-selection branch in `CheckoutService`.

**Exercise 2 — Test policy boundaries.** Add orders with subtotals of `199_999`, `200_000`, and `200_001`. Run the same test suite with both adapters and verify the fee changes from `20_000` to `0` right at the threshold.

**Exercise 3 — Protect invariants.** Set `subtotalVnd = Long.MAX_VALUE` while standard shipping is positive, noting that with a free-shipping threshold of `200_000` this case would get free shipping. Configure a valid free-shipping threshold higher than the test amount, or test an amount just below `Long.MAX_VALUE`, to verify `Math.addExact` catches overflow before saving.

**Exercise 4 — Add a failing fake.** Create `FailingOrderStore` that throws `StorageException` when `save` is called. Verify `checkout` does not return a success result. Discuss the difference between "an error was thrown" and "definitely zero bytes were written" in I/O.

**Exercise 5 — Read corrupted CSV.** Create a file containing a single row missing a column, then call `findAll`. Verify the adapter throws `StorageException`. Describe an appropriate handling strategy for production data: alert, halt, or recover.

**Exercise 6 — Add a third adapter.** Write `JsonLineOrderStore` or a simple JDBC adapter. Keep `OrderStore`/`CheckoutService` untouched, rerun `exerciseStore` for the new adapter, and handle cleanup in the test.

**Exercise 7 — Manage lifecycle and scope.** Suppose the program is turned into an HTTP server handling concurrent requests. Identify why the two demo adapters are not yet thread-safe; propose an ownership model for the repository/client, request context, and shutdown closing policy.

**Exercise 8 — Split files by role.** Move the nested classes into separate files: domain, port, application, adapters, bootstrap. Do not change public APIs or test outcomes. Explain why folder structure does not replace constructor injection.

**Exercise 9 — Avoid overengineering.** Someone proposes an `OrderReceiptFactory` that only calls `new OrderReceipt(...)` and a `CheckoutServiceInterface` with only one implementation. Evaluate the real benefit, keeping abstractions only when there is a clear reason for variation, testing, or lifecycle.

## 14. Exercise Completion Checklist

Before considering this practice complete, check:

- [ ] There is **one** `CheckoutService` working with both adapters.
- [ ] `CheckoutService` only receives `OrderStore`, `Clock`, and business configuration via its constructor.
- [ ] Both adapters implement the same `save/findAll` contract and share a common test.
- [ ] The file adapter is created, used, and closed at the composition root.
- [ ] Tests require no DI container, external libraries, database, or network.
- [ ] File tests use a temporary directory and clean up data afterward.
- [ ] Invalid inputs and numeric overflow are rejected before saving.
- [ ] Adapter errors are not turned into success responses.
- [ ] Transaction, concurrency, and duplicate-record limitations are explicitly noted.
- [ ] You know how to swap in another adapter without editing the core.

## 15. Summary: DI Is Proven by Adapter Swappability

The crux of this exercise is not the number of interfaces or annotations. **The value of Dependency Injection lies in letting the same business flow receive appropriate externally supplied collaborators**, while decisions about creation, configuration, and lifecycle live at the wiring site.

In this example, `CheckoutService` does not distinguish memory from a CSV file. `InMemoryOrderStore` and `CsvFileOrderStore` share the `OrderStore` contract, but differ in storage mechanism and resource ownership. The composition root chooses the adapter, manages file closing, and tests run a shared expectation set to verify that **business behavior remains unchanged**.

Once you master this in plain Java, you can scale up to HTTP/JDBC adapters and DI containers with a solid foundation in **constructor injection, object graphs, scope, lifecycle, and testing** — instead of relying on a container to hide design decisions.
