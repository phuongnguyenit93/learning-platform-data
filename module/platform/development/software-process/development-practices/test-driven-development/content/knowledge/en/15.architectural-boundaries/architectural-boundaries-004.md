# Keeping Database, Network, and UI Communication at Clear Boundaries

In Test-Driven Development (TDD), tests become easier to write and give faster feedback when business rules are not tightly coupled to databases, network protocols, or UI frameworks. External systems still need testing, but they should be accessed through boundaries with clear contracts. That way, the team can test business logic using simple replacements and separately verify integration with real infrastructure.

For the module **Practicing Test-Driven Development with the Red–Green–Refactor Cycle**, keeping architectural boundaries clear makes tests run fast, keeps code changes safe, and clarifies each component's responsibilities. This article explains how to separate database, network, and UI communication from the business core, how to use ports and adapters, and how to apply TDD at each boundary.

## Why Do Architectural Boundaries Matter?

An application typically contains both business policies and technical details. Business policies answer "what should the system do?", such as which orders are accepted, how fees are calculated, or who is authorized to perform an action. Technical details answer "how does the system communicate with the outside?", such as SQL statements, HTTP, JSON, web frameworks, or reading messages from a queue.

When these two groups of responsibilities are mixed, a technical change can force the team to modify business rules and related tests. For example, if a controller calculates fees, queries the database, and calls a payment API itself, tests for the fee calculation rule may need to initialize a web framework, a database, and an HTTP client. This slows down the feedback loop and makes failures hard to isolate.

Clear boundaries provide several benefits:

- **Isolating business rules:** The business core can run without starting a web server, database, or external service.
- **Replacing dependencies in tests:** Repositories, network ports, and clocks can be swapped for fakes or stubs.
- **Reducing impact when changing technologies:** Changing web frameworks or database vendors does not force rewriting business policies.
- **Clarifying contracts:** Each boundary defines input data, outcomes, and error handling.
- **Choosing the right test level:** Unit tests verify policies; integration tests verify adapters; end-to-end tests verify critical flows across the system.

Boundaries do not mean creating an interface for every class. An abstraction is useful when it separates a policy from independently changing details or establishes a meaningful communication point. If an interface merely forwards a single call without clarifying responsibility, it can increase complexity.

## Distinguishing the Business Core from External Details

A common division has three areas:

1. **Domain core:** entities, value objects, rules, policies, and business invariants. The domain core does not depend on web frameworks, SQL libraries, or HTTP clients.
2. **Application layer:** orchestrates use cases, invoking domain rules and required ports. This layer defines the order of work and returns business results to callers.
3. **External adapters (infrastructure/interface adapters):** receive requests from UI, read/write databases, call APIs, or communicate with other systems. Adapters translate data between external formats and internal contracts.

Overview diagram:

```mermaid
flowchart LR
    UI[Web / Mobile UI] --> U[Application use case]
    U --> D[Domain rules]
    U --> P1[Repository port]
    U --> P2[Risk assessment port]
    P1 -. implements .-> DB[Database adapter]
    P2 -. implements .-> NET[HTTP adapter]
```

In Ports and Adapters architecture (also called Hexagonal Architecture), the application core defines the ports it needs. Outer adapters implement those ports using specific technologies. Source-code dependency arrows should point inward toward internal contracts: the application layer knows `OrderRepository`, but does not need to know `JdbcTemplate`, SQL statements, or HTTP libraries.

## Keeping Business Rules Independent of the UI

A UI can be a REST API, web interface, mobile app, command line, or message consumer. Each interface type has its own data format and error mechanism. The UI layer should translate external requests into use-case commands, invoke the application layer, and turn results into appropriate responses.

Controllers or handlers should not own business rules such as:

- Determining whether an order is eligible.
- Determining business permissions or valid next states.
- Calculating discounts, fees, or transaction limits.
- Deciding when to persist an entity or call another business service.

These rules belong to the domain or application. UI adapters are responsible for protocol-level syntax validation, converting DTOs into commands, mapping errors to HTTP status codes, and formatting responses. For instance, checking whether JSON can parse into a number belongs to the UI boundary; checking whether an amount is positive according to business policy belongs to the application or domain core.

A simple controller might look like this:

```java
record SubmitOrderRequest(String orderId, String customerId, long amountCents) {}
record SubmitOrderCommand(String orderId, String customerId, long amountCents) {}
record SubmitOrderResponse(String status) {}

final class OrderController {
    private final SubmitOrderService service;

    OrderController(SubmitOrderService service) {
        this.service = service;
    }

    SubmitOrderResponse submit(SubmitOrderRequest request) {
        var command = new SubmitOrderCommand(
                request.orderId(), request.customerId(), request.amountCents());
        var result = service.submit(command);
        return new SubmitOrderResponse(result.status().name());
    }
}
```

This snippet focuses on translation. A real REST adapter would add framework annotations, HTTP status codes, serialization, and exception handlers. Those details do not need to appear inside the domain model.

## Placing the Database Behind a Repository Port

The application layer often needs to persist or retrieve data. If this layer opens connections and writes SQL itself, use-case logic becomes tied to a storage technology. Instead, define a contract describing the data the use case needs.

Example:

```java
interface OrderRepository {
    void save(Order order);
    boolean existsById(String orderId);
}
```

`OrderRepository` is a port. An adapter can implement it using JDBC, JPA, a document database, or another storage service. The application layer invokes methods in business language, without interacting directly with tables, SQL statements, or ORM-managed entities.

Illustrative JDBC adapter:

```java
import java.sql.SQLException;
import javax.sql.DataSource;

final class OrderStorageException extends RuntimeException {
    OrderStorageException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class JdbcOrderRepository implements OrderRepository {
    private final DataSource dataSource;

    JdbcOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public void save(Order order) {
        String sql = "INSERT INTO orders (id, customer_id, amount_cents) VALUES (?, ?, ?)";
        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, order.id());
            statement.setString(2, order.customerId());
            statement.setLong(3, order.amountCents());
            statement.executeUpdate();
        } catch (SQLException exception) {
            throw new OrderStorageException("Could not save order", exception);
        }
    }

    @Override
    public boolean existsById(String orderId) {
        String sql = "SELECT 1 FROM orders WHERE id = ?";
        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, orderId);
            try (var result = statement.executeQuery()) {
                return result.next();
            }
        } catch (SQLException exception) {
            throw new OrderStorageException("Could not query order", exception);
        }
    }
}
```

This example assumes `Order` is defined in the domain package and the JDBC classes live in the adapter package. `OrderStorageException` is declared directly in the snippet; `DataSource` and `SQLException` come from the Java API. The adapter converts technical errors into an exception at the storage boundary. The application layer can decide how to handle errors per the use-case contract without knowing JDBC details.

Avoid putting ORM annotations, `ResultSet`, or `SQLException` types into domain entities when avoidable. If using an ORM, you can use separate persistence entities and mappers converting between persistence models and domain models. This adds a bit of code, yet prevents the business model from being shaped by storage library requirements.

## Routing Network Communication Through Outbound Ports

A use case may need to call external services, such as checking risk, fetching exchange rates, or validating addresses. Do not let domain models instantiate HTTP clients or know URLs, headers, JSON, and HTTP status codes.

Define a port according to application needs:

```java
enum RiskDecision {
    ACCEPT,
    REVIEW,
    BLOCK
}

interface RiskAssessmentPort {
    RiskDecision assess(String customerId, long amountCents);
}
```

The network adapter is responsible for calling the external service and converting the vendor response into an internal type:

```java
import java.net.URI;
import java.net.http.HttpClient;

final class HttpRiskAssessmentAdapter implements RiskAssessmentPort {
    private final HttpClient client;
    private final URI endpoint;

    HttpRiskAssessmentAdapter(HttpClient client, URI endpoint) {
        this.client = client;
        this.endpoint = endpoint;
    }

    @Override
    public RiskDecision assess(String customerId, long amountCents) {
        // Build HTTP request, send to endpoint, handle timeouts/status, and parse JSON.
        // Convert vendor decision code into RiskDecision.
        // Do not let vendor-specific DTOs or error codes escape the adapter.
        throw new UnsupportedOperationException("Illustrative adapter boundary");
    }
}
```

The body is left illustrative because building requests and parsing JSON depend on the chosen HTTP library. What must be preserved is the boundary: the application layer knows only `RiskAssessmentPort` and `RiskDecision`; the adapter knows HTTP, JSON, endpoints, and the vendor's schema.

When designing a network port, clearly define:

- Timeouts and wait limits.
- Which errors map to business outcomes and which should propagate.
- Whether retries are allowed, how many times, and for which error types.
- How to handle missing, malformed responses, or schema version changes.
- Idempotency and duplicate-call handling when requests time out after the external service has processed them.
- Logging, tracing, and which sensitive information must never be logged.

These are integration-boundary decisions. They require dedicated adapter or contract tests, whereas use-case unit tests only need to control port outcomes.

## Example: Order Submission Use Case Across Boundaries

Suppose an order is accepted only when its data is valid, the risk assessment service does not return `BLOCK`, and the order is saved successfully. Basic order rules can be expressed independently:

```java
record Order(String id, String customerId, long amountCents) {
    Order {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("order id is required");
        }
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customer id is required");
        }
        if (amountCents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        id = id.strip();
        customerId = customerId.strip();
    }
}
```

The application layer coordinates the two ports:

```java
enum SubmissionStatus {
    ACCEPTED,
    NEEDS_REVIEW,
    REJECTED
}

record SubmissionResult(SubmissionStatus status) {}

final class SubmitOrderService {
    private final RiskAssessmentPort riskAssessment;
    private final OrderRepository orders;

    SubmitOrderService(RiskAssessmentPort riskAssessment, OrderRepository orders) {
        this.riskAssessment = riskAssessment;
        this.orders = orders;
    }

    SubmissionResult submit(SubmitOrderCommand command) {
        if (command == null) {
            throw new IllegalArgumentException("command is required");
        }

        var order = new Order(
                command.orderId(), command.customerId(), command.amountCents());
        RiskDecision decision = riskAssessment.assess(
                order.customerId(), order.amountCents());

        if (decision == RiskDecision.BLOCK) {
            return new SubmissionResult(SubmissionStatus.REJECTED);
        }
        if (decision == RiskDecision.REVIEW) {
            return new SubmissionResult(SubmissionStatus.NEEDS_REVIEW);
        }

        orders.save(order);
        return new SubmissionResult(SubmissionStatus.ACCEPTED);
    }
}
```

In this example, blocked orders or orders needing review are not saved as accepted orders. A real application might need to save rejected requests or pending-review states for auditing; that is a business decision to reflect in contracts and tests. This example also assumes calling risk assessment is a safe repeatable query. If an external port causes side effects, appropriate idempotency and recovery workflows must be designed.

## Using TDD to Develop Use Cases Without Booting Infrastructure

Because `SubmitOrderService` receives its ports via its constructor, tests can replace them with stubs and fakes. A stub controls the risk decision; a fake repository records saved orders.

```java
import java.util.HashMap;
import java.util.Map;

final class StubRiskAssessment implements RiskAssessmentPort {
    private final RiskDecision decision;

    StubRiskAssessment(RiskDecision decision) {
        this.decision = decision;
    }

    @Override
    public RiskDecision assess(String customerId, long amountCents) {
        return decision;
    }
}

final class InMemoryOrderRepository implements OrderRepository {
    private final Map<String, Order> stored = new HashMap<>();

    @Override
    public void save(Order order) {
        stored.put(order.id(), order);
    }

    @Override
    public boolean existsById(String orderId) {
        return stored.containsKey(orderId);
    }
}
```

A test for the accepted case:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class SubmitOrderServiceTest {
    @Test
    void savesOrderWhenRiskAssessmentAcceptsIt() {
        var repository = new InMemoryOrderRepository();
        var service = new SubmitOrderService(
                new StubRiskAssessment(RiskDecision.ACCEPT), repository);
        var command = new SubmitOrderCommand("ORD-21", "CUS-8", 250_000);

        SubmissionResult result = service.submit(command);

        assertEquals(SubmissionStatus.ACCEPTED, result.status());
        assertTrue(repository.existsById("ORD-21"));
    }
}
```

A test for the blocked case:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import org.junit.jupiter.api.Test;

class SubmitOrderBlockedTest {
    @Test
    void doesNotSaveOrderWhenRiskAssessmentBlocksIt() {
        var repository = new InMemoryOrderRepository();
        var service = new SubmitOrderService(
                new StubRiskAssessment(RiskDecision.BLOCK), repository);
        var command = new SubmitOrderCommand("ORD-22", "CUS-9", 250_000);

        SubmissionResult result = service.submit(command);

        assertEquals(SubmissionStatus.REJECTED, result.status());
        assertFalse(repository.existsById("ORD-22"));
    }
}
```

In TDD, write one test first, run it to verify it fails because the behavior is missing, implement minimal code, and refactor when the test turns green. There is no need to mock `OrderRepository` or `RiskAssessmentPort` with a framework when a small fake and stub already express the contract. This testing approach verifies use-case decisions without depending on a database or network.

## Testing Each Boundary Separately

A good test suite does not contain only unit tests. Each architectural layer has its own questions, so pick the right test level.

| Scope | Question to Answer | Appropriate Technique |
| --- | --- | --- |
| Domain | Are rules and invariants right for valid, boundary, and invalid data? | Unit tests with real objects, no infrastructure needed |
| Application/use case | Does orchestration call the right ports based on outcomes and produce the right state? | Unit tests with purposeful stubs, fakes, or spies |
| Database adapter | Are SQL, mappings, transactions, and constraints right? | Integration tests with a test database |
| Network adapter | Are requests, serialization, timeouts, and response mappings right? | Adapter tests with a mock HTTP server or contract tests |
| UI adapter | Are DTOs, protocol validation, status codes, and response mappings right? | Web-layer tests or handler tests with appropriate framework support |
| End-to-end | Do critical flows work across integrated components? | Selected end-to-end tests in a realistic environment |

### Testing Database Adapters

Unit tests with `InMemoryOrderRepository` do not prove that SQL statements are correct or transactions are configured properly. For database adapters, run tests against a real database in a test environment, such as a container or isolated instance. Verify at least the behaviors the application relies on: saving and reading back, unique constraints, rollback on error, and data type mappings.

If you need to verify compatibility across multiple repository implementations, you can write shared contract tests run against both fakes and real adapters. The same test suite verifies rules like calling `save` and then `existsById` returning true. However, contract tests do not replace dedicated tests for transactions or SQL-specific behaviors.

### Testing Network Adapters

You do not need to call external vendors in every test. You can use a local mock HTTP server to verify that the adapter constructs the right path, method, headers, and body, while checking how it handles status codes, timeouts, and invalid JSON. If the vendor publishes a schema or API contract, contract tests help detect incompatible changes.

Use-case unit tests can continue using `StubRiskAssessment`, because they only need to verify that the application responds properly to `ACCEPT`, `REVIEW`, or `BLOCK`. Adapter tests are what verify turning concrete HTTP responses into those values.

### Testing UI Adapters

Web-layer tests should verify that valid requests map to commands, use-case results map to responses, and errors map to appropriate status codes. Key business rules should still have tests in the domain or application so you do not have to re-verify the same logic through every endpoint.

## Keeping Boundary Contracts Stable

A good port is named in the application's language and expresses what the application needs. Avoid naming ports after technologies, such as `PostgresOrderRepositoryPort` or `RestTemplateRiskClient`. Those names expose the adapter inward. Names like `OrderRepository` or `RiskAssessmentPort` express intent better.

Boundary contracts should specify:

- Input and output data types.
- Cases where data is not found or no result exists.
- Possible errors and how technical errors are distinguished from business outcomes.
- Timeout, retry, and idempotency rules when network communication is involved.
- Persistence semantics such as uniqueness, ordering, pagination, and consistency.
- Transaction ownership and how failures are reported when operations fail.

Do not let vendor-specific types like `ResponseEntity`, `SQLException`, `HttpResponse`, or ORM entities spread throughout the entire application. Adapters are responsible for translating external types into internal types. If error details need to be retained for diagnostics, convert them into meaningful application exceptions or error objects while preserving the technical cause for internal logs.

## Common Mistakes

### Putting Business Logic in Controllers

When a controller receives requests, calculates prices, queries repositories, and calls external services, rules become tied to the framework. Move behavior into use cases or domain policies, keeping controllers focused on data translation and call delegation.

### Letting the Domain Depend Directly on Database or HTTP

An entity should not open database connections or call APIs to determine state. Move I/O out to the application and adapters; pass required data or ports into the responsible classes.

### Creating an Interface for Every Class

Not every class needs its own port. Create abstractions when there is a volatile boundary, external dependency, or meaningful substitution need. Too many interfaces without clear contracts make control flow hard to follow.

### Faking the Database and Concluding Integration Works

Fake repositories keep unit tests fast, but do not faithfully simulate SQL, transactions, indexes, or concurrency. Supplement them with integration tests at the database adapter boundary.

### Mocking the Entire System

If every dependency is mocked, tests may end up verifying only configured calls and missing mapping or integration bugs. Use real objects for pure logic, fakes/stubs for unit-test dependencies, and adapter tests with test infrastructure for critical boundaries.

### Bringing External DTOs into the Domain Model

REST API DTOs or vendor schemas frequently change with the protocol. Convert them in adapters so the domain model reflects business language rather than JSON structures or database tables.

### Ignoring Recovery When Multiple Systems Participate

A use case might write to a database and then call an API, or vice versa. If one step succeeds and the next fails, the system can be left in an inconsistent state. Define transaction boundaries, idempotency, retries, outboxes, or sagas depending on business needs. Unit tests with stubs verify failure branches; integration and acceptance tests verify broader recovery behavior.

## TDD Workflow for Building Boundaries Step by Step

You can follow this sequence when developing a new feature:

1. **Describe external behavior:** Identify the request or user action and the observable outcome.
2. **Find domain rules:** Extract business decisions that can be tested independently of UI and I/O.
3. **Write domain tests first:** Choose representative data, edge cases, and assertions per contract.
4. **Implement minimally and refactor:** Make the test green, then refine the model and responsibilities.
5. **Write use-case tests:** Identify required ports and control responses with stubs/fakes.
6. **Define ports from application needs:** Name them in business language and clearly specify return types and errors.
7. **Implement adapters:** Connect databases, HTTP, or UI to ports; convert data at the boundaries.
8. **Test adapters:** Use integration tests, HTTP stub servers, or web-layer tests to verify real communication.
9. **Test critical flows:** Add selected end-to-end tests and verify cross-boundary error recovery.

There is no need to finish all domain models before writing a use case. Each new test can reveal a needed rule or port. Keep iterations small and add abstractions only when there is a practical reason.

## Practice Roadmap

| Stage | Exercise | Passing Sign |
| --- | --- | --- |
| 1. Identify boundaries | Classify domain, application, UI, database, and network in a feature | Can explain responsibilities and data crossing each area |
| 2. Extract rules | Move a rule out of a controller or repository into domain/application | Unit tests run without booting frameworks or infrastructure |
| 3. Define ports | Create a repository port and one outbound port based on use-case needs | Contracts use internal data types, exposing no external libraries |
| 4. Use test doubles | Write a fake repository and network service stub | Use-case tests deterministically cover success and failure branches |
| 5. Build adapters | Write database, HTTP, and UI adapters | Adapters convert accurately between internal contracts and external protocols |
| 6. Integration testing | Run tests against a test database and mock HTTP server | SQL, serialization, timeouts, and mappings are verified at the right boundary |
| 7. Evaluate recovery | Test timeouts, save errors, retries, and duplicate requests | Failure behavior stays consistent with business policy |

## Architectural Boundary Review Checklist

- Domain model does not depend on UI frameworks, database libraries, or HTTP clients.
- Controllers/handlers mainly translate requests, call use cases, and map responses.
- Application layer depends on ports describing its needs, not concrete adapters.
- Adapters hold SQL, JSON, HTTP, ORM, and serialization details.
- Vendor data types do not spread into the domain model.
- Unit tests can use fakes/stubs without calling real external systems.
- Database and network adapters have appropriate integration tests.
- Errors, timeouts, retries, and transactions have clear contracts.
- Abstractions exist to protect real boundaries, not merely to increase interface counts.

Keeping database, network, and UI communication at clear boundaries makes the business core easier to understand and test. When the application layer knows only ports phrased in the system's language, TDD can evolve rules with fast feedback while adapters are verified independently against real technologies. As a result, the team can change storage, communication, or presentation while still protecting critical business behavior.
