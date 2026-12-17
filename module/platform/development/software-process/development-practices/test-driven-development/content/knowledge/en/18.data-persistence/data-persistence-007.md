# Recognizing Differences Between Fake Databases and Production Systems

In TDD testing, a fake repository runs fast and controls data without starting a real database. However, a fake only simulates part of the storage contract. It does not by itself prove that SQL queries, transactions, constraints, concurrency locks, or production configurations work properly.

For trustworthy tests, you must understand what a fake simulates and which behaviors appear only when running against a real database engine. Use fakes for fast business-logic tests, use integration tests with the right database type to verify adapters and persistence behavior, and verify deployment settings in an appropriate environment. In TDD, these tests complement each other: each protects a different part of the contract.

## 1. How Do Fake Databases and Production Databases Differ?

In unit tests, the phrase "fake database" typically refers to a test double with a simple storage implementation, such as an in-memory `Map`. It performs certain operations the application needs, like saving, finding, or deleting records. Data is usually discarded when the test ends, and the fake does not execute SQL.

A production database is a real database management system (DBMS) configured to serve the application. It manages durable data, transactions, locks, indexes, queries, access permissions, connections, and operational activities. A database in development or CI may be a temporary instance of the same DBMS, while production adds its own configuration, scale, load, and availability requirements.

| Kind | Nature | What it verifies well | What it cannot prove on its own |
|---|---|---|---|
| In-memory fake repository | Java class replacing storage with collections | Repository calling logic, save/find outcomes under simple contracts, business branches | SQL, real transactions, locks, dialect, permissions, and DBMS config |
| Stub or mock repository | Object returning canned responses or recording calls | How a service reacts to configured outputs, errors, or interactions | Whether a real repository actually persists data properly |
| Embedded database | Real DBMS running in-process or locally, e.g., H2 | SQL and certain behaviors of that specific engine | Full compatibility with a different production engine |
| Real DBMS in test environment | Same engine type as production, run via container or dedicated instance | Queries, schemas, constraints, transactions, and engine-specific behavior | Production scale, load, network, security, and config if test env differs |
| Production system | Real DBMS and operational infrastructure | Actual behavior under production configuration and load | Should not be used for destructive tests or arbitrary test data |

Key point: an embedded database is not the same as a fake. H2 is a real DBMS, yet if production runs PostgreSQL or SQL Server, SQL syntax, data types, locking, and transaction behavior can differ. Using the matching engine in the test environment usually yields evidence closer to production.

## 2. Differences Commonly Masked by Fakes

Fakes are useful because they are simple, yet that very simplicity prevents certain bugs from appearing.

| Aspect | In-memory fake | How a production DBMS can differ |
|---|---|---|
| Syntax and dialect | Executes no SQL | Statements, functions, data types, and syntax depend on the engine |
| Data constraints | Only checks coded inside the fake | `UNIQUE`, `FOREIGN KEY`, `CHECK`, `NOT NULL`, and constraint behavior enforced by the DBMS |
| Transactions | Usually mutates collections directly | Commit, rollback, isolation levels, and mid-transaction errors follow strict rules |
| Concurrency | Tests usually run sequentially on one object | Multiple transactions can contend, lock rows, deadlock, or hit race conditions |
| Data types | Java objects retain raw values | DBMS has its own precision, scale, collation, timezone, and conversion rules |
| Queries | Searches via loops or maps | Joins, null semantics, sorting, pagination, grouping, indexes, and query planner |
| Key generation | Fake may generate simple IDs | Sequences, identities, UUIDs, auto-increment keys, and uniqueness scopes can differ |
| Triggers and cascades | Exist only if simulated by the fake | Triggers, cascade deletes/updates, and stored procedures can cause unexpected effects |
| Migrations | Fake usually initializes state from scratch | Legacy schemas, versioned migrations, and historical data can expose bugs |
| Connections and operations | No pools, TLS, or real networking | Timeouts, pool exhaustion, permissions, failover, backups, and recovery need separate verification |

For instance, a fake backed by a `Map` could store two customers with the same email if the author forgets to add a check. A database with a unique constraint rejects the second record. Conversely, a fake coded to reject duplicates still does not prove the real constraint is declared properly in the schema.

## 3. Example: Fake Repository Verifying Business Logic

Suppose the system permits registering only one account per normalized email address. The repository contract is a conditional insert: return `true` if the email was inserted, `false` if it already exists.

```java
record Customer(String id, String email) {}

interface CustomerRepository {
    boolean insertIfEmailAbsent(Customer customer);
}

final class RegistrationService {
    private final CustomerRepository customers;

    RegistrationService(CustomerRepository customers) {
        this.customers = customers;
    }

    boolean register(Customer customer) {
        return customers.insertIfEmailAbsent(customer);
    }
}
```

A fake can use `ConcurrentHashMap` to simulate conditional insertion in memory:

```java
import java.util.Locale;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class InMemoryCustomerRepository implements CustomerRepository {
    private final ConcurrentMap<String, Customer> byEmail =
            new ConcurrentHashMap<>();

    @Override
    public boolean insertIfEmailAbsent(Customer customer) {
        String key = customer.email().trim().toLowerCase(Locale.ROOT);
        return byEmail.putIfAbsent(key, customer) == null;
    }
}
```

Testing the service with the fake quickly verifies two business scenarios:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class RegistrationServiceTest {
    @Test
    void acceptsTheFirstRegistrationForAnEmail() {
        RegistrationService service = new RegistrationService(
                new InMemoryCustomerRepository());

        boolean registered = service.register(
                new Customer("c-1", "linh@example.com"));

        assertTrue(registered);
    }

    @Test
    void rejectsASecondRegistrationForTheSameNormalizedEmail() {
        RegistrationService service = new RegistrationService(
                new InMemoryCustomerRepository());

        assertTrue(service.register(
                new Customer("c-1", "linh@example.com")));
        assertFalse(service.register(
                new Customer("c-2", " LINH@example.com ")));
    }
}
```

This test proves the service properly handles the contract provided by the fake. It does not prove the production database has the right unique constraint, that SQL email normalization matches Java, or that two concurrent transactions cannot create duplicate records.

## 4. The DBMS Must Enforce Constraints at the Storage Layer

Checking duplicates at the application layer is valuable for early feedback, yet insufficient to protect data when multiple requests run concurrently. Two requests can both check "email does not exist yet" before either inserts. Both pass the check and both insert.

Uniqueness constraints must be enforced by the DBMS. For example, a schema can define a dedicated normalized key column:

```sql
CREATE TABLE customers (
    id         VARCHAR(64)  PRIMARY KEY,
    email      VARCHAR(320) NOT NULL,
    email_key  VARCHAR(320) NOT NULL UNIQUE
);
```

The adapter can use PostgreSQL's atomic insert-if-absent syntax:

```sql
INSERT INTO customers (id, email, email_key)
VALUES (?, ?, ?)
ON CONFLICT (email_key) DO NOTHING;
```

The affected row count indicates whether the record was inserted. This statement uses PostgreSQL syntax; another DBMS may require a different formulation. That is why adapters must be tested against the engines they support.

In real systems, align email normalization rules between the application and the database. If `email_key` is computed in Java, adapter tests must verify the normalized value is stored properly. If relying on DBMS collations or normalization functions, test the engine's exact behavior with relevant Unicode data.

## 5. Integration Testing with a Real DBMS

Integration tests verify that the adapter communicates properly with the DBMS. You can spin up an ephemeral database with containers in CI, run migrations, execute repository operations, and verify results with independent queries.

For example, using PostgreSQL Testcontainers and JUnit 5, tests can be structured as follows (requires Testcontainers PostgreSQL, JUnit Jupiter, and PostgreSQL JDBC driver dependencies):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class PostgresCustomerRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16");

    private CustomerRepository repository;

    @BeforeEach
    void setUp() throws Exception {
        try (Connection connection = connection();
             var statement = connection.createStatement()) {
            statement.execute("DROP TABLE IF EXISTS customers");
            statement.execute("""
                    CREATE TABLE customers (
                        id VARCHAR(64) PRIMARY KEY,
                        email VARCHAR(320) NOT NULL,
                        email_key VARCHAR(320) NOT NULL UNIQUE
                    )
                    """);
        }
        repository = new PostgresCustomerRepository(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
    }

    @Test
    void enforcesUniqueEmailKeyInPostgres() throws Exception {
        assertTrue(repository.insertIfEmailAbsent(
                new Customer("c-1", "linh@example.com")));
        assertFalse(repository.insertIfEmailAbsent(
                new Customer("c-2", "LINH@example.com")));

        try (Connection connection = connection();
             PreparedStatement query = connection.prepareStatement(
                     "SELECT COUNT(*) FROM customers WHERE email_key = ?")) {
            query.setString(1, "linh@example.com");
            try (ResultSet rows = query.executeQuery()) {
                rows.next();
                assertEquals(1, rows.getInt(1));
            }
        }
    }

    private static Connection connection() throws Exception {
        return DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
    }
}
```

`PostgresCustomerRepository` in this example is the JDBC adapter implementing `CustomerRepository`; it executes `INSERT ... ON CONFLICT DO NOTHING` and returns `true` when the affected row count equals one. The example illustrates test structure; in real projects, place schema initialization inside actual migrations so tests verify migrations as well.

The key difference from a fake is that this test boots real PostgreSQL, executes DDL and SQL, tests the unique constraint, and reads data back from the database. Still, it does not represent all of production: a test container has small scale, simple networking, no real load, and typically no replication or backup topology like an operational environment.

## 6. Behaviors to Verify with a Real DBMS

Choose integration tests based on the features the adapter and schema use:

- **Schemas and migrations:** create a database from scratch, upgrade from an earlier version, verify indexes, constraints, defaults, and column types.
- **Transactions:** verify commits, rollbacks when a step fails, and absence of partial states.
- **Isolation and concurrency:** run competing transactions on the same resource, confirming no lost updates or duplicate inserts.
- **Realistic queries:** verify joins, pagination, sorting, nulls, aggregates, and filters return expected results.
- **Data types:** check decimal precision/scale, timestamps, timezones, JSON, binary data, and Unicode.
- **Constraints:** verify unique, foreign key, check constraints, and cascades behave as intended.
- **Keys and sequences:** verify ID generation, lock acquisition, and contention behavior match the DBMS.
- **Storage errors:** handle timeouts, lost connections, pool exhaustion, deadlocks, and constraint errors per application contract.
- **Query performance:** check key queries against representative data; fakes cannot predict query plans or index effectiveness.

You do not need an integration test for every business calculation. Place tests where the DBMS adds behavior a fake cannot reproduce, or where persistence risk warrants direct evidence.

## 7. Sharing Contract Tests Between Fakes and Real Adapters

One way to reduce drift is writing a contract test suite describing behaviors every `CustomerRepository` implementation must satisfy. You can run that same suite against both the fake and the PostgreSQL adapter.

For example, the contract might require:

1. Inserting a new email returns success.
2. Inserting the same normalized email again returns failure.
3. An inserted record can be queried back with the right ID and email.
4. Two customers with different IDs but the same email cannot coexist.
5. Invalid data is rejected under the same agreed contract.

Contract tests verify that implementations share consistent observable behavior. However, they do not replace DBMS-specific tests: transaction isolation, migrations, locking, query plans, and connection errors need dedicated tests.

A JUnit structure can take a repository factory:

```java
interface CustomerRepositoryFactory {
    CustomerRepository create();
}

abstract class CustomerRepositoryContractTest {
    protected abstract CustomerRepository createRepository();

    @Test
    void doesNotInsertTheSameNormalizedEmailTwice() {
        CustomerRepository repository = createRepository();

        assertTrue(repository.insertIfEmailAbsent(
                new Customer("c-1", "linh@example.com")));
        assertFalse(repository.insertIfEmailAbsent(
                new Customer("c-2", " LINH@example.com ")));
    }
}
```

Concrete test classes can extend the contract and supply either the fake or the real adapter. For integration tests, create schemas and clean up data independently per test; do not share state that makes outcomes depend on execution order.

## 8. When to Use a Fake, When to Use a Real Database?

| Test question | In-memory fake | Real DBMS |
|---|---|---|
| Does the service respond properly when the repository returns found/not found? | Ideal | Unnecessary for every branch |
| Do business rules compute totals or statuses accurately? | Suitable if storage is not under test | Needed only when logic depends on DBMS features |
| Does SQL match the dialect and return expected data? | Unsuitable | Mandatory |
| Do unique constraints, foreign keys, and check constraints hold? | Insufficient | Needs DBMS tests |
| Does rollback restore data when a step fails? | Only if fake simulates transactions, yet does not verify DBMS | Needs integration tests |
| Do competing transactions contend on the same record? | Insufficient to simulate engine behavior | Needs concurrency tests on target DBMS |
| Do migrations upgrade legacy data accurately? | Unsuitable | Needs migration tests with representative schema/data |
| Does the repository API behave consistently across implementations? | Share contract tests | Run same contract tests on real adapter |

In TDD, keep the unit test loop with fakes fast for continuous feedback. Run integration tests against a real DBMS when changing adapters, queries, schemas, or critical storage behaviors. Do not turn every test into an integration test, because slow feedback slows down the Red–Green–Refactor cycle.

## 9. Common Mistakes When Relying Only on Fakes

- **Fake simulates too little:** skipping constraints, transactions, or data types lets tests pass even though the real system will reject operations.
- **Fake simulates too much:** building a mini-database in Java full of custom rules. Complex fakes are hard to maintain and still drift from the real DBMS.
- **Substituting H2 for production without checking differences:** H2 tests SQL against a real DBMS, yet does not prove compatibility with PostgreSQL, MySQL, or SQL Server.
- **Checking only repository invocations:** mocks verify the service called `save`, not that the record actually committed or can be read back.
- **Skipping migrations:** tests creating schemas by hand can pass while production migrations lack indexes or constraints.
- **Skipping concurrency tests:** sequential tests miss race conditions between transactions.
- **Sharing data across tests:** tests depend on execution order, or leftover data from earlier runs changes outcomes.
- **Running automated tests against production:** risks modifying or deleting real data and yields non-reproducible results. Use dedicated, ephemeral databases with controlled data.

## 10. TDD Workflow When Developing Persistence Features

1. **Describe behavior at the use-case level.** Write tests for business outcomes without tying them to SQL or frameworks.
2. **Create a small repository port.** Declare only the operations the use case needs, using domain types.
3. **Use a fake to drive logic.** Build a simple, deterministic fake sufficient for business tests. Observe Red, implement Green, then refactor.
4. **Write repository contract tests.** Describe saving, reading, updating, duplicate handling, and invalid data per contract.
5. **Implement the DBMS adapter.** Write SQL, schemas, and migrations for the supported engine.
6. **Run contract tests against a real DBMS.** Confirm the adapter fulfills the same contract as the fake.
7. **Add engine-specific tests.** Verify risky transactions, constraints, isolation, queries, and migrations.
8. **Verify operational settings in appropriate environments.** Check connection pools, timeouts, permissions, TLS, backup/restore, and monitoring per deployment processes; do not substitute unit tests for operational verification.

## 11. Checklist for Choosing the Right Test Type

Before concluding persistence testing is sufficient, ask:

1. Is the test verifying business logic or DBMS behavior?
2. Does the fake accurately model the required contract and keep state isolated per test?
3. Have SQL and migrations been run on the exact engine the application supports?
4. Are critical constraints tested directly in the DBMS?
5. Are transactions and rollbacks verified when a step fails?
6. Are there concurrency risks or race conditions requiring dedicated tests?
7. Do data types, timezones, collations, and precision match business data?
8. Do integration tests use a dedicated ephemeral database and deterministic data?
9. Are destructive operations on production completely avoided in automated tests?

Fake databases enable fast, isolated logic testing, while real DBMSs verify storage contracts under conditions close to operational systems. Knowing each one's limits allows a team to place tests in the right layer, keep TDD feedback rapid, and reduce the risk of defects appearing only when software meets real data.
