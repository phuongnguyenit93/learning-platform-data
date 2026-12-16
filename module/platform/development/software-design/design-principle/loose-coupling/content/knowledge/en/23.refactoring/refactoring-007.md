# Isolating External Dependencies via Adapters

## Learning Objectives

After this lesson, you will be able to:

- Recognize external dependencies that tie the business model to vendor SDKs, frameworks, or protocols.
- Distinguish ports and adapters in the Ports and Adapters architecture.
- Design ports around consumer needs and place adapters at integration boundaries.
- Translate external requests, responses, exceptions, statuses, and data types into stable internal contracts.
- Manage configuration, credentials, timeouts, retries, and lifecycles of external clients.
- Test adapters using unit tests, contract tests, and integration tests.
- Swap providers or libraries without forcing all consumers to change along with them.

## 1. Why isolate external dependencies?

Applications frequently collaborate with components outside the development team's control:

- SDKs for payment gateways, shipping carriers, or email services.
- Partner HTTP APIs.
- Database drivers, message brokers, or object storage clients.
- Authentication, encryption, search, or analytics libraries.
- Frameworks providing scheduling, caching, or persistence mechanisms.

These components have their own APIs, data types, error rules, and lifecycles. They can change when a vendor releases a new version, alters protocols, deprecates an endpoint, or adjusts operational policies.

If a domain service calls an SDK directly, the business model must know details such as `VendorRequest`, `VendorResponse`, HTTP statuses, exception classes, tokens, connection pools, or how the SDK represents money. A change at the provider can then ripple across multiple use cases.

An adapter creates a translation boundary. Inside the application, code uses language and contracts owned by the application; outside the adapter, code uses the library's or vendor's API. The adapter is responsible for translating between the two worlds.

The goal is not adding an extra layer for every call. The goal is isolating a volatile decision so consumers do not depend on provider details.

## 2. Ports and adapters in Ports and Adapters architecture

Ports and Adapters architecture (also known as Hexagonal Architecture) distinguishes:

- **Port:** a contract describing a capability the application core needs or exposes.
- **Adapter:** a component translating between a port and an external technology, protocol, or actor.

A port expresses a need or capability in the application's language. An adapter knows how to connect to a concrete system.

~~~mermaid
flowchart LR
    A[External payment provider] --> B[Payment SDK]
    B --> C[Payment adapter]
    C --> D[PaymentGateway port]
    D --> E[Application core]
    E --> F[Order use case]
~~~

The diagram above illustrates an adapter outside the application. In code, the application core defines the port and the adapter implements it. The composition root wires the concrete implementation into consumers.

### 2.1. Outbound ports

An outbound port describes what the application needs from an external system. For example:

- `PaymentGateway`: request payment and look up results.
- `ShippingLabelProvider`: generate shipping labels.
- `DocumentStore`: save and read documents.
- `NotificationSender`: send notifications.

Ports should reside on the consumer side or in a contract module genuinely owned by the consumer. They should not simply copy the SDK's API verbatim.

### 2.2. Outbound adapters

An outbound adapter implements a port using a specific technology. For example, `VendorPaymentGateway` uses provider A's SDK; `HttpShippingAdapter` calls carrier B's REST API.

The adapter is responsible for:

- Building requests according to the external schema.
- Calling the API or SDK.
- Converting responses into internal types.
- Mapping external errors into stable error categories.
- Applying timeouts, authentication, and retry policies.
- Managing client resources and configuration.

### 2.3. Inbound adapters

An inbound adapter receives requests from external actors and invokes use cases in the application core—for instance, REST controllers, message listeners, or command-line handlers.

Inbound adapters also guard boundaries: translating HTTP requests or message payloads into internal commands, validating data, and mapping use case outcomes into suitable responses.

This lesson focuses on isolating outbound dependencies that the application calls, though the same boundary principle applies in both directions.

## 3. Design ports around consumer needs

Start from the use case and ask: what does the consumer need the provider to do?

Suppose the Order Application needs to collect payment for an order. The consumer needs:

- Order ID.
- Amount and currency.
- Idempotency key to retry the same intent.
- Outcomes distinguishing approved, declined, and unknown.

The consumer does not need to know which class, endpoint, or JSON field the SDK uses.

A port can be defined as:

~~~java
public interface PaymentGateway {
    PaymentResult charge(ChargeCommand command);
}

public record ChargeCommand(
    String orderId,
    Money amount,
    String idempotencyKey
) {}

public sealed interface PaymentResult {
    record Approved(String paymentReference) implements PaymentResult {}
    record Declined(String reasonCode) implements PaymentResult {}
    record Unknown(String correlationReference) implements PaymentResult {}
}
~~~

The port uses `Money` and application-owned types. It does not accept `VendorPaymentRequest` or return `VendorPaymentResponse`.

### 3.1. Ports must publish sufficient semantics

An overly thin contract forces consumers to guess:

- Does `Approved` mean funds were captured or merely authorized?
- Is `Declined` a business rejection or a technical error?
- Can `Unknown` happen on a timeout after the provider already processed the request?
- Is retrying with the same idempotency key safe?
- Is the amount in minor units or decimal?

Publish the semantics consumers need to make correct decisions. Reducing dependencies does not mean making contracts ambiguous.

### 3.2. Do not mirror the provider's entire API

If an SDK has dozens of methods while the use case only needs charge and status lookup, the port does not need to expose every method. The contract should reflect capabilities used by the application.

If another consumer needs refunds, add a separate capability or extend the port based on real needs. Avoid creating a generic interface filled with methods most consumers never use.

### 3.3. Who owns the data types?

Types appearing in a port should belong to the application's language:

- `Money` instead of `VendorAmount`.
- `PaymentReference` instead of `VendorTransactionObject`.
- `ShippingAddress` instead of `SDKAddress`.
- `NotificationMessage` instead of `ProviderPayload`.

If the port directly uses provider types, consumers remain coupled to the provider even though calls go through an interface.

## 4. Adapters translate between two models

An adapter is where the internal contract maps to the external API and back.

~~~java
public final class VendorPaymentGateway implements PaymentGateway {
    private final VendorClient client;

    public VendorPaymentGateway(VendorClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(ChargeCommand command) {
        VendorRequest request = new VendorRequest(
            command.orderId(),
            command.amount().minorUnits(),
            command.amount().currency(),
            command.idempotencyKey()
        );

        try {
            VendorResponse response = client.createPayment(request);
            return mapResponse(response);
        } catch (VendorTimeoutException exception) {
            return new PaymentResult.Unknown(command.idempotencyKey());
        } catch (VendorDeclinedException exception) {
            return new PaymentResult.Declined(mapReason(exception));
        } catch (VendorClientException exception) {
            throw new PaymentProviderUnavailableException(
                safeErrorCode(exception)
            );
        }
    }

    private PaymentResult mapResponse(VendorResponse response) {
        return switch (response.status()) {
            case ACCEPTED ->
                new PaymentResult.Approved(response.reference());
            case REJECTED ->
                new PaymentResult.Declined(response.reasonCode());
            case PROCESSING ->
                new PaymentResult.Unknown(response.reference());
        };
    }
}
~~~

This is an illustrative example; exact classes and exceptions depend on the actual SDK. The adapter translates external data types, statuses, and errors into the internal contract.

### 4.1. Request mapping

An adapter can:

- Convert `Money` into amount and currency per the provider schema.
- Convert internal addresses into structures required by the carrier.
- Normalize timezones and date-time formats.
- Attach idempotency keys, correlation IDs, or required headers.
- Strip internal fields not permitted to leave the boundary.

Consumers should not build `VendorRequest` themselves, because when the provider schema changes, every consumer would need updating.

### 4.2. Response mapping

The adapter converts external responses into internal types with clear semantics. Do not return the raw response object to consumers and force them to inspect provider statuses, optional fields, or error codes themselves.

If the provider adds a new status, the adapter can map it to a safe internal state such as `Unknown` or `UnsupportedOutcome`, depending on the contract. Never default unknown statuses to `Approved`.

### 4.3. Exception mapping

SDK exceptions can change across versions. Adapters should translate them into stable error categories understood by consumers:

- `InvalidRequest`: invalid input.
- `Rejected`: provider declined per business rules.
- `Unavailable`: unreachable or service temporarily unavailable.
- `UnknownOutcome`: request may have been processed, yet the caller does not know the result.
- `ConfigurationFailure`: invalid credentials or configuration.

Do not catch every exception and return a default value. Doing so can turn a technical failure into a false business outcome.

## 5. Adapters protect the business model from external terminology

Providers often have their own models and terms. A payment provider might use `authorized`, `captured`, `pending_review`, and `reversed`, while the application uses `PaymentAuthorized`, `PaymentSettled`, or `PaymentUnknown`.

When two models do not align, the adapter can act as an Anti-Corruption Layer: translating the external system's semantics so the internal model is not shaped by provider concepts.

For example:

| Provider concept | Internal concept | Notes |
| --- | --- | --- |
| `CAPTURED` | `PaymentSettled` | Use only when the provider confirms capture. |
| `DECLINED` | `PaymentRejected` | Keep normalized reason code. |
| `PROCESSING` | `PaymentUnknown` or `PaymentPending` | Distinguish unknown outcome from confirmed in-progress processing. |
| `REVERSED` | `PaymentReversed` | Do not treat as a refund if semantics differ. |

Do not translate enum names mechanically. Identify the business meaning and impact of each state.

Adapters can also normalize:

- Currency units and precision.
- Timezones and timestamps.
- Address codes, country codes, and postal codes.
- Pagination and sort orders.
- Error codes and retry classification.
- Null, missing-field, and default rules.

## 6. Place adapters at boundaries and wire at the composition root

The application core depends only on ports. Adapters implement ports. A composition root selects concrete adapters and injects them into consumers.

~~~mermaid
flowchart TD
    A[OrderApplicationService] --> P[PaymentGateway port]
    P -. implemented by .-> B[VendorPaymentGateway]
    B --> C[VendorClient]
    D[Spring Configuration] --> A
    D --> B
~~~

In Spring:

~~~java
@Configuration
class PaymentConfiguration {

    @Bean
    VendorClient vendorClient(PaymentProperties properties) {
        return VendorClient.builder()
            .apiKey(properties.apiKey())
            .connectTimeout(properties.connectTimeout())
            .readTimeout(properties.readTimeout())
            .build();
    }

    @Bean
    PaymentGateway paymentGateway(VendorClient client) {
        return new VendorPaymentGateway(client);
    }
}
~~~

The consumer receives the port:

~~~java
@Service
class OrderApplicationService {
    private final PaymentGateway paymentGateway;

    OrderApplicationService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }
}
~~~

`OrderApplicationService` does not know the `VendorClient` bean exists. It knows only `PaymentGateway`.

### 6.1. One port can have multiple adapters

You can have:

- `VendorAPaymentGateway` for provider A.
- `VendorBPaymentGateway` for provider B.
- `SandboxPaymentGateway` for test environments.
- `FakePaymentGateway` for unit tests.

The composition root selects the implementation based on configuration or environment. If multiple implementations coexist simultaneously, define explicit selection rules via qualifiers, profiles, or factories; avoid letting consumers distinguish providers themselves.

### 6.2. Do not let a Service Locator break boundaries

If an application service calls `ApplicationContext.getBean(VendorClient.class)`, the external dependency becomes hidden inside the consumer again. This makes testing harder and exposes the framework to the application core.

Inject ports via constructors. Instantiating and choosing adapters belongs in the composition root.

## 7. Configuration, credentials, and lifecycle of external dependencies

Adapters often manage details consumers do not need to know about.

### 7.1. Centralized configuration

Values such as endpoints, timeouts, retry limits, regions, and feature flags should be managed through typed, validated configuration.

Never hard-code credentials in adapters or commit secrets to source control. Use a secret manager or secure environment configuration mechanisms.

### 7.2. Timeouts

Timeouts should be distinguished:

- Connection timeout: time to establish a connection.
- Read/response timeout: time waiting for a response.
- Overall deadline: time budget for the entire operation, including retries.

If an SDK retries multiple times, an overall deadline should bound total duration. Otherwise, each retry can consume its own timeout and cause the use case to exceed the caller's allowed time.

### 7.3. Retries and idempotency

Retries suit certain transient failures, yet are unsafe for every operation. If a request has side effects, retries require an idempotency key or reconciliation mechanism.

The adapter should:

- Distinguish retryable errors from permanent failures.
- Keep the same idempotency key across retries of the same intent.
- Use backoff and cap attempt counts.
- Never retry a business decline as though it were a network failure.
- Return `Unknown` when it cannot determine whether the operation occurred.

Do not let the adapter, SDK, and consumer each retry unboundedly across multiple layers. Define the retry budget and where responsibility sits.

### 7.4. Resource lifecycle

HTTP clients, connection pools, executors, streams, or database connections may need proper closing. The adapter or factory owning the resource should own its lifecycle.

In Spring, a singleton bean can manage a shared client if the SDK guarantees thread safety. Check library documentation before sharing instances across requests. When `ApplicationContext` shuts down, resources must close via the appropriate mechanism.

Consumers should not call `close()` on a shared client after every charge if the adapter owns that client.

## 8. Do not couple internal transactions to provider transactions

Calling an external provider normally does not participate in the application's database transaction. If the Order Service updates an order and then calls the Payment Gateway, a network error cannot automatically roll back funds already captured at the provider.

Define explicitly:

- When order status is updated.
- Intermediate state while payment outcome is unclear.
- How retries or reconciliation run.
- Compensation if a subsequent step fails.
- How events are emitted after internal state commits.

For multi-step workflows, a Saga or process manager may be needed. An adapter only isolates provider communication; it does not by itself solve cross-service transactions.

For example, if a provider times out after receiving a capture request, the adapter must not return `Declined` merely because no response arrived. It should return `Unknown` or throw an error with equivalent semantics so the use case can reconcile using the idempotency key.

## 9. Testing ports and adapters

Separating ports from adapters enables testing consumers without calling external systems in every test.

### 9.1. Unit test consumers with fakes

A fake implementing the port can return controlled outcomes:

~~~java
final class FakePaymentGateway implements PaymentGateway {
    private PaymentResult nextResult;
    private final List<ChargeCommand> received = new ArrayList<>();

    void returns(PaymentResult result) {
        this.nextResult = result;
    }

    @Override
    public PaymentResult charge(ChargeCommand command) {
        received.add(command);
        return nextResult;
    }

    List<ChargeCommand> receivedCommands() {
        return List.copyOf(received);
    }
}
~~~

Tests for `OrderApplicationService` can verify the right command is sent and `Approved`, `Declined`, or `Unknown` is handled without a real SDK.

Fakes must adhere to the contract. If a fake always returns instantaneously while the real port can time out or return `Unknown`, tests can create a false sense of security.

### 9.2. Unit test adapters with stubs or mock servers

Verify:

- Requests are serialized properly.
- Headers, authentication, and idempotency keys are sent properly.
- Responses map into internal statuses.
- HTTP statuses and exceptions are classified properly.
- Unknown fields or responses missing data are handled safely.
- Secrets never appear in logs.

For HTTP adapters, mock servers like WireMock or MockWebServer can simulate responses, timeouts, and network errors. For SDKs that can run locally, use fake transports or fixtures per library capabilities.

### 9.3. Contract tests

A contract suite can run against multiple implementations of the same port:

~~~java
abstract class PaymentGatewayContractTest {

    protected abstract PaymentGateway gateway();

    @Test
    void mapsAcceptedPayment() {
        PaymentResult result = gateway().charge(validCommand());
        assertThat(result)
            .isInstanceOf(PaymentResult.Approved.class);
    }

    @Test
    void preservesIdempotencyForRepeatedCommand() {
        ChargeCommand command = validCommandWithStableKey();
        PaymentResult first = gateway().charge(command);
        PaymentResult second = gateway().charge(command);
        assertThat(second).isEqualTo(first);
    }
}
~~~

The test above is an illustrative skeleton. For adapters calling real providers, fixtures require a sandbox or test environment and must verify real side effects rather than only comparing two response objects.

### 9.4. Integration tests with providers or compatible environments

Integration tests verify real protocol and runtime behavior:

- Credentials and TLS.
- Request/response schemas.
- Provider sandboxes.
- Connection pools and timeouts.
- Retries, idempotency, and real failures.
- Resource cleanup.

Do not run every unit test against real providers, as tests become slow, network-dependent, and prone to side effects or fees. Select a small, representative integration suite.

### 9.5. Test when providers are unavailable

Simulate:

- DNS or connection failures.
- Timeouts before the provider receives the request.
- Timeouts after the provider already processed it.
- HTTP 429 or 5xx responses.
- Expired credentials.
- Invalid or missing-field responses.
- Provider returning a new unknown status.

Consumers must receive stable semantics for each case. Adapters must not let arbitrary SDK exceptions leak throughout the application core.

## 10. Swap providers without changing consumers

A key reason for adapters is implementation replaceability.

~~~mermaid
flowchart TD
    A[OrderApplicationService] --> P[PaymentGateway]
    P --> B[Vendor A adapter]
    P --> C[Vendor B adapter]
    P --> D[Sandbox adapter]
~~~

When switching from Vendor A to Vendor B:

1. Keep the port and semantics consumers rely on if they still fit.
2. Build a new adapter for Vendor B's API.
3. Map statuses, money, errors, and idempotency into the internal contract.
4. Run the same contract suite against the new adapter.
5. Run integration tests against Vendor B's sandbox.
6. Select the adapter via the composition root or rollout configuration.
7. Monitor outcomes and retain a fallback plan if data and transactions permit.

Consumers do not need edits simply because a provider renamed classes or endpoints. However, if the new provider lacks a guarantee the use case relies on, update the contract or workflow explicitly. An adapter cannot invent semantics the provider does not support.

## 11. Things adapters should not hide

Adapters are responsible for isolating technical details, yet must not discard information important to the business.

Do not:

- Collapse all statuses into `Success`/`Failure` if consumers must distinguish `Pending` and `Unknown`.
- Swallow exceptions and return empty data.
- Retry indefinitely in secret and mask latency.
- Round monetary amounts outside defined business rules.
- Convert timezones without defining semantics.
- Turn provider rejections into generic system errors.
- Hide the fact that a provider only supports eventual consistency.
- Ignore versions or idempotency when required by the provider.

A good abstraction hides implementation mechanics while still publishing the guarantees and constraints consumers need to use it safely.

## 12. Practical scenario: extracting a payment SDK from Order

Suppose `OrderService` calls the SDK directly:

~~~java
VendorResponse response = vendorClient.createPayment(
    new VendorRequest(
        order.getId(),
        order.getTotal().minorUnits(),
        order.getTotal().currency()
    )
);

if (response.status() == VendorStatus.CAPTURED) {
    order.markPaid(response.reference());
}
~~~

Issues:

- `Order` knows `VendorClient`, `VendorRequest`, and `VendorStatus`.
- `Order` must know the monetary units required by the provider.
- `Order` depends on SDK statuses and exceptions.
- Switching providers forces logic changes inside `Order`.
- Unit tests must mock the SDK or pull external dependencies in.

### 12.1. Create a business-oriented port

~~~java
public interface PaymentGateway {
    PaymentResult capture(ChargeCommand command);
}
~~~

### 12.2. Move the SDK into an adapter

~~~java
public final class VendorPaymentAdapter implements PaymentGateway {
    private final VendorClient client;

    public VendorPaymentAdapter(VendorClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult capture(ChargeCommand command) {
        VendorRequest request = mapRequest(command);
        VendorResponse response = client.createPayment(request);
        return mapResult(response);
    }
}
~~~

### 12.3. Consumer uses only the port

~~~java
public final class OrderPaymentService {
    private final PaymentGateway gateway;

    public OrderPaymentService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    public void pay(Order order) {
        PaymentResult result = gateway.capture(
            new ChargeCommand(
                order.id(),
                order.total(),
                order.paymentIdempotencyKey()
            )
        );

        if (result instanceof PaymentResult.Approved approved) {
            order.markPaid(approved.paymentReference());
        } else if (result instanceof PaymentResult.Declined declined) {
            order.markPaymentRejected(declined.reasonCode());
        } else {
            order.markPaymentPending();
        }
    }
}
~~~

`OrderPaymentService` does not know the concrete provider. It still knows the required business states. The adapter isolates the SDK, while the application service orchestrates the use case and updates `Order` based on the outcome.

In systems combining database transactions and external providers, avoid keeping database transactions open while waiting on long network calls unless necessary. Define state transitions, idempotency, and reconciliation procedures for `Unknown` outcomes.

## 13. When is a dedicated adapter unnecessary?

Adapters carry costs: extra classes, mapping, tests, and indirection. Not every library needs a wrapper layer.

A dedicated adapter may be unnecessary when:

- The dependency is small, stable, and used in only one place.
- Library types do not leak into the domain or public contracts.
- There is no need to swap implementations and change risk is low.
- A wrapper merely forwards every method without protecting semantics or lifecycle.

Consider an adapter when:

- The dependency appears across multiple consumers.
- The provider's API clashes with business language.
- Errors, statuses, units, or schemas require translation.
- Timeouts, retries, authentication, and lifecycles must be controlled.
- Swapping providers or libraries is plausible.
- You want to test the application core independently of infrastructure.

Do not create a `GenericExternalService` merely to lump all external calls together. Each port should represent a cohesive capability with a clear owner and consumers.

## 14. Process for isolating an external dependency

1. **Locate dependency points:** identify where external SDKs, frameworks, or APIs are invoked.
2. **List consumers:** find use cases and modules using provider types or exceptions.
3. **Define needs:** record inputs, outputs, errors, side effects, timing, and lifecycle required by consumers.
4. **Define the port:** use application-owned data types and language.
5. **Write the adapter:** map provider requests, responses, errors, and configuration.
6. **Wire at the composition root:** inject the port into consumers via dependency injection.
7. **Test consumers:** use fakes or mock ports to verify use case behavior.
8. **Test the adapter:** verify mapping and errors using fixtures or mock servers.
9. **Integration test:** run a focused suite against the real SDK/provider or sandbox.
10. **Assess failure modes:** timeouts, retries, duplicates, rate limits, and unknown outcomes.
11. **Migrate consumers:** strip provider imports and types from the application core.
12. **Check the dependency graph:** confirm dependencies do not point backward from core to adapter.

If the port contract must change, treat it as an internal API change and evaluate all consumers of that port. Avoid reshaping the port around every minor SDK detail if doing so leaks the provider back in.

## 15. Common mistakes

**Merely renaming the SDK with an interface.** If the port still accepts and returns provider types, coupling is not isolated. Use application-owned models.

**Placing the port in the provider module.** Consumers still depend on the external module to get the abstraction. Place contracts on the consumer side or in a stable contract module with a clear owner.

**Putting business logic into the adapter.** Adapters should translate and communicate. Invariants and business decisions belong in the domain/application layer.

**Swallowing all exceptions.** Consumers lose the ability to distinguish rejections, transient errors, and unknown outcomes. Map errors by semantics.

**Retrying without idempotency.** Operations with side effects can execute multiple times. Keep keys stable and cap retries.

**Letting consumers manage credentials and client lifecycles.** Provider configuration and resources get duplicated everywhere. Move them into adapters/factories and the composition root.

**Creating one massive adapter for every provider.** Unrelated capabilities get bundled together, causing changes in one provider to affect others. Split by responsibility.

**Using fakes that mismatch real contracts.** Tests pass while the real adapter has different timeouts, states, or errors. Run contract suites and appropriate integration tests.

**Hiding the `Unknown` state.** Timeouts can happen after the provider already executed a side effect. Preserve unknown states and have a reconciliation process.

**Creating abstractions for every dependency.** Forwarding wrappers that protect no volatile decision add complexity without reducing coupling. Create boundaries only when there is concrete value.

## 16. Review checklist

- Do consumers directly depend on provider SDKs or types?
- Does the port express capabilities in the application's language?
- Does the port include sufficient input, output, error, and timing semantics?
- Does the adapter translate requests, responses, statuses, and exceptions?
- Do any provider data types or enums leak across the boundary?
- Are credentials, endpoints, timeouts, and retries centrally managed?
- Does idempotency protect side effects on retry?
- Are `Unknown` outcomes or timeouts represented properly?
- Do resources and client lifecycles have a clear owner?
- Does the composition root wire the adapter without exposing implementation details to consumers?
- Can consumers be unit tested using a fake port?
- Does the adapter have appropriate contract tests and integration tests?
- Can the provider be swapped without editing consumers when semantics hold?
- Is the adapter hiding real constraints or containing business logic?
- Is the abstraction small and cohesive enough to justify maintenance cost?

Adapters place external dependencies behind contracts controlled by the application. Consumers know the capabilities, data, and semantics they need; adapters handle communicating with SDKs or providers, translating models, and managing errors, configuration, and lifecycles. When ports are designed around real needs, applications can swap libraries or providers with impact localized at boundaries. Contract tests and integration tests verify adapters honor their commitments, while the application core stays independent and maintainable.
