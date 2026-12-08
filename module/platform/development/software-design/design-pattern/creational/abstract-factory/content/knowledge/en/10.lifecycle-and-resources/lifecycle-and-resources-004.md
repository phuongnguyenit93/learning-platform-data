# Handling Failures When Only Part of a Product Family Is Created Successfully

## 1. The Problem: A Product Family Can Be Created Halfway

**Abstract Factory** provides a client with a set of related products belonging to the same product family. In simple examples, factories often just call constructors and return lightweight objects. In real systems, however, a product may hold **sockets, database connections, data streams, file handles, sessions, or OS resources**.

Suppose an application needs two same-family products:

- `DataConnection`: connects to a data service.
- `EventSubscriber`: subscribes to events corresponding to that service.

The client can operate only when **both** products are ready and compatible. The workflow can fail:

```text
1. factory.createConnection()  -> succeeds, socket is now open
2. factory.createSubscriber()  -> fails, cannot subscribe to events
3. Client does not have a complete product set
```

If the connection from step 1 is ignored, the socket may stay open, leading to a **resource leak**. If the already-created connection is handed to the client and the client proceeds as if the entire family were ready, the system can enter a hard-to-control **partially initialized state**.

This is a lifecycle and resource problem: **who owns the successfully created objects, who releases them when a later step fails, and when does ownership transfer to the client?**

> **Principle:** A group of products that must work together should be published as *ready* only after every mandatory component has been created and validated successfully. If the process aborts mid-way, previously allocated resources must be handled according to a clear ownership contract.

In this lesson, “creating the entire family successfully” means completing **the set of products a client needs for a single usage**, not necessarily instantiating every single role defined in `AbstractFactory` across the whole application.

## 2. Two Distinct Failure Levels

| Failure level | Example | Component responsible for cleanup |
| --- | --- | --- |
| **Inside a factory method** | `createSubscriber()` opened an auxiliary socket and then failed during registration | `ConcreteFactory` itself or the subscriber builder must clean up the resources it has not yet handed off |
| **Between factory methods** | `createConnection()` already returned a connection, and then `createSubscriber()` throws an error | The coordinator initializing the product group must close the received connection if it owns that connection |

Distinguishing these two levels is critical. The caller of `createSubscriber()` **cannot clean up an internal resource that the method never returned**. Conversely, `createSubscriber()` normally **does not know** that the caller created a `DataConnection` beforehand. Preventing leaks requires handling **both boundaries** properly.

### 2.1. Failure Inside a Single Product

A creation method may perform multiple operations:

```text
acquire socket -> authenticate -> subscribe -> return subscriber
                                    |
                              fails here
```

If `subscribe` fails, the method must release the acquired socket. A sound rule is: **either return a product in a valid state and transfer ownership to the caller, or fail and clean up the temporary resources it owns**. This is the creation operation's own contract.

### 2.2. Failure While Assembling Multiple Products

Even when every individual creation method obeys the rule above, the overall process can still fail after the first product:

```mermaid
flowchart TD
    A["Start building product set"] --> B["Create Product A"]
    B --> C{"A succeeded?"}
    C -->|No| X["Factory A cleans up internal resources and reports error"]
    C -->|Yes| D["Coordinator temporarily owns A"]
    D --> E["Create Product B"]
    E --> F{"B succeeded?"}
    F -->|No| G["Factory B cleans up internal resources"]
    G --> H["Coordinator closes A"]
    H --> I["Report error, do not publish product set"]
    F -->|Yes| J["Check completion condition"]
    J --> K{"Passed?"}
    K -->|No| L["Close B then A"]
    L --> I
    K -->|Yes| M["Transfer ownership of A and B to product set"]
    M --> N["Client receives ready set"]
```

**Closing in the reverse order of allocation** usually works well when a later-created component depends on an earlier one. However, if other dependency relationships exist, cleanup order must follow the actual **resource dependency graph**.

## 3. Resource Ownership Is Part of the Contract

Before writing exception handling, determine **which object has the right and duty to call `close()`**.

| Scenario | Who owns it? | Behavior on failure |
| --- | --- | --- |
| `ConcreteFactory` just opened a temporary socket to build a product | `ConcreteFactory` | Closes the socket if the product has not been returned successfully |
| Factory already returned a new `AutoCloseable` product and transferred ownership | Caller of the factory | Caller closes it if the next assembly step fails |
| Coordinator completed all products and handed over a `ProductBundle` | `ProductBundle` or a clearly designated owner | `ProductBundle.close()` closes the products per contract |
| Factory only returns a reference to a shared connection from a pool | Pool or sharing manager, depending on contract | Recipient only *releases* the lease if assigned one; does not arbitrarily close the shared resource |
| A product owns no resources, being just an immutable data model | May not require lifecycle management | Do not add `close()` solely for the sake of a design pattern |

**Abstract Factory does not by itself define ownership or lifecycle.** An interface like `createConnection(): Connection` does not say whether the method returns a brand-new connection, a lease borrowed from a pool, or a singleton. Therefore, when products hold resources, the contract must specify: **new/borrowed/shared**, usage lifetime, shareability, return mechanism, and closing rules.

In particular, never let each client individually `close()` a shared singleton resource. When sharing is needed, use a dedicated management mechanism such as reference counting, pool leases, or a longer-lived owner.

## 4. Safe Strategy: Create Groups Under the “All or Nothing Published” Principle

One way to organize this is using an **initialization coordinator** that accepts an `AbstractFactory` and builds a `ProductBundle`:

1. Pick **one concrete factory** for the product set to create, ensuring all roles belong to the same family.
2. Create the first product and retain temporary ownership.
3. Create subsequent products in turn and verify mandatory conditions.
4. If any step fails, close already-received resources in the proper order; preserve the original exception.
5. Only after complete success transfer ownership to `ProductBundle`, then allow the client to use it.

This provides **atomicity at the object-publication boundary**: the client either receives a complete set or receives an error. It **does not automatically act as an atomic transaction for external systems**; a network request already sent or a remote resource already registered may require separate compensation.

### Why Distinguish Temporary Retention from Handoff?

A common mistake is:

```java
try (Button button = factory.createButton();
     Checkbox checkbox = factory.createCheckbox()) {
    return new WidgetSet(button, checkbox);
}
```

This snippet **closes both `checkbox` and `button` right before returning**, because `try-with-resources` always closes resources upon leaving the `try` block, even on `return`. The client would receive a `WidgetSet` containing closed resources. There must be an **ownership transfer** mechanism or an API design that returns a bundle constructed by the factory itself with internal cleanup guarantees.

## 5. Complete Java Example: Cleanup When the Second Product Fails

The example models a widget family containing `Button` and `Checkbox`. Each widget owns a `Lease` that must be closed. `UIFactory` is the Abstract Factory contract; `ThemeFactory` is a concrete factory configured for a family. For easy observation, `Lease` prints open/close messages instead of allocating real sockets.

```java
// Save as PartialFamilyFailureDemo.java
import java.io.IOException;
import java.util.Objects;

public class PartialFamilyFailureDemo {

    interface Button extends AutoCloseable {
        String label();
        @Override
        void close();
    }

    interface Checkbox extends AutoCloseable {
        String label();
        @Override
        void close();
    }

    interface UIFactory {
        Button createButton() throws IOException;
        Checkbox createCheckbox() throws IOException;
    }

    // Illustrative resource: may be closed only once.
    static final class Lease implements AutoCloseable {
        private final String name;
        private boolean closed;

        Lease(String name) {
            this.name = name;
            System.out.println("open " + name);
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                System.out.println("close " + name);
            }
        }
    }

    static final class DemoButton implements Button {
        private final String family;
        private final Lease lease;

        DemoButton(String family, Lease lease) {
            this.family = family;
            this.lease = lease;
        }

        public String label() { return family + " button"; }
        public void close() { lease.close(); }
    }

    static final class DemoCheckbox implements Checkbox {
        private final String family;
        private final Lease lease;

        DemoCheckbox(String family, Lease lease) {
            this.family = family;
            this.lease = lease;
        }

        public String label() { return family + " checkbox"; }
        public void close() { lease.close(); }
    }

    // ConcreteFactory: creates products belonging to the same family.
    static final class ThemeFactory implements UIFactory {
        private final String family;
        private final boolean failCheckbox;

        ThemeFactory(String family, boolean failCheckbox) {
            this.family = family;
            this.failCheckbox = failCheckbox;
        }

        @Override
        public Button createButton() {
            return new DemoButton(family, new Lease(family + " button"));
        }

        @Override
        public Checkbox createCheckbox() throws IOException {
            Lease lease = new Lease(family + " checkbox");

            try {
                // Simulate failure AFTER internal resource allocation.
                if (failCheckbox) {
                    throw new IOException("checkbox initialization failed");
                }
                return new DemoCheckbox(family, lease);
            } catch (IOException | RuntimeException failure) {
                // Product not returned yet: factory still owns this lease.
                lease.close();
                throw failure;
            }
        }
    }

    // Guard holds a temporary resource until ownership transfers.
    static final class Guard<T extends AutoCloseable>
            implements AutoCloseable {
        private final T value;
        private boolean transferred;

        Guard(T value) {
            this.value = Objects.requireNonNull(value);
        }

        T get() { return value; }

        void transferOwnership() {
            transferred = true;
        }

        @Override
        public void close() throws Exception {
            if (!transferred) {
                value.close();
            }
        }
    }

    // Result appears only when both products have been created successfully.
    static final class WidgetSet implements AutoCloseable {
        private final Button button;
        private final Checkbox checkbox;
        private boolean closed;

        private WidgetSet(Button button, Checkbox checkbox) {
            this.button = button;
            this.checkbox = checkbox;
        }

        static WidgetSet open(UIFactory factory) throws Exception {
            try (Guard<Button> button =
                    new Guard<>(factory.createButton())) {
                try (Guard<Checkbox> checkbox =
                        new Guard<>(factory.createCheckbox())) {
                    WidgetSet set =
                            new WidgetSet(button.get(), checkbox.get());

                    // Transfer ownership after the product set is complete.
                    button.transferOwnership();
                    checkbox.transferOwnership();
                    return set;
                }
            }
        }

        void show() {
            if (closed) {
                throw new IllegalStateException("WidgetSet already closed");
            }
            System.out.println(button.label() + " + " + checkbox.label());
        }

        @Override
        public void close() throws Exception {
            if (closed) {
                return;
            }
            closed = true;

            // Try-with-resources closes checkbox first, then button.
            // If both closes fail, the second error is attached as suppressed.
            try (Button b = button; Checkbox c = checkbox) {
                // No action needed in the try body.
            }
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("=== SUCCESS ===");
        try (WidgetSet widgets =
                WidgetSet.open(new ThemeFactory("Modern", false))) {
            widgets.show();
        }

        System.out.println("=== FAILURE ===");
        try (WidgetSet widgets =
                WidgetSet.open(new ThemeFactory("Modern", true))) {
            widgets.show();
        } catch (IOException failure) {
            System.out.println("failed: " + failure.getMessage());
        }
    }
}
```

Compile and run with the JDK:

```bash
javac PartialFamilyFailureDemo.java
java PartialFamilyFailureDemo
```

Expected output:

```text
=== SUCCESS ===
open Modern button
open Modern checkbox
Modern button + Modern checkbox
close Modern checkbox
close Modern button
=== FAILURE ===
open Modern button
open Modern checkbox
close Modern checkbox
close Modern button
failed: checkbox initialization failed
```

### Reading Both Execution Paths Carefully

**Success path:** the factory creates both widgets. Once `WidgetSet` is constructed, the two `Guard`s stop owning the resources; `WidgetSet` becomes the owner and is used by the client inside `try-with-resources`. When the client finishes, `WidgetSet.close()` closes `checkbox` and then `button`.

**Failure path:** `ThemeFactory.createCheckbox()` opened the checkbox lease but could not produce a valid product, so **the factory closes this lease**. The exception unwinds out of `WidgetSet.open()`; `Guard<Button>` automatically closes the first product. No `WidgetSet` is returned to the client.

**Why is `Guard` needed?** It explicitly models the two ownership states: *temporarily held for rollback* and *handed over*. In other implementations, one can use a cleanup stack, scope manager, resource registry, or a `createBundle()` method carrying equivalent responsibility.

**Limitations of the example:** `Lease.close()` is designed not to throw and `WidgetSet` does not support concurrent operations. In real systems, cleanup errors, concurrency, and borrowed or shared products must also be handled. `transferOwnership()` is suitable only when a product is genuinely handed over to the bundle—never misuse it for pool connections.

## 6. Preserving the Original Exception When Cleanup Also Fails

Suppose `createSubscriber()` fails, and then `connection.close()` also throws an exception. If cleanup code throws a new error that masks the original error, diagnosis becomes harder.

In Java, `try-with-resources` preserves **the exception in the `try` body** as the primary exception while attaching errors from closing resources to the **suppressed exceptions** list.

```java
try (DataConnection connection = factory.createConnection()) {
    EventSubscriber subscriber = factory.createSubscriber();
    // Continue configuring; if it fails, connection is still closed.
} catch (Exception failure) {
    System.err.println("Primary error: " + failure.getMessage());
    for (Throwable cleanupError : failure.getSuppressed()) {
        System.err.println("Cleanup error: " + cleanupError.getMessage());
    }
    throw failure;
}
```

This is an **illustrative exception-handling snippet**; `DataConnection`/`EventSubscriber` are hypothetical role names, not classes from the complete Java example above. In real code, if `subscriber` was already created and owns resources, it must also be registered for closing when a later configuration step fails. One cannot manage only `connection` and ignore the other resources.

When cleaning up manually, the original exception can be preserved as follows:

```java
try {
    secondProduct = factory.createSecond();
} catch (Exception original) {
    try {
        firstProduct.close();
    } catch (Exception cleanupError) {
        original.addSuppressed(cleanupError);
    }
    throw original;
}
```

**Never swallow cleanup errors silently.** They can be signs that a connection was not released, a transaction was not rolled back, or an external resource was not reclaimed. Log and handle them according to severity, without letting a cleanup error accidentally obscure the root cause.

## 7. Choosing a Strategy When Creation Only Partially Succeeds

| Strategy | When appropriate | Conditions to watch |
| --- | --- | --- |
| **Fail fast and clean up** | Mandatory products must go together | Never hand over an incomplete set; release parts already created |
| **Rollback/compensation** | Product creation affects external systems: creating sessions, registering topics, reserving remote resources | Define compensating actions; record failures if compensation does not succeed |
| **Controlled retry** | Transient failures safe to retry | Control idempotency, timeouts, attempt limits, and leftover resources from prior attempts |
| **Fallback to another family** | An alternative family satisfies the business contract | Clean up the old set, re-select the **entire factory**, and rebuild the group; never mix products arbitrarily across two families |
| **Degraded mode** | Some products are genuinely optional | Client contract must express capability presence/absence clearly; never pretend a mandatory product exists |

### Retrying Properly

For example, `createConnection()` succeeds but `createSubscriber()` fails due to a timeout. When retrying the whole set, ensure **the old connection has been closed or returned**. If a registration request was already sent to the server before timing out prior to receiving the response, the server **might have completed the registration**. In that case, retrying without an idempotency key can create duplicate registrations.

Do not automatically retry every error. Configuration errors, permission errors, or schema mismatches rarely disappear on repetition. For transient network errors, configure **attempt limits, backoff, overall timeout, and cancellation** suited to the system.

### Fallback Must Swap the Whole Family

Suppose `PrimaryFactory` creates a connection successfully but fails to create a subscriber. Using `BackupFactory.createSubscriber()` while keeping the connection from Primary can leave two products using different protocols, accounts, or environments. A safer choice is to **close the Primary connection, select BackupFactory, and retry creating the whole set**. Combine across factories only under an explicit compatibility contract—never infer compatibility from matching interface types.

### When Is an Incomplete Set Acceptable?

If a component supports only a secondary feature, such as an optional `MetricsReporter`, the system may keep running when creating that reporter fails. Yet the API must reflect that distinction—such as allowing the capability to be absent—and enforce a logging/monitoring policy. Never let a client requesting a mandatory subscriber receive `null` and silently continue.

## 8. Resource “Rollback” Is Not Always Like a Database Transaction

Closing a socket can usually release local resources. Yet there are effects that **cannot be fully reversed** by `close()` alone:

- A message has already been sent to an external system.
- A subscription was created on the server, even though the client never received the acknowledgment.
- A charge was recorded or an asynchronous job was triggered.
- A file was published or data was updated.

For such effects, distinguish:

1. **Local cleanup:** closing files, sockets, connections, or freeing process memory/resources.
2. **True transactional rollback:** using the system's transaction capabilities where available and appropriate.
3. **Compensation:** calling cancellation APIs, revoking registrations, issuing reversal commands, or reconciling to undo operations already executed.
4. **Stateful recovery:** for long-running or distributed workflows, recording completed steps so they can be retried or compensated after a process stops.

Therefore, **“all or nothing published” only guarantees the client does not receive an incomplete object set**. It does not promise that all external side effects are undone. The design must explicitly state what guarantees it actually provides.

## 9. Lifecycle, Concurrency, and Mid-Flight Cancellation

### 9.1. Pin One Family for the Entire Initialization

When configuration can change at runtime, avoid calling `factoryProvider.current()` separately for each product. The family choice could change between two calls and produce two incompatible objects.

```java
UIFactory selected = factoryProvider.current();
WidgetSet widgets = WidgetSet.open(selected);
```

Pinning the factory reference works only if **the factory keeps its family selection stable during initialization**. If the factory itself mutates state or reads variable configurations, create an immutable configuration snapshot for the duration of assembling the product set.

### 9.2. Avoid Publishing Objects Prematurely

Do not store `Button` in a singleton, register event listeners, or pass it to an external callback **before all mandatory products are ready**. If a later step fails, holders of those references might continue accessing an object closed during rollback.

If an object must be registered with an external system during creation, clearly define the **deregistration** operation upon failure. Prefer finishing construction before publishing whenever architecture permits.

### 9.3. Asynchronous Creation

When two products are created in parallel (for instance, two `CompletableFuture`s), failure of one branch **does not mean the other branch has stopped**. The other branch may still be allocating resources, finish late, or require cancellation/cleanup.

Therefore, coordinate three things: know which branch already created resources, safely wait for or cancel unfinished branches, and close successful results if the overall group fails. Calling `cancel()` on a future **does not automatically guarantee** the underlying task and resources have been released.

### 9.4. Avoiding Double-Close and Races

In the example, `WidgetSet.close()` has a `closed` flag to avoid repeated closing on a single thread. That boolean flag **does not make the API safe when multiple threads call `close()` concurrently**. In multithreaded environments, use proper synchronization or atomic state, while ensuring tasks using the resources do not run after they have closed.

## 10. Testing Failure Paths

Testing the happy path alone misses leaks during partial creation. Use fake factories and fake resources that count acquire/release calls, and deliberately inject failures at each step.

| Test scenario | Expectation |
| --- | --- |
| First product fails before being returned | Factory cleans up internal resources; no bundle is published |
| First succeeds, second fails after opening temporary resource | Factory closes the second's resource; coordinator closes the first |
| Both succeed | Bundle owns both; client closes once upon completion |
| Extra validation step fails after creating both | Close second product then first; do not return bundle |
| Cleanup of second or first throws an error | Preserve primary initialization error; collect cleanup error details |
| Retry after a failure | Do not reuse already-closed resources; do not duplicate non-idempotent side effects |
| Fallback to another factory | Leave no leftover products from the old family when creating the new family |
| Cancellation or timeout during async creation | Still-running branches are coordinated; late-created results are still cleaned up |
| Repeated `close()` calls | Do not close underlying resources twice, per the published lifecycle contract |

In tests, counters can be used:

```java
// Test idea, not a standalone program:
assert createdCount == closedCount;     // After initialization failure case
assert exposedBundleCount == 0;         // Client did not receive an incomplete set
assert primaryFailure != null;          // Failure reason was preserved
```

For pooled connections or shared resources, **requiring allocation count to equal close count is not the right criterion**; instead, check borrowed vs. returned leases, remaining retained references, or metrics exposed by the owner.

## 11. Design and Operations Checklist

Before putting a resource-holding product family into service, answer:

1. **What is the mandatory product set for the client to function?** Are any products allowed to be absent?
2. **What does each creation method guarantee on failure?** Does it clean up internal resources not yet handed off?
3. **Who owns the returned products?** The client, the bundle, a pool, or a shared manager?
4. **When creating the second/third product fails, who closes the earlier products?**
5. **Does cleanup order** match the dependency relationships among products?
6. **When cleanup also fails, how are the original exception and cleanup errors preserved?**
7. **When is the bundle published to the client?** Can a reference leak out before the product set is ready?
8. **Do retry, fallback, or cancellation** recreate the entire family consistently and handle external side effects?
9. **Are failures tested at every creation point**, including temporary resources allocated prior to throwing an exception?

## Key Takeaways

When Abstract Factory creates a resource-holding product family, a failure on the second product cannot leave the first product abandoned. **ConcreteFactory must clean up resources a creation method has not yet handed off; the coordinator must clean up products already received if the whole set fails to complete; the bundle takes ownership only after successful initialization.** Use `try-with-resources`, ownership handoff mechanisms, and failure-path testing to guarantee cleanup. For remote side effects, add rollback/compensation and proper retry policies; refraining from publishing an incomplete set does not automatically mean external changes have been reversed.
