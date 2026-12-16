# Defining Ownership and Releasing the Old Implementation After Switching

## Why Ownership Must Be Defined

In the **Bridge** pattern, an abstraction holds a reference to an `Implementor` interface. When an implementation must be replaced at runtime, the abstraction can switch its reference from the current concrete implementor to a new object. Assigning the new reference is straightforward; the hard part is determining who is responsible for releasing the old implementation and when it is safe to release it.

A concrete implementor might just be a stateless object, or it might hold sockets, sessions, threads, files, connection pools, or native resources. If closed too early, an in-flight call using the old implementation can fail. If never closed, resources can leak. If an implementation shared with other objects is closed, callers sharing it can break.

Therefore, before writing `replaceImplementation`, three things must be settled:

1. **Who owns the implementation?** Is the abstraction responsible for closing it, or does it merely borrow an object managed by another component?
2. **When does the old implementation have no remaining users?** In-flight calls must be allowed to finish before closing.
3. **What happens if closing fails?** Is the new implementation already active, and to whom is the cleanup error reported?

Ownership is part of the lifecycle contract. Never infer that an object passed into a constructor is automatically owned by the abstraction.

## Owned vs. Borrowed Implementations

There are two fundamental models:

| Model | Meaning | Closing responsibility |
| --- | --- | --- |
| **Owned** | The abstraction receives ownership of the implementation and manages its lifecycle. | The abstraction closes the implementation upon replacement or when the abstraction itself is closed. |
| **Borrowed** | The abstraction only borrows an implementation owned by another component. | The external owner closes the implementation; the abstraction does not close it itself. |

For example, a `FileRenderer` that opens a dedicated file for one document and was created solely for that document can be owned. A `SharedRenderer` managed at the application level and used by many documents should typically be borrowed by each document.

The borrowed model requires the external owner to outlive all objects borrowing the implementation. If the owner closes a shared renderer while a document is still using it, the lifecycle contract is violated. Conversely, an abstraction must not close a borrowed renderer merely because it stops using that object.

Do not scatter an ambiguous boolean like `shouldClose` across the codebase. Express ownership as an explicit type, document the contract, and inspect it in the single place that manages replacement.

## Safe Implementation Replacement Sequence

A replacement workflow must ensure the new implementation is attached before the old implementation is released, while guaranteeing no calls are still running on the old object.

General workflow:

1. Receive the new implementation along with ownership information.
2. Wait for operations currently using the existing implementation to finish.
3. Verify that the abstraction is not closed and the new implementation is valid.
4. Switch the bridge reference to the new implementation.
5. If the old implementation is owned and does not have the same identity as the new implementation, close the old implementation.
6. If closing the old implementation fails, report a cleanup error while keeping the new implementation as the active one.

```mermaid
sequenceDiagram
    participant C as Caller
    participant A as Bridge abstraction
    participant N as New implementor
    participant O as Old implementor
    C->>A: replaceImplementation(N, ownership)
    A->>A: Wait for in-flight calls
    A->>A: Validate state and ownership
    A->>A: Set current = N
    alt Old implementor is owned
        A->>O: close()
        O-->>A: closed or cleanup error
    else Old implementor is borrowed
        Note over A,O: Leave lifecycle to external owner
    end
    A-->>C: replacement result
```

This ordering has an important consequence: if `close()` on the old implementation throws an error after the bridge reference has already been switched, the replacement is already committed. The caller must know the new implementation is active even though cleaning up the old object failed. Do not silently roll back to the old implementation, because it may already be partially closed or in an unreliable state.

## Java Example: Managing Ownership and Replacement

The example below uses a document abstraction and two renderers. `SessionRenderer` simulates an implementation with resources that must be released; `PrefixRenderer` is a simple implementation. `BridgeDocument` accepts a `RendererBinding` pairing a renderer with ownership.

```java
import java.util.Objects;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public class BridgeImplementationReplacementExample {
    interface Renderer extends AutoCloseable {
        String render(String content);

        // Contract specifies that close declares no checked exceptions.
        @Override
        void close();
    }

    enum Ownership {
        OWNED,
        BORROWED
    }

    static final class RendererBinding {
        private final Renderer renderer;
        private final Ownership ownership;

        private RendererBinding(Renderer renderer, Ownership ownership) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
            this.ownership = Objects.requireNonNull(ownership, "ownership");
        }

        static RendererBinding owned(Renderer renderer) {
            return new RendererBinding(renderer, Ownership.OWNED);
        }

        static RendererBinding borrowed(Renderer renderer) {
            return new RendererBinding(renderer, Ownership.BORROWED);
        }

        Renderer renderer() {
            return renderer;
        }

        Ownership ownership() {
            return ownership;
        }
    }

    static final class ImplementationCleanupException extends RuntimeException {
        ImplementationCleanupException(String message, RuntimeException cause) {
            super(message, cause);
        }
    }

    static final class PrefixRenderer implements Renderer {
        private final String prefix;

        PrefixRenderer(String prefix) {
            this.prefix = Objects.requireNonNull(prefix);
        }

        @Override
        public String render(String content) {
            return prefix + content;
        }

        @Override
        public void close() {
            // Holds no resources; close is a no-op.
        }
    }

    static final class SessionRenderer implements Renderer {
        private final String sessionName;
        private boolean closed;

        SessionRenderer(String sessionName) {
            this.sessionName = Objects.requireNonNull(sessionName);
        }

        @Override
        public synchronized String render(String content) {
            if (closed) {
                throw new IllegalStateException("renderer is closed");
            }
            return "[" + sessionName + "] " + content;
        }

        @Override
        public synchronized void close() {
            if (closed) {
                return;
            }
            closed = true;
            System.out.println("Released renderer session: " + sessionName);
        }
    }

    static final class BridgeDocument implements AutoCloseable {
        private final ReentrantReadWriteLock lock =
                new ReentrantReadWriteLock();
        private RendererBinding current;
        private boolean closed;

        BridgeDocument(RendererBinding initialBinding) {
            current = Objects.requireNonNull(initialBinding, "initialBinding");
        }

        public String render(String content) {
            lock.readLock().lock();
            try {
                ensureOpen();
                // Renderer must support concurrent calls,
                // or synchronize itself if it holds mutable state.
                return current.renderer().render(content);
            } finally {
                lock.readLock().unlock();
            }
        }

        public void replaceImplementation(RendererBinding next) {
            Objects.requireNonNull(next, "next");
            lock.writeLock().lock();
            try {
                ensureOpen();
                RendererBinding previous = current;

                if (previous.renderer() == next.renderer()) {
                    if (previous.ownership() != next.ownership()) {
                        throw new IllegalArgumentException(
                                "ownership cannot change for the same renderer instance");
                    }
                    return;
                }

                // Commit the new implementation before cleaning up the old one.
                current = next;

                if (previous.ownership() == Ownership.OWNED) {
                    try {
                        previous.renderer().close();
                    } catch (RuntimeException ex) {
                        // Replacement is already committed; do not restore the old renderer.
                        throw new ImplementationCleanupException(
                                "new renderer is active, but old renderer cleanup failed", ex);
                    }
                }
            } finally {
                lock.writeLock().unlock();
            }
        }

        private void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("document is closed");
            }
        }

        @Override
        public void close() {
            lock.writeLock().lock();
            try {
                if (closed) {
                    return;
                }

                closed = true;
                RendererBinding last = current;
                if (last.ownership() == Ownership.OWNED) {
                    try {
                        last.renderer().close();
                    } catch (RuntimeException ex) {
                        throw new ImplementationCleanupException(
                                "document is closed, but renderer cleanup failed", ex);
                    }
                }
            } finally {
                lock.writeLock().unlock();
            }
        }
    }

    public static void main(String[] args) {
        Renderer sharedRenderer = new PrefixRenderer("shared: ");

        try (BridgeDocument document = new BridgeDocument(
                RendererBinding.owned(new SessionRenderer("session-A")))) {
            System.out.println(document.render("first document"));

            // Old owned renderer is closed after the new renderer is attached.
            document.replaceImplementation(
                    RendererBinding.owned(new SessionRenderer("session-B")));
            System.out.println(document.render("after replacement"));

            // Session-B is closed; sharedRenderer is borrowed so it is not closed.
            document.replaceImplementation(
                    RendererBinding.borrowed(sharedRenderer));
            System.out.println(document.render("using shared renderer"));
        }

        // External owner closes the borrowed renderer after all borrowers finish.
        sharedRenderer.close();
    }
}
```

### What Guarantees Safe Replacement?

`render()` acquires the read lock for the entire duration of calling the renderer. `replaceImplementation()` and `close()` acquire the write lock. The write lock is granted only once calls holding the read lock finish, so the old renderer is not closed while a `render()` call through `BridgeDocument` is still running. After replacement, new calls see the new binding.

The read lock permits multiple concurrent `render()` calls. Consequently, a renderer shared through `BridgeDocument` must support concurrent invocation or synchronize itself. `SessionRenderer` in the example synchronizes its methods because it holds mutable state. To allow non-thread-safe implementations without internal synchronization, use an exclusive lock for both render and replace; in return, all renders become serialized.

`RendererBinding` expresses ownership right at the wiring point. When replacing an owned binding with another binding, the abstraction closes the old renderer. When replacing a borrowed binding, the abstraction simply drops the reference and leaves close timing to the external owner. When closing `BridgeDocument`, only a current renderer with `OWNED` ownership is closed.

## Important Rules on Ownership

### Do Not Close a Shared Implementation

If two abstractions hold the same renderer, neither abstraction can treat itself as the sole owner. You can use an application-level owner, a dependency injection container, or a shared lifecycle manager. The abstractions merely borrow that renderer.

If you need to track the number of borrowers and auto-close when none remain, use a dedicated reference-tracking or lease mechanism with explicit rules. Do not improvise reference counting with an ad-hoc counter inside individual Bridges.

### Do Not Double-Close Due to Same Identity

If the new implementation is the exact same object as the current implementation, do not close it as if it were an old discarded implementation. The example checks identity with `==`, not `equals()`, because two distinct renderers might be value-equal yet still own separate resources.

The example rejects changing ownership for the same instance. If ownership must be transferred between two components, perform an explicit transfer operation where the new owner confirms taking on closing responsibility.

### Never Assume Close Always Succeeds

`close()` can fail due to flush errors, socket closure failures, native handle release failures, or provider operations. Cleanup errors must be logged and reported per contract. If replacement has already committed, the new implementation remains active. Callers should not instantiate a second renderer and replace again merely because closing the old renderer failed.

### Ownership Transfer Must Be Explicit

If a factory creates an implementation and hands it to an abstraction as owned, the factory must no longer close or use it outside the contract. If the abstraction receives it as borrowed, the factory or container retains responsibility for closing it. One object should never have two independent owners both believing they must release it.

## Replacement Cases to Handle

| Scenario | Expected behavior |
| --- | --- |
| Replace owned with owned | Attach the new implementation, wait for in-flight calls to finish, then close the old implementation. |
| Replace owned with borrowed | Attach the borrowed implementation, then close the previous owned implementation. |
| Replace borrowed with owned | Attach the new implementation; do not close the old borrowed implementation. The external owner still manages it. |
| Replace borrowed with borrowed | Only swap the reference; close neither the old nor the new object. |
| Pass the same instance with the same ownership | No-op. |
| Pass the same instance with different ownership | Reject or perform a separately defined ownership-transfer operation. |
| Closing old implementation fails after switching | Report a cleanup error; the new implementation remains active. |
| Close the abstraction | Wait for running operations; close the current implementation only if owned. |
| Replace implementation after the abstraction is closed | Reject the operation. |

## Testing Ownership and Lifecycle

Use fake renderers with counters for `render()` and `close()` calls to test behavior without opening real sockets or files.

| Test case | What to verify |
| --- | --- |
| Replace owned A with owned B | A is closed exactly once; B becomes the active implementation. |
| Replace borrowed A with owned B | A is not closed; B is closed on the next replacement or when closing the abstraction. |
| Replace owned A with borrowed B | A is closed; B is not closed by the abstraction. |
| Replace with the same instance and same ownership | `close()` is not called and the binding does not change. |
| Replace with the same instance and different ownership | Contract error is raised; the instance remains intact. |
| Render in flight when replacement is requested | Closing A happens only after rendering via A finishes. |
| A's `close()` fails after B is attached | Caller receives cleanup exception; subsequent renders use B. |
| Close abstraction holding a borrowed renderer | Borrowed renderer stays open; external owner can keep using it. |
| Render or replace after abstraction is closed | Operation is rejected according to contract. |

For concurrency tests, use latches or barriers to hold a render call in progress, then request implementation replacement from another thread. Verify that `close()` on the old implementation has not been called until the render call completes. Avoid using `Thread.sleep()` to guess ordering because results easily depend on machine speed.

## Common Design Mistakes

- **Always closing the old implementation:** can accidentally close borrowed or shared objects. Check ownership before calling `close()`.
- **Never closing the old implementation:** easily leaks sessions, files, or connections. Define the owner and when usage ends.
- **Swapping the field and closing immediately while calls are still running:** can break operations using the old implementation. Use locks, leases, or a drain mechanism to wait for calls to finish.
- **Closing the new implementation when old cleanup fails:** can leave the abstraction without a valid backend. Separate replacement commit state from cleanup status.
- **Letting both abstraction and container close the same instance:** causes double-close and hard-to-trace lifecycle bugs. Designate a single owner.
- **Using `equals()` to identify the same implementation:** may skip closing a different object just because two objects are value-equal. Use identity when identifying the same instance.
- **Failing to define state after the abstraction is closed:** callers might keep rendering against released resources. Reject operations after close.

## Checklist Before Implementing Runtime Replacement

1. Each binding explicitly records whether the implementation is `OWNED` or `BORROWED`.
2. Exactly one component holds final responsibility for each resource.
3. The abstraction waits for in-flight calls before closing the old implementation.
4. The new implementation is validated before committing the replacement.
5. The same instance is never closed while still held as the active implementation.
6. Cleanup errors are reported clearly without misrepresenting which implementation is active.
7. Closing the abstraction releases the current implementation only if the abstraction owns it.
8. Tests cover owned, borrowed, same identity, cleanup failure, and concurrent replacement.

Bridge lets implementation strategies change independently of the abstraction, yet replaceability is only safe when lifecycles are also designed. Defining clear ownership, waiting for active calls to finish, and handling cleanup errors let an abstraction switch backends without closing resources prematurely or leaving old implementations alive indefinitely.
