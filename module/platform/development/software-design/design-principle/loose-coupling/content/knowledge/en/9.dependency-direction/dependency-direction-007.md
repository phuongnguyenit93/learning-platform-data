# Isolating External Dependencies at the Application Boundary

An application often has to communicate with databases, payment gateways, email services, identity systems, message brokers, or partner APIs. These systems are necessary for the application to operate, yet how they are implemented can change: a vendor updates an SDK, a protocol changes, a database is replaced, or an external service experiences failures.

If business logic directly calls the libraries or APIs of those systems, technical dependencies spread deep into the application. Many classes must know vendor-specific request structures, responses, exceptions, and configurations. When an integration changes, the team must edit and retest many places.

**Isolating external dependencies at the application boundary** is an organization style in which the business core describes collaboration needs via application-owned contracts; adapters at the boundary translate those contracts into concrete communication with external systems. Consequently, business logic focuses on application rules while integration details are confined to where data and control cross the boundary.

This approach supports Dependency Inversion, Dependency Injection, and loose coupling design: the core does not depend directly on external SDKs or protocols, and an adapter can be replaced without altering committed business behavior.

## 1. Where Is the Application Boundary?

The application boundary is where control flow or data enters or leaves the core. Some examples:

- An HTTP request arrives from a browser into the application.
- A command-line instruction or background job triggers a use case.
- The application reads or writes data via a database.
- The application asks a payment provider to process a transaction.
- The application emits events via a message broker.
- The application retrieves the current time, sends emails, or writes files.

We can divide this into two directions:

- **Inbound dependencies into the application:** an HTTP controller, CLI, message consumer, or scheduler calls an application use case.
- **Outbound dependencies out of the application:** a use case needs to save data, emit events, or call an external service.

A boundary component translates external protocols or data models into types the core understands. The core does not need to know whether a request arrived from HTTP or a message queue, nor whether data is persisted in PostgreSQL or another service.

```mermaid
flowchart LR
    subgraph Inbound["Inbound Adapters"]
        HTTP[HTTP Controller]
        MSG[Message Consumer]
        CLI[CLI / Scheduler]
    end

    subgraph Core["Application Core"]
        UC[Use Case]
        PORTS[Ports / Contracts]
        UC --- PORTS
    end

    subgraph Outbound["Outbound Adapters"]
        DB[Database Adapter]
        PAY[Payment Adapter]
        EVT[Event Publisher]
    end

    HTTP --> UC
    MSG --> UC
    CLI --> UC
    UC --> PORTS
    PORTS -. implemented by .-> DB
    PORTS -. implemented by .-> PAY
    PORTS -. implemented by .-> EVT
```

The diagram shows runtime collaboration direction and source-code dependency direction. Inbound adapters call into the core through use-case contracts; outbound adapters implement the ports the core needs. Concrete libraries and protocols reside on the adapter side.

## 2. Place Contracts Where the Need Is Owned

A common mistake is taking a vendor's API as an internal interface. For instance, an application might create an interface identical to a payment SDK with dozens of vendor-specific parameters, data types, and exceptions. In that case, the core remains bound to the external model despite having an interface.

Contracts should be designed around **application needs**. If a use case only needs to request payment collection and know the outcome, the port can express just those two things:

```java
record ChargeRequest(
        OrderId orderId,
        Money amount,
        String idempotencyKey) {
}

sealed interface ChargeResult {
    record Approved(PaymentReference reference)
            implements ChargeResult {}

    record Declined(PaymentDeclineReason reason)
            implements ChargeResult {}

    record TemporarilyUnavailable()
            implements ChargeResult {}

    record OutcomeUnknown()
            implements ChargeResult {}
}

interface PaymentPort {
    ChargeResult charge(ChargeRequest request);
}
```

Types such as `Money`, `OrderId`, `PaymentReference`, and `PaymentDeclineReason` belong to the application model. They express business meaning, not SDK request/response types.

This port does not need to know whether the provider uses REST, gRPC, or a Java library. Nor does it force the use case to handle proprietary exceptions like `AcmeTimeoutException` or `AcmeCardDeclinedException`. The adapter translates those details into the defined results.

A good contract should be small enough to describe real needs, yet complete regarding inputs, outputs, errors, timeouts, and observable commitments. Do not create an interface just to copy every method of an SDK.

## 3. Adapters Isolate SDKs and External Protocols

An adapter is a component that implements a port and communicates with a concrete system. Adapters typically handle:

- Building requests in the provider's format.
- Converting internal data types into external data types.
- Invoking the SDK or HTTP client.
- Mapping responses into business outcomes.
- Translating technical exceptions into errors or outcomes defined by the public contract.
- Applying timeouts, authentication, retry limits, and appropriate telemetry.

For example, a payment adapter using a vendor's SDK:

```java
class AcmePaymentAdapter implements PaymentPort {
    private final AcmePaymentClient client;

    AcmePaymentAdapter(AcmePaymentClient client) {
        this.client = client;
    }

    @Override
    public ChargeResult charge(ChargeRequest request) {
        AcmeChargeCommand command = new AcmeChargeCommand(
                request.orderId().value(),
                request.amount().minorUnits(),
                request.amount().currencyCode(),
                request.idempotencyKey());

        try {
            AcmeChargeResponse response = client.charge(command);

            if (response.approved()) {
                return new ChargeResult.Approved(
                        new PaymentReference(response.paymentId()));
            }

            return new ChargeResult.Declined(
                    mapDeclineReason(response.declineCode()));

        } catch (AcmeTimeoutException ex) {
            return new ChargeResult.OutcomeUnknown();

        } catch (AcmeConnectionException ex) {
            // Use this result only when we know the request was not sent.
            return new ChargeResult.TemporarilyUnavailable();
        }
    }

    private PaymentDeclineReason mapDeclineReason(String code) {
        return switch (code) {
            case "INSUFFICIENT_FUNDS" ->
                    PaymentDeclineReason.INSUFFICIENT_FUNDS;
            case "CARD_EXPIRED" ->
                    PaymentDeclineReason.PAYMENT_METHOD_EXPIRED;
            default ->
                    PaymentDeclineReason.OTHER_DECLINE;
        };
    }
}
```

This is an illustrative example; class and exception names belong to a hypothetical SDK. The key point is that `Acme*` types appear only in the adapter. `PaymentPort` and use cases do not have to import them.

If the vendor updates its SDK or decline codes, the adapter can be updated to continue fulfilling the contract. If the application switches to another provider, a new adapter can be written implementing the same `PaymentPort`.

Do not let adapters return raw SDK responses or throw vendor-specific exceptions across the boundary. Doing so leaks integration details and forces other components to know how to handle them.

## 4. The Core Calls Ports Instead of Calling External Systems Directly

A use case orchestrates the business flow and depends only on the contracts it needs. For example:

```java
interface PlaceOrderUseCase {
    PlaceOrderResult execute(PlaceOrderCommand command);
}

class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;
    private final PaymentPort payments;

    PlaceOrderService(
            OrderRepository orders,
            PaymentPort payments) {
        this.orders = orders;
        this.payments = payments;
    }

    @Override
    public PlaceOrderResult execute(PlaceOrderCommand command) {
        Order order = Order.create(command);
        orders.save(order);

        ChargeRequest request = new ChargeRequest(
                order.id(),
                order.total(),
                command.idempotencyKey());

        ChargeResult result = payments.charge(request);

        if (result instanceof ChargeResult.Approved approved) {
            order.markPaid(approved.reference());
            orders.save(order);
            return PlaceOrderResult.accepted(order.id());
        }

        if (result instanceof ChargeResult.Declined declined) {
            order.markPaymentDeclined(declined.reason());
            orders.save(order);
            return PlaceOrderResult.paymentDeclined(order.id());
        }

        return PlaceOrderResult.paymentPending(order.id());
    }
}
```

The use case knows the order placement workflow and the meaning of payment outcomes. It does not know endpoints, JSON, auth tokens, or how the SDK builds requests. If another provider returns different error codes, the adapter maps them into the corresponding `PaymentDeclineReason`.

This shortened snippet illustrates dependency direction. A real application must explicitly define transaction boundaries, handling of uncertain outcomes after timeouts, and transaction reconciliation. Never treat a timeout as definitive proof that payment failed: the provider may have processed the transaction while the response was lost. Idempotency keys and status query workflows help prevent double-charging.

## 5. Dependency Inversion Directs Dependencies Toward the Core

The Dependency Inversion Principle (DIP) requires that high-level policies not depend directly on low-level details. Both should depend on appropriate abstractions; abstractions should not be dictated by implementation details.

When isolating integrations:

- The use case is the high-level business policy.
- `PaymentPort` is the abstraction describing the application's payment need.
- `AcmePaymentAdapter` is the technical detail implementing that abstraction.
- The adapter references the port and business types; the core does not reference back to the SDK.

Source-code dependency direction:

```mermaid
flowchart BT
    PORT[PaymentPort - application abstraction]
    CORE[PlaceOrderService - business policy]
    ADAPTER[AcmePaymentAdapter - integration detail]
    SDK[Acme SDK / HTTP API]

    CORE --> PORT
    ADAPTER -. implements .-> PORT
    ADAPTER --> SDK
```

At runtime, the use case invokes methods on the injected adapter object. In source code, however, the adapter depends on the application's abstraction. This inversion prevents the core from being bound to a vendor.

Not every class needs an interface. Create ports at boundaries where there is a need for substitution, independent testing, or isolating a technical decision likely to change. A meaningless abstraction or one merely copying an SDK complicates design without actually reducing dependencies.

## 6. Dependency Injection and Composition Root

After defining ports and adapters, the application must connect them at startup. **Dependency Injection** supplies implementations to components that need them. The **Composition Root** is the centralized place that configures and wires the application's objects.

Simple example:

```java
class ApplicationConfiguration {
    PlaceOrderService placeOrderService(
            DataSource dataSource,
            AcmePaymentClient paymentClient) {

        OrderRepository orderRepository =
                new SqlOrderRepository(dataSource);

        PaymentPort paymentPort =
                new AcmePaymentAdapter(paymentClient);

        return new PlaceOrderService(
                orderRepository,
                paymentPort);
    }
}
```

In applications using a DI framework, wiring may be done via configuration or annotations. The principle remains the same: use cases receive dependencies via constructors, while startup configuration decides which concrete adapters are used.

Benefits of this organization:

- Swapping adapters does not force modifying business logic.
- Unit tests can inject fakes or stubs.
- Development environments can use simulated adapters, while production uses adapters connected to real services.
- Configuration, credentials, and endpoints stay in the integration layer or application configuration.
- Dependencies are visible right in constructors, making components easier to inspect and understand.

Avoid letting use cases instantiate `new AcmePaymentClient(...)`, read environment variables, or query a service locator themselves. Those approaches hide dependencies and pull infrastructure details into the core.

## 7. Isolate Inbound Dependencies Too

Inbound adapters must also translate external data into the application's model. For example, an HTTP controller receives JSON and calls a use case:

```java
record PlaceOrderHttpRequest(
        String customerId,
        List<OrderLineHttpRequest> lines) {
}

class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    HttpResponse create(PlaceOrderHttpRequest request) {
        PlaceOrderCommand command = new PlaceOrderCommand(
                new CustomerId(request.customerId()),
                request.lines().stream()
                        .map(line -> new OrderLineCommand(
                                new ProductId(line.sku()),
                                line.quantity()))
                        .toList());

        PlaceOrderResult result = placeOrder.execute(command);
        return toHttpResponse(result);
    }
}
```

The controller is an inbound adapter. It is responsible for understanding HTTP, JSON, headers, and status codes. The use case does not need to know `HttpRequest`, `HttpResponse`, or web framework annotations.

Multiple inbound adapters can exist for the same use case: an HTTP controller, a message consumer, a CLI, or a scheduler. All call the same application contract while translating data according to their respective protocols.

This makes business rules reusable and prevents a use case from being tightly coupled to how users or other systems invoke it.

## 8. Translating Models at the Boundary

An external integration typically has its own data model. Do not pass partner DTOs directly into the core, because changes in partner APIs will spread into business logic.

An adapter can serve as an **Anti-Corruption Layer**: translating external models into meaningful application models and preventing concepts from external systems from distorting internal models.

For example, a payment provider uses codes:

```text
00 = Approved
05 = Do not honor
51 = Insufficient funds
54 = Expired card
```

The application can define:

```java
enum PaymentDeclineReason {
    INSUFFICIENT_FUNDS,
    PAYMENT_METHOD_EXPIRED,
    OTHER_DECLINE
}
```

The adapter translates provider codes into the internal enum. The use case does not need to know codes `51` or `54`, and if another provider uses completely different codes, only the adapter needs to change.

Mapping rules should be tested because that is where two models meet. If an unknown code arrives, the adapter must handle it according to published policy: preserve the original code safely for diagnostics, map to a fallback case, or return an unsupported result. Do not guess that an unfamiliar code means a specific success or failure.

## 9. Error Handling and Reliability at the Boundary

External dependencies can be slow, disconnect, rate-limit, or return invalid data. Adapters are the right place to translate protocol and library errors into outcomes the core can understand.

Distinguish:

- **Business errors:** requests rejected by policy, such as payment declined.
- **Transient errors:** timeouts, lost connections, or overloaded services.
- **Configuration or authentication errors:** wrong credentials, invalid endpoints, or access denied.
- **Data/contract errors:** responses missing required fields, malformed formats, or uninterpretable values.

Policies commonly applied in adapters or integration layers include:

- **Timeouts:** bounding wait times so requests do not hold resources indefinitely.
- **Conditional retries:** retrying only when operations are safe or have idempotency keys.
- **Circuit breakers:** temporarily halting calls to a continuously failing service to avoid worsening outages.
- **Bulkheads / concurrency limits:** capping concurrent requests so one integration's failure does not exhaust all resources.
- **Telemetry:** recording latency, timeouts, result codes, and correlation IDs for investigation.

Do not collapse all errors into a generic outcome like `FAILED` if the use case needs to distinguish business declines from transient errors. Contracts should be clear enough for the use case to decide whether to retry, wait, or report failure.

Nor should adapters mask all errors by returning fake data or defaulting to success. Error handling must align with business commitments and remain observable in logs/metrics without exposing secrets or sensitive data.

## 10. Testing Core and Adapters Independently

Isolating dependencies makes it possible to test each side through contracts.

### Unit Tests for Use Cases

Inject fake ports to verify business rules without calling real providers:

```java
class FakePaymentPort implements PaymentPort {
    private ChargeResult nextResult;

    void returnNext(ChargeResult result) {
        this.nextResult = result;
    }

    @Override
    public ChargeResult charge(ChargeRequest request) {
        return nextResult;
    }
}

@Test
void approvedPaymentMarksOrderAsPaid() {
    FakePaymentPort payments = new FakePaymentPort();
    payments.returnNext(
            new ChargeResult.Approved(
                    new PaymentReference("PAY-1001")));

    InMemoryOrderRepository orders =
            new InMemoryOrderRepository();

    PlaceOrderService service =
            new PlaceOrderService(orders, payments);

    PlaceOrderResult result = service.execute(sampleCommand());

    assertTrue(result.accepted());
    assertEquals(
            OrderStatus.PAID,
            orders.lastSaved().status());
}
```

Unit tests can also verify declined cases, timeouts, or uncertain outcomes. The goal is verifying that the use case handles the contract properly without needing to know how the SDK performs HTTP calls.

### Contract Tests for Adapters

Contract tests verify that adapters conform to ports:

- Internal requests map to provider requests with accurate units and identifiers.
- Success responses map to `Approved`.
- Decline codes map to accurate business reasons.
- Timeouts translate into `OutcomeUnknown`; connection errors count as temporarily unavailable only when the adapter knows the request was not sent.
- Unknown codes are handled per defined policy.
- Idempotency keys are forwarded accurately when supported by the provider.

Contract tests can run against mock servers or vendor sandboxes. These tests focus on observable adapter behavior.

### Integration Tests

Integration tests verify wiring with real systems or compatible environments: database connectivity, serialization, authentication, timeout configuration, and network communication. Not every unit test needs to spin up full infrastructure.

## 11. When Do You Need a Dedicated Adapter?

A dedicated adapter is typically useful when:

- The application calls a third-party service or library.
- There is a likelihood of changing vendors or protocols.
- The core needs protection from external data types and exceptions.
- Dependencies need to be simulated in unit tests.
- Multiple use cases share one integration and need unified policies.
- Retries, timeouts, authentication, or mapping need centralized control.

Not every function call needs an adapter. A pure, stable utility that does not form a significant technical boundary can be used directly. Adding a layer is only useful when it isolates a decision likely to change or clarifies collaboration responsibilities.

An overly thin adapter that merely forwards each parameter without hiding external data types, errors, or protocols may deliver no benefit. Design ports around application needs and let adapters genuinely translate across the boundary.

## 12. Common Mistakes

- **Use cases calling SDKs directly:** business logic depends on vendor data types, exceptions, and configuration details.
- **Ports copying external APIs:** internal interfaces remain dictated by partner models and changes.
- **Passing external DTOs through the core:** every component must know the provider's response structure.
- **Putting business rules in controllers:** logic gets tied to HTTP and becomes hard to reuse from messages or CLIs.
- **Creating adapters without mapping errors:** technical exceptions still leak across boundaries.
- **Instantiating dependencies inside use cases:** dependency injection is bypassed and unit tests are hard to isolate.
- **Retrying every request:** non-idempotent operations may execute multiple times, causing duplicate charges or duplicate records.
- **Over-fragmenting abstractions:** many interfaces without meaningful boundaries make collaboration flows hard to trace.
- **Skipping adapter tests:** core unit tests pass while real integration has wrong units, wrong codes, or protocol bugs.

## 13. Process for Isolating an External Dependency

When integrating a new service or refactoring a direct call inside business logic, you can follow these steps:

1. **Identify the business need:** what does the use case need to accomplish and what information does it need from the external system?
2. **Define the port:** create a small contract using application-model data types; specify outcomes and errors.
3. **Create the adapter:** place SDKs, HTTP clients, external DTOs, authentication, and mapping inside the adapter.
4. **Invert dependencies:** have the use case reference the port; have the adapter implement the port.
5. **Inject at the composition root:** provide the right implementation via constructor or DI container.
6. **Define reliability policies:** timeouts, retries, idempotency, circuit breakers, and error policies per business requirements.
7. **Test across boundaries:** unit-test the core with fakes, contract-test adapters, and integration-test real communication.
8. **Monitor after deployment:** observe errors, latency, retries, and result codes to spot changes at the provider.

## 14. Integration Boundary Review Checklist

- [ ] Does the core depend only on contracts reflecting application needs?
- [ ] Do vendor SDKs, HTTP clients, and DTOs appear only in adapters?
- [ ] Are external data types mapped into internal models at the boundary?
- [ ] Do external exceptions and error codes stay contained without leaking through public contracts?
- [ ] Are adapters supplied via Dependency Injection at the composition root?
- [ ] Do use cases avoid instantiating or looking up infrastructure services themselves?
- [ ] Are timeouts, retries, and idempotency defined per operation type?
- [ ] Are there policies for transient errors, business errors, and invalid responses?
- [ ] Can core unit tests run with fakes or stubs?
- [ ] Do adapters have contract tests, and are integrations tested at an appropriate scope?
- [ ] Is telemetry sufficient to track integration health without leaking sensitive data?

Isolating external dependencies at the application boundary lets the core retain control over models and business rules. External systems are accessed through meaningful ports, while adapters handle protocol, data, and error translation. Combining Dependency Inversion, Dependency Injection, and contract testing allows teams to change vendors or integration implementations with a smaller blast radius while keeping collaboration between components stable.
