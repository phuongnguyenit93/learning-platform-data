# Data Types, Errors, and Exceptions Crossing Dependency Boundaries

In **Dependency Injection (DI)**, replacing one implementation with another is safe only when both obey the same **dependency contract**. That contract does not stop at method names and parameter types: it also defines **valid values**, **outcomes when business logic does not succeed**, **errors when an operation cannot be performed**, **exceptions that may be thrown**, and **responsibilities for resources**.

Consider two implementations of `ProductCatalog`: one reads from memory, and one queries a database. Both can declare:

```java
Optional<Product> findById(String productId) throws CatalogAccessException;
```

However, for a `ProductService` to use them interchangeably, we must also agree that:

- `Optional.of(product)` means valid data was found.
- `Optional.empty()` means the query succeeded, yet **no matching product exists**.
- `CatalogAccessException` means a reliable answer could not be obtained due to an access error; **it must not be treated as equivalent to "not found."**
- No implementation may return `null` instead of an `Optional`.
- `productId` must be valid; behavior for invalid arguments must also be clear.

This lesson belongs to the **Dependency Contracts** chapter of the **DEPENDENCY_INJECTION** module, connecting API design with **Inversion of Control (IoC)**, constructor injection, the composition root, scope/lifecycle management, and pure Java testing before using a DI container.

## 1. Where Is the Dependency Boundary?

A *dependency boundary* is the point where a consuming component invokes a contract provided by another component. For example:

```mermaid
flowchart LR
    Caller["API / user interface"]
    Service["ProductService<br/>application logic"]
    Port["ProductCatalog<br/>contract/port"]
    Db["DbProductCatalog<br/>database adapter"]
    Memory["InMemoryProductCatalog<br/>in-memory adapter"]

    Caller --> Service
    Service -->|"constructor injection + calls findById"| Port
    Db -.->|"implements"| Port
    Memory -.->|"implements"| Port
```

`ProductService` only needs to know `ProductCatalog`'s API, not SQL query details, HTTP, or how data is cached. At runtime, the **composition root** selects a concrete adapter and passes it into the service.

For every call across that boundary, at least four aspects of the contract must be described:

| Contract aspect | Question to answer | Example |
| --- | --- | --- |
| **Input types** | Which inputs are valid? Is `null` allowed? | `productId` is a non-blank string |
| **Output types** | Which values represent success and missing data? | `Optional<Product>`; `empty` means not found |
| **Errors and exceptions** | Which cases are business outcomes, and which are failures? | Not found differs from lost connection |
| **Lifetime and ownership** | Who manages the dependency and returned resources? | Root closes connections owned by the adapter; caller does not close shared dependencies |

**Java interfaces express part of the contract**, specifically names, types, and checked exceptions. Guarantees such as "never return `null`," "do not close the caller's resources," or "`empty` strictly means not found" still need to be documented and verified with tests.

## 2. Choose Data Types to Express Business Meaning Accurately

### 2.1. Input Types: Avoid Losing Meaning Across the Boundary

The following method compiles yet permits many meaningless values:

```java
void charge(String id, double amount, String currency);
```

Issues to consider:

- `id` can be `null` or a whitespace-only string.
- `double` has binary floating-point representation errors; it is unsuitable for representing money requiring exact calculation.
- `currency` can be any arbitrary string, such as `"ABC"` or an empty string.
- It is unclear whether `amount` is in major units or minor units.

In a real application, you can replace these with more meaningful types: `OrderId`, `Money`, and `Currency`, or use `long amountVnd` with a clear **VND unit** convention for simple exercises. When using `BigDecimal` for money, agree on units, scale, and rounding rules at the boundary rather than merely switching from `double` to `BigDecimal` and assuming that is enough.

Do not create a custom type for every string if it adds no value. However, values with multiple constraints, shared across multiple dependencies, or prone to unit confusion often deserve **immutable value objects** with validation at creation time.

### 2.2. Output Types: Distinguish "Absent" from "Unreachable"

| Situation | Typically suitable representation | What to watch out for |
| --- | --- | --- |
| Found exactly one product | `Product` or `Optional.of(product)` | Returned object is valid and matches the contract |
| Query succeeded but no match found | `Optional.empty()` | Does not mean a database error |
| List query succeeded with zero items | Empty list, e.g. `List.of()` | Usually no need to return `null` |
| Multiple expected business outcomes | Result type with explicit states, e.g. `APPROVED` / `DECLINED` | Do not overload `null` or booleans with multiple ambiguous states |
| Cannot obtain a reliable answer | Exception or explicit error type, per contract | Caller must distinguish this from normal absence of data |

`Optional<T>` is especially useful as the **return type** of a query that may find no match. It is not a default replacement for fields, parameters, or collections. For lists, returning an empty list is usually simpler than `Optional<List<T>>`.

For instance, if a payment method has states **approved, declined by business rules, requires additional verification**, `Optional<Receipt>` hides those reasons. In that case, use a result type that clearly separates the cases: an enum with associated data, or dedicated result types appropriate to the Java version and system needs.

### 2.3. Prevent Infrastructure Types from Entering Business Contracts

A business contract should not force callers to understand `ResultSet`, `SQLException`, `HttpResponse`, or JSON DTOs defined by an external vendor when those concepts do not belong to the business domain. When switching from JDBC to an HTTP API, the application layer will suffer unnecessary impact if infrastructure types leak out of the port.

Instead of:

```java
// Example API coupled to JDBC:
java.sql.ResultSet findProduct(String id) throws java.sql.SQLException;
```

we can define:

```java
interface ProductCatalog {
    // Optional.empty(): read succeeded but product was not found.
    // CatalogAccessException: could not obtain a reliable answer.
    java.util.Optional<Product> findById(String id)
            throws CatalogAccessException;
}
```

*These two snippets illustrate API shape; the next section provides a complete runnable Java program.*

The second contract allows the adapter to perform **data translation** and **infrastructure error translation** before returning control to the business layer.

## 3. Classify Failures Before Choosing Return Values vs. Exceptions

Clarify the distinction between an **expected outcome** and an **operation failure**. This is a design choice, not merely an exception-naming preference.

| Situation category | Example | Suggested representation | What can the caller do? |
| --- | --- | --- | --- |
| Success | Product found | Valid value | Use the result |
| Normal absence of data | No product matches ID | `Optional.empty()` | Display "not found" |
| Expected business rejection | Insufficient account limit | `Declined` in result type | Notify user, request another action |
| Invalid input data | Blank ID, negative quantity | Validate; may throw `IllegalArgumentException` on internal APIs | Fix input; at an HTTP boundary, return error 400 |
| Dependency unavailable | Query timeout, DB connection lost | Infrastructure exception across port, translated at the right layer | Handle transient failure; may retry per policy |
| Contract violation / programming bug | Adapter returns `null` when promising `Optional` | Detect and report clearly | Fix the implementation or tests |
| Operation cancellation / interruption | Thread interrupted | Follow cancellation/interruption contract | Stop, clean up resources, never swallow the signal |

These are **design guidelines**, not a single Java rule forcing every expected outcome to use a return value or every fault to throw an exception. What matters is that implementations interpret each state with the **same meaning** and consumers know how to handle it.

Avoid writing:

```java
try {
    return catalog.findById(id);
} catch (Exception error) {
    return java.util.Optional.empty(); // WRONG: turns every error into "not found".
}
```

This code breaks the contract: "not found" is conflated with network failures, configuration errors, programming bugs, and potentially thread interruption. Users receive wrong results, and operations lose failure signals.

## 4. Pure Java Program: One Contract, Two Outcomes, and One Infrastructure Failure

Create `DependencyContractDemo.java`. The program uses an interface for product lookup, simulates an in-memory adapter, and injects the dependency into the service via its constructor.

```java
import java.util.Objects;
import java.util.Optional;

public class DependencyContractDemo {

    // Data understood by the application layer; contains no JDBC/HTTP types.
    static final class Product {
        private final String id;
        private final String title;

        Product(String id, String title) {
            this.id = Objects.requireNonNull(id, "id");
            this.title = Objects.requireNonNull(title, "title");
        }

        String getId() {
            return id;
        }

        String getTitle() {
            return title;
        }
    }

    // Failure accessing catalog: cannot obtain a reliable result.
    static final class CatalogAccessException extends Exception {
        CatalogAccessException(String message) {
            super(message);
        }

        CatalogAccessException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    // Contract that every adapter must obey.
    interface ProductCatalog {
        /**
         * @param productId valid ID, non-null and non-blank.
         * @return the product if found; Optional.empty() if absent.
         *         Never returns null.
         * @throws CatalogAccessException if access fails.
         */
        Optional<Product> findById(String productId)
                throws CatalogAccessException;
    }

    // Simulated adapter: no database or network needed.
    static final class InMemoryProductCatalog implements ProductCatalog {
        private final boolean unavailable;

        InMemoryProductCatalog(boolean unavailable) {
            this.unavailable = unavailable;
        }

        @Override
        public Optional<Product> findById(String productId)
                throws CatalogAccessException {
            if (unavailable) {
                throw new CatalogAccessException("Simulated catalog outage");
            }

            if ("P-101".equals(productId)) {
                return Optional.of(new Product("P-101", "Java Basics"));
            }

            return Optional.empty();
        }
    }

    // Meaningful error at the application layer, decoupled from the adapter.
    static final class ProductLookupUnavailableException
            extends RuntimeException {
        ProductLookupUnavailableException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    static final class ProductService {
        private final ProductCatalog catalog;

        // Constructor injection: service does not instantiate or look up the adapter.
        ProductService(ProductCatalog catalog) {
            this.catalog = Objects.requireNonNull(catalog, "catalog");
        }

        Optional<String> findTitle(String productId) {
            if (productId == null || productId.trim().isEmpty()) {
                throw new IllegalArgumentException(
                        "productId must not be blank");
            }

            try {
                return catalog.findById(productId).map(Product::getTitle);
            } catch (CatalogAccessException cause) {
                // Preserve cause for diagnostics; do not return empty().
                throw new ProductLookupUnavailableException(
                        "Cannot look up product now", cause);
            }
        }
    }

    public static void main(String[] args) {
        // Composition root selects implementations and wires objects.
        ProductCatalog catalog = new InMemoryProductCatalog(false);
        ProductService service = new ProductService(catalog);

        System.out.println("FOUND: "
                + service.findTitle("P-101").orElse("missing"));
        System.out.println("MISSING: "
                + service.findTitle("P-999").orElse("missing"));

        ProductService unavailableService = new ProductService(
                new InMemoryProductCatalog(true));

        try {
            unavailableService.findTitle("P-101");
        } catch (ProductLookupUnavailableException error) {
            System.out.println("ERROR: TEMPORARILY_UNAVAILABLE");
        }
    }
}
```

Run with the JDK:

```bash
javac DependencyContractDemo.java
java DependencyContractDemo
```

Output:

```text
FOUND: Java Basics
MISSING: missing
ERROR: TEMPORARILY_UNAVAILABLE
```

### 4.1. Three Distinct Paths Across the Same Boundary

```mermaid
flowchart TD
    Service["ProductService.findTitle(id)"]
    Port["ProductCatalog.findById(id)"]
    Found["Optional.of(Product)"]
    Missing["Optional.empty()"]
    Broken["CatalogAccessException"]
    Title["Optional.of(title)"]
    Empty["Optional.empty()"]
    Failure["ProductLookupUnavailableException<br/>(preserves cause)"]

    Service --> Port
    Port -->|"found"| Found
    Port -->|"not found"| Missing
    Port -->|"access failed"| Broken
    Found --> Title
    Missing --> Empty
    Broken --> Failure
```

Crucially, `Optional.empty()` and `CatalogAccessException` carry **different semantics**. Consumers can translate them into different UI states or HTTP responses. An HTTP API might typically map *not found* to 404 and *temporarily unavailable infrastructure* to 503, depending on application policy; that is a decision at the **HTTP boundary**, not a detail to inject into `ProductCatalog`.

### 4.2. Boundaries Protected in the Example

- **Input data:** the service blocks `null` or blank IDs before calling the port. In a real system, the ID can be wrapped in a value object if multiple places share the same rule.
- **Output data:** the port returns `Optional<Product>`; the service transforms it into `Optional<String>` matching the caller's needs.
- **Errors:** the adapter reports `CatalogAccessException`, and the service translates it into `ProductLookupUnavailableException` while preserving `cause`.
- **Wiring:** `main` decides which adapter to use; the service only knows the interface.
- **Lifecycle:** the simulated adapter holds no resources, so it has no `close()`. Real adapters owning connections or closeable resources must have a clear owner, usually coordinated at the composition root.

## 5. Translate Errors at the Right Boundary, Preserving Cause

The application layer should not catch adapter-specific errors directly, such as `SQLException` or HTTP client exceptions. Instead, the adapter converts technical errors into **errors defined by the port contract**; the service can further translate them into application errors when needed.

```text
SQLException / IOException / HTTP library error
                  |
                  v
       Concrete adapter
       -> CatalogAccessException(cause)
                  |
                  v
       ProductCatalog (port)
                  |
                  v
       ProductService
       -> ProductLookupUnavailableException(cause)
                  |
                  v
       API boundary: decides appropriate response and logging
```

Illustrative skeleton inside a JDBC adapter:

```java
// Illustrates handling inside an adapter; not a standalone runnable file.
try {
    // Open connection and run query using try-with-resources.
    // Map ResultSet data to Product.
} catch (java.sql.SQLException cause) {
    throw new CatalogAccessException("Catalog query failed", cause);
}
```

`CatalogAccessException` belongs to the port contract; `SQLException` is preserved in the cause chain to diagnose technical issues. `ProductService` does not depend on JDBC and can switch to another adapter without changing its error handling.

Principles when translating errors:

1. **Catch only exceptions interpretable at the current layer.** Avoid blanket `catch (Exception)` or `catch (Throwable)` blocks that collapse every failure into a single value.
2. **Preserve `cause`** when switching exception types so stack traces and diagnostic context are not lost.
3. **Do not leak sensitive details** in messages returned to users; user-facing messages can be generic while controlled internal logs record appropriate details.
4. **Do not claim success when state is unknown.** A network error does not prove a business operation failed or succeeded.
5. **Do not re-wrap endlessly at every layer.** Introduce a new error type only when the receiving layer needs additional stable semantics or a different handling policy.

Libraries may throw unchecked exceptions, checked exceptions, or return error objects. Adapters must normalize those representations to match the port contract, without blindly wrapping every `RuntimeException`.

### Checked Exceptions vs. Unchecked Exceptions

Java has two common categories:

| Category | Examples | Meaning for the API |
| --- | --- | --- |
| **Checked** | `IOException`, `CatalogAccessException extends Exception` | Callers must catch or declare `throws`; useful when a specific recovery path is expected |
| **Unchecked** | `IllegalArgumentException`, `ProductLookupUnavailableException extends RuntimeException` | No mandatory `throws` declaration; still part of semantics that must be documented |

There is no rule that "checked is always better" or "unchecked is always better." In our example, the port uses a checked exception to make access failures explicit; the service converts it to an unchecked exception so the application layer can handle it at a centralized boundary. A system may choose checked exceptions across layers or a `Result<Success, Error>` type if it wants errors surfaced directly in the return type. Whichever you choose, **do not inconsistently mix conventions across implementations of the same port**.

Changing checked exceptions in a public signature can force callers and implementations to update. That is also part of **contract versioning**.

## 6. Pure Java Testing: Enforcing Three Semantically Distinct Cases

Constructor injection lets us create a test double for `ProductCatalog` without a database, HTTP, or a DI container. Create `DependencyContractTest.java` in the same directory as the program above:

```java
import java.util.Optional;

public class DependencyContractTest {
    static final class FakeCatalog
            implements DependencyContractDemo.ProductCatalog {
        private final Optional<DependencyContractDemo.Product> result;
        private final boolean unavailable;
        int calls;
        String lastId;

        FakeCatalog(
                Optional<DependencyContractDemo.Product> result,
                boolean unavailable) {
            this.result = result;
            this.unavailable = unavailable;
        }

        @Override
        public Optional<DependencyContractDemo.Product> findById(String id)
                throws DependencyContractDemo.CatalogAccessException {
            calls++;
            lastId = id;

            if (unavailable) {
                throw new DependencyContractDemo.CatalogAccessException(
                        "Fake outage");
            }
            return result;
        }
    }

    public static void main(String[] args) {
        FakeCatalog found = new FakeCatalog(
                Optional.of(new DependencyContractDemo.Product(
                        "P-101", "Java Book")), false);
        DependencyContractDemo.ProductService service =
                new DependencyContractDemo.ProductService(found);

        String title = service.findTitle("P-101").orElse("missing");
        if (!"Java Book".equals(title)
                || found.calls != 1
                || !"P-101".equals(found.lastId)) {
            throw new AssertionError("Found case failed");
        }

        FakeCatalog missing = new FakeCatalog(Optional.empty(), false);
        if (new DependencyContractDemo.ProductService(missing)
                .findTitle("P-404").isPresent()) {
            throw new AssertionError("Missing case must be empty");
        }

        FakeCatalog down = new FakeCatalog(Optional.empty(), true);
        try {
            new DependencyContractDemo.ProductService(down)
                    .findTitle("P-101");
            throw new AssertionError("Outage must not return empty");
        } catch (DependencyContractDemo.ProductLookupUnavailableException e) {
            if (!(e.getCause()
                    instanceof DependencyContractDemo.CatalogAccessException)) {
                throw new AssertionError("Original cause was lost", e);
            }
        }

        // Invalid input is blocked before touching the dependency.
        int callsBefore = found.calls;
        try {
            service.findTitle("   ");
            throw new AssertionError("Blank ID must be rejected");
        } catch (IllegalArgumentException expected) {
            if (found.calls != callsBefore) {
                throw new AssertionError("Invalid request reached catalog");
            }
        }

        System.out.println("PASS");
    }
}
```

Compile and run:

```bash
javac DependencyContractDemo.java DependencyContractTest.java
java DependencyContractTest
```

Expected output: `PASS`.

The test above verifies four commitments:

1. When found, the service uses the dependency's data and passes the right input.
2. When not found, the service preserves the "no data" meaning.
3. When access fails, the service throws an application exception, **never pretending it was not found**, while preserving `cause`.
4. When input is invalid, the service rejects it before calling the dependency.

A **contract test** suite per adapter can additionally verify that the adapter always returns a non-null `Optional`, never equates an empty query with an access error, and translates library errors into `CatalogAccessException`. Service unit tests do not replace testing real adapters.

## 7. Error Contracts for Operations with Side Effects Must Be Stricter

The `findById` query is a **read** operation; on failure, the service can say "could not get an answer." For a **write or payment operation**, the boundary must also describe **unknown state**.

Suppose a service sends a request:

```java
PaymentDecision charge(ChargeRequest request) throws PaymentAccessException;
```

There are at least three distinct states:

- **`APPROVED`:** the payment gateway confirmed the transaction succeeded.
- **`DECLINED`:** the payment gateway explicitly returned a rejection per business rules.
- **Lost connection or timeout:** the caller **may not know** whether the gateway already recorded the transaction as successful.

A timeout after sending the request **must not be automatically classified as `DECLINED`**. Nor can every write request be arbitrarily retried; retries can trigger duplicate side effects. The contract must specify request IDs, **idempotency** mechanisms (if supported), reconciliation queries, or an "undetermined" state so callers can handle it safely.

Example business state model using an enum:

```java
enum PaymentStatus {
    APPROVED,
    DECLINED,
    PENDING_RECONCILIATION
}
```

This enum illustrates **business vocabulary** only; real transactions typically need accompanying data such as transaction IDs, decline codes, or idempotency keys. You must also specify which cases return `PENDING_RECONCILIATION`, which throw exceptions, and who is responsible for reconciliation.

Do not create a single "error catch-all bucket" for every situation. The difference between **explicitly declined** and **uncertain whether processed** can determine whether the application causes duplicate writes.

## 8. Immutability, `null`, and Keeping Contracts Stable

### 8.1. Limit Sharing Mutable Data Across Boundaries

A dependency returning `List<Order>` could allow callers to directly mutate the adapter's internal list if it returns an alias. For snapshot data, consider returning an unmodifiable copy:

```java
// Java 10+
java.util.List<String> snapshot =
        java.util.List.copyOf(internalNames);
```

`List.copyOf` creates a list that cannot be added to or removed from via its API, but it is a **shallow copy**: if elements are mutable, element state can still be altered through another reference. Determine whether returned data is a snapshot, a "live" view, or a domain object with managed identity and state.

### 8.2. Never Return `null` When the Contract Promises `Optional`

If an adapter returns `null` for `Optional<Product>`, the service will fail when calling `map`. That is a **contract violation**, not the meaning "not found." It can be caught early via adapter tests or postcondition checks:

```java
java.util.Optional<Product> result = java.util.Objects.requireNonNull(
        catalog.findById(id),
        "ProductCatalog returned null instead of Optional");
```

*This snippet assumes `Product`, `ProductCatalog`, and `CatalogAccessException` are defined in scope; if placed inside a method, checked exceptions must be handled per the contract.*

Establish a consistent `null` convention: never return `null` when a contract uses `Optional`, and never turn an invalid object into an "empty result" just to avoid throwing an exception.

### 8.3. Distinguish Time, Currency, and Identifiers

In dependency contracts, names like `amount`, `time`, and `id` may not be enough to protect callers. For example:

- `Instant` represents a point on the timeline; `LocalDate` represents a calendar date without a time zone.
- `long amountMinorUnits` and `BigDecimal amountMajorUnits` are different conventions that must be documented.
- Internal identifiers may differ from external provider identifiers; adapters must translate them in a controlled manner.

The goal is to **encode important constraints into data types or explicit contracts**, minimizing implicit assumptions and avoiding shifting interpretation burdens onto each consumer.

## 9. Exceptions, Cancellation, and Lifecycle Management

### 9.1. Do Not Swallow Interruption Signals

If an adapter calls an API that throws `InterruptedException`, do not turn it into "not found" or silently continue. When an API must translate `InterruptedException` into its own exception and cannot propagate the checked exception directly, it generally must restore the interrupt flag:

```java
try {
    // Operation that may be interrupted.
} catch (InterruptedException cause) {
    Thread.currentThread().interrupt();
    throw new CatalogAccessException("Catalog request interrupted", cause);
}
```

*This snippet illustrates code inside a method declaring `throws CatalogAccessException`; the main example does not use threads or async tasks.* With `CancellationException` or asynchronous systems, examine how the framework represents cancellation so intentional cancellation is not mistaken for a retryable access failure.

### 9.2. Whoever Creates and Owns Resources Must Have a Clear Close Point

Constructor injection passes a reference into the service, yet **does not implicitly transfer resource ownership**. If a JDBC adapter holds a `DataSource`, HTTP client, or `AutoCloseable` resource, the component that creates/wires it must manage its lifecycle accordingly.

```mermaid
flowchart TB
    Root["Composition root"]
    Adapter["DbProductCatalog<br/>adapter"]
    Service["ProductService"]
    Port["ProductCatalog<br/>contract"]
    Resource["Client/connection pool<br/>resource"]
    Root -->|"creates, configures, manages lifecycle"| Adapter
    Root -->|"creates and injects"| Service
    Service -->|"only uses"| Port
    Adapter -.->|"implements"| Port
    Adapter -->|"uses resource"| Resource
    Root -->|"arranges timely closing"| Resource
```

If a resource is created solely for a single query, the adapter can open and close it inside the method with `try-with-resources`. If it is a shared pool, the pool's owner closes it only after consumers have stopped running. **Scope** determines the valid usage window; **ownership** determines who is responsible for closing. These rules matter even before introducing a DI container.

Exceptions do not waive resource-closing rules. `try-with-resources` closes resources upon exiting the block and supports *suppressed exceptions* if both primary work and closing fail. Do not catch and ignore closing errors simply to make a method look "successful."

## 10. Designing Contracts That Evolve Without Locking Down Implementations

Once an API has multiple implementations, each change can simultaneously affect consumers, test doubles, and real adapters:

| Change | Impact to check |
| --- | --- |
| Changing `ProductCatalog.findById` from `Optional<Product>` to `Product` | Callers must determine how "not found" is represented |
| Adding a checked exception to the signature | Callers/implementations may need edits to handle or declare it |
| Changing `Optional.empty()` to include timeouts | Dangerous semantic change, even though the signature stays identical |
| Adding a required field to an input type | Creation sites must be updated; check data compatibility |
| Replacing domain types with HTTP/JDBC DTOs | Consumers become coupled to new infrastructure |
| Changing a shared adapter scope to per-request instantiation | Check shared state, creation cost, and closing timing |
| Retrying automatically inside an adapter | Check idempotency, deadlines, and error semantics |

A change in **meaning** can break a contract even when Java still compiles. For example, if an adapter suddenly returns `Optional.empty()` on connection loss, the screen will falsely display "not found"; this is a design bug even though types match completely.

To reduce risk:

1. Write brief Javadocs for inputs, outputs, exceptions, and resource ownership where non-obvious or easily misunderstood.
2. Run the same **contract test** suite against equivalent adapters; add tests for boundary data, infrastructure errors, and `null` guarantees.
3. Keep port types and errors stable around consumer needs; translate library specifics inside adapters.
4. Re-check side effects, retries, idempotency, and closing timing whenever switching implementations or scopes.
5. Keep configuration decisions in the **composition root**, where fakes are chosen for tests, real adapters for production, and lifecycles are managed appropriately.

## 11. Practice Exercises

**Exercise 1 — Classify Execution Paths.** A `CustomerRepository.findByEmail` returns `null` when not found, returns a `Customer` when present, and also returns `null` if the connection drops. Explain why this contract is ambiguous. **Hint:** switch to `Optional<Customer>` for presence/absence and use an exception with clear semantics for access failures.

**Exercise 2 — Design Business Outcomes.** A `CouponService.apply` has outcomes: successfully applied, code expired, code does not exist, and coupon verification server unavailable. Should a single boolean be used? **Hint:** create a result type for expected business states (such as `APPLIED`, `EXPIRED`, `NOT_FOUND`) and express service outages through a separate error path.

**Exercise 3 — Swap Adapters.** Keep `ProductService` from the example unchanged. Create `AlwaysMissingCatalog` implementing `ProductCatalog` that always returns `Optional.empty()`. Pass it via the constructor; explain why `ProductService` needs no changes. Next, create `InvalidCatalog` returning `null` and identify which commitment is violated.

**Exercise 4 — Preserve Cause.** Modify the test so `FakeCatalog` throws a `CatalogAccessException` with an `IOException` as its `cause`. Verify `ProductLookupUnavailableException.getCause()` preserves the port exception and root cause. **Hint:** do not rely on message strings as the sole way to distinguish failure types.

**Exercise 5 — Timeout After a Write Operation.** A booking operation sends a request successfully yet loses connection before receiving confirmation. Describe why this cannot be treated as "booking definitely failed," and propose the role of a request ID and a lookup/reconciliation mechanism.

## 12. Key Takeaways

**A dependency contract is a set of commitments about data and behavior**, not just an interface with matching signatures. Data types should express input/output meaning; expected outcomes must be separated from infrastructure failures; exceptions crossing boundaries need stable semantics and sufficient cause information for diagnostics.

Constructor injection lets the business layer **use** contracts without **creating, selecting, and wiring** adapters itself. The composition root controls implementations, scopes, and lifecycles; pure Java test doubles verify those same commitments. When boundaries are clear, adopting a DI container later mainly changes the wiring mechanism rather than forcing changes to data semantics, errors, and exceptions across the program.
