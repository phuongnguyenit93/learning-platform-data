# Separating Application Behavior from Networking Library Details

Applications often need to call external services to fetch shipping rates, verify payments, look up addresses, or send notifications. In Java, teams may use **java.net.http.HttpClient**, Spring WebClient, OkHttp, or another HTTP library. However, an application's business rules should not depend on how a specific library constructs requests, reads responses, or manages connections.

In Test-Driven Development (TDD), distinguishing these two scopes ensures tests protect what users and other systems actually observe. Business tests should verify how the application processes results from external services. Adapter tests should verify how the application translates business requests into network communication and maps protocol responses back to outcomes the application understands.

If every test deeply mocks networking library classes, tests break easily when switching libraries or refactoring how requests are sent. If every test calls the real network, they become slow, hard to reproduce, and dependent on external service state. This lesson shows how to set boundaries, write tests at each level, and combine them in the Red–Green–Refactor cycle.

## 1. Two Kinds of Behavior to Distinguish

A single business request may pass through multiple technical layers. For example, when a customer selects delivery, the application needs to fetch a shipping fee from a provider and add it to the order total.

**Application behavior** describes the rules the application must enforce:

- Request a quote for the right delivery destination and order weight.
- Add a valid shipping fee to the order total.
- Reject order confirmation if no suitable delivery option exists.
- When the provider is temporarily unavailable, report a retryable status according to application policy.

**Networking library details** describe how communication is carried out:

- Building an HTTP GET or POST request.
- Setting URI, query parameters, headers, and body.
- Serializing data to JSON or decoding JSON.
- Handling HTTP status codes, timeouts, closed connections, and parse failures.
- Managing connection pools, TLS, redirects, and client-level retry mechanisms.

These two groups are related but not identical. The application needs "a valid shipping quote," whereas the networking library needs to know "which endpoint to send a GET to, with which headers, and which status code to read."

| Question | Which Scope? | Example Test |
|---|---|---|
| Is the shipping fee added to the order total? | Application behavior | Total equals subtotal plus shipping fee |
| Is the order rejected when the delivery address is unsupported? | Application behavior | Business outcome indicates delivery unavailable |
| Does the request send the right postal code in the query? | Network adapter | URI is constructed correctly |
| Does the adapter send the auth token in the header? | Network adapter | Authorization header has the expected value |
| Is HTTP 503 translated into a temporary provider error? | Network adapter | Status is mapped to a stable error type |
| Do the library's TLS or connection pool work properly? | Library/infrastructure | Use library tests or appropriate integration tests |

When writing a test, identify the question to answer first. That determines which boundary stays real and which dependency should be substituted.

## 2. Placing an Application Boundary for External Services

A common approach is to make the application depend on an interface describing its business need, often called a port. An external adapter implements that interface using a specific networking library.

For example, the application needs a shipping quote:

~~~text
CheckoutService
      |
      v
ShippingRateProvider       <- Application port
      |
      v
ShippingRateHttpAdapter    <- Technical adapter
      |
      v
HTTP transport / HTTP library
      |
      v
Shipping provider
~~~

The port expresses concepts understood by the application:

~~~java
public interface ShippingRateProvider {
    ShippingQuote quoteFor(DeliveryRequest request);
}

public record DeliveryRequest(
    String destinationPostalCode,
    int totalWeightGrams
) {}

public record ShippingQuote(
    long feeInCents,
    String serviceName
) {}
~~~

The interface does not expose HTTP methods, URIs, headers, or JSON. Callers simply request a quote and receive a result in the application's model.

`CheckoutService` uses the port:

~~~java
public final class CheckoutService {
    private final ShippingRateProvider shippingRates;

    public CheckoutService(ShippingRateProvider shippingRates) {
        this.shippingRates = shippingRates;
    }

    public CheckoutResult checkout(Cart cart, Address destination) {
        DeliveryRequest request = new DeliveryRequest(
            destination.postalCode(),
            cart.totalWeightGrams()
        );

        ShippingQuote quote = shippingRates.quoteFor(request);
        long total = cart.subtotalInCents() + quote.feeInCents();

        return new CheckoutResult(total, quote.serviceName());
    }
}
~~~

This is a simplified example assuming the cart and address were already validated, the shipping fee is non-negative, and the provider always returns a valid quote. In a real application, those conditions must be expressed in contracts and corresponding tests.

The primary benefit is that `CheckoutService` does not know whether it is wired to WebClient, OkHttp, or HttpClient. It only knows the `ShippingRateProvider` contract.

## 3. Testing Application Behavior with Fakes or Stubs

When testing `CheckoutService`, the goal is to verify fee-addition rules and quote result handling. There is no need to create real HTTP requests or mock internal networking library classes.

A simple fake can return a deterministic quote:

~~~java
final class FixedShippingRateProvider implements ShippingRateProvider {
    private final ShippingQuote quote;

    FixedShippingRateProvider(ShippingQuote quote) {
        this.quote = quote;
    }

    @Override
    public ShippingQuote quoteFor(DeliveryRequest request) {
        return quote;
    }
}
~~~

Test verifying the order total:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class CheckoutServiceTest {
    @Test
    void addsShippingFeeToCartSubtotal() {
        ShippingRateProvider provider =
            new FixedShippingRateProvider(
                new ShippingQuote(3_500L, "Standard")
            );
        CheckoutService service = new CheckoutService(provider);
        Cart cart = CartTestData.withSubtotalAndWeight(20_000L, 1_200);
        Address destination = Address.withPostalCode("700000");

        CheckoutResult result = service.checkout(cart, destination);

        assertEquals(23_500L, result.totalInCents());
        assertEquals("Standard", result.shippingServiceName());
    }
}
~~~

This test verifies application behavior: a subtotal of 20,000 plus a shipping fee of 3,500 yields 23,500. The fake supplies a valid quote so the test does not depend on the network.

If you need to verify that `CheckoutService` requests a quote with the right data, you can use a fake that records the request. This check remains at the application contract level: `CheckoutService` must request a quote based on the address and cart being processed.

There is no need to check whether `CheckoutService` created an `HttpRequest` or called a specific method on `HttpClient`. That is the adapter's responsibility.

## 4. Letting the Adapter Translate Between the Application Model and HTTP

The adapter is where both sides are understood: the business port and the external protocol. It converts `DeliveryRequest` into a network request and maps the response into a `ShippingQuote` or an error meaningful to the application.

An adapter can be structured as follows:

~~~java
public final class ShippingRateHttpAdapter implements ShippingRateProvider {
    private final HttpTransport transport;
    private final ShippingResponseParser parser;
    private final URI baseUri;

    public ShippingRateHttpAdapter(
        HttpTransport transport,
        ShippingResponseParser parser,
        URI baseUri
    ) {
        this.transport = transport;
        this.parser = parser;
        this.baseUri = baseUri;
    }

    @Override
    public ShippingQuote quoteFor(DeliveryRequest request) {
        URI uri = baseUri.resolve(
            "/rates?postalCode=" + encode(request.destinationPostalCode())
                + "&weightGrams=" + request.totalWeightGrams()
        );

        TransportResponse response = transport.get(uri);

        if (response.statusCode() == 404) {
            throw new ShippingUnavailableException();
        }
        if (response.statusCode() == 429 || response.statusCode() >= 500) {
            throw new ShippingProviderUnavailableException();
        }
        if (response.statusCode() != 200) {
            throw new ShippingProviderResponseException(response.statusCode());
        }

        return parser.parseQuote(response.body());
    }

    private String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }
}
~~~

`HttpTransport`, `TransportResponse`, `ShippingResponseParser`, and the exceptions are illustrative application abstractions. A real adapter must add imports, parse error handling, timeouts, status codes, and encoding rules per the provider's actual contract. The snippet focuses on centralizing conversion logic in one place.

The transport can be a small interface wrapping the HTTP library:

~~~java
public interface HttpTransport {
    TransportResponse get(URI uri);
}

public record TransportResponse(int statusCode, String body) {}
~~~

In production, the `HttpTransport` implementation uses the chosen HTTP library to execute requests. In adapter tests, we can substitute a stub or fake to control status codes and bodies. That way, adapter tests do not need to open sockets or call the real provider.

Not every project needs a separate transport layer. If an adapter can be tested clearly using an existing HTTP client test seam, reuse that mechanism. Only create a small abstraction when it helps control dependencies and keeps library details out of business logic.

## 5. Adapter Tests: Verifying Requests and Response Mapping

The adapter is responsible for converting application data accurately into the external protocol. Therefore, adapter tests can verify:

- HTTP method and URI.
- Query parameters or path parameters.
- Required headers, such as `Accept` or `Authorization`.
- Body and serialization format.
- How status codes map to application results or errors.
- How empty, malformed, or incomplete bodies are handled.

For example, a fake transport records the URI and returns a predefined response:

~~~java
final class RecordingHttpTransport implements HttpTransport {
    private URI lastUri;
    private final TransportResponse response;

    RecordingHttpTransport(TransportResponse response) {
        this.response = response;
    }

    @Override
    public TransportResponse get(URI uri) {
        lastUri = uri;
        return response;
    }

    URI lastUri() {
        return lastUri;
    }
}
~~~

Adapter test verifying request and mapping:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.net.URI;
import org.junit.jupiter.api.Test;

class ShippingRateHttpAdapterTest {
    @Test
    void buildsRateRequestAndMapsSuccessfulResponse() {
        RecordingHttpTransport transport =
            new RecordingHttpTransport(
                new TransportResponse(
                    200,
                    """
                    {"feeInCents":3500,"serviceName":"Standard"}
                    """
                )
            );
        ShippingResponseParser parser = new JsonShippingResponseParser();
        ShippingRateHttpAdapter adapter = new ShippingRateHttpAdapter(
            transport,
            parser,
            URI.create("https://rates.example.test")
        );

        ShippingQuote quote =
            adapter.quoteFor(new DeliveryRequest("700000", 1_200));

        assertEquals(
            URI.create("https://rates.example.test/rates?postalCode=700000&weightGrams=1200"),
            transport.lastUri()
        );
        assertEquals(3_500L, quote.feeInCents());
        assertEquals("Standard", quote.serviceName());
    }
}
~~~

`JsonShippingResponseParser` is an illustrative parser implementation. In a real project, the parser might use Jackson, Gson, or another JSON library. Adapter tests verify that JSON from the provider is converted into a `ShippingQuote`, without needing to test the internal details of the parser or JSON library.

### Verifying Status Codes and Errors

Each status code carries meaning according to the provider's contract. For example:

| External Response | How Adapter May Map It | Application Behavior to Test |
|---|---|---|
| 200 with valid quote | `ShippingQuote` | Proceed to calculate order total |
| 404 no delivery route | `ShippingUnavailableException` | Do not confirm order if no suitable route exists |
| 429 rate limited | `ShippingProviderUnavailableException` or dedicated retryable error | Report temporarily unable to fetch quote |
| 500–599 | Temporary provider error | Apply retry policy or temporary rejection |
| 200 with invalid JSON | Invalid response error | Do not use corrupted quote data |
| Timeout or connection failure | Dependency unavailable error | Do not pretend a quote was obtained |

The codes and mappings here are examples. The actual contract must specify which statuses are retryable, which mean no data exists, and which indicate an invalid request.

## 6. Do Not Let HTTP Status Codes Become Business Rules

HTTP status codes describe communication outcomes, not always full business semantics.

For example, a provider returning 404 may mean "no shipping route to this address." The application should translate that into a domain outcome like `ShippingUnavailableException` or a `NoShippingOption` result type. `CheckoutService` does not need to know it was HTTP 404.

Similarly:

- HTTP 401/403 from a provider may indicate an application credential configuration error, not that the customer lacks permission to place an order.
- HTTP 429 may indicate temporary rate limiting, not a user data error.
- HTTP 503 may indicate the service is temporarily unavailable, not an invalid order.
- JSON missing a `fee` field may indicate an incompatible response, not zero shipping cost.

Never turn every network failure into `null`, zero fee, or a default success result. Doing so can cause the application to confirm orders with wrong data.

An explicit result type can use a sealed interface:

~~~java
public sealed interface ShippingRateResult {
    record Available(ShippingQuote quote) implements ShippingRateResult {}
    record NoRoute() implements ShippingRateResult {}
    record TemporarilyUnavailable() implements ShippingRateResult {}
}
~~~

Or the adapter can throw exceptions per the port contract. Whichever style you choose, standardize an error model that the application layer understands and can test independently of HTTP.

## 7. Testing Retry Policies at the Right Layer

Retries can belong to multiple layers:

- The HTTP client can retry certain connection errors per configuration.
- The adapter can retry per the provider's contract.
- An application service can decide whether to retry the whole operation.
- An orchestration system can schedule retries for an asynchronous job.

Business tests should not depend on how many times the internal HTTP library attempts connections, unless that count is part of an operational contract established by the team.

If the application has a policy to "retry at most twice when the provider is temporarily unavailable," place that policy in a testable class:

~~~java
public final class RetryingShippingRateProvider
        implements ShippingRateProvider {
    private final ShippingRateProvider delegate;
    private final int maxAttempts;

    public RetryingShippingRateProvider(
        ShippingRateProvider delegate,
        int maxAttempts
    ) {
        this.delegate = delegate;
        this.maxAttempts = maxAttempts;
    }

    @Override
    public ShippingQuote quoteFor(DeliveryRequest request) {
        ShippingProviderUnavailableException lastFailure = null;
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return delegate.quoteFor(request);
            } catch (ShippingProviderUnavailableException exception) {
                lastFailure = exception;
            }
        }
        throw lastFailure;
    }
}
~~~

This is a simple example illustrating where to place the policy; a production implementation must ensure `maxAttempts` is greater than 0, distinguish retryable errors from permanent ones, and likely include backoff and time limits.

Retry tests can use a stub that counts invocations:

~~~java
@Test
void retriesTemporaryFailureAndReturnsLaterQuote() {
    SequenceShippingRateProvider provider =
        new SequenceShippingRateProvider(
            new ShippingProviderUnavailableException(),
            new ShippingQuote(3_500L, "Standard")
        );
    RetryingShippingRateProvider retrying =
        new RetryingShippingRateProvider(provider, 2);

    ShippingQuote quote =
        retrying.quoteFor(new DeliveryRequest("700000", 1_200));

    assertEquals(3_500L, quote.feeInCents());
    assertEquals(2, provider.callCount());
}
~~~

This test verifies the defined application policy. If retries are handled completely by the HTTP library, verify adapter configuration and use transport-appropriate tests; there is no need to pull that policy into `CheckoutService` tests.

## 8. TDD at the Network Boundary

TDD can grow ports and adapters incrementally.

### Red — Start from Application Behavior

Write a test for `CheckoutService`: when given a 3,500 fee quote, the order total increases by that amount. Initially `ShippingRateProvider` has no implementation or the service does not handle fees yet. The test fails because the behavior is missing.

### Green — Implement Minimal Application Logic

Create the `ShippingRateProvider` port and inject it into `CheckoutService`. Use a fake in the test to return a fixed quote. Write the fee-addition logic until the test turns green.

### Refactor — Clarify the Contract

Name `DeliveryRequest` and `ShippingQuote`, and check currency units, weights, and validity conditions. Keep `HttpRequest` or response JSON out of business data types.

### Red for the Adapter

Write a separate test: given a `DeliveryRequest`, the adapter must build a URI with the right postal code and weight, then map valid JSON into a `ShippingQuote`. The test fails because the adapter does not exist or the mapping is incomplete.

### Green and Refactor for the Adapter

Implement the adapter using the chosen networking library. Use a fake transport to control status and body. Refactor URI encoding, parser, and error mapping as needed while keeping adapter tests green.

### Verify Integration

Finally, run tests with a mock server or the provider's test environment to verify real requests/responses, serialization, headers, and timeouts. There is no need to run every business test over the network.

## 9. Test Layers to Have

A balanced test suite can be divided into:

| Layer | Real Components | Substituted Components | What Is Protected |
|---|---|---|---|
| Business unit tests | `CheckoutService` and domain objects | `ShippingRateProvider` fake/stub | Application rules |
| Adapter unit tests | `ShippingRateHttpAdapter` and parser | `HttpTransport` fake/stub | URI, headers, status mapping, parsing |
| Contract tests | Adapter and contract-compliant mock server | Real service replaced by test server | Protocol and schema compatibility |
| Integration tests | Adapter, HTTP client, and test service environment | Only out-of-scope dependencies substituted | Connectivity, timeouts, TLS, real serialization |
| End-to-end tests | Nearly full application flow | Fewer test doubles | End-to-end user journey |

Not every project needs all five layers for every service. Choose based on risk and cost. A small adapter might only need mapping unit tests and a contract test. A critical payment integration may also warrant a sandbox environment and end-to-end tests.

## 10. What Not to Assert in Business Tests

In `CheckoutService` tests, avoid:

- Asserting which concrete HTTP client class is instantiated.
- Inspecting URIs, headers, or JSON when the service only calls the business port.
- Mocking internal methods of the network adapter.
- Depending on HTTP-library-specific exceptions in the application layer.
- Testing connection pools, TLS handshakes, or redirect policies in business tests.

Those details belong to the adapter or infrastructure. Business tests should assert the outcomes the application promises.

Conversely, in adapter tests, verify the actual protocol translation. Do not just verify that the adapter called `transport.get()` without checking the URI or response mapping, because doing so leaves the network contract unprotected.

## 11. Avoiding Common Pitfalls

**Letting the networking library leak into business code.** If `CheckoutService` receives `HttpResponse` or throws `IOException`, the application layer already knows protocol details. Translate at the adapter into result or error types the application understands.

**Deeply mocking the HTTP library.** Mocking chains of internal builders, requests, and responses couples tests tightly to library internals. Create a small port or use a transport test seam at the adapter boundary.

**Testing business logic only with mocks.** If every collaborator is replaced, tests can miss bugs in real parser or policy implementations. Add dedicated tests for adapters and policies.

**Testing only against the live network.** This makes tests slow, hard to reproduce, and dependent on external services. Keep most tests in memory; reserve integration tests for communication contracts.

**Swallowing network errors and returning default values.** A zero fee or fake success status can corrupt business data. Map errors explicitly.

**Mixing client retries with business retries.** Identify the owning layer and test the policy at that layer. Avoid multi-layer retries that unexpectedly multiply request counts.

**Testing library details in the wrong layer.** Place assertions on URIs, status codes, and serialization in adapter tests; place assertions on order totals, statuses, and notifications in business tests.

## 12. Practical Workflow

When adding a new network integration:

1. Express application behavior in business terms, defining success and error outcomes.
2. Define a port describing the application's need without networking library types.
3. Write unit tests for the application service using fakes or stubs.
4. Implement application logic to make the tests pass.
5. Create an adapter responsible for HTTP, serialization, and error mapping.
6. Write adapter tests with a fake transport to verify URI, headers, body, status, and parsing.
7. Implement the adapter using the chosen networking library.
8. Add contract or integration tests for risks that fakes cannot verify.
9. Refactor boundaries and naming, rerunning tests at each layer.
10. Inspect logs and error messages to ensure internal details are not leaked to users.

## 13. Self-Check List

- [ ] Is application behavior described in business terminology?
- [ ] Does the application layer depend on a port instead of concrete networking library classes?
- [ ] Are business requests and responses free of HTTP types or provider JSON DTOs?
- [ ] Do business unit tests use fakes/stubs without hitting the real network?
- [ ] Do adapter tests verify requests, response mapping, and protocol errors?
- [ ] Are HTTP status codes translated into stable results/errors understood by the application?
- [ ] Do timeouts, retries, and parse errors have clear policies?
- [ ] Are default values avoided as a way to hide network failures or invalid responses?
- [ ] Are integration/contract tests used at boundaries that need real communication verification?
- [ ] Are assertions placed at the right layer without locking tests into unnecessary implementation details?

By separating application behavior from networking library details, tests can protect business rules regardless of how the HTTP client is implemented. Ports keep the application layer stable; adapters focus on requests, responses, and protocol errors; integration tests verify real connectivity where needed. This division keeps the Red–Green–Refactor loop fast, clear, and resilient when libraries or providers change.
