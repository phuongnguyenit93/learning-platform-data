# Testing Outbound Requests, Response Payloads, and Error Mapping

An application frequently has to communicate with external services to fetch data, create transactions, send notifications, or perform another business operation. When calling that service, the software builds an **outbound request**, receives a **response**, and translates technical results into data or errors that the business layer understands. If tests only check that a method called the HTTP client, we still do not know whether the request conforms to the contract, whether the response payload is read properly, or whether errors are mapped accurately.

In Test-Driven Development (TDD), it is necessary to specify what is observable at the communication boundary: method, URI, query, headers, body, returned data, status code handling, and behavior when the network or service fails. Writing tests first clarifies the adapter's contract, provides fast feedback via test doubles, and catches protocol changes before they leak into business logic.

## The External Communication Boundary

An integration component typically sits between business logic and a provider's protocol. Business code should express what it needs—for instance, `createQuote(command)`—while the adapter is responsible for turning the request into HTTP, reading the response, and mapping errors.

```mermaid
flowchart LR
    A[Use case / business logic] --> B[Gateway or application client]
    B --> C[HTTP request]
    C --> D[External service]
    D --> E[HTTP response]
    E --> F[Check status and content]
    F --> G[Application data or error]
    G --> A
```

This boundary separates two sets of responsibilities:

- **Business logic:** decides when to call the service, what data to send, and which outcomes are acceptable.
- **Integration:** builds protocol-compliant requests, decodes responses, handles statuses, timeouts, and network errors, and translates technical errors into application errors.

Unit tests for business logic can replace the gateway with a stub. Adapter tests must verify requests and responses at the protocol boundary. Integration tests with a mock server or sandbox confirm that the real HTTP client, serialization, and configuration work together properly.

## Parts of an Outbound Request to Verify

An outbound request can be wrong in many ways even when the endpoint is invoked:

| Component | What to Verify | Example |
|---|---|---|
| HTTP method | Uses the right operation per contract. | `POST` to create a quote, `GET` to read a resource. |
| URI and path | Correct host, API version, and resource. | `/v1/quotes`. |
| Query parameters | Names, values, encoding, and handling of optional values. | `?locale=vi-VN`. |
| Headers | Required headers and proper values. | `Accept`, `Content-Type`, `Authorization`, request ID. |
| Body | Schema, field names, data types, units, and values. | `orderId`, `destination`, `items`. |
| Encoding | Correct charset and format. | UTF-8 JSON. |
| Authentication | Token or signature passed according to the contract. | `Authorization: Bearer ...`. |
| Idempotency | Stable key for operations that may be retried. | `Idempotency-Key` when creating transactions. |
| Timeout | Connection and response time limits. | Do not wait indefinitely if the partner stops responding. |

Not every request has a body or authentication header. Tests should only require fields defined by the contract of the endpoint in use. For sensitive data, verify that the token is placed in the right location without printing real tokens into logs or error messages.

### Checking Body Content Semantically

When the body is JSON, avoid comparing raw JSON strings literally if property ordering is not guaranteed. Two strings with different key ordering can still represent the same object. Parse the JSON and assert field names, values, types, and required structure.

For example, a quote creation request might contain:

```json
{
  "orderId": "O-100",
  "destination": "HCM-01",
  "items": [
    { "sku": "SKU-1", "quantity": 2 },
    { "sku": "SKU-2", "quantity": 1 }
  ]
}
```

Points to verify include order ID, destination, number of line items, SKU codes, and quantities. If the contract requires quantity to be a positive integer, tests should include `0` and negative numbers to ensure invalid input is rejected before sending.

### URI Encoding and Query Parameters

Do not manually concatenate query strings when values may contain spaces, `&`, `?`, or non-ASCII characters. Use a URI builder or proper encoding mechanism so a single value does not accidentally split into multiple parameters. Tests should verify the parsed URI or check decoded query parameters rather than searching for an easily matched substring.

### Headers and Authentication

`Accept` describes the response media type the client expects; `Content-Type` describes the format of the outbound body. These two headers serve different purposes. For JSON, `application/json` is commonly used. Authentication tokens should come from a provider or managed configuration, never hardcoded into production code and never using real tokens in tests.

A test can use a dummy token like `test-token` to confirm the header is constructed properly. If a token expires or the provider returns 401/403, map it to an appropriate authentication/configuration error; do not turn it into "not found" or a user input error.

## Checking Response Content

A response consists of more than just a status code. Headers, body, schema, charset, and consistency between status and payload must all be considered.

| Response Component | Testing Questions |
|---|---|
| Status code | Success, not found, rejected, rate-limited, or server error? |
| `Content-Type` | Is the body in the expected format? |
| Body | Are required fields present with valid types and values? |
| Additional headers | Is there a `Retry-After`, request ID, or version info needed? |
| Empty body | Does the endpoint allow `204 No Content` or an empty body? |
| Error payload | Is there a stable error code to map to an application error? |

For example, a quote creation API may return `201 Created` with JSON containing `quoteId`, `amount`, `currency`, and `estimatedDays`. If the status is 201 but the body is empty or missing `quoteId`, the client lacks the data to return a valid quote. That is a protocol error or invalid response, not a quote with default values.

### Checking Schema and Value Domains

Do not stop at confirming JSON parses successfully. Verify required fields and value domains:

- IDs are non-blank.
- Monetary amounts are non-negative and use the agreed unit.
- Currency codes follow the supported format.
- Estimated days are non-negative.
- Required fields are neither missing nor `null`.
- Enum or status values belong to the set understood by the client.

If the API allows extensible fields, the client can ignore unknown fields while still validating required ones. The policy for unknown fields should match the protocol's compatibility model: the client may need to tolerate new optional fields, yet must never silently accept wrong types for critical fields.

### Status and Body Must Be Interpreted Together

Do not parse every body as a success response before checking the status code. A service may return error JSON on status 422 or HTML from a reverse proxy on a 502 error. Classify the status first, then parse the body relevant to that response category.

Similarly, do not treat every 2xx status as identical. `200 OK`, `201 Created`, `202 Accepted`, and `204 No Content` can represent different states. The client must follow the endpoint's specific contract, especially for asynchronous operations.

## Mapping Technical Errors to Application Errors

Business logic should not need to understand every exception from an HTTP library, driver, or partner SDK. The adapter should translate protocol errors into a stable, meaningful set of application errors.

| Partner Situation | Typical Meaning | Possible Application Error |
|---|---|---|
| `400` or `422` | Request rejected due to data or partner rules. | `PartnerRequestRejectedException`. |
| `401` or `403` | Invalid token, signature, or access permissions. | `PartnerAuthenticationException`. |
| `404` | Requested resource does not exist per endpoint contract. | `QuoteNotFoundException` or equivalent not-found error. |
| `409` | State or idempotency key conflict. | `PartnerConflictException`. |
| `429` | Rate limited. | `PartnerUnavailableException`, optionally with retry time. |
| `5xx` | Service or gateway error. | `PartnerUnavailableException`. |
| Timeout/connection loss | No reliable response received. | `PartnerUnavailableException`. |
| `2xx` with invalid body schema | Response violates the contract. | `PartnerProtocolException`. |
| Unsupported status | Client does not know how to interpret it. | `PartnerProtocolException`. |

This is a common categorization, not a fixed rule for every API. Use the partner's documentation and application contract to determine exact mappings. For example, 404 may mean a resource does not exist, yet on some endpoints it can also mean a wrong route or invalid API version. Do not map based purely on numbers without understanding semantics.

### Preserving Technical Causes

When wrapping exceptions, preserve `cause` so logs and investigations can trace the root cause. However, do not pass raw error bodies, tokens, URLs containing secrets, or internal details into messages shown to users.

For example:

```java
try {
    return transport.send(request);
} catch (IOException error) {
    throw new PartnerUnavailableException("Partner request failed", error);
}
```

With `InterruptedException`, restore the thread's interrupt status before converting it to an application error or rethrowing. Never swallow an interrupt, as it may be a cancellation signal from a higher layer.

### Distinguishing Not-Found from Unavailable

If the partner returns 404 per the contract, the client can conclude the resource does not exist. If the connection times out or the service returns 503, the client does not know whether the resource exists. Never translate a timeout into not-found or an empty list. Preserving this distinction lets business logic decide whether to retry, inform the user, or halt the operation.

### Do Not Retry Every Error

Retries are only appropriate for certain transient errors and must be bounded. 400/422 errors generally do not improve when resending the same request; 401/403 errors require fixing authentication; schema errors may require investigating the API version. For 429, obey `Retry-After` if present. For 5xx or timeouts, consider retries with backoff, jitter, and a deadline.

In particular, a timeout on a write operation does not prove the operation was not executed. If the server already created the transaction and the response was lost, resending may cause duplicate side effects. Use an idempotency key or a status-lookup mechanism before retrying operations that are not naturally idempotent.

## Java Example: HTTP Adapter for Quote Creation

The following example uses Java 17, JUnit 5, and Jackson to illustrate testing requests, responses, and error mapping. For unit testing, we hide HTTP dispatch behind an `HttpTransport` interface, enabling tests to replace the real network with a controllable stub.

### Data Types and Transport

```java
import java.net.URI;
import java.util.List;
import java.util.Map;

record QuoteLine(String sku, int quantity) {}

record QuoteCommand(String orderId, String destination, List<QuoteLine> items) {}

record Quote(String quoteId, int amountMinor, String currency, int estimatedDays) {}

record QuotePayload(String quoteId, int amountMinor, String currency, int estimatedDays) {}

record OutboundRequest(
        String method,
        URI uri,
        Map<String, String> headers,
        String body
) {}

record InboundResponse(
        int statusCode,
        Map<String, String> headers,
        String body
) {
    String header(String name) {
        return headers.entrySet().stream()
                .filter(entry -> entry.getKey().equalsIgnoreCase(name))
                .map(Map.Entry::getValue)
                .findFirst()
                .orElse(null);
    }
}

interface HttpTransport {
    InboundResponse send(OutboundRequest request)
            throws java.io.IOException, InterruptedException;
}

interface AccessTokenProvider {
    String token();
}
```

`OutboundRequest` and `InboundResponse` are minimal communication models for the example. A production adapter can convert them into `java.net.http.HttpRequest` and `HttpResponse`, or use another client library. Wrapping the transport allows unit tests to verify data before and after the boundary without opening real connections.

### Application Errors

```java
class PartnerApiException extends RuntimeException {
    PartnerApiException(String message) {
        super(message);
    }

    PartnerApiException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class PartnerRequestRejectedException extends PartnerApiException {
    PartnerRequestRejectedException(String code) {
        super("Partner rejected request: " + code);
    }
}

final class PartnerAuthenticationException extends PartnerApiException {
    PartnerAuthenticationException() {
        super("Partner authentication failed");
    }
}

final class PartnerConflictException extends PartnerApiException {
    PartnerConflictException(String code) {
        super("Partner reported a conflict: " + code);
    }
}

final class QuoteNotFoundException extends PartnerApiException {
    QuoteNotFoundException() {
        super("Quote was not found");
    }
}

final class PartnerUnavailableException extends PartnerApiException {
    PartnerUnavailableException(String message) {
        super(message);
    }

    PartnerUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class PartnerProtocolException extends PartnerApiException {
    PartnerProtocolException(String message) {
        super(message);
    }

    PartnerProtocolException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

In a larger application, these errors can live in their own package and include additional info such as a request ID or partner error code. Include only stable, safe data in application errors; keep raw bodies and sensitive details in controlled logs if needed for investigation.

### Client Building Requests and Mapping Responses

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.util.Map;

final class PartnerQuoteClient {
    private final URI endpoint;
    private final HttpTransport transport;
    private final AccessTokenProvider tokenProvider;
    private final ObjectMapper mapper;

    PartnerQuoteClient(
            URI endpoint,
            HttpTransport transport,
            AccessTokenProvider tokenProvider,
            ObjectMapper mapper
    ) {
        this.endpoint = endpoint;
        this.transport = transport;
        this.tokenProvider = tokenProvider;
        this.mapper = mapper;
    }

    Quote createQuote(QuoteCommand command) {
        validate(command);

        String body;
        try {
            body = mapper.writeValueAsString(command);
        } catch (JsonProcessingException error) {
            throw new PartnerProtocolException("Cannot encode quote request", error);
        }

        OutboundRequest request = new OutboundRequest(
                "POST",
                endpoint,
                Map.of(
                        "Accept", "application/json",
                        "Content-Type", "application/json",
                        "Authorization", "Bearer " + tokenProvider.token()
                ),
                body
        );

        InboundResponse response;
        try {
            response = transport.send(request);
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new PartnerUnavailableException("Partner request was interrupted", error);
        } catch (IOException error) {
            throw new PartnerUnavailableException("Partner could not be reached", error);
        }

        return mapResponse(response);
    }

    private Quote mapResponse(InboundResponse response) {
        int status = response.statusCode();

        if (status == 404) {
            throw new QuoteNotFoundException();
        }
        if (status == 400 || status == 422) {
            throw new PartnerRequestRejectedException(readErrorCode(response.body()));
        }
        if (status == 401 || status == 403) {
            throw new PartnerAuthenticationException();
        }
        if (status == 409) {
            throw new PartnerConflictException(readErrorCode(response.body()));
        }
        if (status == 429 || status >= 500) {
            throw new PartnerUnavailableException("Partner is temporarily unavailable");
        }
        if (status != 200 && status != 201) {
            throw new PartnerProtocolException("Unexpected partner status: " + status);
        }

        String contentType = response.header("Content-Type");
        String mediaType = contentType == null
                ? ""
                : contentType.split(";", 2)[0].trim().toLowerCase(java.util.Locale.ROOT);
        if (!mediaType.equals("application/json") && !mediaType.endsWith("+json")) {
            throw new PartnerProtocolException("Partner response is not JSON");
        }
        if (response.body() == null || response.body().isBlank()) {
            throw new PartnerProtocolException("Partner response body is empty");
        }

        try {
            QuotePayload payload = mapper.readValue(response.body(), QuotePayload.class);
            if (payload == null) {
                throw new PartnerProtocolException("Partner response JSON is empty");
            }
            validate(payload);
            return new Quote(
                    payload.quoteId(),
                    payload.amountMinor(),
                    payload.currency(),
                    payload.estimatedDays()
            );
        } catch (JsonProcessingException error) {
            throw new PartnerProtocolException("Partner response JSON is invalid", error);
        }
    }

    private String readErrorCode(String body) {
        if (body == null || body.isBlank()) {
            return "REQUEST_REJECTED";
        }
        try {
            PartnerErrorPayload payload = mapper.readValue(body, PartnerErrorPayload.class);
            return payload.code() == null || payload.code().isBlank()
                    ? "REQUEST_REJECTED"
                    : payload.code();
        } catch (JsonProcessingException ignored) {
            return "REQUEST_REJECTED";
        }
    }

    private void validate(QuoteCommand command) {
        if (command == null
                || command.orderId() == null || command.orderId().isBlank()
                || command.destination() == null || command.destination().isBlank()
                || command.items() == null || command.items().isEmpty()) {
            throw new IllegalArgumentException("Invalid quote command");
        }
        boolean invalidItem = command.items().stream().anyMatch(item ->
                item == null || item.sku() == null || item.sku().isBlank()
                        || item.quantity() <= 0
        );
        if (invalidItem) {
            throw new IllegalArgumentException("Invalid quote item");
        }
    }

    private void validate(QuotePayload payload) {
        if (payload.quoteId() == null || payload.quoteId().isBlank()
                || payload.amountMinor() < 0
                || payload.currency() == null
                || !payload.currency().matches("[A-Z]{3}")
                || payload.estimatedDays() < 0) {
            throw new PartnerProtocolException("Partner response fields are invalid");
        }
    }
}

record PartnerErrorPayload(String code, String message) {}
```

The code illustrates several key decisions:

- Validates the command before sending the request.
- Serializes the body and builds headers per the contract.
- Keeps timeouts/disconnections separate from not-found.
- Classifies the status before parsing a success body.
- Reads only a stable error code from the error body, without placing raw partner messages into application errors.
- Validates response value domains after JSON parsing succeeds.

In production, add HTTP client timeouts, response size limits, `Retry-After` handling, request IDs, metrics, and an appropriate retry policy. If the endpoint returns 202 or 204, handle them per their specific contract rather than treating them like 200/201.

## Writing Unit Tests for Outbound Requests

A fake transport records the last request and returns a test-configured response. That lets us inspect method, URI, headers, and body without sending real network traffic.

```java
import java.io.IOException;

final class StubHttpTransport implements HttpTransport {
    private InboundResponse response;
    private IOException failure;
    private OutboundRequest lastRequest;
    private int calls;

    void respondWith(InboundResponse response) {
        this.response = response;
    }

    void failWith(IOException failure) {
        this.failure = failure;
    }

    @Override
    public InboundResponse send(OutboundRequest request) throws IOException {
        calls++;
        lastRequest = request;
        if (failure != null) {
            throw failure;
        }
        return response;
    }

    OutboundRequest lastRequest() {
        return lastRequest;
    }

    int calls() {
        return calls;
    }
}
```

Verify the request by parsing the JSON body rather than comparing literal strings:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.util.List;
import org.junit.jupiter.api.Test;

class PartnerQuoteClientRequestTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void sendsExpectedMethodHeadersAndJsonBody() throws Exception {
        StubHttpTransport transport = new StubHttpTransport();
        transport.respondWith(new InboundResponse(
                201,
                java.util.Map.of("Content-Type", "application/json"),
                """
                {"quoteId":"Q-1","amountMinor":12000,
                 "currency":"VND","estimatedDays":2}
                """
        ));
        PartnerQuoteClient client = new PartnerQuoteClient(
                URI.create("https://partner.example/v1/quotes"),
                transport,
                () -> "test-token",
                mapper
        );

        client.createQuote(new QuoteCommand(
                "O-100",
                "HCM-01",
                List.of(new QuoteLine("SKU-1", 2))
        ));

        OutboundRequest request = transport.lastRequest();
        assertEquals("POST", request.method());
        assertEquals(
                URI.create("https://partner.example/v1/quotes"),
                request.uri()
        );
        assertEquals("application/json", request.headers().get("Accept"));
        assertEquals("application/json", request.headers().get("Content-Type"));
        assertEquals("Bearer test-token", request.headers().get("Authorization"));

        JsonNode body = mapper.readTree(request.body());
        assertEquals("O-100", body.get("orderId").asText());
        assertEquals("HCM-01", body.get("destination").asText());
        assertEquals(1, body.get("items").size());
        assertEquals("SKU-1", body.get("items").get(0).get("sku").asText());
        assertEquals(2, body.get("items").get(0).get("quantity").asInt());
        assertEquals(1, transport.calls());
    }
}
```

This test does more than verify the transport was called. It confirms the request carries the right method, URI, headers, and business data. If serialization changed `orderId` to `orderID`, the test would catch the contract mismatch even if the HTTP client still sent it cleanly.

## Testing Successful Responses and Payloads

Successful responses must be mapped into the right application data type. Assert on each important field rather than merely asserting the object is non-null.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import org.junit.jupiter.api.Test;

class PartnerQuoteClientResponseTest {
    @Test
    void mapsSuccessfulJsonResponseToQuote() {
        StubHttpTransport transport = new StubHttpTransport();
        transport.respondWith(new InboundResponse(
                201,
                java.util.Map.of("Content-Type", "application/json; charset=utf-8"),
                """
                {
                  "quoteId": "Q-1",
                  "amountMinor": 12000,
                  "currency": "VND",
                  "estimatedDays": 2
                }
                """
        ));
        PartnerQuoteClient client = new PartnerQuoteClient(
                URI.create("https://partner.example/v1/quotes"),
                transport,
                () -> "test-token",
                new ObjectMapper()
        );

        Quote quote = client.createQuote(
                new QuoteCommand("O-100", "HCM-01", java.util.List.of(
                        new QuoteLine("SKU-1", 2)
                ))
        );

        assertEquals(new Quote("Q-1", 12_000, "VND", 2), quote);
    }
}
```

Responses whose `Content-Type` includes `application/json` with a UTF-8 charset are still accepted. The test verifies ID, amount, currency, and estimated days. If a field is missing, has the wrong type, or falls outside the valid domain, the client must report a protocol error rather than returning an incomplete object.

### Testing Empty or Malformed Responses

The following cases should be considered individually:

- Status 201 with an empty body.
- Status 200 with a non-JSON `Content-Type`.
- Invalid or truncated JSON.
- Missing `quoteId` or `currency`.
- Negative `amountMinor` or negative `estimatedDays`.
- Currency code not matching the supported format.
- Status 204 when the endpoint is expected to return a quote.

Example testing an empty body:

```java
assertThrows(
        PartnerProtocolException.class,
        () -> client.createQuote(command)
);
```

Tests should configure the transport to return the exact status and body under test. There is no need to spin up a real HTTP server for every parsing case; a fake transport is enough to verify the adapter's response-mapping logic.

## Testing Status Code and Error Body Mapping

For each error category, construct a response with the corresponding status and body. Verify the application exception thrown is of the right type. For 400/422, if the body contains a stable error code, verify that code is preserved for the caller to decide.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.util.Map;
import org.junit.jupiter.api.Test;

class PartnerQuoteClientErrorMappingTest {
    private PartnerQuoteClient clientFor(int status, String body) {
        StubHttpTransport transport = new StubHttpTransport();
        transport.respondWith(new InboundResponse(
                status,
                Map.of("Content-Type", "application/json"),
                body
        ));
        return new PartnerQuoteClient(
                URI.create("https://partner.example/v1/quotes"),
                transport,
                () -> "test-token",
                new ObjectMapper()
        );
    }

    @Test
    void mapsNotFoundToQuoteNotFound() {
        PartnerQuoteClient client = clientFor(404, "{\"code\":\"QUOTE_NOT_FOUND\"}");

        assertThrows(
                QuoteNotFoundException.class,
                () -> client.createQuote(validCommand())
        );
    }

    @Test
    void mapsValidationResponseAndPreservesSafeErrorCode() {
        PartnerQuoteClient client = clientFor(
                422,
                "{\"code\":\"DESTINATION_UNSUPPORTED\",\"message\":\"private detail\"}"
        );

        PartnerRequestRejectedException error = assertThrows(
                PartnerRequestRejectedException.class,
                () -> client.createQuote(validCommand())
        );

        assertEquals(
                "Partner rejected request: DESTINATION_UNSUPPORTED",
                error.getMessage()
        );
    }

    @Test
    void mapsServerErrorToUnavailable() {
        PartnerQuoteClient client = clientFor(503, "{\"code\":\"MAINTENANCE\"}");

        assertThrows(
                PartnerUnavailableException.class,
                () -> client.createQuote(validCommand())
        );
    }

    private QuoteCommand validCommand() {
        return new QuoteCommand(
                "O-100",
                "HCM-01",
                java.util.List.of(new QuoteLine("SKU-1", 1))
        );
    }
}
```

In this example, the external error message is not placed verbatim into the exception; only the stable error code is preserved. If an error code could contain sensitive data or is not guaranteed by the contract, check against an allowlist or map it to a normalized internal code.

Parameterized tests can verify that multiple statuses map to the same error type, such as 429, 500, 502, and 503 all becoming `PartnerUnavailableException`. However, keep separate tests when each status carries different policies such as `Retry-After` or specific error codes.

## Testing Network Errors, Timeouts, and Task Interruption

An HTTP client can throw exceptions before receiving a response. Distinguish network errors from server-returned statuses:

- `IOException`: connection, read, or communication failure.
- Timeout: no response received within the allowed deadline; may be represented by a subtype of `IOException` depending on the client.
- `InterruptedException`: thread was interrupted while waiting.
- Response 503: a valid HTTP response was received indicating the service is unavailable.

Tests can configure the stub transport to throw `IOException` and verify the application error preserves the cause:

```java
IOException networkFailure = new IOException("Connection reset");
transport.failWith(networkFailure);

PartnerUnavailableException error = assertThrows(
        PartnerUnavailableException.class,
        () -> client.createQuote(command)
);

assertEquals(networkFailure, error.getCause());
```

For `InterruptedException`, tests should verify the component's interruption policy. If the client restores the interrupt flag before wrapping the error, you can assert `Thread.currentThread().isInterrupted()` and clear the flag afterward so subsequent tests are unaffected. Typically, use a separate thread or carefully save/restore state; never leave a shared thread dirty from a test.

Do not simulate timeouts with long `Thread.sleep` calls. A fake transport can throw a timeout directly to test mapping. A separate integration test can use a mock server that delays responses to verify the real HTTP client's timeout is configured properly.

## Validating Requests and Responses with a Mock Server

A fake transport verifies adapter logic, but does not prove the real HTTP library serializes, sends headers, handles redirects, enforces timeouts, or reads responses accurately. When real protocol interaction needs verification, use a mock HTTP server such as WireMock or MockWebServer:

1. Start the test server on a dynamic port.
2. Configure the client to point to that server's base URL.
3. Register expectations for method, path, query, headers, and body.
4. Instruct the server to return specific status codes, headers, and bodies.
5. Call the client's business API.
6. Verify the application result and the request received by the server.
7. Stop the server and release resources after the test.

Mock server tests help uncover bugs in the real HTTP client, URI encoding, content type, charset, serializer, and timeouts. They still do not prove the real partner conforms to the contract; contract tests or the provider's sandbox provide that evidence.

Do not use production endpoints in unit tests. Production data, permissions, and side effects can change or trigger real transactions. If a sandbox is needed, use dedicated credentials and provisioned test data.

## Contract Tests and API Version Changes

Contract tests confirm that client and provider understand the same contract. For outbound integration, the consumer can assert the requests it sends and the responses it needs to receive. The provider or sandbox can confirm the endpoint accepts that schema and returns the expected format.

Changes likely to cause breakage include:

- Renaming JSON fields or changing numeric types to strings.
- Changing paths, methods, or query parameter names.
- Changing status codes for success or not-found cases.
- Changing error body structure or error codes.
- Adding required fields that older clients do not send.
- Changing monetary units, timezones, or date formats.
- Changing authentication mechanisms or token lifetimes.

If an API is versioned, identify which version the client uses and test required fields for that version. When a partner adds optional fields, the client can ignore unknown fields if the contract allows. When a partner removes required fields or alters semantics, tests must fail to force the team to address the change.

## Security and Data in Communication Tests

Requests/responses may carry tokens, personal info, addresses, phone numbers, payment data, or transaction IDs. Tests should use fake data and never store real secrets in fixtures, snapshots, or logs.

Several principles:

- Never write tokens, secrets, passwords, or full authorization headers to logs.
- Never surface raw partner response bodies in user-facing messages.
- Bound body sizes and read times to prevent oversized or hanging responses.
- Validate redirects and target hosts so tokens are not sent to unintended domains.
- Verify TLS and certificate configuration at the appropriate HTTP client/integration test level.
- Use synthetic or sanitized data in test fixtures.
- When logging errors, prefer request IDs, statuses, normalized error codes, and non-sensitive diagnostic info.

Tests should not assert that full logs contain tokens or private data. If redaction must be verified, test the logger/serializer at a separate boundary using recognizable dummy values.

## Organizing the Test Suite by Level

| Test Level | Goal | Dependencies |
|---|---|---|
| Use case unit tests | Verify business decisions when the gateway returns success, not-found, or unavailable. | Stub/fake gateway. |
| Adapter unit tests | Verify requests are built, responses parsed, and errors mapped. | Fake transport. |
| Mock server integration tests | Verify real HTTP client, serializer, headers, timeouts, and URIs. | Mock HTTP server. |
| Contract tests | Verify request/response schema and semantics match the provider. | Contract fixtures, provider verification, or sandbox. |
| End-to-end/sandbox | Verify business flows across multiple systems in a test environment. | Real integrated services in sandbox. |

You do not need to run a sandbox on every Red–Green loop. Use fast unit tests to develop mapping logic, a mock server to test the real client at the boundary, and run contract or sandbox tests in CI according to risk and project policy.

## TDD Workflow for Outbound Integration

1. **Read the partner contract.** Identify method, endpoint, headers, schema, success statuses, error codes, and timeout limits.
2. **Describe the business API.** Determine what data the use case sends and what result/error types it expects back.
3. **List scenarios.** Include valid responses, invalid bodies, not-found, validation errors, authentication failures, rate limits, server errors, timeouts, and invalid input.
4. **Write request tests first.** Use a fake transport to verify method, URI, headers, and body; observe Red while the request is not yet built properly.
5. **Write response tests.** Configure status and body; assert the corresponding domain result or application error.
6. **Implement the minimal adapter.** Build the request, send via transport, classify status, parse body, and map errors.
7. **Test response boundaries.** Add missing fields, wrong types, empty bodies, wrong content types, and unknown error codes.
8. **Refactor.** Extract serializer, error mapper, or transport when responsibilities are clear; preserve expectations and contracts.
9. **Run mock server/contract tests.** Verify the real HTTP client and schema at the appropriate level.
10. **Review operations and security.** Timeouts, retries, idempotency, redaction, request IDs, and body size limits must align with system policy.

```mermaid
flowchart TD
    A[Partner API spec] --> B[Define business API and application errors]
    B --> C[Write request tests]
    C --> D[Write response and error mapping tests]
    D --> E[Red: confirm tests fail]
    E --> F[Implement minimal adapter]
    F --> G[Green: request/response valid]
    G --> H[Refactor and rerun unit tests]
    H --> I[Mock server and contract tests]
    I --> J[Verify timeouts, retries, and security]
```

## Common Mistakes

- **Asserting only that the HTTP client was called:** misses checking method, URI, headers, or body. Assert on the specific request contract.
- **Comparing JSON via literal strings:** tests break easily due to key order or whitespace. Parse JSON and assert structure and values.
- **Checking only 2xx status:** the body may be empty, violate the schema, or miss required fields. Verify content and value domains.
- **Parsing the body before classifying status:** error bodies can be mistaken for success responses. Classify status first.
- **Mapping all errors to not-found:** hides timeouts and service outages. Keep not-found, rejection, authentication, and unavailable distinct.
- **Catching all exceptions and returning an empty result:** misleads callers into thinking no data exists. Translate failures into meaningful application errors.
- **Surfacing raw error bodies to users:** can leak sensitive data or internal details. Use only safe error codes and appropriate messages.
- **Retrying every status:** increases load and can repeat side effects. Bound retries, restrict to appropriate errors, and enforce idempotency when needed.
- **Calling the real network in unit tests:** makes tests slow, flaky, and environment-dependent. Use a fake transport; keep integration tests separate.
- **Using only fakes without testing the real HTTP client:** misses configuration, serialization, or timeout bugs. Add mock server/contract tests at the boundary.
- **Failing to test empty bodies and schemas:** a malformed 200 response can leak deep into business logic. Treat it as a protocol error.
- **Not verifying URI encoding:** values containing special characters can alter query semantics. Use a URI builder and test decoded parameters.

## Outbound Communication Testing Review Checklist

- [ ] Does the request use the right method, URI, query, and version per the contract?
- [ ] Are `Accept`, `Content-Type`, authentication, and request ID headers built properly when needed?
- [ ] Does the body have the right field names, types, units, and data; is JSON compared structurally?
- [ ] Are query values encoded properly so they are not split into unintended parameters?
- [ ] Do successful responses have valid status, content type, body, and required fields?
- [ ] Are empty bodies, invalid JSON, missing fields, or out-of-range values mapped to protocol errors?
- [ ] Are 400/422, 401/403, 404, 409, 429, 5xx, and network errors classified per the contract?
- [ ] Are timeouts and interrupts handled properly, with technical causes preserved when needed?
- [ ] Is not-found kept distinct from unavailable or authentication errors?
- [ ] Are retries bounded, deadline-aware, and protected by idempotency on write operations when needed?
- [ ] Do tests avoid real secrets or personal data, and do logs/messages avoid exposing sensitive raw responses?
- [ ] Are there unit tests with a fake transport and integration/contract tests for boundaries requiring verification?

Testing outbound requests, response payloads, and error mapping helps the adapter guard the contract between the application and external systems. When tests verify outbound data accurately, inspect responses thoroughly, and distinguish business errors from protocol or infrastructure failures, business code can rely on a stable API. Combining fake transports for fast feedback, mock servers for real HTTP, and contract tests for compatibility enables TDD to produce integrations that are easy to evolve and reliable.
