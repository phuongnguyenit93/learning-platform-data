# Passing a Clock, Number Generator, or Scheduler to Control Nondeterminism

In the **Testing** chapter of the **Dependency Injection** module, one of the most practical benefits of **constructor injection** is isolating business behavior from unpredictable values. Current time, random numbers, and task execution schedules can all cause a test to pass today and fail tomorrow even when the business code has not changed.

Instead of calling `Instant.now()`, `new Random()`, or `Executors.newScheduledThreadPool(...)` directly inside a service, we can **pass in the time source, number source, and scheduler from the outside**. The **composition root** selects the implementations used by the application; tests supply implementations they can control and observe. That is how you apply **Dependency Injection (DI)** and **Inversion of Control (IoC)** in plain Java before adopting a DI container.

The goal is not to wrap every JDK call in a custom interface. Java already provides `java.time.Clock`; for number generation or scheduling, we only introduce a small contract when that behavior genuinely needs to be controlled. The ideal outcome is **tests that are deterministic, fast, free of `Thread.sleep`, and independent of what time the machine runs them**.

After this lesson, you will be able to:

- Identify nondeterminism arising from **wall-clock time**, pseudo-random number generation, and task scheduling.
- Inject `Clock`, verify exact time boundaries, and choose appropriate time zones.
- Inject a number generator with a clear contract, distinguishing a preset-value fake from a seeded pseudo-random generator.
- Design a small `TaskScheduler` and use **virtual time** to test scheduled tasks without waiting in real time.
- Separate business-logic testing, scheduler-adapter testing, and integration testing; manage executor lifecycles properly.
- Avoid the misconception that controlling randomness and timing in unit tests automatically guarantees production safety or reliability.

## 1. Three Common Sources of Nondeterminism

Suppose a vehicle-rental application has three requirements: record when a customer holds a vehicle, assign one of three pickup desks, and send a reminder after 10 minutes.

A hard-to-test version:

```java
final class FragileReservationService {
    // Illustrative example of the risk only, not a standalone runnable class.
    Reservation hold(String id) {
        java.time.Instant createdAt = java.time.Instant.now();
        int desk = new java.util.Random().nextInt(3) + 1;
        // Create an executor/timer here to send a reminder in 10 minutes...
        // Save the reservation and return it...
        return null;
    }
}
```

Three distinct concerns are mixed into the business logic:

| Source | What Is Unpredictable in Tests | How to Control It |
| --- | --- | --- |
| `Instant.now()` or `LocalDate.now()` | Value depends on execution moment, date, and system timezone | Inject `Clock`; tests pass `Clock.fixed(...)` or an advanceable clock |
| `new Random()`, `ThreadLocalRandom.current()` | Output varies across runs; hard to force rare branches | Inject a number source or strategy; fakes return preset sequences |
| `ScheduledExecutorService` / real timer | Scheduled thread can run late; tests have to wait | Inject a scheduler; fakes advance **virtual time** and run due tasks |

Only objects that **need to read time or make random choices** should receive the corresponding dependency. Not every class in a system needs all three. Passing a source only helps if the logic actually uses the injected source rather than secretly calling global APIs internally.

## 2. Passing `Clock` Instead of Reading the Global Clock

Java provides `java.time.Clock` out of the box. A service that only cares about the current instant can take this type directly:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

final class HoldExpiryPolicy {
    private final Clock clock;
    private final Duration lifetime;

    HoldExpiryPolicy(Clock clock, Duration lifetime) {
        this.clock = Objects.requireNonNull(clock);
        this.lifetime = Objects.requireNonNull(lifetime);
        if (lifetime.isZero() || lifetime.isNegative()) {
            throw new IllegalArgumentException("lifetime must be positive");
        }
    }

    Instant expiresAt() {
        return clock.instant().plus(lifetime);
    }

    boolean hasExpired(Instant deadline) {
        return !clock.instant().isBefore(deadline);
    }
}
```

The **production composition root** can pass `Clock.systemUTC()`. In tests, we pin time at a specific instant:

```java
Clock fixed = Clock.fixed(
        Instant.parse("2026-01-15T08:00:00Z"),
        java.time.ZoneOffset.UTC);
HoldExpiryPolicy policy =
        new HoldExpiryPolicy(fixed, Duration.ofMinutes(30));

if (!policy.expiresAt().equals(
        Instant.parse("2026-01-15T08:30:00Z"))) {
    throw new AssertionError("Unexpected expiry");
}
```

The two blocks above are read sequentially to illustrate the API; Section 5 contains the full self-contained program. No 30-minute wait is needed: `Clock.fixed` always returns the chosen instant.

### 2.1. Time Boundaries Must Have an Explicit Contract

If a reservation expires at `08:30:00Z`, clarify whether being **equal to** the deadline counts as expired. This lesson uses the rule:

```text
now < expiresAt  : still valid
now >= expiresAt : expired
```

In Java, `!now.isBefore(expiresAt)` expresses expiration. Tests should cover **just before**, **exactly at**, and **just after** expiration rather than picking only a midpoint timestamp.

### 2.2. `Instant`, Time Zones, and Local Dates

For deadlines, timestamps, and audits, `Instant` is usually the right representation because it pinpoints a single moment on the timeline. When a business rule says “until 18:00 Hanoi time” or “grouped by local business day,” we need `ZoneId` and `LocalDate`/`ZonedDateTime`:

```java
Clock businessClock = Clock.system(
        java.time.ZoneId.of("Asia/Ho_Chi_Minh"));
java.time.LocalDate businessDate =
        java.time.LocalDate.now(businessClock);
```

In tests, pass `Clock.fixed(instant, zone)` to control **both the instant and the time zone**. Avoid calling `LocalDateTime.now()` with the machine's implicit default timezone and comparing it as if it were an `Instant`. Local date/time rules must also account for day rollovers and, in applicable regions, daylight saving time.

### 2.3. Wall-Clock Time vs. Elapsed-Time Clocks

`Clock.instant()` and `System.currentTimeMillis()` express calendar/wall-clock time (*wall-clock time*). Machine clocks can be adjusted, making them less than ideal for measuring **elapsed duration** of an operation. In Java, `System.nanoTime()` is better suited for elapsed time within the same process; its absolute value is not a timestamp to persist in a database.

When testing timeouts or retries, separate **point-in-time business deadlines** from **execution delays**. With real schedulers, timer precision, OS scheduling delays, and clock skew still need to be addressed through contracts and integration tests.

## 3. Passing a Number Generator: Test Outcomes, Don't Rely on Luck

Suppose customers are randomly assigned to **desk 1, 2, or 3**. This is an example of a business decision with randomness that is **not a cryptographic security token**. Rather than letting the service instantiate `Random`, define a minimal contract:

```java
@FunctionalInterface
interface IntRandomSource {
    // Contract: bound > 0, result in [0, bound).
    int nextInt(int bound);
}
```

A production adapter can use `java.util.Random`; a test fake returns the sequence `2, 0, 1` to force desk branches `3, 1, 2`. That lets tests predict the exact desk chosen and check boundary conditions instead of settling for “some desk.”

### 3.1. Preset Fake Values or Seeded `Random`?

| Technique | Suitable Purpose | Limitation |
| --- | --- | --- |
| Fake returning `2` for `nextInt(3)` | Testing one specific business branch with clear expectations | Does not simulate probability distribution |
| Fake returning a preset sequence | Testing a sequence across multiple calls or rare branches | Depends on call order if the contract is poorly designed |
| `new Random(seed)` | Reproduces a pseudo-random sequence under the same algorithm and call pattern | Produces brittle tests if asserting exact sequence values instead of behavior |
| Standard production generator | Value distribution for non-security features | Unsuitable for generating tokens or authentication secrets |
| `SecureRandom` | Cryptographically strong randomness when security design requires it | Still requires sufficient token entropy, brute-force protection, rate limiting, and secret management |

**Never use a fixed `Random` seed for OTPs, login tokens, keys, or security secrets.** To test token-related flows, inject a token generator with a clear contract and fake it in unit tests; production must use an appropriate cryptographic source. Never let test fake/seed choices leak into the live system.

### 3.2. Control Does Not Mean Breaking the Contract

If `nextInt(bound)` promises results from `0` to `bound - 1`, the fake must honor that too. A fake that returns `-1` for a positive bound can make a test “pass” using data the real adapter can never emit, giving false confidence. Fakes should validate bounds and fail loudly when tests request more values than prepared.

If the underlying rule is really “which policy applies to enterprise customers,” do not use randomness merely to avoid modeling the rule. A deterministic policy selector driven by business data is clearer.

## 4. Passing a Scheduler and Using Virtual Time

Suppose a service must send a reminder after 10 minutes. If it creates a `ScheduledExecutorService` in its constructor, tests may have to wait 10 minutes or rely on `Thread.sleep` with timeouts. That makes tests **slow, flaky, and hard to inspect for task ordering**.

Extract a narrow contract:

```java
@FunctionalInterface
interface TaskScheduler {
    // delay must be >= 0; job is scheduled to run after delay.
    void schedule(java.time.Duration delay, Runnable job);
}
```

This is an interface for **scheduling tasks**, not a service locator, nor does it expose thread pool internals to the consumer. In production, the adapter can call `ScheduledExecutorService.schedule(...)`. In unit tests, a **virtual scheduler** keeps jobs in a queue; tests call `advanceBy(Duration.ofMinutes(10))` to advance the clock and execute due jobs.

### 4.1. Test Clock and Test Scheduler Must Stay Consistent

If a service computes `expiresAt` from one clock while a fake scheduler advances an unrelated counter, tests might run a reminder before `Clock.instant()` changes. If the callback also checks the deadline, results will be wrong or confusing.

A clean design shares **the same virtual time source** between an **adjustable clock** and the **virtual scheduler**. When tests call `advanceBy(...)`, the scheduler:

1. Computes the target instant.
2. Pops due tasks in `dueTime` order; ties preserve registration sequence.
3. Moves the clock to each task's due time before running its callback.
4. Finally sets the clock to the target instant.

This ensures callbacks observe a coherent clock at the moment they run. Tests need no real threads or sleeps. If a callback throws an exception, the fake can let the failure surface directly out of `advanceBy` for immediate diagnosis.

### 4.2. Scheduled Tasks Are Not the Sole Source of Truth

In reality, a scheduler can **run late**, restart, be canceled, or fail to run because the app stopped. Therefore, whether a reservation is valid should rest on the persisted `expiresAt` and current time, **not solely on whether an expiration callback executed**.

The upcoming example uses a scheduled task to **send a reminder**; **expiration** is checked directly via `Reservation.isExpiredAt(now)`. For high-durability needs like guaranteed email delivery, you need a durable queue/outbox, retries, and idempotency; neither an in-memory scheduler nor a fake scheduler provides those guarantees on its own.

## 5. Self-Contained Java 11 Example: Clock, Random, and Scheduler via Constructor

The sample app implements a vehicle-hold flow:

- Hold creation time comes from `Clock`.
- A hold expires after **30 minutes**, checked via `Instant`.
- A number source picks **one of three desks**.
- A scheduler sends a **reminder after 10 minutes** if the hold is still valid.
- The test composition root uses `AdjustableClock`, `FixedSequenceRandom`, and `VirtualTaskScheduler`—no network, database, or real threads.

Save the entire listing in `DeterministicDependenciesDemo.java`. Compile and run with **Java 11 or later**:

```bash
javac DeterministicDependenciesDemo.java
java DeterministicDependenciesDemo
```

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.PriorityQueue;
import java.util.Random;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class DeterministicDependenciesDemo {
    // 1. Contracts for nondeterministic sources.
    @FunctionalInterface
    interface IntRandomSource {
        int nextInt(int exclusiveBound);
    }

    @FunctionalInterface
    interface TaskScheduler {
        void schedule(Duration delay, Runnable job);
    }

    @FunctionalInterface
    interface ReminderSink {
        void remind(String reservationId);
    }

    interface ReservationRepository {
        void save(Reservation reservation);
        Optional<Reservation> find(String reservationId);
    }

    // 2. Immutable entity; expiration rule uses absolute instants.
    static final class Reservation {
        final String id;
        final Instant createdAt;
        final Instant expiresAt;
        final int desk;

        Reservation(String id, Instant createdAt, Instant expiresAt, int desk) {
            this.id = Objects.requireNonNull(id);
            this.createdAt = Objects.requireNonNull(createdAt);
            this.expiresAt = Objects.requireNonNull(expiresAt);
            if (desk < 1 || desk > 3 || !expiresAt.isAfter(createdAt)) {
                throw new IllegalArgumentException("Invalid reservation");
            }
            this.desk = desk;
        }

        boolean isExpiredAt(Instant now) {
            return !Objects.requireNonNull(now).isBefore(expiresAt);
        }
    }

    // 3. Application service receiving all dependencies from outside.
    static final class ReservationService {
        static final Duration HOLD_LIFETIME = Duration.ofMinutes(30);
        static final Duration REMINDER_DELAY = Duration.ofMinutes(10);

        private final Clock clock;
        private final IntRandomSource random;
        private final TaskScheduler scheduler;
        private final ReservationRepository repository;
        private final ReminderSink reminders;

        ReservationService(
                Clock clock,
                IntRandomSource random,
                TaskScheduler scheduler,
                ReservationRepository repository,
                ReminderSink reminders) {
            this.clock = Objects.requireNonNull(clock);
            this.random = Objects.requireNonNull(random);
            this.scheduler = Objects.requireNonNull(scheduler);
            this.repository = Objects.requireNonNull(repository);
            this.reminders = Objects.requireNonNull(reminders);
        }

        Reservation hold(String id) {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Reservation ID required");
            }

            Instant now = clock.instant(); // Capture a single time snapshot.
            int desk = random.nextInt(3) + 1;
            Reservation reservation =
                    new Reservation(id, now, now.plus(HOLD_LIFETIME), desk);
            repository.save(reservation);

            scheduler.schedule(REMINDER_DELAY, () -> {
                // Callback uses the injected clock; never calls Instant.now().
                repository.find(id)
                        .filter(found -> !found.isExpiredAt(clock.instant()))
                        .ifPresent(found -> reminders.remind(found.id));
            });
            return reservation;
        }
    }

    // 4. Production adapter for general pseudo-random numbers.
    static final class JdkRandomSource implements IntRandomSource {
        private final Random random;

        JdkRandomSource(Random random) {
            this.random = Objects.requireNonNull(random);
        }

        @Override
        public int nextInt(int exclusiveBound) {
            return random.nextInt(exclusiveBound);
        }
    }

    // Production adapter for scheduling; executor ownership stays at root.
    static final class ExecutorTaskScheduler implements TaskScheduler {
        private final ScheduledExecutorService executor;

        ExecutorTaskScheduler(ScheduledExecutorService executor) {
            this.executor = Objects.requireNonNull(executor);
        }

        @Override
        public void schedule(Duration delay, Runnable job) {
            Objects.requireNonNull(delay);
            Objects.requireNonNull(job);
            if (delay.isNegative()) {
                throw new IllegalArgumentException("Delay must be >= 0");
            }
            executor.schedule(job, delay.toMillis(), TimeUnit.MILLISECONDS);
        }
    }

    // 5. In-memory adapter for this single-threaded example.
    static final class MemoryRepository implements ReservationRepository {
        private final Map<String, Reservation> data = new HashMap<>();

        @Override
        public void save(Reservation reservation) {
            Objects.requireNonNull(reservation);
            if (data.putIfAbsent(reservation.id, reservation) != null) {
                throw new IllegalArgumentException("Duplicate reservation ID");
            }
        }

        @Override
        public Optional<Reservation> find(String reservationId) {
            return Optional.ofNullable(data.get(reservationId));
        }
    }

    // 6. Controllable clock, sharing the instant reference across withZone().
    static final class AdjustableClock extends Clock {
        private final AtomicReference<Instant> current;
        private final ZoneId zone;

        AdjustableClock(Instant start) {
            this(new AtomicReference<>(Objects.requireNonNull(start)),
                    ZoneOffset.UTC);
        }

        private AdjustableClock(
                AtomicReference<Instant> current, ZoneId zone) {
            this.current = Objects.requireNonNull(current);
            this.zone = Objects.requireNonNull(zone);
        }

        @Override
        public ZoneId getZone() {
            return zone;
        }

        @Override
        public Clock withZone(ZoneId newZone) {
            return new AdjustableClock(current, newZone);
        }

        @Override
        public Instant instant() {
            return current.get();
        }

        void set(Instant instant) {
            current.set(Objects.requireNonNull(instant));
        }
    }

    // 7. Fake scheduler: runs synchronously when the test advances time.
    static final class VirtualTaskScheduler implements TaskScheduler {
        static final class Job implements Comparable<Job> {
            final Instant dueAt;
            final long sequence;
            final Runnable action;

            Job(Instant dueAt, long sequence, Runnable action) {
                this.dueAt = dueAt;
                this.sequence = sequence;
                this.action = action;
            }

            @Override
            public int compareTo(Job other) {
                int byDueTime = dueAt.compareTo(other.dueAt);
                return byDueTime != 0
                        ? byDueTime
                        : Long.compare(sequence, other.sequence);
            }
        }

        private final AdjustableClock clock;
        private final PriorityQueue<Job> pending = new PriorityQueue<>();
        private long nextSequence;

        VirtualTaskScheduler(AdjustableClock clock) {
            this.clock = Objects.requireNonNull(clock);
        }

        @Override
        public void schedule(Duration delay, Runnable job) {
            Objects.requireNonNull(delay);
            Objects.requireNonNull(job);
            if (delay.isNegative()) {
                throw new IllegalArgumentException("Delay must be >= 0");
            }
            pending.add(new Job(
                    clock.instant().plus(delay), nextSequence++, job));
        }

        void advanceBy(Duration duration) {
            Objects.requireNonNull(duration);
            if (duration.isNegative()) {
                throw new IllegalArgumentException("Cannot rewind time");
            }
            Instant target = clock.instant().plus(duration);
            while (!pending.isEmpty()
                    && !pending.peek().dueAt.isAfter(target)) {
                Job job = pending.remove();
                clock.set(job.dueAt);
                job.action.run();
            }
            clock.set(target);
        }

        int pendingCount() {
            return pending.size();
        }
    }

    // 8. Fake number source: fails if the test exhausts the list or breaks contract.
    static final class FixedSequenceRandom implements IntRandomSource {
        private final int[] values;
        private int position;

        FixedSequenceRandom(int... values) {
            this.values = values.clone();
        }

        @Override
        public int nextInt(int exclusiveBound) {
            if (exclusiveBound <= 0) {
                throw new IllegalArgumentException("Invalid bound");
            }
            if (position == values.length) {
                throw new AssertionError("Unexpected random call");
            }
            int value = values[position++];
            if (value < 0 || value >= exclusiveBound) {
                throw new AssertionError("Fake value is outside [0, bound)");
            }
            return value;
        }
    }

    static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    // 9. Test composition root: every source is controlled by the test.
    public static void main(String[] args) {
        Instant start = Instant.parse("2026-01-15T08:00:00Z");
        AdjustableClock clock = new AdjustableClock(start);
        VirtualTaskScheduler scheduler = new VirtualTaskScheduler(clock);
        FixedSequenceRandom random = new FixedSequenceRandom(2, 0);
        MemoryRepository repository = new MemoryRepository();
        List<String> remindedIds = new ArrayList<>();

        ReservationService service = new ReservationService(
                clock, random, scheduler, repository, remindedIds::add);

        Reservation first = service.hold("BK-001");
        check(first.createdAt.equals(start), "Created time");
        check(first.expiresAt.equals(start.plus(Duration.ofMinutes(30))),
                "Expiry time");
        check(first.desk == 3, "Random desk should be 3");
        check(scheduler.pendingCount() == 1, "One reminder scheduled");

        // Verify exact boundaries without Thread.sleep().
        Clock justBeforeExpiry = Clock.fixed(
                first.expiresAt.minusNanos(1), ZoneOffset.UTC);
        Clock atExpiry = Clock.fixed(first.expiresAt, ZoneOffset.UTC);
        check(!first.isExpiredAt(justBeforeExpiry.instant()),
                "Reservation not yet expired");
        check(first.isExpiredAt(atExpiry.instant()),
                "Reservation expired exactly at deadline");

        scheduler.advanceBy(Duration.ofMinutes(9));
        check(remindedIds.isEmpty(), "Reminder must not run at minute 9");
        System.out.println("Minute 9: 0 reminders");

        scheduler.advanceBy(Duration.ofMinutes(1));
        check(remindedIds.equals(List.of("BK-001")),
                "Reminder must run at minute 10");
        System.out.println("Minute 10: 1 reminder");

        // At minute 10, a new hold consumes the next random value, 0.
        Reservation second = service.hold("BK-002");
        check(second.desk == 1, "Random desk should be 1");
        check(second.createdAt.equals(start.plus(Duration.ofMinutes(10))),
                "Second reservation time");

        // Advance to minute 31: BK-002's reminder comes due at minute 20.
        scheduler.advanceBy(Duration.ofMinutes(21));
        check(remindedIds.equals(List.of("BK-001", "BK-002")),
                "Both reminders should have run");
        check(first.isExpiredAt(clock.instant()), "First must be expired");
        check(!second.isExpiredAt(clock.instant()),
                "Second must still be valid");
        check(scheduler.pendingCount() == 0, "No remaining reminders");
        System.out.println("Minute 31: BK-001 expired, BK-002 valid");

        check(repository.find("BK-001").orElseThrow() == first,
                "First reservation was saved");
        check(repository.find("BK-002").orElseThrow() == second,
                "Second reservation was saved");
        System.out.println("Testing without real-time waiting: PASS");
    }
}
```

Expected output:

```text
Minute 9: 0 reminders
Minute 10: 1 reminder
Minute 31: BK-001 expired, BK-002 valid
Testing without real-time waiting: PASS
```

There is no `Thread.sleep`, database, or real HTTP request. Virtual time starts at **08:00 UTC**. `BK-001` expires at **08:30**, and `BK-002` is created at **08:10** and expires at **08:40**. Advancing to minute 31 leaves the first hold expired while the second remains valid.

### 5.1. Reading Each Dependency's Role

| Dependency | Production Can Supply | Test Supplied |
| --- | --- | --- |
| `Clock` | `Clock.systemUTC()` or business-zone clock | `AdjustableClock`/`Clock.fixed` |
| `IntRandomSource` | `JdkRandomSource(new Random())` for non-security desk assignment | `FixedSequenceRandom(2, 0)` |
| `TaskScheduler` | `ExecutorTaskScheduler` backed by `ScheduledExecutorService` | `VirtualTaskScheduler` sharing the virtual clock |
| `ReservationRepository` | JDBC adapter or real repository | Simple `MemoryRepository` |
| `ReminderSink` | Email, message producer, or notification adapter | `List<String>::add` to record calls |

`ReservationService` does not need to know whether it is running in a test or in production. **Its constructor declares every nondeterministic source it uses.** Swapping implementations in the composition root leaves the hold algorithm untouched.

### 5.2. What the Test Verifies, and What It Does Not

The test verifies creation time, expiration time, assigned desk, reminder ordering, and that tasks do not run prematurely. It also tests boundaries **just before** and **exactly at** the deadline.

However, it **does not** prove tasks run on time when the OS is busy, does not prove repository concurrency safety, and does not prove reminders survive an application restart. `MemoryRepository` uses a `HashMap` for a single-threaded demo; `VirtualTaskScheduler` executes callbacks on the test thread itself. Concurrency and durability properties must be verified separately with real adapters.

## 6. Production Composition Root and Scheduler Ownership

In a real application, choosing the clock, random source, and scheduler happens once in the composition root or assembler module:

```java
// Illustrates wiring outside the consumer, using types from Section 5.
Clock clock = Clock.systemUTC();
IntRandomSource random =
        new JdkRandomSource(new java.util.Random());

ScheduledExecutorService pool =
        java.util.concurrent.Executors.newScheduledThreadPool(2);
TaskScheduler scheduler = new ExecutorTaskScheduler(pool);

// ReservationRepository repository = ...;
// ReminderSink sink = ...;
// ReservationService service = new ReservationService(
//         clock, random, scheduler, repository, sink);
//
// On shutdown: stop accepting requests, handle accepted jobs per policy,
// then shutdown/awaitTermination on the pool and resources used by jobs.
```

The snippet above only illustrates creating adapters; it is not a complete production program because it omits creating real repository/sink instances and shutdown handling. **`ReservationService` does not own `ScheduledExecutorService`** and never calls `shutdown()` after each request. The runtime/composition root manages the pool's lifecycle and dictates the sequence: stop accepting requests, drain running tasks, and then close network/database clients that tasks might still be using.

With `ScheduledExecutorService`, `shutdown()` only stops accepting new tasks; already scheduled tasks may proceed or be canceled depending on the implementation and configured shutdown policy. `awaitTermination(...)` waits up to a timeout for termination; `shutdownNow()` merely attempts to interrupt/cancel work. **Never treat calling `shutdown` as proof that every reminder was delivered.**

### 6.1. Differences Between Virtual and Real Schedulers

| Property | Virtual Scheduler in Tests | Real Scheduler |
| --- | --- | --- |
| Execution timing | Exact per virtual time and fake rules | Subject to execution lag and load, thread, and OS effects |
| Thread | Runs synchronously in the test | Can run on different worker threads |
| Ordering for identical deadlines | Fake fixes registration order | Never rely on ordering unless API guarantees it |
| New tasks scheduled inside callbacks | Fake inserts into the virtual queue | Governed by executor and task-acceptance policies |
| Callback errors | Can surface directly out of `advanceBy` | Must be tracked via `Future`, logging/handlers |
| Restart/durable delivery | Lives only in test memory | An in-memory executor also lacks durability on its own |

In `ExecutorTaskScheduler`, `delay.toMillis()` converts `Duration` to milliseconds; sub-millisecond precision is truncated. Extremely large durations can also overflow upon conversion. Production adapters must specify delay limits, handle `Future` results if cancellation is needed, and specify how task exceptions are reported.

## 7. What Should Be Tested at Which Layer?

Separate test goals so not every unit test turns into a scheduler or network test:

| Test Layer | Tools | Objective |
| --- | --- | --- |
| **Time rules** | `Clock.fixed(...)` or passing chosen `Instant` parameters | Verify deadlines, exact-boundary equality, and before/after |
| **Algorithms using randomness** | `FixedSequenceRandom`, scripted fakes | Verify branches and output invariants |
| **Scheduling flows** | Virtual scheduler + adjustable clock | Verify delays, callback order, and no early execution |
| **Application service logic** | Fake repository, fake sink, and controlled sources | Verify correct side effects, invalid inputs, and error handling |
| **`ScheduledExecutorService` adapter** | Tests against a real executor with short controlled timeouts | Verify threading, cancellation, task failures, and shutdown |
| **End-to-end/integration** | Real network/database/queue adapters or suitable test environments | Verify retries, durability, transactions, clock skew, and operations |

For a pure function taking `Instant now` as a parameter, sometimes you **do not even need to inject `Clock`**:

```java
static boolean isExpired(Instant now, Instant deadline) {
    return !now.isBefore(deadline);
}
```

If the caller already owns the transaction's time snapshot, passing `Instant` to a pure function can be even simpler. `Clock` fits when a service needs to **read the current time itself** while keeping the time source swappable in tests. Pick the right abstraction level instead of mechanically wrapping every JDK API.

## 8. Important Limits of Determinism

### 8.1. A Seeded Random Source Doesn't Make Concurrency Deterministic

A fixed-seed `Random` reproduces a number sequence under controlled conditions, yet **it does not make thread scheduling deterministic**. If multiple threads invoke a shared generator, consumption order can vary across runs even with the same seed. When testing per-request logic, pass an appropriately scoped generator or scripted fake; when testing race conditions, use dedicated concurrency tests and proper synchronization.

### 8.2. Virtual Time Doesn't Prove Thread Safety

A synchronous fake scheduler makes logic easy to test, yet can hide race conditions or memory visibility bugs across real threads. If concurrent tasks touch mutable state like a `HashMap`, production needs thread-safe repositories/adapters or proper transactions. Virtual-time tests check **timing rules**, not concurrent execution guarantees.

### 8.3. Real Deadlines Must Not Rely Solely on Timers

If an “expire now” job is missed during an application restart, an overdue reservation must still be treated as invalid. Code using `Instant expiresAt` and `Clock` should evaluate validity **when reading or handling a request**. Timers serve for notifications, cleanup, or auxiliary tasks; reliable execution requires durable data, retry/outbox mechanisms, or a suitable persistent scheduler.

### 8.4. Failure After Saving Data But Before Scheduling

In `ReservationService.hold`, the repository is called before `scheduler.schedule`. If the scheduler rejects the task after the reservation is persisted, the system can end up with a **saved hold without a reminder**. This lesson does not use transactions to mask that scenario. For reliable reminders, consider a **transactional outbox**, durable enqueuing, retries, and idempotency. DI helps swap adapters and test failure branches; it **does not automatically turn two I/O calls into an atomic transaction**.

## 9. Common Mistakes When Controlling Nondeterminism

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Calling `Instant.now()` in multiple places within one use case | Steps observe inconsistent timestamps; hard to pin in tests | Inject `Clock` and capture one `now` snapshot when consistency is needed |
| Using `LocalDate.now()` with the machine's default timezone | Tests produce different results across regions | Pass `Clock`/`ZoneId` per business rules |
| Using `Thread.sleep(...)` to wait for tasks in unit tests | Slow and flaky tests | Use a virtual scheduler and inspect results after `advanceBy` |
| Calling `new Random()` inside business methods | Cannot force specific branches | Inject a number source or strategy |
| Believing `Random(seed)` is safe for security tokens | Secrets become predictable | Use an appropriate cryptographic source in production, fake in tests |
| Fake returns values outside the generator's contract | Tests pass on data that can never happen in reality | Fake validates bounds and call count |
| Advancing the virtual clock without advancing the virtual scheduler | Callbacks observe the wrong time | Share one time source and a single explicit advance API |
| Assuming virtual scheduler order matches real thread pools | Misses contention and execution-order differences | Separate timing unit tests from integration/concurrency tests |
| Service calls `executor.shutdown()` after one request | Other consumers can no longer use the executor | Composition root/runtime owns shutdown |
| Relying on reminders to decide whether a reservation expired | Restarts or late jobs corrupt business state | Check deadlines using `Clock` and persisted state |
| Treating deterministic test passes as proof of reliable delivery | Misses network, queue, transaction, and retry failures | Add integration and failure-path tests |

## 10. Self-Assessment Exercises

**Exercise 1 — Boundary check.** A reservation expires at `2026-01-15T08:30:00Z`. Under the lesson's contract, is it still valid at `08:29:59.999999999Z`? Is it still valid at exactly `08:30:00Z`?

*Hint:* Still valid immediately before the deadline, expired at the exact deadline. In code: `!now.isBefore(expiresAt)` expresses expiration.

**Exercise 2 — Which clock?** One service checks payment deadlines in UTC timestamps, while a report groups revenue by calendar day in Vietnam. Which time types should each use?

*Hint:* For deadlines, use `Instant` and an appropriate `Clock`. For local-day rules, use `LocalDate` with `ZoneId.of("Asia/Ho_Chi_Minh")`, avoiding the machine's implicit timezone.

**Exercise 3 — Contract-respecting random.** A fake `nextInt(3)` returns `3` to test a fourth desk. What is wrong?

*Hint:* `nextInt(3)` may only return `0`, `1`, or `2`. Fakes must uphold the contract; to test invalid data, test validation separately at the data-ingestion boundary.

**Exercise 4 — No waiting on wall time.** A requirement calls for sending a reminder after 15 minutes. How do you verify that the reminder has not run at minute 14 but has run at minute 15 without `Thread.sleep`?

*Hint:* Inject `TaskScheduler`, use a virtual scheduler, call `advanceBy(Duration.ofMinutes(14))` and verify zero events; advance by 1 more minute and verify one event.

**Exercise 5 — Scope and thread safety.** A singleton service holds a shared `Random` and scheduler. If two concurrent requests consume from the same number source, does a fixed seed ensure both requests always get the same numbers on re-runs?

*Hint:* No, because the order in which threads call the number source can vary. Distinguish generator repeatability from execution-schedule repeatability, and pick an appropriate scope or fake.

**Exercise 6 — Delayed reminder.** The scheduler fires the reminder after 45 minutes, while the reservation expired after 30 minutes. What should happen?

*Hint:* The callback re-checks the current time and reservation state before sending; avoid reminding for an already-expired hold. Never treat scheduled firing times as exact.

**Exercise 7 — Executor shutdown.** In production, a service calls `shutdownNow()` after scheduling a reminder. What can go wrong?

*Hint:* Pending tasks may be canceled, running tasks interrupted, and other services blocked from scheduling tasks. Executor lifecycles belong to the composition root/runtime.

**Exercise 8 — Deterministic test passes, yet the network fails.** A unit test with a fake reminder passes under virtual time. Does this prove real emails are guaranteed to arrive within 10 minutes?

*Hint:* No. You still need tests for adapters, queues, networking, retries, idempotency, and operational latency guarantees. Virtual time only verifies use-case scheduling logic.

## 11. Checklist Before Finishing a Time/Randomness Test

- Does the consumer accept a **`Clock` or `Instant` snapshot** instead of calling global time inside logic under test?
- Does the deadline rule explicitly define **whether exact equality counts as expired**?
- Is the business timezone explicit rather than relying on the test machine's timezone?
- Does number generation have **a clear contract for bounds, security suitability, and scope**, and does the fake respect it?
- Does the service receive a scheduler via its constructor if it needs to schedule tasks?
- Does the test advance **virtual clock and virtual scheduler consistently**, without `Thread.sleep` or waiting on real jobs?
- Does the test cover **before deadline, at deadline, past deadline, creation errors, and callback errors** as needed?
- Is expiration logic decoupled from whether the scheduled callback actually ran?
- Does the composition root/runtime own thread pools and manage shutdown according to lifecycle?
- Are integration tests present for execution ordering, concurrency, queue/network failures, and durability when those properties matter?

**Passing a clock, number generator, and scheduler** via constructors moves unpredictable factors behind **replaceable, testable boundaries**. Unit tests pick timestamps, number sequences, and execution times, while the composition root selects production adapters and manages lifecycles. This approach combines **DI, IoC, plain Java testing, and scope design** before adopting a DI container, while keeping the boundary clear: *deterministic tests prove logic across chosen scenarios, not the reliability of the live system on its own*.
