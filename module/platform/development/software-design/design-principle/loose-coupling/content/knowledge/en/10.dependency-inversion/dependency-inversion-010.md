# Relating Dependency Inversion to Ports and Adapters Architecture

**Chapter:** Dependency Inversion  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

The Dependency Inversion Principle (DIP) and Ports and Adapters architecture (also known as Hexagonal Architecture) share a common goal: keeping core business logic minimally dependent on external implementation details. DIP guides how modules depend on abstractions; Ports and Adapters provides a boundary structure to apply that principle across an entire application.

In this organization, the application or business domain declares the capabilities it needs through **ports**. Edge components such as HTTP controllers, database repositories, message consumers, or payment gateways provide **adapters** to translate external communication to the application's contract. Consequently, the application can change how it receives requests or connects to external systems without altering business rules.

This lesson explains the relationship between DIP and Ports and Adapters, distinguishes inbound and outbound ports, illustrates source code dependency direction versus runtime control flow, and shows how to wire dependencies and test boundaries. The focus is understanding why contracts belong to the side needing the behavior while adapters translate between those contracts and concrete technologies.

## 1. DIP Directs Dependencies Toward Abstractions

DIP is commonly expressed through two statements:

1. High-level modules should not depend directly on low-level modules; both should depend on abstractions.
2. Abstractions should not depend on details; details should implement and depend on abstractions.

For instance, an order confirmation use case needs to persist orders and collect payment. If the use case instantiates `PostgresOrderRepository` and `StripeClient` directly, business logic depends on two concrete details. Switching databases or payment providers may force edits to the use case.

DIP suggests the use case should depend on contracts expressing its needs, such as `OrderRepository` and `PaymentGateway`. Concrete adapters implement these contracts.

Crucially, the abstraction must express the consumer's needs. If an interface merely copies an external SDK's entire API, it can still bind the application to how the provider structures concepts and operations. Good contracts use the application's language and semantics.

## 2. What Are Ports and Adapters?

In Ports and Adapters architecture, the core application is treated as a region capable of operating independently of external communication mechanisms. A port is a published communication point; an adapter connects a specific technology or protocol to that port.

### 2.1. Port: Contract at the Application Boundary

A port describes a capability the application provides or a service the application needs. It is typically represented by an interface, protocol, data type, or message schema.

Ports must be defined by intended usage:

- which operations are supported;
- what input data and outcomes mean;
- which errors can occur;
- timing, transaction, or idempotency conditions if callers must rely on them.

Ports should not require callers to know frameworks, table names, or provider-specific response types. Those details belong in adapters.

### 2.2. Adapter: Translating Between Technology and Contract

An adapter sits at the edge, implementing a port or calling a port to translate communication. For example:

- an HTTP controller converts requests/responses into use case calls;
- a CLI adapter converts command-line arguments into application commands;
- a repository adapter converts read/write operations into SQL or ORM calls;
- a payment adapter translates internal requests into a payment provider's API;
- a message adapter converts broker messages into application commands and converts outcomes into acknowledgements.

Adapters can validate formats, map data, handle protocol authentication, translate errors, and manage technical details. They should not decide business rules owned by the core application.

## 3. Inbound Ports and Outbound Ports

Ports are typically categorized by interaction direction relative to the application.

### 3.1. Inbound Ports: How the Outside Asks the Application to Work

An inbound port describes a capability the application offers to the outside world. Examples include placing an order, confirming a subscription, calculating a quote, or cancelling a booking.

An inbound port is often a use case or application service. An HTTP controller, command-line interface, scheduler, or message consumer can act as inbound adapters calling the same port.

This allows the exact same business rules to be invoked through multiple channels. If an application supports both a REST API and background jobs, both adapters can call the same `PlaceOrder` port rather than duplicating order creation rules.

### 3.2. Outbound Ports: What the Application Needs from the Outside

An outbound port describes a capability the application requires from external systems. Examples include saving orders, collecting payments, sending emails, reading the current time, or emitting events.

The application defines contracts around business needs; outer adapters fulfill those contracts using databases, SDKs, message brokers, or other services.

For instance, a use case might need `PaymentGateway.charge(order_id, amount)`. It does not need to know whether the provider uses REST, how requests are signed, or what JSON shape comes back. The payment adapter handles the translation.

### 3.3. Comparison Table

| Component | Interaction Direction | Question It Answers | Example |
|---|---|---|---|
| Inbound port | Outside calls into the application | Which capabilities does the application offer? | `PlaceOrder`, `CancelSubscription` |
| Inbound adapter | Translates external comms into application calls | How are HTTP requests/messages/CLI inputs mapped? | REST controller, message consumer |
| Outbound port | Application calls outward via a contract | Which capabilities does the application need? | `OrderRepository`, `PaymentGateway` |
| Outbound adapter | Implements port with concrete technology | How is the contract fulfilled via SQL/HTTP/SDK? | `SqlOrderRepository`, `StripePaymentAdapter` |

The terms "inbound" and "outbound" are defined relative to the application boundary, not the data flow direction of an HTTP request. An outgoing HTTP response can still be produced by an inbound adapter.

## 4. Source Code Dependency Direction vs. Runtime Control Flow

A common source of confusion is that source code dependency direction differs from runtime control flow.

For example, a use case calls `PaymentGateway.charge()`. At runtime, execution flows from the application to the payment adapter and out to the provider. In source code, however, the payment adapter depends on the `PaymentGateway` port defined by the application. Source code dependencies point inward toward the contract, while control flow goes outward.

```mermaid
flowchart TB
    subgraph Outside["Edge adapters"]
        HTTP["HTTP controller"]
        DB["SQL repository"]
        PAY["Payment adapter"]
    end
    subgraph Core["Core application"]
        IN["Inbound port / use case"]
        DOMAIN["Business rules"]
        OUT["Outbound ports"]
    end
    HTTP -->|"calls"| IN
    IN --> DOMAIN
    DOMAIN --> OUT
    DB -.->|"implements"| OUT
    PAY -.->|"implements"| OUT
```

In the diagram, solid arrows represent high-level call flows; dashed arrows represent contract implementation relationships. Actual details vary with package structure, yet the rule remains that the core does not need to import concrete adapters.

A helpful mnemonic:

- **DIP** states which side owns abstractions and where dependencies should point.
- **Ports/Adapters** organizes contracts and translators around the application boundary.
- **Dependency Injection** is the technique for supplying implementations where they are needed.

These three concepts are related but not synonymous. You can use DI without applying DIP well—for example, injecting a concrete SDK into a use case. You can also define an interface while still violating DIP if the interface lives in the details package and high-level modules must depend on that package.

## 5. Example: Order Placement Use Case with a Payment Port

Suppose a customer places an order. The application must validate order input, compute totals, persist the order, and request payment. We will let the application own the ports while concrete adapters sit at the edges.

### 5.1. Data Types and Outbound Ports

```python
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class OrderRequest:
    customer_id: str
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class Order:
    order_id: str
    customer_id: str
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class PaymentResult:
    transaction_id: str
    approved: bool


class OrderRepository(Protocol):
    def save(self, order: Order) -> None:
        ...


class PaymentGateway(Protocol):
    def charge(
        self,
        order_id: str,
        amount: Decimal,
        currency: str,
    ) -> PaymentResult:
        ...
```

Both ports use application language. `OrderRepository` expresses saving orders; `PaymentGateway` expresses collecting payment. Neither exposes SQL, HTTP methods, endpoints, or SDK data types.

### 5.2. Use Case Depending on Ports

```python
class PlaceOrder:
    def __init__(
        self,
        orders: OrderRepository,
        payments: PaymentGateway,
    ):
        self._orders = orders
        self._payments = payments

    def execute(self, request: OrderRequest) -> Order:
        if request.amount <= 0:
            raise ValueError("amount must be positive")
        if len(request.currency) != 3:
            raise ValueError("currency must be a three-letter code")

        order = Order(
            order_id=create_order_id(),
            customer_id=request.customer_id,
            amount=request.amount,
            currency=request.currency.upper(),
        )

        self._orders.save(order)
        payment = self._payments.charge(
            order_id=order.order_id,
            amount=order.amount,
            currency=order.currency,
        )

        if not payment.approved:
            raise PaymentDeclined(order.order_id)

        return order
```

The use case knows it needs to save the order and request payment. It instantiates neither a concrete repository nor a payment client. `create_order_id()` and exceptions in this example are application components defined in appropriate locations.

In real systems, ordering order persistence and payment collection must be designed alongside recovery rules. If payment fails after saving the order, the application needs a `payment_pending` or `payment_failed` state, transactions/outboxes, or a compensating workflow. Ports do not automatically solve atomicity between databases and payment providers; contracts must describe states and error handling.

### 5.3. Outbound Adapters

The repository adapter translates the port into database operations:

```python
class SqlOrderRepository:
    def __init__(self, session):
        self._session = session

    def save(self, order: Order) -> None:
        record = OrderRecord(
            id=order.order_id,
            customer_id=order.customer_id,
            amount=order.amount,
            currency=order.currency,
        )
        self._session.add(record)
        self._session.commit()
```

The payment adapter translates internal contracts to the provider's SDK:

```python
class ProviderPaymentAdapter:
    def __init__(self, provider_client):
        self._client = provider_client

    def charge(self, order_id, amount, currency) -> PaymentResult:
        response = self._client.create_charge(
            reference=order_id,
            amount_minor_units=to_minor_units(amount, currency),
            currency_code=currency,
        )
        return PaymentResult(
            transaction_id=response["id"],
            approved=response["status"] == "approved",
        )
```

The adapter maps currency minor units, field names, and provider-specific responses to internal types. If the provider replaces `create_charge()` with a different API, changes stay mostly inside the adapter.

These snippets illustrate structure and must be completed around your real ORM, SDK, and transaction policy. Specifically, calling `commit()` directly inside a repository may be inappropriate when the application needs a single transaction spanning multiple operations; in that case, add a port or unit-of-work abstraction with clear semantics.

## 6. Inbound Adapters Also Depend on Application Ports

An HTTP controller receives external requests and invokes an inbound port. It should not contain the use case's business rules itself.

```python
class PlaceOrderPort(Protocol):
    def execute(self, request: OrderRequest) -> Order:
        ...


class PlaceOrderController:
    def __init__(self, place_order: PlaceOrderPort):
        self._place_order = place_order

    def post(self, body: dict) -> dict:
        request = OrderRequest(
            customer_id=body["customer_id"],
            amount=Decimal(body["amount"]),
            currency=body["currency"],
        )
        order = self._place_order.execute(request)
        return {"order_id": order.order_id, "status": "created"}
```

The controller converts JSON into application types and turns outcomes into responses. It may handle request validation, HTTP status codes, and error formatting, yet it should not decide pricing policies or order confirmation rules.

A CLI adapter or message consumer can call the exact same `PlaceOrderPort`. This gives one use case multiple entry points without duplicating logic.

## 7. The Composition Root Wires Ports to Adapters

Ports describe contracts; adapters provide implementations. Something must pick implementations and connect them together. That place is usually called the **composition root**.

```python
def build_application(config):
    session = create_database_session(config.database_url)
    provider_client = create_payment_client(
        api_key=config.payment_api_key,
        timeout=config.payment_timeout,
    )

    order_repository = SqlOrderRepository(session)
    payment_gateway = ProviderPaymentAdapter(provider_client)

    place_order = PlaceOrder(
        orders=order_repository,
        payments=payment_gateway,
    )
    controller = PlaceOrderController(place_order)
    return Application(controller=controller)
```

The composition root knows both ports and concrete adapters. It is the appropriate place to read configuration, create connection pools, initialize SDKs, and inject dependencies. Use cases need not know database configuration or API keys.

In tests, the composition root can wire a fake repository and fake payment gateway. In production, it wires real adapters. Avoid letting individual use cases locate implementations through a global service locator, as that scatters wiring points and makes them hard to control.

## 8. Testing Ports and Adapters

Ports and Adapters creates clear boundaries for multi-level testing.

### 8.1. Use Case Unit Tests with Fake Adapters

```python
class InMemoryOrderRepository:
    def __init__(self):
        self.orders = []

    def save(self, order):
        self.orders.append(order)


class ApprovedPaymentGateway:
    def charge(self, order_id, amount, currency):
        return PaymentResult(transaction_id="txn-test", approved=True)


def test_place_order_uses_ports():
    orders = InMemoryOrderRepository()
    payments = ApprovedPaymentGateway()
    use_case = PlaceOrder(orders, payments)

    result = use_case.execute(
        OrderRequest(
            customer_id="customer-1",
            amount=Decimal("120.00"),
            currency="vnd",
        )
    )

    assert result.currency == "VND"
    assert orders.orders == [result]
```

The test verifies the use case works through its ports. It requires no real database, network, or provider account.

### 8.2. Contract Tests per Implementation

When multiple repositories or payment adapters exist, run the same contract test suite against each implementation. For instance, every `OrderRepository` must persist an order and return the same data via a read operation if the contract includes `get()`.

Fakes do not completely replace integration tests. A fake may skip transactions, constraints, timeouts, or provider semantics. Therefore, adapters must be tested against compatible databases or sandboxes for critical commitments.

### 8.3. Adapter Integration Tests

Adapters must be verified to translate accurately in both directions:

- internal requests map accurately to external technology requests;
- external responses and errors map accurately to internal contract types and errors.

For example, a payment adapter test must verify currency minor units convert properly, status codes map accurately, and SDK timeouts become transient errors the use case understands. A repository adapter test must check domain-to-persistence mapping, transactions, and constraints.

### 8.4. Architecture Tests for Dependency Direction

Beyond behavioral tests, import analyzers or architecture tests can check:

- domain packages do not import frameworks or adapters;
- application logic depends solely on ports and domain types;
- adapters are permitted to import ports, relevant frameworks, and SDKs;
- no dependency cycles exist between modules;
- provider data types do not appear in published application contracts.

Architecture tests protect dependency direction over time, especially as multiple teams work on the codebase.

## 9. When Do Ports/Adapters Reduce Coupling vs. Become Overhead?

Not every class needs its own port. A port adds value when it marks a change boundary, isolates external technologies, expresses an application need, or enables independent testing.

| Situation | Reasonable Decision |
|---|---|
| Business logic calls payment SDK directly | Create a payment port driven by business needs and an SDK adapter |
| Module needs to swap repositories between real DB and test fake | Create a repository port if it models a meaningful storage contract |
| Pure helper used strictly internally with no volatile boundary | Call function directly; no port needed |
| Interface copies every method of a concrete class without hiding anything | Re-examine the abstraction; it may merely add indirection |
| Every object gets an interface with no replacement or boundary testing need | Simplify to avoid inflating classes and contracts to maintain |
| One port bundles unrelated capabilities | Split by consumer needs to reduce unnecessary dependencies |

Overly wide ports force consumers to depend on operations they do not use. Too many tiny ports complicate navigation. Design around capabilities the application genuinely requires, not around the implementation's method count.

## 10. Common Misconceptions

### 10.1. Assuming Ports Must Always Be Interfaces in a Dedicated Folder

A port is a contract, not a mandatory file type. It can be a `Protocol`, interface, function type, message schema, or public API. What matters is that the contract is owned by the application side needing it and has clear semantics.

### 10.2. Assuming Adapters Are Only Thin Wrappers

Adapters may include format translation, protocol validation, error mapping, and integration detail management. However, they should not absorb core business rules or duplicate use case logic.

### 10.3. Assuming DIP Demands Every Dependency Go Through an Interface

DIP does not require creating an interface for every class. Stable modules can be depended on directly when doing so poses no significant change risk. Prioritize abstractions at boundaries where details are volatile or isolation is needed for testing.

### 10.4. Assuming DI Equals DIP

DI is merely supplying dependencies from outside. If a use case accepts a concrete implementation like `StripeClient`, it still depends on details. To apply DIP, define application-owned contracts and inject adapters implementing those contracts.

### 10.5. Assuming Hexagonal Architecture Requires Splitting into Many Services

Ports and Adapters is a boundary organization style within an application. It can live inside a single process, package, or monolithic application. Splitting into microservices is a separate deployment decision carrying network, operational, and data-consistency costs.

## 11. Process for Applying DIP with Ports and Adapters

When a module currently depends directly on external technology, follow these steps:

1. **Identify core logic.** Locate the use cases or business rules needing protection from technical changes.
2. **List collaboration needs.** Determine where the application must persist data, process payments, send notifications, read time, or communicate externally.
3. **Define ports in application language.** Pick the minimal operations, data, outcomes, and errors the use case needs.
4. **Place ports on the side owning the need.** Avoid having high-level contracts depend on adapter or SDK packages.
5. **Write translating adapters.** Keep SQL, HTTP, SDKs, serialization, and technical errors inside the integration zone.
6. **Wire dependencies at the composition root.** Pick implementations per configuration and pass them into use cases.
7. **Test by boundary.** Use fakes for unit tests, contract tests for implementations, and integration tests for adapters.
8. **Protect dependency direction.** Add import checks or architecture tests so adapters are never pulled back into the core.

During reviews, ask: whose needs does this port describe, who owns it, which details is the adapter translating, and do any callers still have to know external technologies? Those answers reveal whether the boundary genuinely reduced coupling or merely added an intermediate layer.

## 12. Conclusion

DIP specifies that dependencies should point toward abstractions owned by the side needing the behavior. Ports and Adapters applies that idea by placing contracts at the application boundary, using inbound adapters to convert external requests into use case calls, and using outbound adapters to fulfill capabilities the application requires.

Keep core logic dependent on ports with stable semantics, let adapters handle frameworks, databases, and providers, and wire them at the composition root. Combine unit tests, contract tests, integration tests, and import direction checks to protect boundaries. That way, communication channels or implementation technologies can change with minimal impact on the rest of the system.
