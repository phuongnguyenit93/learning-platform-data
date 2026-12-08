# Consumer-Driven Contract Testing

> **Topic:** Software Design Architecture → System Architecture → Microservices → Testing Strategy.  
> **Focus:** Consumer-Driven Contract Testing (CDC) enables services to be developed, tested, and deployed relatively independently by verifying that API providers still satisfy the interactions consumers actually need.

## 1. The Problem in Microservices

Suppose an e-commerce system has three services:

- **Order Service** receives order creation requests and needs to check stock.
- **Inventory Service** provides an API to check products and available quantities.
- **Notification Service** consumes order-created events to send notifications.

Order calls Inventory over HTTP:

~~~http
GET /api/inventory/BOOK-101 HTTP/1.1
Accept: application/json
~~~

Order only needs a small portion of Inventory's response:

~~~json
{
  "sku": "BOOK-101",
  "available": 8,
  "warehouse": "HCM-01",
  "lastReconciledAt": "2026-11-12T02:00:00Z"
}
~~~

In Order's code, the two fields **sku** and **available** are essential. One day, the Inventory team renames **available** to **availableQuantity**. Unit tests for both services can still stay green because each team only tests its own code. After deployment, Order fails to read stock quantities and cannot create orders.

If relying mainly on end-to-end tests across the whole system, development teams must spin up multiple services, databases, and integration environments; tests can be slow, unstable, costly to set up data for, and only catch issues late.

**Consumer-Driven Contract Testing** lets Order specify the exact requirements it relies on from Inventory. Inventory runs verification to prove a new release still satisfies those requirements before shipping.

**Core idea:** The consumer states "I call like this and need the provider to respond like that"; the provider proves "I am still capable of fulfilling that interaction."

## 2. Definitions: Consumer, Provider, and Contract

In an interaction between two microservices:

- **Consumer:** the application using data, an API, or events from another service. In the example above, Order is Inventory's consumer.
- **Provider:** the service supplying data/API or producing messages. Inventory is the provider.
- **Contract:** a set of testable expectations at the communication boundary between consumer and provider.
- **Consumer test:** checks that consumer code works properly when receiving responses/messages satisfying the contract, typically using a mock server or message fixtures generated from the contract.
- **Provider verification:** replays contract interactions against the real provider in a controlled test environment and confirms the provider meets expectations.
- **Contract artifact:** a shareable/versioned representation of expected interactions, e.g., a Pact file.
- **Contract Broker/repository:** where teams publish contracts, verification results, and relationships across versions, environments, and deployments.

Roles are relative per interaction. Order is a **consumer** when calling Inventory, yet can be a **provider** when exposing an API to the Web BFF or emitting **OrderCreated** events to Notification.

One provider can serve multiple consumers. Each consumer may require different fields or behaviors. Therefore, "provider tests pass" is not enough if provider tests do not know the requirements of active consumers.

~~~mermaid
flowchart LR
    O[Order Service Consumer] -->|Create contract| P[Pact artifact]
    P -->|Publish| B[Contract Broker]
    B -->|Contracts to verify| V[Provider verification]
    I[Inventory Service Provider] --> V
    V -->|Versioned results| B
    B --> G{Compatible to deploy?}
    G -->|Yes| D[Deploy]
    G -->|No / Unknown| H[Hold release]
~~~

Components may be implemented differently depending on tooling; this is a conceptual model, not a mandatory architecture.

## 3. What Does "Consumer-Driven" Mean?

**Consumer-driven** specifies who defines the critical expectations of an interaction: **the applications actually using the API**.

Instead of a provider building a massive test suite for every field and forcing all clients to match the entire response, each consumer declares what it uses. For Order, that might be:

- Send **GET /api/inventory/{sku}**.
- Send or receive protocol-related headers as agreed.
- When the SKU exists, receive HTTP **200**.
- In the body, **sku** is a string and **available** is an integer.
- When the SKU does not exist, receive an agreed error contract, e.g., HTTP **404** and a clear error code.

If the provider adds a **warehouseZone** field that Order does not use, Order's contract usually still passes. If the provider drops **available**, verification fails because the change affects a real need.

This creates a balance:

1. **Consumers have a voice** regarding the conditions they genuinely rely on.
2. **Providers have freedom to evolve** details unused by consumers.
3. **Both see compatibility evidence** by version rather than relying on verbal agreements or assumptions.

A consumer must not write arbitrary contracts to force a provider to implement an unagreed capability. A contract remains an **agreement between teams** on endpoints, statuses, data fields, and error policies.

## 4. How Does CDC Differ from Other Test Types?

| Test Type | Primary Question | Characteristics | Limitations |
| --- | --- | --- | --- |
| **Unit test** | Does the function/class handle logic right? | Fast, implementation-isolated | Does not prove API compatibility between two services |
| **Component/service test** | Does the service work with simulated dependencies and a test database? | Tests wider scope than unit | Stubs can diverge from real providers |
| **Consumer contract test** | Does the consumer send requests and handle responses per expectations? | Records interactions used by client code | Consumer tests alone do not verify the real provider |
| **Provider contract verification** | Does the provider satisfy published interactions? | Detects API changes breaking consumers | Does not fully validate entire business flows |
| **Integration test** | Can real components connect and coordinate? | Exercises real network, DB, security, or middleware | Slower/more complex than isolated tests |
| **End-to-end test** | Does a user flow across multiple services succeed? | Checks overall behavior | Hard to locate root cause, costly environment setup |
| **Performance/security test** | Are SLOs, load, authorization, and protections right? | Evaluates non-functional attributes | CDC does not replace these checks |

CDC is **complementary**, not eliminating integration or end-to-end tests. A passing HTTP contract only proves protocol conformance at the boundary; it does not ensure consistent inventory holds under concurrent orders, guarantee p99 latency, or prove customer data is protected against unauthorized access.

In a microservices testing strategy, you can run many unit/component/contract tests frequently alongside a small set of end-to-end tests for critical flows, plus security, performance, and resilience tests as needed.

## 5. What Does a Contract Contain?

For an HTTP API, an interaction contract typically includes:

| Element | Example | Meaning |
| --- | --- | --- |
| **Provider state** | "SKU BOOK-101 exists and has 3 items" | Data precondition prior to verification |
| **Request method** | GET | Which method the consumer actually uses |
| **Path/query** | /api/inventory/BOOK-101 | Address and parameters sent |
| **Required headers** | Accept: application/json | Protocol conditions the consumer depends on |
| **Request body** | JSON creating a reservation | Command structure sent to the provider |
| **Response status** | 200 or 404 | How the consumer branches on success/failure |
| **Response headers** | Content-Type | Information the consumer needs to parse |
| **Response body matchers** | sku is string, available is integer | Shapes and types actually used |
| **Interaction description** | "Read stock for existing SKU" | Clear purpose when debugging failures |
| **Contract version** | Consumer commit SHA/version | Which consumer version the contract belongs to |

For message/event contracts, the structure may include **message body**, metadata, content type, schema version, keys/headers, and conditions producing the message. Verification mechanics differ from HTTP because the consumer does not directly call a synchronous endpoint.

### 5.1. Expectations should be strict enough and flexible enough

**Too strict:** requiring the response to contain every provider field, fixed timestamps, fixed JSON property ordering, or fixed request IDs. Then changes that do not affect the consumer still break tests.

**Too loose:** checking only HTTP 200 or that JSON is an arbitrary object. Then the provider could delete critical fields while contracts still pass.

Reasonable matcher examples: **sku** is a string matching the SKU format, **available** is a nonnegative integer, **status** belongs to a set of values the consumer understands. No need to assert **lastReconciledAt** if Order does not use it.

However, some values **must match exactly** because they drive control flow, such as status code 404, error code **SKU_NOT_FOUND**, media type, or business enums. Flexibility must never strip away the contract's meaning.

## 6. CDC Workflow from the Consumer Perspective

Suppose the Order team is writing a client calling Inventory. Development flow:

1. Design interactions from **Order's needs**, including success, SKU-not-found, and error cases to handle.
2. Use a contract tool like **Pact** to define request and response matchers.
3. Run **consumer tests** against a mock server generated from the contract.
4. Verify Order's real client parses and handles responses properly; do not test only a dummy function.
5. Generate the **Pact artifact**, tied to Order's version/build.
6. Publish the artifact to the Broker or chosen repository.
7. Inventory's CI fetches relevant contracts and runs **provider verification**.
8. Verification results are published alongside the provider version.
9. Before deployment, check whether the candidate consumer/provider versions are mutually compatible.

A consumer can develop before the provider finishes implementing a new endpoint. Tests prove the consumer is sound against the defined contract, though **only when provider verification succeeds** is there proof the provider can serve that interaction.

## 7. End-to-End Example: Order Calling Inventory

### 7.1. API Contract Agreed Between Both Teams

Provider exposes endpoint:

~~~http
GET /api/inventory/BOOK-101 HTTP/1.1
Accept: application/json
~~~

Success response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "BOOK-101",
  "available": 3
}
~~~

When SKU does not exist:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "SKU_NOT_FOUND",
  "message": "SKU does not exist"
}
~~~

In real applications, **SKU not found** differs from **zero inventory**. If a SKU exists but is out of stock, the provider can return 200 with available=0 per agreed contract; avoid returning 404 for every out-of-stock case.

Order must handle both **200** and **404** branches. Defining only the success contract allows the provider to change error responses without CI catching it.

### 7.2. Java Client Using RestClient

Example using Spring Boot 3.x / Spring Framework 6.1+:

~~~java
import org.springframework.web.client.RestClient;

public final class InventoryClient {
    private final RestClient http;

    public InventoryClient(String baseUrl) {
        this.http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    public InventoryView findStock(String sku) {
        return http.get()
            .uri("/api/inventory/{sku}", sku)
            .retrieve()
            .body(InventoryView.class);
    }

    public record InventoryView(String sku, int available) {}
}
~~~

This is a minimal example focusing on the contract. In production, configure **timeouts, TLS, authentication, client error mapping, tracing, and bulkhead/retry policies** per system design. Do not reuse this simple snippet as a complete production HTTP client.

With Spring RestClient, 4xx/5xx errors are handled by default through status handlers/exceptions; to test 404 as a business branch, implement the application's specific mapping before writing the corresponding consumer test.

### 7.3. Writing a Consumer Test with Pact JVM

An illustration following the **Pact JVM JUnit 5** API style. Package names, annotations, and build configurations may differ depending on the Pact version in use; keep the Pact plugin and Pact JVM dependencies aligned in your project.

~~~java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;
import au.com.dius.pact.core.model.annotations.Pact;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class InventoryClientContractTest {

    @Pact(consumer = "order-service")
    RequestResponsePact stockContract(PactDslWithProvider pact) {
        return pact
            .given("SKU BOOK-101 has 3 items available")
            .uponReceiving("stock lookup for BOOK-101")
                .path("/api/inventory/BOOK-101")
                .method("GET")
            .willRespondWith()
                .status(200)
                .headers(Map.of("Content-Type", "application/json"))
                .body("""
                    {
                      "sku": "BOOK-101",
                      "available": 3
                    }
                    """)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "stockContract")
    void parsesStockResponse(MockServer mockServer) {
        InventoryClient client =
            new InventoryClient(mockServer.getUrl());

        InventoryClient.InventoryView value =
            client.findStock("BOOK-101");

        assertEquals("BOOK-101", value.sku());
        assertEquals(3, value.available());
    }
}
~~~

Key points in the test:

- **@Pact** defines the interaction expected by Order.
- **MockServer** receives real calls from InventoryClient and returns the contract's response.
- The test calls Order's **real client code**; if the client sends the wrong method/path or fails to parse the body, the test fails.
- Provider state "SKU BOOK-101 has 3 items available" describes the precondition for Inventory during provider verification; the consumer mock server does not require a real database with this data.
- Once the consumer test passes, the Pact artifact reflects the declared interactions and matchers.
- In the example above, the body uses fixed values for clarity; real contracts should declare **type matchers** for varying data while keeping exact matches for values carrying genuine business constraints.
- This is **one success interaction**. Additional interactions/tests are needed for the error branches the consumer actually uses.

If a test calls MockServer directly using a hand-crafted HTTP request inside the test **without going through the production InventoryClient**, the contract test might stay green while real client code sends a different request. Always go through the application's actual outbound adapter.

### 7.4. Declaring Matchers Instead of Hardcoding All Data

An example response contract might mean:

~~~text
Response HTTP 200
Content-Type: application/json
Body:
  $.sku        -> string, e.g. "BOOK-101"
  $.available  -> integer >= 0, e.g. 3
Other response fields: unconstrained if unused by consumer
~~~

Pact lets you describe types, regexes, or generators depending on library version. Example data in the body only illustrates and generates mock responses; **matchers** are the rules applied during provider verification. Do not treat every example value as immutable.

Choosing matchers:

- For **available**, integer type or a contract-appropriate range.
- For **sku**, SKU format if the application actually depends on it.
- For **currency**, exact enum values if the client only supports a finite set.
- For server-generated **requestId** and timestamps, generally avoid comparing against a fixed string.
- For **error code**, exact match when code drives branching logic.
- For lists, only constrain shape, cardinality, or sort order when the consumer depends on them.

## 8. Provider Verification: Verifying with the Real Service

Provider verification differs from running a mock server on the consumer side. This is where the **real Inventory Service** must return responses matching the contract under prepared data.

Basic steps:

1. Inventory's CI downloads contracts from relevant consumers/versions.
2. Start Inventory Service in test mode with controlled dependencies.
3. Set up **provider state** for each interaction, e.g., create SKU BOOK-101 with 3 items.
4. The contract tool sends requests from the contract to the real provider.
5. Compare responses against status, headers, and body matchers.
6. Store/report verification results with **provider version** and **consumer pact version**.

Provider state example:

~~~java
import au.com.dius.pact.provider.junitsupport.State;
import org.springframework.beans.factory.annotation.Autowired;

public class InventoryProviderStates {
    @Autowired
    private InventoryTestFixture testFixture;

    @State("SKU BOOK-101 has 3 items available")
    public void skuAvailable() {
        testFixture.setStock("BOOK-101", 3);
    }
}
~~~

**InventoryTestFixture** is a hypothetical fixture service in test sources; the example omits its implementation. In real systems, provider-state callbacks must wire properly into the verification layer, transaction/data setup, and cleanup. Only report state ready when the test database or repository truly holds the corresponding state.

A JUnit 5 provider test configuration usually follows this idea:

~~~java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("inventory-service")
@PactFolder("pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderContractTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void beforeEach(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

The provider test snippet demonstrates **the verification runner structure**, without specific provider-state hooks or fixtures. You can use **@PactBroker** or a CI-appropriate Pact loader instead of **@PactFolder**. The test must register state callback classes to seed the SKU and clean data before or after interactions. Package/import names vary across Pact JVM versions and should be checked during real implementation.

**Point to remember:** if provider verification merely swaps in another mock InventoryService instead of the real application, you end up with two mocks agreeing with each other without verifying the provider implementation.

## 9. Provider States and Stable Test Data

A **provider state** describes the preconditions needed for an interaction to happen. For example:

- "SKU BOOK-101 has 3 items available".
- "SKU UNKNOWN-999 does not exist".
- "Reservation R-501 is already completed".
- "Authenticated tenant A owns order O-100".

They are not a recipe to "run all migrations and copy the whole production database." Test setup should be:

- **Deterministic:** the same state yields the same result.
- **Isolated:** one interaction does not depend on data from another interaction.
- **Fast:** use a test database or minimal fixtures where appropriate.
- **Idempotent:** re-running state setup does not create duplicates or corrupt data.
- **Clean:** delete/reset data or use isolated transactions/containers as needed.
- **Safe:** never trigger real payments or emails from provider tests.

If a test relies on a shared staging database expecting SKU BOOK-101 "to exist," tests can fail randomly when data changes; that is a fixture problem, not necessarily a contract break.

### 9.1. Parameterized State

A contract can use parameterized state such as **sku=BOOK-101** and **quantity=3**, if the tool supports it. On the real provider, callbacks must validate parameters and create the data. Avoid building an elaborate fake where test state no longer reflects preconditions needed by real provider code.

### 9.2. Authentication in Provider Tests

If an endpoint requires authentication, provider verification still needs to check **auth-related request structure** and run with an appropriately authorized test identity.

Some test suites replace tokens with test-generated values to avoid storing real secrets in Pact artifacts. That does not prove all of authn/authz, but must ensure provider verification runs through the proper handling path when required by the contract. Supplement with dedicated security tests for invalid tokens, cross-tenant access, BOLA, and forbidden access.

## 10. Examples of Compatible and Incompatible Changes

Suppose Order uses the response:

~~~json
{
  "sku": "BOOK-101",
  "available": 3
}
~~~

Changes have different impact levels:

| Change in Inventory | Compatible with Current Order? | Reason |
| --- | --- | --- |
| Add **warehouse** to response | Usually yes | If Order ignores unknown fields |
| Add a new endpoint | Yes | Old endpoint unchanged |
| Rename **available** to **quantity** | No | Order needs the old field name |
| Change **available** from integer to string | No | Client may fail to parse properly |
| Return **204** instead of **200** when stock is 0 | Probably not | Old contract expects 200 and a body |
| Require a previously optional request header | Not for old consumers if they do not send it | Provider rejects previously valid requests |
| Require new query param **region** | Probably not | Old clients do not send it |
| Add enum value **BACKORDERED** | Depends on client | Exhaustive switches may fail |
| Change meaning of **available** from sellable to physical stock | Dangerous even though shape unchanged | This is a **semantic breaking change** |
| Change internal algorithm while keeping contract | Possibly | Requires business tests to prove behavior stays right |

**There is no universal rule that "adding fields is always safe" for every consumer.** A client deserializer may reject unknown fields; contract matching or schema policies may be strict. Actual consumer behavior must be considered.

**CDC checks the encoded contract**. If the contract only says "available is an integer" without encoding its meaning "quantity available to promise for new orders," the provider can alter semantics while tests remain green. Hence business invariants must also be documented and tested.

## 11. Requests and Responses Must Be Considered in Both Directions

Compatibility is not only about responses:

- **Consumer sends a new request:** does the current provider accept the method, path, query, body, and headers?
- **Provider returns a new response:** can running consumers parse and handle it?
- **Provider tightens input requirements:** can older consumers still call it?
- **Consumer demands new output:** does the running provider supply that field/status?

For example, Order v2 starts sending **warehouseId** in the request; Inventory v1 may ignore that optional field. However, if Order v2 starts **depending** on response **reservedUntil**, which Inventory v1 does not yet supply, Order v2 cannot deploy while Inventory is still v1 without a compatible fallback.

Therefore, **"is the new provider compatible with old consumers?"** and **"is the new consumer compatible with the running provider?"** are two distinct questions. CI/CD must evaluate both directions according to actual versions in each environment.

## 12. Consumer-Driven Contracts with Multiple Consumers

Inventory serves:

- **Order:** uses sku and available.
- **Catalog:** uses sku, displayName, and status.
- **Warehouse Dashboard:** uses sku, warehouse breakdown, and lastReconciledAt.

If checking only Order's contract, Inventory might drop **lastReconciledAt** without affecting Order while breaking Dashboard. Thus, the provider must verify **the set of contracts from relevant consumers**, not just one team or the latest contract.

A provider should not conclude "all consumers are safe" without knowing:

- Which consumers/versions are running in production?
- Are there slow-updating mobile apps or external partners not participating in the Broker?
- Which branch is preparing to deploy?
- Which consumer contracts have been verified against the candidate provider version?
- Are there public third-party endpoints not covered by Pact?

CDC works best when **consumers can publish requirements**, providers can verify them, and the release system knows which versions are running where.

## 13. Pact Broker and the Version Compatibility Matrix

A **Pact Broker** (or equivalent solution) stores:

- Contracts produced by **Order versions O1/O2**.
- Results of Inventory **I1/I2** verifying each contract.
- Branch, tag, or deployment/release metadata.
- Versions currently running in staging/production.
- Deployment eligibility decisions based on recorded evidence.

Example matrix:

| | Inventory I1 | Inventory I2 |
| --- | --- | --- |
| **Order O1** | PASS | PASS |
| **Order O2** | FAIL | PASS |

In this example, **Order O2** starts needing a new field only present in Inventory I2.

- If production has Inventory I1, Order O2 cannot safely deploy based on this contract.
- Inventory I2 can deploy first if it still satisfies Order O1.
- Once Inventory I2 is running, Order O2 can deploy if relevant contracts are verified.
- Compatibility cannot be concluded if the result cell is **UNKNOWN**. Missing results do not equal PASS.

~~~mermaid
sequenceDiagram
    participant O as Order CI
    participant B as Pact Broker
    participant I as Inventory CI
    participant D as Deployment Gate
    O->>O: Run consumer tests
    O->>B: Publish Order pact/version
    I->>B: Fetch relevant pacts
    I->>I: Start provider + setup states
    I->>B: Publish verification results
    D->>B: Can version pair deploy?
    B-->>D: Yes / No / Unknown
    D->>D: Apply release policy
~~~

**Do not ask only "are the latest versions compatible?"** A production environment may contain older consumers, un-upgraded workers, or multiple concurrent versions. Deployment decisions must reflect **actual versions currently in use and about to be deployed**.

### 13.1. Can-I-Deploy

In the Pact Broker ecosystem, the **can-i-deploy** command checks the version matrix and corresponding verification results. Illustrative syntax:

~~~bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$GIT_SHA" \
  --to-environment production
~~~

The command assumes CI has properly configured Broker connectivity, tokens, versions, environments, and deployment metadata. Verify exact syntax against the Pact CLI version in use. Passing an unpublished version, missing provider verification, or missing production metadata can return an unconfirmed result.

Never hardcode Broker tokens in source code or logs. Use CI's secret/credential mechanisms.

### 13.2. Recording Deployments

After successfully deploying a version, the pipeline must record which version is in which environment so subsequent **can-i-deploy** checks compare accurately. Skipping this step causes the Broker to rely on stale metadata and make decisions that do not reflect current reality.

Recording deployment must happen **after** the real deployment has completed per pipeline criteria, never prematurely as an "intent to deploy."

## 14. CI/CD Integration for Both Teams

### 14.1. Consumer Pipeline — Order Service

A sensible sequence:

1. Build and run Order's unit tests.
2. Run Pact consumer tests against outbound InventoryClient.
3. Generate a versioned Pact artifact (typically tied to commit SHA).
4. Publish the contract to the Broker.
5. Run relevant component/security tests.
6. Before deployment, check **can-i-deploy** against provider versions running in the target environment.
7. Deploy only if policy allows and remaining checks pass.

### 14.2. Provider Pipeline — Inventory Service

A sensible sequence:

1. Build Inventory and run unit/component tests.
2. Fetch relevant Pacts from the Broker per branch/version/environment policy.
3. Start the real service in a test environment; prepare provider states.
4. Verify all interactions from selected consumers.
5. Publish verification results for the **Inventory version**.
6. Check deployment compatibility of the new Inventory version against consumers running in production.
7. Deploy, recording version/environment upon success.

Watch out for **timing conflicts**: a consumer may publish a Pact before the provider has implementing code. This is a helpful signal to coordinate changes, not necessarily an error requiring immediate consumer rollback. Pipelines should distinguish **feature-branch contracts** from **production consumer contracts**, avoiding blocking all development merely because a feature is not yet supported by the provider.

### 14.3. Conceptual Pipeline Example

~~~yaml
# Pseudocode workflow illustrating ordering, not a complete GitHub Actions file.
consumer_pipeline:
  - build_and_unit_test
  - run_pact_consumer_tests
  - publish_pact_with_consumer_version
  - run_can_i_deploy_for_target_environment
  - deploy_when_all_required_gates_pass
  - record_successful_deployment

provider_pipeline:
  - build_and_unit_test
  - fetch_relevant_consumer_pacts
  - setup_provider_states_and_verify
  - publish_verification_results_with_provider_version
  - run_can_i_deploy_for_target_environment
  - deploy_when_all_required_gates_pass
  - record_successful_deployment
~~~

Tools like **Pact Broker webhooks**, CI triggers, and **pending/WIP pacts** can support asynchronous development across teams. Configuring how an unreleased branch's new Pact avoids blocking builds must align with release policy; **pending** does not mean an interaction is safe for production.

## 15. Avoiding Deployment Order Dependencies

A major benefit of CDC is surfacing coordination requirements **before two services deploy out of sync**.

Field change example:

**Initial state:**

~~~json
{
  "sku": "BOOK-101",
  "available": 3
}
~~~

**Final goal:**

~~~json
{
  "sku": "BOOK-101",
  "availableQuantity": 3
}
~~~

Changing the field directly breaks older Order instances. An **expand–migrate–contract** roadmap:

1. **Expand provider:** Inventory returns both **available** and **availableQuantity**. Provider still passes old Order contracts.
2. **Migrate consumer:** Order releases a new version reading **availableQuantity**, verifying can-i-deploy with a supporting provider.
3. **Observe:** confirm all necessary consumers have switched to the new field; watch for low-traffic services or clients outside the Broker.
4. **Contract phase:** remove **available** once no consumers depend on it; re-run provider verification and deployment checks.

~~~mermaid
flowchart TD
    A[Inventory I1: available] --> B[Inventory I2: available + availableQuantity]
    B --> C[Order O2: reads availableQuantity]
    C --> D{All relevant consumers migrated?}
    D -->|No| B
    D -->|Yes| E[Inventory I3: remove available]
~~~

Confirming "all consumers have migrated" requires evidence from the Broker, telemetry, client inventories, and support windows for clients not directly participating in CDC.

CDC illuminates **protocol compatibility** along the roadmap; it does not replace database migrations, data backfills, idempotency, or business logic.

## 16. CDC for REST, gRPC, and GraphQL

### 16.1. REST/HTTP

Contracts typically describe request methods, path/query/headers/body, and response status/headers/body. Pact supports HTTP interactions as illustrated. Pay special attention to:

- **Error responses:** 400/401/403/404/409/429/503 if consumers rely on them.
- **Pagination/cursors:** shape and next-page semantics.
- **Content-Type and encoding:** media type, charset when relevant.
- **Optional vs. required:** null/missing/default.
- **Enums and numbers:** type or value-range changes.
- **Never pin dynamic fields:** timestamps, correlation IDs, or server-generated UUIDs.

### 16.2. gRPC/Protobuf

With gRPC, the API contract also ties to **.proto** files, service/method definitions, message field numbers/types, and gRPC status codes. Schema compatibility checks catch many breaking changes directly in CI, such as mis-reusing field numbers or incompatible type changes.

However, compatible schemas do not guarantee consumers handle semantics, timeouts, retries, or business errors properly. Contract/behavior verification can be added with suitable tooling.

Note: renaming a field in Protobuf can have different impact than changing field numbers/wire types; understand wire compatibility and how client code generation behaves.

### 16.3. GraphQL

In GraphQL, consumers typically select fields in queries. Testing can focus on **the actual queries/operations consumers send**, schema validation, and resolver behavior. Deleting a queried field breaks consumers; adding new fields usually does not break older operations.

Schema checks do not guarantee all fields retain business meaning or proper data permissions. Track and manage active consumer operations/contracts.

## 17. Consumer-Driven Contracts with Messages/Events

In event-driven architecture, consumers and providers do not meet over a direct HTTP request. For example:

- **Order Service** emits **OrderCreated**.
- **Notification Service** receives the event and needs **orderId**, **customerId**, **occurredAt**.
- **Analytics Service** also receives the event and additionally needs **items** and **totalAmount**.

Here **Notification is the message consumer**, and **Order is the message provider/producer**. Notification declares expectations on messages it can process. Provider verification requires Order to produce a message satisfying those expectations.

Example contract:

~~~json
{
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "eventId": "ab20cf25-5324-44f9-98c1-b5318478a101",
  "orderId": "ORD-101",
  "customerId": "CUS-54",
  "occurredAt": "2026-11-12T02:00:00Z"
}
~~~

A message contract can include:

- Key or event type.
- Content type and schema version.
- Metadata/headers required for routing.
- Body fields and matchers.
- Provider state conditions to generate the event.
- Nullable/optional/enum rules and backward compatibility.

### 17.1. Key Differences Between HTTP and Events

Message provider verification typically invokes an Order **message generator** to obtain a payload and verify matchers, rather than performing a direct GET/POST.

If tests merely construct hardcoded JSON without using real serializers/event-producing code, provider contracts may pass while actually published events differ in schema.

Even when message contracts pass, the following still need **separate integration/resilience tests**:

- Are topics/exchanges/queues created properly?
- Do consumer groups/subscriptions have permissions and receive messages?
- Are messages duplicated, lost, reordered, or delayed?
- How are retries, dead-letter queues, and poison messages handled?
- Are Kafka keys/partitions and ordering appropriate?
- Do outbox/inbox, idempotency, and transaction boundaries preserve business integrity?

Schema Registry, Avro/Protobuf schema compatibility, and CDC complement each other. They are not strictly equivalent: schemas check general structure, while CDC reflects interactions/fields specific consumers depend on.

## 18. CDC for Errors and Edge Cases

Many production incidents happen on **error paths**, not 200 responses. Consumers should create contracts for cases they actually handle, for example:

| Interaction | Consumer Needs | Provider Must Prove |
| --- | --- | --- |
| SKU exists, in stock | 200 and available >= 1 | Returns right shape in stocked state |
| SKU exists, out of stock | 200 and available=0 | Does not confuse with 404 when contract specifies 200 |
| SKU does not exist | 404 with code SKU_NOT_FOUND | Stable error structure |
| Reservation conflict | 409 with clear code | Consumer can report out-of-stock |
| Bad request | 400 with error structure | Does not silently alter error contract |
| Missing/invalid auth | 401/403 per API policy | Auth behavior matches contract/security tests |

Do not turn every infrastructure fault into a Pact interaction: network timeouts, DNS failures, TLS errors, or connection resets are better tested with fault injection, client resilience, and integration tests. Pact HTTP contracts are better suited for **meaningful responses returned by the provider**.

### 18.1. Negative-Path Consumer Tests

If Order maps **404** to a domain error **UnknownSkuException**, the consumer test must assert that mapping. Merely declaring Pact 404 without executing client error mapping does not prove Order handles the response properly.

### 18.2. Fixed Error Codes

If Order branches on **code=SKU_NOT_FOUND**, the **code** field must be specified in the contract. **message** is typically for display/logging and can allow more flexibility unless the consumer specifically depends on that string.

## 19. Contract Testing and API Specifications

**OpenAPI** describes a broader REST surface than a set of Pact interactions. OpenAPI can define:

- Endpoints, parameters, and request/response schemas.
- Authentication schemes.
- Status codes.
- Constraints, examples, descriptions.
- API versioning and shared conventions.

CDC/Pact describes **specific interactions consumers have encoded into tests**, closely tied to real calling code. Two complementary approaches:

- **OpenAPI diff/schema checks** catch potentially incompatible API surface changes.
- **Consumer contract tests** show which consumers actually depend on an interaction.
- **Provider verification** proves the provider implementation meets expectations.
- **Integration/E2E** verifies deployment wiring and real business flows.

A provider may **conform to OpenAPI** while consumers still break if consumers rely on undocumented assumptions. Conversely, Pact may pass while parts of the API outside tested interactions violate the spec.

Do not use CDC as complete API documentation for external parties; partners outside the contract workflow still need OpenAPI, versioning, changelogs, and deprecation policies.

## 20. Versioning and Backward/Forward Compatibility

### 20.1. Consumer Version

Pact artifacts must be tied to **consumer version**. When two commits create different expectations, the Broker must distinguish them accurately. You can use Git SHAs or versions per release policy.

### 20.2. Provider Version

Verification results must be tied to the **provider version that ran the tests**. A PASS on Inventory I1 does not automatically prove Inventory I2 is compatible. If I2 changes endpoints, re-verification is required.

### 20.3. Contract Version

Beyond application versions, schemas/interactions may carry protocol versions (e.g., event.schemaVersion=2). Do not conflate **Pacticipant version** with event **schemaVersion**.

### 20.4. Backward Compatibility

The new provider still satisfies old consumers. For instance, Inventory I2 still returns **available** for Order O1.

### 20.5. Forward Compatibility

A new consumer can work with the running provider, or the consumer is written to accept additional/unknown fields without failing. This depends on each API's contract and parser behavior; it cannot be inferred solely from general Semantic Versioning.

### 20.6. Mixed-Version Rollout

In rolling deployments, multiple versions can run simultaneously. Check the matrix:

- Running consumer ↔ new provider.
- New consumer ↔ running provider.
- New consumer ↔ new provider post-rollout.
- Old consumers outside the Broker ↔ new provider if supported.

For events, also include new producer ↔ old consumer and old producer ↔ new consumer due to message backlogs and consumer lag.

## 21. Consumer Tests Must Not Become Implementation Tests

A contract is a **public boundary**, not how the provider stores data or structures code. Avoid requiring:

- SQL table names, repository class names, or private methods.
- Internal exception messages callers do not receive.
- Technical headers/timestamps unused by the consumer.
- Every response field simply because the provider currently returns it.
- JSON object property order without protocol significance.
- Fixed test data IDs when the contract does not rely on those specific values.

If the provider migrates from JPA to MongoDB or splits an internal microservice, contracts should stay intact as long as the API remains compatible.

**Good CDC grants freedom to change internal provider implementations without breaking consumers.**

## 22. Contracts Must Not Be Too Weak Either

Some opposite anti-patterns:

- Checking response status 200 without asserting the body consumer code needs.
- Marking every field optional even though the client accesses them unconditionally.
- Using an "any string" matcher for a status enum where the client only understands ACTIVE/INACTIVE.
- Ignoring error responses just because happy-path tests passed.
- Testing only a fake mock adapter without invoking real HTTP client code.
- Allowing provider verification to report PASS when interactions were not actually executed.
- Not publishing results by version; teams see stale green tests and assume new builds are safe.

Contracts should reflect **actual dependencies**, while avoiding bloating into full provider snapshots.

## 23. Provider States Should Not Fake API Outcomes

Unreliable examples:

- A test handler in Inventory returning hardcoded JSON during verification.
- Provider verification configured to test only a mock endpoint.
- State callbacks reporting "success" without actually creating data.
- Stub returning 200 while the real controller returns 404.
- Test harness replacing real routes with simplified routes lacking matching serialization/policies.

The goal of provider verification is to prove the **public boundary implementation** produces responses matching the contract. Out-of-scope dependencies (such as third-party payments) may be mocked, but the real controllers, serialization, and route logic that consumers depend on must be exercised.

What must be real vs. what may be replaced with test doubles is an architectural decision: prefer keeping the contract-serving application layer real while isolating hard-to-control dependencies beneath it.

## 24. Test Stability and Operational Cost

A CDC suite can fail due to poor test design even when both services are compatible. Common sources of flakiness:

| Cause | Symptom | Remediation |
| --- | --- | --- |
| Shared staging database | State altered between tests | Isolated fixtures or test DB containers |
| Hardcoded timestamps in requests/responses | Unrelated contract test failures | Use appropriate matchers |
| Pinning server-generated UUIDs | Different every run | Match format/type, not exact value |
| State not reset | Order-dependent tests | Setup/cleanup per interaction |
| Calling real external providers in unit tests | Network/secrets break builds | Mock outbound dependencies at boundary |
| Pact and client code out of version sync | Stale artifacts | Generate Pacts from consumer tests in same build |
| Publishing results under wrong commit SHA | Broker draws wrong conclusions | Attach versions from reliable CI sources |
| Selecting wrong branch/version from Broker | Missing active interactions | Use clear selector policies |
| Arbitrarily swapping target environments | Canary differs from production | Tag accurate deployment metadata |

Contract tests should be fast and stable enough to run on every relevant pull request/commit. Tests taking minutes because they bootstrap an entire cluster may have drifted into integration/E2E territory; review boundaries.

## 25. Security in CDC

CDC can check security interactions at the protocol level, but **does not replace security testing**.

What can be contracted:

- Requests require **Authorization** or a specific test token/identity type.
- Error schemas/statuses for 401/403 when required by contract.
- API uses the right media types and required headers.
- Consumers receive handleable errors when tokens lack permissions.

Separate security tests are still needed for:

- JWT signatures, issuers, audiences, expiry, token replay.
- Object/tenant-level authorization (**BOLA**).
- Injection, SSRF, XSS, mass assignment.
- TLS/mTLS and certificate/hostname configuration.
- Sensitive data leaks via logs/responses.
- Rate limits, abuse, and resource exhaustion.

**Never publish real tokens, user passwords, card details, or production PII** in Pact artifacts. Pacts are commonly shared across teams or uploaded to Brokers. Use synthetic data and safe provider states.

If an endpoint only operates for authenticated users, tests can use identity fixtures and test tokens; the endpoint must still remain protected in production configuration.

## 26. Boundaries CDC Does Not Cover

To maintain realistic expectations, know that CDC **does not automatically guarantee**:

1. **Performance:** a provider may return the right shape while taking 10 seconds.
2. **Availability:** contracts pass while production has network or database outages.
3. **Distributed transactions:** does not prove payment, inventory, and orders remain mutually consistent.
4. **Full business semantics:** type matchers do not know whether stock counts are accurate.
5. **Authorization/tenant isolation:** policy must be tested independently.
6. **Observability:** passing Pacts do not guarantee traces, logs, or dashboards are adequate.
7. **Message delivery semantics:** valid shapes do not prove at-least-once, ordering, or idempotency.
8. **Unknown consumers:** does not protect partners/clients that have not published contracts.
9. **Infrastructure routing:** DNS, gateways, service discovery, and TLS deployment still need integration/smoke tests.
10. **Data migration compatibility:** passing schema contracts does not prove historical data is readable.
11. **System-wide rollback:** rolling back an app may be incompatible with already written state.
12. **A clean production environment:** real environments have traffic, volume, and data complexities beyond tests.

CDC is evidence of **compatibility at the described boundary**, not a "bug-free system certification."

## 27. Cross-Team Coordination When Changing APIs

A collaborative workflow reduces conflict:

1. Consumer proposes new interactions, describing business requirements and failure handling.
2. Provider confirms endpoints, schemas, semantics, and support timelines.
3. Consumer commits contract tests alongside client code and publishes feature-branch Pacts.
4. Provider implements supporting code and provider verification in its corresponding branch.
5. Teams use the Broker to observe compatibility status rather than inferring from merge status alone.
6. Deploy backward-compatible provider support first if the new consumer needs unavailable features.
7. Deploy the consumer after the supporting provider is running, or use an explicit synchronized rollout mechanism.
8. After the deprecation window, remove old fields/call paths once all real consumers have migrated.
9. Record changelogs and update OpenAPI/schemas for public contract changes.

For small, fully compatible changes, the cycle can move faster; verification and deployment evidence are still required for critical services.

## 28. Practical Deployment Decision Example

Scenario: Inventory I2 changes field naming. There are two consumers:

- Order O1 running in production, reading **available**.
- Catalog C1 running in production, reading only **sku** and **status**.

The Inventory team wants to delete **available** immediately.

**Evidence to examine:**

| Consumer | Dependent Fields | I2 Deletes available | Assessment |
| --- | --- | --- | --- |
| Order O1 | sku, available | Order fails to parse | **Breaking** |
| Catalog C1 | sku, status | Not directly affected | Potentially compatible |
| Unregistered consumers | Unknown | Unknown | Must not be assumed safe |

**Deployment plan:** keep **available**, add the new field, and verify both Order/Catalog. After Order O2 migrates to the new field and production has no remaining consumers needing **available**, remove it in a later release.

If Catalog's contract test passes while Order's fails, Inventory I2 cannot be declared ready for general production deployment. Decisions also depend on running versions and rollout topology.

## 29. CDC Scenario with the OrderCreated Event

Notification requires the event:

~~~json
{
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-101",
  "customerId": "CUS-54"
}
~~~

The Order team wants to split **customerId** into **buyerId** and **recipientId**.

A safe roadmap:

1. Notification publishes a consumer message contract still requiring **customerId**.
2. Order v2 additionally emits **buyerId** and **recipientId** while continuing to emit **customerId**.
3. Provider message verification checks that Order v2 generates valid events for Notification v1's contract.
4. Notification v2 adopts the new fields and publishes a new contract.
5. Once all remaining events in the broker and all relevant consumers support it, Order drops the legacy field per policy.
6. Consumers still need to handle duplicate delivery/retry and idempotency independently of message contracts.

If schemas have automated compatibility rules, they supplement Pact but do not always verify the **real producer code path**. Message contract tests should run against production serializers/event generators when possible.

## 30. Self-Check Questions

**1. If consumer tests pass against the Pact mock server, is the provider definitely compatible?**  
No. Consumer tests only prove consumer code works with recorded assumptions. You must run **provider verification** against the real provider implementation.

**2. Why shouldn't providers require Pact to assert every response field?**  
Because consumers do not necessarily use all of them. Overly strict tests make consumer-irrelevant changes breaking, increasing coupling between teams.

**3. Is a contract asserting only status 200 sufficient?**  
Usually no. If a consumer needs **available** as an integer, the contract must express that requirement; otherwise the provider could drop the field and still pass.

**4. Is adding a new response field always backward compatible?**  
Not unconditionally; it depends on whether consumers accept unknown fields and whether contract matching is strict. Still, for tolerant consumers, adding unused fields is usually compatible.

**5. When may a provider delete an old field?**  
When evidence shows all supported consumers/versions no longer use that field, external clients have passed the deprecation window, and provider verification/deployment policies allow it.

**6. Why are provider states needed?**  
So the real provider has data/state appropriate for the interaction, such as an existing SKU. If states depend on random staging data, verification is unreliable.

**7. Does CDC catch wrong total-price calculations when the response still matches schema?**  
Only if the contract encodes sufficiently specific value/semantic expectations. Normally, domain/component/integration tests are needed for calculation logic.

**8. How does CDC apply to messages/events?**  
Message consumers define the payloads they need to receive; producers/providers are verified to generate messages satisfying matchers. Queue routing, ordering, and delivery semantics need separate testing.

**9. Why must can-i-deploy rely on running versions instead of "latest"?**  
Because production may run older consumers/providers or multiple concurrent versions; the compatibility matrix must reflect actual deployment reality.

**10. What does Unknown in a Broker matrix mean?**  
Insufficient verification evidence exists for that version pair. Unknown cannot be treated as pass; release gates must handle it per defined policy.

## 31. Adoption Checklist for a Microservice Pair

Before adopting CDC:

- Identify **consumer/provider** roles per interaction.
- Inventory endpoints/messages and fields consumers actually use.
- Pick a suitable contract framework for HTTP, gRPC, GraphQL, or messaging.
- Write consumer tests **through real client adapters**, covering key happy/error paths.
- Use matchers reflecting dependencies without pinning dynamic data.
- Create deterministic provider states and isolate side effects.
- Verify against real provider implementations; control auth/fixtures.
- Tie artifacts and verification results to trustworthy versions/commits.
- Publish results and model production/staging deployments in the Broker.
- Set release gates based on bidirectional version compatibility.
- Maintain compatibility/deprecation policies for consumers outside the Broker.
- Combine with unit, integration, E2E, security, performance, and resilience tests.
- Clean up unused contracts after verifying no clients still require support.

## 32. References

- Pact — Consumer Driven Contract Testing: https://docs.pact.io/
- Pact — What is a Pact? https://docs.pact.io/getting_started/how_pact_works
- Pact — Provider Verification: https://docs.pact.io/provider
- Pact — Pact Broker and deployment compatibility: https://docs.pact.io/pact_broker
- Pact JVM: https://docs.pact.io/implementation_guides/jvm
- Spring Cloud Contract: https://spring.io/projects/spring-cloud-contract
- Martin Fowler — Consumer-Driven Contracts: https://martinfowler.com/articles/consumerDrivenContracts.html
- Martin Fowler — Contract Test: https://martinfowler.com/bliki/ContractTest.html
- OpenAPI Specification: https://spec.openapis.org/oas/latest.html

**Takeaway:** Consumer-Driven Contract Testing builds evidence that **the interactions consumers actually need** remain supported by providers. Consumer tests, provider verification, and version-based release gating form a closed loop; missing any step allows a green mock test suite to mask an API change that breaks another microservice.
