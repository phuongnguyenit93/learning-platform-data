# Verifying compatibility between test doubles and real components

A test double is an object used in tests to substitute for a real dependency. Stubs supply predefined responses, fakes simulate part of behavior with a simple implementation, mocks record interactions to verify, and dummies merely fill unused parameter slots. These objects help tests run fast and stably, but are only helpful when they accurately reflect the contract provided by the real component.

If a fake permits reserving stock beyond available quantity while the database adapter rejects it, unit tests may pass while the real application still fails. If an external service stub returns a response structure different from the actual API, caller tests may miss compatibility breaking changes. Therefore, it is necessary to verify that the test double and the real component share the same behavior at the published boundary.

In TDD, a boundary's contract should be described by tests runnable against multiple implementations: a fake in unit tests, a real adapter in integration tests, or the provider of an external service. This approach lets test doubles give fast feedback while staying grounded in real behavior.

## 1. Compatibility means adhering to the same contract

Two objects are compatible when callers can use them through the same interface and receive the promised behavior. Having the same method names or return types is not enough. The contract also includes the semantics of data, results, errors, state, and side effects.

For example, an inventory storage port might publish these behaviors:

- Querying a non-existent SKU returns an empty result.
- Reserving a positive quantity when stock is sufficient succeeds and decreases available quantity by that amount.
- Reserving above available quantity returns failure without changing stock.
- Zero or negative quantities are rejected with an input error.
- A reservation operation must protect stock invariants under concurrent requests.

A fake and a JDBC adapter may use very different data structures, yet callers must observe the same contractual behavior. The fake may use an in-memory `Map`; the real adapter may use SQL transactions and conditional updates.

Compatibility usually needs reviewing across multiple dimensions:

| Dimension | What must align | Verification question |
|---|---|---|
| Interface | Methods, types, and parameter semantics | Can the caller swap implementations without changing how it calls them? |
| Results | Return values and post-operation state | Do identical inputs yield identical observable outcomes? |
| Errors | Error types, error codes, or decline outcomes | How are invalid input and operational failures distinguished? |
| State | Pre- and post-operation invariants | Does failure leave partial changes behind? |
| Side effects | Writing data, sending messages, payments | Are they performed the right number of times under the right conditions? |
| Timing and concurrency | Timeouts, retries, ordering, and contention | Is behavior stable when requests arrive concurrently? |
| Format | JSON, schema, headers, or messages | Is data compatible with both caller and provider? |

Not every test double needs to simulate every characteristic of the real component. An in-memory fake may not simulate row locks or network latency. What matters is clearly identifying which slice of the contract the fake supports and which slice must be verified in integration or contract tests.

## 2. Why can test doubles drift from real components?

Test doubles are usually written to simplify testing. That simplicity creates several risks:

- **Duplicated logic:** the fake reimplements business rules and may contain bugs different from the production adapter.
- **Overly optimistic assumptions:** a mock returns success for every call even though the real service can reject data or time out.
- **Missing edge cases:** the fake does not handle missing keys, negative quantities, duplicate records, or storage errors.
- **Semantic mismatch:** the fake returns `null` while the real adapter returns `Optional.empty()`, or uses `false` for both invalid input and missing resources.
- **State differences:** the fake mutates memory immediately, while the real adapter has transactions, rollbacks, or unique constraints.
- **Timing differences:** a stub answers immediately, while the real service has timeouts, retries, or asynchronous outcomes.
- **Protocol differences:** a WireMock stub accepts a simple request while the real provider requires different headers, schema, or authentication.

When test doubles fail to keep up with the contract, tests can create a false sense of security. A green unit test suite only proves the component's behavior in the simulated environment; it does not automatically prove the real adapter or external service works compatibly.

## 3. Defining the boundary contract before writing a fake

Describe behavior from the caller's perspective. Avoid starting by looking at what an existing fake does and treating that as the specification. The contract must be rooted in product requirements, published interfaces, and architectural decisions.

For example, define an inventory port:

```java
import java.util.Optional;

public interface InventoryPort {
    Optional<Integer> availableQuantity(String sku);

    /**
     * Reserves a positive quantity if stock is sufficient.
     * Returns false if SKU does not exist or stock is insufficient.
     * Throws IllegalArgumentException if quantity is not positive.
     */
    boolean reserve(String sku, int quantity);
}
```

Javadoc clarifies the semantics every implementation must obey. For a real system, rules for blank SKUs, units of measure, idempotency keys, transactions, or infrastructure errors may also be needed. Those belong in the contract whenever callers must rely on them.

An interface only describes method signatures. The behavioral contract needs to be expressed through tests, documentation, and possibly schemas or protocols. Tests should not merely assert a method exists; they must assert success cases, rejection cases, and post-operation state.

## 4. Running the same contract test suite against fake and real implementations

An effective way to detect behavioral drift is writing a shared contract test suite. In JUnit 5, shared tests can live in an abstract class while each implementation supplies the object under test and data setup hooks.

Example contract test class:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

abstract class InventoryPortContractTest {
    protected InventoryPort port;

    protected abstract InventoryPort createPort();

    protected abstract void resetStore();

    protected abstract void seedStock(String sku, int quantity);

    @BeforeEach
    void createFreshPort() {
        port = createPort();
        resetStore();
    }

    @Test
    void returnsEmptyForUnknownSku() {
        assertTrue(port.availableQuantity("UNKNOWN").isEmpty());
    }

    @Test
    void reservesAvailableQuantityAndReducesStock() {
        seedStock("SKU-01", 5);

        assertTrue(port.reserve("SKU-01", 2));

        assertEquals(3, port.availableQuantity("SKU-01").orElseThrow());
    }

    @Test
    void rejectsReservationAboveAvailableStockWithoutChangingIt() {
        seedStock("SKU-01", 5);

        assertFalse(port.reserve("SKU-01", 6));

        assertEquals(5, port.availableQuantity("SKU-01").orElseThrow());
    }

    @ParameterizedTest
    @ValueSource(ints = {0, -1})
    void rejectsNonPositiveQuantityWithoutChangingStock(int quantity) {
        seedStock("SKU-01", 5);

        assertThrows(
            IllegalArgumentException.class,
            () -> port.reserve("SKU-01", quantity)
        );

        assertEquals(5, port.availableQuantity("SKU-01").orElseThrow());
    }
}
```

The abstract class describes what every implementation must do. Each test creates a fresh instance, seeds data, and verifies results through `InventoryPort`. JUnit Jupiter supports inheriting `@Test` methods from a superclass, so concrete subclasses run the same check suite.

### Running contract tests with the fake

The fake can store quantities in a `Map`:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class FakeInventoryPort implements InventoryPort {
    private final Map<String, Integer> stock = new HashMap<>();

    void putStock(String sku, int quantity) {
        stock.put(sku, quantity);
    }

    void clear() {
        stock.clear();
    }

    @Override
    public Optional<Integer> availableQuantity(String sku) {
        return Optional.ofNullable(stock.get(sku));
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        Integer available = stock.get(sku);
        if (available == null || available < quantity) {
            return false;
        }

        stock.put(sku, available - quantity);
        return true;
    }
}
```

Concrete test class:

```java
class FakeInventoryPortContractTest extends InventoryPortContractTest {
    private FakeInventoryPort fake;

    @Override
    protected InventoryPort createPort() {
        fake = new FakeInventoryPort();
        return fake;
    }

    @Override
    protected void resetStore() {
        fake.clear();
    }

    @Override
    protected void seedStock(String sku, int quantity) {
        fake.putStock(sku, quantity);
    }
}
```

Contract tests check whether the fake satisfies the published rules. If the fake accidentally allows reserving quantity 0, the shared test catches the bug right in unit testing.

### Running the same contract tests with the JDBC adapter

The real database-backed adapter can implement the same interface. A reservation operation needs a conditional update to avoid reading quantity and overwriting based on stale data:

```sql
UPDATE inventory
SET available_quantity = available_quantity - ?
WHERE sku = ? AND available_quantity >= ?
```

If the updated row count is 1, reservation succeeded; if 0, the SKU does not exist or stock is insufficient. The adapter still needs to validate a positive quantity before running the statement. Atomic conditional updates in the database protect against two transactions reading the same stock and both decrementing it.

The contract test class for the JDBC adapter can extend the shared test suite:

```java
class JdbcInventoryPortContractTest extends InventoryPortContractTest {
    private final DataSource dataSource = TestDatabase.dataSource();

    @Override
    protected InventoryPort createPort() {
        return new JdbcInventoryPort(dataSource);
    }

    @Override
    protected void resetStore() {
        JdbcInventoryTestData.clear(dataSource);
    }

    @Override
    protected void seedStock(String sku, int quantity) {
        JdbcInventoryTestData.insert(dataSource, sku, quantity);
    }
}
```

`TestDatabase` and `JdbcInventoryTestData` are project integration fixtures responsible for creating schemas, clearing data, and inserting test records. In the pipeline, the JDBC contract test class must run against an actual test database or suitable container. Do not replace it with a fake and conclude the JDBC adapter is compatible.

When both `FakeInventoryPortContractTest` and `JdbcInventoryPortContractTest` run the same tests, they are verified against a common set of behaviors. If one implementation handles something differently, the tests pinpoint the divergence.

## 5. What shared contract tests can and cannot prove

Shared contract tests verify rules observable through the interface, but do not prove every property of an implementation.

| Can be checked in shared contract suite | Needs additional tests at appropriate layer |
|---|---|
| Query results for existing or non-existent SKU. | Query plans, indexes, or database performance. |
| Successful reservation and accurate stock reduction. | Contention among multiple concurrent transactions. |
| Over-stock reservation rejected and state unchanged. | Row locking, isolation levels, and deadlock behavior. |
| Invalid quantity rejected. | Schema constraints and historical data during migrations. |
| Published domain error types or outcomes. | Timeouts, connection drops, retries, and failure recovery. |
| Fake and adapter return results with the same meaning. | Latency, connection limits, and load capacity. |

An in-memory fake usually cannot prove atomicity when multiple threads mutate state concurrently. Adding `synchronized` in a fake might make concurrency tests pass while the real database still has race condition bugs. Thus, concurrency tests must run against the adapter and infrastructure that exhibit the relevant characteristics.

## 6. Checking limitations that fakes often miss

List the aspects where a fake may oversimplify:

- **Not found:** a fake may return `null` while the real adapter throws an exception or vice versa.
- **Duplicate data:** a `Map` overwrites keys automatically, whereas a database rejects unique constraint violations.
- **Transactions:** a fake updates directly, whereas a database can roll back the entire operation.
- **Ordering:** a collection in a fake may preserve insertion order, whereas a database query without `ORDER BY` guarantees no order.
- **Case sensitivity:** string comparison in Java may differ from database collation.
- **Nulls and default values:** Java objects can hold null, whereas a schema may have `NOT NULL` or defaults.
- **Numeric precision:** numeric types in a fake may hold more digits than a database decimal column.
- **Time:** a fake may store `Instant`, whereas a database stores timestamps with different precision or timezone handling.
- **Length limits:** a fake accepts long strings, whereas a table column has a length limit.

Each difference only needs checking when relevant to the contract or system risk. There is no need to turn a fake into a database clone. Keep fakes simple and add integration tests for properties fakes cannot represent.

## 7. Checking compatibility of HTTP APIs

For HTTP services, a test double is usually a stub server or mock web server. The caller sends requests to the stub and receives preconfigured responses. This is useful for testing success, error, and timeout handling logic, but a stub does not itself prove the real provider honors the contract.

For example, a client calls a customer service:

```java
record CustomerProfile(String id, String displayName) {}

interface CustomerDirectory {
    CustomerProfile findCustomer(String customerId);
}
```

An HTTP stub can return JSON:

```json
{
  "id": "customer-42",
  "displayName": "Nguyen An"
}
```

Client tests can confirm JSON maps properly to `CustomerProfile`. However, if the provider renames `displayName` to `name`, the stub keeps returning old JSON and client tests stay green. A contract test is needed to connect consumer expectations with provider capabilities.

### Consumer-driven contracts

Consumer-driven contract tests record the requests a consumer sends and the responses the consumer needs to function. The provider then verifies that its API version still satisfies those interactions.

An HTTP contract usually needs to specify:

- Method and path.
- Relevant query parameters, headers, and authentication details.
- Content type and request/response schemas.
- Status codes for success and error categories.
- Required fields, optional fields, and handling of unknown fields.
- Semantics of null, missing fields, and default values.
- Versioning compatibility rules and breaking changes.

Pact is a popular tool for consumer-driven contract testing. The consumer generates a contract from needed interactions; the provider runs verification to prove its implementation meets the contract. Other tools or schema tests can be used if the architecture already has a standard.

Stub servers still have a role in client unit tests. Contract verification adds evidence that the real provider is compatible. Integration or end-to-end tests can further verify deployment config, authentication, and cross-system flows.

## 8. Checking compatibility of messages and events

For asynchronous systems, test doubles may simulate a message broker or consumer. Message contracts need more than an event name:

- Event name and schema version.
- Required fields, data types, and field semantics.
- Event ID, aggregate ID, and timestamp.
- Rules for handling duplicate messages.
- Event ordering if consumers rely on ordering.
- Behavior when encountering new fields or unsupported versions.
- Retries, dead-letter handling, and poison messages.

For example, an `OrderConfirmed` event might contain `orderId`, `customerId`, `total`, and `currency`. A fake publisher can store emitted events for unit tests to inspect contents. Yet to prove producer and consumer compatibility, schemas or contracts between both sides must be verified.

Do not compare raw JSON strings, because field ordering is not necessarily meaningful and some fields may serialize in equivalent ways. Validate structure and semantics against a schema. With Avro, Protobuf, or JSON Schema, verify version compatibility according to the rules of the format in use.

## 9. Using contract tests for alternative implementations

The abstract contract test pattern is not limited to repositories. It can be used across multiple implementations of an interface:

- Fake repository and SQL adapter.
- In-memory event store and database-backed event store.
- Local file storage and cloud object storage.
- Fake clock and system-time clock adapter.
- Simulated encoder and real library implementation.

For instance, a `DocumentStore` may have in-memory and object-storage implementations. The shared contract suite tests `put`, `get`, `delete`, not-found behavior, and content integrity. The cloud implementation needs separate integration tests for access permissions, metadata, timeouts, and network error handling.

Do not force every implementation to have identical capabilities if they do not share the same contract. If a backend does not support deletion or only supports sequential reads, split interfaces by capability or clearly define unsupported outcomes. A fake should not pretend to support features the real implementation cannot provide.

## 10. Keeping test doubles simple yet honest

A fake does not need to copy how the real implementation works. It needs to simulate observable behavior accurately across the scope tests rely on.

A good fake usually has these traits:

- Uses small, easy-to-understand data structures.
- Implements contractual rules, especially results and post-operation state.
- Has clear initial seeding and reset mechanisms.
- Does not invent rules differing from production.
- Does not simulate unsupported properties like distributed transactions or database locks.
- Runs the same contract test suite as the real implementation whenever possible.

Do not put every detail of the real system into a fake. If a fake needs a transaction manager, connection pool, retry policy, and lock manager to mimic production, using the real adapter in integration tests is probably better than turning the fake into a second system.

## 11. Preventing contract tests from repeating implementation bugs

A shared test suite can be wrong if authors treat the fake's behavior as the specification and write tests confirming that very behavior. When both fake and adapter run the tests, both may pass while still violating requirements.

To reduce this risk:

1. Derive the contract from confirmed requirements, API specs, or business decisions.
2. Use concrete examples and compute expected results independently of implementations.
3. Add edge cases and past production bugs.
4. Review tests like production code; tests can have bugs too.
5. Add tests at other layers for properties unobservable through the interface.
6. Never let a fake supply the expected values for its own assertions.

For example, if a test calls `reserve` and then checks `availableQuantity` while both methods of the fake share the same buggy function, the test can pass due to self-consistent bugs. Add examples with pre-computed outcomes, such as initial stock 5, reserving 2 leaves 3, and reserving 6 leaves 5.

## 12. Checking errors and state after failure

A critical part of compatibility is how implementations handle failure. Two implementations might both return `false` yet differ in post-operation state: one changes nothing, while the other decremented stock before reporting failure.

Contract tests should assert both outcome and state:

```java
@Test
void failedReservationDoesNotChangeAvailableStock() {
    seedStock("SKU-01", 5);

    boolean reserved = port.reserve("SKU-01", 6);

    assertFalse(reserved);
    assertEquals(5, port.availableQuantity("SKU-01").orElseThrow());
}
```

For multi-step operations, define the atomicity contract. If a failure occurs midway, is state rolled back, retried, or compensated? Simple fakes can simulate certain outcomes, but integration tests must confirm real transactions or recovery mechanisms behave properly.

Do not assert only broad exception types. If callers need to distinguish not found, insufficient stock, and unavailable database, keep those cases distinct in the contract. A fake that always throws `RuntimeException` for all errors can leave caller tests failing to cover realistic error handling.

## 13. Verifying substitutability in dependency injection

One purpose of interfaces is allowing callers to use multiple implementations without knowing concrete classes. Verify at the wiring level that the application configures the right adapter in the corresponding environment.

For example, a unit test constructs the service with a fake:

```java
InventoryService service = new InventoryService(fakeInventoryPort);
```

In the application, a dependency injection container may supply `JdbcInventoryPort`. Integration tests configuring the application context or module wiring are needed to confirm the right bean/adapter is selected. If tests only instantiate `InventoryService` directly, they do not prove production configuration will not accidentally inject a fake or wrong implementation.

Separate tests by responsibility:

- Unit tests verify caller logic with fakes or stubs.
- Contract tests verify each implementation honors the interface.
- Integration tests verify adapters and wiring against real infrastructure.
- Contract/provider tests verify protocol compatibility between independent services.
- End-to-end tests verify key flows across the whole system.

There is no need to run the full end-to-end suite for every small change. Choose test layers based on risk and where contracts could break.

## 14. Process for updating test doubles when contracts change

When requirements or APIs change, update in a controlled sequence:

1. **Identify the contract change:** which fields are new, which behaviors changed, which errors were added or removed.
2. **Update contract tests:** add or edit examples describing new outcomes before changing implementations.
3. **Run tests against the fake:** confirm the fake exposes un-updated behavior.
4. **Update the fake:** implement the new contract accurately while keeping the fake simple.
5. **Run contract tests against the real implementation:** confirm the adapter also satisfies the new behavior.
6. **Update integration or provider verification:** check infrastructure-dependent and protocol properties.
7. **Update callers and stubs:** ensure test data reflects new schemas or responses.
8. **Re-run related tests:** confirm caller, fake, and real adapter agree on the contract.

If an API change breaks compatibility, plan a versioning, migration, or transition strategy. Do not just patch the fake to make tests green while production callers still hit the old API.

## 15. Common mistakes when checking compatibility

- **Checking only interface signatures:** identical methods do not guarantee identical semantics.
- **Treating the fake as the specification:** a fake can misrepresent requirements without an independent contract.
- **Mocking every dependency:** tests only check preconfigured responses and skip testing real adapters.
- **Skipping contract tests on real implementations:** fakes stay green while production adapters may be broken.
- **Using fakes to test concurrency:** fakes do not simulate database locks or transactions.
- **Ignoring post-error state:** a failed outcome can leave partially mutated data behind.
- **Skipping HTTP schema and error checks:** client stubs stay green even after the provider changed responses.
- **Skipping message versioning checks:** producer and consumer can interpret schemas differently.
- **Letting fakes grow as complex as production:** creates a hard-to-maintain second implementation.
- **Adjusting tests to match current implementation:** loses contract meaning when behavior is wrong.

## 16. Compatibility review checklist

Before relying on a test double, verify:

- [ ] Is the contract defined from requirements or agreed interfaces?
- [ ] Do tests check success, rejection, and important error outcomes?
- [ ] Is state after failed operations asserted?
- [ ] Do the fake and real implementation run the same contract test suite?
- [ ] Are there separate integration tests for properties the fake cannot simulate?
- [ ] Are concurrency, transactions, or idempotency tested if required by the contract?
- [ ] Are HTTP requests/responses, schemas, and status codes verified between consumer and provider?
- [ ] Are events/messages tested for versioning, required fields, and duplicate handling rules?
- [ ] Does the test double stay within a simple scope without pretending to simulate everything?
- [ ] When contracts change, are fakes, adapters, callers, and stubs updated together?

Compatibility between test doubles and real components is best protected by a clear behavioral contract and tests executed against each implementation. Fakes provide fast feedback, while integration and contract tests verify properties fakes cannot represent. When every test sits at the right layer and test doubles are checked regularly, teams can substitute dependencies in TDD while remaining confident real-world behavior matches caller expectations.
