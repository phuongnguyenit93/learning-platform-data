# Verifying Contracts to Reduce Drift Between Mocks and Real Services

An application frequently communicates with external systems via HTTP APIs, message brokers, webhooks, or SDKs. When writing unit tests, developers often replace external services with stubs or mocks to control responses and keep tests fast. While useful, this practice carries a risk: a test double may simulate a contract assumed by the consumer team, whereas the real service has changed or behaved differently from that assumption all along.

Contract testing reduces this gap. A contract describes what both sides agree upon at the communication boundary: requests, responses, schemas, status codes, headers, errors, and meaningful interaction rules. The consumer verifies how it uses the contract; the provider verifies its service still satisfies that contract. Tests can still run quickly against mocked services, alongside a dedicated verification step ensuring mocks and real services do not drift apart.

## 1. Why Can Mocks Create a False Sense of Security?

Suppose an ordering application calls an inventory service to check stock quantities. The team writes a mock returning:

```json
{
  "available": true,
  "quantity": 12
}
```

The client is tested against this response and the tests pass. Yet the real service might return `stockAvailable` instead of `available`, use status `204` when there is no content, require a version header, or represent errors in a different structure. Unit tests stay green because the mock was written under the same assumptions as the client.

Such drift commonly occurs when:

- Stubs are written by hand from memory or outdated examples.
- Response schemas change without updating test fixtures.
- Mocks simulate only happy paths, ignoring errors, timeouts, or rate limits.
- Tests assert internal method calls instead of actual outbound requests.
- The provider implements a rule differing from the docs or contract used by the consumer.
- The test environment runs a different API version than the deployed environment.

Mocks remain valuable for isolating logic, but a mock by itself never proves the real provider follows the contract. Clearly distinguish which tests verify consumer behavior, which verify the provider, and which verify live connectivity.

## 2. What Does a Communication Contract Include?

A contract is more than a list of JSON field names. Depending on the protocol and domain, a contract may cover:

| Component | What to Agree Upon | Example |
|---|---|---|
| Address and method | Endpoint, HTTP method, or message name | `GET /inventory/{sku}` |
| Request | Path, query, headers, and body | `sku=SKU-10`, `Accept: application/json` |
| Response | Status code, headers, content type, and body | `200`, `application/json`, `available` |
| Schema | Data types, required fields, nullability, enums, and nested structures | `quantity` is a non-negative integer |
| Semantic rules | Meaning of fields and relationships between them | When `available=false`, available quantity must not be positive |
| Errors | Error codes, error structure, and retryable cases | `404` means SKU does not exist; `429` may retry after waiting |
| Authentication | How credentials are sent and required permissions | Bearer token with inventory read scope |
| Idempotency | Behavior when a request is resent | Same idempotency key does not create duplicate transactions |
| Versioning and compatibility | How fields are added, removed, or changed | Old consumers can still read new responses |
| Operations | Timeouts, retries, rate limits, and payload limits | Client does not retry indefinitely when provider fails |

A contract should specify only what the consumer actually depends on. Avoid locking down every field a provider might return if the consumer does not use it. Conversely, required fields, status codes, or error rules that the consumer relies on must be verified.

## 3. Distinguishing Test Types at the Service Boundary

The test types below complement one another:

| Test Type | Question Answered | System Used |
|---|---|---|
| Unit test with stub/mock | Does consumer logic react properly to controlled results? | In-memory test doubles |
| Consumer contract test | What requests does the consumer send and what responses does it expect per contract? | Contract mock/server or contract framework |
| Provider contract verification | Does the current provider satisfy the published interactions? | Provider running in a test harness or verification environment |
| Integration test | Do the adapter, serialization, authentication, and connection config work together? | Real adapter against a test server or sandbox |
| End-to-end/smoke test | Do critical flows work across connected systems? | Integration or staging environment |

Consumer contract tests do not replace provider verification. Provider verification does not replace testing the consumer's internal logic either. Each layer tests a different boundary.

## 4. Consumer-Driven Contract Testing

In consumer-driven contract testing, the consumer team records the interactions its application actually requires from the provider. The contract does not try to describe every capability of the provider; it describes the requests and responses the consumer depends on.

A common workflow:

1. The consumer writes a test for a needed interaction, such as looking up inventory by SKU.
2. The test defines the request and expected response.
3. The contract testing tool saves the interaction into a versioned contract.
4. The provider runs verification to prove it can satisfy those interactions.
5. Verification results are published so the deployment pipeline knows which consumer/provider versions are compatible.

Tools like Pact support the consumer/provider model and share contracts via a Pact Broker or equivalent store. The specific tool matters less than generating contracts from real consumer needs and verifying them automatically on the provider.

### Interaction-Level Contract Example

Suppose a consumer needs inventory stock for a SKU:

```text
Consumer request
GET /inventory/SKU-10
Accept: application/json

Provider response
HTTP 200
Content-Type: application/json

{
  "sku": "SKU-10",
  "available": true,
  "quantity": 12
}
```

The contract should require only the fields the consumer actually uses. If the consumer only checks `available`, it does not necessarily need to assert on unrelated metadata fields. However, if logic displays the stock count, `quantity` becomes part of the contract and must be verified.

### Consumer Contract Pseudocode

The following illustrates the concept, not complete Pact code. Exact syntax depends on the project's library version and language:

```text
Given: SKU-10 exists and is in stock
Upon: GET /inventory/SKU-10
Expect:
  status = 200
  Content-Type = application/json
  body.sku = "SKU-10"
  body.available = true
  body.quantity is a non-negative integer
```

In Pact, consumer tests define interactions and provider verification replays corresponding requests against the provider. Use type or pattern matchers for variable values when the contract only constrains data types; use concrete values when a specific value matters to consumer behavior.

## 5. Using WireMock to Test the Consumer's Real HTTP Adapter

WireMock can spin up a mock HTTP server to verify that the client sends valid requests and handles responses properly. Unlike mocking a Java interface, this test traverses real HTTP within the test machine: URL, method, path, headers, body, status, and serialization are all observed.

The example below illustrates an adapter reading inventory via Java's `HttpClient`. WireMock runs on a dynamic port to avoid collisions between tests.

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.net.URI;
import java.net.http.HttpClient;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class InventoryHttpClientTest {
    private WireMockServer server;
    private InventoryHttpClient client;

    @BeforeEach
    void setUp() {
        server = new WireMockServer(options().dynamicPort());
        server.start();
        client = new InventoryHttpClient(
            HttpClient.newHttpClient(),
            URI.create("http://localhost:" + server.port()));
    }

    @AfterEach
    void tearDown() {
        server.stop();
    }

    @Test
    void requestsInventoryUsingExpectedPathAndAcceptHeader() {
        server.stubFor(get(urlEqualTo("/inventory/SKU-10"))
            .withHeader("Accept", equalTo("application/json"))
            .willReturn(okJson("""
                {
                  "sku": "SKU-10",
                  "available": true,
                  "quantity": 12
                }
                """)));

        InventoryItem item = client.find("SKU-10");

        assertTrue(item.available());
        assertEquals(12, item.quantity());
        server.verify(getRequestedFor(urlEqualTo("/inventory/SKU-10"))
            .withHeader("Accept", equalTo("application/json")));
    }
}
```

`InventoryHttpClient` and `InventoryItem` are example classes; the adapter needs to map JSON responses into an appropriate model and handle HTTP errors. In your project, add the WireMock dependency matching your build tool and JUnit version.

The test above verifies what the consumer actually sends and how the adapter interprets the mocked response. It does not prove the real inventory service returns that JSON. To reduce drift, add a provider verification or contract test running against the provider, as described next.

## 6. Verifying the Contract on the Provider Side

Provider verification replays published interactions against a specific version of the provider. For each interaction, the tool sends the request and checks the real response against the contract's conditions.

A typical workflow includes:

1. Start the provider in a test harness with a test configuration.
2. Seed required fixture data, such as SKU-10 having 12 units.
3. Execute the published consumer interactions.
4. Check status, headers, and body against the contract matchers.
5. Clean up data and resources after the test.
6. Publish verification results tagged with the provider version and environment.

Provider tests must verify real responses produced by the provider application. Rerunning a WireMock stub on the provider side does not verify the real implementation. With Pact, provider verification typically fetches published pacts and replays each interaction against the running provider.

### What the Provider Needs to Verify

- Endpoints and HTTP methods are supported.
- Request paths, queries, headers, and bodies are accepted.
- Status codes are accurate for success and error cases.
- Responses have the right content type and structure.
- Required fields have compatible types and value rules.
- Not-found, unauthorized, and invalid-data cases are represented properly.
- Critical interaction rules like idempotency or pagination have not changed.

A provider may return additional harmless fields if the consumer permits it. A good contract does not necessarily require responses to match fixtures byte-for-byte; it checks meaningful properties in a compatible way.

## 7. Schema Contracts and Semantic Rules

OpenAPI, JSON Schema, or Protobuf can describe data structures and partial constraints. However, a valid schema alone does not prove business semantics are right.

Abbreviated JSON Schema example:

```json
{
  "type": "object",
  "required": ["sku", "available", "quantity"],
  "properties": {
    "sku": { "type": "string", "minLength": 1 },
    "available": { "type": "boolean" },
    "quantity": { "type": "integer", "minimum": 0 }
  },
  "additionalProperties": true
}
```

The schema above checks types and required fields. An additional semantic test can verify that when `available` is `false`, the consumer does not allow placing an order requiring inventory. That rule may live in the consumer or provider depending on the business contract.

Do not set `additionalProperties: false` mechanically. If the provider can add compatible fields and the consumer ignores them, rejecting any new field prevents both sides from evolving independently. Conversely, if the consumer must detect disallowed fields for security or compliance reasons, a stricter schema may be required.

## 8. Testing Error Cases, Not Just the Happy Path

Drift between mocks and real services often surfaces in error cases. Build a test list for the responses the consumer must handle:

| Provider Scenario | Contract to Define | Consumer Behavior to Test |
|---|---|---|
| Success | `200` or `201`, schema, and headers | Map response to the right model |
| Not found | `404` and error structure | Return not-found outcome per internal API |
| Unauthorized/Forbidden | `401` or `403` | Do not retry indefinitely; report auth/permission error |
| Invalid input | `400` or `422` | Translate error to an appropriate message |
| Too many requests | `429`, optionally with `Retry-After` | Apply bounded retry per policy |
| Provider error | `5xx` | Retry with limits if operation is safe |
| Timeout or disconnect | No reliable response | Handle unknown state and safe retry |
| Schema mismatch | Missing field or wrong type | Do not silently interpret as a wrong default value |
| Empty response | `204` or empty body per contract | Do not attempt JSON parsing when contract specifies no body |

In particular, a timeout does not always mean the provider did not process the request. For write operations, the provider may have executed it while the response was lost. Consumers need idempotency keys or status-lookup mechanisms before retrying to prevent duplicate effects.

## 9. Avoiding Overly Broad or Overly Strict Contract Tests

A useful contract test balances two risks:

- **Too broad:** checks only status `200`, failing to verify headers, fields, or rules the consumer depends on. Many breaking changes slip through.
- **Too strict:** requires every field, JSON key order, exact timestamp, or unrelated metadata to match a fixture literally. The provider makes a compatible change, yet the test fails.

Identify what is mandatory for the consumer:

- Fields actually used must exist and have compatible types.
- Enum values must belong to the set understood by the consumer or have a strategy for new values.
- Optional fields may be absent or null exactly as the contract specifies.
- Important headers such as `Content-Type`, `Location`, and `Retry-After` must be checked when logic depends on them.
- Unused fields should be ignored if the contract allows compatible extensions.

When using Pact or similar tools, prefer matchers by type, pattern, or business condition rather than hardcoding every sample value. Sample data should still be concrete and readable, while matchers define the contract's flexibility.

## 10. Managing Versions and Compatible Changes

One provider may serve multiple consumers or multiple consumer versions. API changes should be classified by impact:

| Change | Usually Backward-Compatible? | Notes |
|---|---|---|
| Adding an optional response field | Yes, if consumer ignores unknown fields | Check schema and parser |
| Adding a required request field | Usually no | Old consumers do not send the new field |
| Removing or renaming a response field | No | Existing consumers may break |
| Changing a field's type | Usually no | For example, integer to string |
| Changing a field's meaning while keeping name/type | Can break semantics | Schema tests alone fail to catch this |
| Changing status codes or error structure | Can break consumers | Check error mapping and retry behavior |
| Changing pagination or sorting rules | Can break consumers | Requires semantic and ordering tests |

Do not rely solely on version strings to judge compatibility. Run provider verification against all supported consumer contracts. A change should only be deployed once required consumers have verified it or have a corresponding upgrade plan.

## 11. Verifying in Sandboxes and Real Environments

Contract tests against a provider running in a test harness are usually faster and more stable than calling a real external service. Still, certain risks appear only in an integrated environment: credentials, TLS, DNS, proxies, rate limits, endpoint configurations, or version mismatches.

Therefore, you can organize multiple layers:

1. **Unit tests:** consumer logic with in-memory stubs.
2. **Consumer contract tests:** requests/responses required by the consumer.
3. **Provider verification:** current provider satisfies published contracts.
4. **Sandbox integration tests:** real adapter calling the provider's sandbox using test credentials and synthetic data.
5. **Staging smoke tests:** verifying a few critical flows after deployment.

Do not run tests dependent on external services in every TDD loop if they make feedback slow or flaky. Place sandbox tests in an appropriate pipeline stage with timeouts, bounded retries, and isolated credential management. Never use production accounts or real customer data in tests.

## 12. Integrating Contract Verification into CI/CD

A pipeline can follow this sequence:

```text
Consumer pull request
        |
        v
Unit tests + Consumer contract tests
        |
        v
Publish contract artifact
        |
        v
Provider verification
        |
        v
Publish verification result
        |
        v
Compatibility check between consumer/provider versions
        |
        v
Deploy per compatibility policy
```

In practice, consumers and providers often have separate pipelines. The consumer publishes contracts; the provider fetches supported contracts and verifies them against its current build. A broker or contract repository tracks versions, verification status, and relationships between releases.

The pipeline should:

- Tie contracts to the exact commit, version, or build.
- Record which provider versions verified each contract.
- Rerun verification when the provider changes or a new consumer contract arrives.
- Block provider deployment if it breaks a supported consumer, unless an approved breaking-change plan is in place.
- Store failure reports with secret-redacted interactions, requests, and responses.
- Distinguish contract failures from test infrastructure failures such as the provider failing to start or an unready database.

Never allow credentials or sensitive payloads into pact artifacts, logs, or CI reports. Contracts should generally use synthetic data.

## 13. TDD Workflow for External Service Integration

A practical workflow can look like this:

1. **Clarify the contract:** identify requests, responses, statuses, headers, errors, and semantic rules the consumer relies on.
2. **Red on the consumer side:** write tests for how the adapter sends requests and interprets responses; confirm tests fail because the behavior is not yet supported.
3. **Green:** implement the minimal adapter so tests with WireMock or contract mocks pass.
4. **Refactor:** improve mapping, timeouts, error handling, and configuration without changing the contract.
5. **Generate/publish the contract:** record interactions the consumer actually needs using a contract testing tool.
6. **Verify the provider:** run contracts against the real provider in a test harness to uncover drift.
7. **Test against a sandbox when needed:** verify authentication, TLS, endpoints, and operational behavior mocks cannot prove.
8. **Keep checks in CI:** run consumer contracts and provider verification for every relevant change.

If provider verification fails, classify the cause: the consumer specified the contract wrongly, the provider has a regression, fixture/provider state is wrong, or the test environment is misconfigured. Never edit a contract to match a broken response without confirming an intentional API change decision.

## 14. Common Mistakes When Contract Testing

| Mistake | Consequence | Improvement |
|---|---|---|
| Testing only consumer mocks | Fails to detect when real provider changes API | Add provider verification |
| Contract specifies entire unnecessary response | Hard for provider to evolve compatibly | Constrain only fields the consumer relies on |
| Testing only JSON schema | Misses semantic changes | Add assertions for business rules |
| Ignoring statuses and headers | Client mishandles errors or pagination | Include key statuses/headers in contract |
| Covering only the happy path | 401, 404, 429, 5xx errors left unprotected | Add error interactions per contract |
| Unversioned or unowned contracts | Hard to know who must verify changes | Track versions, consumer/provider, and update workflow |
| Tests call production services | Risk of real data corruption, cost, and side effects | Use provider test harnesses or sandboxes |
| Retrying without idempotency | Can create duplicate transactions after timeouts | Define idempotency keys and retry policies |
| Artifacts contain tokens or sensitive data | Information leaks via CI | Use synthetic data and scrub logs |

## 15. Contract Verification Checklist

| Question | Sign of Readiness |
|---|---|
| Has the consumer specified the requests it actually needs? | Method, path, query, headers, and body are clear |
| Are expected responses sufficiently detailed? | Status, content type, required fields, and data types are verified |
| Have semantic rules been tested? | Not relying solely on schema or status codes |
| Are key error scenarios covered by tests? | 4xx, 5xx, timeouts, rate limits, and malformed responses are handled |
| Do test doubles reflect the contract? | Stubs are derived from contracts rather than manual guesswork |
| Has the provider verified the contract? | Interactions are replayed against the current provider |
| Have compatibility changes been assessed? | Contracts of supported consumers remain verified |
| Have necessary sandboxes been tested? | Credentials, TLS, and test endpoints work |
| Does CI store proper evidence? | Results are linked to version/build without leaking secrets |

Contract testing bridges the speed of test doubles and the reliability of real services. Consumer tests express what the application needs; provider verification confirms the service actually provides it; sandbox and smoke tests catch operational environment differences. When these layers are maintained within the Red–Green–Refactor cycle, changes on one side are caught early before breaking the other side's integration.
