# Designing Resource Release Bound to Usage Lifecycles

Resources such as files, sockets, database connections, locks, streams, subscriptions, or off-heap memory typically must be acquired before use and released once work finishes. If release timing is not clearly bound to the usage lifecycle, resources can be held too long, leaked, or closed while another component still needs them.

Loose-coupling design clarifies who owns a resource, who merely borrows it, and which event ends usage rights. When acquisition and cleanup wrap the exact scope of work, consumers do not have to memorize an implicit sequence of calls across multiple locations. Lifecycles are expressed through contracts, language constructs, and appropriate management mechanisms.

After this lesson, you will be able to identify resource owners, choose appropriate lifetimes, apply deterministic cleanup mechanisms, handle errors and cancellation safely, distinguish closing a resource from returning it to a pool, and test timely resource release.

## 1. Why Must Resource Lifecycles Be Managed Explicitly?

Resources fall into two broad categories:

- **Runtime-managed resources:** ordinary objects reclaimed automatically by garbage collection. Even so, they may still retain references to external resources.
- **Resources with lifecycles outside managed memory:** file descriptors, sockets, database connections, locks, transactions, native memory, subscriptions, OS handles, and background tasks.

Garbage collectors manage memory according to runtime policies; they do not guarantee that files, connections, or locks are released immediately when no longer needed. Relying on object collection time to close resources makes cleanup timing non-deterministic.

Common consequences include:

- **Resource leaks:** file descriptors or connections remain held after work finishes.
- **Pool exhaustion:** requests hold connections too long, forcing other requests to wait even after queries complete.
- **Deadlocks or starvation:** locks are never released when an execution branch throws an exception.
- **Use-after-close:** one component closes a stream while another consumer is still reading.
- **Higher operational overhead:** accumulated resources reduce throughput, increase latency, or hit OS limits.
- **Hard-to-reproduce bugs:** cleanup is skipped only on a specific error path or during cancellation.

Therefore, release timing must be part of the design, just like acquisition timing and usage rules.

## 2. Identifying Owners and Borrowers of Resources

Before choosing a cleanup mechanism, establish ownership clearly.

- **Owner:** the component responsible for creating or acquiring ownership of the resource and ensuring timely release.
- **Borrower:** a component permitted to use the resource for an agreed scope without responsibility for closing it.
- **Transferor:** a component that hands off ownership to another component; after transfer, the original side no longer releases the resource.

For example, a repository acquires a connection from a pool to run a query. The repository or transaction manager owns the connection lifecycle for that operation; a mapper receiving the connection or result set to read rows must not close the connection if the contract states it is merely borrowing it.

Answer three questions:

1. Who creates or acquires the resource?
2. Who has the authority to close, return to a pool, or destroy the resource?
3. Which event marks the end of usage?

If multiple components believe they are owners, a resource can be closed twice or closed prematurely. If no component accepts ownership, the resource may never be released.

## 3. Keeping Acquisition and Cleanup in the Same Scope

A practical rule is placing open and close operations close together within the same lexical scope. This structure ensures every exit path runs cleanup.

### 3.1. Patterns That Easily Miss Cleanup

```java
FileInputStream input = new FileInputStream(path);
process(input);
input.close();
```

If `process(input)` throws an exception, `close()` never runs. Similar bugs occur with early `return` branches, parsing failures, or request cancellation.

### 3.2. Using `try-with-resources` in Java

```java
try (FileInputStream input = new FileInputStream(path)) {
    process(input);
}
```

Java automatically calls `close()` upon exiting the block, even if the body throws an exception. Multiple resources can be managed in a single declaration:

```java
try (
    FileInputStream input = new FileInputStream(sourcePath);
    FileOutputStream output = new FileOutputStream(targetPath)
) {
    copy(input, output);
}
```

Resources are closed in reverse declaration order. This works for resources implementing `AutoCloseable` or `Closeable`.

### 3.3. Using Context Managers in Python

```python
with open(path, "rb") as source:
    process(source)
```

The context manager invokes `__exit__` when leaving the block, ensuring cleanup even on exceptions. For multiple resources, use multiple context managers or `contextlib.ExitStack` when the resource count is known only at runtime.

### 3.4. Using `using` in C#

```csharp
using (var stream = File.OpenRead(path))
{
    Process(stream);
}
```

Or use `using var` declarations so resources are disposed when leaving the current scope. These language constructs make resource lifecycles explicit in program structure.

## 4. Distinguishing Closing a Resource from Returning It to a Pool

Ending usage does not always destroy the underlying physical resource.

For instance, when borrowing a database connection from a connection pool:

1. The application requests an available connection.
2. The pool lends a connection for the duration of the operation.
3. The repository executes queries or a transaction.
4. Calling `close()` on the pooled connection wrapper typically returns the connection to the pool for reuse.
5. The pool decides when physical connections are closed, refreshed, or evicted.

Hence, `close()` on a pooled connection means **ending the borrow lease**, not necessarily closing the physical socket. Consumers must still invoke `close()` so the pool knows the connection is available again.

Never store a connection in a singleton or shared service field. Connections should be borrowed for the scope of the transaction or operation that needs them and returned immediately when work finishes.

## 5. Ownership When Passing Resources Across Components

When passing a resource across an API boundary, specify whether the parameter is borrowed or transferred.

### 5.1. APIs That Borrow Resources

If a method only reads a stream owned by the caller, the contract should state clearly that the method does not close the stream:

```java
void importData(InputStream input) {
    // Read data; do not close input because the caller owns it.
    parse(input);
}
```

The caller retains cleanup responsibility:

```java
try (InputStream input = Files.newInputStream(path)) {
    importer.importData(input);
}
```

### 5.2. APIs That Take Ownership

If an API takes ownership of a resource, the contract must specify when the caller can no longer use or close it. In Java, you can design a factory or wrapper object responsible for managing `close()`.

Do not leave ownership to be guessed from parameter names. API documentation, method names, and type design should make cleanup ownership unmistakable to consumers.

## 6. Using `finally` for Resources Without Automatic Scope Constructs

For resources without language-level scope support, use `try/finally`:

```java
Lock lock = lockProvider.lockFor(key);
lock.lock();
try {
    updateState();
} finally {
    lock.unlock();
}
```

Because `unlock()` sits inside `finally`, it runs even if `updateState()` throws an exception. Ensure `unlock()` is called only if `lock()` succeeded and the current thread actually holds the lock. For complex lock APIs, an `AutoCloseable` guard can enable `try-with-resources`.

Example guard:

```java
final class LockGuard implements AutoCloseable {
    private final Lock lock;

    LockGuard(Lock lock) {
        this.lock = lock;
        this.lock.lock();
    }

    @Override
    public void close() {
        lock.unlock();
    }
}
```

Usage:

```java
try (LockGuard ignored = new LockGuard(lock)) {
    updateState();
}
```

Guards keep acquisition and release within the same lexical scope. However, avoid wrappers that obscure lock-ownership conditions or cannot guarantee that only the acquiring thread releases the lock.

## 7. Handling Exceptions During Cleanup

Cleanup itself can fail. For example, writing data may throw a primary error while closing the stream throws another. Preserve the original error so callers see the root cause.

In Java `try-with-resources`, an exception thrown inside the block remains the primary exception, while an exception from `close()` is attached as a suppressed exception. This prevents losing the initial error.

If writing `finally` manually, avoid letting cleanup errors overwrite processing errors unintentionally. Clarify:

- Should a cleanup failure mark the main operation as failed?
- Can cleanup be retried safely?
- Should metrics/logs alert on unreleased resources?
- Should both processing and cleanup errors be preserved for diagnostics?

Never silently swallow all exceptions in `close()`. Cleanup failures often indicate issues in pools, filesystems, or runtimes that operators must observe.

## 8. Releasing Resources in Asynchronous Processing

Resource lifecycles grow trickier when work runs asynchronously. Resources must live long enough for the task to finish, yet still be released if the task fails or is cancelled.

Unsafe example:

```java
InputStream input = Files.newInputStream(path);
executor.submit(() -> process(input));
input.close(); // May close before the worker finishes reading.
```

The task may start after the stream has already been closed. The safe approach lets the task own the usage scope:

```java
Future<?> task = executor.submit(() -> {
    try (InputStream input = Files.newInputStream(path)) {
        process(input);
    } catch (IOException ex) {
        throw new UncheckedIOException(ex);
    }
});
```

If callers need to cancel tasks, coordinate cancellation with cleanup. Cancelling a `Future` does not automatically guarantee internal resources close immediately; tasks must check interruption/cancellation and pass through `finally` or scope cleanup. For sockets or streams blocked on I/O, closing the resource may be required to unblock the operation per the ownership contract.

Key guidelines:

- Tasks should own resources they open and close them upon completion.
- When callers pass resources into tasks, specify whether the caller or task holds ownership and when transfer occurs.
- Never return from an async method while uncoordinated synchronous cleanup still runs.
- For async resource leases or transactions, use abstractions that clearly represent completion and close timing.
- Test success, exception, timeout, and cancellation paths.

## 9. Subscriptions, Listeners, and Callbacks Also Have Lifecycles

Files and connections are not the only resources needing cleanup. Registering a listener or subscription usually returns an unsubscribe handle:

```java
Subscription subscription = eventBus.subscribe(OrderPlaced.class, this::handle);
```

If a component no longer needs events yet fails to unsubscribe, the publisher retains a reference to the callback. That can pin entire object graphs in memory, causing memory leaks or invoking callbacks on destroyed components.

Bind subscriptions to component lifecycles:

```java
final class OrderPanel implements AutoCloseable {
    private final Subscription subscription;

    OrderPanel(EventBus eventBus) {
        this.subscription = eventBus.subscribe(
            OrderPlaced.class, this::refresh
        );
    }

    private void refresh(OrderPlaced event) {
        // Update UI...
    }

    @Override
    public void close() {
        subscription.unsubscribe();
    }
}
```

When the panel is removed from view, its owner calls `close()` to unsubscribe. The same pattern applies to event listeners, timers, scheduled tasks, file watchers, and callbacks registered with external systems.

## 10. Request-Scoped and Transaction-Scoped Resources

A web request can open several resources: transactions, database connections, upload streams, or locks. Scope these resources strictly to the operations that require them.

For example, a transaction must end with commit or rollback:

```java
void updateOrderAndInventory(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try {
            updateOrder(connection);
            updateInventory(connection);
            connection.commit();
        } catch (SQLException | RuntimeException ex) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                ex.addSuppressed(rollbackError);
            }
            throw ex;
        }
    }
}
```

In real implementations, this illustration would need additional JDBC rollback/close error handling. A framework transaction manager is usually preferable because it consistently manages commits, rollbacks, exceptions, and returning connections to the pool.

Never keep a transaction open while waiting for user input or slow network services. Long transactions hold connections and locks, raising contention and hurting throughput for other requests. Scope transactions strictly around atomic units of work.

## 11. Shared and Reusable Resources

Some resources are created once and reused, such as connection pools, thread pools, or pooled HTTP clients. Reusability does not mean every consumer may close the underlying shared resource.

- The container or application runtime typically owns pools and closes them at application shutdown.
- Requests borrow connections from the pool and return them after each operation.
- Services may share a thread-safe HTTP client across the application lifecycle.
- Individual response bodies or streams returned by an HTTP client may still require closing by consumers per contract.

Clearly separate the pool owner from lease borrowers. If one request closes a shared pool, all other requests can fail immediately. Conversely, failing to return leases can exhaust the pool.

## 12. Do Not Rely on Finalizers or Non-Deterministic Cleanup

Never rely on finalizers, non-deterministic destructors, or garbage collection to release resources that should be returned promptly. Those mechanisms may run late, never run before process exit, or execute in unpredictable order.

Use deterministic runtime/language cleanup constructs: `try-with-resources`, `using`, context managers, `defer`, RAII, or `close`/`dispose` APIs with clear ownership. Even when a finalizer or cleaner exists as a last-resort safety net, it never replaces closing resources on primary code paths.

## 13. Process for Designing Resource Lifecycles

When a component uses external resources, follow these steps:

1. **Identify the resource type.** File, connection, lock, transaction, stream, subscription, task, or native handle?
2. **Identify the owner.** Which component creates, leases, or takes ownership?
3. **Define the usage scope.** Method, request, transaction, task, session, or application lifetime?
4. **Define termination events.** Completion, failure, timeout, cancellation, component unmount, or application shutdown?
5. **Pick deterministic cleanup.** Scope-based constructs, `finally`, `close`/`dispose`, cancellation handlers, or lifecycle hooks.
6. **Clarify borrow vs. transfer.** How long may consumers use the resource, and may they close it?
7. **Handle cleanup failures.** Preserve the primary error, log/observe cleanup errors, and determine whether retries are safe.
8. **Test all exit paths.** Success, exceptions, early returns, timeouts, cancellation, and repeated cleanup.
9. **Monitor resources.** Track active leased connections, file descriptors, subscriptions, lock waits, and hold durations.

## 14. Testing Resource Release

Do not test business outcomes alone. Verify resources are released at the right time by the right owner.

1. **Success path test:** confirm `close`/`dispose` is called after processing completes.
2. **Exception path test:** throw an error inside the scope and verify cleanup still runs.
3. **Early return test:** ensure every exit branch passes through cleanup.
4. **Cleanup failure test:** verify the primary error is preserved and cleanup errors are observed.
5. **Ownership test:** borrowers do not close caller-owned resources; owners close once or cleanup is safe on repeated calls per contract.
6. **Pool test:** connections return to the pool after operations and are not held across unrelated waits.
7. **Cancellation test:** cancelled tasks still release streams, locks, or subscriptions as designed.
8. **Lifecycle test:** components unsubscribe on unmount; applications close pools/clients at shutdown.

Fake resources counting `close()` calls work well for unit tests. However, verifying that pools reclaim connections, locks release, or OS file descriptors close properly requires integration tests or runtime resource checks in an appropriate environment.

## 15. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Opening resources and closing only at the end of the happy path | Exceptions or early returns leak resources | Use `try-with-resources`, `using`, context managers, or `finally` |
| Leaving stream ownership ambiguous | Premature close or leaks | Specify borrowed vs. transferred in the contract |
| Storing connections in singleton fields | Shared misuse or pool exhaustion | Borrow connections scoped to transactions/operations |
| Closing a shared pool from a consumer | Breaks resources for all other consumers | Container owns the pool; consumers only return leases |
| Running cleanup only on successful requests | Cancellation/timeouts leak resources | Bind cleanup to every exit path and cancellation |
| Failing to tie `unsubscribe` to component lifecycle | Publishers retain callbacks and object graphs | Unsubscribe when components end their lifecycle |
| Relying on garbage collection to close files/sockets | Non-deterministic cleanup timing | Use deterministic release mechanisms |
| Swallowing exceptions during cleanup | Masks system issues or leaked resources | Preserve primary errors and record cleanup failures |

## 16. Self-Assessment Checklist

- Does every resource have a clearly defined owner?
- Are acquisition and cleanup placed within an easily observable scope?
- Do success, exception, early return, and cancellation paths all perform cleanup?
- Do consumers know whether they are borrowing or taking ownership of a resource?
- Are pooled connections returned promptly and pools closed only by their owner?
- Are locks, transactions, and subscriptions terminated per their respective lifecycles?
- Do async tasks hold resources long enough and release them on cancellation?
- Are cleanup failures handled without losing primary errors?
- Are there tests verifying timely release and guarding against premature closing?

## Conclusion

Resource release must align with usage lifecycles and explicit ownership. Owners are responsible for closing or returning resources; borrowers use them only within contract boundaries. Constructs such as `try-with-resources`, `using`, context managers, RAII, and `finally` ensure deterministic cleanup across both success and failure paths. For pools, transactions, async tasks, and subscriptions, coordinate cleanup with lifecycle events, cancellation, and concurrency. Placing acquisition, usage, and release inside clear boundaries minimizes leaks, prevents premature closes, and removes hidden temporal dependencies.
