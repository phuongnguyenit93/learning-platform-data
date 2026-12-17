# Clarifying Behavior When Dependencies Fail or Data Does Not Exist

A system often has to query data from a database, external service, cache, or another component before completing a business operation. When no data is available, you must distinguish two situations with very different meanings: **the data does not exist** and **the system cannot determine whether the data exists because a dependency failed**.

If a record does not exist according to the data store's contract, the application can return a “not found” outcome or an intentional empty result. If the database loses connection, times out, or an external service fails to respond, the application does not know whether the record exists. Turning a dependency failure into “not found” corrupts business behavior, hides outages, and can lead to dangerous decisions.

In TDD, separate tests should be written for each situation before finalizing code. These tests clarify the component's contract, establish error-handling expectations, and protect behavior when dependency management changes. The focus here is practicing TDD with JUnit, test doubles, edge cases, and fast feedback.

## Distinguishing Missing Data from Dependency Failure

Consider a product lookup feature by ID:

- **Data exists:** the data store finds the product and returns the record.
- **No data:** the query completes normally, yet no matching record exists.
- **Dependency failure:** the query fails to complete or cannot be trusted due to timeout, connection loss, service error, or invalid response.
- **Invalid input:** the product ID violates the contract, such as `null` or a blank string. This is an input error and can be caught before calling the dependency.

The core distinction is what the system actually knows. With a valid empty result, the system knows no matching record exists at query time. With a dependency failure, the system has no reliable conclusion about the record's existence.

| Situation | What the system knows | Typical appropriate behavior |
|---|---|---|
| Record exists | Data was found. | Return data per contract. |
| Query succeeds with no record | No matching data exists. | Return empty result or not-found error per business contract. |
| Timeout or connection loss | Data existence is unknown. | Report dependency error, apply bounded retry if safe, or return temporarily unavailable status. |
| Dependency returns auth or config error | Request cannot execute due to config or permissions. | Report config/permission error and escalate appropriately; do not disguise as not-found. |
| Invalid input data | Request is invalid before querying. | Reject input and avoid calling the dependency. |

A common HTTP-layer mapping is `404 Not Found` for nonexistent resources and `503 Service Unavailable` when a required service is temporarily unavailable. This is a common choice rather than a mandatory rule for all APIs: product contracts, security policies, and architecture may specify different status codes. Regardless of representation, preserve the semantic distinction between “absent” and “unable to check”.

## Defining the Contract Before Writing Tests

Before starting Red–Green–Refactor, answer these questions:

1. **What counts as nonexistent data?** For example, a successful query returning zero rows, an unknown ID, or a soft-deleted resource.
2. **How can the dependency fail?** Timeouts, connection drops, auth errors, rate limits, server errors, malformed responses, or protocol failures.
3. **Which errors are retryable?** Some transient network faults can recover; auth errors, bad input, or invalid queries usually cannot be fixed by retrying.
4. **What outcome does the business need?** Return data, return empty, reject, use fallback data, defer the operation, or ask the user to retry.
5. **What if it is unknown whether the operation completed?** This is especially critical for writes or payments that might have executed server-side even though the response was lost.
6. **What information may be exposed?** End users typically need to know the operation could not complete; connection strings, SQL, or credentials belong in internal logs.

The contract must describe observable outcomes from the caller's perspective. Do not couple business classes to specific database driver or HTTP client exceptions. Infrastructure boundary adapters are responsible for translating technical errors into stable error types the business layer understands.

## TDD Example: Product Lookup

Suppose the system has the following rules:

- Valid product ID with an existing record returns the product.
- Valid ID with no record throws `ProductNotFoundException`, since this is a required lookup.
- If the product store is unavailable, throw `ProductStoreUnavailableException` so the caller knows the query could not complete.
- `null` or blank IDs are rejected before calling the data store.

This is the example's contract. For an optional search feature, a team might choose `Optional.empty()` instead of throwing a not-found exception. What matters is that the choice is explicit and tested consistently.

### Identifying Test Cases

| Case | Expected outcome | What it protects |
|---|---|---|
| Valid ID, product exists | Return the matching product. | Data is passed to the caller. |
| Valid ID, no product | `ProductNotFoundException`. | Empty query result is interpreted as nonexistent. |
| Data store times out or drops connection | `ProductStoreUnavailableException`. | Infrastructure errors are not turned into not-found. |
| `null` or blank ID | `IllegalArgumentException`. | Data store is not called with invalid input. |

### Writing Tests for the Not-Found Case

First define the data access port and data types needed by the service. The examples below assume Java 17 and JUnit 5:

```java
import java.util.Optional;

interface ProductRepository {
    Optional<Product> findById(String id);
}

record Product(String id, String name) {}

final class ProductNotFoundException extends RuntimeException {
    ProductNotFoundException(String id) {
        super("Product not found: " + id);
    }
}

final class ProductStoreUnavailableException extends RuntimeException {
    ProductStoreUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Write tests for the missing-record case:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Optional;

import org.junit.jupiter.api.Test;

class ProductCatalogServiceTest {
    @Test
    void returnsProductWhenRepositoryFindsIt() {
        Product expected = new Product("P-100", "Keyboard");
        ProductRepository repository = id -> Optional.of(expected);
        ProductCatalogService service = new ProductCatalogService(repository);

        assertEquals(expected, service.getRequired("P-100"));
    }

    @Test
    void reportsNotFoundWhenRepositoryReturnsEmpty() {
        ProductRepository repository = id -> Optional.empty();
        ProductCatalogService service = new ProductCatalogService(repository);

        ProductNotFoundException error = assertThrows(
                ProductNotFoundException.class,
                () -> service.getRequired("P-404")
        );

        assertEquals("Product not found: P-404", error.getMessage());
    }
}
```

At the Red step, tests will not compile if the service class does not exist yet. After creating a minimal skeleton, tests must fail specifically because behavior is unimplemented. When implemented, the service maps `Optional.empty()` to a not-found error per contract.

### Implementing Required Lookup Behavior

```java
import java.util.Objects;

final class ProductCatalogService {
    private final ProductRepository repository;

    ProductCatalogService(ProductRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    Product getRequired(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Product id must not be blank");
        }

        return repository.findById(id)
                .orElseThrow(() -> new ProductNotFoundException(id));
    }
}
```

`Optional.empty()` is a valid query outcome and maps to `ProductNotFoundException`. If `findById` throws `ProductStoreUnavailableException`, that exception passes through the service layer because it has not been established that the product does not exist. The repository adapter must translate technical driver or client errors into `ProductStoreUnavailableException` per contract.

### Writing Tests for Dependency Failure

Create a stub throwing a dependency error:

```java
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;

class ProductCatalogDependencyFailureTest {
    @Test
    void preservesUnavailableFailureInsteadOfReportingNotFound() {
        ProductStoreUnavailableException failure =
                new ProductStoreUnavailableException(
                        "Product store timed out",
                        new TimeoutException("Read timed out")
                );

        ProductRepository repository = id -> {
            throw failure;
        };
        ProductCatalogService service = new ProductCatalogService(repository);

        ProductStoreUnavailableException error = assertThrows(
                ProductStoreUnavailableException.class,
                () -> service.getRequired("P-100")
        );

        assertSame(failure, error);
    }
}
```

This test protects an important guarantee: when the dependency fails, the service must not return `ProductNotFoundException`. If someone later adds `catch (Exception)` and turns every error into not-found, the test catches the contract violation. In systems that need extra context, you can wrap the exception in an application exception while preserving the cause via `cause`; assertions should then check the application error type and cause instead of requiring the exact same exception instance.

### Testing Invalid Inputs and Avoiding Dependency Calls

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

class ProductCatalogInputTest {
    @Test
    void rejectsBlankIdBeforeCallingRepository() {
        AtomicInteger calls = new AtomicInteger();
        ProductRepository repository = id -> {
            calls.incrementAndGet();
            return Optional.empty();
        };
        ProductCatalogService service = new ProductCatalogService(repository);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.getRequired("  ")
        );
        assertEquals(0, calls.get());
    }
}
```

`AtomicInteger` serves here as a lightweight spy to observe repository call counts. The test confirms bad input is blocked at the service boundary, avoiding an unnecessary query. In projects using Mockito, you can use `verifyNoInteractions` or `verify(repository, never()).findById(...)`; only add a mocking library when it makes tests clearer.

## When Missing Data Is a Normal Outcome

Not every missing-record case warrants an exception. Representation depends on business semantics:

| Need | Suitable contract options | Example |
|---|---|---|
| Resource must exist | Return data or throw not-found. | Opening order details by ID. |
| Optional lookup | Return `Optional.empty()` when absent. | Looking up an override config; fall back to default if absent. |
| Multi-result search | Return empty list when nothing matches. | Searching products by keyword with zero matches. |
| Optional relationship | Return empty value per data model. | User profile without an uploaded avatar. |

For instance, a keyword product search typically returns an empty list when nothing matches. Do not raise a system error merely because a valid query matched no rows. Conversely, when opening a specific order and that order does not exist, not-found may be the exact right contract outcome.

An important rule is **never use `null` to ambiguously represent both nonexistent data and dependency failure**. `null` does not explain why data is missing, invites `NullPointerException`, and forces callers to guess its meaning. Use `Optional`, empty lists, typed result wrappers, or application exceptions per contract.

## Handling Different Types of Dependency Errors

Not all dependency failures are equally recoverable. Error categorization determines whether to retry, return an error, fall back, or halt processing.

| Error category | Examples | Common handling strategy |
|---|---|---|
| Transient | Timeouts, connection resets, HTTP 503. | Bounded retries if operation is safe and within deadline. |
| Rate limited | HTTP 429 or `Retry-After` metadata. | Respect supplied wait duration and cap retries. |
| Auth / permissions | HTTP 401/403, expired credentials. | Fix permissions or credentials; blind retries will not help. |
| Invalid input | HTTP 400, schema violation, bad parameters. | Reject request or fix data; do not retry the same input. |
| Nonexistent | HTTP 404 or query with zero records. | Return not-found result if consistent with contract. |
| Contract / response error | Malformed JSON, missing required fields, wrong data types. | Report integration error, log safe diagnostics, handle per policy. |

HTTP status codes are merely examples; client libraries or internal systems may use custom error types. Adapters should normalize these into application-appropriate error types while preserving technical causes for logging and investigation.

### Bounded Retries

Retries can overcome transient errors, yet every retry consumes time and adds load to the system. A retry policy should specify:

- Retry only errors classified as transient.
- Bound the attempt count and total duration by the request deadline.
- Use exponential backoff with jitter so clients do not retry in lockstep.
- Honor `Retry-After` if the protocol provides it.
- Log attempt count and final outcome without logging secrets.
- Stop retrying when the deadline expires or a non-retryable error occurs.

For idempotent read queries, retries may be safer, though load and deadlines still matter. For write operations, a timeout can occur after the server completed the operation but before the client received the response. Resending a write command can create duplicate orders or payments. Use idempotency keys, status checks, or protocols ensuring safe repetition before retrying.

### Fallbacks and Stale Data

Fallbacks are appropriate only when the business explicitly defines which substitute outcome is acceptable. For example, a product page may display stale cached data if users are informed of data freshness and business rules allow it. Inventory or account balance decisions usually cannot guess from stale data without evaluating risk.

Never use fallbacks to turn a dependency failure into a seemingly successful yet misleading result. When reliable data is unavailable, return an unable-to-complete status or ask to retry per contract. When using caches, test fresh cache, expired cache, cache miss, and unreachable cache scenarios.

### Circuit Breakers and Resource Limits

When a dependency fails continuously, a circuit breaker can temporarily stop sending new requests to prevent system overload and give the dependency time to recover. Clearly define closed, open, and half-open states, wait timeouts, failure thresholds, and recovery behavior. Tests must verify that when the circuit is open, the application returns unavailable or an approved fallback—it must never simulate a not-found result.

Timeouts are also part of the operational contract. Without timeouts, a request can hold threads or resources indefinitely. Configure timeouts aligned with the calling flow's deadline and test timeout behavior.

## Testing Failure Branches with Test Doubles

Test doubles simulate outcomes that are hard or unstable to reproduce with live dependencies. Using the repository example above:

- **Stub returning data:** returns `Optional.of(product)` to test the success path.
- **Stub returning empty:** returns `Optional.empty()` to test not-found.
- **Stub throwing error:** throws `ProductStoreUnavailableException` to test timeout or connection loss.
- **Fake repository:** uses an in-memory `Map` to test lookup rules on controlled datasets.
- **Spy:** counts invocations to confirm invalid input never triggers the dependency or retries stay within bounds.

A simple fake repository:

```java
import java.util.Map;
import java.util.Optional;

final class InMemoryProductRepository implements ProductRepository {
    private final Map<String, Product> products;

    InMemoryProductRepository(Map<String, Product> products) {
        this.products = Map.copyOf(products);
    }

    @Override
    public Optional<Product> findById(String id) {
        return Optional.ofNullable(products.get(id));
    }
}
```

This fake is suitable for testing business rules against in-memory data. It does not prove SQL queries, data mapping, or connection-loss handling in the database adapter work correctly. Those behaviors require integration tests with a test database or equivalent environment.

Do not mock every internal detail. If the goal is verifying `ProductCatalogService` distinguishes empty from unavailable, a repository stub suffices. If the goal is verifying the real repository translates driver errors into `ProductStoreUnavailableException`, test the adapter at the integration boundary.

## Designing Integration Tests for Dependency Boundaries

Unit tests with stubs confirm how the service reacts to predetermined outcomes. Integration tests confirm that the real adapter translates external technology outcomes into the application contract. For a repository, include scenarios where:

1. An existing record maps accurately to `Product`.
2. A successful query with zero rows maps to `Optional.empty()`.
3. Connection errors or timeouts translate into the defined dependency exception.
4. Malformed responses or stored data violating schema are recognized as integration errors.
5. Resources are closed and connections released on failure.

Do not force unit tests to spin up a real database. Separating test levels keeps Red–Green–Refactor fast while integration tests still validate assumptions about SQL, drivers, serialization, and protocols.

## Edge Cases to Clarify

When building tests for absent data or dependency failures, also consider:

- **Nonexistent ID vs. malformed ID:** a valid ID with no record differs from an ID violating format rules.
- **Record deleted mid-flow:** an initial lookup result may no longer hold when a subsequent operation executes. Revalidate data at points requiring consistency.
- **Access permissions:** unauthorized users do not necessarily receive the same result as authorized users. Some systems intentionally return not-found to avoid leaking resource existence; this is a security policy that must be documented explicitly.
- **Stale cache data:** a record may be deleted or updated in the primary source while the cache is out of sync. Define acceptable consistency levels and time-to-live (TTL).
- **Contract-violating empty response:** a service returning an empty body or `null` due to a protocol error does not automatically mean the resource does not exist.
- **Multiple dependencies:** a flow may pull data from several services. Clarify which parts are mandatory, which are optional, and whether partial results are allowed when one dependency fails.
- **Timeout after operation completion:** especially critical for data writes, notifications, or payments; require status checks or idempotency keys before resending.
- **Repeated failure after retries:** verify maximum attempt count, total duration, and the final error returned to the caller.

## TDD Workflow for Failure Branches

1. **Describe observable outcomes.** Clearly specify inputs, dependency state, and what the caller must receive.
2. **Separate each scenario.** Data present, data absent, transient failure, permanent failure, and invalid input need dedicated tests.
3. **Verify the oracle.** Check outcomes against business requirements and dependency contracts. Never infer “does not exist” solely from a connection error.
4. **Write test doubles.** Create stubs returning data, returning empty, or throwing exceptions to reproduce each branch repeatably.
5. **Run Red.** Confirm tests fail because behavior is not yet implemented, not due to misconfigured environment or test doubles.
6. **Write minimal code.** Map each outcome to the agreed behavior; keep technical faults separate from business outcomes.
7. **Run Green and Refactor.** Run targeted tests, then improve exception names, adapter boundaries, and dependency management while keeping tests green.
8. **Integration-test at the boundary.** Verify real adapters distinguish absent data from connection failures, timeouts, and malformed responses.
9. **Test operational behavior.** If retries, timeouts, fallbacks, or circuit breakers exist, test limits, deadlines, and safe repetition.

## Common Mistakes

- **Catching all exceptions and returning not-found:** hides infrastructure outages and misleads callers about data state. Only map valid empty results to not-found.
- **Returning an empty list when a service fails:** blurs the distinction between “no results” and “unable to search”. Use typed errors or classified results.
- **Retrying every error:** increases load and cannot fix invalid inputs, permissions, or config bugs. Retry only transient errors, with limits.
- **Retrying non-idempotent writes:** can cause duplicate side effects if the initial response was lost. Use idempotency keys or status checks before retrying.
- **Using stale caches without rules:** can serve wrong inventory, permissions, or balances. Use fallbacks only when permitted by the business and backed by freshness criteria.
- **Mocking the entire integration layer:** unit tests may pass while the real adapter mishandles SQL or protocols. Add integration tests at the boundary.
- **Using `null` for multiple states:** callers cannot tell absent data from errors or programming bugs. Use `Optional`, empty lists, or meaningful exceptions per contract.
- **Skipping input validation before calling dependencies:** generates wasteful requests and makes input errors hard to tell apart from infrastructure faults. Check preconditions at the appropriate boundary.

When TDD covers success outcomes, missing data, invalid inputs, and dependency failures, system behavior becomes much clearer. Test doubles provide fast feedback for each branch; integration tests verify real adapters; retry, timeout, and fallback policies are verified against the contract. As a result, the application does not mistake temporary outages for missing data and handles errors consistently and safely.
