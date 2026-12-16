# Testing Implementation Swaps Without Modifying Business Tests

This lesson belongs to the `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING` module, in the **Design Testing** chapter. The module teaches how to design loosely coupled components to reduce ripple effects when implementations change, while preserving clear collaboration contracts. Learners identify tight coupling and apply encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson explains how to structure tests so business logic is verified through stable contracts, allowing databases, API clients, or adapters to be swapped without rewriting business tests.

## 1. The Problem When Tests Are Tightly Coupled to Implementation

A business test should answer the question: does the system enforce the rules and produce the required outcomes? Yet tests can inadvertently depend on implementation details such as SQL, ORM, adapter class names, HTTP clients, or how a Spring context is initialized.

For example, a customer registration use case must ensure the email is valid, not duplicated, and the customer is persisted. If tests run solely through `JdbcCustomerRepository`, assert SQL strings, or require a specific database, migrating to a document database or a remote storage service can force test rewrites even though registration rules have not changed.

Signs that tests are coupled to implementation:

- Tests import concrete repository classes instead of the port used by the use case.
- Assertions inspect SQL queries, table names, or mapping details inside business tests.
- Tests must boot the entire Spring context just to verify a domain rule.
- Replacing an HTTP client or ORM breaks business tests even though business inputs and outputs did not change.
- Tests assert internal call order instead of meaningful outcomes or side effects.
- Each implementation maintains its own separate business test suite, causing suites to drift apart.

The goal is placing tests at the right boundaries: business tests verify behavior through abstractions; adapter tests verify that implementations obey those abstractions.

## 2. Stable Contracts Between Business Logic and Adapters

Dependency Inversion makes application logic depend on ports describing required capabilities. Adapters implement ports with specific technologies. Dependency injection wires both together at the composition root.

```mermaid
flowchart TD
    T[Business tests] --> U[Use case / business rules]
    U --> P[Stable port contract]
    P --> A1[In-memory fake]
    P --> A2[JDBC adapter]
    P --> A3[Remote API adapter]
    A1 --> D1[Test data]
    A2 --> D2[(Relational database)]
    A3 --> D3[External service]
    C[Composition root] -. wires one implementation .-> U
```

The use case does not need to know whether the port is backed by a fake, JDBC, or a remote API. When a new implementation preserves the same semantics, business tests continue running without modification.

A key condition is that the port must model business needs accurately and define clear semantics. If a port merely mirrors a vendor SDK API or leaks ORM types, it does not yet establish a stable boundary.

## 3. Distinguishing Business Tests from Implementation Tests

Different test layers serve different purposes:

| Test type | What it proves | Appropriate dependencies |
| --- | --- | --- |
| Domain/business test | Business rules, invariants, and outcomes | Domain objects, fakes for ports if needed |
| Application/use-case test | Orchestration flow and use-case decisions | Port abstractions and fakes/stubs |
| Port contract test | Every implementation upholds the same semantics | Shared test suite per adapter |
| Adapter integration test | SQL, HTTP, serialization, transactions, or mapping works | Real or compatible test database/server/broker |
| End-to-end test | Wired components work together | Production-like integrated environment |

Business tests do not need to prove SQL is written properly. Adapter integration tests do not need to repeat every combination of business rules. Contract tests bridge the two layers by verifying that adapters uphold the contract the use case relies on.

## 4. Example: Customer Registration via a Repository Port

Suppose the customer registration use case needs to check for an existing email and save the new customer. The port is defined in application language:

```java
import java.util.Optional;

public interface CustomerRepository {
    Optional<Customer> findByEmail(String normalizedEmail);

    /**
     * Saves the customer. If the email already exists, must atomically
     * throw DuplicateEmailException.
     */
    void save(Customer customer);
}
```

The port specifies semantics every implementation must uphold:

- The email passed to `findByEmail` is already normalized per application rules.
- When not found, return `Optional.empty()`, never `null`.
- `save` creates a new customer.
- If the email is already registered, `save` must report `DuplicateEmailException`, even under concurrent requests.
- Adapters must not let JDBC, ORM, or HTTP client exceptions leak through the port.

Example model and exceptions:

```java
public record Customer(String id, String email, String name) {}

public final class DuplicateEmailException extends RuntimeException {
    public DuplicateEmailException(String email) {
        super("Email is already registered: " + email);
    }
}

public final class InvalidEmailException extends RuntimeException {
    public InvalidEmailException() {
        super("Email is invalid");
    }
}
```

These types belong to the domain/application contract and have no dependency on Spring or a database.

## 5. Use Case Depends Only on Ports

The use case enforces registration rules and receives the repository and ID generator via its constructor:

```java
import java.util.Locale;

public interface CustomerIdGenerator {
    String nextId();
}

public final class RegisterCustomer {
    private final CustomerRepository customers;
    private final CustomerIdGenerator ids;

    public RegisterCustomer(CustomerRepository customers, CustomerIdGenerator ids) {
        this.customers = customers;
        this.ids = ids;
    }

    public Customer execute(String email, String name) {
        String normalizedEmail = email == null
            ? ""
            : email.trim().toLowerCase(Locale.ROOT);
        String normalizedName = name == null ? "" : name.trim();

        if (!normalizedEmail.matches("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$")) {
            throw new InvalidEmailException();
        }
        if (normalizedName.isBlank()) {
            throw new IllegalArgumentException("Name is required");
        }
        if (customers.findByEmail(normalizedEmail).isPresent()) {
            throw new DuplicateEmailException(normalizedEmail);
        }

        Customer customer = new Customer(ids.nextId(), normalizedEmail, normalizedName);
        customers.save(customer);
        return customer;
    }
}
```

The use case does not know whether data lives in SQL tables or an external API. It relies solely on the `CustomerRepository` contract. `CustomerIdGenerator` is also a small port giving tests deterministic IDs without depending on a random generator.

In an environment with concurrent requests, `findByEmail` alone is insufficient to guarantee uniqueness because two requests may simultaneously read that the email does not yet exist. The port requires `save` to enforce uniqueness atomically and throw the same `DuplicateEmailException`; the database or provider needs an appropriate constraint/operation. This rule is verified in contract tests.

## 6. Fake Repository for Business Testing

A fake is a simple implementation with behavior aligned to the contract. The fake repository below stores data in memory and preserves key port semantics:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class InMemoryCustomerRepository implements CustomerRepository {
    private final Map<String, Customer> byEmail = new HashMap<>();

    @Override
    public Optional<Customer> findByEmail(String normalizedEmail) {
        return Optional.ofNullable(byEmail.get(normalizedEmail));
    }

    @Override
    public void save(Customer customer) {
        if (byEmail.containsKey(customer.email())) {
            throw new DuplicateEmailException(customer.email());
        }
        byEmail.put(customer.email(), customer);
    }
}
```

This fake is sufficient for sequential use-case tests. It does not simulate database transactions or race conditions. Contract/integration tests against the real adapter must still check uniqueness under contention if required by the system.

Deterministic ID generator for tests:

```java
public final class FixedCustomerIdGenerator implements CustomerIdGenerator {
    private final String id;

    public FixedCustomerIdGenerator(String id) {
        this.id = id;
    }

    @Override
    public String nextId() {
        return id;
    }
}
```

## 7. Business Tests Independent of Adapters

Use-case tests simply construct fakes, invoke behavior, and verify business outcomes:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class RegisterCustomerTest {
    private InMemoryCustomerRepository repository;
    private RegisterCustomer registerCustomer;

    @BeforeEach
    void setUp() {
        repository = new InMemoryCustomerRepository();
        registerCustomer = new RegisterCustomer(
            repository,
            new FixedCustomerIdGenerator("customer-101")
        );
    }

    @Test
    void normalizesEmailAndRegistersCustomer() {
        Customer customer = registerCustomer.execute("  Linh@Example.com ", " Linh ");

        assertEquals("customer-101", customer.id());
        assertEquals("linh@example.com", customer.email());
        assertEquals("Linh", customer.name());
        assertEquals(customer, repository.findByEmail("linh@example.com").orElseThrow());
    }

    @Test
    void rejectsDuplicateEmail() {
        registerCustomer.execute("linh@example.com", "Linh");

        assertThrows(
            DuplicateEmailException.class,
            () -> registerCustomer.execute("LINH@example.com", "Another name")
        );
    }

    @Test
    void rejectsInvalidEmailBeforeSaving() {
        assertThrows(
            InvalidEmailException.class,
            () -> registerCustomer.execute("not-an-email", "Linh")
        );

        assertEquals(Optional.empty(), repository.findByEmail("not-an-email"));
    }
}
```

These tests verify email normalization, successful registration, duplicate rejection, and validation. They do not inspect table names, SQL, JPA annotations, or how Spring instantiates the repository. When replacing the JDBC adapter with an HTTP adapter, these business tests remain unchanged as long as the contract holds.

Each test creates a fresh repository and deterministic ID so it does not depend on execution order or leftover state from previous tests.

## 8. Swapping Implementations at the Composition Root

The composition root is where the application wires use cases to concrete implementations. With Spring, you can declare beans for ports:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CustomerApplicationConfiguration {
    @Bean
    RegisterCustomer registerCustomer(
        CustomerRepository repository,
        CustomerIdGenerator ids
    ) {
        return new RegisterCustomer(repository, ids);
    }
}
```

One production configuration can provide `JdbcCustomerRepository`; another can provide `RemoteCustomerRepository`. `RegisterCustomer` and `RegisterCustomerTest` do not need to know which implementation is chosen.

```mermaid
flowchart TD
    A[Spring composition root] --> B[RegisterCustomer use case]
    B --> C[CustomerRepository port]
    A --> D[JdbcCustomerRepository]
    A --> E[RemoteCustomerRepository]
    D -. implements .-> C
    E -. implements .-> C
    F[Business test setup] --> G[InMemoryCustomerRepository]
    G -. implements .-> C
```

Swapping implementations should mean changing wiring/configuration or adapter modules. If you have to modify business tests merely because an adapter class or framework changed, check whether tests are bypassing the abstraction.

## 9. Shared Contract Tests for All Repositories

Business tests with fakes prove the use case uses the port properly. They do not prove the JDBC or remote API adapter obeys the port. To protect the boundary, write a shared contract test suite and run it against each implementation.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

abstract class CustomerRepositoryContractTest {
    protected CustomerRepository repository;

    protected abstract CustomerRepository createRepository();
    protected abstract void clearStorage();

    @BeforeEach
    void prepare() {
        clearStorage();
        repository = createRepository();
    }

    @Test
    void missingEmailReturnsEmpty() {
        assertEquals(Optional.empty(), repository.findByEmail("missing@example.com"));
    }

    @Test
    void savedCustomerCanBeFound() {
        Customer customer = new Customer("c-1", "linh@example.com", "Linh");

        repository.save(customer);

        assertEquals(customer, repository.findByEmail("linh@example.com").orElseThrow());
    }

    @Test
    void duplicateEmailUsesStableException() {
        repository.save(new Customer("c-1", "linh@example.com", "Linh"));

        assertThrows(
            DuplicateEmailException.class,
            () -> repository.save(
                new Customer("c-2", "linh@example.com", "Another customer")
            )
        );
    }
}
```

Each implementation has a concrete test subclass supplying the repository and cleanup logic:

```java
class InMemoryCustomerRepositoryContractTest extends CustomerRepositoryContractTest {
    @Override
    protected CustomerRepository createRepository() {
        return new InMemoryCustomerRepository();
    }

    @Override
    protected void clearStorage() {
        // Creating a new instance in createRepository so no external store cleanup is needed.
    }
}
```

The JDBC adapter can extend the same contract test, start a test database, and clear tables before each test. The remote adapter can use an HTTP stub server while still running the same expectations for not found, save, and duplicate. The shared suite serves as an executable specification of the port contract.

## 10. Business Tests and Contract Tests Protect Different Things

The two test suites do not replace each other:

- Business tests verify that the use case makes the right decisions when receiving results from ports.
- Contract tests verify that every implementation returns results and errors matching the semantics the use case relies on.
- Adapter integration tests verify that a specific technology fulfills the contract properly in a compatible environment.

For instance, a fake repository may always execute sequentially and never encounter race conditions. Business tests remain valid for testing registration rules. Yet contract tests for the real adapter must verify that a database unique constraint or atomic operation prevents two concurrent requests from saving the same email. If the adapter violates that, business tests cannot catch it.

When switching from JDBC to a remote API, re-run the business tests as-is, run contract tests on the new adapter, and run the adapter's integration tests. Do not delete business tests in favor of slower end-to-end tests.

## 11. Do Not Test Implementation Details Inside Business Tests

Business tests often become brittle when asserting internal interactions too deeply:

```java
verify(jdbcTemplate).update(
    "insert into customers (id, email) values (?, ?)",
    "customer-101",
    "linh@example.com"
);
```

This assertion belongs in an adapter test if SQL mapping needs verification. It is not a business assertion of `RegisterCustomer`.

In business tests, prefer verifying:

- The customer is created with normalized data.
- Duplicate email is rejected with a stable business error.
- Invalid input does not create a customer.
- The use-case result matches the contract.
- Observable side effects occurred or did not occur.

Interaction mocking remains useful when the interaction itself is part of the contract, such as sending a payment command with an idempotency key. However, do not lock tests to every helper call, query order, or internal method if callers do not rely on those details.

## 12. Keep Fixtures and Test Data Stable

Business tests need fixtures representing rules, not reflecting database schemas. For example, `Customer` has an ID, email, and name; fixtures should not include table names, generated columns, or ORM proxies.

Key principles:

- Use factories or builders for valid business data.
- Each test creates the data it needs without depending on other tests.
- Use deterministic IDs and timestamps when they affect assertions.
- Do not use a real database in unit tests merely to create domain fixtures.
- Avoid sharing mutable singletons across tests.
- If adapter data needs seeding, place seeds in adapter integration tests or contract test fixtures.

When the database schema changes without changing the business model, business tests require no edits. Only affected adapter tests or integration fixtures need updating.

## 13. Swapping Databases While Keeping Business Tests Unchanged

Suppose the application initially uses JDBC:

```java
public final class JdbcCustomerRepository implements CustomerRepository {
    // Uses JdbcTemplate, SQL, and row mapping.
}
```

Later, the system migrates to an external customer service:

```java
public final class RemoteCustomerRepository implements CustomerRepository {
    // Uses HTTP client, JSON, and provider error mapping.
}
```

If both implementations uphold the same `CustomerRepository` contract, these classes need no changes:

- `RegisterCustomer` use case.
- `RegisterCustomerTest` business tests.
- Domain model `Customer` and `DuplicateEmailException`.

Parts to add or update:

- The new adapter implementation.
- Wiring/composition root to select the adapter.
- Contract tests run against the new adapter.
- Adapter integration tests for HTTP serialization, provider errors, and timeouts.
- Configuration, secrets, and observability for the new provider.

If the remote API cannot guarantee atomic uniqueness the way the old database did, that is a genuine semantic difference. In that case, intentionally redesign the port or business flow; do not keep tests unchanged by masking a changed contract.

## 14. Swapping Fakes for Real Implementations in Integration Tests

Business tests usually use fakes for speed and determinism. Integration tests wire real adapters with appropriate test dependencies. For JDBC, Testcontainers can run a production-compatible database; for HTTP adapters, WireMock or a mock server verifies requests/responses; for message adapters, a test broker or compatible environment is used.

The goal is not running every business case through every adapter at every test layer. Choose:

- A business test suite run once with fakes.
- A contract test suite run across each major implementation.
- Adapter integration tests focused on the technical risks of each technology.
- A small number of end-to-end tests for critical flows once components are wired together.

This layering keeps tests fast for most rules while still providing evidence that real adapters uphold the contract.

## 15. How Does Dependency Injection Keep Tests Stable?

Constructor injection makes required dependencies explicit right in the constructor and lets tests provide appropriate implementations:

```java
RegisterCustomer useCase = new RegisterCustomer(
    new InMemoryCustomerRepository(),
    new FixedCustomerIdGenerator("customer-test")
);
```

In production, Spring injects the real adapter bean. In unit tests, there is no need to boot the container to instantiate the use case. This is a benefit of keeping application logic framework-independent.

If the use case calls `new JdbcCustomerRepository(...)`, pulls beans from a static context, or queries a global service locator, tests cannot easily swap dependencies and logic becomes tied to an implementation. Let the composition root build the object graph and pass collaborators through constructors.

Not every dependency needs an interface. Create a port only when it is a meaningful boundary, needs substitutability, has side effects, or needs control in tests. Do not create abstractions for every pure function or value object.

## 16. Process for Testing Adapter Swaps Without Modifying Business Tests

When replacing an implementation, follow this sequence:

1. **Read existing business tests:** identify which behaviors and rules the tests protect.
2. **Define the port contract:** document inputs, outputs, not-found states, errors, uniqueness, transactions, or relevant semantics.
3. **Separate tests by layer:** move SQL/HTTP/framework assertions to adapter tests; keep business assertions in use-case tests.
4. **Verify fakes obey the contract:** run the contract suite on fakes before using them for business tests.
5. **Build the new adapter:** implement the port and translate technical exceptions into stable contract errors.
6. **Wire at the composition root:** update beans/configuration to use the new implementation.
7. **Run business tests as-is:** do not tweak assertions merely to make tests pass with the new adapter.
8. **Run contract tests on the new adapter:** verify semantics match the old implementation.
9. **Run adapter integration tests:** verify protocol, mapping, transactions, concurrency, and timeouts.
10. **Run selected end-to-end tests:** confirm wiring and critical flows in an integrated environment.

If a business test fails after swapping adapters, classify the cause: wrong wiring, adapter violating contract, test data differing in semantics, or a genuine business change. Update business tests only when business requirements or contracts intentionally change.

## 17. Handling Contract Changes

Not every implementation swap preserves the exact contract. For instance, a new adapter might only support case-sensitive email lookup whereas the old one was case-insensitive; or a remote service exhibits eventual consistency so `findByEmail` immediately after `save` might not see the record yet.

When a difference is discovered:

- Determine whether it is a bug in the new adapter or an intentional semantic change.
- If a bug, fix the adapter to preserve the old contract.
- If the business accepts the new semantics, update the port contract and business tests via a reviewed decision.
- If migration is needed, support both old and new semantics during the transition period.
- Do not weaken assertions to make tests pass without acknowledging business impact.

Tests should not be preserved at all costs. The goal is tests that stay stable across technical changes while faithfully reflecting when contracts or business rules genuinely change.

## 18. Common Anti-Patterns

**Testing use cases directly against a real database:** tests become slow, environment-dependent, and mix business behavior with adapter behavior. Use fakes for unit/business tests and dedicated integration tests for databases.

**Separate business test suites per adapter:** suites drift and miss rules. Use one shared test suite for the use case and a contract suite for port implementations.

**Mocking every internal method:** tests lock down implementation details and fail on refactoring even when behavior is preserved. Prefer assertions on outcomes and observable side effects.

**Fakes that violate the contract:** fakes always return success or behave differently from real adapters. Run the contract suite on both fakes and adapters.

**Ports mirroring vendor APIs:** changing SDKs forces changing use cases and tests. Define ports in the business language callers need.

**Swapping implementations without testing the new adapter:** business tests with fakes stay green while SQL/HTTP mapping may be broken. Add adapter integration tests.

**Using Spring context for every test:** startup becomes slow and business tests depend on framework configuration. Use constructor injection and plain unit tests whenever possible.

**Ignoring concurrency semantics:** sequential fakes may miss adapter race conditions. Contract/integration tests must verify uniqueness, locking, or atomicity if promised by the port.

**Altering the contract to fit the new adapter without business review:** this turns a technology swap into a silent behavioral change. Review semantics and update contracts intentionally.

## 19. Self-Assessment Checklist

Before concluding that an implementation can be swapped without modifying business tests, verify:

- [ ] The use case depends on ports with stable semantics, not concrete adapters.
- [ ] Ports are defined around business needs rather than copying vendor APIs.
- [ ] Business tests verify outcomes and rules, not SQL/HTTP/framework details.
- [ ] Fakes provide behavior representative enough for the contract the use case uses.
- [ ] Contract tests run against fakes and every major adapter.
- [ ] Adapter integration tests verify mapping, protocols, transactions, and technical errors.
- [ ] Dependency injection/composition root allows swapping adapters without editing the use case.
- [ ] Technical exceptions are translated into contract errors at the adapter.
- [ ] Test fixtures are isolated and independent of execution order.
- [ ] Concurrency and idempotency semantics are tested if required by the contract.
- [ ] Contract or business changes are reviewed and intentionally reflected in tests.
- [ ] Selected end-to-end tests verify critical wiring.

## 20. Conclusion

Business tests can stay stable across implementation swaps when application logic depends on ports with clear contracts and new adapters uphold the same semantics. Business tests focus on rules and outcomes; contract tests confirm fakes and adapters implement ports properly; integration tests verify technology details; end-to-end tests confirm assembled components work together.

Dependency injection allows selecting implementations at the composition root without modifying use cases. When replacing a database, HTTP client, or external service, keep business tests untouched, run contract and adapter tests for the new implementation, and investigate any discrepancies against the contract. This structure lets tests protect business behavior over the long term while implementation details evolve independently.
