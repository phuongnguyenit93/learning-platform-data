# Weighing Implementation Sharing Against Synchronization and Lifecycle Overhead

## The Problem: One Backend, Multiple Abstractions

In the **Bridge** pattern, each abstraction holds a reference to the `Implementor` interface. Through composition, multiple abstractions can share the same `ConcreteImplementor` instance. For example, a `BasicRemote` and an `AdvancedRemote` both control the same networked TV.

Sharing an implementation can reduce connection counts, memory usage, and initialization overhead. It also reflects reality when multiple control interfaces act on the same physical device. However, sharing an instance raises questions about state, concurrency, and lifecycle:

- Can multiple threads call the same instance concurrently?
- If calls mutate the same state, who guarantees ordering and consistency?
- Is lock contention overhead larger than the cost of creating separate instances?
- Who is the sole owner permitted to close the backend?
- If the backend is closed or fails, how are all abstractions using it affected?

There is no rule stating that Bridge must always share an implementation or always allocate separate instances. The decision depends on resource semantics, thread safety, and operational cost.

After this lesson, you will be able to:

- Distinguish sharing an instance from sharing an implementation class.
- Identify immutable, stateless, and stateful implementations.
- Weigh initialization savings against synchronization and contention overhead.
- Choose between sharing, per-client instances, or pooling as needed.
- Design ownership and lifecycle when multiple abstractions borrow a backend.
- Measure performance using representative loads rather than guesswork.

## Sharing an Instance Is Different From Sharing a Class

Two remotes instantiated from `AdvancedRemote` do not have to use the same device. Likewise, two devices of type `NetworkDevice` do not necessarily share one connection.

Distinguish these concepts:

| Concept | Example | What is shared |
| --- | --- | --- |
| Sharing a class | Two separately created `NetworkDevice` objects | Class code and structure; instance state is separate. |
| Sharing a single instance | `BasicRemote` and `AdvancedRemote` hold the same `Device` reference | The state and resources of that specific object. |
| Sharing an internal dependency | Multiple backends use the same connection pool | Low-level resources are shared; requires a thread-safety and ownership contract. |
| Pooling instances | Each operation borrows a connection from a pool | Instances are reused per checkout; requires proper checkout, release, and reset. |

For example, two remotes controlling the same TV should observe the same power and volume state. Conversely, two distinct TVs usually need two `NetworkDevice` instances so state and connections do not mix.

Do not treat "singleton" as a default answer for everything. Singletons widen sharing scope, making tests and lifecycles harder to isolate. Explicitly inject the instance to be shared at the composition root.

## When Can a Stateless Implementation Be Shared?

A stateless implementation retains no per-client mutable data across calls. It may hold immutable configuration and concurrency-safe dependencies.

For example, a renderer that converts shape data into a string using immutable configuration:

~~~java
interface Renderer {
    String render(String content);
}

final class PrefixRenderer implements Renderer {
    private final String prefix;

    PrefixRenderer(String prefix) {
        this.prefix = java.util.Objects.requireNonNull(prefix);
    }

    @Override
    public String render(String content) {
        return prefix + content;
    }
}
~~~

`PrefixRenderer` does not store the content of the previous render. Each call uses its own arguments and produces its own result. One instance can be shared across many abstractions provided the dependencies it uses are also safe under concurrent calls.

However, "no mutable fields" is not enough to prove thread safety. An implementation might call a non-thread-safe library, use a static buffer, or write to a shared resource. You must inspect the entire call path and all dependency contracts.

Signs favorable to sharing:

- Configuration is held in `final` fields and never modified after construction.
- Per-request data is passed via parameters or kept in local variables.
- No "last request," user state, or temporary results are saved in shared fields.
- Internal dependencies guarantee thread safety or are properly guarded.
- The object's lifetime exceeds that of all abstractions using it.

Such an implementation typically needs no lock per call. Creating one shared instance can lower allocations and initialization cost, though real savings should be measured.

## Stateful Implementations: Intentional Sharing

A stateful `ConcreteImplementor` may store power state, volume, session IDs, buffers, or protocol progress. When multiple abstractions share an instance, they observe and mutate that same state.

This may be the intended goal. If two remotes control the same physical device, they should see the same device state. Creating an independent backend for each remote could cause the in-memory model to drift from the physical device.

However, sharing state requires coordination rules:

- Reads and writes must observe consistent state.
- Multi-step operations require atomicity if steps cannot interleave.
- Never store per-remote state in a shared backend field if that state genuinely belongs to each remote.
- Never store shared state separately in each remote and assume they stay synchronized.

For instance, two `AdvancedRemote` instances each holding their own `previousVolume` can conflict when one remote mutes, the other changes volume, and the first unmutes. If mute is a shared device state, manage it in one shared place or define an explicit control policy to resolve conflicts.

## Java: Two Remotes Controlling One Stateful Backend

The following example shows a `NetworkDevice` shared between `BasicRemote` and `AdvancedRemote`. The backend uses a `ReentrantLock` to guard state and ensure each underlying command is atomic. A single owner closes the device when neither remote needs it anymore.

~~~java
import java.io.IOException;
import java.util.Objects;
import java.util.concurrent.locks.ReentrantLock;

public class BridgeSharedImplementorExample {
    interface Device {
        boolean togglePower() throws IOException;
        void increaseVolume(int step) throws IOException;
        int volume() throws IOException;
        int maxVolume();
    }

    interface DeviceConnection {
        void send(String command) throws IOException;
        void close() throws IOException;
    }

    // Stateful ConcreteImplementor that owns the connection.
    static final class NetworkDevice implements Device, AutoCloseable {
        private final DeviceConnection connection;
        private final int maxVolume;
        private final ReentrantLock lock = new ReentrantLock();

        private boolean poweredOn;
        private int currentVolume = 15;
        private boolean closed;

        NetworkDevice(DeviceConnection connection, int maxVolume) {
            this.connection = Objects.requireNonNull(connection);
            if (maxVolume <= 0) {
                throw new IllegalArgumentException("maxVolume must be positive");
            }
            this.maxVolume = maxVolume;
        }

        private void ensureOpen() {
            if (closed) {
                throw new IllegalStateException("device is closed");
            }
        }

        @Override
        public boolean togglePower() throws IOException {
            lock.lock();
            try {
                ensureOpen();
                boolean nextState = !poweredOn;
                connection.send(nextState ? "POWER_ON" : "POWER_OFF");
                poweredOn = nextState;
                return poweredOn;
            } finally {
                lock.unlock();
            }
        }

        @Override
        public void increaseVolume(int step) throws IOException {
            if (step <= 0) {
                throw new IllegalArgumentException("step must be positive");
            }

            lock.lock();
            try {
                ensureOpen();
                long requested = (long) currentVolume + step;
                int nextVolume = (int) Math.min(maxVolume, requested);

                connection.send("VOLUME " + nextVolume);
                currentVolume = nextVolume;
            } finally {
                lock.unlock();
            }
        }

        @Override
        public int volume() throws IOException {
            lock.lock();
            try {
                ensureOpen();
                return currentVolume;
            } finally {
                lock.unlock();
            }
        }

        @Override
        public int maxVolume() {
            return maxVolume;
        }

        @Override
        public void close() throws IOException {
            lock.lock();
            try {
                if (closed) {
                    return;
                }

                // Terminal-close policy: reject new operations from here on.
                closed = true;
                connection.close();
            } finally {
                lock.unlock();
            }
        }
    }

    // Bridge Abstraction.
    static abstract class RemoteControl {
        private final Device device;

        protected RemoteControl(Device device) {
            this.device = Objects.requireNonNull(device);
        }

        protected final Device device() {
            return device;
        }
    }

    static final class BasicRemote extends RemoteControl {
        BasicRemote(Device device) {
            super(device);
        }

        boolean togglePower() throws IOException {
            return device().togglePower();
        }
    }

    static final class AdvancedRemote extends RemoteControl {
        AdvancedRemote(Device device) {
            super(device);
        }

        void volumeUp() throws IOException {
            device().increaseVolume(5);
        }
    }

    public static void main(String[] args) throws IOException {
        DeviceConnection connection = openConnection();

        // NetworkDevice takes ownership of the connection.
        try (NetworkDevice sharedDevice =
                     new NetworkDevice(connection, 100)) {
            // Two abstractions borrow the same implementor instance.
            BasicRemote basicRemote = new BasicRemote(sharedDevice);
            AdvancedRemote advancedRemote = new AdvancedRemote(sharedDevice);

            basicRemote.togglePower();
            advancedRemote.volumeUp();
            basicRemote.togglePower();

            System.out.println("Volume: " + sharedDevice.volume());
        }
        // The owner closes NetworkDevice; it closes the connection exactly once.
    }

    private static DeviceConnection openConnection() {
        return new DeviceConnection() {
            @Override
            public void send(String command) {
                System.out.println("Send: " + command);
            }

            @Override
            public void close() {
                System.out.println("Connection closed");
            }
        };
    }
}
~~~

### What Does the Lock Protect?

`togglePower()` reads the state, decides the command, and updates the state within the same lock region. If the first and second remotes call simultaneously, the two state transitions execute sequentially; there is no scenario where both read the old state and both send a power-on command.

`increaseVolume(step)` also computes and updates the volume inside the same lock region. If written in the abstraction as `device.volume()` followed by `device.setVolume(current + step)`, two remotes could read the same value and overwrite each other's updates. Putting the atomic operation into the implementor contract lets the backend control state in the right place.

The lock is also used in `close()`. Thus `close()` waits for any in-flight operation holding the lock to finish, marks the device closed, and releases the connection. Subsequent commands are rejected.

This is a simple choice to illustrate consistency. If `connection.send()` has high latency, holding a lock across I/O forces other commands to wait. In a real backend, you may need a sequential command queue, actor, or dedicated executor to preserve ordering without blocking calling threads during I/O.

## Synchronization Overhead and Contention

Synchronization has a cost, yet you should not equate every lock with poor performance. An uncontended lock usually costs very little compared to network I/O or device operations. Significant overhead appears when multiple threads frequently contend for the same lock region.

Factors to consider:

| Factor | Possible consequence |
| --- | --- |
| Uncontended lock | Adds minor lock entry/exit overhead, usually negligible in I/O operations. |
| High thread contention | Threads must wait, increasing latency and reducing throughput. |
| Long critical sections | Unrelated operations are serialized. |
| I/O inside a lock | One slow call holds the lock and blocks other callers. |
| Nested locks | Risks deadlock if lock acquisition order is inconsistent. |
| Overly coarse locking | Easier to reason about safety, but reduces parallelism. |
| Overly fine locking | May protect individual fields while leaving multi-step race conditions open. |

Choose lock scope around the **invariant being protected**, not merely per field. If an operation must read, decide, and write as one unit, the lock must cover that entire unit, or the backend must provide an equivalent atomic primitive.

### Alternatives

- **Immutable/stateless implementation:** requires no internal state locking if all dependencies are also thread-safe.
- **Per-client or per-session instances:** reduces contention and isolates state, at the cost of more objects and resources.
- **Per-resource locking:** if a backend manages multiple independent devices, each device can have its own lock so distinct devices operate in parallel.
- **Concurrent data structures or atomic operations:** fits simple state and operations expressible via atomic primitives.
- **Single-thread executor or actor:** serializes commands for one device in a queue, suitable when operation ordering matters.
- **Connection pool:** lets multiple operations borrow independent connections within bounds, though requiring checkout, timeout, release, and state-reset management.

Do not pick a mechanism based on its name alone. A pool does not allow one physical device to receive two conflicting commands simultaneously; a pool only helps when the backend genuinely has multiple independent resources that can work in parallel.

## Share, Create Separate Instances, or Pool?

| Strategy | Appropriate when | Trade-offs |
| --- | --- | --- |
| Single shared instance | State or resource represents the same entity; instance is thread-safe or self-coordinating | Fewer resources and unified state, but potential contention and a single point of failure. |
| Per-client instance | State needs isolation, backend is cheap to create, or clients have separate sessions | Minimal state sharing and contention, but uses more memory/connections and may not reflect a single physical device. |
| Instance pool | Initialization is expensive, multiple independent resources exist and can be lent one at a time | Higher throughput within pool limits, but adds management, timeout, reset, and closing logic. |
| Single shared stateless instance | Immutable configuration, concurrency-safe dependencies | Usually simple and saves allocations; must still verify dependencies. |

Ask before choosing:

1. Are the abstractions controlling the **same entity** or independent entities?
2. Should state be shared to accurately reflect the domain, or isolated per client?
3. Is creating a new instance actually expensive? Does cost lie in Java objects, sockets, authentication, or hardware connections?
4. Can the backend handle multiple commands in parallel, or does the protocol require serialization?
5. Who is the owner and when is the resource closed?

If multiple remotes control the same TV, a shared stateful backend usually models the domain accurately. If each remote represents a separate TV, each TV needs its own backend. If the backend is a stateless renderer, a single shared instance usually makes sense when its dependencies are thread-safe.

## Managing Lifecycle When Multiple Abstractions Borrow a Backend

When multiple remotes hold the same implementor, individual remotes must not close it on their own. If the first remote finishes and calls `device.close()`, the second remote will fail when continuing to control the device.

An easily verifiable rule:

- The composition root or lifecycle manager creates the backend and retains ownership.
- Abstractions receive the backend as a borrowed dependency.
- The owner closes the backend only after all abstractions and in-flight operations have finished.
- Replacing a backend requires blocking new callers, draining in-flight calls, swapping the reference, and only then closing the old instance if the owner is responsible.

If borrowers must register and unregister dynamically, you can use leases or a reference-counting manager. Ensure each lease is released at most once and the resource closes only when zero leases remain. Do not hand-roll a naive counter if the application already has a container or pool managing lifecycles.

### Example Shutdown Sequence

~~~mermaid
sequenceDiagram
    participant O as Composition root / Owner
    participant D as Shared Device
    participant R1 as BasicRemote
    participant R2 as AdvancedRemote

    O->>D: create and own
    O->>R1: inject borrowed reference
    O->>R2: inject borrowed reference
    R1->>D: togglePower()
    R2->>D: increaseVolume()
    R1-->>O: no longer used
    R2-->>O: no longer used
    O->>D: close()
    D-->>O: resources released
~~~

The critical ordering constraint is that the backend outlives every borrower. If an abstraction can outlive the owner closing the backend, use lifecycle hooks or a closed state so subsequent calls fail explicitly.

## Do Not Accidentally Share Remote Business State

A shared backend does not mean every piece of state belongs in the backend. Categorize state by its meaning:

| State | Typically appropriate location |
| --- | --- |
| Physical device power on/off state | Shared `ConcreteImplementor` for that device. |
| Current device volume | Shared `ConcreteImplementor` for that device. |
| Backend socket or session | Owning `ConcreteImplementor` or lifecycle manager. |
| How the remote displays menus or user selections | The abstraction or corresponding UI object. |
| Volume level to restore on unmute | Decide by policy: if mute is a shared device state, manage centrally; if per-session, store in the corresponding abstraction/session. |
| Request counter or correlation ID | Per request or session, not a shared field unless justified. |

For instance, two remotes sharing one device while each stores its own `previousVolume` can become inconsistent. One remote mutes at 30, the other changes volume, and then the first unmutes back to 30, overwriting the newer change.

Depending on business rules, there are three ways to handle this:

- Allow only one abstraction to manage mute per device.
- Move mute state and restore volume into a shared state object.
- Define an explicit conflict policy, such as updating the restore level whenever volume changes while muted.

Do not choose an approach solely to avoid locks. First determine whether the state belongs to the device, the remote, or the user session.

## Measure Performance Instead of Guessing

Bridge adds one interface call and one object reference. On a modern JVM, the JIT can optimize virtual calls when target types are stable enough. In many applications, this cost is tiny compared to I/O, serialization, or device processing.

Still, do not assume Bridge is always free. On extreme hot paths, with large data, or with massive object counts, dispatch and allocation overhead are worth measuring. Conversely, do not discard Bridge merely because a microbenchmark shows a small difference that does not reflect real load.

When measuring, compare alternatives under identical conditions:

- Same business work and same request count.
- A shared instance with locking versus separate instances, if both are semantically valid.
- Thread counts and contention levels close to real execution.
- Median latency and high percentiles like p95/p99, not just average throughput.
- Allocations, open connections, lock wait times, and error rates.
- Initialization cost separated from per-call processing cost.

Use JMH for JVM benchmarks and a profiler / Java Flight Recorder to observe allocations, CPU, lock contention, and I/O time. Avoid hand-rolled `System.nanoTime()` loops judged from a single run: JIT warmup, dead-code elimination, GC, and host load can skew results.

How to interpret observations:

| Observation | Investigation direction |
| --- | --- |
| Low CPU but high p99 | Lock contention, queuing, or slow I/O. |
| High allocation when creating separate instances | Object, buffer, pool, or connection-handshake overhead. |
| Throughput drops as thread count increases | Serialized lock region or a backend that does not support concurrency. |
| Long lock wait times | Narrow critical sections, move I/O out of locks while preserving correctness, or use a queue/actor. |
| High CPU in dispatch with no I/O | Benchmark the hot path and inspect profile/JIT output before restructuring. |
| Errors rise when sharing | Race conditions, unisolated state, or improper close lifecycle. |

Performance must be evaluated alongside correctness. A design with high throughput that occasionally sends commands out of order or closes an in-use connection is not an acceptable optimization.

## Testing Sharing and Concurrency

Testing should cover both sharing semantics and thread safety:

1. Two remotes referencing the same device observe the same power and volume state.
2. Concurrent `togglePower()` calls must not lose a state transition if the contract defines each call as atomic.
3. Concurrent volume increments must not overwrite one another.
4. Closing the backend happens only after the owner confirms borrowers are finished.
5. One borrower finishing must not close the shared backend.
6. Calls after the backend has closed must fail explicitly.
7. Shared stateless backends must pass concurrency tests against real dependencies or faithful fakes.

Use `CountDownLatch`, barriers, or concurrency testing tools to coordinate threads. Avoid relying on `Thread.sleep()` to trigger race conditions randomly. If the contract requires specific ordering, tests should synchronize at checkpoints to reproduce the scenario deterministically.

For high-load applications, load tests and benchmarks complement unit tests. Unit tests prove specific invariants; they do not prove system performance or load capacity.

## Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sharing a mutable singleton without protecting state | Race conditions and inconsistent data | Use locks, atomic operations, actors, or separate instances. |
| Creating a separate backend per remote even when controlling one device | State fragments and commands can conflict | Share one owner/backend representing the physical device. |
| Locking individual getters/setters while keeping multi-step operations in the abstraction | Two threads can interleave between read and write | Provide atomic primitives in the implementor or lock the entire operation. |
| Holding a lock across long I/O without evaluation | Other callers block, p99 climbs | Measure contention; consider a command queue or actor. |
| A remote closes a shared backend itself | Remaining remotes use a closed resource | Only the owner or lifecycle manager may close. |
| Pooling a resource that cannot run concurrently | Adds complexity with zero throughput gain | Serialize commands or use a single shared instance. |
| Sharing mute or request state across remotes without a clear policy | One remote overwrites another's state | Determine whether state belongs to the device, abstraction, or session. |
| Optimizing dispatch before measuring | Adds complexity without meaningful improvement | Profile and benchmark representative loads before changing structure. |

## Decision Process

1. **Identify the business entity.** Do abstractions control the same device or independent devices?
2. **Classify state.** Which state is immutable, which belongs to the device, and which belongs to the remote or session?
3. **Check thread safety.** Do the implementation and all internal dependencies support concurrent calls?
4. **Identify atomic primitives.** Which multi-step operations must execute as a single unit?
5. **Choose ownership.** A single owner creates and closes the backend; other abstractions only borrow it when appropriate.
6. **Choose a strategy.** Share, instantiate separately, or pool based on real costs and semantics.
7. **Measure under load.** Compare throughput, latency, contention, allocations, and open resources.
8. **Test lifecycle.** Verify no premature closing, no leaks, and no use-after-close.

## Checklist Before Sharing an Implementation

- [ ] Distinguished sharing an instance from sharing a class.
- [ ] Identified which state must be shared and which must be isolated.
- [ ] Stateless implementations are shared only when internal dependencies are thread-safe.
- [ ] Mutable state has synchronization matching the invariants being protected.
- [ ] Multi-step operations requiring atomicity are encapsulated in the implementor or an equivalent coordination mechanism.
- [ ] A clear owner is responsible for closing the backend.
- [ ] Borrowing abstractions do not release shared resources on their own.
- [ ] Considered separate instances or pooling if sharing causes contention.
- [ ] Performance is measured with representative loads and latency percentiles.
- [ ] Concurrency, ownership, and post-close behavior tests are in place.

Sharing a `ConcreteImplementor` can save resources and keep a device's state consistent across multiple abstractions. In exchange, it introduces coordination overhead, contention, and shared lifecycle responsibilities. Once state, thread safety, and ownership are clearly defined, you can make the right choice between a shared instance, separate instances, or a pool, and validate that decision with tests and performance metrics.