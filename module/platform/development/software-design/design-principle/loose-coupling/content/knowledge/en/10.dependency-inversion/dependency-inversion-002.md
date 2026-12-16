# Designing Abstractions That Reflect Business Needs

An interface creates loose coupling only when it accurately describes what the consumer needs. If an interface merely renames the methods of an SDK, ORM, or framework while preserving that technology's data types, terminology, and specific workflows, the consumer still depends on implementation details.

For example, a Checkout workflow needs to reserve stock, yet the API handed to it requires building an HTTP request and passing endpoint names, status codes, and payloads in the warehouse provider's format. Checkout still has to understand how the provider operates. The interface is then a thin wrapper around the SDK, not an abstraction protecting the business logic.

**A good abstraction starts from the consumer's needs.** It expresses the capability the consumer requires using concepts and outcomes that make sense in the consumer's context. The implementing component is responsible for translating this contract to a concrete technology.

This lesson explains how to uncover the real needs of a use case, design small and meaningful ports, choose input/output types, express errors and behavioral guarantees, avoid abstractions that mirror providers, and test so the contract remains useful when technologies change.

## 1. Who Does an Abstraction Exist to Serve?

An abstraction is a simplified model that retains only the characteristics necessary for a purpose. In software design, interfaces, protocols, data types, or APIs can serve as abstractions.

An abstraction cannot be evaluated merely by its method count or whether it uses the `interface` keyword. The important question is: **what does it allow the consumer to accomplish without having to know?**

Suppose Checkout needs to complete placing an order. It needs to:

- request Inventory to reserve a quantity of goods;
- know whether the reservation succeeded;
- receive a reservation ID and expiration time if successful;
- handle insufficient stock or nonexistent SKUs;
- know how to check status when a response is lost and the outcome is unknown.

Checkout does not need to know:

- which endpoint the warehouse provider uses;
- whether their payload names the field `product_code` or `sku`;
- which class the SDK uses to build requests;
- which numeric code represents a successful response;
- whether the warehouse system uses PostgreSQL, Redis, or another platform.

The first set of needs belongs to the contract Checkout requires. The latter details belong to the adapter integrating with the provider.

### 1.1. Consumer-Specific Abstractions

The same system can have multiple different abstractions for the same underlying service, because each consumer has different needs.

For example, Inventory might serve:

- Checkout, which needs to reserve and release stock.
- Product pages, which need to read sellable quantity for display.
- Reporting, which needs to aggregate stock quantities by warehouse and day.
- Receiving workflows, which need to record received stock and adjust inventory.

It is unnecessary to create a monolithic general-purpose Inventory interface containing every operation. Each consumer can have a small contract:

| Consumer | Needed capability | Appropriate abstraction |
|---|---|---|
| Checkout | Reserve and release reservations | ReservationPort |
| Product page | Read sellable quantity | AvailabilityQuery |
| Reporting | Query figures over a time range | InventoryReportingQuery |
| Receiving | Record received stock and adjustments | StockReceivingPort |

These abstractions may be implemented by the same module or service. They do not need the same interface simply because they all relate to Inventory.

### 1.2. An Abstraction Is Not a Copy of the Implementation

An interface can exist and still fail to protect the consumer:

~~~python
class WarehouseSdkPort:
    def post(self, path, json, headers=None):
        ...

    def get(self, path, params=None, headers=None):
        ...
~~~

This is merely an abstraction for an HTTP client or SDK. The caller still has to know endpoints, payloads, headers, and how to interpret responses.

A contract driven by Checkout's needs is clearer:

~~~python
class ReservationPort:
    def reserve(self, sku, quantity, request_id):
        ...

    def release(self, reservation_id):
        ...
~~~

The second contract expresses business behavior. It can be fulfilled via HTTP, a message broker, an SDK, or an in-process call.

## 2. Start from the Use Case, Not from Technology

When designing an abstraction, start by describing the job the consumer must accomplish. Avoid starting with the question "What methods does this SDK have?".

### 2.1. Describe the Decisions the Consumer Must Make

For example, Checkout needs to determine whether order confirmation can proceed. To make that decision, it needs the reservation outcome:

- stock reserved;
- insufficient stock;
- SKU does not exist;
- request is being processed or outcome is undetermined;
- service is temporarily unavailable.

These outcomes are meaningful to the Checkout workflow. They should not depend on a provider's status codes.

### 2.2. Identify the Minimum Data to Exchange

Checkout might need to send:

- SKU;
- quantity;
- an identifier for the reservation intent to support safe retries.

The result might need:

- business status;
- reservation ID upon success;
- expiration timestamp;
- error details sufficient to decide the next step.

Avoid passing the entire order object if Inventory only needs the SKU, quantity, and `request_id`. Passing a large object widens the contract and can make Inventory depend on Checkout's internal structure.

### 2.3. Identify What the Consumer Does Not Need to Know

List details that can change independently:

- API URLs and versions;
- SDKs or HTTP libraries;
- field names in the provider's payload;
- authentication and token refresh mechanisms;
- provider-specific error codes;
- table schemas and ORM entities;
- the client's internal retry mechanism.

These details should stay inside the adapter or integration component. If they appear in port signatures, check whether the abstraction is mirroring the implementation.

### 2.4. Write the Contract in the Consumer's Language

An initial contract can be described in prose:

~~~text
Capability: reserve stock

Input:
    SKU known in the Catalog.
    Positive integer quantity in the SKU's selling unit.
    Unique request ID for a reservation intent.

Result:
    RESERVED: stock reserved, includes reservation ID and expiration time.
    INSUFFICIENT_STOCK: insufficient available quantity.
    UNKNOWN_SKU: SKU does not exist or is not eligible for reservation.
    PENDING: no final outcome yet.

Guarantees:
    Same request ID and same content do not create additional reservations.
    A timeout does not imply failure.
    The caller can query status by request ID.
~~~

This description helps the team align on meaning before choosing interfaces or technologies.

## 3. Design Small Ports Based on Needs

A port is a contract of the core or the consumer, describing a capability required from the outside or provided to the outside.

### 3.1. Role-Focused Interfaces

Instead of a large interface:

~~~python
class InventoryService:
    def get_stock(self, sku): ...
    def reserve(self, sku, quantity): ...
    def release(self, reservation_id): ...
    def receive(self, sku, quantity): ...
    def adjust(self, sku, quantity, reason): ...
    def export_report(self, start_date, end_date): ...
    def rebuild_search_index(self): ...
~~~

split by usage role:

~~~python
class ReservationPort(Protocol):
    def reserve(self, request: ReserveStock) -> ReservationResult:
        ...

    def release(self, reservation_id: ReservationId) -> None:
        ...

class AvailabilityQuery(Protocol):
    def get_availability(self, sku: Sku) -> Availability:
        ...

class StockReceivingPort(Protocol):
    def receive(self, command: ReceiveStock) -> ReceiptResult:
        ...
~~~

Checkout can accept `ReservationPort` without seeing stock receiving or report exporting operations. Narrow interfaces ensure callers can rely only on the capabilities they actually need.

### 3.2. Interface Segregation Principle

The Interface Segregation Principle (ISP) encourages creating small interfaces tailored to client groups so consumers do not have to depend on methods they do not use.

An overly large interface can cause:

- changing one method forces unrelated callers to recompile or retest;
- fakes in unit tests have to implement many unrelated operations;
- consumers receive broader access than needed;
- one module has to know many concepts belonging to different responsibilities.

However, do not split interfaces down to one method per interface unless there are independent reasons to change or separate access requirements. The goal is grouping operations by role and real-world need.

### 3.3. Do Not Use Technical Names Instead of Roles

Names like `HttpClient`, `DatabaseGateway`, or `GenericRepository` usually describe the medium. Names like `ReservationPort`, `OrderReader`, or `RefundAuthorizer` describe the capability the consumer needs.

Role-based names help readers understand which decision the interface serves. They also reduce the risk of turning the abstraction into a copy of the SDK.

## 4. Design the Abstraction's Data Types

A good contract is more than well-chosen methods. Input and output types must also express meaning, valid ranges, and valid cases.

### 4.1. Avoid Ambiguous Primitives

A method like:

~~~python
def reserve(code: str, count: int, key: str) -> dict:
    ...
~~~

does not tell us:

- whether `code` is a SKU, warehouse code, or external product ID;
- whether `count` is in cases or individual units;
- whether `key` is an idempotency key or an auth key;
- which states the returned dictionary can contain.

Named types can be used instead:

~~~python
from dataclasses import dataclass
from typing import NewType

Sku = NewType("Sku", str)
ReservationId = NewType("ReservationId", str)
RequestId = NewType("RequestId", str)

@dataclass(frozen=True)
class ReserveStock:
    sku: Sku
    quantity: int
    request_id: RequestId
~~~

Type names publish intent and assist static analysis tools. Python's `NewType` does not validate data at runtime; if you need to validate SKU format or positive quantities, use a parser or a validating value object.

### 4.2. Clear Stateful Results

Avoid returning a boolean:

~~~python
if inventory.reserve(sku, quantity):
    confirm_order()
else:
    show_error()
~~~

`False` could mean insufficient stock, a nonexistent SKU, a temporary error, or an undetermined outcome. The caller cannot choose the right handling path.

Use a discriminated result type:

~~~python
from dataclasses import dataclass
from enum import Enum

class ReservationStatus(Enum):
    RESERVED = "reserved"
    INSUFFICIENT_STOCK = "insufficient_stock"
    UNKNOWN_SKU = "unknown_sku"
    PENDING = "pending"

@dataclass(frozen=True)
class ReservationResult:
    status: ReservationStatus
    reservation_id: str | None = None
    expires_at: str | None = None
~~~

The contract must specify which fields are populated in each state. For instance, `reservation_id` and `expires_at` are required when `RESERVED`; `PENDING` might require a `request_id` for follow-up polling.

In languages supporting discriminated unions, each state can be modeled with its own required fields to reduce invalid data combinations.

### 4.3. Value Objects and Units

If quantity must be a positive integer, use `PositiveQuantity`. If money requires a currency and rounding rules, use `Money`. If a timestamp requires a time zone, use a timezone-aware datetime type.

Domain types should express:

- meaning;
- unit;
- valid range;
- comparison or calculation rules;
- boundary conversion rules.

There is no need to create a custom type for every string or number. Prioritize concepts that are easily passed by mistake or carry important rules.

### 4.4. Avoid Returning Provider Types

If a port directly returns an SDK response, the caller still depends on the provider:

~~~python
class PaymentPort(Protocol):
    def capture(self, payment_id: str) -> ProviderPaymentIntent:
        ...
~~~

Map it to a type owned by the application contract:

~~~python
@dataclass(frozen=True)
class CaptureReceipt:
    transaction_id: str
    amount: Money
    captured_at: datetime

class PaymentPort(Protocol):
    def capture(self, authorization: AuthorizationId) -> CaptureReceipt:
        ...
~~~

The adapter knows `ProviderPaymentIntent` and converts it into `CaptureReceipt`. The consumer relies only on the data needed for its workflow.

## 5. Design Behavioral Semantics, Not Just Signatures

Two implementations with identical signatures can still behave differently. An abstraction must specify the guarantees the caller is allowed to rely on.

### 5.1. Preconditions and Postconditions

For a `reserve` operation, the contract should state:

- preconditions: valid SKU, positive quantity, properly formatted and scoped `request_id`;
- success outcome: a reservation is created with an identifier;
- postconditions: reserved quantity increases by exactly `quantity`, not exceeding reservable capacity;
- failure: inventory state is not altered outside published rules.

This is the semantic part of the abstraction. If an adapter returns `RESERVED` without actually reserving stock, it violates the contract even though the signature matches completely.

### 5.2. Idempotency

In distributed systems, a caller can lose a response after an operation has already executed. If resending the same request causes additional side effects, the contract fails to meet the caller's needs.

If idempotency is required, the port must express a request identifier:

~~~python
class ReservationPort(Protocol):
    def reserve(self, command: ReserveStock) -> ReservationResult:
        ...

    def get_by_request_id(self, request_id: RequestId):
        ...
~~~

The contract must define that the same `request_id` with the same payload represents the same intent; how the same `request_id` with a different payload is handled; how long keys are retained; and how the caller queries status after a timeout.

Simply adding a `request_id` parameter without enforcement on the implementing side does not establish idempotency.

### 5.3. Synchronous, Asynchronous, and Completion Timing

Method names can hide differences in timing:

- `reserve` returns after stock has been reserved;
- `submit_reservation` only accepts the request and processes it later;
- `schedule_reservation` schedules a future stock reservation.

The caller needs to know whether the operation has completed or was merely accepted. If asynchronous, the contract must specify how to track outcomes, receive events, or query status.

Never switch an implementation from synchronous to asynchronous while keeping the exact same signature and silently altering completion timing. That is a semantic change that can break the caller's workflow.

### 5.4. Consistency and Data Freshness

A query might return an eventually updated projection; a command might require confirmation from an authoritative data source. The contract should clarify:

- how stale the data can be or whether it is only approximate;
- whether read results may be used to make write decisions;
- whether write operations guarantee atomicity;
- when changes become visible to other queries.

For instance, `AvailabilityQuery` might return quantities for display purposes. Checkout should not treat that number as a guarantee of reservation. `ReservationPort` is where a specific reservation request is confirmed.

## 6. Design Errors Around the Caller's Handling Capability

An abstraction should publish only the errors or outcomes the caller needs to decide its next step. It should not force the caller to know database, framework, or provider exceptions.

### 6.1. Meaningful Error Classification

For `ReservationPort`, you might distinguish:

| Outcome/Error | Meaning to caller | Potential appropriate reaction |
|---|---|---|
| INSUFFICIENT_STOCK | Not enough stock at processing time | Ask user to pick a different quantity |
| UNKNOWN_SKU | Product code is unrecognized | Report invalid item |
| INVALID_REQUEST | Request data is invalid | Fix data; do not retry unchanged |
| TEMPORARILY_UNAVAILABLE | Component temporarily unresponsive | Retry under bounded policy |
| RESULT_UNKNOWN | Cannot determine if operation completed | Query by `request_id` before sending a new intent |

The caller does not need to know whether the provider returned HTTP 429 or the SDK threw `RateLimitError`. The adapter translates technical errors into contract outcomes.

### 6.2. Do Not Collapse All Errors into One Outcome

An abstraction that returns only `False` or `OperationFailed` loses information. The caller cannot tell whether to retry or ask the user to correct input.

Conversely, exposing dozens of provider-specific exceptions also couples the contract to too many details. Choose a classification level sufficient for the caller to make sound decisions.

### 6.3. Preserve Internal Technical Causes

The adapter can translate errors:

~~~python
try:
    provider.reserve(...)
except ProviderTimeout as exc:
    raise ReservationResultUnknown() from exc
~~~

The original exception is preserved as the cause for logging and diagnostics. The caller catches errors defined by the application contract without importing `ProviderTimeout`.

### 6.4. Domain Error or Result Value?

Not every situation calls for an exception. If insufficient stock is an expected outcome in the ordering workflow, `ReservationResult` can represent that state. If a negative quantity violates input constraints, a validation error or domain exception can be raised by convention.

Choose consistently based on meaning:

- expected outcomes the caller branches on can be result types;
- invalid input conditions can be validation errors;
- infrastructure errors must be translated inside the adapter;
- undetermined states must be explicitly represented so the caller does not infer failure.

## 7. Avoid Abstractions That Mirror SDKs or Databases

A useful sanity check is placing two designs side by side and asking which one expresses the caller's needs.

### 7.1. SDK-Mirroring Interface

~~~python
class ProviderPaymentPort(Protocol):
    def payment_intents_create(self, **params): ...
    def payment_intents_confirm(self, intent_id, **params): ...
    def payment_intents_capture(self, intent_id, **params): ...
    def payment_intents_cancel(self, intent_id, **params): ...
~~~

Warning signs:

- method names follow the provider's API;
- free-form dictionary parameters;
- caller must know SDK field names and status codes;
- return types may be SDK objects;
- SDK errors can pass straight through the abstraction.

### 7.2. Business-Oriented Interface

~~~python
class PaymentPort(Protocol):
    def authorize(self, request: PaymentRequest) -> AuthorizationResult:
        ...

    def capture(
        self,
        authorization_id: AuthorizationId,
        amount: Money,
    ) -> CaptureResult:
        ...

    def void(
        self,
        authorization_id: AuthorizationId,
    ) -> VoidResult:
        ...
~~~

A business-oriented contract expresses what Checkout or Order needs. The adapter translates requests to the provider's API, maps responses, and handles errors.

### 7.3. Database-Mirroring Interface

~~~python
class SqlRepository(Protocol):
    def execute(self, sql: str, params: dict):
        ...

    def commit(self):
        ...

    def rollback(self):
        ...
~~~

If the business caller has to write SQL itself and manage transactions, the abstraction still exposes the database.

A needs-based contract could be:

~~~python
class OrderStore(Protocol):
    def get(self, order_id: OrderId) -> Order | None:
        ...

    def save(self, order: Order) -> None:
        ...
~~~

If a use case needs a transaction spanning multiple operations, expose a `UnitOfWork` or transaction boundary meaningful to the application. Avoid forcing every caller to manually control ORM connections or transactions.

### 7.4. Overly Generic Interface

An abstraction like:

~~~python
class Service(Protocol):
    def execute(self, action: str, payload: dict) -> object:
        ...
~~~

hides all constraints instead of clarifying them. Callers do not know which actions are valid, what structure the payload takes, or what type the result has. All validation gets pushed to runtime.

Prefer operations and data types tailored to specific needs. Genericity is valuable only when the domain genuinely needs an open set of actions with a well-defined contract for that set.

## 8. Choosing Where to Place Abstractions

A contract should live on the side that needs it or in a stable API module serving that need. Do not place it in the provider's package and force the core to import backward into it.

### 8.1. Place Ports Near the Use Case

Example structure:

~~~text
src/
    checkout/
        application/
            place_order.py
            ports/
                reservation_port.py
        domain/
            order.py
    inventory_adapters/
        warehouse_http_adapter.py
    bootstrap/
        application.py
~~~

Checkout defines `ReservationPort` because Checkout knows what it needs. `WarehouseHttpAdapter` implements the port. Bootstrap wires the two components together.

In some systems, ports may live in the application module or a dedicated contracts module. What matters is clear ownership of the contract and that it does not depend on the adapter.

### 8.2. Do Not Dump Every Interface into `common`

A `common/contracts` folder can be useful if contracts are genuinely shared and have clear ownership. However, moving every interface there merely to avoid circular imports easily turns `common` into a dumping ground for every domain's models.

Ask:

- Who needs this abstraction?
- Who decides its meaning and changes?
- Do multiple parties truly need the exact same concept, or do they just share similar-looking data?
- If the contract changes, who needs to review and test?

Placing contracts where ownership is reflected keeps changes controlled.

### 8.3. Distinguish Inbound Ports from Outbound Ports

Inbound ports express how external actors ask the application to execute a use case, such as `PlaceOrder` or `RefundPayment`.

Outbound ports express capabilities the application needs from the outside, such as `ReservationPort`, `PaymentPort`, or `OrderRepository`.

Both kinds of ports might use similar command or result types, but they serve opposite collaboration directions. Their names and locations should help readers distinguish who is requesting and who is supplying the capability.

## 9. How Does an Adapter Fulfill an Abstraction?

An adapter translates between the application's contract and concrete technology. It can convert:

- domain types into provider payloads;
- internal units into external API units;
- SDK responses into published outcomes;
- SDK exceptions into contract errors;
- storage models into domain objects;
- synchronous protocols into asynchronous messages if allowed by the contract.

Example:

~~~python
class WarehouseHttpAdapter:
    def __init__(self, client):
        self._client = client

    def reserve(self, command: ReserveStock) -> ReservationResult:
        response = self._client.post(
            "/v2/stock/reservations",
            json={
                "product_code": str(command.sku),
                "reserve_count": command.quantity,
                "idempotency_key": str(command.request_id),
            },
        )

        return self._map_response(response)

    def _map_response(self, response):
        if response["result"] == "OK":
            return ReservationResult(
                status=ReservationStatus.RESERVED,
                reservation_id=response["reservation_ref"],
            )
        if response["result"] == "NO_STOCK":
            return ReservationResult(
                status=ReservationStatus.INSUFFICIENT_STOCK,
            )
        if response["result"] == "UNKNOWN_PRODUCT":
            return ReservationResult(
                status=ReservationStatus.UNKNOWN_SKU,
            )
        raise WarehouseProtocolError()
~~~

The caller sees only `ReservationPort` and `ReservationResult`. Field names like `product_code`, `reserve_count`, and `reservation_ref` remain encapsulated inside the adapter.

The adapter must faithfully honor the contract. If the provider does not support idempotency or cannot guarantee atomic reservation, the adapter must not pretend that guarantee holds. Limitations must be reported or the business solution adjusted.

## 10. Wiring Abstractions with Dependency Injection

Once ports and adapters exist, the application must connect them. Dependency Injection (DI) supplies the implementation from the outside to the consuming component.

Example:

~~~python
class PlaceOrder:
    def __init__(self, reservations: ReservationPort):
        self._reservations = reservations

    def execute(self, command):
        result = self._reservations.reserve(command.reservation)
        ...

# Composition root
http_client = WarehouseHttpClient(configuration.warehouse_url)
reservation_adapter = WarehouseHttpAdapter(http_client)
place_order = PlaceOrder(reservation_adapter)
~~~

`PlaceOrder` neither instantiates `WarehouseHttpClient` nor reads URLs from environment variables. The composition root is where concrete implementations and configuration are known to assemble the application.

### 10.1. Constructor Injection

Constructor injection makes required dependencies explicit:

~~~python
class RefundOrder:
    def __init__(
        self,
        orders: OrderRepository,
        payments: PaymentPort,
        clock: Clock,
    ):
        self._orders = orders
        self._payments = payments
        self._clock = clock
~~~

Readers can immediately see that `RefundOrder` requires order data, refund capability, and time. In tests, each dependency can be swapped with an appropriate fake.

### 10.2. DI Cannot Fix a Bad Contract

Injecting an SDK client via a constructor still couples policy to the SDK if the policy's signatures directly accept SDK types. Injecting a generic interface that carries provider-specific parameters likewise fails to create a good abstraction.

The sound order is:

1. Identify the consumer's needs.
2. Design the contract around those needs.
3. Write an adapter implementing the contract.
4. Wire the adapter via DI.

DI is the mechanism for providing dependencies, while abstraction quality comes from contract design.

## 11. Testing Abstractions with Fakes and Contract Tests

An abstraction is useful when the caller can be tested independently of the implementation. However, a fake is helpful only if it follows the same contract semantics.

### 11.1. Contract-Compliant Fakes

~~~python
class FakeReservationPort:
    def __init__(self, result):
        self.result = result
        self.requests = []

    def reserve(self, command):
        self.requests.append(command)
        return self.result

    def release(self, reservation_id):
        return None
~~~

Checkout unit tests can verify reactions to different outcomes:

~~~python
def test_place_order_stops_when_stock_is_insufficient():
    reservations = FakeReservationPort(
        ReservationResult(
            status=ReservationStatus.INSUFFICIENT_STOCK
        )
    )
    use_case = PlaceOrder(reservations)

    result = use_case.execute(sample_order_command())

    assert result.status == "rejected"
    assert len(reservations.requests) == 1
~~~

The test does not need to connect to the warehouse provider. It verifies Checkout policy against the `ReservationPort` contract.

### 11.2. Contract Tests for Adapters

A fake does not prove that a real adapter honors the contract. Adapters must be tested to verify:

- outgoing payloads have the right meaning and units;
- provider responses are mapped accurately;
- timeouts and protocol errors are translated into published outcomes/errors;
- `request_id` is forwarded correctly to preserve idempotency;
- the adapter does not leak SDK types or internal entities outward.

A shared contract test suite can be run across multiple adapters. The same test suite executes against the fake, the HTTP adapter, or another adapter to confirm all implementations share observable behavior.

### 11.3. Testing Compatibility and Dependency Direction

Beyond behavior, you can check:

- business modules do not import SDK or ORM packages;
- ports do not reference provider types;
- return types consist solely of published types;
- swapping implementations requires no changes to callers;
- contract changes are evaluated with consuming parties.

Architecture tests can automate part of the import rules. Contract tests protect semantics. Both kinds of tests complement each other.

## 12. Evaluating Whether an Abstraction Is at the Right Level

An overly narrow abstraction can force callers to orchestrate multiple internal steps. An overly broad abstraction can expose unnecessary capabilities. A technology-mirroring abstraction leaks details. Choose a level tailored precisely to the responsibility.

### 12.1. Too Narrow: Caller Must Self-Orchestrate

If Inventory only exposes:

~~~python
def get_available(sku): ...
def increase_reserved(sku, quantity): ...
~~~

Checkout might have to read first and increment reserved afterward. Between the two operations, data may change; the caller must also know the ordering and execution conditions.

A single `reserve` operation may be more appropriate because Inventory validates and updates state within one consistent unit.

### 12.2. Too Broad: Caller Gets Unnecessary Permissions

An interface managing every Inventory operation gives Checkout the ability to receive stock, adjust inventory, and export reports. This makes the contract harder to understand and widens dependency scope.

Split by usage role and grant only the required permissions.

### 12.3. Too Generic: Loss of Types and Semantics

An `execute` method accepting an action string and payload dictionary may appear flexible, yet it shifts errors from compile time or parse time to runtime. When the set of actions is known, represent them with concrete operations and types.

### 12.4. Too Close to Technology: Fails to Hide Implementation

An interface named `ProviderClientPort` with SDK-like methods does not protect the caller. Switch to business language, use dedicated result types, and translate inside the adapter.

### 12.5. Too Many Abstractions: Unnecessary Overhead

If a function is pure, stable, and used only inside one module with no likelihood of independent change, adding interfaces, factories, and adapters makes the system harder to read. Create abstractions when they protect a boundary, clarify a contract, or enable independent change and testing.

## 13. Comprehensive Example: From Payment SDK to Business Contract

Suppose Checkout needs to collect payment for an order.

### 13.1. SDK-Mirroring API

~~~python
class CheckoutService:
    def __init__(self, stripe):
        self._stripe = stripe

    def pay(self, order):
        intent = self._stripe.PaymentIntent.create(
            amount=int(order.total * 100),
            currency="usd",
            customer=order.customer_provider_id,
            confirm=True,
        )
        if intent.status == "succeeded":
            order.status = "paid"
        return intent
~~~

Checkout currently knows:

- the `PaymentIntent` resource name;
- how to convert money to minor units;
- provider currency conventions;
- the provider-specific customer identifier;
- the `succeeded` status;
- the SDK's response type.

If you change providers or alter how money is represented, Checkout rules must change.

### 13.2. Designing a Needs-Based Contract

~~~python
@dataclass(frozen=True)
class PaymentRequest:
    order_id: OrderId
    customer_id: CustomerId
    amount: Money
    request_id: RequestId

class PaymentStatus(Enum):
    AUTHORIZED = "authorized"
    DECLINED = "declined"
    PENDING = "pending"

@dataclass(frozen=True)
class PaymentResult:
    status: PaymentStatus
    authorization_id: str | None = None

class PaymentPort(Protocol):
    def authorize(self, request: PaymentRequest) -> PaymentResult:
        ...
~~~

The contract expresses:

- the amount and currency;
- customer and order using application identifiers;
- `request_id` to identify the payment intent;
- the statuses Checkout needs to handle.

The contract must state clearly whether `AUTHORIZED` means holding a limit or capturing funds. If capture is a separate step, there should be a `capture` port or method with explicit semantics.

### 13.3. Adapter Translating to the Provider

~~~python
class StripePaymentAdapter:
    def __init__(self, stripe_client):
        self._client = stripe_client

    def authorize(self, request: PaymentRequest) -> PaymentResult:
        response = self._client.PaymentIntent.create(
            amount=to_minor_units(request.amount),
            currency=request.amount.currency.lower(),
            customer=lookup_provider_customer(request.customer_id),
            confirm=True,
            idempotency_key=str(request.request_id),
        )

        if response.status == "requires_capture":
            return PaymentResult(
                status=PaymentStatus.AUTHORIZED,
                authorization_id=response.id,
            )
        if response.status == "succeeded":
            return PaymentResult(
                status=PaymentStatus.AUTHORIZED,
                authorization_id=response.id,
            )
        if response.status == "processing":
            return PaymentResult(status=PaymentStatus.PENDING)
        return PaymentResult(status=PaymentStatus.DECLINED)
~~~

This snippet merely illustrates where translation occurs. Actual mapping must follow the contract and provider documentation; never map two distinct statuses to the same result if they have different business meanings. If the provider has already captured funds in `succeeded` while `requires_capture` only authorizes, the `PaymentResult` contract must distinguish `AUTHORIZED` and `CAPTURED` rather than merging them.

Checkout depends only on `PaymentPort`. The adapter is responsible for understanding the SDK and mapping statuses. When switching providers, a new adapter can implement the same contract if it meets the required guarantees.

### 13.4. Checking Capability Differences

If a new provider does not support idempotency or supports only immediate capture, you cannot assume parity with the old provider. You should:

1. identify which guarantees are mandatory for the business;
2. verify the provider's actual capabilities;
3. design compensating mechanisms if safety can still be guaranteed;
4. if requirements cannot be met, report the limitation clearly and revisit the workflow;
5. test timeout, duplicate submission, and undetermined state scenarios.

A good abstraction does not hide critical truths. It hides unnecessary details while preserving differences that affect the caller's decisions.

## 14. Process for Designing Abstractions Reflecting Business Needs

When creating or improving a port, follow these steps:

1. **Pick the consumer:** identify the use case or module that will depend on the abstraction.
2. **Describe responsibilities:** what decisions must the consumer make or what tasks must it complete?
3. **List needs:** what data, behavior, outcomes, and guarantees are genuinely required?
4. **Strip excess details:** remove endpoints, SDK types, ORM entities, table names, and configurations outside those needs.
5. **Design types:** use commands, DTOs, value objects, enums, or result types with clear semantics.
6. **Define behavior:** preconditions/postconditions, idempotency, completion timing, consistency, and errors.
7. **Assign ownership:** place the contract on the side with the need or in a stable API module belonging to that need.
8. **Write the adapter:** translate between contract and technology; remain faithful to guarantees.
9. **Wire with DI:** supply implementations at the composition root.
10. **Test:** use fakes for policy, contract tests for adapters, and architecture tests for dependency direction.
11. **Evaluate cost:** remove abstractions that merely forward calls or are overly generic without protecting a boundary.

## 15. Review Checklist

Before accepting an abstraction, ask:

- [ ] Does the abstraction clearly serve a specific consumer?
- [ ] Does it describe a capability the consumer needs rather than copying the provider's API?
- [ ] Do operation names and data types use business language?
- [ ] Do parameters contain unnecessary SDK, ORM, HTTP request, or storage schema types?
- [ ] Do results distinguish the states the caller must handle?
- [ ] Do published errors carry stable meaning without leaking internal exceptions?
- [ ] Does the contract define completion timing, retries, idempotency, and consistency if required?
- [ ] Is the interface small and role-focused without granting permissions beyond actual needs?
- [ ] Does the adapter convert data, units, statuses, and errors at the proper boundary?
- [ ] Does the adapter faithfully uphold the contract's guarantees?
- [ ] Can the caller be tested with a fake without real infrastructure?
- [ ] Are there contract tests confirming both implementations and fakes follow the contract?
- [ ] Does the abstraction provide clear benefits outweighing the cost of an extra layer?

## 16. Takeaways

- Abstractions should begin from the consumer's needs, not from an SDK or database method list.
- Ports express required capabilities using application-owned language and data types.
- Small role-focused interfaces prevent consumers from depending on unnecessary operations.
- Contracts must specify behavioral semantics, outcomes, errors, idempotency, and completion timing whenever those affect the caller.
- Adapters translate external technology types, units, statuses, and errors into the published contract.
- Dependency Injection wires implementations; it cannot fix a poorly designed abstraction.
- Fakes and contract tests confirm the caller can operate independently and adapters uphold guarantees.
- Good abstractions hide unnecessary details without hiding differences that are meaningful to the business.

When a contract is designed around real business needs, technology can change on the adapter side while the caller continues working with the same concepts, operations, and guarantees it relies on.
