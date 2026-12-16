# Putting Valid State into Constructors or Appropriate Data Types

An object is often created first and then populated through multiple method calls to fill in data, configure dependencies, or move it into a usable state. This approach introduces temporal dependency: callers must remember to invoke the right steps, in the right order, and before the object is used. If a step is missed, the object still exists, yet in an invalid or unready state.

For instance, a `Reservation` is created first with `seatId = null` and `startTime = null`, and then the caller sequentially invokes `setSeat`, `setStartTime`, and `confirm`. Every call site must know the initialization sequence. When a new required field is added, all existing callers may have to be updated. This is a form of temporal coupling: correctness depends on the chronological order of operations.

A safer design moves required data and validity rules into the constructor, factory, or dedicated data types. Once construction succeeds, the object already satisfies its required invariants and can be used immediately according to its contract. This reduces intermediate states, clarifies responsibility, and limits how much internal ordering callers must know.

After this lesson, you will be able to:

- Identify objects that can be created in an invalid state or depend on an initialization call sequence.
- Move required data and invariants into constructors or factories.
- Use value objects and specialized data types to represent valid values.
- Distinguish valid object initialization from external system connectivity or readiness.
- Design explicit builders or state transitions when creation genuinely involves multiple steps.
- Write tests to ensure an object cannot be used before required conditions are satisfied.

## 1. Temporal Coupling During Initialization

Temporal coupling occurs when an operation is correct only if one or more prior operations have already been performed in a certain order. During object initialization, callers may have to remember a sequence such as:

1. Create the object.
2. Assign required fields.
3. Configure dependencies.
4. Call `initialize()` or `start()`.
5. Only then call business methods.

If this sequence is not made explicit in types or contracts, the object can be used prematurely.

```java
final class Reservation {
    private SeatId seatId;
    private Instant startTime;
    private Instant endTime;
    private boolean initialized;

    Reservation() {}

    void setSeat(SeatId seatId) {
        this.seatId = seatId;
    }

    void setTime(Instant startTime, Instant endTime) {
        this.startTime = startTime;
        this.endTime = endTime;
    }

    void initialize() {
        if (seatId == null || startTime == null || endTime == null) {
            throw new IllegalStateException("Reservation does not have enough data");
        }
        if (!startTime.isBefore(endTime)) {
            throw new IllegalStateException("Invalid time range");
        }
        initialized = true;
    }

    void confirm() {
        if (!initialized) {
            throw new IllegalStateException("Must call initialize first");
        }
        // Confirm reservation.
    }
}
```

Callers must know that `confirm()` can only be called after `setSeat()`, `setTime()`, and `initialize()`. If any code path forgets `initialize()`, the error surfaces only at runtime. If `Reservation` is passed to another module before initialization finishes, that module must also understand the internal sequence.

```mermaid
flowchart LR
    Create[Create empty Reservation] --> SetSeat[Set seat]
    SetSeat --> SetTime[Set time]
    SetTime --> Init[initialize]
    Init --> Confirm[confirm]
```

Each step is a point where a caller can forget, call out of order, or let the object escape prematurely.

## 2. Constructors Guarantee Valid State Upon Creation

If an object has no valid meaning without `seatId`, `startTime`, or `endTime`, require those values directly in the constructor and validate them before the constructor returns.

```java
final class Reservation {
    private final SeatId seatId;
    private final Instant startTime;
    private final Instant endTime;

    Reservation(SeatId seatId, Instant startTime, Instant endTime) {
        this.seatId = Objects.requireNonNull(seatId, "seatId");
        this.startTime = Objects.requireNonNull(startTime, "startTime");
        this.endTime = Objects.requireNonNull(endTime, "endTime");

        if (!startTime.isBefore(endTime)) {
            throw new IllegalArgumentException("startTime must be before endTime");
        }
    }

    void confirm() {
        // The object already has required data and a valid time range.
    }
}
```

Once the constructor completes, every `Reservation` instance has a valid seat and time range. Callers do not need to call an extra `initialize()` method to make the object usable.

`final` fields help protect references after initialization. If the field types are also immutable, the object is easier to share and test. `final` does not automatically make an object immutable if it holds mutable collections or nested objects; nested references must be controlled as well.

Constructors should check invariants belonging to the object itself. They should not perform heavy external work such as network calls, writing data, or triggering transactions. Valid initialization guarantees internal state, whereas connecting to external services belongs to a separate lifecycle or readiness step.

## 3. Putting Rules into Appropriate Data Types

A large constructor may end up repeating checks such as non-empty codes, positive quantities, or valid time intervals. If a value has its own rules and is used in multiple places, create a value object so the rules live alongside the data.

```java
record SeatId(String value) {
    SeatId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("SeatId must not be blank");
        }
    }
}

record TimeRange(Instant start, Instant end) {
    TimeRange {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");
        if (!start.isBefore(end)) {
            throw new IllegalArgumentException("Invalid time range");
        }
    }
}

final class Reservation {
    private final SeatId seatId;
    private final TimeRange period;

    Reservation(SeatId seatId, TimeRange period) {
        this.seatId = Objects.requireNonNull(seatId, "seatId");
        this.period = Objects.requireNonNull(period, "period");
    }
}
```

Once `SeatId` or `TimeRange` is constructed successfully, the value already satisfies its own rules. `Reservation` can focus on reservation-level invariants without needing to know how to validate seat strings or compare two timestamps.

Dedicated data types also prevent mixing up values of the same primitive type. A function taking `String seatId` and `String customerId` can easily receive arguments in the wrong order. Using `SeatId` and `CustomerId` makes the signature express intent accurately and lets the compiler catch such mistakes.

## 4. Using Factories When Creation Has Multiple Rules or Choices

Constructors work well when creation is relatively straightforward. If creation requires choosing among multiple cases, performing complex validation, or returning explicit domain errors, static factories can make the API clearer.

```java
final class Reservation {
    private final SeatId seatId;
    private final TimeRange period;

    private Reservation(SeatId seatId, TimeRange period) {
        this.seatId = seatId;
        this.period = period;
    }

    static Reservation create(SeatId seatId, TimeRange period) {
        Objects.requireNonNull(seatId, "seatId");
        Objects.requireNonNull(period, "period");
        return new Reservation(seatId, period);
    }
}
```

Factories can be named after business intent, such as `forWalkIn`, `forScheduledVisit`, or `fromValidatedRequest`. When multiple creation paths exist, factory names help callers express intent and help the module enforce shared invariants.

If inputs come from users or APIs and errors must be returned as data rather than exceptions, a factory can return a result type like `Result<Reservation, ValidationError>`. What matters is never returning a half-valid `Reservation` and forcing callers to remember a corrective method.

## 5. Distinguishing Required and Optional Data

Not every field is required. Designs should clearly distinguish between data required for an object to exist and data that may validly be absent.

| Data category | How to represent | Example |
|---|---|---|
| Required | Non-null constructor parameter | `Reservation(SeatId, TimeRange)` |
| Meaningfully optional | `Optional<T>` or controlled nullable type | Booking note may be absent |
| Business default | Default explicitly resolved in factory/config | Default notification language from profile |
| Appears only in a later state | Separate types/states or explicit transitions | Confirmation code exists only after payment is accepted |

Avoid using `null` to represent multiple meanings such as "not entered", "not applicable", "pending load", and "failed". If different states carry distinct business meanings, represent them with explicit types or states.

For example, rather than a nullable `String confirmationCode`, use `Optional<ConfirmationCode>` if lacking a code is a valid state that callers must handle. If the object should only exist once a code is present, require the code in the constructor and do not use `Optional`.

## 6. Do Not Expose the Object Before Initialization Completes

Even when a constructor performs validation, the object can still be misused if `this` escapes before the constructor finishes. Avoid:

- Registering `this` on an event bus inside the constructor.
- Passing `this` to a thread or callback that may execute immediately.
- Calling methods that can invoke callbacks back into the object before all fields are assigned.
- Calling overridable methods from a constructor when subclasses may not yet be initialized.

These situations allow external code to observe a partially initialized object. Finish assigning fields and establishing invariants before publishing the reference. If callback registration or processing needs to start, use a separate wiring step after the object has been validly constructed and express that lifecycle explicitly.

## 7. When a Process Genuinely Has Multiple Stages, Model State Explicitly

Not every object can be complete in a single constructor. A network connection may need configuring, opening, and authenticating; a payment workflow may move through `Created`, `Authorized`, `Captured`, and `Refunded`.

In these cases, do not use a mutable object with several booleans such as `initialized`, `connected`, and `authenticated` without clear rules. Model the lifecycle or state transitions explicitly.

For example, separating valid configuration from a ready connection:

```java
record DatabaseConfig(URI endpoint, Duration timeout) {
    DatabaseConfig {
        Objects.requireNonNull(endpoint);
        Objects.requireNonNull(timeout);
        if (!endpoint.isAbsolute() || timeout.isNegative() || timeout.isZero()) {
            throw new IllegalArgumentException("Invalid DatabaseConfig");
        }
    }
}

final class DatabaseClient {
    private final DatabaseConfig config;

    DatabaseClient(DatabaseConfig config) {
        this.config = Objects.requireNonNull(config);
    }

    ConnectedDatabase connect() {
        // Perform I/O with timeout and return an explicit connected state.
        return openConnection(config);
    }
}
```

`DatabaseClient` can be constructed with valid configuration before making a network connection. The `connect()` method executes the side-effecting step and returns `ConnectedDatabase` only when the connection succeeds. Callers will not confuse a configured client with an active connection.

```mermaid
stateDiagram-v2
    [*] --> Configured: create with valid DatabaseConfig
    Configured --> Connected: connect succeeds
    Configured --> Failed: connect fails
    Connected --> Closed: close
    Failed --> Configured: retry connection per policy
    Closed --> [*]
```

When a workflow has multiple business stages, distinct types such as `DraftOrder`, `ValidatedOrder`, and `ConfirmedOrder` can indicate which operations are permitted in each state. There is no need to create a separate type for every minor state; use them when they prevent out-of-order calls and make the contract clearer.

## 8. Builders for Objects with Many Optional Fields

When a constructor has too many parameters, a builder can make construction easier to read and write. However, a builder must never become an excuse for the target object to exist in an invalid state.

```java
final class ReportRequest {
    private final DateRange range;
    private final ReportFormat format;
    private final Optional<CustomerId> customer;

    private ReportRequest(Builder builder) {
        this.range = Objects.requireNonNull(builder.range, "range");
        this.format = Objects.requireNonNull(builder.format, "format");
        this.customer = Optional.ofNullable(builder.customer);
    }

    static Builder builder() {
        return new Builder();
    }

    static final class Builder {
        private DateRange range;
        private ReportFormat format;
        private CustomerId customer;

        Builder range(DateRange range) {
            this.range = range;
            return this;
        }

        Builder format(ReportFormat format) {
            this.format = format;
            return this;
        }

        Builder customer(CustomerId customer) {
            this.customer = customer;
            return this;
        }

        ReportRequest build() {
            return new ReportRequest(this);
        }
    }
}
```

The builder can be configured step by step, yet `ReportRequest` is created only when `build()` validates all required fields. If `build()` fails, no half-valid request is ever returned.

For critical required fields, you can provide a starting builder that requires parameters or use a static factory to prevent omissions. For small objects, a direct constructor is usually simpler than a builder.

## 9. Constructor Validation Does Not Replace Boundary Validation

Data coming from HTTP requests, files, message brokers, or databases may be untrusted. It must be validated and converted at the boundary before creating domain objects.

For example, an incoming request contains:

```json
{
  "seatId": "A-12",
  "startTime": "2026-12-15T10:00:00Z",
  "endTime": "2026-12-15T09:00:00Z"
}
```

The API adapter parses the strings into `SeatId` and `TimeRange`. When constructing `TimeRange`, the type rejects an interval whose end time precedes its start time. Domain objects accept only types that already represent valid values.

Multiple validation layers can serve different purposes:

- **Protocol validation:** Is the JSON well-formed and do fields have expected types and formats?
- **Domain validation:** Are the values valid in business terms?
- **State validation:** Is the operation valid given the current state?
- **Authorization:** Does the caller have permission to perform the operation?

Never treat constructor success as proof that the caller is authorized to perform an action. Access rights must be verified at the appropriate security boundary or use case.

## 10. Valid Initialization and Dependency Injection

Constructor injection ensures an object receives all required collaborators right when it is created:

```java
final class ConfirmReservation {
    private final ReservationRepository reservations;
    private final Clock clock;

    ConfirmReservation(ReservationRepository reservations, Clock clock) {
        this.reservations = Objects.requireNonNull(reservations);
        this.clock = Objects.requireNonNull(clock);
    }
}
```

The object does not look up repositories via a service locator and cannot exist missing a collaborator. The composition root selects implementations and supplies the dependencies.

However, do not query repositories, open connections, or call external APIs inside a constructor just to check whether a dependency is alive. Constructors should validate references and local invariants. Infrastructure availability belongs to health checks, readiness probes, or a deliberate startup step with explicit timeouts and failure policies.

Distinguish three states:

| State | Meaning |
|---|---|
| Object validly initialized | Required fields and local invariants are satisfied |
| Dependencies wired | Appropriate implementations have been supplied by the composition root/DI |
| System ready | External resources or services can currently serve requests |

An object can be validly initialized and wired even when an external system is temporarily disconnected. Do not collapse all of these states into a single `initialized` boolean.

## 11. Avoiding Invalid States Caused by Setters and Nullable Fields

Warning signs to review:

- A no-arg constructor creates an empty object and requires callers to invoke multiple setters.
- Required fields can remain null for much of the object's lifetime.
- Business methods must check `initialized` or multiple state flags before running.
- Multiple callers must remember the same initialization sequence.
- The object is passed to another module before `initialize()` finishes.
- A field carries multiple meanings when null, such as missing, not applicable, or not yet loaded.
- The constructor merely assigns fields without checking invariants, causing errors to appear in later operations.

Not every setter is wrong. Setters can be reasonable for configuration that genuinely changes over time or for an aggregate that exposes state-updating behavior. The problem is using setters to finish supplying required data that an object needs from the very moment it exists.

## 12. Testing Valid State Upon Object Creation

Tests should verify both successful creation cases and inputs that violate invariants.

| Test type | What to verify | Example |
|---|---|---|
| Constructor test | Required data cannot be omitted | `Reservation(null, period)` is rejected |
| Value object test | Invalid values are rejected at type creation | `TimeRange(start >= end)` cannot be created |
| Factory test | Every creation path returns only valid objects | `Reservation.create(...)` returns clear validation errors |
| Builder test | `build()` validates required fields | Missing `range` or `format` prevents request creation |
| State transition test | Transitions follow rules only | Cannot confirm a cancelled reservation |
| Composition test | Required dependencies are wired | Application context starts with valid bindings |

Example:

```java
@Test
void rejectsInvalidTimeRange() {
    Instant start = Instant.parse("2026-12-15T10:00:00Z");
    Instant end = Instant.parse("2026-12-15T09:00:00Z");

    assertThrows(
        IllegalArgumentException.class,
        () -> new TimeRange(start, end)
    );
}

@Test
void createsReservationWithValidRequiredData() {
    Reservation reservation = new Reservation(
        new SeatId("A-12"),
        new TimeRange(
            Instant.parse("2026-12-15T10:00:00Z"),
            Instant.parse("2026-12-15T11:00:00Z")
        )
    );

    assertNotNull(reservation);
}
```

There is no need to test every trivial getter. Focus on invariants, boundary values, public factories/builders, and the state sequences callers are permitted to execute.

## 13. Process for Moving Valid State into Data Types

When designing a new object or refactoring one that relies heavily on setters, follow these steps:

1. **List invariants.** What must always hold true for the object to make sense?
2. **Categorize data.** Which fields are required, optional, have defaults, or appear only in later states?
3. **Choose representations.** Use value objects for values with their own rules; avoid indistinguishable primitives/strings when mix-ups are possible.
4. **Design constructors/factories.** Accept all required data and reject invalid inputs before exposing the object.
5. **Protect post-creation state.** Use `final` fields, immutable data, or controlled mutation methods.
6. **Model lifecycle if needed.** Use state transitions or distinct types for genuinely separate stages; avoid implicit setter sequences.
7. **Separate I/O from construction.** Validate local configuration during creation; verify readiness through separate operational mechanisms.
8. **Test invariants and ordering.** Verify half-valid objects cannot be constructed and behaviors cannot be invoked before required steps.

If an object requires a long initialization workflow because it coordinates multiple services, consider a factory or application service to orchestrate the process. Domain objects are created once domain data is valid; infrastructure steps have their own explicitly represented lifecycles.

## Key Takeaways

Objects should be constructed in a valid state so callers do not have to remember an exact sequence of setters or `initialize()` calls. Move required data and invariants into constructors, factories, or value objects; clearly separate optional data from fields that only exist in later states. When a process genuinely has multiple stages, model state transitions instead of leaving a mutable object with implicit flags. Constructors validate local state but should not perform network I/O; the composition root wires dependencies and health/readiness checks verify external availability. Testing creation rules and state transitions reduces temporal coupling, protects contracts, and makes objects safer to share across modules.
