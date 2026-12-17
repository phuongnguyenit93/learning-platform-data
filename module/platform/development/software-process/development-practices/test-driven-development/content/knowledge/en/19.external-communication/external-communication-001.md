# Developing a Client or Adapter from a Communication Contract

When an application needs to call an HTTP service, send a message, or integrate with an external system, the development team needs to know exactly how both sides exchange data and handle results. A **communication contract** describes these details: address and method, request/response structure, field semantics, error codes, authentication, timeouts, retries, versioning, and compatibility rules.

Developing a client or adapter from a contract means starting from the agreed-upon communication behavior and then building a component that translates that contract into an API suited to the application. The client is responsible for constructing valid requests, sending them, and receiving responses. The adapter converts data, error codes, and external protocol semantics into concepts used by the business domain. In Test-Driven Development (TDD), we verify each part with small tests and use contract tests or integration tests to confirm that the client actually conforms to the contract.

Business logic should not depend directly on URLs, JSON DTOs, HTTP status codes, or provider SDKs. A clear communication boundary allows switching providers, updating API versions, and handling errors without leaking infrastructure details throughout the entire application.

## 1. The Communication Contract as the Basis of Design

A communication contract is an agreement between a consumer (caller) and a provider (supplier). It can be expressed using OpenAPI for HTTP, AsyncAPI for messages/events, Protobuf for gRPC, Avro schemas, or an agreed-upon protocol specification between both parties.

For an HTTP endpoint, at least the following must be specified:

| Component | Questions to Answer |
|---|---|
| Method and path | Is `GET`, `POST`, `PUT`, `PATCH`, or `DELETE` used? At what path does the resource live? |
| Query and path parameters | What are their names, types, formats, valid values, and encoding rules? |
| Headers | Are `Accept`, `Content-Type`, correlation ID, version, or idempotency key headers required? |
| Request body | Which fields are required, which are optional, what are the size limits, and what is the data meaning? |
| Response | Which status codes correspond to success, not found, rejection, or system errors? |
| Schema | How are data types, nullability, date/time formats, currency, and enums represented? |
| Authentication | Is OAuth2, API key, mTLS, or another mechanism used? How are tokens refreshed? |
| Timeout and retry | What are the wait times, which errors are retryable, and what is the maximum retry count? |
| Pagination and limits | Are there cursors, page tokens, rate limits, or record count limits? |
| Compatibility | How are new fields, removed fields, new enum values, and API versions handled? |

Do not infer a contract from a single sample response. A JSON example containing a `status` field does not indicate whether it is always present, nullable, or appears only on errors. Check the schema, examples, descriptions, and the provider's compatibility policy.

## 2. Distinguishing Port, Client, and Adapter

In Ports and Adapters architecture, each component has a distinct responsibility:

- **Port:** the interface required by the application, expressed in the language of the business domain.
- **Client:** the code that performs protocol-level communication, such as building HTTP requests or invoking a gRPC stub.
- **Adapter:** implements the port using the client, maps data, and translates provider errors into outcomes the application understands.
- **Provider:** the external system that publishes the communication contract.

The dependency flow can be illustrated as follows:

```mermaid
flowchart LR
    A[Use case / Domain] --> B[Port: ProductPriceCatalog]
    B -. implementation .-> C[HTTP Adapter]
    C --> D[HTTP Client]
    D --> E[External Pricing API]
    E --> D
    D --> C
    C --> A
```

For example, a use case only needs to ask for a product's price in a given currency. It does not need to know that the provider uses `GET /v1/prices/{sku}`, JSON, or HTTP status code 404. The adapter is responsible for translating those details into a domain result such as `Optional<Money>`.

There is no need to create three separate classes if the client and adapter are very small. What matters is that responsibilities and boundaries are clearly expressed. For a simple API, a single adapter class can both build requests and map responses; when the protocol is complex or reused in multiple places, separating the HTTP client into its own component is beneficial.

## 3. Reading the Contract Before Writing Code

Before starting TDD, extract testable examples from the contract. Suppose the provider publishes a price lookup endpoint:

```http
GET /v1/prices/{sku}?currency={currency}
Accept: application/json
Authorization: Bearer <access-token>
```

Successful response:

```json
{
  "sku": "BOOK-01",
  "currency": "VND",
  "unitAmount": "125000.00"
}
```

Agreed cases:

| Provider Result | Contract Meaning | Expected Application Behavior |
|---|---|---|
| `200 OK` | Price exists for the requested SKU and currency. | Return `Money` with the exact amount and currency code. |
| `404 Not Found` | SKU has no price in the catalog. | Return `Optional.empty()`. |
| `400 Bad Request` | Invalid parameters. | Translate into a request error or input configuration error. |
| `401` / `403` | Invalid credentials or insufficient permissions. | Report an authentication/configuration error; do not retry indefinitely. |
| `429 Too Many Requests` | Rate limit exceeded. | Translate into a transient error; respect `Retry-After` if policy allows. |
| `5xx` | Provider encountered an error. | Translate into a transient service error; retry with limits if the operation is safe. |
| Timeout or connection loss | Did not receive a result in time. | Classify as a communication error; for write operations, the outcome may be unknown. |

In this example, `404` is defined as no price available. In another API, `404` might mean a wrong endpoint or invalid resource; the adapter must follow the actual contract rather than mechanically applying the table above.

## 4. Designing a Protocol-Independent Domain API

First, define the port that the use case needs. For example:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Optional;

record Sku(String value) {}

record Money(BigDecimal amount, Currency currency) {}

interface ProductPriceCatalog {
    Optional<Money> findUnitPrice(Sku sku, Currency currency);
}
```

The port does not mention HTTP, JSON, status codes, or provider field names. `Optional.empty()` represents the case where no price exists in application semantics. Communication errors can be represented by meaningful exceptions such as `CatalogUnavailableException` or `CatalogAccessDeniedException`.

Keep communication DTOs separate:

```java
record PriceResponse(
    String sku,
    String currency,
    String unitAmount
) {}

record ProviderError(
    String code,
    String message
) {}
```

`PriceResponse` reflects the provider schema; `Money` is a domain type. The two types may look similar in a simple example, but they should not be merged just because they happen to share the same fields today. The provider may rename `unitAmount` or add metadata that the business domain does not need to know about.

## 5. Defining How Data Is Mapped

The adapter needs to transform data in both directions:

- **Request mapping:** domain types to path, query, headers, and body according to the provider schema.
- **Response mapping:** JSON/Protobuf to domain types with appropriate units and invariants.
- **Error mapping:** status codes and error bodies into errors that the caller can handle.
- **Metadata mapping:** request ID, correlation ID, pagination token, version, or rate limit information if the application needs it.

Identify rules that could cause discrepancies:

- Is `unitAmount` a decimal string or a JSON number? Does it include tax?
- Is `currency` an ISO 4217 code or a display name?
- What timezone and precision does a timestamp use?
- How does a missing field differ from a field with a `null` value?
- Can provider enums add new values?
- Can the provider return extra fields that the consumer must ignore?

Do not cast types by guessing. For instance, do not convert a monetary amount to `double` and then construct a `BigDecimal`, as that can introduce binary floating-point errors into currency values. Use decimal strings or integer types in the smallest currency unit if the contract defines it that way.

## 6. TDD for the Client: Starting from an Accurate Request

A good client builds requests accurately according to the contract. Write tests first to verify method, path, query, headers, and body. You can use WireMock, MockWebServer, or your framework's HTTP test server.

Example using WireMock in JUnit 5 style:

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PricingHttpAdapterTest {
    private WireMockServer server;
    private PricingHttpAdapter adapter;

    @BeforeEach
    void setUp() {
        server = new WireMockServer(options().dynamicPort());
        server.start();
        adapter = new PricingHttpAdapter(server.baseUrl(), "test-token");
    }

    @AfterEach
    void tearDown() {
        server.stop();
    }

    @Test
    void requestsPriceUsingContractPathQueryAndHeaders() {
        server.stubFor(get(urlPathEqualTo("/v1/prices/BOOK-01"))
            .withQueryParam("currency", equalTo("VND"))
            .withHeader("Accept", equalTo("application/json"))
            .withHeader("Authorization", equalTo("Bearer test-token"))
            .willReturn(okJson("""
                {
                  "sku": "BOOK-01",
                  "currency": "VND",
                  "unitAmount": "125000.00"
                }
                """)));

        Money price = adapter.findUnitPrice(
            new Sku("BOOK-01"), Currency.getInstance("VND")
        ).orElseThrow();

        assertEquals("125000.00", price.amount().toPlainString());
        server.verify(getRequestedFor(urlPathEqualTo("/v1/prices/BOOK-01"))
            .withQueryParam("currency", equalTo("VND")));
    }
}
```

This is an illustrative example; the adapter's constructor and JSON library may differ by project. The key point is that the test verifies the request observable at the HTTP boundary rather than testing private URL-building methods. The mock server runs on a dynamic port to avoid conflicts when multiple tests run in parallel.

## 7. Separating Endpoint Configuration, Authentication, and Timeouts

Do not hardcode production URLs or tokens inside business logic. The adapter should receive configuration through its constructor or application configuration:

```java
record PricingApiConfig(
    URI baseUri,
    Duration requestTimeout,
    String accessToken
) {}
```

Settings that should be managed per environment:

- The provider's base URI.
- Credentials or a token supplier capable of refreshing tokens.
- Connect timeout and per-request timeout.
- Proxy, TLS, and trust store when required.
- Connection pool limits if supported by the client.
- User agent, correlation ID, and required headers.

Do not log access tokens or secrets in logs, exception messages, or committed test fixtures. Tests use fake tokens, never production credentials. If a token expires, the adapter can call a token provider; refresh logic should have its own tests and prevent multiple concurrent requests from refreshing simultaneously and storming the token endpoint.

Timeouts must be explicitly defined. A timeout that is too long leaves requests hanging and consumes resources; one that is too short causes false failures when the provider is legitimately slow. With Java's `HttpClient`, you can configure the connect timeout when building the client and the request timeout on each `HttpRequest`.

## 8. Translating Status Codes into Meaningful Domain Errors

Do not turn every HTTP error into a generic `RuntimeException` or return `null`. Callers need to distinguish cases that require different handling.

Example error types:

```java
final class CatalogUnavailableException extends RuntimeException {
    CatalogUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class CatalogAccessDeniedException extends RuntimeException {
    CatalogAccessDeniedException(String message) {
        super(message);
    }
}

final class CatalogRequestRejectedException extends RuntimeException {
    CatalogRequestRejectedException(String message) {
        super(message);
    }
}
```

Error mapping should be based on the provider contract:

| Response | Common Adapter Handling |
|---|---|
| `400` | Request error; preserve useful error codes without exposing sensitive data. |
| `401` | Missing/expired token; refresh and retry only if a defined auth flow exists. |
| `403` | Insufficient permissions; typically a configuration or authorization error. |
| `404` | Translate according to the specific resource meaning in the contract. |
| `409` | State or idempotency conflict; the caller needs to understand the conflict type. |
| `429` | Rate limiting; can inspect `Retry-After`. |
| `5xx` | Provider error; retry with limits if the operation is safe. |
| Timeout | Unclear whether the provider processed the request, especially for write requests. |

Do not return the verbatim error body to users if it may contain stack traces, internal details, or personal data. You can log it in a controlled manner with a correlation ID and return a normalized domain error.

## 9. TDD for Response Mapping and Edge Cases

After request tests, write tests for response mapping. For the product pricing example, verify:

- Decimal values are preserved accurately.
- Currency codes are converted into valid `Currency` instances.
- The SKU in the response matches the requested resource if the contract requires it.
- Responses missing required fields are explicitly rejected.
- Invalid JSON is translated into a communication error with its underlying cause.
- Unknown fields are handled according to compatibility policy, typically ignored if the schema permits.

Example test for `404`:

```java
@Test
void returnsEmptyWhenProviderReportsUnknownSku() {
    server.stubFor(get(urlPathEqualTo("/v1/prices/MISSING"))
        .withQueryParam("currency", equalTo("VND"))
        .willReturn(notFound()));

    Optional<Money> result = adapter.findUnitPrice(
        new Sku("MISSING"), Currency.getInstance("VND")
    );

    assertTrue(result.isEmpty());
}
```

Example test for a provider error:

```java
@Test
void translatesServerErrorToCatalogUnavailable() {
    server.stubFor(get(urlPathEqualTo("/v1/prices/BOOK-01"))
        .willReturn(serverError()));

    assertThrows(
        CatalogUnavailableException.class,
        () -> adapter.findUnitPrice(
            new Sku("BOOK-01"), Currency.getInstance("VND")
        )
    );
}
```

Tests should not assert that a `500` error is translated into an exact message string if that message is not part of the contract. Assert on the error type, stable error code, or information the caller actually needs.

## 10. Distinguishing Communication, Business, Configuration, and Mapping Errors

An adapter must preserve accurate semantics when translating errors:

- **Communication error:** DNS, TLS, timeout, connection reset, or unavailable provider.
- **Provider business error:** ineligible product, locked account, or declined transaction.
- **Request error:** outbound data violates the schema or constraints.
- **Configuration/authorization error:** wrong token, missing scope, or wrong environment endpoint.
- **Mapping/schema error:** provider returned data that violates the contract understood by the client.

These error categories follow different policies. Transient communication errors can be retried; business errors usually need to be returned to the use case to decide; request errors usually require fixing input data; authorization errors require fixing configuration; schema errors may require alerts and client updates.

Do not retry every exception. Retrying `400` or `403` errors rarely helps. Retrying a transaction-creation request after a timeout can cause duplicate side effects if the provider does not support idempotency. Retry policies must be based on the operation type and the provider's contract.

## 11. Designing Retries, Backoff, and Idempotency

Retry is part of the operational contract, not merely a loop catching exceptions. Determine:

- Which errors are retryable?
- What is the maximum number of attempts?
- Are exponential backoff and jitter applied?
- Is `Retry-After` respected?
- Does total retry duration stay within the caller's deadline?
- Is the request idempotent?
- If a timeout occurs after the provider may have processed the request, how is the result queried?

For read operations like `GET`, retries generally carry lower risk, though they still require bounds to avoid excessive load. For write operations like `POST /payments`, an idempotency key is required per the provider contract. When retrying, reuse the same key and the same payload representing the same intent.

For example, a payment adapter can pass an `Idempotency-Key` header. Tests should verify that the same command uses the same key across retries. Do not generate a new UUID inside each HTTP call if the goal is to identify the same transaction.

Backoff can use increasing delays, such as 200 ms, 400 ms, 800 ms, plus jitter. These values are examples; choose them according to SLAs, rate limits, and deadlines. In unit tests, inject a `Sleeper` or clock if time control is needed, but avoid creating abstractions solely to mock `Thread.sleep` when the policy can be tested directly with deterministic inputs.

## 12. Separating Retry Policy from Mapping Logic

The adapter should not contain a `catch (Exception)` block that retries unconditionally. Retry decisions can be extracted into a small policy:

```java
interface RetryPolicy {
    boolean shouldRetry(int attempt, int statusCode);
    Duration delayBeforeNextAttempt(int attempt);
}
```

Test the policy with direct values:

```java
@Test
void retriesServerErrorsButNotClientErrors() {
    RetryPolicy policy = new DefaultRetryPolicy(3);

    assertTrue(policy.shouldRetry(1, 503));
    assertFalse(policy.shouldRetry(1, 400));
    assertFalse(policy.shouldRetry(3, 503));
}
```

This is an example for when a retry policy has enough rules to warrant independent testing. For a simple client, a private function may suffice; there is no need to create an interface for every policy. If retry decisions need to depend on operation type, idempotency, or `Retry-After`, include those inputs in the decision rather than looking only at status codes.

## 13. Contract Tests and Consumer-Driven Contracts

Unit tests with WireMock verify that the client sends the right requests and handles expected responses. However, WireMock only returns data configured by the test. It does not prove that the real provider still complies with the contract.

Contract tests help verify compatibility between consumer and provider. There are two common approaches:

- **Schema/OpenAPI validation:** verifies that requests and responses conform to published schemas and checks whether schema changes break consumers.
- **Consumer-driven contract:** the consumer records the interactions it requires; the provider runs verification to prove its implementation satisfies those interactions.

For example, the consumer requires a `200` response containing `sku`, `currency`, and `unitAmount`. Provider verification must confirm that the real response includes those fields with matching types. If the provider renames `unitAmount` to `amount`, contract verification catches the change before deployment causes runtime failures.

Pact is a popular tool for consumer-driven contract testing. Teams can also use OpenAPI diff, a schema registry, or internal tooling. Choose tools based on your organization's protocols and release workflow.

Contract tests do not replace integration tests. Contracts verify that both sides agree on the interface; integration tests verify that configuration, authentication, TLS, DNS, and the adapter work in a real environment.

## 14. Backward Compatibility and Schema Evolution

Providers and consumers are often released independently. Therefore, adapters must handle changes according to an agreed compatibility policy.

Changes that are typically compatible if the consumer is designed properly:

- Provider adds optional fields that the consumer ignores.
- Provider adds a new endpoint without altering existing endpoints.
- Provider adds metadata that does not affect current semantics.

Changes that can break consumers:

- Renaming or deleting required fields.
- Changing a field's data type, unit, or meaning.
- Changing status codes or error structures that the consumer relies on.
- Adding new enum values when the consumer rejects any unknown value.
- Changing timezone, precision, or rounding rules.
- Changing pagination or default limits.

Not every case can be handled by "ignoring unknown fields." If a new enum value affects business decisions, an `UNKNOWN` value or an explicit compatibility error is needed. If a new field changes the meaning of a monetary amount, the consumer must not silently ignore it.

Keep communication DTOs separate so mappings can be updated without changing the entire domain model. When two provider versions must be supported simultaneously, you can create versioned adapters or a compatibility mapping layer at the boundary.

## 15. Pagination, Rate Limits, and Large Datasets

A client must obey pagination rules rather than assuming a single response contains all data. The contract may use `page`, `size`, `nextCursor`, or `nextPageToken`.

Tests should verify:

- The initial request sends no cursor or sends the cursor specified by the contract.
- When a response includes `nextCursor`, the client fetches the correct next page.
- When the final response has no cursor, the client stops.
- It does not loop infinitely if the provider returns an unchanged cursor.
- Result ordering and uniqueness are preserved according to the contract.
- `429` rate limits are handled properly and retries do not exceed the deadline.

For large datasets, consider streaming or processing page by page instead of loading everything into memory. Set limits on page count, record count, and total duration. An unbounded client can enter an infinite loop or exhaust memory if a provider returns malformed data.

## 16. Keeping HTTP Details Out of the Business Domain

Avoid returning `HttpResponse`, `ResponseEntity`, `JsonNode`, or SDK DTOs directly to use cases. Doing so forces business logic to know status codes, headers, and JSON structure.

Instead, the adapter converts them into domain types:

```java
Optional<Money> price = catalog.findUnitPrice(sku, currency);

if (price.isEmpty()) {
    // Business decision when no price is available.
}
```

The use case does not need to know that `404` is how the provider represents not found. If the provider switches from HTTP to gRPC, only the adapter needs to change as long as the port preserves stable semantics.

Similarly, do not let JSON field names like `unitAmount` appear in pricing calculation logic if that is purely a provider detail. Convert it to `Money` at the communication boundary.

## 17. Testing Authentication and Secrets Without Leaking Information

The client must send valid credentials, but tests must never use production secrets. Headers can be verified using fake tokens:

```java
server.verify(getRequestedFor(urlPathEqualTo("/v1/prices/BOOK-01"))
    .withHeader("Authorization", equalTo("Bearer test-token")));
```

Do not log Authorization headers or query parameters containing tokens. For OAuth2, token refresh tests can use a mock token endpoint to verify:

- Valid access tokens are used.
- Expired tokens trigger refresh according to policy.
- Multiple concurrent requests do not trigger unnecessary duplicate refreshes.
- Failed refreshes are mapped to an appropriate authentication error.
- New tokens are not written to logs.

Testing mTLS or TLS trust may require separate integration tests with test certificates. Never disable TLS verification in production just to make tests easier to run.

## 18. Organizing Tests by Layer

A client/adapter test suite typically comprises multiple layers:

| Layer | Tools or Approach | What Is Verified |
|---|---|---|
| Unit tests for mapping/policy | JUnit, direct data | Conversion rules, error classification, retry policy. |
| HTTP client tests | WireMock or MockWebServer | Method, path, query, headers, body, timeout, and response mapping. |
| Contract tests | OpenAPI, Pact, or schema registry | Consumer and provider both conform to the contract. |
| Integration tests | Provider sandbox or integration environment | Credentials, TLS, endpoint configuration, and real behavior. |
| End-to-end tests | Production-like environment | A few critical flows across multiple systems. |

Do not call production providers in every unit test. Doing so makes tests slow and dependent on network, quotas, and live data. Use mock servers for deterministic responses; use sandboxes or provider verification in appropriate pipeline stages.

## 19. TDD Workflow for Developing a Client from a Contract

A practical sequence can be:

1. **Read and confirm the contract:** method, path, schema, errors, auth, timeouts, retries, pagination, and versioning.
2. **Design the domain port:** describe the capability the application needs using business types and names.
3. **Write a Red request test:** verify method, path, query, headers, and body using a mock HTTP server.
4. **Implement a Green request:** build the minimal request conforming to the contract.
5. **Write response mapping tests:** success, not found, error bodies, missing fields, and invalid data.
6. **Implement the adapter:** map communication DTOs to domain types and status codes to meaningful errors.
7. **Write timeout/retry tests:** specify which errors are retryable, attempt limits, and idempotency behavior.
8. **Refactor:** separate configuration, mapping, and policy once responsibilities are clear; avoid unnecessary classes.
9. **Run contract verification:** confirm the provider satisfies the consumer's required interactions.
10. **Run integration tests:** verify credentials, TLS, endpoints, and wiring in a controlled environment.
11. **Check compatibility:** evaluate schema and version changes before release.

```mermaid
flowchart TD
    A[Communication contract] --> B[Design domain port]
    B --> C[Request test: RED]
    C --> D[Client builds valid request]
    D --> E[Response and error tests: RED]
    E --> F[Adapter maps to domain]
    F --> G[Timeout, retry, and edge-case tests]
    G --> H[Refactor and run unit/client tests]
    H --> I[Contract verification with provider]
    I --> J[Environment integration tests]
    J --> K[Compatible release]
```

## 20. Common Mistakes When Developing Clients/Adapters

- **Writing the client before understanding the contract:** guessing fields, error codes, or pagination mechanics.
- **Letting provider DTOs leak into the domain:** schema changes ripple across multiple use cases.
- **Returning `null` for every not-found or error case:** callers cannot distinguish outcomes.
- **Collapsing all status codes into a generic exception:** loses semantics and makes proper retry logic difficult.
- **Retrying every error:** repeats unsafe requests or adds load to a struggling provider.
- **Generating a new idempotency key on retry:** the provider may create a duplicate transaction.
- **Omitting timeouts:** requests hang and tie up threads/connections.
- **Hardcoding URLs or credentials:** makes environment configuration hard and risks leaking secrets.
- **Testing only against self-written JSON stubs:** fails to verify that the real provider adheres to the schema.
- **Asserting only on status codes:** misses wrong request headers, queries, payloads, or mappings.
- **Neglecting missing fields and new enums:** the adapter can break when the provider extends the schema.
- **Calling production providers in unit tests:** tests become slow, flaky, and can mutate live data.
- **Mocking every internal component:** tests verify mock configuration rather than client and adapter behavior.

## 21. Client or Adapter Review Checklist

Before finishing, check:

- [ ] Are the communication contract and version clearly identified?
- [ ] Do method, path, query, headers, and body match the schema?
- [ ] Are communication DTOs separated from domain types where needed?
- [ ] Are units, currency, timestamps, nulls, and enums mapped accurately?
- [ ] Are key status codes and error bodies translated into meaningful results/errors?
- [ ] Are timeouts and resource limits configured?
- [ ] Are retries restricted to appropriate errors and safe operations?
- [ ] Do write requests include a stable idempotency key if required by the contract?
- [ ] Are credentials and secrets managed outside source code and excluded from logs?
- [ ] Are pagination, rate limits, and large responses handled according to the contract?
- [ ] Do unit tests cover mapping/policy and mock HTTP server tests verify actual requests?
- [ ] Do contract/provider verification and integration tests cover the necessary boundaries?
- [ ] Have schema changes been evaluated for backward compatibility?

Developing a client or adapter from a contract turns an external protocol into a meaningful capability for the application. The contract defines what is sent and received; the port keeps business logic independent; the client handles protocol communication; and the adapter maps data and errors. TDD provides fast feedback on each piece, while contract and integration tests confirm that both systems are truly compatible. When these boundaries are clear, teams can change providers or protocol versions without letting external details spread throughout business code.
