# Injecting Clock to Control Time in Domain Models and Testing

Many business rules depend on the current point in time: a reservation expires after 15 minutes, an order can only be confirmed before a deadline, a contract takes effect on a specific date, or a promotional campaign applies only within a time window. If code calls `Instant.now()`, `LocalDate.now()`, or `System.currentTimeMillis()` directly in many places, time becomes a hidden dependency. Behavior becomes hard to control, tests become flaky, and components may read slightly different timestamps within the same use case.

Java provides `java.time.Clock` to represent a replaceable source of time. An application can use `Clock.systemUTC()` in production, `Clock.fixed(...)` in tests, or a shiftable Clock when time progression must be simulated. In DDD, an effective way to structure this is injecting `Clock` at the application boundary, capturing a single `Instant` for the execution, and passing that timestamp into domain behavior. That way, the domain model expresses rules using explicit time data without reading the system clock itself.

This lesson covers how to use `Clock`, where to inject it in a DDD architecture, how to design Aggregates and Domain Events with deterministic timestamps, how to test fixed and advancing time, and considerations around time zones, deadlines, scheduled jobs, and distributed clocks.

## 1. Current Time Is an Application Dependency

A call like `Instant.now()` looks simple, yet it reads external process state: the operating system clock on the host machine. Two consecutive calls can return two different values. Results also depend on when tests run, default time zones, and system precision.

Example:

```java
public boolean isExpired(Instant expiresAt) {
    return Instant.now().isAfter(expiresAt);
}
```

This method does not depend solely on `expiresAt`; it also depends on the real wall time when the method is called. Unit tests struggle to control exact boundary conditions at a deadline. A test might pass on one machine and fail on another if execution slows down by a few milliseconds.

If multiple classes call `now()` on their own, the same use case can use slightly different points in time:

- Order checks the deadline at time A.
- Reservation checks expiration at time B.
- Domain Event records a timestamp at time C.

Small discrepancies can make outcomes hard to explain, especially when rules sit right at a time boundary. Instead of letting every component read the clock itself, make the time source an explicit dependency.

## 2. What Is `java.time.Clock`?

`Clock` belongs to the `java.time` package. It provides a queryable and replaceable time source. Commonly used factory methods:

| Factory | Meaning | Use Case |
|---|---|---|
| `Clock.systemUTC()` | System clock with UTC zone | Absolute timestamps, backend services |
| `Clock.system(zone)` | System clock paired with a `ZoneId` | When calendar dates/times in a specific region are needed |
| `Clock.fixed(instant, zone)` | Clock always returning the same `Instant` | Deterministic unit tests |
| `Clock.offset(base, duration)` | Clock shifted by a duration relative to base Clock | Simulating future or past time |
| `Clock.tick(base, duration)` | Clock truncated to a specified tick interval | Cases needing tick-level resolution |

Temporal APIs can accept a `Clock`:

```java
Instant now = Instant.now(clock);
LocalDate today = LocalDate.now(clock);
LocalDateTime localNow = LocalDateTime.now(clock);
ZonedDateTime zonedNow = ZonedDateTime.now(clock);
```

`Clock` is not a timer and does not guarantee time always increases monotonically. It provides wall-clock time based on its configured source.

## 3. Why Inject Clock?

Clock injection turns reading time into a dependency configurable at the composition root and replaceable in tests.

Key benefits:

- **Deterministic testing:** tests choose the exact instant to evaluate.
- **Boundary testing:** easy to test just before, right at, and just after a deadline.
- **Consistent single timestamp:** a use case can capture one `Instant` and reuse it across decisions.
- **Fewer hidden dependencies:** classes explicitly declare that they require a time source.
- **Time simulation:** Clocks can be shifted into the past/future or advanced in tests.
- **Easier time-policy changes:** configure UTC or business zones in one place.

Injecting `Clock` does not by itself solve clock skew across multiple machines, database timestamp precision, or distributed event ordering. It solves controlling the time source within a component and clarifying where timestamps are obtained.

## 4. Where Does Clock Belong in a DDD Architecture?

`Clock` should usually be supplied at the application boundary or to a domain service that genuinely needs a time source. There is no need to pass `Clock` into every Entity or Value Object.

An easy-to-follow design pattern:

1. The Application Service receives `Clock` via constructor injection.
2. When handling a command, the application captures one `Instant now`.
3. The application passes `now` into the Aggregate or Domain Service needing time evaluation.
4. The Aggregate checks invariants and executes behavior based on the passed timestamp.
5. Domain events are recorded with that same timestamp if appropriate.

```mermaid
flowchart TD
    A[HTTP / Message / Job] --> B[Application Service]
    C[Injected Clock] --> B
    B --> D[Capture Instant once]
    D --> E[Aggregate / Domain Service]
    E --> F[Check time-based rules]
    F --> G[Change state and record event]
    G --> H[Repository / Transaction]
```

The domain model receives an explicit time value. It does not need to know whether that value came from the OS clock, a test fixture, or another time source.

### 4.1. Do not inject Clock into every Entity

If every Entity holds a `Clock`, the model becomes unnecessarily coupled to infrastructure and objects can read time at different moments. Instead, pass an `Instant` or domain time value into the behavior that needs it.

Examples:

```java
reservation.isExpiredAt(now);
order.confirmAt(now);
contract.isEffectiveAt(now);
```

Method names make clear which point in time is used for evaluation. This also makes testing simple because you just pass a specific `Instant`.

### 4.2. When can a Domain Service receive Clock?

If a Domain Service genuinely performs a business decision requiring reading time and there is no suitable application boundary to pass a timestamp, a time abstraction can be injected into the service. However, in many cases it remains clearer if the application captures `now` and passes it into the service.

Pick a consistent convention for a module. Avoid having some Aggregates read the system clock directly while others accept timestamps from the application.

## 5. Configuring Clock in a Spring Application

`Clock` can be registered as a bean so application services share a common time source.

```java
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TimeConfiguration {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

The application service receives `Clock` via constructor:

```java
import java.time.Clock;
import java.time.Instant;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConfirmOrderHandler {
    private final OrderRepository orders;
    private final Clock clock;

    public ConfirmOrderHandler(OrderRepository orders, Clock clock) {
        this.orders = orders;
        this.clock = clock;
    }

    @Transactional
    public void handle(ConfirmOrderCommand command) {
        Order order = orders.get(command.orderId());
        Instant now = clock.instant();

        order.confirmAt(now);
        orders.save(order);
    }
}
```

In production, `Clock.systemUTC()` is an appropriate default for absolute timestamps. If the business needs local dates, use an explicit `ZoneId` when converting `Instant` to `LocalDate` or configure a Clock with the specified zone.

## 6. Use One Timestamp per Use Case

Capture `Instant` once at the processing boundary when multiple decisions in the same use case rely on the same concept of "now".

Avoid:

```java
if (order.canBeConfirmedAt(clock.instant())) {
    order.confirmAt(clock.instant());
    eventPublisher.publish(new OrderConfirmed(order.id(), clock.instant()));
}
```

Three clock reads can produce three different timestamps. Better:

```java
Instant now = clock.instant();

if (order.canBeConfirmedAt(now)) {
    order.confirmAt(now);
    // Event is recorded with the same business timestamp.
}
```

Using one timestamp does not mean an entire long-running transaction or network workflow must be treated as happening at one exact instant. It means decisions belonging to the same command are evaluated consistently against a chosen business point in time. If a workflow has multiple steps separated by minutes, each step may need its own timestamp.

### 6.1. Choosing when to read Clock

Typically capture the timestamp after the request has been validated and right before executing the behavior that needs it. If a transaction must wait long for a lock, a `now` captured before waiting might no longer match a policy requiring "decision time after acquiring update rights". In that case, capturing `now` after loading/locking the Aggregate may make more sense.

Clarify business meaning: request receipt time, processing start time, decision time, or commit time. They are not always the same. If multiple milestones must be stored, name them separately instead of using a single generic `timestamp` field.

## 7. Passing Points in Time into Aggregate Behavior

Suppose an `Order` can only be confirmed before a deadline. The rule can be expressed directly in the Aggregate:

```java
import java.time.Instant;
import java.util.Objects;

public final class Order {
    private final OrderId id;
    private final Instant confirmationDeadline;
    private OrderStatus status;

    public Order(OrderId id, Instant confirmationDeadline) {
        this.id = Objects.requireNonNull(id);
        this.confirmationDeadline = Objects.requireNonNull(confirmationDeadline);
        this.status = OrderStatus.DRAFT;
    }

    public void confirmAt(Instant now) {
        Objects.requireNonNull(now, "now");

        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Order is not awaiting confirmation");
        }
        if (!now.isBefore(confirmationDeadline)) {
            throw new OrderConfirmationExpiredException(id);
        }

        status = OrderStatus.CONFIRMED;
    }
}
```

Here the deadline is an open boundary: the order must be confirmed strictly before `confirmationDeadline`. At the exact deadline instant, the action has expired because the condition is `now < deadline`. If the business allows confirmation right at the deadline, the condition must change and be documented in the contract.

The Aggregate does not call `Instant.now()` itself. The exact same behavior can be tested with any point in time.

## 8. Recording Timestamps on Domain Events

Events usually need the time the event occurred or was recorded. You can pass the same `now` into the Aggregate method and use it when creating the event:

```java
public record OrderConfirmed(
        OrderId orderId,
        Instant occurredAt
) {}

public void confirmAt(Instant now) {
    // Check status and deadline...
    status = OrderStatus.CONFIRMED;
    domainEvents.add(new OrderConfirmed(id, now));
}
```

`occurredAt` should be clearly defined as when the business action was confirmed per the application clock or another milestone. When events are published later via an outbox, `occurredAt` is not when the broker received the message. Infrastructure may add `publishedAt` or `receivedAt` if latency observability is desired.

Do not use timestamps to replace event IDs or sequence numbers. Two events can share the same timestamp due to clock resolution; business ordering must be represented by version, sequence, or another rule when needed.

## 9. Testing with `Clock.fixed`

`Clock.fixed` keeps tests running at a deterministic point in time, independent of the host machine clock.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class OrderTest {
    @Test
    void confirmsBeforeDeadline() {
        Instant now = Instant.parse("2026-06-30T09:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        Instant deadline = Instant.parse("2026-06-30T10:00:00Z");

        Order order = anOrderWithDeadline(deadline);
        order.confirmAt(clock.instant());

        assertEquals(OrderStatus.CONFIRMED, order.status());
    }
}
```

In unit tests for an Aggregate that already takes an `Instant`, you do not even need a `Clock`:

```java
@Test
void rejectsConfirmationAtExclusiveDeadline() {
    Instant deadline = Instant.parse("2026-06-30T10:00:00Z");
    Order order = anOrderWithDeadline(deadline);

    assertThrows(
            OrderConfirmationExpiredException.class,
            () -> order.confirmAt(deadline)
    );
}
```

The second test checks the domain boundary rule directly. This is an advantage of passing explicit instants: domain tests focus on behavior and invariants without starting Spring or mocking system clocks.

## 10. Testing Before, At, and After Boundaries

For a deadline `D`, test at least three points in time:

| Point in Time | Condition with Exclusive Deadline | Outcome |
|---|---|---|
| `D - 1ns` | `now < D` | Still valid |
| `D` | `now == D` | Expired |
| `D + 1ns` | `now > D` | Expired |

Example:

```java
@Test
void deadlineBoundaryIsExclusive() {
    Instant deadline = Instant.parse("2026-06-30T10:00:00Z");

    Order before = anOrderWithDeadline(deadline);
    before.confirmAt(deadline.minusNanos(1));
    assertEquals(OrderStatus.CONFIRMED, before.status());

    Order at = anOrderWithDeadline(deadline);
    assertThrows(
            OrderConfirmationExpiredException.class,
            () -> at.confirmAt(deadline)
    );

    Order after = anOrderWithDeadline(deadline);
    assertThrows(
            OrderConfirmationExpiredException.class,
            () -> after.confirmAt(deadline.plusNanos(1))
    );
}
```

If the database only stores milliseconds or microseconds, test against actual precision and normalize timestamps before comparing. Do not assume `minusNanos(1)` always stays distinct after a persistence round-trip.

## 11. Testing Time Shifts with `Clock.offset`

`Clock.offset` creates a new `Clock` shifted from a base `Clock` by a `Duration`.

```java
Instant baseInstant = Instant.parse("2026-06-30T09:00:00Z");
Clock base = Clock.fixed(baseInstant, ZoneOffset.UTC);

Clock fiveMinutesLater = Clock.offset(base, Duration.ofMinutes(5));
Clock oneHourEarlier = Clock.offset(base, Duration.ofHours(-1));

assertEquals(baseInstant.plusSeconds(300), fiveMinutesLater.instant());
assertEquals(baseInstant.minusSeconds(3600), oneHourEarlier.instant());
```

This is a convenient way to test rules like "after 5 minutes", "1 hour before deadline", or time-dependent branches without actually waiting.

## 12. Creating a MutableClock for Advancing-Time Tests

Sometimes a test needs to advance a Clock across multiple steps in a single scenario, such as creating a reservation, advancing 14 minutes, verifying it is still valid, then advancing 1 more minute and verifying expiration. A custom test Clock can be used.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class MutableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public MutableClock(Instant initial, ZoneId zone) {
        this.current = new AtomicReference<>(Objects.requireNonNull(initial));
        this.zone = Objects.requireNonNull(zone);
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new MutableClock(instant(), newZone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }

    public void advance(Duration duration) {
        current.updateAndGet(value -> value.plus(duration));
    }

    public void set(Instant instant) {
        current.set(Objects.requireNonNull(instant));
    }
}
```

Usage example:

```java
MutableClock clock = new MutableClock(
        Instant.parse("2026-06-30T09:00:00Z"),
        ZoneOffset.UTC
);

Reservation reservation = Reservation.create(clock.instant(), Duration.ofMinutes(15));
clock.advance(Duration.ofMinutes(14));
assertFalse(reservation.isExpiredAt(clock.instant()));

clock.advance(Duration.ofMinutes(1));
assertTrue(reservation.isExpiredAt(clock.instant()));
```

`MutableClock` should only be used in tests. In the example, `withZone` creates a new Clock at the same instant with the new zone; the two instances do not share time advancement state. If a test needs multiple zone views sharing one movable source, design a wrapper sharing the same `AtomicReference`.

## 13. Testing Application Services with Clock

When an application service accepts `Clock` via constructor, unit tests can supply `Clock.fixed` without mocking static methods.

```java
@Test
void handlerUsesInjectedClock() {
    Instant fixedNow = Instant.parse("2026-06-30T09:00:00Z");
    Clock clock = Clock.fixed(fixedNow, ZoneOffset.UTC);

    OrderRepository repository = new InMemoryOrderRepository();
    Order order = anOrderWithDeadline(fixedNow.plusSeconds(600));
    repository.save(order);

    ConfirmOrderHandler handler = new ConfirmOrderHandler(repository, clock);
    handler.handle(new ConfirmOrderCommand(order.id()));

    assertEquals(OrderStatus.CONFIRMED, repository.get(order.id()).status());
}
```

The test can verify that the timestamp passed into the event or entity equals `fixedNow` exactly. This is far better than waiting on a real clock and checking an approximate time range.

For Spring integration tests, you can declare a fixed test Clock bean in test configuration or provide an override bean. Ensure test configuration can never accidentally be used in production.

## 14. Distinguishing Instant, LocalDate, and Time Zones When Using Clock

`Clock` carries a `ZoneId`, but that does not mean all temporal data in the domain should use the Clock's default zone.

### 14.1. Absolute timestamps

For events that occurred, absolute deadlines, or commit times, use `Instant`:

```java
Instant occurredAt = clock.instant();
```

`Instant` is independent of display timezone. When displaying to users, convert it to the appropriate zone.

### 14.2. Calendar dates in a business region

If a policy says "current date at the branch", the branch's zone is required:

```java
ZoneId branchZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate businessDate = LocalDate.now(clock.withZone(branchZone));
```

Do not use parameterless `LocalDate.now()` because it reads the default timezone of the host running the application. When deployed across multiple regions or differently configured containers, results may differ.

### 14.3. Do not store LocalDateTime instead of Instant when a unique point in time is needed

`LocalDateTime` holds no offset or zone. Two systems can resolve the same local datetime into two different instants. If data represents a past point in time, use `Instant` or a type with an appropriate offset. If data represents a future local schedule, also store `ZoneId` and a DST handling policy.

## 15. Expiration Time and Reservations

A common use case is creating a reservation with a time limit. Calculate `expiresAt` once when creating the reservation and store it, rather than re-adding a TTL on every read using another time source.

```java
public record Reservation(
        ReservationId id,
        Instant createdAt,
        Instant expiresAt,
        ReservationStatus status
) {
    public static Reservation create(
            ReservationId id,
            Instant now,
            Duration ttl) {
        if (ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        return new Reservation(
                id,
                now,
                now.plus(ttl),
                ReservationStatus.ACTIVE
        );
    }

    public boolean isExpiredAt(Instant now) {
        return !now.isBefore(expiresAt);
    }
}
```

Here `expiresAt` is an exclusive boundary: the reservation is valid when `now < expiresAt`; at exact `expiresAt`, the reservation is expired. If the business specifies otherwise, change the condition and document it clearly.

### 15.1. Do not recalculate TTL from the current time

Do not reassign `expiresAt = clock.instant().plus(ttl)` every time a reservation is loaded, or the expiration will continuously slide forward. The expiration time is part of business data established at creation or deliberate extension.

### 15.2. Extension is a business behavior

If a reservation is allowed to be extended, provide a method like `extendUntil(newExpiry, now)` with explicit preconditions: the reservation is still active, unconsumed, and extension count or maximum limits are respected. Do not silently update deadlines merely on a read.

## 16. Clock and Scheduled Jobs

Scheduled jobs commonly check for items due for action, such as expired reservations or contracts due to transition state. `Clock` can be used to establish the `now` timestamp for a job run:

```java
@Component
public class ExpireReservationsJob {
    private final Clock clock;
    private final ReservationRepository reservations;

    public ExpireReservationsJob(Clock clock,
                                 ReservationRepository reservations) {
        this.clock = clock;
        this.reservations = reservations;
    }

    @Scheduled(fixedDelayString = "PT30S")
    public void run() {
        Instant now = clock.instant();
        reservations.findActiveExpiringAtOrBefore(now)
                .forEach(reservation -> expire(reservation, now));
    }

    private void expire(Reservation reservation, Instant now) {
        reservation.expireAt(now);
        reservations.save(reservation);
    }
}
```

This is an illustrative example; real jobs must address batching, pagination, locking/claiming so multiple instances do not process the same reservation, idempotency, and transactions. Querying "due" items should align with the `expiresAt <= now` boundary condition.

### 16.1. Repeated runs and multiple instances

A scheduled job may rerun after a restart or run concurrently on multiple instances. The domain method `expireAt` should be idempotent or check state before mutating. Optimistic locking, batch claiming, distributed scheduler locks, or appropriate queues can be used.

Clock injection helps test time conditions, yet does not prevent two workers from processing the same record. Concurrency control must still be designed separately.

### 16.2. Do not use Clock to replace a scheduler

`Clock` tells "what time is it now"; the scheduler decides "when to run the job". Those are two different responsibilities. A test can advance a `MutableClock`, yet a real scheduler will not automatically trigger according to that Clock unless the scheduler is specifically designed to share the same time source.

## 17. Wall-Clock Time and Monotonic Time

`Clock` represents wall-clock time: calendar time displayed by the system, which can be adjusted by NTP synchronization, administrators, or virtualization environments. Thus, time can jump forward or backward.

For business timestamps, `Instant` from `Clock` is suitable. However, to measure execution duration within a process—such as "how many milliseconds did this method take"—do not subtract two `Clock` reads if accurate elapsed time is required.

In Java, use `System.nanoTime()` for measuring relative elapsed duration within the same process:

```java
long started = System.nanoTime();
performWork();
long elapsedNanos = System.nanoTime() - started;
```

`nanoTime()` is not a calendar timestamp and cannot be stored as a business point in time. It is only for measuring elapsed intervals. In tests, a separate ticker/monotonic abstraction can be introduced if duration must be controlled without actually waiting.

## 18. Distributed Clocks and Clock Skew

Injecting `Clock` lets one service control its own time source, yet multiple services can still have skewed clocks. One node may run a few seconds ahead of another; NTP reduces skew but does not create a perfect global clock.

When a cross-context rule depends on time:

- Identify which context is the authoritative source for a timestamp or deadline.
- Use timestamps issued by the owner when appropriate instead of letting each consumer recompute them.
- Design skew tolerances if the business permits.
- Use sequence/version or authoritative status when ordering matters, rather than relying solely on timestamps.
- For leases/locks needing high consistency, consider database time or lease mechanisms with fencing tokens.
- Do not assume a larger timestamp always means an event occurred later across every node.

For example, Inventory creates `expiresAt` for a reservation and stores that value. Sales does not add 15 minutes using Sales's own Clock to infer the same deadline. Inventory owns the reservation and decides whether the reservation has expired.

## 19. Using Database Time When Appropriate

Some decisions require time consistent with the database executing the transaction. For example, updating a record with `expires_at <= CURRENT_TIMESTAMP` can use the database clock inside the statement to avoid skew between application nodes and the database.

```sql
UPDATE reservation
SET status = 'EXPIRED', expired_at = CURRENT_TIMESTAMP
WHERE reservation_id = :id
  AND status = 'ACTIVE'
  AND expires_at <= CURRENT_TIMESTAMP;
```

If the same timestamp must go into a domain event or audit record, pick a consistent time source and understand database timestamp semantics. Some databases distinguish transaction timestamp, statement timestamp, and wall-clock timestamp. Check the specific database engine.

Do not randomly mix `Clock.instant()` in the application with `CURRENT_TIMESTAMP` in the database on the same boundary rule without designating an authoritative source. Small skews can cause the two places to make conflicting decisions.

## 20. Common Mistakes When Using Clock

| Mistake | Consequence | Improvement |
|---|---|---|
| Calling `Instant.now()` across many layers | Hidden time dependency, flaky tests | Inject `Clock` at the boundary and pass `Instant` |
| Injecting `Clock` into every Entity | Unnecessary infrastructure coupling on domain objects | Pass timestamp into the behavior needing it |
| Reading `Clock` multiple times in one command | Rules evaluate against different timestamps | Capture one `Instant` for consistent decisions |
| Using parameterless `LocalDate.now()` | Depends on host timezone | Use `LocalDate.now(clock.withZone(zone))` |
| Using `Clock` to measure elapsed time | Wall clock can jump forward/backward | Use `System.nanoTime()` or a monotonic ticker |
| Testing with `Thread.sleep()` | Slow and flaky tests | Use `Clock.fixed`, `Clock.offset`, or `MutableClock` |
| Adding TTL on every read | Deadline continually slides forward | Compute and store `expiresAt` at creation/extension |
| Treating timeouts as business expiration | Confuses technical timeouts with domain deadlines | Model the two concepts separately |
| Using the default timezone | Differences across deployment environments | Use explicit `ZoneId` |
| Relying on timestamps to order distributed events | Clock skew breaks ordering | Use version/sequence or owner state |
| Using `Clock.fixed` in production | Time never advances | Only configure `Clock.fixed` in tests |
| Assuming `Clock` solves concurrency | Multiple workers can still update the same record | Use transactions, locks, versions, or claiming |

## 21. Testing Important Time Scenarios

A strong test suite should cover:

### 21.1. Boundary testing

- Immediately before start time.
- Exactly at start time.
- Immediately before end time.
- Exactly at end time.
- Immediately after end time.

The `[start, end)` rule typically requires `start` to be included and `end` to be excluded.

### 21.2. Time progression testing

- Reservation remains valid before `expiresAt`.
- Reservation expires at `expiresAt` under end-exclusive rules.
- Extension succeeds only in permitted states.
- Job running multiple times produces no duplicate side effects.

### 21.3. Calendar date and timezone testing

- Month transitions and leap years.
- End of day in the business `ZoneId`.
- DST gaps/overlaps in regions with clock changes.
- Same `Instant` rendering as different `LocalDate` values in different zones.

### 21.4. Persistence testing

- Timestamp round-trips through the database preserve promised precision.
- Deadline comparisons use the same boundary rule.
- Expiration queries match the domain method `isExpiredAt`.
- Two concurrent workers do not corrupt state transitions.

## 22. Process for Introducing Clock into an Existing Codebase

When a system already has many direct calls to the system clock, migrate incrementally:

1. Locate calls to `Instant.now()`, `LocalDate.now()`, `LocalDateTime.now()`, and `System.currentTimeMillis()` in business code.
2. Classify their purpose: business timestamp, local date, deadline, or elapsed time measurement.
3. Create a `Clock` bean or dependency at the composition root.
4. Inject `Clock` into application services or domain services needing it.
5. Capture one timestamp per command where appropriate.
6. Refactor domain methods to accept explicit `Instant`/`LocalDate` parameters.
7. Use `Clock.fixed` in tests and add boundary tests.
8. Verify persistence precision, timezones, and related queries.
9. Keep `System.nanoTime()` for measuring relative durations.
10. Remove remaining direct system clock calls from domain logic.

Do not mechanically replace every time call in the codebase with `Clock`. For example, telemetry or logging can use framework timestamps. Focus on business decisions and logic needing deterministic tests.

## 23. Clock Design and Testing Checklist

- [ ] Time source is explicitly declared via dependency injection.
- [ ] Production uses an appropriate system Clock, usually UTC for absolute timestamps.
- [ ] Tests use `Clock.fixed` or a shiftable Clock.
- [ ] Domain methods receive explicit timestamps whenever rules depend on time.
- [ ] `Clock` is not injected into every Entity when passing an `Instant` suffices.
- [ ] One use case uses the same timestamp for decisions requiring consistency.
- [ ] Timestamp meanings (`received`, `decided`, `occurred`, `committed`) are named clearly.
- [ ] Business timezone is specified via `ZoneId`, independent of default timezone.
- [ ] `Instant`, `LocalDate`, `Duration`, and `Period` are clearly distinguished.
- [ ] Deadlines and TTLs are computed once and stored as business data.
- [ ] Boundary rules are tested before, at, and after deadlines.
- [ ] `Clock` is not used to measure elapsed time requiring monotonicity.
- [ ] Clock skew and authoritative time sources are accounted for in distributed systems.
- [ ] Scheduled jobs implement locking/claiming/idempotency across multiple instances.
- [ ] Database queries and domain methods share the same temporal semantics.
- [ ] No tests rely on `Thread.sleep()` when `Clock` can be controlled directly.

## 24. Connecting with Other DDD Concepts

`Clock` helps the application control its time source when orchestrating use cases. Aggregates receive explicit timestamps to guard invariants such as confirmation deadlines, reservation windows, or validity periods. Value Objects can represent `ValidityPeriod`, `ReservationWindow`, or `Deadline`; Domain Events store the business occurrence timestamp; Repositories persist timestamps alongside Aggregate state.

When integrating across bounded contexts, identify which context owns the deadline and emits authoritative timestamps. Other contexts should use published timestamps or event contracts rather than recalculating via local clocks. For long-running workflows, a Saga/Process Manager can use `Clock` to check step timeouts, while still needing durable state, idempotency, and handling for undetermined outcomes.

Injecting `Clock` makes time an explicit and controllable dependency. Combined with immutable Value Objects, Aggregate behaviors accepting explicit timestamps, and boundary tests, the domain model becomes clearer, reproducible, and more reliable whenever business rules depend on time.
