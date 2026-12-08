# Combining AutoCloseable and try-with-resources with Resource-Managing Products

In **Abstract Factory**, a client can obtain multiple types of products from a chosen factory: connections, sessions, readers, writers, or service access objects. When these products hold **finite resources** such as file handles, sockets, connections, or transaction sessions, creating the right product family is only half the problem. The client must also **release resources at the right time and in the right order**, even when exceptions occur.

Java provides two suitable tools:

- **`AutoCloseable`**: a contract for objects that have a `close()` operation.
- **`try-with-resources`**: Java syntax that automatically calls `close()` on successfully initialized resources when exiting the `try` block, whether normally or due to an exception.

This lesson belongs to the **Lifecycle and Resources** section of the Abstract Factory topic. Its focus is combining **a factory that creates compatible products** with **the ownership and lifecycle of the resources** those products manage.

## 1. The Factory Creates; Who Is Responsible for Closing?

A factory can choose the right product family, yet **does not automatically own every created instance forever**. Therefore, the API contract must answer two independent questions:

1. **Who creates the product?** For instance, `LocalStorageFactory` creates `LocalSession` and `LocalRecordReader`.
2. **Who is responsible for calling `close()`, and when?** For instance, a service opens a session to process a request and closes it when the request completes.

An easy rule to apply is: **the component that opens or receives ownership of a resource must arrange to close it within a scope it controls**. If a service receives a shared object managed by the system, the service should not close that object itself unless the contract grants ownership.

| Object | Example | Common lifecycle management |
| --- | --- | --- |
| Stateless factory holding no resources | `LocalStorageFactory` only knows how to create products | Reusable; does not need `close()` just because it is a factory |
| Resource-holding product | `StoreSession` holds a data-access session | The caller that opens the session closes it within the scope of one task |
| Product depending on another product | `RecordReader` operates on top of `StoreSession` | Close the reader **before** the session |
| Factory owning long-lived resources | Factory holds a thread pool, connection pool, or transport | The factory may also be `AutoCloseable`; the component that **owns the factory** decides when to close it |

Each real API may define ownership differently. Do not assume that a factory must always close everything it creates, or that any object implementing `AutoCloseable` may be closed by any consumer.

## 2. AutoCloseable Expresses the Resource-Closing Contract

`AutoCloseable` declares the `close()` method:

```java
public interface AutoCloseable {
    void close() throws Exception;
}
```

A resource-managing product can extend this interface, yet **should narrow the exception type** according to actual needs. For example, I/O products use `IOException`:

```java
import java.io.IOException;

interface StoreSession extends AutoCloseable {
    boolean isOpen();

    @Override
    void close() throws IOException;
}

interface RecordReader extends AutoCloseable {
    String next() throws IOException;

    @Override
    void close() throws IOException;
}
```

As a result, clients using `StoreSession` and `RecordReader` can declare or handle `IOException` instead of dealing with an overly broad `Exception`. The `Closeable` interface in `java.io` also extends `AutoCloseable` and declares `close() throws IOException`; it fits many I/O resource types, though it is not mandatory for every Abstract Factory product.

**Important point:** implementing `AutoCloseable` does not cause an object to close automatically. A resource is only closed when its user calls `close()` directly or places the object inside an appropriate `try-with-resources` block.

## 3. Choosing One Product Family, Managing Multiple Interdependent Lifecycles

Suppose an application reads data from two storage environments: **Local** and **Remote**. Each family needs a `StoreSession` to open a session and a `RecordReader` to read records within that session.

| Product kind | Local family | Remote family | Lifecycle dependency |
| --- | --- | --- | --- |
| `StoreSession` | `LocalSession` | `RemoteSession` | Must remain alive throughout the task |
| `RecordReader` | `LocalRecordReader` | `RemoteRecordReader` | Usable only while the corresponding session remains open |
| Concrete factory | `LocalStorageFactory` | `RemoteStorageFactory` | Creates the matching pair of products from the same family |

The abstract factory is defined using the abstract product types:

```java
interface StorageFactory {
    StoreSession openSession() throws IOException;
    RecordReader openReader(StoreSession session) throws IOException;
}
```

Here the design has the reader accept the session as a parameter. That allows the factory to verify that reader and session belong to **the same family**, while also making clear that the reader **depends on the session's lifecycle**.

```mermaid
sequenceDiagram
    participant C as Client
    participant F as StorageFactory
    participant S as StoreSession
    participant R as RecordReader
    C->>F: openSession()
    F-->>C: session
    C->>F: openReader(session)
    F-->>C: reader
    C->>R: next()
    R-->>C: data
    Note over C,R: Exit try block
    C->>R: close()
    C->>S: close()
```

Because `RecordReader` is created after `StoreSession`, **the reader must be closed first** and the session closed afterward. `try-with-resources` guarantees calling `close()` in the **reverse order of resource declaration**.

## 4. Complete Java Example: Abstract Factory + try-with-resources

The following example creates **simulated** Local and Remote families so lifecycles can be observed clearly; the classes do not actually open files or create network connections. A real application can replace the print statements with file, JDBC, or HTTP client logic.

```java
import java.io.IOException;

public class ResourceLifecycleDemo {
    // Abstract products: each product owns a closeable resource.
    interface StoreSession extends AutoCloseable {
        boolean isOpen();

        @Override
        void close() throws IOException;
    }

    interface RecordReader extends AutoCloseable {
        String next() throws IOException;

        @Override
        void close() throws IOException;
    }

    // Abstract Factory: creates products belonging to the same family.
    interface StorageFactory {
        StoreSession openSession() throws IOException;
        RecordReader openReader(StoreSession session) throws IOException;
    }

    // Two sessions belonging to two different families.
    static final class LocalSession implements StoreSession {
        private boolean open = true;

        LocalSession() {
            System.out.println("Open Local session");
        }

        public boolean isOpen() {
            return open;
        }

        public void close() {
            if (open) {
                open = false;
                System.out.println("Close Local session");
            }
        }
    }

    static final class RemoteSession implements StoreSession {
        private boolean open = true;

        RemoteSession() {
            System.out.println("Open Remote session");
        }

        public boolean isOpen() {
            return open;
        }

        public void close() {
            if (open) {
                open = false;
                System.out.println("Close Remote session");
            }
        }
    }

    // Reader does not own session: reader only closes its own resources.
    static final class LocalRecordReader implements RecordReader {
        private final LocalSession session;
        private boolean open = true;

        LocalRecordReader(LocalSession session) {
            this.session = session;
            System.out.println("Open Local reader");
        }

        public String next() throws IOException {
            ensureUsable(open, session);
            return "Local data: record 1";
        }

        public void close() {
            if (open) {
                open = false;
                System.out.println("Close Local reader");
            }
        }
    }

    static final class RemoteRecordReader implements RecordReader {
        private final RemoteSession session;
        private boolean open = true;

        RemoteRecordReader(RemoteSession session) {
            this.session = session;
            System.out.println("Open Remote reader");
        }

        public String next() throws IOException {
            ensureUsable(open, session);
            return "Remote data: record 1";
        }

        public void close() {
            if (open) {
                open = false;
                System.out.println("Close Remote reader");
            }
        }
    }

    private static void ensureUsable(
            boolean readerOpen, StoreSession session) throws IOException {
        if (!readerOpen || !session.isOpen()) {
            throw new IOException("Reader or session already closed");
        }
    }

    // Each concrete factory creates one column of the matrix.
    static final class LocalStorageFactory implements StorageFactory {
        public StoreSession openSession() {
            return new LocalSession();
        }

        public RecordReader openReader(StoreSession session) {
            if (!(session instanceof LocalSession) || !session.isOpen()) {
                throw new IllegalArgumentException(
                    "Local reader requires an open Local session");
            }
            return new LocalRecordReader((LocalSession) session);
        }
    }

    static final class RemoteStorageFactory implements StorageFactory {
        public StoreSession openSession() {
            return new RemoteSession();
        }

        public RecordReader openReader(StoreSession session) {
            if (!(session instanceof RemoteSession) || !session.isOpen()) {
                throw new IllegalArgumentException(
                    "Remote reader requires an open Remote session");
            }
            return new RemoteRecordReader((RemoteSession) session);
        }
    }

    // Client works only with abstract factory and abstract products.
    static void readOnce(StorageFactory factory) throws IOException {
        try (StoreSession session = factory.openSession();
             RecordReader reader = factory.openReader(session)) {
            System.out.println(reader.next());
        }
    }

    public static void main(String[] args) throws IOException {
        StorageFactory factory = args.length > 0
                && "remote".equalsIgnoreCase(args[0])
            ? new RemoteStorageFactory()
            : new LocalStorageFactory();

        readOnce(factory);
    }
}
```

Save the file as `ResourceLifecycleDemo.java`, then run:

```bash
javac -encoding UTF-8 ResourceLifecycleDemo.java
java ResourceLifecycleDemo
```

Output with the Local family:

```text
Open Local session
Open Local reader
Local data: record 1
Close Local reader
Close Local session
```

Change the run command to `java ResourceLifecycleDemo remote` to observe the same open/close sequence with the Remote family. `readOnce()` **needs no changes** when swapping families because it only knows `StorageFactory`, `StoreSession`, and `RecordReader`.

Two design points to note:

- **Family compatibility:** `LocalStorageFactory` rejects `RemoteSession` in `openReader()`. Real applications can use stricter types or module boundaries; the `instanceof` check here primarily illustrates the mixed-family case.
- **Dependency-driven lifecycle:** `readOnce()` owns both resources within the same `try` scope. `RecordReader` does not close `StoreSession` because the outer scope owns the session; if both closed the same resource, ownership would become ambiguous.

## 5. What Does try-with-resources Do When Errors Occur?

Consider this declaration:

```java
try (StoreSession session = factory.openSession();
     RecordReader reader = factory.openReader(session)) {
    System.out.println(reader.next());
}
```

The handling sequence depends on when the error occurs:

| Error timing | Successfully initialized resources | Closing behavior |
| --- | --- | --- |
| `openSession()` throws an exception before returning session | No resource has been assigned to a `try` variable yet | `try-with-resources` has no session to close; `openSession()` must clean up any intermediate resources acquired before the failure |
| `openReader(session)` throws an exception | `session` | Java automatically calls `session.close()` |
| `reader.next()` throws an exception | `session`, `reader` | Java calls `reader.close()`, then `session.close()` |
| `try` block completes normally | `session`, `reader` | Java still closes both in reverse order |
| `reader`'s `close()` throws an exception | `session`, `reader` | Java still proceeds to call `session.close()`; exception rules are described below |

This explains why **a dependent resource should be declared after the resource it depends on**. Automatic reverse-order closing preserves the `reader -> session` relationship.

### Exceptions During Processing vs. Exceptions During Closing

If the `try` block throws an exception and `close()` also throws an exception, Java retains **the exception from the processing block as the primary exception**, while attaching the closing exception as a **suppressed exception**. These can be inspected via `Throwable.getSuppressed()`.

```java
try (AutoCloseable resource = () -> {
    throw new IOException("Error while closing");
}) {
    throw new IOException("Error while reading");
} catch (Exception error) {
    System.out.println("Primary: " + error.getMessage());
    for (Throwable suppressed : error.getSuppressed()) {
        System.out.println("On close: " + suppressed.getMessage());
    }
}
```

Output:

```text
Primary: Error while reading
On close: Error while closing
```

When **no error occurs in the processing block**, an error from `close()` can become the primary exception. If multiple resources fail while closing, one close error becomes the primary exception and the remaining close errors can be attached as suppressed. When logging or diagnosing incidents, do not inspect only the primary exception message while ignoring suppressed exceptions.

### Limits of Partial Initialization

`try-with-resources` only closes **resource values that have been initialized and added to the resource list successfully**. If `openReader()` opens an internal socket and then fails **before returning the reader**, Java does not yet have a reader object to close. `openReader()` itself must reclaim that socket in its failure branch.

Similarly, a product's constructor or factory initialization method must clean up allocated resources before throwing an exception. **A factory cannot push all initialization-failure cleanup onto the client.**

## 6. Ownership, Scope, and Stateful Factories

In real applications, **factory lifetime** and **product lifetime** can differ greatly:

- A stateless factory holding no resources can be reused long-term; each request creates and closes its own session.
- A factory holding a connection pool can live for the entire application lifetime; each request only borrows and returns connections to the pool.
- A factory holding a private transport or executor may have to implement `AutoCloseable` so those resources are shut down when **the factory's owner** finishes operating.

If a factory owns closeable resources, a separate contract can be defined:

```java
interface ManagedStorageFactory extends StorageFactory, AutoCloseable {
    @Override
    void close() throws IOException;
}
```

When **a service itself creates and owns the factory** within a short scope, the service can put the factory into `try-with-resources` and close the factory **after** the products using it. Conversely, if the factory is injected and shared application-wide, a single request **must not close the factory itself**, as doing so could halt all other requests.

A helpful rule is to specify three things in each product's contract: **who owns it**, **when it expires**, and **whether closing it affects shared resources**. For connection pools, `connection.close()` typically means **returning the connection to the pool** rather than immediately closing the physical connection; follow the specific library's contract.

## 7. Common Design Pitfalls

### Returning a Product That Depends on an Already-Closed Session

The following snippet is problematic:

```java
// Illustrates a bug; this method must not be used.
static RecordReader openBad(StorageFactory factory) throws IOException {
    try (StoreSession session = factory.openSession()) {
        return factory.openReader(session);
    } // session is closed before the caller can read from the reader.
}
```

The returned reader still references a closed session, and the caller is not even told how to own the reader. The simplest solution is to **perform the read directly inside the `try` scope** and return data detached from the resource:

```java
static String readValue(StorageFactory factory) throws IOException {
    try (StoreSession session = factory.openSession();
         RecordReader reader = factory.openReader(session)) {
        return reader.next();
    }
}
```

If returning a longer-lived reader is unavoidable, design a wrapper object that owns **both reader and session**, define an explicit closing order, and inform callers of their responsibility to close that wrapper.

### Closing a Borrowed Resource or Double-Closing

If a method merely **borrows** a `StoreSession` from its caller, it should not put the session inside `try-with-resources` unless the contract transfers ownership. Closing a session inside a helper can cause errors for the caller still using that session. Supporting `close()` calls multiple times without error (*idempotent*) is a helpful property, yet **it should not be used as an excuse to skip ownership design**: not every resource behaves identically on repeated closes.

### Storing a Shared Session in a Singleton Factory Without Concurrency Management

A long-lived factory does not mean the sessions it creates should also be long-lived. If sharing the same session across multiple requests, prove that the session can be shared safely, will not be closed mid-flight, and has a thread-safety contract. For request- or transaction-bound sessions, the standard approach is to **create them within the request scope and close them at the end of the request**.

### Confusing Picking the Right Family with Proper Lifecycle Management

`RemoteStorageFactory` can create the proper `RemoteSession` and `RemoteRecordReader`, yet the application still leaks resources if it forgets to close them. Conversely, closing both products properly does not fix mixing `LocalSession` with `RemoteRecordReader`. **Product compatibility** and **resource management** are two contracts that must be enforced concurrently.

### Hiding Errors in close()

A `close()` implementation that swallows all exceptions can mislead clients into thinking a resource was released successfully. When release failure carries business or operational significance, choose an explicit way to report or log the error per the resource's contract. Avoid throwing a new exception from `finally` in a way that masks the original exception; using `try-with-resources` preserves suppressed exception details.

## 8. Connection to Real-World Java APIs

JDBC types such as `Connection`, `PreparedStatement`, and `ResultSet` all support `AutoCloseable`. A data-reading flow can hold three resources in nested scopes:

```java
// Assume dataSource and orderId have been provided.
try (java.sql.Connection connection = dataSource.getConnection();
     java.sql.PreparedStatement statement =
         connection.prepareStatement("SELECT id FROM orders WHERE id = ?")) {

    statement.setLong(1, orderId);

    try (java.sql.ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    } // closes ResultSet first.
} // closes PreparedStatement, then Connection.
```

This is a **resource management** example; it does not imply `DataSource` itself is always an implementation of the Abstract Factory pattern. When a system uses Abstract Factory to select **a family of data-access adapters**, products created by the factory can apply the exact same `AutoCloseable` and `try-with-resources` principles shown above.

In a transaction requiring `commit()` or `rollback()`, **closing the connection should not be used as an intentional substitute for transaction handling**. Manage transaction outcomes per JDBC and library contracts; `try-with-resources` only guarantees an attempt to close the resource when exiting the scope.

## 9. Design and Testing Checklist

Before finalizing an Abstract Factory design with resource-managing products, check:

1. **Product contracts:** which types need `AutoCloseable` or `Closeable`? Which exceptions can `close()` throw?
2. **Ownership scope:** does the client own the product or merely borrow it? Does a factory with shared resources need a separate owner?
3. **Dependencies:** which resource must be created first and closed last? Is the declaration order in `try-with-resources` appropriate?
4. **Initialization failures:** does the factory method clean up resources allocated internally that could not be returned yet?
5. **Errors during use:** when reading/writing throws an exception, are all opened resources closed, and are suppressed exceptions observable?
6. **Family consistency:** does the same factory return a compatible set of products regarding configuration, version, and session context?
7. **Post-close behavior:** is calling methods again after closing clearly specified (throw error, disallow, or return a specific result)?
8. **Shared resources and multithreading:** is there any risk that one request closes a session, factory, or pool still used by another request?

For the example in section 4, meaningful test scenarios can be designed: reading successfully from Local and Remote; reading after the reader or session has closed; attempting to pass a Remote session into the Local factory; failing reader creation to confirm the session is still closed; and failing inside `next()` and `close()` to verify closing order and suppressed exceptions.

## 10. Practice Exercise

A report-export application has two product families: **CSV** and **JSON**. Each family provides a `ReportWriter` and a `ReportAttachment` that must coordinate on format; both hold output resources. `ReportAttachment` writes to the stream opened by `ReportWriter`.

Determine:

1. Which product interfaces should extend `AutoCloseable`?
2. Which creation methods does the abstract factory need to keep products in the same family?
3. If the attachment uses the writer's stream yet **does not own the stream**, should closing the attachment also close the writer?
4. In what order should the client declare writer and attachment in `try-with-resources`?
5. If creating the attachment fails after the writer has opened successfully, who closes the writer?

**Solution outline:** both resource-managing products should have a closing contract if they own state that needs releasing; the factory has two corresponding creation methods implemented per CSV/JSON family. Initialize the writer **before** the attachment so Java closes the attachment **before** the writer. The attachment must not close the writer if it only borrows the stream; the client's `try-with-resources` closes the writer when attachment creation fails. Any handles opened by the attachment creation method that have not yet been returned must be cleaned up by that method itself.

## Summary

In Abstract Factory, choosing the right concrete factory lets clients obtain **products belonging to the same family**. When those products manage resources, combine `AutoCloseable` with `try-with-resources` to define ownership scope clearly, ensure closing upon scope exit, and release resources in the **reverse order of initialization**.

**Core principle:** create a compatible set of products, use them within the proper scope, and close each resource according to dependency relationships. The factory is responsible for cleaning up resources allocated but **not yet returned successfully**; the client or component that receives ownership is responsible for closing the products it received. With these two contracts in place, the design both avoids mixing product families and prevents resource leaks and lifecycle bugs.
