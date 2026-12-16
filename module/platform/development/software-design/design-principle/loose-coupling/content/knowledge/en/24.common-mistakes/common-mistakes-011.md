# Mocking Every Dependency While Skipping Real Contract Testing

Mocks help control collaborators in unit tests, yet mocking every dependency does not prove real components can collaborate properly. A test can pass because a mock returns exactly what the test expects, while the real adapter hits the wrong HTTP path, serializes the wrong field, misinterprets errors, misuses transaction boundaries, or breaks compatibility with the provider.

In loosely coupled design, components collaborate through explicit contracts. Those contracts cover data structures, business semantics, error conditions, interaction ordering and timing, plus guarantees such as idempotency or consistency where applicable. Unit tests with mocks verify how a component uses a contract; contract tests and integration tests verify both sides actually obey that contract.

The mistake to avoid is treating mocks as the sole evidence across every boundary. Choose the right test level: pure logic tests need no mocks, unit tests substitute dependencies to check behavioral branches, contract tests confirm producers and consumers agree on contracts, and integration tests verify real adapters and infrastructure. Each test type answers a distinct question.

This lesson explains the limits of mock-only testing, how to define testable collaboration contracts, how to design consumer/provider contract tests, how to test adapters against appropriate real dependencies, and how to build a balanced testing strategy that preserves loose coupling while catching integration bugs.

## 1. Mock-Only Testing Creates a False Sense of Security

### 1.1. Mocks Verify Test Expectations, Not Real Implementations

Suppose Checkout invokes a port:

~~~ts
interface PaymentGateway {
  authorize(input: {
    orderId: string;
    amountMinorUnits: number;
    idempotencyKey: string;
  }): Promise<{
    transactionId: string;
    status: "AUTHORIZED" | "DECLINED";
  }>;
}
~~~

A unit test can mock the port and return success:

~~~ts
const payment: PaymentGateway = {
  authorize: vi.fn().mockResolvedValue({
    transactionId: "txn-42",
    status: "AUTHORIZED",
  }),
};

const result = await checkout.execute(order);

expect(result.status).toBe("CONFIRMED");
~~~

This test proves Checkout handles an `AUTHORIZED` outcome properly. It does not prove `PaymentAdapter`:

- Sends the right endpoint and HTTP method.
- Formats `amount` in minor units.
- Passes the idempotency key in the expected header.
- Parses the right response fields.
- Maps provider statuses to internal statuses accurately.
- Classifies timeouts, rate limits, and declines properly.
- Works with the active provider API version.

If the adapter sends `amount` instead of `amount_minor`, Checkout's mocked unit test still passes because the adapter never ran.

### 1.2. Mocks Can Replicate the Exact Same Wrong Assumptions

When tests and production code share a flawed assumption, tests stay green while production fails.

For example:

- Production code expects `transaction_id` in the response.
- The mock also returns `transaction_id`.
- The real provider returns `id`.
- The adapter lacks contract tests to catch the mapping mismatch.

Mocks are not independent of the test author's assumptions. When test doubles encode the same misunderstanding as the implementation, both agree with each other while failing against the real system.

### 1.3. Mocking Every Dependency Leaves Boundaries Unverified

A test mocking the repository, HTTP client, serializer, message publisher, and database transaction checks orchestration logic without verifying whether any adapter implements its protocol accurately.

The most critical boundaries are where two independent implementations must agree on the same contract:

- Application and persistence adapter.
- Consumer and HTTP provider.
- Producer and message consumer.
- Application and payment, email, or cloud provider.
- One module and another module's public API.

When tests replace both sides with mocks, the real contract remains untested.

### 1.4. Signs a Testing Strategy Over-Relies on Mocks

| Sign | Risk |
|---|---|
| Every test mocks repositories and clients | Zero proof that real queries or mappings work |
| Adapters are tested only with mocked HTTP clients | Actual wire requests/responses may be wrong |
| Consumers mock internal producers | Cross-service contract goes unverified |
| Tests assert only method call counts | Wrong semantics and payloads slip through |
| Mocks return domain-shaped objects instead of wire formats | Serialization bugs stay hidden |
| No tests run against real/testcontainer databases or brokers | Transactions, schemas, and delivery semantics go unverified |
| Provider schema changes while consumer tests stay green | Contract verification is missing from the workflow |
| Tests require updating mocks on every implementation edit | Tests are locked onto internal details |

Having many mocks is not automatically wrong. The question is whether tests provide real evidence at the boundaries they claim to guard.

## 2. Distinguishing Types of Tests

### 2.1. Unit Tests

Unit tests verify small units of logic, often isolating swappable dependencies.

Well suited for testing:

- Business rules.
- Validation and state transitions.
- How use cases react to success or failure outcomes.
- Retry/fallback decisions at application boundaries.
- Edge branches hard to reproduce against real systems.

Unit tests should not claim to prove real databases, HTTP providers, or brokers work when those dependencies are mocked.

### 2.2. Integration Tests

Integration tests verify multiple real components working together across a boundary:

- Repositories with a database.
- HTTP adapters with a test server.
- Message publishers/consumers with a broker.
- Serializers with schemas and payloads.
- Application services wired with adapters in the composition root.

Integration tests can use testcontainers or isolated test services. Their goal is verifying connectivity, mapping, transactions, serialization, and real integration semantics.

### 2.3. Contract Tests

Contract tests verify that two sides adhere to a published contract.

A contract can specify:

- Request method, path, headers, and body.
- Response status, schema, and semantics.
- Message topic, envelope, key, and payload.
- Required/optional fields and compatibility rules.
- Error codes and error classification.
- Idempotency, ordering, or acknowledgment semantics where applicable.

Contract tests do not require booting the entire system. They focus tightly on the contract between consumer and provider, or between an adapter and the protocol it implements.

### 2.4. End-to-End Tests

End-to-end tests exercise a user or business flow across multiple integrated layers.

They are valuable for critical flows, yet slower and harder to diagnose than unit, contract, and integration tests. Never rely on E2E tests to replace lower-level boundary tests.

### 2.5. Choosing the Right Test Type by Question

| Question to Answer | Appropriate Test Type |
|---|---|
| Is the total calculation rule right? | Unit test, usually without mocks |
| How does the use case handle payment declines? | Unit test with stub/mock port |
| Does the adapter construct valid HTTP requests? | Adapter contract/integration test |
| Does the consumer send requests the provider supports? | Consumer-driven contract test |
| Does the provider still satisfy contracts consumers use? | Provider contract verification |
| Are SQL, transactions, and mappings right? | Database integration test |
| Are messages serialized and consumed with matching schemas? | Contract test and broker integration test |
| Does the core checkout flow work end to end? | Selected E2E tests |

## 3. Identifying the Contract to Test

### 3.1. Contracts Are More Than Type Definitions

Two sides can share a TypeScript interface yet still fail to interoperate at runtime. Compile-time interfaces do not capture the entire protocol.

An HTTP contract must consider:

- Method and path.
- Query parameters and headers.
- Authentication scopes.
- Request/response bodies.
- Status codes.
- Content types and encodings.
- Timeout and retry semantics.
- Error responses.
- Pagination, sorting, and filtering.
- Versioning and backward compatibility.

An event contract must consider:

- Event name/type and version.
- Event ID and correlation/causation IDs.
- Producer identity.
- Payload schema and field semantics.
- Partition keys or ordering assumptions.
- Delivery/acknowledgment semantics.
- Duplicate handling and idempotency.
- Retry, dead-letter, and replay behavior.

### 3.2. Test Semantics, Not Just Schemas

Two responses can match the same schema yet carry opposite meanings.

For example, `status: ACCEPTED` might mean:

- Provider received the request.
- Transaction was authorized.
- Transaction was captured.
- Job was queued for later execution.

If the consumer interprets `ACCEPTED` as `COMPLETED` while the provider means merely queued, the contract is broken despite valid schemas.

Contracts must specify status meanings and when consumers may treat an operation as complete.

### 3.3. Error Classification Is Part of the Contract

Payment example:

| Provider Result | Internal Meaning | Behavior |
|---|---|---|
| Approved | Authorized | Continue workflow |
| Declined | Business rejection | Do not auto-retry like a network error |
| Timeout | Unknown whether provider processed it | Reconcile or idempotent retry |
| Rate limited | Temporarily throttled | Back off per policy |
| Unauthorized | Invalid credentials or permissions | Report configuration/security failure |
| Invalid request | Request violated contract | Fix mapping/input; do not blind-retry |

Mocks can simulate each error to test application behavior. Contract/integration tests must verify the adapter maps real responses or canonical fixtures into the right internal error categories.

### 3.4. Assign Contract Ownership

Contracts need owners:

- Producers own the schemas or APIs they publish.
- Consumers own their usage expectations.
- Adapter owners handle translating external protocols to internal ports.
- Platform/API governance can manage shared versioning rules.

Do not let a contract exist solely inside unit-test mocks without a reviewed, versioned source of truth.

## 4. Consumer-Driven Contract Testing

### 4.1. Consumers Describe How They Use the Provider

Consumer-driven contract testing starts from the consumer's real expectations. Consumers record the requests and responses they rely on, and the provider verifies that its implementation satisfies those interactions.

For example, Checkout only needs to query authorization status:

~~~ts
type AuthorizationResponse = {
  transactionId: string;
  status: "AUTHORIZED" | "DECLINED";
};

interface PaymentProviderClient {
  getAuthorization(
    transactionId: string,
  ): Promise<AuthorizationResponse>;
}
~~~

The contract specifies concrete requests and the minimal response fields Checkout relies on. There is no need to demand full internal objects if the consumer uses only two fields.

### 4.2. Example Request/Response Contract

A simple contract description might look like:

~~~json
{
  "consumer": "checkout-service",
  "provider": "payment-service",
  "interaction": {
    "description": "Read authorization status",
    "request": {
      "method": "GET",
      "path": "/authorizations/txn-42"
    },
    "response": {
      "status": 200,
      "body": {
        "transactionId": "txn-42",
        "status": "AUTHORIZED"
      }
    }
  }
}
~~~

This illustrates contract structure rather than prescribing one tool format. Production contracts need matchers for dynamic values, optional fields, and ignored extra fields.

### 4.3. Provider Verification

The provider runs contract verification against its real implementation. Verification checks:

- Requests route properly.
- Response status and schema fulfill the contract.
- Fields preserve intended semantics.
- Provider state or fixtures are seeded properly.
- Error interactions behave as published.

Provider verification should never run purely against a mock provider generated from the same contract without testing real code. If both consumer and provider tests hit the same stub, both can pass while the real server fails.

### 4.4. Managing Multiple Consumers

One provider often serves multiple consumers with different needs. A contract broker or repository can store contracts and versions per consumer.

Providers need visibility into:

- Which consumers use the contract.
- Which consumer versions are running or supported.
- Which contracts are current vs. deprecated.
- Which changes would break older consumers.
- When legacy contracts can safely retire.

Do not keep old contracts forever once consumers are gone—yet never drop one simply because a newer consumer deployed to one environment.

### 4.5. When Does Consumer-Driven Contract Testing Fit?

It fits well when:

- Separate teams develop producers and consumers independently.
- API/event contracts change frequently.
- Consumers use small subsets of a provider's API.
- Backward compatibility must be verified before releases.
- Full-system E2E suites are too slow or flaky.

It does not replace integration tests for internal provider behavior or semantics requiring real databases or brokers.

## 5. Provider-Owned Contracts and Schema-First Testing

### 5.1. Providers Publish Schemas or API Specifications

Many systems use OpenAPI for HTTP APIs or AsyncAPI/schema registries for events. Providers publish contracts, and consumers generate clients, validate payloads, or run compatibility checks.

Example OpenAPI snippet:

~~~yaml
paths:
  /authorizations/{transactionId}:
    get:
      operationId: getAuthorization
      parameters:
        - name: transactionId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Authorization status
          content:
            application/json:
              schema:
                type: object
                required:
                  - transactionId
                  - status
                properties:
                  transactionId:
                    type: string
                  status:
                    type: string
                    enum:
                      - AUTHORIZED
                      - DECLINED
~~~

Schema-first workflows give providers a reviewed contract source and let consumers validate payloads. Still, schemas rarely express full business semantics, timeouts, idempotency, or consistency guarantees—document and test those explicitly as well.

### 5.2. Compatibility Checks

When a schema changes, check:

- Did a new required field break older consumers?
- Was a field deleted or changed in type?
- Was an enum value added that older consumers cannot handle?
- Were status codes or error semantics altered?
- Did defaults, units, or time zones change?
- Did pagination or ordering change?

A change can remain structurally compatible while breaking behavior. For example, keeping `amount` as a number while changing units from minor units to major units is a breaking semantic change.

### 5.3. Forward and Backward Compatibility

During rollouts, mixed versions can run simultaneously:

- New producer with old consumer.
- Old producer with new consumer.
- Two producer/consumer versions running side by side.
- Consumer rolling back after the producer upgraded.

Define which pairs must stay compatible during the compatibility window. Never assume producer and consumer deploy atomically.

## 6. Testing Adapters Instead of Mocking Adapter Implementations

### 6.1. Test HTTP Adapters with a Test Server

HTTP adapters should execute real requests against a test server or mock server at the network boundary. Tests inspect sent requests and supply protocol-accurate responses.

Example using an HTTP test server:

~~~ts
it("maps authorization request and response", async () => {
  const server = createTestHttpServer({
    method: "POST",
    path: "/v1/authorizations",
    expectedHeaders: {
      "Idempotency-Key": "order-42",
    },
    response: {
      status: 200,
      body: {
        id: "txn-42",
        state: "approved",
      },
    },
  });

  const adapter = new HttpPaymentAdapter(server.baseUrl);

  const result = await adapter.authorize({
    orderId: "order-42",
    amountMinorUnits: 12500,
    idempotencyKey: "order-42",
  });

  expect(server.lastRequest.body).toEqual({
    order_id: "order-42",
    amount_minor: 12500,
  });

  expect(result).toEqual({
    transactionId: "txn-42",
    status: "AUTHORIZED",
  });
});
~~~

`createTestHttpServer` is illustrative here; use your framework's test or mock HTTP server. The key point is executing the real adapter code rather than mocking the `authorize` method being tested.

### 6.2. Verify Error Mapping

Include tests for key failure responses:

- `400`/`422`: invalid request or validation errors.
- `401`/`403`: invalid credentials or permissions.
- `404`: resource not found.
- `409`: conflict or idempotency conflict.
- `429`: rate limiting.
- `5xx`: provider failures.
- Timeouts or connection resets.
- Response bodies missing fields or containing wrong types.

You do not need separate tests for every HTTP status sharing identical semantics, yet every error category relied upon by application logic must be verified.

### 6.3. Test Serialization and Deserialization

Adapters must verify bidirectional mapping:

- Internal models to wire format.
- Wire responses to internal results.
- Distinct meanings of null, absent, and empty values.
- Timestamps, time zones, and numeric precision.
- Unrecognized enum values.
- Ignored new fields.
- Encodings and content types.

Testing objects before serialization misses JSON naming bugs and serializer misconfigurations.

### 6.4. Do Not Mock the HTTP Client and Claim the Adapter Is Tested

Mocking an HTTP client can help unit-test retry or timeout wrapper branches. Yet if every adapter test mocks `client.post()` and returns internal response objects, serialization and HTTP protocol handling remain unverified.

Ensure at least one adapter test suite runs real adapter code through a test server or provider contract.

## 7. Integration Tests with Databases and Message Brokers

### 7.1. Repositories Need Verification Against a Real Database

Mocking a repository confirms the use case calls `save`, yet proves nothing about:

- SQL or ORM mapping accuracy.
- Constraints and indexes working properly.
- Transaction rollbacks behaving accurately.
- Locking and concurrency semantics.
- Migration compatibility.
- Query pagination and sorting.

Integration tests can use ephemeral databases or Testcontainers for isolated environments, running migrations and verifying critical behavior.

Not every unit test needs a database—reserve database integration tests for persistence-dependent semantics.

### 7.2. Transaction Boundaries Must Be Verified

If an application persists an `Order` and an Outbox Event in the same transaction, mocking two repositories independently fails to prove they commit or roll back atomically.

Integration tests should verify:

- Both writes commit together on success.
- When writing the outbox fails, the order transaction rolls back per contract.
- Events are never published before transaction commit.
- Retries with idempotency keys avoid duplicate events.
- Consumers can process stored events after process restarts.

### 7.3. Message Contracts and Broker Semantics

A mocked event publisher verifies `publish(event)` was called. It does not prove messages serialize accurately, route to the right key, or arrive with payloads consumers expect.

Tests should cover:

- Accurate topics, exchanges, and queues.
- Schemas and content types.
- Partition and routing keys.
- Ack/nack behavior.
- Duplicate delivery.
- Retries and dead-letter queues.
- Ordering assumptions.
- Consumer idempotency.
- Replay and schema evolution.

Use a test broker instance or testcontainer to verify integration, paired with contract tests verifying producer/consumer schema agreement.

## 8. Choosing the Right Test Double Level

### 8.1. Stubs and Fakes for Unit Tests

Stubs return canned answers; fakes provide working lightweight implementations. An in-memory repository works well for testing use cases that store and read state.

Use fakes when their semantics match the contract closely enough. When transaction isolation or uniqueness constraints matter, fakes cannot replace database integration tests.

### 8.2. Port Mocks for Verifying Caller Decisions

Mocks work well to check whether a caller sends the right command or skips calling a dependency when rejecting invalid input.

Example:

~~~ts
const authorize = vi.fn();

const payment: PaymentGateway = { authorize };

await expect(
  checkout.execute(invalidOrder),
).rejects.toThrow("Order is invalid");

expect(authorize).not.toHaveBeenCalled();
~~~

This test protects an explicit decision: invalid orders must not reach payment. It does not replace adapter testing.

### 8.3. Do Not Mock Private Classes Just to Verify Internal Structure

If a class is internal to a module and does not represent a boundary, use the real implementation in module unit tests. Mocking private helpers couples tests to internal implementation details.

Extract abstractions only when they express meaningful capabilities or change boundaries—never solely to create mock injection points.

### 8.4. Use Controlled Test Data Builders

Builders construct valid test data without mocking sprawling object graphs. Builders must produce objects conforming to current contracts without hiding mandatory fields.

Maintain separate builders/factories for domain fixtures and wire payloads. Never reuse one object as both domain entity and JSON payload when mapping between them needs testing.

## 9. A Balanced Boundary-Driven Test Strategy

A sound strategy layers test coverage:

~~~mermaid
flowchart TD
    UNIT[Unit tests: domain and use cases] --> CONTRACT[Contract tests: producer/consumer]
    CONTRACT --> INTEGRATION[Integration tests: adapters and infrastructure]
    INTEGRATION --> E2E[Selected end-to-end flows]
~~~

### 9.1. Domain Unit Tests

- No mocks needed for pure logic.
- Verify invariants and state transitions.
- Use clear inputs and outputs.
- Independent of databases, HTTP, or frameworks.

### 9.2. Application Use-Case Tests

- Use fakes for simple internal collaborators.
- Mock outbound ports when testing interactions or error paths.
- Verify business outcomes and meaningful step ordering.
- Avoid mocking private classes and helpers.

### 9.3. Contract Tests

- Verify consumer request/response expectations.
- Verify providers against real implementations.
- Check schema compatibility and error semantics.
- Run in CI before publishing contract changes.

### 9.4. Integration Tests

- Run real adapters against databases, brokers, or test servers.
- Verify serialization, transactions, routing, and connectivity.
- Use ephemeral environments to avoid shared developer state.
- Seed and clean up test data predictably.

### 9.5. Selective E2E Tests

- Pick high-value business flows.
- Use dedicated test data and stable environments.
- Keep suite size small for fast diagnosis.
- Never use E2E tests to cover minor error branches better handled by unit/contract tests.

## 10. Making Integration Tests Reliable

### 10.1. Reproducible Test Environments

Reliable integration tests require:

- Pinned dependency versions.
- Executed migrations or schema setups.
- Least-privilege test credentials.
- Isolation from data left by earlier tests.
- Cleanups or isolated namespaces.
- Timeouts and diagnostic logs.
- Zero reliance on production endpoints or production secrets.

### 10.2. Avoid Order-Dependent Tests

Each test should create its own data or use managed fixtures. Never assume an earlier test created a customer, order, or topic.

When shared seed data is necessary, make seeding idempotent and versioned. Never let tests pass only when executed in a fixed sequence.

### 10.3. Managing External Providers

Calling third-party sandboxes on every pull request is often impractical. Combine:

- Contract tests against provider specifications.
- Adapter integration tests against protocol-faithful mock servers.
- Scheduled smoke tests against real sandboxes.
- Targeted manual/approval checks ahead of major releases.

Mock servers must track managed contracts rather than drifting into unverified custom implementations.

### 10.4. Treat Flaky Tests as Test Design Bugs

Tests sensitive to network timing, clocks, randomness, or shared state become flaky. Do not hide flakiness behind blind retries.

Diagnose root causes:

- Race conditions.
- Shared test data.
- Uncontrolled clocks.
- Missing waits for eventual consistency.
- Incomplete cleanup.
- Unstable external dependencies.
- Short or missing overall deadlines.

Inject clock abstractions in unit tests and poll conditions with deadlines in integration tests. Avoid long fixed sleeps wherever explicit condition checks work.

## 11. Testing Backward Compatibility and Contract Changes

### 11.1. Additive Changes

Adding optional fields or new endpoints stays compatible when old consumers ignore unknown fields and old producers do not require new fields from old consumers.

Verify:

- Old consumer against new provider.
- New consumer against old provider when required by the compatibility window.
- Serializers/deserializers ignoring or preserving unknown fields as specified.
- Defaults and semantics of added fields.

### 11.2. Breaking Changes

Changes that break contracts include:

- Deleting or renaming required fields.
- Changing data types.
- Changing units of measurement.
- Changing enum values or status semantics.
- Altering endpoints, auth scopes, or error codes.
- Changing ordering or idempotency guarantees.
- Changing event keys or partition strategies.

Use versioning, deprecation windows, or expand-and-contract migrations. Providers should verify all supported consumer contracts before retiring legacy APIs.

### 11.3. Consumer-Driven Contracts Do Not Replace Governance

Contract tests validate known consumers, yet cannot enforce system-wide compatibility policy alone. Assign owners, versioning rules, deprecation schedules, and change notifications.

If a consumer never registers a contract or skips CI checks, providers can still break unmanaged consumers.

## 12. Process for Moving from Mock-Only to Real Contract Testing

When a module relies heavily on mocks and lacks boundary tests, improve step by step:

1. **Inventory boundaries:** HTTP, database, broker, filesystem, and cross-module APIs.
2. **Audit existing mocks:** separate mocks standing in for real boundaries from mocks hiding internal details.
3. **Prioritize risk:** target adapters with critical mappings, transactions, or semantics first.
4. **Define contracts:** document requests/responses, event schemas, errors, and compatibility rules.
5. **Add consumer/provider tests:** apply contract testing or schema validation.
6. **Test real adapters:** run adapters against test servers, databases, or test brokers.
7. **Keep unit tests focused:** keep mocks for business branches and hard-to-trigger failures.
8. **Add CI gates:** run contract verification and integration tests on boundary edits.
9. **Test version pairs:** verify producer/consumer compatibility within rollout windows.
10. **Monitor production:** watch contract errors, serialization issues, timeouts, and consumer lag.
11. **Prune redundant mocks:** remove tests asserting purely internal details once boundary coverage is in place.
12. **Re-measure reliability:** track escaped production defects, test flakiness, and triage time.

Do not swap every mock at once. Start with one high-risk boundary and establish real evidence before moving to the next.

## 13. Common Mistakes

### 13.1. Treating Passing Unit Tests as Proof of Integration

Unit tests verify only the scope executed. When adapters are mocked, protocol and infrastructure behavior remain untested.

### 13.2. Mocking Providers with Internal Shapes

Fixtures should reflect real wire formats. Do not return domain objects directly when production must parse JSON or message envelopes.

### 13.3. Writing Consumer Contracts Without Running Provider Verification

Consumer contracts deliver partial protection if providers never verify real implementations against them.

### 13.4. Testing Only Field Shapes While Ignoring Semantics

Matching schemas still cause severe bugs when units change, statuses shift meaning, or acknowledgments are misinterpreted.

### 13.5. Using E2E Tests for Everything

Heavy E2E suites slow pipelines and obscure root causes. Distribute tests across boundaries based on risk.

### 13.6. Running Testcontainers Without Checking Production Config

Test databases and brokers may differ in version or settings from production. Document versions and verify settings affecting semantics.

### 13.7. Testing Only the Happy Path

Contracts must cover error responses, timeouts, duplicates, invalid payloads, and compatibility. Happy paths alone leave fragile boundaries exposed.

### 13.8. Letting Mock Servers Drift from Providers

Hand-rolled mock servers gradually diverge from real APIs. Tie fixtures to managed contracts, verify providers, and run periodic smoke checks.

## 14. Contract and Boundary Testing Checklist

- [ ] Are tests verifying real behavior rather than repeating mock assumptions?
- [ ] Have all critical dependencies been mapped to clear boundaries?
- [ ] Do internal ports declare explicit contracts for inputs, outputs, and errors?
- [ ] Do adapters run real implementation code against test servers or real test infrastructure?
- [ ] Are request paths, methods, headers, payloads, and serialization verified?
- [ ] Are response mappings, statuses, null/absent fields, and error semantics verified?
- [ ] Do producers and consumers have contract tests or schema compatibility checks?
- [ ] Does provider verification execute against real provider code?
- [ ] Are version pairs verified across the compatibility window?
- [ ] Do database tests verify mapping, transactions, constraints, and migrations?
- [ ] Do broker tests verify routing, acknowledgments, duplicates, and retries?
- [ ] Are timeouts, rate limits, invalid payloads, and unavailable providers tested?
- [ ] Are test data, environments, and cleanup reproducible?
- [ ] Does CI run boundary tests before releasing?
- [ ] Are mocks confined to isolating behavior rather than replacing all integration evidence?

**Conclusion:** Mocking every dependency makes unit tests fast and controllable, yet does not prove real implementations interoperate. Define contracts at every boundary, use unit tests for business logic and caller decisions, contract tests for producers and consumers, integration tests for adapters and infrastructure, and selective E2E flows for critical journeys. Mocks still belong at outbound ports and controlled failure branches; what to avoid is treating mocks as sole proof for systems collaborating over APIs, databases, or message brokers. When contracts are verified on both sides, modules can evolve implementations independently while preserving reliable collaboration.
