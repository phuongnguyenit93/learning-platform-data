# Managing Exceptions Across Boundaries Without Leaking Internal Technologies

This lesson belongs to module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, in the **Java and Spring** chapter. The module teaches how to design loosely coupled components to reduce cascading impact when implementations change while keeping collaboration contracts clear. Learners identify tight coupling and apply encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson focuses on translating technical exceptions into meaningful errors at module, API, and integration boundaries so callers understand the error contract without needing to know internal databases, frameworks, or providers.

## 1. The Problem When Internal Exceptions Leak Across Boundaries

In Java, many libraries express errors using their own exception types. JDBC has `SQLException`; Spring JDBC has `DataAccessException`; HTTP clients have `WebClientResponseException`; message brokers or drivers may provide other specific exceptions.

If these exceptions pass straight through application services to controllers or other modules, callers become coupled to the implementation technology. For example:

```java
public Customer findCustomer(String id) throws SQLException {
    // query database
}
```

The public API above forces callers to know that finding a customer uses SQL. If later you switch to a document database or a remote service, the signature and error-handling logic may have to change along with it. A business module also should not need to import `WebClientResponseException` just to know that a payment partner is temporarily unavailable.

Exceptions are part of the collaboration contract. A contract includes not only successful results, but also the errors callers may encounter, their meanings, and appropriate actions. When technical exceptions leak across boundaries, implementation details become an unintended part of the contract.

## 2. Principle: Translate Errors at the Boundary That Owns the Technology

An adapter understands the library or infrastructure it uses. Therefore, the adapter is the right place to translate technical exceptions into errors meaningful to the port or application layer.

```mermaid
flowchart TD
    A[Database / HTTP SDK / Broker] --> B[Infrastructure adapter]
    B -->|Translate vendor exception| C[Application port contract]
    C --> D[Use case / domain policy]
    D --> E[Transport adapter]
    E -->|Map to stable API error| F[HTTP response]
```

Examples:

- `SQLTransientConnectionException` can be translated into `CustomerStoreUnavailableException`.
- An HTTP timeout from a payment provider can be translated into `PaymentProviderUnavailableException`.
- A specific unique constraint error can be translated into a business error `EmailAlreadyRegisteredException`, if the adapter identifies the exact constraint and the contract requires it.
- `CustomerNotFoundException` can be translated into HTTP 404 at the web adapter.

Error translation should flow from details toward stable meaning. Domain and application layers do not need to import exceptions from Spring, JDBC drivers, or provider SDKs. The web adapter can depend on Spring MVC to map application errors to HTTP responses; framework dependencies stay at that boundary.

You do not need to wrap every exception into a new exception. Translate only when crossing a boundary where the caller needs stable semantics different from the underlying technical error.

## 3. Distinguishing Error Categories

A system typically has multiple error groups, each with a different owner and handling approach:

| Error group | Example | Where defined or translated | What should the caller understand? |
| --- | --- | --- | --- |
| Business/domain error | Order already paid; state forbids cancellation | Domain model | Action is invalid under business rules |
| Use case/application error | Customer not found; invalid request | Application layer | Use case cannot complete per contract |
| Port/infrastructure error | Data store unavailable; partner timeout | Application port contract; adapter translates technical errors | Dependency is unresponsive, possibly temporarily or permanently |
| Protocol/transport error | HTTP 404, 409, 503; rejected message | Web or messaging adapter | How the error is represented on the external protocol |
| Unexpected programming error | Null dereference; broken invariant | Global error-handling boundary and telemetry | Internal error requiring investigation |

Do not lump all errors into a single generic `ApplicationException` without semantics. Callers need to distinguish errors fixable by changing input, business state conflicts, transient dependency failures, and unexpected bugs.

## 4. Defining a Stable Error Contract

An error contract should describe the meaning callers need to handle, not vendor class names or error codes. For example, an application port can publish:

```java
public interface CustomerStore {
    Optional<Customer> findById(CustomerId id);
    void save(Customer customer);
}
```

The port can further specify semantics:

- `findById` returns `Optional.empty()` when no record exists.
- Communication or storage failures that prevent completion are represented by `CustomerStoreUnavailableException`.
- Violations of a business rule such as an email already in use are represented by a business-meaningful exception if the port/use case owns that decision.
- Do not let JDBC, Spring DAO, or driver exceptions cross the port signature.

Example of technology-neutral exceptions:

The exceptions below are separate classes in the application contract package.

```java
public final class CustomerStoreUnavailableException extends RuntimeException {
    public CustomerStoreUnavailableException(Throwable cause) {
        super("Customer store is unavailable", cause);
    }
}

public final class CustomerStoreFailureException extends RuntimeException {
    public CustomerStoreFailureException(Throwable cause) {
        super("Customer store operation failed", cause);
    }
}
```

These exceptions are defined in the application port or application contract package. They do not import Spring or JDBC. The cause is preserved for internal logging and diagnosis, but must not be automatically exposed in user responses.

## 5. Translating Spring/JDBC Exceptions in a Repository Adapter

Example of an adapter using `JdbcTemplate`. The adapter understands `DataAccessException`, while the application layer sees only neutral port errors such as `CustomerStoreUnavailableException` or `CustomerStoreFailureException`:

```java
import java.util.List;
import java.util.Optional;
import org.springframework.dao.DataAccessException;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.jdbc.core.JdbcTemplate;

public final class JdbcCustomerStore implements CustomerStore {
    private final JdbcTemplate jdbc;

    public JdbcCustomerStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public Optional<Customer> findById(CustomerId id) {
        try {
            List<Customer> rows = jdbc.query(
                "select id, email from customers where id = ?",
                (rs, rowNum) -> new Customer(
                    new CustomerId(rs.getString("id")),
                    rs.getString("email")
                ),
                id.value()
            );
            return rows.stream().findFirst();
        } catch (DataAccessResourceFailureException ex) {
            throw new CustomerStoreUnavailableException(ex);
        } catch (DataAccessException ex) {
            throw new CustomerStoreFailureException(ex);
        }
    }

    @Override
    public void save(Customer customer) {
        try {
            jdbc.update(
                "insert into customers (id, email) values (?, ?)",
                customer.id().value(),
                customer.email()
            );
        } catch (DataAccessResourceFailureException ex) {
            throw new CustomerStoreUnavailableException(ex);
        } catch (DataAccessException ex) {
            throw new CustomerStoreFailureException(ex);
        }
    }
}
```

This is a simplified example; types `Customer`, `CustomerId`, and mappings are assumed to exist in the domain. `JdbcCustomerStore` catches exceptions only where it knows they are data access errors. The application service does not need to know what `DataAccessException` is.

In production code, errors should be classified more specifically if callers take different actions. Do not translate every `DataAccessException` into "unavailable" when some cases are constraint violations, invalid data, or programming errors. Rely on SQL state, constraint names, or information normalized by the driver/framework, and map only cases supported by the contract.

## 6. Do Not Turn Every Database Error into a Business Error

A unique constraint may reflect a business rule, but not every `DataIntegrityViolationException` shares the same meaning. An error may stem from a duplicate email, an invalid foreign key, a missing required column, or an incompatible migration/schema.

If the adapter translates every integrity error into `EmailAlreadyRegisteredException`, the caller could wrongly return HTTP 409 when the real cause is a broken schema. A better approach:

1. Identify the specific database constraint or error code.
2. Translate only confirmed cases into stable business errors.
3. Keep remaining integrity errors in the storage failure or internal error category as appropriate.
4. Preserve the original cause for investigation without exposing SQL messages externally.

Pseudocode example:

```java
try {
    jdbc.update(sql, email);
} catch (DuplicateKeyException ex) {
    if (constraintIs(ex, "uk_customer_email")) {
        throw new EmailAlreadyRegisteredException(email);
    }
    throw new CustomerStoreFailureException(ex);
} catch (DataAccessException ex) {
    throw new CustomerStoreFailureException(ex);
}
```

`constraintIs` here represents database/driver-specific adapter logic. It must be tested against the real database type. Do not rely on matching error message strings when the driver provides more stable metadata.

## 7. Keeping the Domain Independent of Spring

The domain model should express business rules using domain types and exceptions. Do not import `org.springframework.*`, `jakarta.persistence.*`, or HTTP exceptions into entities/domain services just to report a rule violation.

The example below illustrates two separate classes in the domain package:

```java
public final class OrderAlreadyPaidException extends RuntimeException {
    public OrderAlreadyPaidException(OrderId orderId) {
        super("Order " + orderId.value() + " cannot be cancelled after payment");
    }
}

public final class Order {
    public void cancel() {
        if (status == OrderStatus.PAID) {
            throw new OrderAlreadyPaidException(id);
        }
        status = OrderStatus.CANCELLED;
    }
}
```

The domain exception speaks about the rule: a paid order cannot be cancelled via this operation. It does not say that HTTP returns 409, SQL update failed, or Spring transaction rolls back. Those decisions belong to adapters or the application transaction boundary.

Do not put HTTP status codes in domain exceptions. If the domain must import `HttpStatus.CONFLICT`, the domain already depends on the transport protocol and becomes hard to reuse in batch jobs, CLIs, or message consumers.

## 8. Translating HTTP Client Errors into Port Errors

Suppose the application layer calls a `PaymentGateway` port. The adapter uses `WebClient` to call the provider. The application only needs to understand situations such as payment declined, provider unavailable, or invalid request.

```java
public interface PaymentGateway {
    PaymentResult charge(ChargeRequest request);
}
```

Application errors may include:

```java
public final class PaymentDeclinedException extends RuntimeException {
    public PaymentDeclinedException(Throwable cause) {
        super("Payment was declined", cause);
    }
}

public final class PaymentProviderUnavailableException extends RuntimeException {
    public PaymentProviderUnavailableException(Throwable cause) {
        super("Payment provider is unavailable", cause);
    }
}

public final class PaymentProviderRejectedException extends RuntimeException {
    public PaymentProviderRejectedException(Throwable cause) {
        super("Payment provider rejected the request", cause);
    }
}
```

Each exception is a separate class. `PaymentDeclinedException` keeps the cause internally to support reconciliation and diagnosis, even though the API response exposes only a safe error code.

The adapter translates specific HTTP errors according to provider semantics:

```java
public final class HttpPaymentGateway implements PaymentGateway {
    private final WebClient client;

    public HttpPaymentGateway(WebClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(ChargeRequest request) {
        try {
            return client.post()
                .uri("/payments")
                .bodyValue(request)
                .retrieve()
                .bodyToMono(PaymentResult.class)
                .block();
        } catch (WebClientResponseException ex) {
            if (isProviderDecline(ex)) {
                throw new PaymentDeclinedException(ex);
            }
            if (isTransientProviderFailure(ex)) {
                throw new PaymentProviderUnavailableException(ex);
            }
            throw new PaymentProviderRejectedException(ex);
        } catch (WebClientRequestException ex) {
            throw new PaymentProviderUnavailableException(ex);
        }
    }
}
```

`isProviderDecline` and `isTransientProviderFailure` represent mapping based on the provider's specific contract; do not infer that every HTTP 4xx is payment declined or every HTTP 5xx is retryable. If the response body contains stable provider error codes, the adapter can use those codes for classification.

`PaymentProviderRejectedException` must be mapped by the web or application boundary according to published API semantics, typically as an appropriate upstream/integration error; do not treat it as a user input error by default.

In the example, `block()` only illustrates a synchronous adapter. If the application uses reactive WebFlux, keep reactive return types across corresponding boundaries and translate errors within the reactive pipeline; avoid blocking on event-loop threads.

## 9. Exception Translation Does Not Mean Hiding the Cause

When translating exceptions, preserve the original cause:

```java
throw new PaymentProviderUnavailableException(webClientException);
```

The cause aids logging and stack trace investigation. However, do not return `ex.getMessage()`, `ex.getCause()`, or stack traces to clients. That information can contain SQL, table names, hostnames, internal URLs, tokens, payloads, or infrastructure details.

Distinguish three activities:

- **Translation:** converting a technical error type into an error type meaningful to the caller.
- **Wrapping:** preserving the original exception as cause when adding context.
- **Logging:** recording the error where sufficient context and log access rights exist.

A wrapped exception can still contain sensitive data in its cause. Preserving the cause internally never permits serializing the entire exception into an API response or logging payloads uncontrollably.

Do not catch an exception and rethrow the exact same exception type just to "rename" it without adding semantics. If no translation or additional context is needed, letting the exception propagate may be clearer.

## 10. Classifying Errors by Recoverability

Callers often need to know whether an error can be resolved by changing input, changing state, retrying, or requiring investigation. A classification table can help:

| Error category | Example | Common action |
| --- | --- | --- |
| Validation/invalid input | Missing required field, negative quantity | Return input error; do not retry |
| Business conflict | Order already paid, email already exists | Return conflict or guide alternative action |
| Not found | No order for given ID | Return not found; do not retry by default |
| Authentication/authorization | Expired token, lacking permission | Require authentication or deny access |
| Transient dependency failure | Timeout, connection reset, rate limit | Bounded retry if the operation is safe |
| Permanent dependency failure | Provider rejects configuration or account | Report integration error; do not retry endlessly |
| Unexpected internal failure | Bug, broken invariant | Return generic error, log, and investigate |

Classify based on meaning and recoverability, not solely on the raw exception class. An HTTP 503 may be retryable, whereas an HTTP 409 from a provider may be a non-retryable business conflict. Map according to each dependency's contract.

## 11. Mapping Application Exceptions to HTTP with Spring

The web adapter is responsible for converting application errors into statuses and responses per the HTTP contract. With Spring 6, `@RestControllerAdvice` and `ProblemDetail` help centralize mapping.

```java
import java.net.URI;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public final class ApiExceptionHandler {

    @ExceptionHandler(CustomerNotFoundException.class)
    public ResponseEntity<ProblemDetail> customerNotFound(
        CustomerNotFoundException ex,
        HttpServletRequest request
    ) {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        problem.setType(URI.create("https://api.example.com/problems/customer-not-found"));
        problem.setTitle("Customer not found");
        problem.setDetail("The requested customer does not exist.");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "CUSTOMER_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }

    @ExceptionHandler(OrderAlreadyPaidException.class)
    public ResponseEntity<ProblemDetail> orderAlreadyPaid(
        OrderAlreadyPaidException ex,
        HttpServletRequest request
    ) {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.CONFLICT);
        problem.setType(URI.create("https://api.example.com/problems/order-already-paid"));
        problem.setTitle("Order cannot be cancelled");
        problem.setDetail("The order has already been paid and cannot be cancelled via this operation.");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "ORDER_ALREADY_PAID");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }

    @ExceptionHandler(PaymentProviderUnavailableException.class)
    public ResponseEntity<ProblemDetail> paymentUnavailable(
        PaymentProviderUnavailableException ex,
        HttpServletRequest request
    ) {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.SERVICE_UNAVAILABLE);
        problem.setType(URI.create("https://api.example.com/problems/payment-unavailable"));
        problem.setTitle("Payment service temporarily unavailable");
        problem.setDetail("Please try again later per system guidance.");
        problem.setInstance(URI.create(request.getRequestURI()));
        problem.setProperty("code", "PAYMENT_PROVIDER_UNAVAILABLE");
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE).body(problem);
    }
}
```

The `api.example.com` URLs are placeholders for actual API error documentation URIs. Public responses contain stable error codes, safe titles, and safe details; they do not contain Spring class names, stack traces, SQL, or provider messages.

Do not map every `RuntimeException` to HTTP 400. That can cause programming bugs to be mistaken for input errors and hide internal defects. Only map exceptions defined in the contract; unexpected errors need a catch-all handler returning 500 with safe content.

## 12. Standardizing Validation Errors and Unexpected Errors

Validation errors at the HTTP boundary can be translated into 400 or 422 responses per the API contract. For example, Spring MVC throws `MethodArgumentNotValidException` when a request body fails bean validation. The response should state safe field names and rules, not stack traces.

For unexpected errors:

1. Log the full exception on the server with a trace/correlation ID.
2. Return status 500 and a generic message.
3. Do not include exception classes, causes, SQL, file paths, or configuration details in the response.
4. Provide a reference code so operations can locate the corresponding logs.

A catch-all handler might look like this:

```java
@ExceptionHandler(Exception.class)
public ResponseEntity<ProblemDetail> unexpected(
    Exception ex,
    HttpServletRequest request
) {
    String reference = java.util.UUID.randomUUID().toString();
    log.error("Unhandled API error reference={}", reference, ex);

    ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);
    problem.setTitle("An internal error occurred");
    problem.setDetail("The request could not be processed. Please contact support if the error persists.");
    problem.setInstance(URI.create(request.getRequestURI()));
    problem.setProperty("code", "INTERNAL_ERROR");
    problem.setProperty("reference", reference);
    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR).body(problem);
}
```

This code assumes `log` is a logger declared in the class. In a real system, the reference should be tied to the trace context for cross-service lookup; avoid generating a separate new ID at each layer without keeping correlation.

## 13. Keeping Exception Mapping Out of the Domain and Use Cases

Do not place `@ExceptionHandler` or `ResponseStatusException` in domain services. The domain should not decide HTTP statuses because the same use case can be invoked from a REST API, message consumer, scheduled job, or CLI.

For example, `CustomerNotFoundException` can be:

- Mapped by the web adapter to HTTP 404.
- Mapped by a GraphQL adapter to a GraphQL error with code `CUSTOMER_NOT_FOUND`.
- Classified by a message handler as a non-retryable error if a command references a nonexistent customer.
- Displayed by a CLI with a friendly message and an appropriate exit code.

A stable business exception allows each adapter to represent the error in its own protocol without changing the use case. This is how transport boundaries stay independent of application logic.

## 14. Transactions and Rollback Rules in Spring

Exceptions affect transactions. With Spring declarative transactions, a transaction rolls back by default when a transactional method exits via a `RuntimeException` or `Error`; checked exceptions do not automatically trigger rollback under default rules.

Example:

```java
@Transactional
public void transfer(AccountId from, AccountId to, Money amount) {
    debit(from, amount);
    credit(to, amount);
}
```

If `debit` or `credit` throws an unchecked exception and the exception exits the transaction boundary, the transaction rolls back under the default configuration. If a use case throws a checked exception where business rules require rollback, declare it explicitly:

```java
@Transactional(rollbackFor = TransferRejectedException.class)
public void transfer(AccountId from, AccountId to, Money amount)
    throws TransferRejectedException {
    debit(from, amount);
    credit(to, amount);
}
```

Examine the semantics of each error. A validation error occurring before writing data may not need a rollback; an error between two updates needs a rollback to preserve invariants. Do not choose checked vs. unchecked just to work around transaction rules.

If an exception is caught inside a transactional method and only logged before returning normally, the transaction interceptor may view the method as having completed successfully and commit. If partial writes already occurred, this can be a serious bug. Catch only when there is a recovery path or when explicitly marking rollback-only per the transaction contract.

## 15. Do Not Let Technical Exceptions Mechanically Dictate HTTP Retries

An adapter may translate multiple technical errors into an application failure category, yet still need to preserve enough semantics for callers to choose an action. For example, `PaymentProviderUnavailableException` may cover timeouts or transient provider failures. However, retrying also depends on:

- Whether the operation is idempotent.
- Whether the provider already received the request when the timeout occurred.
- How much deadline/budget remains.
- Whether the provider requested `Retry-After`.
- Whether retry limits are exceeded or a circuit breaker is open.

Do not use `catch (Exception) { retry(); }`. Validation, authorization, business conflict errors, or internal bugs do not become valid upon retry.

If external callers need to know whether retrying is possible, the API can publish an error code and safe guidance, such as `PAYMENT_PROVIDER_UNAVAILABLE`. Do not encourage clients to retry payments without an idempotency key or a way to query the transaction outcome.

## 16. Exceptions Across Message Boundaries and Asynchronous Tasks

In message consumers, exceptions can determine whether a message is acknowledged, retried, or sent to a dead-letter queue. Do not send raw framework exception classes to the broker or force producers to understand consumer exceptions.

Common classifications include:

- **Transient errors:** database unavailable, short timeouts, rate limits; retry with limits and backoff.
- **Data/contract errors:** payload fails schema or misses required fields; do not retry infinitely, send to dead-letter, and investigate the producer.
- **Business errors:** state forbids execution; record the failure per semantics and do not retry by default.
- **Unexpected errors:** log, apply a cautious retry policy or dead-letter depending on recoverability and side-effect risk.

Exception translation should occur inside the consumer adapter so application logic receives stable error types. When retries are needed, the message contract can track attempt count, next attempt, or broker metadata; do not serialize stack traces or Java exception objects into payloads.

## 17. Exceptions in CompletableFuture and Reactive Pipelines

When running asynchronously, exceptions may be wrapped in `CompletionException` or `ExecutionException`. The boundary must unwrap the relevant cause to classify it, without arbitrarily discarding wrappers if they carry useful context.

Example with `CompletableFuture`:

```java
try {
    return future.join();
} catch (CompletionException ex) {
    Throwable cause = ex.getCause();
    if (cause instanceof PaymentProviderUnavailableException unavailable) {
        throw unavailable;
    }
    throw new PaymentProcessingException(cause != null ? cause : ex);
}
```

With reactive pipelines, use operators such as `onErrorMap` at the adapter to translate technical errors into port errors. Use `onErrorResume` only when a fallback is genuinely permitted by the contract; replacing all errors with a default value can mask failures and produce wrong business results.

If `InterruptedException` is caught, restore the interrupt flag via `Thread.currentThread().interrupt()` before translating or ending processing, unless a specific API defines another cancellation mechanism. Never swallow an interrupt signal because it may represent a shutdown or work-cancellation request.

## 18. Logging Exceptions in the Right Place and at the Right Level

An exception may traverse multiple layers. If every layer logs a stack trace and rethrows, a single error produces duplicate logs and complicates investigation.

A helpful rule:

- Adapters log when technical context unavailable to upper layers is needed, such as endpoint/provider or sanitized query identifiers.
- The application boundary records use case outcomes and required business context.
- The API boundary logs unexpected errors or request details needed for tracing.
- Do not log the same stack trace at every layer merely to mark that the exception was caught.

Logs should include correlation/trace ID, use case name, dependency type, error code, and outcome. Avoid logging passwords, tokens, session IDs, payment data, or payloads containing unnecessary personal data. When logging exception causes, check that messages from external libraries cannot contain sensitive data.

Log levels should also reflect severity: routine validation errors may be info/warn; transient dependency issues may be warn and counted via metrics; unexpected errors are typically error. Do not use log levels as a substitute for business classification.

## 19. Protecting Internal Information in Error Responses

Public error responses should be designed separately from internal exceptions. Avoid returning:

- Stack traces or package/class names.
- SQL statements, table names, internal constraints, or database hosts.
- Internal URLs, hostnames, IPs, ports, or network configuration.
- Provider request/response bodies if they contain tokens or customer data.
- Secrets, credentials, authorization headers, or connection strings.
- Information that allows enumerating another user's resources.

Responses can provide:

- A stable error code.
- Safe title and detail sufficient for the user to understand the next step.
- An appropriate HTTP status.
- An instance/request reference to aid investigation.
- A sanitized list of field validation errors, if the contract allows.

Do not reveal "not found" for a resource the caller is unauthorized to view if security policy requires hiding existence. Mapping 403 vs. 404 must stay consistent with the authorization policy.

## 20. When to Use Exceptions vs. Result Types

Not every unsuccessful outcome requires an exception. Some failures are frequent business branches and can be represented with explicit result types.

| Situation | Potentially suitable representation |
| --- | --- |
| Record not found in an optional query | `Optional<T>` or a `NotFound` result |
| Input validation expected to produce multiple errors | Validation result containing a list of errors |
| Routine business decision such as insufficient limit | Result/union type if callers handle it as a normal branch |
| Database connection loss | Exception representing dependency failure |
| Programming bug or broken invariant | Unexpected exception requiring investigation |

Result types let the compiler compel callers to handle published branches. Exceptions fit errors that disrupt normal flow or where APIs/frameworks already have clear exception semantics. Both can coexist; what matters is a consistent contract and not using exceptions to disguise routine business outcomes.

## 21. Testing Exception Translation at Each Boundary

Each layer should be tested with its own question:

| Layer | What to prove | Suitable test |
| --- | --- | --- |
| Domain | Business rules throw the right domain errors | Domain unit tests |
| Application | Use case distinguishes not found, conflict, and dependency failure | Unit tests with fake ports |
| Infrastructure adapter | JDBC/HTTP exceptions are translated into port errors with right semantics | Adapter tests with fake driver/server or integration tests |
| Web adapter | Application errors map to stable statuses and bodies | `@WebMvcTest`/MockMvc |
| Transaction boundary | Appropriate exceptions trigger rollback or commit as intended | Integration tests with a test database |
| Message adapter | Retry, ack, and dead-letter match error categories | Broker integration tests |

Adapter tests do not just check the new exception class thrown. They must verify that the cause is preserved when needed, errors are not misclassified, and no technology exceptions leak past the port.

## 22. Example Testing Web Mapping with MockMvc

The example below verifies that an application error is converted into HTTP 404 and the response does not contain internal exception names:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.mockito.BDDMockito.given;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(CustomerController.class)
@Import(ApiExceptionHandler.class)
class CustomerControllerErrorTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    CustomerQueries queries;

    @Test
    void missingCustomerUsesStableProblemContract() throws Exception {
        given(queries.getById("c-404"))
            .willThrow(new CustomerNotFoundException("c-404"));

        mvc.perform(get("/customers/c-404"))
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.code").value("CUSTOMER_NOT_FOUND"))
            .andExpect(jsonPath("$.detail").value(
                "The requested customer does not exist."
            ))
            .andExpect(jsonPath("$.trace").doesNotExist());
    }
}
```

The test snippet assumes the controller, query port, and test dependencies are configured. Depending on the Spring Boot version, the mock annotation may be `@MockBean` or its corresponding replacement API. The goal of testing is the observable HTTP contract, not locking tests to how the controller makes internal calls.

## 23. Common Anti-Patterns

**Letting vendor exceptions cross ports:** application services end up importing Spring DAO, JDBC, or HTTP clients. Translate errors at the adapter that owns the technology.

**Returning `ex.getMessage()` to clients:** messages may contain SQL, internal URLs, or sensitive data. Use designed error codes and details.

**Catching `Exception` in every method:** errors are swallowed or misclassified, leaving callers unable to tell whether to retry or fix input. Catch the right types at appropriate boundaries.

**Turning every error into 500:** validation and business conflicts are masked as internal errors, making it hard for clients to handle them. Publish mappings for expected errors.

**Turning every error into 400:** bugs or dependency failures are blamed on user input. Reserve 4xx for errors the caller can be held responsible for handling.

**Turning every constraint violation into a single business error:** a constraint may reflect a schema bug or other invalid data. Classify by specific constraint.

**Losing the cause when wrapping exceptions:** investigation loses the original stack trace. Preserve the cause internally when translating errors.

**Logging the same exception at every layer:** produces duplicate logs and obscures the root cause. Pick a place with sufficient context to record it.

**Using `@ResponseStatus` in the domain:** the domain becomes coupled to HTTP. Let the web adapter map application exceptions.

**Catching and returning success inside a transaction:** the transaction may commit a partial state. Define rollback semantics and do not swallow unrecoverable errors.

## 24. Process for Designing Exception Boundaries

When an exception needs to cross a module or protocol boundary, you can follow these steps:

1. **Identify the caller:** who will handle the error—domain, use case, controller, consumer, or external client?
2. **Classify semantics:** input error, business conflict, not found, dependency unavailable, permanent failure, or unexpected bug.
3. **Define the contract:** choose stable, vendor-independent exception/result types and error codes.
4. **Translate at the adapter:** catch technical exceptions where they are understood and map them to the port contract.
5. **Preserve the cause internally:** retain diagnostic information without exposing causes publicly.
6. **Map at the transport boundary:** convert application errors into appropriate HTTP/message/CLI responses.
7. **Specify retry and transaction rules:** determine which errors are retryable, whether operations are idempotent, and whether transactions roll back.
8. **Protect data:** sanitize error details and logs; never leak secrets or infrastructure.
9. **Test each boundary:** verify exceptions do not leak across ports and responses maintain their contract.
10. **Monitor operations:** track metrics by error code, dependency, retries, and trace references.

When changing implementations, rerun contract tests to ensure the new adapter still translates errors with the old semantics. If the error contract needs to change, manage it as a versioned API change or with appropriate migration.

## 25. Self-Assessment Checklist

Before finalizing an exception boundary, verify:

- [ ] Domain and application layers do not depend on framework or vendor exceptions.
- [ ] Ports explicitly declare errors meaningful to callers.
- [ ] Adapters translate technical errors where the technology is owned.
- [ ] Not found, business conflict, transient failure, and unexpected errors are distinguished.
- [ ] Not all database errors are mapped to a single generic business error.
- [ ] Original causes are preserved internally when needed for diagnostics.
- [ ] HTTP statuses and error codes are defined in the web adapter.
- [ ] Responses do not contain stack traces, SQL, hostnames, secrets, or unsanitized messages.
- [ ] Transactions roll back appropriately for each exception type and transaction boundary.
- [ ] Retries apply only to transient errors and operations safe to repeat.
- [ ] Message consumers distinguish retryable, permanent, and poison-message errors.
- [ ] Async/reactive wrappers are handled without swallowing errors or interrupts.
- [ ] Logs include correlation/trace IDs and are not duplicated across every layer.
- [ ] Appropriate unit, adapter, web, transaction, and messaging tests exist.
- [ ] Replacement implementations adhere to the same exception contract.

## 26. Conclusion

Exceptions are part of the contract between components. To reduce coupling, translate technical exceptions into meaningful errors at the adapter owning the technology, keeping domain and application layers independent of Spring, JDBC drivers, or SDKs. At HTTP and messaging boundaries, map application errors into statuses, error codes, and retry behaviors per the public contract.

Preserve causes for internal diagnostics without letting stack traces, SQL, or infrastructure details leak into responses. Distinguish business errors, dependency failures, and unexpected errors; establish transaction rollback, retry, and logging in the right places. When error boundaries are clearly designed and tested, implementations can change while callers continue relying on a stable error contract.
