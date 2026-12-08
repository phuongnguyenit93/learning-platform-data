# Testing Resource Closing When Initialization or Processing Fails

A program using **Dependency Injection (DI)** can construct all its services and work properly on the happy path, yet still leak connections, sockets, streams, or thread pools when **an initialization step fails**. Another risk occurs when business logic throws an exception: error-handling code exits early, leaving opened resources unclosed. Even `close()` itself can fail and mask the original root cause.

This practice exercise belongs to the **Practice** chapter of the **DEPENDENCY_INJECTION** module. The goal is testing **resource ownership** from the moment the composition root constructs/wires the object graph until work finishes, practicing **constructor injection**, **Inversion of Control (IoC)**, scope, and lifecycle in **plain Java**, without needing a DI container yet.

We will write a program simulating two resources, intentionally trigger failures at multiple stages, and build **10 framework-free checks**. Those checks verify close order, close counts, and the relationship between **primary exceptions** and **suppressed exceptions**.

## 1. Problem Statement: Every Opened Resource Must Have an Owner

Suppose a booking confirmation system uses two resource-holding adapters:

- `StoreChannel`: represents a data-writing connection or session.
- `SenderChannel`: represents a connection used to send notifications.

In this exercise, both are modeled with a `TrackedResource` class so we can observe `open`, `use`, and `close` events. What matters is not the adapter names, but **when a resource transitions to the opened state** and **who is responsible for closing it**.

```mermaid
flowchart TB
    Main["main / caller"] -->|"owns OwnedGraph"| Graph["OwnedGraph"]
    Graph -->|"owns"| Store["TrackedResource: store"]
    Graph -->|"owns"| Sender["TrackedResource: sender"]
    Graph -->|"grants usage access"| Service["BookingProcessor"]
    Service -->|"borrows"| Store
    Service -->|"borrows"| Sender
```

Once the graph has been constructed successfully, **the caller is responsible for closing the graph**, and the graph closes the resources it owns. `BookingProcessor` is only given usage access to store/sender via its constructor; the service must not call `close()` after each task.

During wiring, however, a trickier situation arises: **the graph does not exist yet to be closed**. If opening `store` succeeds and opening `sender` then fails, the **composition root** itself must reclaim `store`. You cannot expect a caller to close a graph the factory never returned.

### 1.1. Two Distinct Paths Must Be Tested

**Initialization failure path:**

```mermaid
flowchart TD
    Start["Start compose()"] --> OpenStore["Open store"]
    OpenStore --> OpenSender{"Open sender succeeded?"}
    OpenSender -->|"No"| CloseStore["Close opened store"]
    CloseStore --> Fail["Throw graph creation error"]
    OpenSender -->|"Yes"| Wire{"Wiring validation succeeded?"}
    Wire -->|"No"| CloseSender["Close sender"]
    CloseSender --> CloseStore2["Close store"]
    CloseStore2 --> Fail
    Wire -->|"Yes"| Owner["Return OwnedGraph to caller"]
```

**Processing failure path:**

```mermaid
flowchart TD
    Ready["OwnedGraph created"] --> UseStore["BookingProcessor uses store"]
    UseStore --> UseSender{"Store succeeded?"}
    UseSender -->|"Yes"| Send["BookingProcessor uses sender"]
    UseSender -->|"No"| Finally["Exit scope"]
    Send --> Finally
    Finally --> CloseS["Close sender"]
    CloseS --> CloseD["Close store"]
    CloseD --> Propagate["Return result or throw error preserving cause info"]
```

These are **two separate ownership responsibilities**: before handing off the graph, the composition root cleans up if initialization fails; after handoff, the caller closes the graph via `try-with-resources` whether business processing succeeds or fails.

## 2. Minimal Lifecycle Contract

In Java, a resource supporting `AutoCloseable` can be used in `try-with-resources`. For `Closeable` or concrete `AutoCloseable` implementations, check their contracts regarding exceptions, repeated closing, and post-close behavior.

| Component | Usage Rights | Closing Responsibility |
| --- | --- | --- |
| `BookingProcessor` | Calls operations on store/sender | **Does not close** injected resources |
| `RecordingFactory` / composition root | Creates resources and wires graph | Cleans up **already-opened resources** if wiring fails |
| `OwnedGraph` | Holds both resource handles | Closes resources owned by the graph, in safe order |
| `main()` or caller | Executes business work via graph | Ends scope using `try-with-resources` |
| DI container, if used | Creates/provides beans per config | Cleans up only resources it manages under the runtime's lifecycle contract |

**Note:** `AutoCloseable` does not require every implementation to have an idempotent `close()`. This lesson *intentionally* designs `TrackedResource.close()` so repeated calls emit no extra events, making verification clearer. For real resources, do not close repeatedly just because the interface is named `AutoCloseable`.

### 2.1. Preserving the Original Exception When Cleanup Also Fails

A `close()` method can throw `IOException`. If code does:

```java
try {
    performBusinessWork();
} finally {
    resource.close();
}
```

then an exception from `close()` inside `finally` can **mask the business exception** that already occurred. The snippet above only illustrates structure and assumes `resource` and `performBusinessWork()` are declared.

With `try-with-resources`, Java keeps the **exception from the `try` body as the primary exception** and attaches exceptions from `close()` to the primary exception's `getSuppressed()` list. When multiple resources are declared in one `try`, Java closes them in **reverse declaration order**.

During manual wiring, if you must close a resource after a second factory step fails, follow the same rule: **never overwrite the graph-creation error with a cleanup error**. The runnable code uses `Throwable.addSuppressed(...)` in the cleanup branch.

## 3. Building Observable Failure Scenarios

When testing real resources, failures caused by network, drivers, timeouts, or the OS are hard to trigger deterministically. We substitute **fault-injecting test doubles**:

| Failure Flag | Simulated Stage | Expectation |
| --- | --- | --- |
| `failOpeningSender` | After store opened, before sender is acquired | Store is closed; open-sender error propagates |
| `failWiring` | Both store and sender opened, yet wiring/config validation fails | Close sender then store |
| `failStoreWork` | Business work on store | Sender is not called; both still close on scope exit |
| `failSenderWork` | Store succeeds, sender fails | Processing error is observed; both still close |
| `failSenderClose` | Sender cleanup | Store is still closed; sender-close error is not swallowed |
| `failStoreClose` | Store cleanup | Store-close error is reported or suppressed properly |

Each event is recorded as a string like `open:store`, `use:store`, `close:sender`. Tests can assert the **entire sequence** rather than just checking `isClosed()` at the end.

### 3.1. Why Assert Order?

Suppose sender needs store to still be open during cleanup. Then sender must close **before** store—the reverse of creation order. In this example, the two resources do not actually depend on each other, yet we explicitly enforce the rule **store opens first, sender opens second; sender closes first, store closes second**.

Proper ordering must come from the **ownership graph and real adapter requirements**, not a "close in reverse" rule applied blindly to every system. When two resources are independent, enforcing a fixed order still makes testing and debugging consistent.

## 4. Complete Java 11 Example: Composition Root Cleanup on Initialization Failure

Save all code below into **`FailureCleanupExample.java`**. It runs on JDK 11 or later with no Spring, Guice, CDI, or external libraries.

```java
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class FailureCleanupExample {
    private FailureCleanupExample() {}

    // Each flag simulates one potential failure point.
    public static final class FailurePlan {
        public boolean failOpeningSender;
        public boolean failWiring;
        public boolean failStoreWork;
        public boolean failSenderWork;
        public boolean failStoreClose;
        public boolean failSenderClose;
    }

    // Simulated resource with name, closed state, and event log.
    public static final class TrackedResource implements AutoCloseable {
        private final String name;
        private final List<String> events;
        private final boolean failWork;
        private final boolean failClose;
        private boolean closed;
        private int closeCount;

        private TrackedResource(
                String name, List<String> events,
                boolean failWork, boolean failClose) {
            this.name = name;
            this.events = events;
            this.failWork = failWork;
            this.failClose = failClose;
        }

        public void use() throws IOException {
            if (closed) {
                throw new IllegalStateException(name + " is closed");
            }
            events.add("use:" + name);
            if (failWork) {
                throw new IOException("use " + name + " failed");
            }
        }

        @Override
        public void close() throws IOException {
            // Demo resource convention: close() is idempotent.
            if (closed) {
                return;
            }
            closed = true;
            closeCount++;
            events.add("close:" + name);
            if (failClose) {
                throw new IOException("close " + name + " failed");
            }
        }

        public boolean isClosed() {
            return closed;
        }

        public int closeCount() {
            return closeCount;
        }
    }

    // Factory that creates resources or intentionally triggers failures.
    public static final class RecordingFactory {
        private final FailurePlan plan;
        private final List<String> events = new ArrayList<>();
        private final List<TrackedResource> opened = new ArrayList<>();

        public RecordingFactory(FailurePlan plan) {
            this.plan = Objects.requireNonNull(plan, "plan");
        }

        private TrackedResource open(
                String name, boolean failWork, boolean failClose) {
            events.add("open:" + name);
            TrackedResource resource =
                new TrackedResource(name, events, failWork, failClose);
            opened.add(resource);
            return resource;
        }

        public TrackedResource openStore() {
            return open(
                "store", plan.failStoreWork, plan.failStoreClose);
        }

        public TrackedResource openSender() throws IOException {
            if (plan.failOpeningSender) {
                events.add("open-failed:sender");
                throw new IOException("open sender failed");
            }
            return open(
                "sender", plan.failSenderWork, plan.failSenderClose);
        }

        public void validateWiring() {
            if (plan.failWiring) {
                events.add("wire-failed");
                throw new IllegalStateException("wiring failed");
            }
            events.add("wire-ok");
        }

        public List<String> events() {
            return List.copyOf(events);
        }

        // Used solely to observe lifecycle in tests.
        public List<TrackedResource> opened() {
            return List.copyOf(opened);
        }
    }

    // Consumer does NOT own the two injected resources.
    public static final class BookingProcessor {
        private final TrackedResource store;
        private final TrackedResource sender;

        public BookingProcessor(
                TrackedResource store, TrackedResource sender) {
            this.store = Objects.requireNonNull(store, "store");
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        public void process() throws IOException {
            store.use();
            sender.use();
            // Do not call close() here.
        }
    }

    // After successful composition, the graph owns both resources.
    public static final class OwnedGraph implements AutoCloseable {
        public final BookingProcessor processor;
        private final TrackedResource store;
        private final TrackedResource sender;
        private boolean closed;

        private OwnedGraph(
                TrackedResource store, TrackedResource sender) {
            this.store = Objects.requireNonNull(store, "store");
            this.sender = Objects.requireNonNull(sender, "sender");
            this.processor = new BookingProcessor(store, sender);
        }

        @Override
        public void close() throws IOException {
            if (closed) {
                return;
            }
            closed = true;

            IOException firstFailure = null;
            // Close in REVERSE order of opening.
            try {
                sender.close();
            } catch (IOException failure) {
                firstFailure = failure;
            }

            // A failure in sender.close() must not skip store.close().
            try {
                store.close();
            } catch (IOException failure) {
                if (firstFailure == null) {
                    firstFailure = failure;
                } else {
                    firstFailure.addSuppressed(failure);
                }
            }

            if (firstFailure != null) {
                throw firstFailure;
            }
        }
    }

    // Cleanup during an existing error: keep initial error as primary cause.
    private static void closeOnFailure(
            TrackedResource resource, Throwable primary) {
        try {
            resource.close();
        } catch (IOException cleanupFailure) {
            primary.addSuppressed(cleanupFailure);
        }
    }

    // Composition root: during compose, it still owns opened resources.
    public static OwnedGraph compose(RecordingFactory factory)
            throws IOException {
        Objects.requireNonNull(factory, "factory");

        TrackedResource store = factory.openStore();
        try {
            TrackedResource sender = factory.openSender();
            try {
                factory.validateWiring();
                // Transfer ownership only once the graph succeeds.
                return new OwnedGraph(store, sender);
            } catch (RuntimeException | Error creationFailure) {
                closeOnFailure(sender, creationFailure);
                throw creationFailure;
            }
        } catch (IOException | RuntimeException | Error creationFailure) {
            closeOnFailure(store, creationFailure);
            throw creationFailure;
        }
    }

    public static void main(String[] args) throws Exception {
        RecordingFactory factory = new RecordingFactory(new FailurePlan());

        // main() owns the graph returned by the composition root.
        try (OwnedGraph graph = compose(factory)) {
            graph.processor.process();
        }

        System.out.println(factory.events());
    }
}
```

Compile and run:

```bash
javac FailureCleanupExample.java
java FailureCleanupExample
```

Expected output:

```text
[open:store, open:sender, wire-ok, use:store, use:sender, close:sender, close:store]
```

### 4.1. Two Ownership Handoff Moments

Inside `compose(...)`:

- After `factory.openStore()`, the **composition root** is responsible for closing `store` if later steps fail.
- After `factory.openSender()`, the composition root temporarily owns **both resources**.
- If `validateWiring()` or the graph constructor fails, the composition root closes **sender then store**.
- Only after `return new OwnedGraph(store, sender)` succeeds does the caller receive the **`OwnedGraph` handle** and take responsibility for closing it; the graph closes both internal resources.

When `process()` throws, the `catch` blocks in `compose(...)` **are no longer involved**, because wiring has already finished. The caller's `try-with-resources` handles cleanup on the processing path.

### 4.2. Why Catch Both `RuntimeException` and `Error` During Wiring?

A constructor or configuration check can throw an unchecked exception while the graph is incomplete. `compose(...)` uses `catch (RuntimeException | Error)` for the branch after opening `sender`, and `catch (IOException | RuntimeException | Error)` on the outer branch to clean up existing resources. This illustrates **not abandoning opened resources** when wiring throws abnormally.

Catching `Error` here is purely to **clean up and rethrow**, not to treat severe JVM errors as recoverable or keep serving requests. For fatal process errors, cleanup might not run to completion either. There is no guarantee `close()` runs if the JVM is killed abruptly or power fails.

### 4.3. Note on a Factory Partially Opening a Resource

`failOpeningSender` in the example simulates a failure **before returning sender** and before creating a sender resource. If a real factory opens a socket and fails during handshake **inside `openSender()`**, the composition root has no reference to the unreturned socket. **The factory must clean up what it allocated before throwing**, or use APIs with explicit acquisition rules.

Hence, "the composition root cleans up everything" applies only to **resources whose ownership it already received**. Every layer must clean up resources it created but has not yet handed off.

## 5. Writing 10 Lifecycle Checks in Plain Java

Instead of using `Thread.sleep(...)` or opening real connections to "wait for errors," we use `FailurePlan` to trigger faults at exact moments. The tests only observe **ownership contracts and cleanup order**, without inspecting OS-level handles.

Save the following as **`FailureCleanupCheck.java`** in the same directory:

```java
import java.io.IOException;
import java.util.Arrays;
import java.util.List;

public final class FailureCleanupCheck {
    @FunctionalInterface
    private interface ThrowingAction {
        void run() throws Exception;
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static <T extends Throwable> T expectFailure(
            ThrowingAction action, Class<T> type, String fragment) {
        try {
            action.run();
        } catch (Exception | Error failure) {
            if (type.isInstance(failure)
                    && failure.getMessage() != null
                    && failure.getMessage().contains(fragment)) {
                return type.cast(failure);
            }
            throw new AssertionError(
                "Unexpected failure: " + failure, failure);
        }
        throw new AssertionError("Expected failure containing: " + fragment);
    }

    private static FailureCleanupExample.RecordingFactory factory(
            FailureCleanupExample.FailurePlan plan) {
        return new FailureCleanupExample.RecordingFactory(plan);
    }

    private static void checkEvents(
            FailureCleanupExample.RecordingFactory factory,
            String... expected) {
        List<String> actual = factory.events();
        check(actual.equals(Arrays.asList(expected)),
            "Wrong event order. Expected " + Arrays.toString(expected)
                + ", actual " + actual);
    }

    private static void checkAllClosed(
            FailureCleanupExample.RecordingFactory factory, int count) {
        check(factory.opened().size() == count,
            "Wrong number of successfully acquired resources");
        for (FailureCleanupExample.TrackedResource resource : factory.opened()) {
            check(resource.isClosed(), "An acquired resource remains open");
            check(resource.closeCount() == 1,
                "An acquired resource must be closed once");
        }
    }

    private static void successClosesInReverseOrder() throws Exception {
        FailureCleanupExample.RecordingFactory f =
            factory(new FailureCleanupExample.FailurePlan());
        try (FailureCleanupExample.OwnedGraph graph =
                FailureCleanupExample.compose(f)) {
            graph.processor.process();
        }
        checkEvents(f,
            "open:store", "open:sender", "wire-ok",
            "use:store", "use:sender",
            "close:sender", "close:store");
        checkAllClosed(f, 2);
    }

    private static void failedOpenClosesAlreadyAcquiredStore() {
        FailureCleanupExample.FailurePlan plan =
            new FailureCleanupExample.FailurePlan();
        plan.failOpeningSender = true;
        FailureCleanupExample.RecordingFactory f = factory(plan);

        expectFailure(
            () -> FailureCleanupExample.compose(f),
            IOException.class, "open sender failed");
        checkEvents(f,
            "open:store", "open-failed:sender", "close:store");
        checkAllClosed(f, 1);
    }

    private static void failedWiringClosesBothInReverseOrder() {
        FailureCleanupExample.FailurePlan plan =
            new FailureCleanupExample.FailurePlan();
        plan.failWiring = true;
        FailureCleanupExample.RecordingFactory f = factory(plan);

        expectFailure(
            () -> FailureCleanupExample.compose(f),
            IllegalStateException.class, "wiring failed");
        checkEvents(f,
            "open:store", "open:sender", "wire-failed",
            "close:sender", "close:store");
        checkAllClosed(f, 2);
    }

    private static void storeWorkFailureStillClosesBoth() {
        FailureCleanupExample.FailurePlan plan =
            new FailureCleanupExample.FailurePlan();
        plan.failStoreWork = true;
        FailureCleanupExample.RecordingFactory f = factory(plan);

        expectFailure(() -> {
            try (FailureCleanupExample.OwnedGraph graph =
                    FailureCleanupExample.compose(f)) {
                graph.processor.process();
            }
        }, IOException.class, "use store failed");
        checkEvents(f,
            "open:store", "open:sender", "wire-ok",
            "use:store", "close:sender", "close:store");
        checkAllClosed(f, 2);
    }

    private static void senderWorkFailureStillClosesBoth() {
        FailureCleanupExample.FailurePlan plan =
            new FailureCleanupExample.FailurePlan();
        plan.failSenderWork = true;
        FailureCleanupExample.RecordingFactory f = factory(plan);

        expectFailure(() -> {
            try (FailureCleanupExample.OwnedGraph graph =
                    FailureCleanupExample.compose(f)) {
                graph.processor.process();
            }
        }, IOException.class, "use sender failed");
        checkEvents(f,
            "open:store", "open:sender", "wire-ok",
            "use:store", "use:sender",
            "close:sender", "close:store");
        checkAllClosed(f, 2);
    }

    private static void oneCloseFailureStillClosesOtherResource() {
        FailureCleanupExample.FailurePlan plan =
            new FailureCleanupExample.FailurePlan();
        plan.failSenderClose = true;
        FailureCleanupExample.RecordingFactory f = factory(plan);

        expectFailure(() -> {
            try (FailureCleanupExample.OwnedGraph graph =
                    FailureCleanupExample.compose(f)) {
                graph.processor.process();
            }
        }, IOException.class, "close sender failed");
        checkEvents(f,
            "open:store", "open:sender", "wire-ok",
            "use:store", "use:sender",
            "close:sender", "close:store");
        checkAllClosed(f, 2);
    }

    private static void twoCloseFailuresPreserveBothExceptions() {
        FailureCleanupExample.FailurePlan plan =
            new FailureCleanupExample.FailurePlan();
        plan.failSenderClose = true;
        plan.failStoreClose = true;
        FailureCleanupExample.RecordingFactory f = factory(plan);

        IOException primary = expectFailure(() -> {
            try (FailureCleanupExample.OwnedGraph graph =
                    FailureCleanupExample.compose(f)) {
                graph.processor.process();
            }
        }, IOException.class, "close sender failed");

        Throwable[] suppressed = primary.getSuppressed();
        check(suppressed.length == 1
                && "close store failed".equals(suppressed[0].getMessage()),
            "Store close failure must be suppressed onto sender close failure");
        checkAllClosed(f, 2);
    }

    private static void workErrorRemainsPrimaryWhenCloseAlsoFails() {
        FailureCleanupExample.FailurePlan plan =
            new FailureCleanupExample.FailurePlan();
        plan.failStoreWork = true;
        plan.failSenderClose = true;
        plan.failStoreClose = true;
        FailureCleanupExample.RecordingFactory f = factory(plan);

        IOException primary = expectFailure(() -> {
            try (FailureCleanupExample.OwnedGraph graph =
                    FailureCleanupExample.compose(f)) {
                graph.processor.process();
            }
        }, IOException.class, "use store failed");

        Throwable[] fromBody = primary.getSuppressed();
        check(fromBody.length == 1
                && "close sender failed".equals(fromBody[0].getMessage()),
            "Business failure must stay primary, close failure suppressed");
        Throwable[] nested = fromBody[0].getSuppressed();
        check(nested.length == 1
                && "close store failed".equals(nested[0].getMessage()),
            "Second close error must not be lost");
        checkAllClosed(f, 2);
    }

    private static void initializationErrorKeepsItsCauseWhenCloseFails() {
        FailureCleanupExample.FailurePlan plan =
            new FailureCleanupExample.FailurePlan();
        plan.failOpeningSender = true;
        plan.failStoreClose = true;
        FailureCleanupExample.RecordingFactory f = factory(plan);

        IOException primary = expectFailure(
            () -> FailureCleanupExample.compose(f),
            IOException.class, "open sender failed");
        Throwable[] suppressed = primary.getSuppressed();
        check(suppressed.length == 1
                && "close store failed".equals(suppressed[0].getMessage()),
            "Failed composition must retain original error and cleanup error");
        checkEvents(f,
            "open:store", "open-failed:sender", "close:store");
        checkAllClosed(f, 1);
    }

    private static void closingOwnerTwiceDoesNotCloseTwice()
            throws Exception {
        FailureCleanupExample.RecordingFactory f =
            factory(new FailureCleanupExample.FailurePlan());
        FailureCleanupExample.OwnedGraph graph =
            FailureCleanupExample.compose(f);

        graph.close();
        graph.close();
        checkAllClosed(f, 2);
        checkEvents(f,
            "open:store", "open:sender", "wire-ok",
            "close:sender", "close:store");
        expectFailure(
            () -> graph.processor.process(),
            IllegalStateException.class, "store is closed");
    }

    public static void main(String[] args) throws Exception {
        successClosesInReverseOrder();
        failedOpenClosesAlreadyAcquiredStore();
        failedWiringClosesBothInReverseOrder();
        storeWorkFailureStillClosesBoth();
        senderWorkFailureStillClosesBoth();
        oneCloseFailureStillClosesOtherResource();
        twoCloseFailuresPreserveBothExceptions();
        workErrorRemainsPrimaryWhenCloseAlsoFails();
        initializationErrorKeepsItsCauseWhenCloseFails();
        closingOwnerTwiceDoesNotCloseTwice();
        System.out.println("PASS: 10 resource cleanup checks");
    }
}
```

Compile and run both files:

```bash
javac FailureCleanupExample.java FailureCleanupCheck.java
java FailureCleanupCheck
```

Expected output when all checks pass:

```text
PASS: 10 resource cleanup checks
```

The checks use `check(...)` and throw `AssertionError` on mismatch, without requiring `-ea`. Each test creates a fresh `FailurePlan` and `RecordingFactory` so **no state leaks between cases**.

## 6. Reading Test Results by Failure Type

### 6.1. Initialization Fails After Opening One Resource

When `failOpeningSender=true`, the factory has acquired `store` but not `sender`. The expected event sequence is:

```text
open:store
open-failed:sender
close:store
```

Key outcomes:

- The `open sender failed` error propagates to the caller.
- `store` is closed **once** even though the graph was never returned.
- There is no `close:sender` event because the example never created `sender`. Never pretend to have "closed a resource" if no resource was ever handed to the composition root.

If `store` opened successfully yet `openSender()` had multiple internal allocation steps, the **sender-opening factory** must clean up steps it opened before throwing. The composition root cannot close a handle it never received.

### 6.2. Wiring Fails After Opening Both

When `failWiring=true`, expected events are:

```text
open:store
open:sender
wire-failed
close:sender
close:store
```

In this case, the composition root already owns both resources. So it cleans up **sender first, store second**, and rethrows `IllegalStateException("wiring failed")`.

The test distinguishes this from **missing bindings detected before opening any resource**. Whenever configuration can be validated before opening connections, do so to avoid unnecessary allocations. Still, cleanup remains mandatory because some errors only surface partway through initialization.

### 6.3. Processing Fails After the Graph Is Returned

With `failStoreWork=true`, `use:store` occurs and throws; `use:sender` never executes. Then `try-with-resources` exits scope and invokes `OwnedGraph.close()`, closing both resources.

If `failSenderWork=true`, `use:store` succeeded, `use:sender` throws, and both still close. **Closing resources does not roll back side effects that already happened**: if the real store committed data before the sender failed, you need transactions/outbox or dedicated recovery rules. DI does not guarantee atomicity between saving and sending.

### 6.4. `close()` Itself Also Fails

When only `failSenderClose=true`:

- `sender.close()` throws `IOException("close sender failed")`.
- `OwnedGraph.close()` **still calls `store.close()`**.
- Because there was no business error in the `try` body, the sender-close error becomes the primary exception sent to the caller.

When both sender and store throw in `close()`, `OwnedGraph`'s code makes the sender-close error the **primary exception of closing the graph** and attaches the store-close error to its `getSuppressed()`.

### 6.5. Business Error and Close Errors Occur Simultaneously

This case requires reading the exception structure carefully:

```text
IOException: use store failed
  suppressed:
    IOException: close sender failed
      suppressed:
        IOException: close store failed
```

The first level appears because **`try-with-resources` keeps the business exception as primary** and suppresses the exception from `OwnedGraph.close()` onto it. The second level appears because **`OwnedGraph.close()` aggregates the two close errors** in sequence. Printing only `getMessage()` of the primary exception would hide which resources failed to close.

Similarly, if opening `sender` fails and closing `store` also fails, `compose(...)` preserves `open sender failed` as the primary cause and adds `close store failed` to `getSuppressed()`. `initializationErrorKeepsItsCauseWhenCloseFails` verifies this.

### 6.6. Why Does the Test Check `closeCount()==1`?

Checking only `isClosed()==true` is insufficient. An adapter could be closed twice: once in a composition root error branch and again by a caller after an inconsistent return. For resources where double-closing is unsafe, that bug causes side effects.

In the example, `TrackedResource` intentionally defines idempotent `close()`, and `OwnedGraph` maintains a `closed` flag. `closingOwnerTwiceDoesNotCloseTwice` ensures one graph **does not clean up the same resource multiple times** under the lesson's policy. This `closed` flag is not designed for concurrent `close()` calls across threads; concurrency must be handled separately if a real graph is shared across threads.

## 7. What These Unit Tests Do Not Prove

A fault-injecting test suite is great for verifying **control flow and ownership**, yet does not prove real OS resources were reclaimed.

| Proof From Plain Java | What Still Needs Integration Tests |
| --- | --- |
| `close()` is called in the specified order | Real sockets/connections actually close or return to pool |
| Processing failures still trigger cleanup | Real transactions roll back/commit as designed |
| Two close failures preserve both exceptions | Real drivers/clients clean up thoroughly when `close()` throws |
| Simulated resource closes once | Whether a framework invokes unexpected shutdown callbacks |
| New graph gets its own resources | Whether CDI/Guice/Spring scopes issue intended instances |
| Single-threaded test finishes stably | Race conditions during concurrent requests or parallel shutdown |

The example opens no databases, files, or sockets. Thus `PASS` confirms only the **conditions checked by the tests**, not resource SLAs, thread safety, or real adapter error-handling protocols.

### 7.1. When Using a DI Container

With Spring, Jakarta CDI, Guice, or another runtime, define clearly **which resources the container owns**. A bean with lifecycle callbacks can be cleaned up by the container on context shutdown, whereas a connection created inside a method and never returned to a pool will still leak. For objects created outside the container and registered, ownership and cleanup depend on API and configuration.

Keep **plain-Java service unit tests** as above and add **container smoke/lifecycle tests** when you need to verify:

- Producers/factories wire the right instances and scopes.
- When bean creation fails partway, allocated resources are cleaned up per rule.
- Shared resources are not closed when a single consumer finishes.
- Context/container shutdown triggers the right callbacks without closing resources prematurely.

A container **does not replace** ownership contracts between components. Whenever adding a new `AutoCloseable` adapter, decide who creates it, who closes it, and how recovery works if factory or consumer fails.

## 8. Common Design Mistakes

**Cleaning up resources only on the happy path.** A `close()` call placed after `process()` is skipped if `process()` throws. Use `try-with-resources` at the owning scope.

**Assuming factory calls cannot fail.** A graph can initialize partway. The composition root must clean up whatever was already acquired if a later constructor or factory throws.

**Catching cleanup errors and ignoring them.** `catch (IOException ignored) {}` hides failed connection closes. Suppress onto an existing error, or propagate a standalone close failure per contract.

**Closing in `finally` and masking the primary error.** If `finally` throws after a business error already happened, root-cause info is lost. `try-with-resources` handles primary/suppressed exceptions automatically for declared resources.

**Stopping cleanup on the first close failure.** With multiple independently owned resources, a failure in `sender.close()` must not prevent attempting `store.close()`. Collect errors while attempting to close all remaining resources.

**Letting consumers close injected dependencies.** If multiple services share an HTTP client or pool, the first service to close breaks the others. Only the owner may end the resource's lifecycle per contract.

**Checking only closed status without order or counts.** Event-recording tests catch wrong dependency close order or duplicate closes; they complement real-resource tests.

**Opening a resource in a constructor and throwing without cleanup.** When a constructor does not return an object, the caller has no handle to close. Constructors/factories must clean up partially opened resources before throwing.

**Confusing resource closing with business atomicity.** Closing store/sender after an error does not undo persisted rows or sent emails. Transactions, outboxes, retries, and idempotency must be designed and tested separately.

**Assuming the example is thread-safe.** `RecordingFactory` and `OwnedGraph` serve single-threaded unit tests. In a multithreaded server, shutdown concurrent with `process()` requires synchronization, stopping incoming work, draining in-flight calls, and careful resource management.

## 9. Practical Workflow for Reviewing a Composition Root

1. **List every resource requiring cleanup.** Files, sockets, streams, DB connections, transactions, executors, subscriptions, or clients with `close()/shutdown()`.
2. **Map creation order and dependency relations.** Which resource must exist before another, and who uses whom?
3. **Mark ownership handoff points.** Did the factory return a handle yet? Did the caller receive the graph yet?
4. **Clean up created parts on initialization failure.** Never let opening a second resource fail and leak the first.
5. **Use `try-with-resources` at the owner's scope.** Do not close inside business methods that merely borrow dependencies.
6. **Define close order.** Close according to dependencies; with multiple resources, attempt to close all even if one close throws.
7. **Preserve both primary and cleanup errors.** Use suppressed exceptions or equivalent error structures; never discard root causes.
8. **Write tests for each failure point.** Opening resources, wiring validation, using resources, closing resources, and compound failures.
9. **Check close counts and order.** A single `closed` boolean is insufficient to verify ownership.
10. **Run appropriate integration tests with real adapters.** Verify transactions, pools, connections, callbacks, and shutdown in a test environment.

### Extension Exercise

Suppose the composition root adds a third resource `MetricsChannel`, created after `sender` and used by `BookingProcessor`. Require closing in the order **metrics → sender → store**.

Implement the following yourself:

1. Add a `failOpeningMetrics` flag. If creating metrics fails, which resources are already open and in what order must they close?
2. Add `failMetricsClose`. If all three `close()` calls throw, which exception is the primary exception of `OwnedGraph.close()`, and which are suppressed?
3. If `process()` throws `IOException("use store failed")`, how will the metrics/sender/store close errors attach so the root cause is preserved?
4. If the metrics resource is valid only for one job, should it live in a singleton graph? Who is responsible for closing it per job?
5. If a factory opens a socket for metrics and then fails during handshake, who can clean up the unreturned socket?
6. Which checks can still run with plain-Java fakes, and what requires integration tests with real resources?

Guiding solution: each acquisition step needs a **temporary owner** that cleans up opened parts if the next step fails. Once the graph is complete, the owner closes resources in the order dictated by usage relationships; close errors are aggregated without hiding the primary processing error. Job-scoped resources must not be retained arbitrarily inside an application singleton; closing belongs at the job boundary. Factories must clean up internal allocations before handoff.

**Key takeaway:** **Testing resource closing is more than checking whether `close()` ran on the happy path.** You must test **partial initialization failures**, **processing failures**, **cleanup itself throwing**, **close order and counts**, and **ownership before and after graph handoff**. Constructor injection keeps services focused on business logic, the composition root handles creation and cleanup during wiring, and the caller or container manages lifecycle after the graph is built. Plain-Java checks expose ownership defects before integrating real resources and DI containers.
