# Managing Backend Resource Lifecycles with AutoCloseable When Appropriate

## Why Does Bridge Need Resource Lifecycle Management?

In the **Bridge** pattern, the abstraction holds a reference to the `Implementor` interface and delegates underlying operations through that interface. A ConcreteImplementor may be a plain Java object holding no external resources, or it may open a socket, hold a login session, own a stream, native handle, or a connection to a device.

When a backend holds resources, creating a new object is only half the job. The application must also determine who closes the resource, when it is closed, and how to handle errors during release. If closed too early, an in-flight operation may fail. If not closed, the application may leak sockets, file descriptors, or connection sessions. If the abstraction closes a shared implementation, other clients may be affected.

Java provides the `AutoCloseable` interface to represent objects with an explicit termination lifecycle. The *try-with-resources* mechanism automatically calls `close()` when exiting the block, even if the block body throws an exception. However, not every `Implementor` needs to implement `AutoCloseable`. You should add close capability only when the object actually owns resources or has a meaningful lifecycle-termination operation.

After this lesson, you will be able to:

- Identify which backends require resource lifecycle management and which do not.
- Use `AutoCloseable` and try-with-resources appropriately in a Bridge design.
- Distinguish an owned implementation from a borrowed implementation.
- Avoid accidentally closing shared resources or closing while operations are still running.
- Design `close()` behavior, exception handling, and resource release testing.
- Choose where the responsibility for closing resources belongs: concrete implementor, abstraction, or an external lifecycle manager.

## Determining Who Owns the Resource

Before adding `AutoCloseable`, answer: **which object created or received ownership of the resource, and which object only uses it?**

| Scenario | Usually Appropriate Ownership | Termination Responsibility |
| --- | --- | --- |
| ConcreteImplementor opens a socket itself and holds it for the entire session | ConcreteImplementor owns the socket | ConcreteImplementor closes the socket in `close()`. |
| ConcreteImplementor receives a shared connection pool from the container | Container owns the pool; implementor only borrows it | Container closes the pool; implementor does not close the shared pool. |
| Abstraction creates a dedicated ManagedImplementor solely for itself | Abstraction owns the implementation | Abstraction closes the implementation when finished or replaced. |
| Abstraction receives an application-managed implementation | Application owns it; abstraction borrows it | Composition root or lifecycle manager closes it after all borrowers finish. |
| A method opens a temporary file, reads it, and returns the result | Method owns the temporary file handle | Use try-with-resources directly inside the method. |

Ownership must have one clear owner. If both the abstraction and the dependency injection container think they must close the same connection pool, a double-close can occur. If both assume the other will close it, the resource will leak.

A practical rule:

- **Owned:** the component that creates or receives ownership is responsible for releasing it.
- **Borrowed:** the component only uses the resource and does not release that resource itself.
- **Shared:** multiple borrowers use it concurrently or sequentially; an external owner manages the lifecycle after borrowers finish.

Do not infer ownership merely from an object being passed into a constructor. Constructor injection describes how a dependency is received, not who must close that dependency.

## Not Every Implementor Must Be AutoCloseable

Suppose `Device` describes power and volume operations. An in-memory simulated device may hold no resources that need closing. A network device, however, holds a long-lived connection.

There are two common design approaches:

1. Keep the `Device` interface small, describing only the Bridge behavior. Implementations that hold resources additionally implement a lifecycle-management interface.
2. Have `Device` extend `AutoCloseable` if every implementation has a valid termination operation and the shared contract truly requires clients to close them.

When network devices and in-memory devices have different needs, the first approach avoids forcing simple implementations to have empty `close()` methods.

Example:

~~~java
interface Device {
    void powerOn();
    void powerOff();
    boolean isPoweredOn();
}

// Optional capability for implementations that own resources.
interface ManagedDevice extends Device, AutoCloseable {
    @Override
    void close() throws java.io.IOException;
}
~~~

`ManagedDevice` represents a device that both satisfies the Bridge contract and has a lifecycle that must be terminated. A plain `Device` has no closing obligation. An abstraction can work with both types, but may only close one when it has confirmed ownership.

If all backends in the system own resources and clients must close them through the same contract, you can declare `interface Device extends AutoCloseable`. In that case, `close()` is part of the API and each implementation must implement the semantics properly. Choose based on actual lifecycle needs, not the desire to make the class diagram uniform.

## ConcreteImplementor Manages Its Own Resources

When a concrete implementor opens a socket or session itself, it should know how to close the resource. The abstraction should not know socket, protocol, or vendor library details.

The example below models a network TV holding a connection throughout its lifecycle. `NetworkTelevision` owns `DeviceConnection` and implements `ManagedDevice`.

~~~java
import java.io.IOException;
import java.util.Objects;

interface Device {
    void powerOn() throws IOException;
    void powerOff() throws IOException;
    boolean isPoweredOn();
}

interface ManagedDevice extends Device, AutoCloseable {
    @Override
    void close() throws IOException;
}

interface DeviceConnection extends AutoCloseable {
    void send(String command) throws IOException;

    @Override
    void close() throws IOException;
}

final class NetworkTelevision implements ManagedDevice {
    private final DeviceConnection connection;
    private boolean poweredOn;
    private boolean closed;

    NetworkTelevision(DeviceConnection connection) {
        this.connection = Objects.requireNonNull(connection, "connection");
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("device is closed");
        }
    }

    @Override
    public synchronized void powerOn() throws IOException {
        ensureOpen();
        connection.send("POWER_ON");
        poweredOn = true;
    }

    @Override
    public synchronized void powerOff() throws IOException {
        ensureOpen();
        connection.send("POWER_OFF");
        poweredOn = false;
    }

    @Override
    public synchronized boolean isPoweredOn() {
        ensureOpen();
        return poweredOn;
    }

    @Override
    public synchronized void close() throws IOException {
        if (closed) {
            return;
        }

        // Reject new operations before releasing the resource.
        closed = true;
        connection.close();
    }
}
~~~

In the example, `NetworkTelevision` owns the connection because it receives a connection dedicated to its session. When the device is closed, the connection is also closed. The `closed` state ensures subsequent `close()` calls do not close the connection again; other operations are rejected after the device is closed.

If `connection.close()` throws `IOException`, the object remains in the closed state and does not accept new operations. This is a terminal-close policy: the caller receives the cleanup error, while the object does not attempt to reuse a connection in an unknown state. If the system needs to retry releasing the resource, explicitly design `CLOSING`/`CLOSE_FAILED` states and retry rules; do not automatically re-invoke a close operation without knowing whether the backend is safe to retry.

Using `synchronized` in the example protects the class's simple state. It does not replace overall lifecycle design: if a call is waiting on long I/O, `close()` must also wait for the monitor. For backends with asynchronous operations or long I/O, appropriate cancellation, timeout, or drain mechanisms matching the protocol are required.

If the constructor opens the connection internally instead of receiving an already created connection, the constructor must handle partial initialization failures itself. For example, if opening the socket succeeds but authentication fails, the constructor must close the socket before throwing the error to avoid leaking the resource. You can use local variables and try-with-resources during initialization and transfer ownership only after every step succeeds.

## Using try-with-resources at the Composition Root

If the application owns the concrete implementor, the initialization site can open and close it using try-with-resources. The remote only uses it through the interface.

~~~java
public final class RemoteApplication {
    public static void main(String[] args) throws java.io.IOException {
        try (NetworkTelevision television =
                     new NetworkTelevision(createConnection());
             RemoteControl remote = RemoteControl.borrowing(television)) {
            remote.turnOn();
            remote.turnOff();
        }
        // NetworkTelevision.close() closes the connection when exiting the block.
    }

    private static DeviceConnection createConnection() {
        // Replace with a real connection implementation in the application.
        return new DeviceConnection() {
            @Override
            public void send(String command) { }

            @Override
            public void close() { }
        };
    }
}
~~~

In the example above, `NetworkTelevision` owns the connection. Try-with-resources closes the device; the device closes the connection. There is no need to close the connection again in the caller because ownership was transferred to the device.

If the caller still needs to use the connection after the device finishes, the device should not assume ownership. Pass a borrowed connection and clearly document who closes it. You can separate two constructors or factory methods such as `owning(connection)` and `borrowing(connection)` to avoid an ambiguous boolean.

## When Should the Abstraction Implement AutoCloseable?

There are two different cases:

- The abstraction **owns** the implementor and must close it when the abstraction finishes. In this case, the abstraction can implement `AutoCloseable` and delegate closing to the implementor.
- The abstraction only **borrows** the implementor. In this case, closing the abstraction must not close the backend. The abstraction might not need to implement `AutoCloseable`, or it may implement it to terminate its own state while leaving the borrowed dependency untouched.

If an abstraction class can accept both owned and borrowed backends, the ownership contract must be explicitly expressed. Do not let a `close()` method sometimes close the backend and sometimes not based on an undocumented convention.

The example below uses two self-explanatory factory methods. `RemoteControl.owning` accepts only `ManagedDevice`; `RemoteControl.borrowing` accepts any `Device` without closing the dependency.

~~~java
import java.io.IOException;
import java.util.Objects;

final class RemoteControl implements AutoCloseable {
    private final Device device;
    private final ManagedDevice ownedResource;
    private boolean closed;

    private RemoteControl(Device device, ManagedDevice ownedResource) {
        this.device = Objects.requireNonNull(device, "device");
        this.ownedResource = ownedResource;
    }

    static RemoteControl owning(ManagedDevice device) {
        Objects.requireNonNull(device, "device");
        return new RemoteControl(device, device);
    }

    static RemoteControl borrowing(Device device) {
        return new RemoteControl(device, null);
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("remote is closed");
        }
    }

    public void turnOn() throws IOException {
        ensureOpen();
        device.powerOn();
    }

    public void turnOff() throws IOException {
        ensureOpen();
        device.powerOff();
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }

        // Mark closed first to reject new operations during cleanup.
        closed = true;

        if (ownedResource != null) {
            ownedResource.close();
        }
    }
}
~~~

Usage:

~~~java
// Remote owns the device: closing remote closes the device.
try (RemoteControl remote =
             RemoteControl.owning(openNetworkTelevision())) {
    remote.turnOn();
}

// Remote only borrows the device: external owner closes the device.
try (NetworkTelevision sharedTelevision = openNetworkTelevision();
     RemoteControl remote = RemoteControl.borrowing(sharedTelevision)) {
    remote.turnOn();
}
// Closed in reverse order: remote finishes first, then the owner closes the TV.
~~~

In this example, `RemoteControl.close()` also uses a terminal-close policy: the remote marks itself closed before delegating cleanup. If `ownedResource.close()` throws `IOException`, the error propagates to the caller and the remote accepts no further operations; it does not automatically retry closing on a subsequent `close()` call. A cleanup retry policy, if needed, must be designed separately according to the backend's retry capabilities.

In the second example, the declaration order of resources in try-with-resources matters: Java closes them in reverse order of opening. The borrowed remote finishes before the TV is closed by its owner. If multiple remotes borrow the same device, the owner must wait for all borrowers to finish.

The example above demonstrates ownership, but a multi-threaded application needs additional synchronization so that no `turnOn()` operation runs concurrently with `close()`. Do not treat a simple `closed` boolean as sufficient for all concurrency models.

## Try-with-resources and Exception Handling

Try-with-resources guarantees calling `close()` when exiting the block, whether the block body completes normally or throws an exception.

~~~java
try (NetworkTelevision television =
             new NetworkTelevision(connection)) {
    television.powerOn();
    performWork();
} // close() is always called if the resource was successfully initialized.
~~~

If the block body throws an exception and `close()` also throws an exception, the exception from the block body is the **primary exception**; the closing error is attached to the *suppressed exceptions* list. This preserves the primary cause of why the operation failed while not losing the cleanup error.

You can inspect suppressed exceptions via `Throwable.getSuppressed()`. When logging, preserve both the primary exception and suppressed errors for diagnosis.

Some rules:

- Prefer try-with-resources over manual `finally` blocks when resources implement `AutoCloseable`.
- Declare resources in dependency order: a resource opened earlier is usually closed later.
- `close()` should release resources and behave safely on repeated calls if the contract allows.
- Do not catch and ignore closing errors; at minimum, propagate the error to the responsible handler or record it.
- Do not let the abstraction catch all backend exceptions and return a fake success result.
- If there are multiple dependent resources, close them in reverse order of creation to properly release dependency relationships.

`AutoCloseable.close()` may throw `Exception`, but implementations should declare the narrowest meaningful exception type, such as `IOException`. If a shared interface does not need checked exceptions, you can define a `close()` contract that throws no checked exceptions and map cleanup errors to a stable runtime error type. This decision must be consistent with the module's API.

## Closing Temporary Resources Inside a Method

Not every resource needs to live as long as the ConcreteImplementor lifecycle. If an operation only opens a file, reads data, and closes it immediately, use try-with-resources inside the implementation method.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class FileConfigurationReader {
    String readFirstLine(Path path) throws IOException {
        try (BufferedReader reader = Files.newBufferedReader(path)) {
            return reader.readLine();
        }
    }
}
~~~

Here, `FileConfigurationReader` does not necessarily need to implement `AutoCloseable` because it does not hold the reader after the method returns. The reader is created and released within the same scope.

Conversely, if ConcreteImplementor holds a socket across multiple `powerOn`, `powerOff`, or `setVolume` commands, the resource belongs to the object's lifecycle and needs an explicit close operation.

Choose the smallest scope that meets the requirements: per-operation resources are closed within the operation; per-session resources are closed when the session ends; shared resources are closed by a higher-level owner.

## Replacing Implementations and Closing the Old Backend

Bridge allows replacing implementations, but you must not close the old backend while calls are still using it. If the abstraction owns the backend, the replacement process typically consists of:

1. Creating and validating the new implementation.
2. Preventing new calls from entering the old implementation.
3. Waiting for in-flight calls to complete or canceling them according to the contract.
4. Switching the bridge reference to the new implementation.
5. Closing the old implementation if the abstraction actually owns it.
6. Clearly reporting cleanup errors if closing the old backend fails.

If the abstraction only borrows the implementation, the closing step is not the abstraction's responsibility. If the backend is shared by multiple abstractions, an explicitly designed lifecycle manager, lease, or reference-counting mechanism is required; an individual borrower cannot close a shared backend on its own.

Do not simply reassign the field to the new implementation and call `old.close()` immediately if concurrent calls are possible. Use locks, usage counting, or a drain strategy to ensure no operation still references the old backend.

## Testing Resource Lifecycles

Tests should verify not only business results but also ownership and release counts.

| Case | What to Verify |
| --- | --- |
| Closing an owned implementor | The resource is closed exactly once. |
| Closing an abstraction that owns its implementor | The abstraction delegates to `close()` exactly once. |
| Closing an abstraction that borrows its implementor | The borrowed backend remains usable. |
| Calling `close()` repeatedly | Behavior complies with the contract, typically not releasing twice. |
| Operation after close | Explicitly rejected without using the released resource. |
| Try block body throws and cleanup also fails | Primary exception is preserved; cleanup error appears in the suppressed list. |
| Constructor fails after opening a resource | The opened resource is closed before the initialization error propagates. |
| Replacing backend while an operation is running | The old backend closes only after no operation is using it. |
| Shared backend | One borrower finishing does not break the remaining borrowers. |

You can use a test double that counts close calls:

~~~java
final class CountingDevice implements ManagedDevice {
    private int closeCalls;
    private boolean on;
    private boolean closed;

    @Override
    public void powerOn() {
        ensureOpen();
        on = true;
    }

    @Override
    public void powerOff() {
        ensureOpen();
        on = false;
    }

    @Override
    public boolean isPoweredOn() {
        ensureOpen();
        return on;
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            closeCalls++;
        }
    }

    int closeCalls() {
        return closeCalls;
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("device is closed");
        }
    }
}
~~~

A test can create `RemoteControl.owning(device)`, call `close()` twice, and assert `closeCalls()` equals 1. Another test creates `RemoteControl.borrowing(device)`, closes the remote, and asserts `closeCalls()` remains 0. Afterward, the owner calls `device.close()` and verifies the resource is released.

For race conditions, use `CountDownLatch` or a barrier to hold an operation in flight while another thread requests closing. Verify that close completes only after the operation is allowed to finish. Avoid using `Thread.sleep()` to guess execution order.

## Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Every `Implementor` is forced to implement `AutoCloseable` even with no resources | Interface contains empty, meaningless operations | Use a separate capability like `ManagedDevice` when needed. |
| Abstraction always closes the backend in `close()` | Borrowed or shared backend gets closed accidentally | Express ownership explicitly and close only owned resources. |
| Failing to close backends holding sockets or sessions | Resource leaks and connection exhaustion | Designate a lifecycle owner and use try-with-resources. |
| Calling `close()` right after changing a field in a multi-threaded environment | In-flight operations on the old backend fail | Drain or wait for in-flight calls to complete. |
| Swallowing exceptions from `close()` | Unreleased resources go undetected | Report or log cleanup failures while preserving the primary exception. |
| Closing a connection pool injected from the container | Other components lose connections | Treat the pool as borrowed; the container is the owner. |
| Closing temporary resources too late | Holds files or sockets longer than necessary | Narrow the scope and use try-with-resources inside the method. |
| Constructor opens a resource then fails without cleanup | Leak during initialization | Close the opened resource before throwing the error. |

## Design and Implementation Workflow

1. **Inventory resources.** Document sockets, streams, files, sessions, threads, pools, or native handles used by the concrete implementor.
2. **Classify lifecycles.** Determine whether resources are per-operation, per-session, per-instance, or application-wide shared.
3. **Assign an owner.** Each resource has one component responsible for its final close.
4. **Choose the contract.** Keep `Implementor` small; add `AutoCloseable` or a lifecycle-management capability when needed.
5. **Write safe close logic.** Block new operations after close, release resources, and specify behavior on repeated calls.
6. **Wire ownership explicitly.** Use factories or APIs that clearly show owned/borrowed; do not rely on implicit conventions.
7. **Close in the right scope.** Use try-with-resources at the composition root or directly inside the method creating temporary resources.
8. **Handle concurrency and replacement.** Wait for or cancel in-flight operations before closing the backend.
9. **Test the lifecycle.** Verify closing exactly once, borrowed resources remain unclosed, cleanup exceptions, and constructor failures.

## Pre-Completion Checklist

- [ ] Identified which resources are owned by the concrete implementor.
- [ ] Distinguished owned, borrowed, and shared resources.
- [ ] Did not force every implementor to implement `AutoCloseable` if the contract does not need it.
- [ ] `close()` has clear semantics and behavior for repeated calls.
- [ ] Try-with-resources is used for resources with a well-defined termination scope.
- [ ] The abstraction does not accidentally close borrowed dependencies.
- [ ] Resources are released in proper order and cleanup exceptions are not swallowed.
- [ ] Backends are not closed while operations are still using them.
- [ ] Tests exist for ownership, cleanup, constructor failure, and backend replacement.

Bridge separates abstraction from implementation; `AutoCloseable` adds lifecycle termination rules for implementations that actually own resources. When ownership and closing timing are clearly defined, the abstraction can use or replace backends without leaking resources, accidentally closing shared dependencies, or breaking in-flight operations.
