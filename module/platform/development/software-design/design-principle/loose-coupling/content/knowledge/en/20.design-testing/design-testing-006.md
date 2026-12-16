# Contract Testing Between Provider and Consumer

## Objective

In an architecture with multiple components, a consumer uses capabilities provided by a provider through an API, message, or event. Both sides may be developed and deployed independently, yet they still must agree on what is sent, what is returned, what the data means, and how errors are handled. A seemingly small change in the provider can break the consumer if the collaboration contract is not tested.

Contract testing verifies that the provider meets the expectations the consumer actually relies on. The consumer describes how it uses the contract; the provider runs tests to confirm it still satisfies those expectations. As a result, teams can catch incompatible changes before deployment without spinning up the entire system on every check.

Contract tests focus on the boundary between two components. They help keep APIs and schemas stable according to actual usage, reduce dependence on implementation details, and support independent service releases. However, they do not prove that all business logic is correct, that the system runs well under heavy load, or that every service integrates properly in production.

After this lesson, you can:

- Explain what makes up a contract between provider and consumer.
- Distinguish contract testing from unit tests, integration tests, and end-to-end tests.
- Identify the minimal expectations a consumer genuinely needs.
- Build contracts for synchronous APIs and asynchronous messages.
- Verify that a provider satisfies contracts using provider states and test data.
- Integrate contract verification into CI and manage version compatibility.
- Handle breaking changes, deprecation, and multiple consumers sharing one provider.
- Recognize the limits of contract testing and complement it with appropriate test types.

## 1. A Contract Is a Collaboration Boundary

A collaboration contract describes what two components commit to one another. For an HTTP API, a contract may include:

- Request method and path.
- Headers, query parameters, and body data types.
- HTTP status codes that may be returned.
- Response structure and field meanings.
- Authentication, authorization, and error rules.
- Semantics such as currency units, time zones, nullability, and ordering.
- Compatibility constraints across versions.

For messages or events, the contract also describes event type, schema, metadata, delivery semantics, partition key, ordering, and how consumers handle duplicate messages.

For example, Reporting Service is a consumer of Order Service:

~~~mermaid
flowchart LR
    C[Reporting consumer] -->|GET /orders/{id}| P[Order provider]
    P -->|Order response| C
    C -. publishes expectations .-> K[Contract]
    P -. verifies .-> K
~~~

The consumer needs order details to display reports. It does not need to know whether the provider uses JPA, PostgreSQL, caching, or which framework. Contract tests should check what the consumer observes across the boundary, not the provider's internal repository classes.

A good contract clearly expresses which parts are commitments and which can change. For instance, a consumer may depend on `orderId` and `total`, while not depending on JSON field order or an unpublished debug attribute.

## 2. Distinguishing Contract Testing from Other Test Types

Different test types serve distinct goals and complement one another:

| Test type | Scope | Main question |
|---|---|---|
| Unit test | A function or class | Is the isolated logic correct? |
| Integration test | A component with real or near-real infrastructure | Does the adapter communicate properly with the database, broker, or framework? |
| Contract test | Provider-consumer boundary | Does the provider meet consumer expectations? |
| End-to-end test | Multiple components in a realistic flow | Does a user journey complete? |
| Schema compatibility test | Schema versions | Is the new schema compatible with old consumers or existing data? |

Contract tests are typically faster and more stable than large end-to-end tests because they test one contract at one boundary. Yet they do not replace end-to-end tests for critical business flows.

For example, a contract test can verify that Order Service returns the expected response structure. It does not prove that placing an order deducted inventory, captured payment, and posted ledger entries in the right order. Those rules require appropriate unit, integration, or end-to-end tests.

## 3. Consumers Describe the Expectations They Actually Use

In consumer-driven contract testing, the consumer generates a contract from the requests and responses it needs. Expectations should be minimal and intentional.

Suppose Reporting Service calls the API:

~~~http
GET /orders/O-1042
Accept: application/json
~~~

The consumer only uses the order ID, status, and total:

~~~json
{
  "orderId": "O-1042",
  "status": "PLACED",
  "total": {
    "amount": 250000,
    "currency": "VND"
  }
}
~~~

An appropriate contract verifies:

- The request uses `GET` and the expected path.
- The provider returns status `200` for an existing order.
- The response contains `orderId`, `status`, and `total`.
- `total.amount` is a number and `total.currency` is a string per the published schema.
- Values carry meaning according to the agreed semantics.

Do not include every field the provider might return in the contract if the consumer does not use them. If a contract requires unrelated internal fields, the provider becomes locked to its current structure with no benefit to the consumer.

Conversely, do not test too loosely. If the consumer needs `currency` to interpret `total`, merely asserting that `total` is any object misses an essential part of the contract.

### 3.1. Concrete Expectations and Matchers

A contract can use fixed sample values or matchers based on data type and format.

- Fixed values are useful when the value has semantic significance, e.g., `status` must be `PLACED`.
- Type matchers are useful when an ID can vary while always being a string.
- Format matchers are useful when timestamps must follow ISO-8601.
- Collection matchers are useful when the consumer only needs an element matching a condition, rather than relying on full ordering.

Use broad matchers only when the consumer genuinely accepts any value of that type. If the consumer supports only a specific set of statuses, the contract should reflect the valid status set.

## 4. Consumer Tests Generate Contracts from Usage

A consumer test workflow typically includes:

1. Construct an example request that the consumer actually sends.
2. Declare the minimal response the consumer needs.
3. Run the consumer adapter or client against the mock provider created by the contract tool.
4. Assert that the consumer handles the response and errors as expected.
5. Export the contract artifact for the provider to verify.

Illustrative example in Java, simplified in contract DSL style:

~~~java
@Pact(consumer = "reporting-service", provider = "order-service")
RequestResponsePact orderDetails(PactDslWithProvider builder) {
    return builder
        .given("an order with id O-1042 exists")
        .uponReceiving("a request for order details")
        .path("/orders/O-1042")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(newJsonBody(o -> {
            o.stringType("orderId", "O-1042");
            o.stringValue("status", "PLACED");
            o.object("total", total -> {
                total.numberType("amount", 250000);
                total.stringValue("currency", "VND");
            });
        }))
        .toPact();
}
~~~

This is a conceptual example; exact syntax depends on the library and version. What matters is that the contract reflects the consumer's requests/responses and does not tie the provider to an internal implementation.

Consumer tests should also confirm that the client maps data properly into consumer types. If the contract passes while the consumer parser still fails due to wrong mapping, consumer-side tests will catch it.

## 5. Provider Verification Confirms Ability to Satisfy the Contract

Provider verification runs the consumer-published contract against the real provider at the application or adapter level. The tool typically starts the provider in test mode, sets up required data, and sends the requests described in the contract.

The provider must verify:

- The endpoint and method exist.
- Response status and headers are right.
- Body satisfies schema and matchers.
- Required fields are present.
- Value semantics are accurate under the configured data state.
- Errors are returned per contract when corresponding conditions occur.

For instance, provider verification can call the Order Service endpoint after creating a fixture for order `O-1042`. The test confirms the response has status `PLACED` and total matching the created data.

Do not mock controllers or repositories so heavily that tests bypass the application layers that need verification. Provider verification must exercise enough of the execution path to verify the public contract, without necessarily starting every production service.

## 6. Provider States Prepare Test Conditions

A contract often describes scenarios such as:

- An order exists.
- An order does not exist.
- The caller lacks access permissions.
- The order has been cancelled.
- A product is no longer available.

A provider state is a way to set up the condition to verify each interaction. It should not be treated as a new production API.

Illustrative example:

~~~java
@State("an order with id O-1042 exists")
void orderExists() {
    repository.save(samplePlacedOrder("O-1042"));
}

@State("an order with id O-4040 does not exist")
void orderDoesNotExist() {
    repository.deleteById("O-4040");
}
~~~

Each provider state must:

- Create deterministic, isolated data.
- Be independent of test execution order.
- Be repeatable.
- Clean up data or use a dedicated test database.
- Set up the genuinely necessary business conditions.

Avoid using production data or an uncontrolled shared environment. Tests become flaky if state lingers from a previous run or another test modifies the same data.

## 7. Testing Error Responses and Boundary Conditions

Consumers often test only the happy path, yet errors are also part of the contract. For example:

| Scenario | Outcome to agree on |
|---|---|
| Order exists | `200` with published representation |
| Order does not exist | `404` per API convention |
| Missing authentication | `401` |
| Insufficient permissions | `403` |
| Malformed request | `400` or `422` per convention |
| Provider temporarily unavailable | `5xx` or transport error per contract |

The consumer needs to know how it should react to each outcome. The provider must maintain stable semantics—not switching `404` to `200` with an empty body if the consumer relies on `404` to distinguish nonexistence.

You do not need to include every technical error code in every consumer's contract. Describe only the cases the consumer needs to handle. However, errors affecting business flow or retry behavior should be clearly defined.

## 8. Contracts for Asynchronous APIs and Events

Contract testing is not limited to HTTP. For messages or events, a contract can specify:

- Event type and schema version.
- Field names and data types.
- Required fields, optional fields, and default values.
- Metadata such as `eventId`, `occurredAt`, `aggregateVersion`.
- Partition key or routing key if ordering matters.
- Compatibility rules and how unknown fields are handled.

Example event:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "eventId": "evt-901",
  "occurredAt": "2026-12-11T10:00:00Z",
  "payload": {
    "orderId": "O-1042",
    "total": {
      "amount": 250000,
      "currency": "VND"
    }
  }
}
~~~

An Analytics consumer might only use `orderId` and `total`. A Notification consumer might need `orderId` and `customerContact`. If each consumer has different needs, contracts should reflect the exact fields each consumer relies on or a shared published event schema with clear compatibility rules.

For events, verify both producer serialization and consumer deserialization. A schema registry can help verify schema compatibility, but does not automatically validate business semantics or consumer processing logic.

## 9. Managing Multiple Consumers of the Same Provider

A single provider can serve multiple consumers with differing expectations. A change safe for consumer A is not necessarily safe for consumer B.

For example:

| Consumer | Fields used | Purpose |
|---|---|---|
| Reporting | `orderId`, `status`, `total` | Order reporting |
| Notification | `orderId`, `customerContact` | Sending confirmations |
| Analytics | `total`, `currency`, `occurredAt` | Revenue aggregation |
| Fulfillment | `orderId`, `deliveryAddress`, `lines` | Preparing shipments |

The provider needs visibility into which contracts are supported. Each consumer should publish only the expectations it needs. When the provider changes, CI can run all active contracts to detect affected consumers.

Manage the contract lifecycle:

- Who owns each contract and consumer?
- Which contracts are still deployed?
- Which consumer versions are currently running?
- When can an old contract be retired?
- How long does the provider support parallel versions?

Unused contracts should be retired in a controlled manner. Keeping contracts forever for decommissioned consumers traps the provider in historical constraints that no longer provide value.

## 10. Integrating Contract Verification into CI/CD

Contract tests deliver greatest value when run automatically before changes are deployed.

A typical pipeline:

~~~mermaid
flowchart TD
    A[Consumer change] --> B[Consumer contract test]
    B --> C[Publish contract artifact]
    C --> D[Provider verification]
    D --> E{All active contracts pass?}
    E -->|Yes| F[Allow compatible deployment]
    E -->|No| G[Block or investigate change]
~~~

The pipeline can be structured as:

1. The consumer runs tests and produces a contract artifact.
2. The artifact is versioned and stored where the provider can access it.
3. The provider build runs verification against active contracts.
4. CI aggregates results by provider version, consumer version, and environment.
5. A deployment gate checks which version combinations must coexist.
6. When a contract changes, teams review impact and rollout plans.

If provider verification only runs against the latest contract, it can miss older consumers still running in production. Identify the set of supported consumer versions and verify the provider against that set.

With many services, a contract broker or artifact repository helps manage versions and query compatibility. Regardless of tooling, establish owners and a contract retirement policy.

## 11. Testing a Version Compatibility Matrix

During rolling deployments, old and new versions of providers/consumers may coexist. Checking only the latest version pair is insufficient.

Example matrix:

| Provider | Consumer | Expectation |
|---|---|---|
| Provider v1 | Consumer v1 | Currently active |
| Provider v2 | Consumer v1 | Must remain compatible during rollout |
| Provider v2 | Consumer v2 | New interaction works |
| Provider v3 | Consumer v1 | May be unsupported after deprecation deadline |
| Provider v3 | Consumer v2 | Must be compatible while within support window |

The actual matrix depends on deployment strategy and version support windows. The goal is knowing exactly which combinations are permitted to run simultaneously.

A breaking change should have a plan:

1. Publish the new contract or new version.
2. Deploy a provider capable of serving both old and new contracts.
3. Upgrade consumers in cohorts.
4. Monitor usage of the old contract.
5. Drop support for the old contract after confirming consumers have migrated.
6. Remove compatibility code in a separate change.

Do not delete an old contract merely because the new consumer passed in staging. You need evidence that supported consumers in production have migrated.

## 12. What Should Contract Tests Verify—and Not Verify?

A good contract test focuses on observable behavior at the boundary:

Should verify:

- Request/response shape and data types.
- Meaningful headers, statuses, and errors.
- Required fields and semantics used by the consumer.
- Serialization/deserialization.
- Schema compatibility rules.
- Important provider states.
- Versioning and deprecation rules if applicable.

Should not use contract tests to verify:

- Internal table structures or repositories unless part of the public contract.
- Individual internal function calls inside the provider.
- Complex business algorithms outside the contract's scope.
- Performance under heavy load.
- Real production availability.
- Complete end-to-end journeys across every service.

An overly tight contract makes the provider hard to refactor. An overly loose contract fails to protect the consumer. Start by asking: what does the consumer need to function properly, and what does the provider commit to?

## 13. Distinguishing Contract Tests from Ordinary Mock Tests

A unit test using mocks can verify that the consumer calls an interface as expected, yet a mock defined independently by the consumer team does not prove the real provider satisfies that interface.

For example, a consumer mock might return a `currency` field even after the provider removed that field. Unit tests still pass because the mock is out of sync with the provider.

Contract testing connects consumer expectations with provider verification through a shared artifact. Both sides gain evidence about the same contract.

Mocks remain useful for unit tests. Contract tests add an independent check between two components. Integration tests verify that adapters work with real technology. Each addresses a different risk.

## 14. Organizing Test Data and Provider Verification Environments

Provider verification needs repeatable data. Options include:

- Dedicated test database.
- Fixtures or factories generating data.
- Transaction rollback where appropriate.
- Test containers for databases or brokers when verifying adapters.
- Stubbing external dependencies outside the contract under test.

Do not let provider verification depend on a shared staging environment used by multiple teams without data isolation. That causes flaky tests, hard-to-reproduce failures, and accidental testing against another team's state.

If the provider needs to call another dependency to return a response, decide the test scope. The Order provider contract may mock the Payment provider if Payment is outside the contract being verified. If the goal is verifying actual integration between the two providers, write a separate integration test.

## 15. Managing Breaking Changes and Deprecation

A change can break a consumer even when the JSON schema remains valid. For example:

- `total` changes from post-discount price to pre-discount price.
- `timestamp` changes from UTC to local time while remaining a string.
- status `CANCELLED` is used instead of `REFUNDED`.
- `404` changes to `200` with an empty body.
- The API begins requiring a new header.
- An event is emitted before commit instead of after commit.

These are semantic changes and must be treated as contract changes.

A deprecation process should include:

1. Announcing the field, endpoint, or event version scheduled for retirement.
2. Notifying consumers and the migration deadline.
3. Measuring usage of the old version.
4. Supporting both in parallel for a reasonable window.
5. Confirming consumers have migrated or have approved exceptions.
6. Removing the old contract and related tests.

Do not rely solely on announcement docs without telemetry. A consumer unknown to the current team might still be running on a schedule or in a partner system.

## 16. Limitations and Risks of Contract Testing

Contract testing can create a false sense of security if scoped or managed poorly.

Limitations include:

- Contracts reflect only declared expectations; if a consumer omits an important field, tests will not catch it automatically.
- Provider verification may use overly simple fixtures that do not reflect real business conditions.
- Contract tests do not verify performance, comprehensive security, or fault tolerance.
- Numerous duplicate contracts slow CI and raise maintenance costs.
- Overly detailed consumer contracts can block provider refactorings.
- Failing to retire old consumers forces the provider to maintain support indefinitely.
- Passing tests do not prove production deployment settings, configuration, DNS, or access permissions are right.

Use contract tests alongside unit, integration, security, performance, and end-to-end tests based on risk. You do not need to run every large test on every commit if the pipeline is staged, but critical compatibility checks must run before deployment.

## 17. Process for Designing and Reviewing a Contract Test

When a consumer begins depending on a provider, follow these steps:

1. **Identify consumer and provider:** specify which side consumes and which owns the contract.
2. **Describe the use case:** why does the consumer call the API or consume the event?
3. **List minimal expectations:** requests, responses, errors, data fields, and semantics.
4. **Create the consumer contract:** generate the artifact from tests of actual consumer usage.
5. **Set up provider states:** create data for success, not-found, and required error cases.
6. **Run provider verification:** confirm the provider satisfies the contract on its real implementation at the appropriate level.
7. **Check version compatibility:** include supported consumer versions.
8. **Add to CI:** run whenever consumer contracts or the provider changes.
9. **Track deprecation:** know which consumers still use old contracts.
10. **Add complementary tests:** integration or end-to-end for behavior contracts cannot prove.

Review checklist:

| Question | Good criterion |
|---|---|
| Does the contract represent a real consumer? | Has a specific owner and use case |
| Does it verify only fields actually used? | Does not constrain unnecessary details |
| Are data semantics clear? | Units, timezones, statuses, and nullability defined |
| Are provider states reproducible? | Isolated data, repeatable without order dependency |
| Are important errors tested? | Consumer knows how to handle boundary cases |
| Does CI check active consumers? | Not just running the latest contract |
| Is there a contract retirement policy? | Telemetry, owner, and deadline exist |
| Are complementary tests present for what contracts do not cover? | Unit, integration, and end-to-end per risk |

## 18. Common Mistakes

**Writing contracts only from the provider side.** The provider may expose unneeded fields and miss what consumers actually rely on. Collect expectations from consumers.

**Letting consumers mock independently without provider verification.** Mocks can drift from the real API. Share contract artifacts and run provider verification.

**Checking every response field.** Contracts become overly rigid and block refactoring. Verify only what the consumer genuinely uses and semantics that need protection.

**Checking only status `200`.** Consumers can still fail due to wrong data types, missing fields, or wrong semantics. Check structure and meaningful values.

**Ignoring errors and boundary cases.** Consumers may fail to handle `404`, `401`, timeouts, or business statuses. Specify outcomes consumers need to distinguish.

**Verifying only against the latest consumer version.** Older consumers may still run in production. Test against all supported versions.

**Treating contract tests as end-to-end tests.** Passing contracts do not prove the full business workflow. Use tests at the appropriate scope as well.

**Failing to retire old contracts.** Unused contracts trap the provider in long-term compatibility obligations. Use telemetry and deprecation deadlines.

**Putting internal details into contracts.** Table names, repository call order, or ORM types are not consumer contracts. Test observable behavior at the boundary.

## Conclusion

Contract testing verifies that a provider satisfies the expectations a consumer genuinely relies on across a collaboration boundary. Consumer tests generate contracts, provider verification checks those contracts against the provider's implementation, and CI confirms that coexisting versions remain compatible. Contracts should be specific enough to protect requests, responses, errors, and semantics, without encoding unneeded implementation details. Combining contract tests with unit, integration, and end-to-end tests catches breaking changes early and enables consumers and providers to evolve independently within clear commitments.
