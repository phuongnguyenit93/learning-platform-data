# Keeping Business Rules Free from Dependencies on Technical Details

A system can swap its database, web framework, notification library, or payment provider while keeping its pricing calculations, order confirmation conditions, and refund policies intact. That is only possible when business rules are not forced to know the technical details that execute them.

Business rules describe what the organization must guarantee: which orders are confirmed, how discounts are applied, who is eligible for a refund, and how long reservations last. Technical details describe how the system executes them: which ORM is used, which library calls an API, whether data is stored in PostgreSQL or MongoDB, which framework it runs on, or which message broker delivers events.

When business code directly imports a framework, instantiates an SDK, builds SQL statements, or handles vendor-specific exceptions, a technical change can leak into business policy. The system becomes hard to test and hard to change incrementally.

This lesson focuses on dependency direction: keeping business policy at the center and having technical details depend on the contracts the policy needs. We will identify wrong-way dependencies, design ports and adapters, wire them with Dependency Injection, enforce module boundaries, and test so that business rules can exist independently of technology.

## 1. Distinguishing Business Rules from Technical Details

Business rules are the conditions, decisions, and behaviors that reflect domain goals or policies. They generally remain valid even if the user interface, database, or deployment platform changes.

For example, in an e-commerce system:

- Only confirm an order when ordering conditions are met.
- Do not reserve more stock than the available sellable quantity.
- Expired discount codes must not be applied.
- Only refund up to the captured amount and within policy limits.
- A shipped order cannot be canceled via the pre-shipment cancellation flow.

Technical details are the mechanisms supporting execution of those rules:

- an HTTP framework parsing requests and invoking handlers;
- an ORM mapping data to tables;
- a driver connecting to a database;
- an SDK calling a payment provider;
- a message broker transporting events;
- a logging library recording operational telemetry;
- a scheduler or cloud platform triggering periodic jobs.

| Question | Usually Belongs To |
|---|---|
| When is an order confirmed? | Business rules |
| What is the maximum discount for a promotion? | Business rules |
| Must a payment transaction be authorized before capture? | Business rules |
| Which ORM persists the data? | Technical details |
| Which framework maps HTTP requests to handlers? | Technical details |
| Which SDK connects to the provider? | Technical details |
| Are events sent over Kafka or another broker? | Technical details |

The boundary is not always absolute. For instance, business rules may require the current time, unique identifiers, or persistence capabilities. However, policy should depend on the meaning and guarantees of those capabilities—not on a framework's clock class, an ORM session type, or a specific broker API.

## 2. Dependency Direction Determines Changeability

One module depends on another when its source code needs to know the names, types, interfaces, or structure of the other module.

In a changeable design, the source code of business policy should depend on stable contracts describing the policy's needs. Technology implementation source code fulfills those contracts.

### 2.1. Wrong-Way Dependencies

For example, a business class directly uses an ORM:

~~~python
from sqlalchemy.orm import Session
from sqlalchemy import select

class PricingService:
    def __init__(self, session: Session):
        self._session = session

    def calculate_price(self, product_id, customer_id):
        product = self._session.execute(
            select(ProductRow).where(ProductRow.id == product_id)
        ).scalar_one()
        customer = self._session.execute(
            select(CustomerRow).where(CustomerRow.id == customer_id)
        ).scalar_one()

        if customer.membership == "gold":
            return product.price * 0.9
        return product.price
~~~

`PricingService` contains the discount rule, but it also knows SQLAlchemy, query syntax, row types, and table structure. If the ORM or storage mechanism changes, pricing code may have to be edited even though the membership policy has not changed.

### 2.2. A Better Dependency Direction

Let business policy define the capabilities it needs:

~~~python
from typing import Protocol
from dataclasses import dataclass
from decimal import Decimal

@dataclass(frozen=True)
class Product:
    product_id: str
    price: Decimal

@dataclass(frozen=True)
class Customer:
    customer_id: str
    membership: str

class ProductCatalog(Protocol):
    def get_product(self, product_id: str) -> Product:
        ...

class CustomerDirectory(Protocol):
    def get_customer(self, customer_id: str) -> Customer:
        ...

class PricingService:
    def __init__(
        self,
        products: ProductCatalog,
        customers: CustomerDirectory,
    ):
        self._products = products
        self._customers = customers

    def calculate_price(self, product_id, customer_id):
        product = self._products.get_product(product_id)
        customer = self._customers.get_customer(customer_id)

        discount = (
            Decimal("0.10")
            if customer.membership == "gold"
            else Decimal("0")
        )
        return product.price * (Decimal("1") - discount)
~~~

`PricingService` still needs product and customer data. That is an essential dependency of the pricing policy. However, it knows only `ProductCatalog` and `CustomerDirectory`, which are contracts expressing required capabilities. It does not need to know whether the data comes from SQL, an external API, or another source.

One adapter can implement `ProductCatalog` with an ORM; another adapter can read from a catalog API. Both can be swapped without modifying the discount rule, as long as they fulfill the contract properly.

### 2.3. Dependency Direction Diagram

~~~mermaid
flowchart TB
    subgraph Core["Business Core"]
        P["PricingService"]
        I["ProductCatalog / CustomerDirectory"]
        P --> I
    end
    A["SQL adapter"] --> I
    B["HTTP catalog adapter"] --> I
    C["Fake adapter for testing"] --> I
    A --> DB[("Database")]
    B --> API["External Catalog API"]
~~~

Adapters depend on the contracts published by the core. The core does not import adapters or storage technologies. This organization is commonly known as Dependency Inversion: source-code dependency direction is inverted so implementation details rely on the policy and the contracts it needs.

## 3. Dependency Inversion Principle

The Dependency Inversion Principle (DIP) is one of the SOLID principles. It can be stated concisely:

1. High-level modules containing important policies should not depend directly on low-level modules containing implementation details. Both should depend on appropriate abstractions.
2. Abstractions should not depend on details; details should depend on abstractions.

### 3.1. High-Level and Low-Level Modules

In an ordering application:

- Checkout orchestrates ordering policy and order confirmation.
- Inventory adapter connects to the warehouse system.
- Payment adapter connects to the payment provider.
- Database adapter persists data.

Checkout is high-level because it orchestrates a business workflow. Adapters and drivers are low-level because they provide specific technical mechanisms.

If Checkout calls an SDK class directly, it depends on low-level details. If Checkout defines required contracts such as `ReserveStock` and `PaymentAuthorization`, adapters implement those contracts.

### 3.2. Abstractions Must Reflect Policy Needs

Do not create an interface just to mirror an SDK's API verbatim:

~~~python
class StripeClientPort(Protocol):
    def payment_intents_create(self, **kwargs):
        ...

    def payment_intents_capture(self, payment_intent_id, **kwargs):
        ...

    def payment_intents_cancel(self, payment_intent_id, **kwargs):
        ...
~~~

The names and parameters still reflect the vendor. Callers still have to know how the SDK organizes operations.

A contract aligned with business needs is clearer:

~~~python
class PaymentPort(Protocol):
    def authorize(self, payment_request):
        ...

    def capture(self, authorization_id, amount):
        ...

    def void(self, authorization_id):
        ...
~~~

This contract still needs to specify the semantics of `authorize`, `capture`, and `void`, possible return statuses, and error conditions. But it does not force consumers to know vendor-specific resource names or data types.

### 3.3. Not Every Abstraction Is Useful

DIP does not mean every class must have its own interface. An abstraction is useful when:

- there is an independent change boundary;
- there are multiple implementations or a significant likelihood of technology change;
- policies need to be tested without spinning up infrastructure;
- consumers need a small, stable contract;
- separating the contract helps control dependency direction.

If a small, stable, pure function is used only within the same module, adding an interface and factory can make the code harder to read without reducing change impact.

Design abstractions based on what consumers need, not on a desire to add extra classes or follow an architectural pattern mechanically.

## 4. Keeping the Business Core Independent of Frameworks

Frameworks can help with request routing, transaction management, dependency injection, authentication, and much more. However, frameworks should serve the application; business rules should not have to change just because a framework upgrades versions or gets replaced.

### 4.1. Do Not Let Frameworks Dictate Domain Structure

An example that easily creates coupling:

~~~python
from django.db import models

class Order(models.Model):
    status = models.CharField(max_length=30)
    total = models.DecimalField(max_digits=12, decimal_places=2)

    def confirm(self):
        if self.status != "paid":
            raise ValueError("Order is not paid")
        self.status = "confirmed"
~~~

This example is not necessarily wrong for a small Django application. However, if the business model is used as a contract across modules or needs to be tested independently, inheriting from `Model` makes the domain class depend on the framework. Rules can also become entangled with persistence mechanisms.

The domain model can be separated:

~~~python
from dataclasses import dataclass
from enum import Enum
from decimal import Decimal

class OrderStatus(Enum):
    PENDING_PAYMENT = "pending_payment"
    PAID = "paid"
    CONFIRMED = "confirmed"

@dataclass
class Order:
    order_id: str
    total: Decimal
    status: OrderStatus

    def confirm(self):
        if self.status is not OrderStatus.PAID:
            raise OrderCannotBeConfirmed()
        self.status = OrderStatus.CONFIRMED
~~~

The ORM model can map data to `Order` and back in an adapter. The framework still handles HTTP or persistence, while the order confirmation rule resides in a framework-independent model.

You do not need to separate every framework model from the domain in every application. Weigh the boundary when rules have independent value, need reuse, require fast tests, or are being dragged along by many framework details.

### 4.2. Controllers and Handlers Should Only Coordinate

A controller can receive an HTTP request, validate its format, construct a command, and invoke a use case:

~~~python
def confirm_order_endpoint(request, confirm_order):
    command = ConfirmOrderCommand(
        order_id=request.json["order_id"]
    )
    result = confirm_order.execute(command)
    return to_http_response(result)
~~~

The controller is responsible for translating the HTTP protocol into application language. It should not hold entire policies such as payment checks, fee calculations, or valid state transitions.

If the framework changes, the controller or HTTP adapter can change. Use cases and domain rules remain unchanged as long as the application contract stays the same.

### 4.3. Keep Configuration and Initialization at the Edge

Reading environment variables, fetching secrets, creating connection pools, and initializing SDKs are jobs for application assembly. Do not let a business rule read environment variables or open connections itself.

For example, `PricingService` should not read the catalog URL on its own:

~~~python
class PricingService:
    def calculate(self, product_id):
        client = HttpClient(os.environ["CATALOG_URL"])
        product = client.get(f"/products/{product_id}")
        ...
~~~

Instead, application startup creates the adapter and supplies it to `PricingService`. Configuration and secrets are handled at the edge; the policy simply receives the assembled capability.

## 5. Ports and Adapters: Connecting Technology to Business Contracts

Ports and Adapters, also known as Hexagonal Architecture, is a way of organizing a system around a business core and collaboration boundaries.

- A **Port** is a contract describing a capability that the core needs or provides.
- An **Adapter** is a component translating between that contract and a specific technology, protocol, or system.

### 5.1. Inbound Ports and Outbound Ports

Inbound ports allow the outside world to ask the application to execute a use case:

- a REST controller calling `CreateOrder`;
- a command-line interface calling `ImportProducts`;
- a scheduler calling `ExpireReservations`.

Outbound ports describe capabilities the application needs from the outside:

- persisting orders;
- reserving inventory;
- authorizing payments;
- publishing events;
- getting the current time.

An application can have multiple adapters for the same port. For example, a product pricing port can have a database-reading adapter in production and a fake in unit tests.

### 5.2. Use-Case Example

Suppose the confirm-order use case needs to load an order, check conditions, and save the new state:

~~~python
from typing import Protocol

class OrderRepository(Protocol):
    def get(self, order_id: str):
        ...

    def save(self, order):
        ...

class ConfirmOrder:
    def __init__(self, orders: OrderRepository):
        self._orders = orders

    def execute(self, order_id: str):
        order = self._orders.get(order_id)
        if order is None:
            raise OrderNotFound()

        order.confirm()
        self._orders.save(order)
        return order
~~~

`ConfirmOrder` knows the `OrderRepository` contract and the `Order` model. It does not know databases, ORMs, transaction APIs, or file paths.

A PostgreSQL adapter can implement `OrderRepository`:

~~~python
class PostgresOrderRepository:
    def __init__(self, session_factory):
        self._session_factory = session_factory

    def get(self, order_id):
        with self._session_factory() as session:
            row = session.get(OrderRow, order_id)
            if row is None:
                return None
            return map_row_to_order(row)

    def save(self, order):
        with self._session_factory() as session:
            row = session.get(OrderRow, order.order_id)
            map_order_to_row(order, row)
            session.commit()
~~~

The adapter is responsible for mapping between ORM rows and domain models. This abbreviated example does not yet show full transaction boundaries, optimistic concurrency handling, or save error cases; those guarantees must be designed into the adapter and persistence contract.

### 5.3. Adapters Must Not Make Policy Decisions

Adapters may translate data and errors, but should not silently alter business rules.

For example, if a payment adapter receives a timeout error, it may translate the SDK error into `PaymentProviderUnavailable`. It should not decide on its own that the order counts as paid.

If a provider has proprietary statuses, the adapter maps those statuses to the public model. If a status cannot be mapped safely, the adapter must return an error or an appropriate unknown/pending state for policy to handle, rather than assuming success.

## 6. Dependency Injection and Composition Root

Dependency Injection (DI) is a way of providing collaborating objects to a component from the outside. It helps realize the designed dependency direction.

DI is commonly implemented using:

- constructor injection;
- function parameters;
- factories;
- containers managing dependency lifecycles.

Composition root example:

~~~python
def build_application(config):
    session_factory = build_database(config.database_url)
    order_repository = PostgresOrderRepository(session_factory)
    payment_provider = build_payment_provider(config.payment_key)
    payment = PaymentAdapter(payment_provider)

    confirm_order = ConfirmOrder(order_repository)
    checkout = Checkout(
        orders=order_repository,
        payments=payment,
    )

    return Application(
        confirm_order=confirm_order,
        checkout=checkout,
    )
~~~

The composition root is the place that knows the concrete classes in order to assemble the application. It can depend on both the core and adapters. Business modules do not need to look up implementations via a service locator or read global configuration.

### 6.1. Why Is Constructor Injection Useful?

Constructor injection makes required dependencies visible right at object creation. Readers can look at the signature to know which capabilities a use case needs.

~~~python
class RefundOrder:
    def __init__(self, orders, payments, clock):
        self._orders = orders
        self._payments = payments
        self._clock = clock
~~~

This example shows that `RefundOrder` needs access to orders, refund capability, and time. Dependencies can be replaced with fakes during testing.

### 6.2. DI Does Not Automatically Create Loose Coupling

If a constructor accepts a concrete class with hundreds of methods and vendor-specific types, injecting it does not make the contract any better. DI only determines how dependencies are supplied; abstractions and dependency direction must be designed first.

Similarly, a global service locator can hide dependencies:

~~~python
class ConfirmOrder:
    def execute(self, order_id):
        orders = GlobalContainer.resolve("orders")
        ...
~~~

The signature does not show what the use case needs. Dependency lookup happens inside, making testing and code reading harder. Constructor injection or explicit parameters are usually easier to understand.

## 7. Keeping Business Rules Independent of the Database

The database is a storage detail. Business policies may need to store and retrieve data, but should not be tied to a specific schema, SQL dialect, or ORM.

### 7.1. Do Not Let the Domain Query Directly

Coupled design:

~~~python
class Order:
    def confirm(self, session):
        payment = session.execute(
            "SELECT status FROM payments WHERE order_id = :id",
            {"id": self.order_id},
        ).one()
        if payment.status != "captured":
            raise PaymentNotCaptured()
        self.status = "confirmed"
~~~

The `Order` model knows SQL and the `payments` table. The confirmation rule is bound to the storage structure.

A responsibility-separated approach:

~~~python
class Order:
    def confirm(self, payment_status):
        if payment_status != PaymentStatus.CAPTURED:
            raise PaymentNotCaptured()
        self.status = OrderStatus.CONFIRMED
~~~

The use case fetches data through a port, then passes the needed information into the domain behavior. The domain decides based purely on the meaning of `payment_status`.

### 7.2. A Repository Is a Contract, Not a Place for All Rules

A repository can provide operations to save and load aggregates. However, do not move all business rules into a repository just because it has database access.

For example, a repository can find orders and persist changes; `Order` or the use case decides confirmation conditions. The repository is responsible for storage and querying according to the contract.

### 7.3. Transaction Boundaries Must Be Designed Clearly

A rule may require multiple changes to be persisted together. Transactions are an infrastructure capability, yet the consistency requirement belongs to the business logic.

You can expose a transaction or unit-of-work abstraction if the application genuinely needs to coordinate multiple persistence operations in a single consistency unit. The adapter implements it using the database's transaction API.

Do not let the domain import ORM transaction classes. Nor should you create an overly generic abstraction if there is only a single simple save operation. Keep the contract small and clear enough to reflect consistency requirements.

## 8. Keeping Business Rules Independent of External Services

Payments, shipping, email delivery, authentication, and search are often provided by external services or SDKs. Providers can change APIs, statuses, authentication methods, and error policies.

### 8.1. Define Contracts in Business Language

For example, a refund policy needs the ability to refund an amount:

~~~python
class RefundPort(Protocol):
    def refund(self, payment_reference, amount):
        ...
~~~

`RefundOrder` does not need to know the provider's SDK. The adapter translates requests into the concrete API and maps responses back to results the policy understands.

The contract needs to define:

- unit and currency of `amount`;
- whether refunds can be performed multiple times;
- accepted, pending, or declined outcomes;
- how duplicate requests are identified;
- how timeouts can leave an uncertain state;
- which errors are retryable.

### 8.2. Translate Errors in the Adapter

Do not let SDK exceptions escape into business code:

~~~python
class PaymentUnavailable(Exception):
    pass

class ProviderPaymentAdapter:
    def __init__(self, sdk):
        self._sdk = sdk

    def refund(self, payment_reference, amount):
        try:
            response = self._sdk.refunds.create(
                payment_intent=payment_reference,
                amount=to_minor_units(amount),
            )
        except ProviderTimeout as exc:
            raise PaymentUnavailable() from exc

        return map_refund_response(response)
~~~

The adapter knows the error types and units required by the SDK. Business policy knows `PaymentUnavailable` and refund results according to the application contract.

Do not erase important distinctions. If the caller needs to distinguish declined from pending, the adapter must map those two cases accurately.

### 8.3. Anti-Corruption Layer

When an external system uses a different model or language, an adapter can act as an anti-corruption layer. This layer translates concepts, types, units, and errors from the external system into the internal model.

For example, a shipping provider uses statuses `"label_created"`, `"manifested"`, and `"in_transit"`. The application's `Shipping` model may use different business statuses. The adapter is responsible for mapping and handling unknown statuses according to the contract.

Do not put vendor enums directly into the domain, because when the vendor adds or changes a status, internal rules can be affected unexpectedly.

## 9. Clocks, Randomness, and Hidden Sources of Dependency

Databases and SDKs are not the only technical details. Seemingly simple sources of dependency can also make rules hard to test.

### 9.1. Current Time

An expiration policy might call the system clock directly:

~~~python
from datetime import datetime, timezone

class Reservation:
    def is_expired(self):
        return datetime.now(timezone.utc) >= self.expires_at
~~~

Unit tests struggle to control the exact timestamp and can become flaky. Time retrieval can be supplied via a small abstraction:

~~~python
class Clock(Protocol):
    def now(self):
        ...

class ReservationPolicy:
    def __init__(self, clock: Clock):
        self._clock = clock

    def is_expired(self, reservation):
        return self._clock.now() >= reservation.expires_at
~~~

In production, the adapter uses the system clock. In tests, a fake clock returns a fixed timestamp. The rule still only cares what the current time means.

You do not need a `Clock` for every piece of code that uses a timestamp. Extract it when time is an element of policy, needs control in tests, or requires consistent conventions.

### 9.2. Identifier Generation and Random Numbers

If a rule requires unique IDs or random values, consider making the generator substitutable. An `IDGenerator` or `RandomSource` port can be useful when results affect tests or policy. Adapters use platform libraries or generators.

Do not let a business rule depend directly on a global random generator if repeatable tests or mechanism-specific uniqueness guarantees are needed.

### 9.3. Logging and Telemetry

Business rules can emit events or outcomes for the system to record. However, do not let the domain depend on a framework logger or format logs for a specific platform.

Logging can occur in the application layer or adapters. If a business action needs to be published as a meaningful event, represent that event in a contract and let an adapter forward it to a broker or telemetry system.

## 10. Controlling Dependency Direction at the Module Level

Good class-level design can still be broken if business modules directly import technical packages.

An illustrative structure:

~~~text
src/
    domain/
        order.py
        pricing.py
        policies.py
    application/
        confirm_order.py
        refund_order.py
        ports.py
    adapters/
        persistence/
            postgres_orders.py
        payments/
            provider_payment.py
        web/
            http_controller.py
    bootstrap/
        application.py
~~~

In this structure:

- `domain` contains business rules and models;
- `application` orchestrates use cases and defines required ports;
- `adapters` integrate with technology;
- `bootstrap` creates and wires implementations.

Folder names are merely an organizational hint. To enforce boundaries, import rules and checking mechanisms are needed.

### 10.1. One-Way Dependency Rules

A commonly useful rule set:

- `domain` does not import application frameworks, ORMs, or SDKs;
- `application` depends on `domain` and needed abstractions;
- `adapters` depend on `application`/`domain` to implement ports;
- `bootstrap` is allowed to know both implementations and contracts for assembly.

If `domain` imports a class from `adapters`, dependency direction has been inverted the wrong way. If an adapter imports `domain` to convert models, that is usually appropriate.

### 10.2. Preventing Circular Dependencies

Suppose `application` imports `infrastructure` to instantiate a repository, while `infrastructure` imports `application` to know the interface. This can create circular dependencies or make builds hard to control.

Place the contract on the side that needs it or in a stable API module. Adapters implement that contract. Wiring both sides happens in the composition root.

Do not solve every circular dependency by moving interfaces into an unowned `common` module. Identify who needs the contract and who is responsible for implementing it.

### 10.3. Architecture Tests

Import directions can be checked automatically:

~~~python
def test_domain_does_not_depend_on_infrastructure():
    imports = collect_imports("src/domain")

    forbidden = (
        "sqlalchemy",
        "django",
        "stripe",
        "adapters",
        "infrastructure",
    )

    assert not any(
        name.startswith(prefix)
        for name in imports
        for prefix in forbidden
    )
~~~

This is illustrative pseudocode. A real project should use a proper parser or architecture testing tool. The blocklist must reflect the agreed architecture, avoiding banning standard libraries or valid abstractions.

## 11. Testing Business Rules Without Real Technology

A clear benefit of proper dependency direction is being able to test policies without spinning up a database, HTTP server, or vendor account.

### 11.1. Fakes Instead of Real Adapters

Example fake repository:

~~~python
class InMemoryOrderRepository:
    def __init__(self, orders=None):
        self._orders = {
            order.order_id: order
            for order in (orders or [])
        }

    def get(self, order_id):
        return self._orders.get(order_id)

    def save(self, order):
        self._orders[order.order_id] = order
~~~

Unit tests can use the fake:

~~~python
def test_confirm_paid_order():
    order = Order(
        order_id="ORD-1",
        total=Decimal("120.00"),
        status=OrderStatus.PAID,
    )
    repository = InMemoryOrderRepository([order])
    use_case = ConfirmOrder(repository)

    result = use_case.execute("ORD-1")

    assert result.status is OrderStatus.CONFIRMED
~~~

The test focuses on the order confirmation rule. It does not need to initialize an ORM or database. Storage details are tested separately in adapter tests or integration tests.

### 11.2. Testing Rejection Cases

~~~python
def test_unpaid_order_cannot_be_confirmed():
    order = Order(
        order_id="ORD-2",
        total=Decimal("50.00"),
        status=OrderStatus.PENDING_PAYMENT,
    )
    repository = InMemoryOrderRepository([order])
    use_case = ConfirmOrder(repository)

    with pytest.raises(OrderCannotBeConfirmed):
        use_case.execute("ORD-2")
~~~

This test verifies that the business rule does not depend on how the database represents status. If the ORM renames a column or the framework changes model management, the rule is still verified the same way.

### 11.3. Testing Adapters Separately

Adapters need tests verifying that:

- data is mapped accurately between domain types and technical types;
- SDK or driver errors are translated into contract errors;
- transactions and concurrency control meet guarantees;
- requests sent to providers have accurate units and fields;
- responses are converted into accurate business statuses.

Integration tests must verify that adapters work with real technology. Do not skip integration testing just because domain unit tests pass. The two test layers answer different questions.

## 12. Signs Business Rules Depend on Technology

During reviews, watch for:

- Domain importing framework, ORM, SDK, or web runtime packages.
- A business method accepting an `HttpRequest`, ORM `Session`, database connection, or SDK client.
- Business rules creating clients, reading environment variables, or fetching secrets themselves.
- Domain entities inheriting from framework classes just to be persistable or serializable.
- Business code catching database- or vendor-specific exceptions.
- Calculation logic sitting in controllers, ORM models, or framework callbacks.
- Testing a simple rule requiring full infrastructure setup.
- Swapping an ORM, SDK, or framework forcing edits across many business files.
- Circular imports between domain and infrastructure.
- An interface mirroring a technical API rather than policy needs.

Seeing a library in a project does not automatically mean a violation. Check where the library is used and whether it crosses boundaries unnecessarily. Adapters and bootstrap naturally need to know the technologies they integrate.

## 13. Common Mistakes

### 13.1. Creating Interfaces for Every Class

Adding abstractions without reason can create excessive files and indirection. Prioritize dependencies likely to change, boundaries needing tests, or policies needing protection.

### 13.2. Naming Interfaces After Vendors

Interfaces like `StripeRepository` or `SqlAlchemyOrderStore` still leak technology. Name them after the capability or the consumer's need, such as `PaymentPort` or `OrderRepository`.

### 13.3. Putting Business Rules in Adapters

Adapters can translate status codes, data types, and errors. They should not decide whether an order is eligible for a refund if that is an `Order` domain policy.

### 13.4. Using Domain Models as Copies of Database Rows

If a domain model has field names, relationships, and statuses solely to match an ORM, it can become bound to the storage schema. Let the model reflect business language and invariants.

### 13.5. Using a Service Locator to Hide Dependencies

A global container makes dependencies hard to see and hard to swap in tests. Provide required dependencies through constructors or explicit parameters.

### 13.6. Hiding Provider Differences Behind Overly Simple Adapters

Two providers may offer different guarantees. If one supports atomic stock reservation while another only returns approximate quantities, both cannot be mapped to the same success outcome without losing meaning. Contracts must express real capabilities; if a requirement cannot be met, the adapter must report it clearly or the business workflow must be adjusted.

### 13.7. Treating Technical Independence as an Absolute Goal

A system does not need the ability to swap every library instantaneously. Abstraction, translation, and maintenance costs are real costs too. Separate details that are likely to change or carry high impact, rather than trying to eliminate every dependency.

## 14. Dependency-Oriented Design Process

When creating a use case or modifying a module, follow these steps:

1. **Identify the policy:** which business rules must be protected?
2. **List required capabilities:** what data, persistence, time, payment, or messaging does the use case need?
3. **Define contracts:** choose operations and data types in business language.
4. **Keep policy independent:** do not import frameworks, ORMs, SDKs, or adapters into the domain.
5. **Write adapters:** translate between contracts and concrete technologies; map errors and units explicitly.
6. **Assemble at the edge:** instantiate implementations and inject them into use cases via the composition root.
7. **Test the policy:** use fakes to verify rules and error cases.
8. **Test adapters:** verify real integrations, translations, and technical guarantees.
9. **Verify architecture:** confirm import directions and absence of circular dependencies.
10. **Evaluate abstraction level:** remove intermediate layers that do not create useful contracts or boundaries.

This sequence helps separate what the system must do from the mechanisms used to do it. It also lets teams change individual adapters without rewriting business policy.

## 15. Review Checklist

Before accepting changes involving business rules, ask:

- [ ] Are business rules located in the appropriate domain or application layer?
- [ ] Do business modules import frameworks, ORMs, SDKs, or adapters?
- [ ] Are dependencies expressed through contracts describing real needs?
- [ ] Do contracts use application types and semantics instead of vendor types?
- [ ] Are adapters responsible for converting data, units, and errors?
- [ ] Does the composition root assemble concrete implementations?
- [ ] Can rules be tested with fakes without spinning up real technology?
- [ ] Do adapters have integration tests for key technical guarantees?
- [ ] Are import directions and circular dependencies checked?
- [ ] Are there abstractions that merely forward calls without creating a useful boundary?
- [ ] Are capability differences across providers represented honestly?

## 16. Takeaways

- Business rules describe what the system must guarantee; frameworks, ORMs, SDKs, and databases are implementation mechanisms.
- High-level policy source code should depend on contracts expressing its needs.
- Dependency Inversion inverts source-code dependency direction: adapters and technical details depend on the abstractions the core needs.
- Ports and Adapters place technology translation at the boundary; the domain does not need to know vendor-specific APIs.
- Dependency Injection supplies implementations from outside; the composition root is the right place to wire them.
- Unit tests with fakes verify policy; adapter and integration tests verify contract fulfillment with real technology.
- You do not need to abstract every class. Create boundaries when they protect policy, reduce change impact, or improve testability.

When a framework or vendor changes while business rules continue running through the same contracts, dependency direction is protecting the stable core of the system.
