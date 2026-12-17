# Driving Port and Adapter Design from Usage Needs

When an application needs to receive HTTP requests, read data from a database, or call external services, technical details can quickly creep into business logic. One way to keep boundaries clear is **ports and adapters** design (also known as hexagonal architecture). This approach starts from the behavior the application must provide and the capabilities that behavior needs to use. From those needs, you identify ports and then write adapters to connect to specific frameworks or systems.

In Test-Driven Development (TDD), tests help discover these needs before implementation. You can describe a use case with a test, define inputs and expected outcomes, and recognize which external capabilities the application must collaborate with. Ports emerge from that usage contract rather than being copied from a library or vendor API.

## 1. What Are Ports and Adapters?

A **port** is a contract describing how the application interacts with an external role. Ports are typically expressed as interfaces or abstract types. They represent what the application needs or provides, phrased in the language of the use case and domain.

An **adapter** is a component that translates between a port's contract and a specific external world. An adapter can translate an HTTP request into an application command, translate an order-saving call into SQL statements, or translate an internal payment request into a vendor API call.

There are two common groups of ports:

- **Inbound/driver port:** describes behavior the application provides to external actors or systems. Examples: `PlaceOrderUseCase` or `CancelSubscriptionUseCase`.
- **Outbound/driven port:** describes capabilities the application needs from the outside to carry out a use case. Examples: `OrderRepositoryPort`, `PaymentPort`, or `NotificationPort`.

Inbound adapters call inbound ports. Outbound adapters implement outbound ports. Application logic depends on the contracts it defines; adapters depend on those contracts to connect frameworks and infrastructure.

```mermaid
flowchart LR
    Actor[User or calling system] --> InAdapter[Inbound adapter: HTTP / CLI]
    InAdapter --> InPort[Inbound port: Use case]
    InPort --> Core[Application and domain logic]
    Core --> OutPort[Outbound port: Repository / Payment]
    OutPort --> OutAdapter[Outbound adapter: SQL / Vendor API]
    OutAdapter --> External[(External systems)]
```

The diagram shows the conceptual dependency direction: the application core defines the contracts it needs; adapters implement or invoke those contracts to bridge with the outside world.

## 2. Starting from Usage Needs

Do not start with the question "which interfaces do we need for this framework?" Start by identifying who uses the application, what they want to accomplish, and what outcomes the system must produce.

A practical workflow consists of these steps:

1. **Identify the actor and goal.** For example, a customer wants to place an order containing a product SKU, quantity, and payment method.
2. **Describe scenarios in business language.** When stock is available and payment is approved, the order is confirmed. When out of stock, the order is not charged.
3. **Write a test through the desired usage.** Create a test that calls a use case with an order command and checks the result. You do not yet need to decide whether the request comes from REST, GraphQL, or the command line.
4. **List external capabilities the use case needs.** For example: checking/reserving inventory, charging payment, and saving the order.
5. **Define a minimal port for each capability.** Choose names, parameters, and results in the application's language. Include in the contract only the operations the use case genuinely needs.
6. **Write adapters at the boundaries.** One adapter translates external requests into use-case commands; other adapters translate outbound ports into SQL or vendor APIs.
7. **Test each boundary.** Test the core with fakes/stubs; test adapters against appropriate contracts or test systems.

Writing tests first clarifies contracts before choosing implementation details. If a test struggles to call a use case because it has to spin up an HTTP server, connect to a database, or construct a vendor SDK, that is a signal the boundary is not yet cleanly separated.

## 3. Example: Order Placement Use Case

Suppose an application needs to provide order placement behavior. The rules in this example are:

- If sufficient stock cannot be reserved, return `OUT_OF_STOCK` and do not charge payment.
- If stock is reserved but payment is declined, release the reserved stock and return `PAYMENT_DECLINED`.
- If payment succeeds, save the order in the `PAID` state and return `PAID`.

This is the application's usage contract. We can represent the command, result, and inbound port as follows:

```java
record PlaceOrderCommand(
        String orderId,
        String sku,
        int quantity,
        long amountInCents) {}

enum PlaceOrderStatus {
    PAID,
    OUT_OF_STOCK,
    PAYMENT_DECLINED
}

record PlaceOrderResult(PlaceOrderStatus status) {}

interface PlaceOrderUseCase {
    PlaceOrderResult place(PlaceOrderCommand command);
}
```

`PlaceOrderUseCase` is the inbound port. It makes no mention of HTTP requests, controllers, or specific frameworks. A REST adapter can call this port; a CLI adapter or a queue consumer can also use the exact same contract.

### Defining Outbound Ports from Use Case Needs

The use case needs three capabilities: reserving/releasing stock, charging payment, and saving the order. Outbound port contracts can be defined as follows:

```java
interface InventoryPort {
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

enum PaymentStatus {
    APPROVED,
    DECLINED
}

interface PaymentPort {
    PaymentStatus charge(String orderId, long amountInCents);
}

interface OrderRepositoryPort {
    void save(Order order);
}

enum OrderStatus {
    PAID
}

record Order(
        String id,
        String sku,
        int quantity,
        long amountInCents,
        OrderStatus status) {}
```

These interfaces are named after the capabilities the application needs. They do not expose payment provider request/response types, SQL statements, or framework annotations.

### Implementing the Use Case Depending on Ports

```java
final class PlaceOrderService implements PlaceOrderUseCase {
    private final InventoryPort inventory;
    private final PaymentPort payment;
    private final OrderRepositoryPort orders;

    PlaceOrderService(
            InventoryPort inventory,
            PaymentPort payment,
            OrderRepositoryPort orders) {
        this.inventory = inventory;
        this.payment = payment;
        this.orders = orders;
    }

    @Override
    public PlaceOrderResult place(PlaceOrderCommand command) {
        boolean reserved = inventory.reserve(
                command.sku(), command.quantity());
        if (!reserved) {
            return new PlaceOrderResult(PlaceOrderStatus.OUT_OF_STOCK);
        }

        PaymentStatus paymentStatus = payment.charge(
                command.orderId(), command.amountInCents());
        if (paymentStatus == PaymentStatus.DECLINED) {
            inventory.release(command.sku(), command.quantity());
            return new PlaceOrderResult(PlaceOrderStatus.PAYMENT_DECLINED);
        }

        Order order = new Order(
                command.orderId(),
                command.sku(),
                command.quantity(),
                command.amountInCents(),
                OrderStatus.PAID);
        orders.save(order);
        return new PlaceOrderResult(PlaceOrderStatus.PAID);
    }
}
```

The service does not know whether inventory lives in memory or in an inventory service, whether payment runs over HTTP or an SDK, or whether orders are saved via JDBC or another data store. It merely orchestrates the capabilities expressed in the ports.

This example omits concerns such as timeouts after a provider may have already charged, idempotency handling, and save failures after successful payment. In a real system, these cases must be specified as explicit behaviors and consistency policies before finalizing port contracts.

## 4. Using Tests to Discover Port Contracts

Before writing real adapters, you can test the use case with simple fakes. A fake holds state in memory; a stub provides predefined responses. The following tests focus on business behavior and the interactions needed to maintain consistent state.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

final class FakeInventory implements InventoryPort {
    private int available;

    FakeInventory(int available) {
        this.available = available;
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        if (quantity > available) return false;
        available -= quantity;
        return true;
    }

    @Override
    public void release(String sku, int quantity) {
        available += quantity;
    }
}

final class StubPayment implements PaymentPort {
    private final PaymentStatus response;

    StubPayment(PaymentStatus response) {
        this.response = response;
    }

    @Override
    public PaymentStatus charge(String orderId, long amountInCents) {
        return response;
    }
}

final class FakeOrderRepository implements OrderRepositoryPort {
    final List<Order> saved = new ArrayList<>();

    @Override
    public void save(Order order) {
        saved.add(order);
    }
}

class PlaceOrderServiceTest {
    @Test
    void savesPaidOrderWhenInventoryAndPaymentSucceed() {
        FakeInventory inventory = new FakeInventory(5);
        FakeOrderRepository orders = new FakeOrderRepository();
        PlaceOrderService service = new PlaceOrderService(
                inventory,
                new StubPayment(PaymentStatus.APPROVED),
                orders);
        PlaceOrderCommand command = new PlaceOrderCommand(
                "order-1", "BOOK-1", 2, 4_000);

        PlaceOrderResult result = service.place(command);

        assertEquals(PlaceOrderStatus.PAID, result.status());
        assertEquals(1, orders.saved.size());
        assertEquals(OrderStatus.PAID, orders.saved.get(0).status());
    }

    @Test
    void releasesReservedStockWhenPaymentIsDeclined() {
        FakeInventory inventory = new FakeInventory(5);
        FakeOrderRepository orders = new FakeOrderRepository();
        PlaceOrderService service = new PlaceOrderService(
                inventory,
                new StubPayment(PaymentStatus.DECLINED),
                orders);
        PlaceOrderCommand command = new PlaceOrderCommand(
                "order-2", "BOOK-1", 2, 4_000);

        PlaceOrderResult result = service.place(command);

        assertEquals(PlaceOrderStatus.PAYMENT_DECLINED, result.status());
        assertEquals(5, inventory.available);
        assertEquals(0, orders.saved.size());
    }
}
```

The tests invoke the inbound port like a real consumer and replace outbound ports with fakes/stubs. They reveal the minimal contract the use case requires: inventory can reserve and release stock, the payment port returns a status, and the repository receives paid orders. If a test is forced to know SQL details or payment SDK data types, the contract may be leaking adapter details.

## 5. Inbound Adapters Translate External Needs into Use Cases

An inbound adapter receives an external format and translates it into an application command. For example, an HTTP adapter might receive a JSON request, validate basic formatting, construct a `PlaceOrderCommand`, call `PlaceOrderUseCase`, and map the result to an HTTP status code.

```java
record PlaceOrderHttpRequest(
        String orderId,
        String sku,
        int quantity,
        long amountInCents) {}

record PlaceOrderHttpResponse(String status) {}

final class PlaceOrderHttpAdapter {
    private final PlaceOrderUseCase useCase;

    PlaceOrderHttpAdapter(PlaceOrderUseCase useCase) {
        this.useCase = useCase;
    }

    PlaceOrderHttpResponse handle(PlaceOrderHttpRequest request) {
        PlaceOrderResult result = useCase.place(new PlaceOrderCommand(
                request.orderId(),
                request.sku(),
                request.quantity(),
                request.amountInCents()));

        return new PlaceOrderHttpResponse(result.status().name());
    }
}
```

This is a simplified example of data translation. A real HTTP adapter also needs authentication, input validation, error-to-status mapping, and security handling. Those details belong in the adapter or an appropriate boundary layer and should not force the use case to depend on `HttpServletRequest`, controller annotations, or framework response types.

Another inbound adapter, such as a message queue consumer, can build the same `PlaceOrderCommand` from a message. Multiple entry points can invoke one inbound port without duplicating business logic.

## 6. Outbound Adapters Translate Ports into Concrete Technologies

An outbound adapter implements a port defined by the application. For example, `SqlOrderRepositoryAdapter` implements `OrderRepositoryPort` and maps `Order` into storage statements. `AcmePaymentAdapter` implements `PaymentPort`, converts `orderId` and the amount into a payment SDK request, and translates the vendor response into `PaymentStatus`.

```java
final class AcmePaymentAdapter implements PaymentPort {
    private final AcmePaymentClient client;

    AcmePaymentAdapter(AcmePaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentStatus charge(String orderId, long amountInCents) {
        AcmeChargeResponse response = client.charge(
                new AcmeChargeRequest(orderId, amountInCents));

        return switch (response.resultCode()) {
            case "00" -> PaymentStatus.APPROVED;
            case "05" -> PaymentStatus.DECLINED;
            default -> throw new PaymentProviderException(
                    "Unexpected payment response: " + response.resultCode());
        };
    }
}
```

Types like `AcmePaymentClient`, `AcmeChargeRequest`, `AcmeChargeResponse`, and `PaymentProviderException` represent the vendor's specific API. They appear only in the adapter. If you switch vendors, most changes stay within the new adapter and application wiring configuration; the use case continues using `PaymentPort`.

## 7. Testing at Each Boundary

An architecture with ports does not mean you only test the core. Each layer has an appropriate kind of test:

| Location | What to Verify | Appropriate Testing Approach |
|---|---|---|
| Use case / application core | Business rules, results, and outbound port coordination | Unit tests with fakes, stubs, or minimal mocks |
| Inbound adapter | Requests/messages are converted into proper commands; results and errors are mapped properly | Adapter tests with a fake or mock use case at the inbound port |
| Outbound adapter | Internal data is converted properly into requests/SQL and responses are mapped properly | Contract tests, tests with mock clients, or vendor test environments |
| Real connections | Configuration, serialization, transactions, queries, and actual communication | Integration tests with a real test database or test service |

For example, unit tests of `PlaceOrderService` do not prove that SQL statements in the adapter save to the right columns. A test of `SqlOrderRepositoryAdapter` against a test database verifies data is persisted and read back. Similarly, testing the payment adapter with a fake client verifies response code mapping; contract or integration tests against a test environment verify real communication with the vendor.

## 8. Principles for Designing Good Ports

- **Design from the consumer.** Ports should reflect the use case's needs. Name them in business language like `PaymentPort` or `OrderRepositoryPort`, rather than copying an entire SDK API.
- **Keep contracts small.** Declare only the operations the consumer needs. An overly broad interface often forces tests and adapters to depend on unrelated capabilities.
- **Use domain types at core boundaries.** Ports should accept and return application data types, without exposing `HttpRequest`, `ResultSet`, or vendor-specific types.
- **Invert dependencies.** The core defines outbound ports; outer adapters implement them. Business code does not import frameworks or infrastructure SDKs.
- **Do not create a port for every class.** A pure, internal class with no clear substitution boundary usually does not need a separate interface. Create abstractions when they represent a meaningful role or boundary.
- **Keep policy in the core, details in adapters.** Business decisions such as whether to release stock when payment is declined belong to the use case; how to call the inventory API or SQL belongs to the adapter.
- **Specify errors and consistency clearly.** Ports must make clear business errors, infrastructure errors, retries, timeouts, and idempotency whenever they affect application behavior.

## 9. Signs of Poor Boundaries

| Sign | Risk | Adjustment |
|---|---|---|
| Use case takes `HttpServletRequest` or returns `ResponseEntity` | Core depends on communication framework | Convert to application command/result; let adapter map HTTP |
| Payment port directly returns SDK response types | Vendor leaks into business logic | Map to internal result types inside the adapter |
| Interface copies dozens of SDK methods while use case uses one | Contract is too broad and tied to technology | Narrow it down to consumer needs |
| Use-case tests must run a database or HTTP server | Boundaries are unseparated or tests span too many layers | Test through the inbound port with fakes for outbound ports; leave infrastructure tests for the integration suite |
| Multiple layers merely forward a call without adding meaning | Abstraction creates no useful boundary | Merge layers or keep adapters only where real protocol translation happens |
| Adapters contain business decision rules | Policy gets scattered across technologies | Move rules back to use case/domain; adapters only translate and communicate |

Difficulty in testing is a signal to investigate, not a reason to automatically create more interfaces. Identify who needs a contract, what needs isolation, and what change that boundary helps absorb.

## 10. Driving Design Through Red–Green–Refactor

You can use the TDD cycle to evolve architecture step by step:

1. **Red – Describe usage:** Write a test calling the use case from the actor's perspective and asserting business outcomes. The test initially fails because the use case does not exist yet or behavior is unimplemented.
2. **Green – Create minimal contracts:** Define the inbound port, command/result, and outbound ports the use case truly needs. Write the smallest implementation to pass the test; use fakes/stubs for dependencies.
3. **Refactor – Clarify boundaries:** Name things in domain language, remove technical types from the core, narrow interfaces, and keep data translation in adapters. Re-run tests to preserve behavior.
4. **Test adapters:** Independently verify request/response mapping and communication with real systems at the appropriate layer.
5. **Expand based on new needs:** When a new actor or external capability arrives, add an adapter or extend a port driven by a concrete use case rather than predicting every possible future technology.

Ports and adapters design works well when ports reflect how the application is used and what capabilities it genuinely requires. Writing tests from those needs helps locate the right boundaries, keeps the core independent of technology, and allows replacing adapters without rewriting business rules.
