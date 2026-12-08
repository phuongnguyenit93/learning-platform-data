# Separating Environment Configuration While Keeping Business Contracts Consistent

A Java application typically runs in multiple environments: local development on a personal machine, integration testing (*staging*), and *production*. Each environment may require different storage backends, service addresses, credentials, timeouts, and resource management policies. Nevertheless, the business operation "create a valid booking and save it" must retain the same meaning everywhere.

With **Dependency Injection (DI)**, we can place implementation selection and infrastructure configuration at the **composition root**—where objects are created, wired, and have their lifecycles managed. `BookingService` needs only a `BookingRepository` contract via its constructor, while the composition root selects `InMemoryBookingRepository` for local runs or `JdbcBookingRepository` for database-backed environments. This is an application of **Inversion of Control (IoC)**: the service receives already-assembled collaborators rather than reading configuration and instantiating infrastructure itself.

This lesson belongs to the **Composition Configuration** chapter. The focus is on **separating configuration by environment while preserving business contracts**, validating configuration at startup, testing assembly in plain Java, and recognizing scope and lifecycle issues before adopting a DI container.

## 1. Distinguishing Environment Configuration from Business Rules

Consider the booking creation feature. Across all environments, `BookingService` must perform three steps:

1. Validate input data.
2. Create a `Booking` with a timestamp obtained via `Clock`.
3. Call `BookingRepository.save(booking)`.

What differs between environments is **how the repository performs the save operation**:

| Environment | Illustrative Repository | Required Configuration | What Must Not Change |
| --- | --- | --- | --- |
| `LOCAL` | `InMemoryBookingRepository` | Select `LOCAL` environment | Booking data, validation rules, `save` contract |
| `STAGING` | `JdbcBookingRepository` | Staging DB URL, account, and staging credentials | API and business behavior of `BookingService` |
| `PRODUCTION` | `JdbcBookingRepository` | Production DB URL, production credentials, specific operational config | API and business behavior of `BookingService` |

`LOCAL` in this example is a learning mode; in-memory data is lost when the process stops. `STAGING` and `PRODUCTION` use JDBC to illustrate external configuration. Actually running those two modes requires a JDBC driver, a database, and an appropriate table. The JDBC code below illustrates the DI boundary and does not include connection pooling, migrations, or production operational procedures.

An important distinction:

- **Composition configuration** answers "which adapter is used, what URL/credentials does it need, and who manages its instance?".
- **Business rules** answer "when is a booking valid, in what workflow is it saved, and what result is returned?".
- **Per-request data** includes `bookingId` and the amount for a single call; these values are not application configuration.

If an environment intentionally alters a business rule, that should be an explicit product or business policy decision. Do not turn the environment name into an implicit condition causing a service to skip required steps.

## 2. The Right Place for Implementation Selection Decisions

Composition diagram:

```mermaid
flowchart TD
    ENV["Env vars BOOKING_ENV, BOOKING_JDBC_*"] --> CONFIG["AppConfig.from(...) — read and validate"]
    CONFIG --> ROOT["CompositionRoot.build(config, clock)"]
    ROOT --> CHOICE{"Environment?"}
    CHOICE -->|"LOCAL"| MEM["InMemoryBookingRepository"]
    CHOICE -->|"STAGING / PRODUCTION"| JDBC["JdbcBookingRepository"]
    ROOT --> CLOCK["Clock"]
    MEM --> SERVICE["BookingService(BookingRepository, Clock)"]
    JDBC --> SERVICE
    CLOCK --> SERVICE
    SERVICE --> CALL["create(bookingId, amount)"]
```

The composition root knows **the environment name, concrete implementations, and infrastructure configuration**; `BookingService` sees only the contract. The dependency path in business logic is always:

```mermaid
flowchart LR
    APP["Entry point"] --> S["BookingService"]
    S --> R["BookingRepository"]
    S --> C["Clock"]
    MEM["InMemoryBookingRepository"] -. "implements" .-> R
    JDBC["JdbcBookingRepository"] -. "implements" .-> R
```

When switching environments, the `BookingService → BookingRepository` edge does not change. Only **the instance at the other end of that edge** changes at the composition root. This is the goal of separating configuration: changing infrastructure choices without modifying business code.

A composition root may consist of several small functions to read config, build clients, build repositories, and assemble services. What must be preserved is **a traceable assembly flow** from the entry point to every dependency; do not let scattered services read environment variables and call `new` on adapters themselves.

## 3. Design a Unified Contract Before Writing Configuration

The repository contract can be very small:

```java
interface BookingRepository {
    // Save a new booking; if unable to save, report an error to the caller.
    void save(Booking booking);
}
```

`BookingService` declares its dependencies directly and does not accept an environment name:

```java
final class BookingService {
    private final BookingRepository repository;
    private final java.time.Clock clock;

    BookingService(BookingRepository repository, java.time.Clock clock) {
        this.repository =
            java.util.Objects.requireNonNull(repository, "repository");
        this.clock = java.util.Objects.requireNonNull(clock, "clock");
    }

    Booking create(String id, int amount) {
        Booking booking = new Booking(id, amount, clock.instant());
        repository.save(booking);
        return booking;
    }
}
```

In this example, `Booking` is responsible for validating the ID format and amount, while the service coordinates creation/saving. The service does not need to know whether data lives in a `Map` or an SQL table. For two adapters to be genuinely interchangeable, you must agree not only on method signatures but also on **semantics**: for example, saving a new booking, handling duplicate IDs, and throwing an error when saving fails. An adapter that silently drops errors or mutates data breaks substitutability even if it implements the interface properly.

There is no need to create an interface for every single class just to vary configuration. Interfaces have the clearest value where a role is stable and has multiple implementations, or where fakes are needed for testing.

## 4. Model Configuration Before Creating Objects

To separate responsibilities, startup code reads `System.getenv()` **once**, passes it to a parse function, and forwards only **validated configuration** to the composition root. As a result:

- The parser can be tested with `Map<String, String>` without altering real environment variables on the test machine.
- Mistyped environment names like `PRODUTION` are rejected clearly.
- If `STAGING` or `PRODUCTION` lacks a JDBC URL or credentials, the application does not silently fall back to in-memory storage.
- The service does not hold the full configuration, especially credentials it does not need to know.

Note that **configuration validity** does not mean the database is reachable. The parser only verifies that required values are present; connectivity, schema, and write permissions must be checked in integration tests or an appropriate readiness step.

A short decision table:

| `BOOKING_ENV` Value | Action Needed | Result |
| --- | --- | --- |
| `LOCAL` | Create in-memory repository | No JDBC config required |
| `STAGING` | Check the three `BOOKING_JDBC_*` variables | Create JDBC repository using staging config |
| `PRODUCTION` | Check the three `BOOKING_JDBC_*` variables | Create JDBC repository using production config |
| Empty or other value | Report configuration error | Do not build object graph |

This policy **intentionally has no `LOCAL` default**. When an environment expects durable persistence but configuration is missing, automatically falling back to memory can cause data loss without operators noticing.

## 5. Complete Plain Java Example

We build a console application compilable with **JDK 8 or higher**. `LOCAL` mode runs immediately, while `STAGING` and `PRODUCTION` require a JDBC driver, valid connection URL, and a `bookings` table. Both modes share the same `BookingService` and the same invocation from the program.

Create `EnvironmentCompositionDemo.java`:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Clock;
import java.time.Instant;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;

final class Booking {
    private final String id;
    private final int amount;
    private final Instant createdAt;

    Booking(String id, int amount, Instant createdAt) {
        if (id == null || !id.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("invalid id");
        }
        if (amount < 0) {
            throw new IllegalArgumentException("amount must be >= 0");
        }
        this.id = id;
        this.amount = amount;
        this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
    }

    String id() {
        return id;
    }

    int amount() {
        return amount;
    }

    Instant createdAt() {
        return createdAt;
    }
}

interface BookingRepository {
    void save(Booking booking);
}

final class InMemoryBookingRepository implements BookingRepository {
    private final ConcurrentHashMap<String, Booking> bookings =
        new ConcurrentHashMap<>();

    @Override
    public void save(Booking booking) {
        Objects.requireNonNull(booking, "booking");
        Booking previous = bookings.putIfAbsent(booking.id(), booking);
        if (previous != null) {
            throw new IllegalStateException("Booking ID already exists");
        }
    }

    Booking find(String id) {
        return bookings.get(id);
    }
}

final class JdbcBookingRepository implements BookingRepository {
    private final String url;
    private final String user;
    private final String password;

    JdbcBookingRepository(String url, String user, String password) {
        this.url = Objects.requireNonNull(url, "url");
        this.user = Objects.requireNonNull(user, "user");
        this.password = Objects.requireNonNull(password, "password");
    }

    @Override
    public void save(Booking booking) {
        Objects.requireNonNull(booking, "booking");
        String sql =
            "INSERT INTO bookings (id, amount, created_at) VALUES (?, ?, ?)";

        try (Connection connection =
                 DriverManager.getConnection(url, user, password);
             PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setString(1, booking.id());
            statement.setInt(2, booking.amount());
            statement.setTimestamp(3,
                Timestamp.from(booking.createdAt()));
            statement.executeUpdate();

        } catch (SQLException exception) {
            throw new IllegalStateException("Failed to save booking",
                exception);
        }
    }
}

final class BookingService {
    private final BookingRepository repository;
    private final Clock clock;

    BookingService(BookingRepository repository, Clock clock) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    Booking create(String id, int amount) {
        Booking booking = new Booking(id, amount, clock.instant());
        repository.save(booking);
        return booking;
    }
}

enum RuntimeEnvironment {
    LOCAL, STAGING, PRODUCTION
}

final class AppConfig {
    private final RuntimeEnvironment environment;
    private final String jdbcUrl;
    private final String jdbcUser;
    private final String jdbcPassword;

    private AppConfig(RuntimeEnvironment environment,
                      String jdbcUrl, String jdbcUser, String jdbcPassword) {
        this.environment = Objects.requireNonNull(environment, "environment");
        this.jdbcUrl = jdbcUrl;
        this.jdbcUser = jdbcUser;
        this.jdbcPassword = jdbcPassword;
    }

    static AppConfig from(Map<String, String> values) {
        Objects.requireNonNull(values, "values");
        String raw = required(values, "BOOKING_ENV");

        RuntimeEnvironment environment;
        try {
            environment = RuntimeEnvironment.valueOf(
                raw.trim().toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException exception) {
            throw new IllegalArgumentException(
                "BOOKING_ENV accepts only LOCAL, STAGING, PRODUCTION", exception);
        }

        if (environment == RuntimeEnvironment.LOCAL) {
            // JDBC is not needed when using the in-memory repository.
            return new AppConfig(environment, null, null, null);
        }

        return new AppConfig(
            environment,
            required(values, "BOOKING_JDBC_URL"),
            required(values, "BOOKING_JDBC_USER"),
            required(values, "BOOKING_JDBC_PASSWORD")
        );
    }

    private static String required(Map<String, String> values, String key) {
        String value = values.get(key);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException(
                "Missing configuration value: " + key);
        }
        return value;
    }

    RuntimeEnvironment environment() {
        return environment;
    }

    String jdbcUrl() {
        return jdbcUrl;
    }

    String jdbcUser() {
        return jdbcUser;
    }

    String jdbcPassword() {
        return jdbcPassword;
    }
}

final class CompositionRoot {
    private CompositionRoot() {
    }

    static BookingRepository repositoryFor(AppConfig config) {
        Objects.requireNonNull(config, "config");

        switch (config.environment()) {
            case LOCAL:
                return new InMemoryBookingRepository();
            case STAGING:
            case PRODUCTION:
                return new JdbcBookingRepository(
                    config.jdbcUrl(),
                    config.jdbcUser(),
                    config.jdbcPassword()
                );
            default:
                throw new IllegalStateException("Unsupported environment");
        }
    }

    static BookingService build(AppConfig config, Clock clock) {
        BookingRepository repository = repositoryFor(config);
        return new BookingService(repository, clock);
    }
}

public class EnvironmentCompositionDemo {
    public static void main(String[] args) {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: java EnvironmentCompositionDemo <id> <amount>");
        }

        // Read environment variables only at startup.
        AppConfig config = AppConfig.from(System.getenv());
        BookingService service =
            CompositionRoot.build(config, Clock.systemUTC());

        Booking booking =
            service.create(args[0], Integer.parseInt(args[1]));
        System.out.println("CREATED " + booking.id()
            + " amount=" + booking.amount()
            + " at=" + booking.createdAt());
    }
}
```

With PowerShell:

```powershell
$env:BOOKING_ENV = "LOCAL"
javac EnvironmentCompositionDemo.java
java EnvironmentCompositionDemo BK-001 250
```

With a Unix shell:

```bash
javac EnvironmentCompositionDemo.java
BOOKING_ENV=LOCAL java EnvironmentCompositionDemo BK-001 250
```

Output looks like (timestamp varies at runtime):

```text
CREATED BK-001 amount=250 at=2026-11-18T02:00:00Z
```

In `LOCAL` mode, `CompositionRoot.repositoryFor(...)` returns `InMemoryBookingRepository`. Data stays only in the process, and each program run starts with a fresh store. No database connection or JDBC driver is required for this mode.

To run `STAGING` or `PRODUCTION`, the deployer must provide `BOOKING_ENV` and the values `BOOKING_JDBC_URL`, `BOOKING_JDBC_USER`, and `BOOKING_JDBC_PASSWORD` from an appropriate configuration/secret management system. The JDBC driver must be on the classpath, and the database needs a compatible table—for example, a table with columns `id`, `amount`, and `created_at` with a primary key on `id`. Migration syntax and timestamp mapping depend on the actual database management system.

**Note on the JDBC example:** `DriverManager.getConnection(...)` opens a connection for each `save` call and `try-with-resources` closes the connection/statement afterward. This illustrates separating the adapter; production applications typically use a `DataSource`/connection pool, transaction configuration, timeouts, and consistent error management. Do not treat being able to instantiate `JdbcBookingRepository` as proof that the DB is ready.

## 6. Plain Java Test: Business Logic and Environment Selection

We test **two separate groups of behavior**:

1. `BookingService` executes business logic properly with a fake repository, independent of environment names.
2. `AppConfig` and `CompositionRoot` select the right implementation and catch invalid environments or missing required variables.

Create `EnvironmentCompositionDemoTest.java` in the same directory as the main file:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;

public class EnvironmentCompositionDemoTest {
    static final class RecordingRepository implements BookingRepository {
        Booking saved;
        int saveCount;

        @Override
        public void save(Booking booking) {
            saved = booking;
            saveCount++;
        }
    }

    public static void main(String[] args) {
        // Business unit test: service knows nothing about environment.
        RecordingRepository fake = new RecordingRepository();
        Instant instant = Instant.parse("2026-01-01T00:00:00Z");
        Clock fixedClock = Clock.fixed(instant, ZoneOffset.UTC);
        BookingService service = new BookingService(fake, fixedClock);
        Booking booking = service.create("BK-TEST", 180);

        check(fake.saved == booking, "Must pass booking to repository");
        check(fake.saveCount == 1, "Must save exactly once");
        check(booking.createdAt().equals(instant), "Wrong timestamp");
        check(booking.amount() == 180, "Wrong amount");

        // LOCAL wiring: no JDBC credentials needed.
        AppConfig local = AppConfig.from(env("LOCAL"));
        check(CompositionRoot.repositoryFor(local)
                instanceof InMemoryBookingRepository,
            "LOCAL must use in-memory repository");

        // STAGING/PRODUCTION wiring: creates adapter, does not connect to DB.
        AppConfig staging = AppConfig.from(jdbcEnv("STAGING"));
        AppConfig production = AppConfig.from(jdbcEnv("PRODUCTION"));
        check(CompositionRoot.repositoryFor(staging)
                instanceof JdbcBookingRepository,
            "STAGING must use JDBC repository");
        check(CompositionRoot.repositoryFor(production)
                instanceof JdbcBookingRepository,
            "PRODUCTION must use JDBC repository");

        // Invalid/missing config must fail early.
        expectInvalid(new HashMap<String, String>());
        expectInvalid(env("PRODUTION"));
        expectInvalid(env("PRODUCTION")); // Missing JDBC credentials.

        Map<String, String> missingUser = jdbcEnv("STAGING");
        missingUser.remove("BOOKING_JDBC_USER");
        expectInvalid(missingUser);

        System.out.println("EnvironmentCompositionDemoTest PASSED");
    }

    static Map<String, String> env(String name) {
        Map<String, String> result = new HashMap<>();
        result.put("BOOKING_ENV", name);
        return result;
    }

    static Map<String, String> jdbcEnv(String name) {
        Map<String, String> result = env(name);
        // Dummy values: test only constructs repository, does not open connection.
        result.put("BOOKING_JDBC_URL", "jdbc:example:test");
        result.put("BOOKING_JDBC_USER", "test-user");
        result.put("BOOKING_JDBC_PASSWORD", "test-password");
        return result;
    }

    static void expectInvalid(Map<String, String> values) {
        boolean rejected = false;
        try {
            AppConfig.from(values);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Must reject invalid configuration");
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Compile and run:

```bash
javac EnvironmentCompositionDemo.java EnvironmentCompositionDemoTest.java
java EnvironmentCompositionDemoTest
```

Expected output:

```text
EnvironmentCompositionDemoTest PASSED
```

`jdbcEnv(...)` uses **dummy** data and the test only calls the repository constructor. This verifies **selection/wiring**, not the database. To verify that `JdbcBookingRepository.save(...)` works, you need an **integration test** using a JDBC driver, a test database, corresponding migrations, isolated data, and a cleanup mechanism.

Business tests use a fake passed directly through the constructor, so there is no need to add a `TEST` environment inside production code. `TEST` here is the **context in which tests run**, not necessarily a new infrastructure option in `RuntimeEnvironment`.

## 7. Environment-Specific Configuration with a Consistent Contract

Separating configuration does not stop at `if` or `switch` branches. Every implementation must uphold the same **semantics** that the service relies upon:

| Contract Aspect | What Must Be Consistent | Risk When Divergent |
| --- | --- | --- |
| Input data | Valid `Booking` is accepted identically | One environment accepts an ID that another rejects |
| Saving a new booking | `save` persists the booking or reports an error | An adapter silently drops data while the service reports success |
| Duplicate ID | Error rule is uniform | Local rejects duplicates while production silently overwrites |
| Infrastructure failure | Service receives error to handle per contract | One adapter swallows exceptions, causing silent data loss |
| Transactions and consistency | Defined per business requirements | In-memory tests pass, while production saves half a workflow |

For instance, `InMemoryBookingRepository` uses `putIfAbsent` to reject duplicate IDs. With JDBC, apply a **primary key/unique constraint** on the ID column and translate the corresponding write failure into an error with consistent semantics for the caller. In the sample code, every `SQLException` is wrapped in `IllegalStateException` to keep the error boundary easy to understand; real systems need to distinguish data violations, transient errors, and non-recoverable failures appropriately.

An in-memory repository lacks multi-step transactions, whereas a DB may require transactions. Therefore, unit tests with fakes or in-memory implementations test business logic only within that scope; **adapter integration tests** are essential to verify SQL, transactions, mapping, schema, and concurrent access.

## 8. Scope, Lifecycle, and Configuration-Dependent Ownership

The composition root does not just choose classes. It must decide **which instances are created, whether they are shared, and who closes resources**.

In the example:

- `BookingService` has two `final` fields and holds no mutable per-request state, so it can be reused across the application if the repository and clock allow.
- `InMemoryBookingRepository` holds process-level data. When a new instance is created, the data starts empty; two separate instances do not automatically share bookings. `ConcurrentHashMap` makes single operations safer in multithreaded environments, but does not automatically make multi-step business rules atomic.
- `JdbcBookingRepository` holds connection settings, though in the example it opens and closes a connection per `save`. A real system typically injects a pooled `DataSource`; the **composition root or lifecycle infrastructure owns the pool**, while the repository borrows a connection per operation.
- Request data such as `bookingId` and `amount` are passed via `create(...)`, not stored on a singleton service.

A production design often follows this path:

```mermaid
flowchart TD
    Root["Composition root"] --> DS["DataSource/connection pool"]
    DS --> Repo["JdbcBookingRepository"]
    Repo --> Service["BookingService"]
    Service --> Run["Handle request"]
    DS --> Shutdown["Close pool when application stops"]
    Run --> Borrow["Repository borrows connection"]
    Borrow --> Return["Close/return connection when operation finishes"]
```

The diagram depicts a typical division of ownership. Actual close/return APIs depend on the pooling library and container. A `BookingService` should not call `dataSource.close()` after every request because other services may still be using that pool.

**Changing environment configuration does not solve scope problems on its own.** For example, swapping an in-memory repository for a DB does not make a `RequestContext` stored inside a shared service safe. Separating configuration and managing lifecycles are related concerns that must be checked independently.

## 9. Avoid Letting Environment Configuration Leak into Business Logic

A problematic design:

```java
// Anti-pattern sketch: service knows the environment and picks adapter itself.
final class BadBookingService {
    private final BookingRepository repository;

    BadBookingService() {
        String mode = System.getenv("BOOKING_ENV");
        if ("LOCAL".equals(mode)) {
            repository = new InMemoryBookingRepository();
        } else {
            repository = new JdbcBookingRepository(
                System.getenv("BOOKING_JDBC_URL"),
                System.getenv("BOOKING_JDBC_USER"),
                System.getenv("BOOKING_JDBC_PASSWORD"));
        }
    }
}
```

`BadBookingService` depends at the source-code level on `System.getenv` and both implementations, deciding for itself which adapter to use. When testing, providing a fake repository becomes harder; when adding a new environment, the service must be modified; when configuration is wrong, the `else` branch may unintentionally pick JDBC.

Replacing it with `BookingService(BookingRepository, Clock)` makes the class express only the collaborators it needs. All environment conditionals belong in `AppConfig` and `CompositionRoot`. With many modules, the composition root can be split into functions building clients, repositories, and services, all coordinated from a clear startup point.

Do not confuse **implementation selection configuration** with **business feature flags**. A feature flag may control a defined product behavior; if a service must use a flag, clarify its contract and scope. Do not use `environment == PRODUCTION` as a condition standing in for an explicitly specified business rule.

## 10. Configuration Rules for Safe Deployment

### 10.1. Validate Required Values and Fail Early

A missing `BOOKING_ENV` or required JDBC variable causes the parser to reject startup. This is better than falling back to `LOCAL`. Still, parser success does not guarantee DB readiness; if the application requires verifying connectivity at startup, add a separate health/readiness check with an appropriate timeout.

### 10.2. Separate Secrets from Source Code

Usernames and passwords should never be hard-coded in a repository or written to logs. Configuration can come from environment variables, a secret manager, or deployment infrastructure. When reporting startup errors, state only the **missing variable name** or **invalid configuration category**; avoid putting full connection strings containing credentials or tokens into error messages.

In the example, `AppConfig` stores the password as a `String` for brevity; real applications must consider secret management tailored to their infrastructure and connection libraries. Never write secret values to `toString()`, traces, or logs.

### 10.3. Do Not Build a Separate Binary Per Environment Just to Change URLs

With separated configuration, the same application build can use `BOOKING_ENV` and external config to choose the right adapter. Truly major differences in plugins, schemas, or features may need additional design, but merely choosing a JDBC URL does not warrant duplicating service code into `StagingBookingService` and `ProductionBookingService`.

### 10.4. Establish an Explicit Precedence Policy for Multiple Sources

The lesson's example reads only `System.getenv()`. Real systems may combine config files, environment variables, command-line flags, and secret managers. Document clearly **which source takes precedence**, how conflicts are detected, and how the final configuration is validated before building the graph. Do not let each adapter apply a different precedence order without a convention.

### 10.5. Log Non-Sensitive Configuration

A log entry like `environment=STAGING repository=JdbcBookingRepository` helps investigate how the application was wired. Never log passwords, tokens, connection strings with credentials, or user data. The environment name is an observability clue, not sole proof of which DB is actually connected.

## 11. Does a DI Container Change These Principles?

A DI container can automatically select beans/bindings by profile, qualifier, binding name, or framework configuration conditions. Yet the goal remains the same:

```text
Environment configuration
  -> select BookingRepository implementation
  -> inject into BookingService via constructor
  -> run the same business logic
```

When using a container, verify explicitly:

- One concrete `BookingRepository` is chosen per environment; ambiguous or missing bindings must fail.
- The selected bean receives **the right environment's configuration**, not accidentally pointing staging at a production database.
- Scope and lifecycle of repositories, `DataSource`, clients, and services are managed properly; shared resources are not closed before consumers finish.
- Startup tests verify bindings/profiles, unit tests verify services via fakes, and integration tests verify adapters against real resources.

Profile names, multi-implementation selection mechanisms, and cleanup rules differ across containers. Check the documentation of the container you use; no single annotation rule applies to every Java DI library.

What we learn from **manual DI** is that every decision a container automates has a direct counterpart: reading configuration, selecting an implementation, creating instances, invoking constructors, and managing lifecycles.

## 12. Common Errors and How to Detect Them

| Error | Consequence | How to Detect or Fix |
| --- | --- | --- |
| Service calls `System.getenv` and `new` on adapter | Business logic coupled to deployment config | Inject interface, move selection to composition root |
| Undeclared environment defaults to memory | Risk of data loss when deployed with missing config | Require explicit environment selection and fail-fast |
| Staging accidentally uses production DB | Writes data to the wrong system | Verify config vars, DB permissions, and endpoint identity |
| Unit tests use only in-memory | Fails to catch SQL/migration/transaction bugs | Integration test against a test DB |
| Two adapters differ in `save` semantics | Different environments yield different business behavior | Specify full contract and run contract tests on each adapter |
| Full JDBC URL and password logged | Credential exposure | Redact secrets, log only safe config metadata |
| New pool created per request | Resource exhaustion, connection leaks | Pools normally belong to application scope, closed by owner |
| Singleton service stores request context | Data leaks between requests | Pass request data via methods or use an appropriate scope |
| Catching all DB errors and returning success | Silent data loss | Preserve error details and handle at the responsible layer |

## 13. Practical Workflow When Adding a New Environment

1. **Confirm the business contract** to preserve, e.g., `BookingRepository.save` must persist a new booking or report an error.
2. **Identify real infrastructure differences**: storage backend, URL, credentials, timeouts, pools, retry policies.
3. **Add typed config and validation** at startup; define required values and handle unsupported environments.
4. **Create or configure the adapter at the composition root**; pass it into the service via constructor, keeping business classes independent of environment names.
5. **Choose scope and ownership** of repositories, clients, and resources; clarify startup, connection, shutdown, and cleanup.
6. **Test three boundaries**: business unit tests with fakes, config/wiring selection tests, and real adapter integration tests with test environment resources.
7. **Observe and verify on deployment**: safely log environment and implementation, confirming connection to the right target and proper access permissions.

## 14. Practice Exercises

**Exercise 1 — Separate conditionals from a service.** A `NotificationService` inspects `APP_ENV` to instantiate `ConsoleSender` locally and `SmtpSender` in production. Change its constructor to `NotificationService(MessageSender sender)` and move all selection into the composition root. Explain how to test the service with a fake sender.

**Exercise 2 — Fail-fast.** What happens if `BOOKING_ENV=PRODUCTION` but `BOOKING_JDBC_URL` does not exist? Point out where the error occurs in `AppConfig.from(...)` and why it should not fall back to an in-memory repository.

**Exercise 3 — Contract is more than an interface.** The local repository rejects duplicate IDs, whereas the JDBC repository overwrites the old record. Both implement `void save(Booking)`. What is wrong? Propose a unique constraint, error mapping, and a shared contract test for both adapters.

**Exercise 4 — Distinguish unit and integration tests.** `EnvironmentCompositionDemoTest` verifies that production selects `JdbcBookingRepository`. Is that enough to conclude the `bookings` table exists and `INSERT` succeeds? *Answer:* no; an integration test with a test DB/schema is required.

**Exercise 5 — Scope and ownership.** Suppose `DriverManager` is replaced by a `DataSource` containing a connection pool. Where will you create the pool, which class will it be injected into, when are connections borrowed/returned, and who closes the pool when the application stops?

**Exercise 6 — A fourth environment.** The system needs a `PERFORMANCE` environment using its own database while keeping the same business logic. Add the configuration value, JDBC adapter selection condition, and corresponding wiring test. Do not create a `PerformanceBookingService` if the business logic remains unchanged.

Separating environment configuration succeeds when **the same business contract** receives appropriate implementations from the **composition root**, while differences in URLs, credentials, scope, and resources are controlled at the edge of the application. Constructor injection keeps dependencies explicit; plain Java tests verify wiring and logic independently; integration tests verify real adapters. Those principles continue to hold when moving to a DI container.
