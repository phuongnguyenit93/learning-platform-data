# Designing an Order, Inventory, and Payment Example with Clear Boundaries Using Java and Spring

An ordering flow typically involves multiple distinct rules: validating the order, reserving inventory, authorizing payment, handling declines, rolling back when a step fails, and notifying the customer of the outcome. If all logic, database tables, and external integrations are placed in a single large service, the system may be easy to write initially but quickly becomes difficult to change. If split too granularly while services still access a shared database or must deploy together, a distributed architecture likewise fails to achieve independence.

This lesson builds a Microservices example using Java and Spring, focusing on three capabilities: **Order**, **Inventory**, and **Payment**. Each capability has its own business responsibilities, data, and contracts. Order orchestrates the purchasing journey; Inventory manages sellable quantities and stock reservations; Payment manages authorization, capture, refund, and payment gateway interactions.

The design must preserve the following boundaries:

- **Order Service** owns the order, order status, and checkout progress.
- **Inventory Service** owns stock quantities, reservations, and stock hold/release rules.
- **Payment Service** owns payment intents, authorization, capture, void, and refund.
- Services communicate via published API or event contracts. A consumer service does not directly access a provider's database.
- Do not create an ACID transaction spanning three databases. The workflow uses sagas, idempotency, outbox/inbox, and compensating actions.

This article belongs to the **Java and Spring** group in Microservices system architecture. The code snippets are design examples to explain boundaries and coordination; configuration, validation, exception mapping, security, migrations, and tests must be added according to the real application.

## 1. Learning Objectives

After this lesson, you can:

- Define the responsibilities and data ownership of Order, Inventory, and Payment.
- Distinguish between domain models, DTO/API contracts, persistence entities, and event schemas.
- Design an ordering flow with inventory reservation and payment without using distributed transactions.
- Use saga orchestration to coordinate steps and compensation on failure.
- Understand the roles of idempotency keys, transactional outbox, inbox/deduplication, and retries.
- Organize Spring Boot code by domain/application/adapter/infrastructure.
- Design clear endpoints, requests/responses, events, and business states.
- Handle ambiguous timeouts, duplicate events, late-arriving messages, and eventual consistency.
- Test individual services, inter-service contracts, and the end-to-end workflow.
- Implement appropriate observability, security, versioning, and operations.

## 2. Business Problem

A customer submits a request to create an order containing items and a payment method. The system needs to:

1. Validate the request and determine the order total according to a trusted pricing policy.
2. Create an order record with an initial status.
3. Request Inventory to reserve the quantity for each SKU.
4. If the reservation succeeds, request Payment authorization.
5. If payment is declined, release the reservation.
6. If both steps succeed, confirm the order.
7. If an operation has an unknown outcome due to a timeout, query the status using the idempotency key before deciding whether to retry or compensate.
8. Emit events so Fulfillment, Notification, and Analytics flows can continue processing.

"Order placed successfully" should not be interpreted as meaning all underlying operations completed simultaneously in a single database transaction. Distributed systems require meaningful intermediate states and recoverability.

### 2.1. Example Assumptions

- An order can contain multiple SKUs.
- Inventory manages available quantities by SKU and can hold stock temporarily.
- The payment gateway supports a suitable reference/idempotency mechanism, or Payment Service has its own deduplication layer.
- Order Service orchestrates the saga.
- Services have separate databases in terms of ownership.
- A message broker is used for asynchronous events/commands.
- Checkout may return a PENDING status while the workflow completes.

In a real system, it is necessary to decide when to capture funds: immediately after authorization, upon shipment, or according to fulfillment policy. This example uses authorization first; capture can be a later step after the order is confirmed or when business rules permit.

## 3. Defining Responsibility Boundaries

### 3.1. Order Service

Order Service owns:

- The Order ID and appropriate tenant/customer reference.
- The list of items accepted for the order.
- A snapshot of prices and currency at the time of placement.
- The business status of the order.
- The history of saga steps and correlation ID.
- The decision of when an order is confirmed or cancelled.
- APIs for customers/staff to look up orders.
- OrderPlaced, OrderConfirmed, OrderCancelled events or corresponding statuses.

Order Service does **not** own:

- Authoritative inventory stock quantities.
- Stock deduction logic in Inventory's database.
- Payment accounts, gateway tokens, or authoritative transaction statuses.
- Internal schemas of Inventory/Payment.

Order stores the information needed to describe the order at the time of purchase. It can store the SKU, product name, unit price, currency, and quantity as a snapshot, but this snapshot does not make Order the owner of catalog or inventory.

### 3.2. Inventory Service

Inventory Service owns:

- Stock by SKU and location/warehouse.
- Available quantity, reserved quantity, or the corresponding ledger.
- Reservation ID, order reference, and reservation expiration time.
- Rules preventing available quantity from dropping below allowed levels.
- Reserve, commit/consume, and release operations.
- InventoryReserved, InventoryRejected, and ReservationReleased events.

Inventory Service does not need to know checkout UI details or how the Payment gateway works. It only needs to know about a request to reserve a quantity for an order with a unique reference code.

### 3.3. Payment Service

Payment Service owns:

- Payment ID and payment attempts.
- Authorization/capture/void/refund statuses.
- Idempotency keys and external transaction references.
- Tokens/payment method references according to security policy.
- Gateway integration, retries, and reconciliation.
- Audit trail and transaction outcomes.

Payment Service does not read the Order table to infer the amount on its own. It receives amount/currency and order reference through a validated contract. Order is where the payable amount is determined; Payment is responsible for processing the transaction and payment status.

### 3.4. Ownership Table

| Concept | Owner | Consumer |
|---|---|---|
| Order status | Order | Web/Mobile, Fulfillment |
| Order item snapshot | Order | Notification, Reporting |
| Available stock | Inventory | Order via API/command |
| Reservation | Inventory | Order via API/event |
| Payment authorization | Payment | Order via API/event |
| Gateway transaction ID | Payment | Support via Payment API |
| Checkout saga state | Order | Operations/Support via API |
| Customer identity | Identity/Customer context | Three services as needed |

If two services need the same information, determine who the source of truth is and let consumers receive the data via contracts or projections. Do not share JPA entities or database write privileges just to save a few lines of code.

## 4. Overall Architecture Diagram

~~~text
                         Client
                           |
                           v
                    API Gateway / BFF
                           |
                           v
                  +-------------------+
                  |   Order Service   |
                  | API + Saga        |
                  | Order DB + Outbox |
                  +----+----------+---+
                       |          |
            Reserve    |          | Authorize
            Inventory  |          | Payment
                       v          v
              +----------------+  +----------------+
              | Inventory      |  | Payment        |
              | Service        |  | Service        |
              | Stock DB       |  | Payment DB     |
              | Reservation    |  | Gateway Adapter|
              +-------+--------+  +-------+--------+
                      |                   |
                      v                   v
                Inventory Event      Gateway Provider

           Order / Inventory / Payment Outbox
                           |
                           v
                     Message Broker
                           |
             +-------------+--------------+
             |             |              |
             v             v              v
        Fulfillment    Notification    Analytics
~~~

The diagram illustrates logical boundaries. An implementation may use REST for operations needing immediate feedback and a broker for events/retries. A message broker can be used for both commands and events if correlation, reply channels, and timeout policies are clear. Avoid maintaining multiple communication mechanisms simultaneously without reason.

## 5. Ordering Flow and Business States

An illustrative saga flow:

~~~text
Client
  |
  | POST /orders + Idempotency-Key
  v
Order Service
  |
  | 1. Create order PENDING
  | 2. Save saga state + outbox command
  v
Inventory Service
  |
  | 3. Reserve stock
  |
  +---- rejected ------------------------------+
  |                                             |
  v                                             v
Reserved                                  Order CANCELLED
  |
  | 4. Request payment authorization
  v
Payment Service
  |
  +---- declined/failed ----------------------+
  |                                           |
  v                                           v
Authorized                              Release reservation
  |                                           |
  | 5. Confirm order                          v
  v                                     Order CANCELLED
Order CONFIRMED
  |
  v
OrderConfirmed event
~~~

An asynchronous implementation can return HTTP 202 Accepted with an orderId and PENDING status, and the client then polls or receives a notification. A synchronous implementation can wait for a bounded duration but still needs to return a "processing" status if the workflow has not finished.

### 5.1. Order State Machine

| Status | Meaning | Common Valid Transitions |
|---|---|---|
| PENDING | Request received, validating steps | INVENTORY_RESERVED, CANCELLED |
| INVENTORY_RESERVED | Sufficient stock reserved | PAYMENT_PENDING, CANCELLED |
| PAYMENT_PENDING | Processing authorization | PAYMENT_AUTHORIZED, PAYMENT_FAILED, PAYMENT_UNKNOWN |
| PAYMENT_UNKNOWN | Gateway outcome undetermined | PAYMENT_AUTHORIZED, PAYMENT_FAILED, MANUAL_REVIEW |
| PAYMENT_AUTHORIZED | Funds authorized | CONFIRMED, COMPENSATION_PENDING |
| CONFIRMED | Order confirmed | FULFILLING, CANCEL_REQUESTED |
| CANCELLED | Order cancelled per business rules | Terminal or separate cancellation-handling state |
| COMPENSATION_PENDING | Rolling back reservation/payment | CANCELLED, MANUAL_REVIEW |

State names and counts can be simplified depending on the product. What matters is that every state transition must be validated against the current state, preventing an old event from reverting a CONFIRMED order back to PENDING.

### 5.2. Inventory Reservation State Machine

| Status | Meaning |
|---|---|
| REQUESTED | Reservation request received |
| RESERVED | Quantity held within expiration window |
| COMMITTED | Reservation consumed for order/fulfillment |
| RELEASED | Quantity released |
| EXPIRED | Hold duration expired per policy |
| REJECTED | Insufficient stock or invalid request |

### 5.3. Payment State Machine

| Status | Meaning |
|---|---|
| CREATED | Payment attempt created |
| AUTHORIZING | Calling gateway |
| AUTHORIZED | Gateway confirmed authorization |
| DECLINED | Gateway explicitly declined |
| UNKNOWN | Timeout or inconclusive outcome |
| CAPTURED | Funds captured |
| VOIDED | Authorization cancelled |
| REFUND_PENDING | Processing refund |
| REFUNDED | Funds refunded |
| FAILED | Terminal failure per policy |

Do not lump all errors into FAILED. A timeout can occur after the gateway has already processed successfully; blindly calling again can create duplicate transactions.

## 6. Designing the Repository Along Boundaries

A mono-repository can still maintain clear service boundaries:

~~~text
commerce-platform/
  order-service/
    src/main/java/.../order/
      api/
      application/
      domain/
      infrastructure/
    src/test/...
  inventory-service/
    src/main/java/.../inventory/
      api/
      application/
      domain/
      infrastructure/
  payment-service/
    src/main/java/.../payment/
      api/
      application/
      domain/
      infrastructure/
  contracts/
    openapi/
    events/
  platform/
    compose/
    observability/
~~~

The contracts directory contains only versioned public schemas/interfaces. Do not place JPA entities, repositories, or internal domain classes of a service into a shared library.

One way to organize packages within each service:

- **api:** Controllers, request/response DTOs, exception mapping.
- **application:** Use cases, command handlers, local transaction orchestration.
- **domain:** Entities/aggregates, value objects, domain services, invariants.
- **infrastructure:** JPA repository implementations, HTTP clients, broker adapters, outbox relay.

It is not mandatory to use these exact package names. What matters is that the domain does not depend on frameworks and adapters are where the external world is translated to and from the business model.

## 7. Order API Contract

An order creation endpoint:

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 6b8c2b2e-unique-client-request

{
  "customerId": "customer-100",
  "items": [
    {
      "sku": "SKU-001",
      "quantity": 2
    },
    {
      "sku": "SKU-002",
      "quantity": 1
    }
  ],
  "paymentMethodToken": "token-reference"
}
~~~

The token in the example is a reference issued by a secure payment process, not a raw card number. Do not store or log sensitive card information in Order Service.

Order Service should fetch prices from the Catalog/Pricing context or a backend-verified snapshot. Do not trust unitPrice submitted directly by the client. The response might be:

~~~json
{
  "orderId": "order-9001",
  "status": "PENDING",
  "createdAt": "2026-11-12T02:30:00Z",
  "statusUrl": "/api/v1/orders/order-9001"
}
~~~

With HTTP 202, the response only confirms that the request has been accepted. The client needs to poll status via statusUrl or receive notifications. If the workflow completes quickly, the API can return 201/200 according to published semantics; do not promise the order is CONFIRMED when asynchronous steps have not yet completed.

### 7.1. DTOs Are Not Domain Entities

Request:

~~~java
public record PlaceOrderRequest(
    String customerId,
    List<OrderItemRequest> items,
    String paymentMethodToken
) {}

public record OrderItemRequest(
    String sku,
    int quantity
) {}
~~~

Response:

~~~java
public record PlaceOrderResponse(
    String orderId,
    String status,
    Instant createdAt,
    String statusUrl
) {}
~~~

These DTOs belong to the API layer. The domain model can have types such as OrderId, Money, Quantity, OrderLine, and enum/value object statuses. Do not use request DTOs as JPA entities just to reduce class count.

## 8. Order Domain Model

An abbreviated example:

~~~java
public enum OrderStatus {
    PENDING,
    INVENTORY_RESERVED,
    PAYMENT_PENDING,
    PAYMENT_UNKNOWN,
    PAYMENT_AUTHORIZED,
    CONFIRMED,
    COMPENSATION_PENDING,
    CANCELLED
}
~~~

~~~java
public record Money(long amountMinor, String currency) {
    public Money {
        if (amountMinor < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Currency is required");
        }
    }
}
~~~

Using the smallest currency unit (for example VND dong or cents depending on the currency) and an explicit currency code helps avoid floating-point rounding errors. For currencies with different fractional rules, use an appropriate currency library/policy instead of assuming every currency has two decimal places.

The Order aggregate should protect Order's own invariants:

- An order must have at least one valid item.
- Quantity is positive and bounded.
- Currency is consistent according to rules.
- Total amount is calculated from a trusted price snapshot.
- Do not allow transitions from a terminal state back to an initial state.
- Confirm only when business preconditions are satisfied.

The Order domain does not directly deduct inventory or call the gateway. It expresses business intent; the application layer coordinates external capabilities.

## 9. Order Application Service in Spring

The controller only accepts HTTP requests, validates request structure, and invokes the use case:

~~~java
@RestController
@RequestMapping("/api/v1/orders")
class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<PlaceOrderResponse> place(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody PlaceOrderRequest request) {

        PlaceOrderResult result = placeOrder.execute(key, request);

        URI statusUri = URI.create(
            "/api/v1/orders/" + result.orderId()
        );

        return ResponseEntity.accepted()
            .location(statusUri)
            .body(new PlaceOrderResponse(
                result.orderId(),
                result.status().name(),
                result.createdAt(),
                statusUri.toString()
            ));
    }
}
~~~

The use case writes the Order, saga state, and outbox command within **a single local transaction of the Order DB**:

~~~java
@Service
class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;
    private final SagaRepository sagas;
    private final OutboxRepository outbox;
    private final OrderFactory orderFactory;

    PlaceOrderService(
            OrderRepository orders,
            SagaRepository sagas,
            OutboxRepository outbox,
            OrderFactory orderFactory) {
        this.orders = orders;
        this.sagas = sagas;
        this.outbox = outbox;
        this.orderFactory = orderFactory;
    }

    @Transactional
    public PlaceOrderResult execute(
            String idempotencyKey,
            PlaceOrderRequest request) {

        var existing = orders.findByIdempotencyKey(idempotencyKey);
        if (existing.isPresent()) {
            return PlaceOrderResult.from(existing.get());
        }

        Order order = orderFactory.createFrom(request, idempotencyKey);
        CheckoutSaga saga = CheckoutSaga.start(order.id());

        orders.save(order);
        sagas.save(saga);

        outbox.append(ReserveInventoryCommand.from(order, saga));

        return PlaceOrderResult.from(order);
    }
}
~~~

This is pseudocode with illustrative types and methods; you must implement a uniqueness constraint for the idempotency key and handle race conditions when two requests with the same key arrive concurrently. If the transaction commit fails, both the order and the outbox record must roll back together.

**Do not call Inventory or Payment over HTTP inside a long database transaction.** Making network calls inside a transaction can hold connections/locks for a long time and cannot roll back side effects that already occurred in another service.

## 10. Order Database and Outbox

Order Service can own the following tables:

~~~sql
CREATE TABLE orders (
    order_id            VARCHAR(64) PRIMARY KEY,
    customer_id         VARCHAR(64) NOT NULL,
    status              VARCHAR(32) NOT NULL,
    total_minor         BIGINT NOT NULL,
    currency            CHAR(3) NOT NULL,
    idempotency_key     VARCHAR(128) NOT NULL UNIQUE,
    version             BIGINT NOT NULL,
    created_at          TIMESTAMP NOT NULL,
    updated_at          TIMESTAMP NOT NULL
);

CREATE TABLE order_items (
    order_id            VARCHAR(64) NOT NULL,
    line_number         INTEGER NOT NULL,
    sku                 VARCHAR(128) NOT NULL,
    product_name        VARCHAR(255),
    quantity            INTEGER NOT NULL,
    unit_price_minor    BIGINT NOT NULL,
    currency            CHAR(3) NOT NULL,
    PRIMARY KEY (order_id, line_number)
);

CREATE TABLE checkout_sagas (
    saga_id             VARCHAR(64) PRIMARY KEY,
    order_id            VARCHAR(64) NOT NULL UNIQUE,
    state               VARCHAR(40) NOT NULL,
    inventory_reservation_id VARCHAR(64),
    payment_id          VARCHAR(64),
    last_error_code     VARCHAR(64),
    version             BIGINT NOT NULL,
    updated_at          TIMESTAMP NOT NULL
);

CREATE TABLE outbox_messages (
    message_id          VARCHAR(64) PRIMARY KEY,
    aggregate_id        VARCHAR(64) NOT NULL,
    event_type          VARCHAR(128) NOT NULL,
    payload             TEXT NOT NULL,
    created_at          TIMESTAMP NOT NULL,
    published_at        TIMESTAMP
);
~~~

The schema is illustrative; choose column types, indexes, JSON/JSONB, and timestamps according to the actual database. The outbox relay reads unpublished records and sends them to the broker. Publishing may repeat if the relay crashes after sending but before marking as published; consumers need idempotency.

### 10.1. What Does the Transactional Outbox Solve?

If the code does:

1. Commit Order to the database.
2. Publish OrderPlaced to the broker.

The process may crash between the two steps, creating an order with no event. If published before commit, consumers may receive an event for an order that does not yet exist.

The outbox records business state and the message in the same local transaction. An independent publisher sends the message after commit. This guarantees recording the intent to emit the event alongside the data; it does **not** by itself guarantee the message is delivered strictly once.

### 10.2. Outbox Relay

It can be implemented using polling, CDC, or an appropriate connector. When polling:

- Select unpublished records in bounded batches.
- Send messages with a stable messageId.
- Mark as published after broker confirmation.
- Retry with backoff when the broker errors.
- Monitor the age of unpublished records and backlog rate.
- Maintain a retention/cleanup policy.
- Do not delete records without proof of publication.

If using CDC, manage offsets, schemas, and permissions to access the database change log.

## 11. Inventory API and Reservation

Inventory does not merely have a "deduct stock" endpoint. It needs a reservation model to avoid holding stock indefinitely and to allow the saga to compensate.

A contract:

~~~http
POST /api/v1/reservations HTTP/1.1
Content-Type: application/json
Idempotency-Key: reserve-order-9001

{
  "reservationId": "res-order-9001",
  "orderId": "order-9001",
  "expiresAt": "2026-11-12T02:45:00Z",
  "items": [
    {"sku": "SKU-001", "quantity": 2},
    {"sku": "SKU-002", "quantity": 1}
  ]
}
~~~

Success response:

~~~json
{
  "reservationId": "res-order-9001",
  "status": "RESERVED",
  "expiresAt": "2026-11-12T02:45:00Z"
}
~~~

Rejection responses need stable error codes, such as INSUFFICIENT_STOCK, SKU_NOT_SELLABLE, or RESERVATION_EXPIRED. Do not force consumers to parse message text to make business decisions.

### 11.1. Inventory Schema

~~~sql
CREATE TABLE inventory_stock (
    sku                 VARCHAR(128) NOT NULL,
    warehouse_id        VARCHAR(64) NOT NULL,
    available_quantity  INTEGER NOT NULL,
    reserved_quantity   INTEGER NOT NULL,
    version              BIGINT NOT NULL,
    PRIMARY KEY (sku, warehouse_id),
    CHECK (available_quantity >= 0),
    CHECK (reserved_quantity >= 0)
);

CREATE TABLE inventory_reservations (
    reservation_id      VARCHAR(64) PRIMARY KEY,
    order_id            VARCHAR(64) NOT NULL UNIQUE,
    status              VARCHAR(32) NOT NULL,
    expires_at          TIMESTAMP NOT NULL,
    created_at          TIMESTAMP NOT NULL,
    updated_at          TIMESTAMP NOT NULL
);

CREATE TABLE inventory_reservation_items (
    reservation_id      VARCHAR(64) NOT NULL,
    sku                 VARCHAR(128) NOT NULL,
    warehouse_id        VARCHAR(64) NOT NULL,
    quantity            INTEGER NOT NULL,
    PRIMARY KEY (reservation_id, sku, warehouse_id)
);
~~~

Inventory DB is the source of truth for stock/reservations. Order only stores the reservation ID and necessary outcomes to describe progress.

### 11.2. Stock Reservation Must Be Atomic in Inventory

A conditional update operation:

~~~sql
UPDATE inventory_stock
SET available_quantity = available_quantity - :quantity,
    reserved_quantity = reserved_quantity + :quantity,
    version = version + 1
WHERE sku = :sku
  AND warehouse_id = :warehouseId
  AND available_quantity >= :quantity;
~~~

If the updated row count is 1, reserving that SKU succeeded; if 0, it must determine whether stock is insufficient or the SKU does not exist per contract. For multiple items, the entire reservation must be processed in a single local Inventory transaction to avoid reserving half a cart without a clear status.

If the same SKU appears multiple times in the request, aggregate the quantities before reserving. With multiple warehouses, the allocation algorithm must be decided inside Inventory, without letting Order access individual warehouses directly.

### 11.3. Reservation and Expiry

Reservations need a TTL or expiration timestamp. A scheduled job can find expired RESERVED reservations and release stock. However, the job can run repeatedly or race with commit/release; state transitions need conditional updates/versions so only one side wins.

If payment times out and the saga is in the UNKNOWN state, do not automatically release the reservation too early before the payment outcome is verified. The reservation hold duration must coordinate with Payment deadlines, retries, and reconciliation.

## 12. Inventory Application Service

The reserve use case must protect invariants within a local transaction:

~~~java
@Service
class ReserveInventoryService {
    private final InventoryReservationRepository reservations;
    private final StockRepository stock;
    private final InventoryOutbox outbox;

    ReserveInventoryService(
            InventoryReservationRepository reservations,
            StockRepository stock,
            InventoryOutbox outbox) {
        this.reservations = reservations;
        this.stock = stock;
        this.outbox = outbox;
    }

    @Transactional
    public ReservationResult reserve(ReserveInventoryCommand command) {
        var existing = reservations.findById(command.reservationId());
        if (existing.isPresent()) {
            return ReservationResult.from(existing.get());
        }

        var items = normalizeAndValidate(command.items());
        var reservation = InventoryReservation.requested(
            command.reservationId(),
            command.orderId(),
            command.expiresAt()
        );

        reservations.save(reservation);

        for (var item : items) {
            int changed = stock.reserve(
                item.sku(),
                item.warehouseId(),
                item.quantity()
            );
            if (changed != 1) {
                throw new InsufficientStockException(item.sku());
            }
            reservation.addReservedItem(item);
        }

        reservation.markReserved();
        reservations.save(reservation);
        outbox.append(InventoryReservedEvent.from(reservation));

        return ReservationResult.from(reservation);
    }
}
~~~

If one SKU is insufficient, the exception must roll back all stock updates in the Inventory transaction. When using JPA, check transaction rollback rules; checked exceptions may not roll back by default depending on configuration. With bulk SQL, handle updated row counts and appropriate locking/versioning.

Do not place stock reservation logic in Order Service by having Order call Inventory repositories. That breaks data ownership and creates transaction coupling.

## 13. Payment API and Authorization

Payment Service provides a contract decoupled from any specific gateway:

~~~http
POST /api/v1/payment-authorizations HTTP/1.1
Content-Type: application/json
Idempotency-Key: authorize-order-9001

{
  "paymentId": "pay-order-9001",
  "orderId": "order-9001",
  "amountMinor": 44800,
  "currency": "VND",
  "paymentMethodToken": "provider-token-reference"
}
~~~

Response:

~~~json
{
  "paymentId": "pay-order-9001",
  "status": "AUTHORIZED",
  "authorizedAmountMinor": 44800,
  "currency": "VND",
  "providerReference": "provider-ref-abc"
}
~~~

Tokens must be managed according to the provider's security standards. Do not send PAN/CVV through Order Service when tokenization can be used; do not write payment tokens or sensitive data to logs.

### 13.1. Payment Does Not Depend on the Order Schema

Payment receives orderId as a reference for reconciliation, but does not query the Order DB to calculate amounts or check status. If Payment needs to know whether an instruction is valid, the contract must carry sufficient information and have appropriate authorization/service-to-service trust mechanisms.

### 13.2. Gateway Adapter

The application service should depend on a port:

~~~java
public interface PaymentGateway {
    GatewayAuthorization authorize(AuthorizationRequest request);
    GatewayResult voidAuthorization(String providerReference);
    GatewayResult capture(String providerReference, Money amount);
    GatewayResult refund(String providerReference, Money amount);
}
~~~

The adapter implements the provider's protocol:

~~~java
@Component
class ExternalPaymentGatewayAdapter implements PaymentGateway {
    private final ProviderHttpClient client;

    ExternalPaymentGatewayAdapter(ProviderHttpClient client) {
        this.client = client;
    }

    @Override
    public GatewayAuthorization authorize(AuthorizationRequest request) {
        // Map domain request to provider request.
        // Use provider idempotency/reference when supported.
        // Map provider response into a stable domain result.
        throw new UnsupportedOperationException("Provider adapter example");
    }

    @Override
    public GatewayResult voidAuthorization(String reference) {
        throw new UnsupportedOperationException("Provider adapter example");
    }

    @Override
    public GatewayResult capture(String reference, Money amount) {
        throw new UnsupportedOperationException("Provider adapter example");
    }

    @Override
    public GatewayResult refund(String reference, Money amount) {
        throw new UnsupportedOperationException("Provider adapter example");
    }
}
~~~

The methods have illustrative bodies to demonstrate the port/adapter boundary; production code must call the real SDK/HTTP client with timeouts, authentication, error mapping, idempotency, and observability. Domain/application should not know gateway-specific field names or exceptions.

## 14. Saga Orchestration in Order

A saga is a sequence of local operations across multiple services. Each operation has an outcome and may have a **compensating action** to make up for it when the workflow cannot proceed.

In the example:

| Step | Service | Operation | Compensation |
|---|---|---|---|
| 1 | Order | Create PENDING order and saga | Cancel order if no side effects occurred |
| 2 | Inventory | Reserve stock | Release reservation |
| 3 | Payment | Authorize payment | Void authorization |
| 4 | Order | Confirm order | Cancellation flow per policy |
| 5 | Fulfillment | Start execution | May need separate cancel/return, not always reversible |

Not every operation can be fully reversed. An email already sent cannot be "recalled"; a handed-over shipment needs a return flow. Compensation is a new business operation with its own outcome, not an ACID rollback.

### 14.1. Why Choose Orchestration?

In this example, Order owns the checkout state and can coordinate the Inventory/Payment steps. A separate saga orchestrator may also make sense when the workflow is very complex or shared across multiple domains.

Orchestration helps:

- View the entire workflow state in one place.
- Enforce step ordering and transition conditions.
- Manage timeouts, retries, compensation, and manual review.
- Make progress easy to query for support.

In return, the Order/Saga component must be designed for HA, persist state durably, and not become a dumping ground for all Inventory/Payment domain logic.

### 14.2. Saga State Machine

~~~text
STARTED
   |
   v
WAITING_FOR_INVENTORY
   |
   +---- InventoryRejected ----> CANCELLED
   |
   v
WAITING_FOR_PAYMENT
   |
   +---- PaymentDeclined ------> COMPENSATING_INVENTORY
   |                                  |
   |                                  v
   |                              CANCELLED
   |
   +---- PaymentUnknown ------> RECONCILING_PAYMENT
   |
   v
PAYMENT_AUTHORIZED
   |
   v
CONFIRMING_ORDER
   |
   +---- success -------------> CONFIRMED
   |
   +---- failure -------------> COMPENSATING_PAYMENT
                                      |
                                      v
                              COMPENSATING_INVENTORY
                                      |
                                      v
                                 CANCELLED
~~~

A real state machine must handle duplicate events, out-of-order events, timeouts, worker restarts, and unknown states.

## 15. Compensation Must Be Designed as Its Own Use Case

For example, when Payment declines:

1. The Order saga receives PaymentDeclined.
2. The saga transitions to COMPENSATING_INVENTORY.
3. Sends a ReleaseReservation command with a stable reservationId.
4. Inventory checks that the reservation is RESERVED and releases it exactly once.
5. Inventory emits ReservationReleased.
6. The saga transitions Order to CANCELLED with reason PAYMENT_DECLINED.

If the release fails temporarily, the saga stays in COMPENSATION_PENDING and retries with limits. Never mark CANCELLED as if stock has already been returned when Inventory has not confirmed.

If Payment authorization succeeds but the order confirmation step encounters an error, Payment Service needs to execute void authorization with an idempotency key. If the authorization was already captured, a refund may be required; the two operations have different semantics and timings.

### 15.1. Timeout Does Not Equal Failure

Suppose the Payment gateway already authorized, but the response was lost on the network. Payment Service sees a timeout. Order does not receive PaymentAuthorized and therefore does not know the outcome.

Safe behavior:

- Payment Service marks the state as UNKNOWN/RECONCILIATION_REQUIRED.
- Use the same idempotency key when querying or retrying per the provider's contract.
- Check the provider reference/transaction status.
- Emit the final outcome once determined.
- Order keeps the PAYMENT_UNKNOWN state and does not create a new order with the same key.
- If unable to determine within the deadline, transition to MANUAL_REVIEW per the runbook.

Treating a timeout as DECLINED and retrying authorization with a new key can result in two authorizations.

## 16. Idempotency Across Services

Message brokers and HTTP clients can retry. Consumers can receive the same event multiple times. Therefore, every operation with side effects needs idempotency.

Example keys:

~~~text
Order create:          create-order:{client-key}
Inventory reservation: reserve:{orderId}
Payment authorization: authorize:{orderId}:{attempt}
Inventory release:     release:{reservationId}
Payment void:           void:{paymentId}
~~~

This naming is illustrative; keys must be unique within the provider/service scope, contain no sensitive data, and have an appropriate retention period.

### 16.1. Idempotency in the Database

Unique constraints can be created:

~~~sql
CREATE UNIQUE INDEX uq_orders_idempotency
ON orders(idempotency_key);

CREATE UNIQUE INDEX uq_payment_operation_key
ON payment_operations(idempotency_key);

CREATE UNIQUE INDEX uq_reservation_order
ON inventory_reservations(order_id);
~~~

When receiving a request with a duplicate key:

- If the payload hash matches and the operation has completed, return the previous result.
- If the operation is in progress, return the current status or a retryable response.
- If the key is the same but the payload differs, return a conflict error.
- Do not create a new operation merely because the client timed out and resent.

### 16.2. Inbox/Deduplication for Events

Consumers can store processed messageIds:

~~~sql
CREATE TABLE inbox_messages (
    consumer_name VARCHAR(128) NOT NULL,
    message_id VARCHAR(64) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Within the same local transaction, the consumer records the inbox entry and updates business state. If the messageId already exists, skip the side effect and acknowledge the message according to broker semantics.

The inbox needs a retention/cleanup and replay strategy. Deleting records too early while the broker can still replay old messages can allow duplicate side effects to reappear.

## 17. Event Contracts Between Services

An OrderPlaced event might be:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "occurredAt": "2026-11-12T02:30:00Z",
  "correlationId": "checkout-9001",
  "aggregateId": "order-9001",
  "payload": {
    "orderId": "order-9001",
    "customerId": "customer-100",
    "items": [
      {"sku": "SKU-001", "quantity": 2}
    ],
    "totalMinor": 44800,
    "currency": "VND"
  }
}
~~~

Events should represent business events that occurred, not persistence object dumps. Include only fields that consumers need and are permitted to use.

### 17.1. Commands and Events Are Different

- **Command:** requests an action, e.g., ReserveInventory or AuthorizePayment.
- **Event:** notifies that an event has occurred, e.g., InventoryReserved or PaymentAuthorized.

A command can be rejected due to the current business state. An event describes a fact already recorded. Do not name a command like a completed event because consumers will misunderstand its semantics.

### 17.2. Schema Evolution

When adding fields:

- Define default/null/presence semantics.
- Old consumers must ignore unknown fields or handle them per contract.
- Do not change the meaning of existing fields.
- Version/schema compatibility must be tested.
- Breaking changes require a migration or a new event version.
- Retain sufficient metadata to investigate producer version and correlation.

Do not use a shared Java class as an event contract across services written in multiple languages.

## 18. Transaction Boundaries Within Each Service

Each service manages transactions with its own database:

~~~text
Order DB:
  Order + Saga + Outbox

Inventory DB:
  Stock + Reservation + Outbox + Inbox

Payment DB:
  Payment operation + Provider reference + Outbox + Inbox
~~~

Local transactions can ensure changes within the same database are consistent. Across services, the saga coordinates eventual consistency.

### 18.1. Do Not Use Distributed Transactions for This Flow by Default

2-phase commit/XA can create operational coupling, hold resources for long periods, and fails to resolve side effects at an external payment gateway. For commerce transactions, sagas with idempotency/reconciliation are usually more practical.

There are business cases requiring strong consistency within a bounded context; in those cases, keep the transaction inside the service owning the data. Do not stretch a transaction across services just to make final states "update at the same time."

### 18.2. Optimistic Locking for Order/Saga

Multiple events can arrive nearly simultaneously. Use a version to prevent two handlers from overwriting state:

~~~sql
UPDATE checkout_sagas
SET state = :nextState,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE saga_id = :sagaId
  AND version = :expectedVersion;
~~~

If the updated row count is 0, the state has changed or the request is stale. The handler must reload and evaluate whether the event is duplicate, out-of-order, or a genuine conflict. Do not blindly overwrite new state with an old event.

## 19. Spring Package Structure and Dependency Direction

A suggested structure in Order Service:

~~~text
order/
  api/
    OrderController.java
    PlaceOrderRequest.java
    OrderResponse.java
    OrderExceptionHandler.java
  application/
    PlaceOrderUseCase.java
    PlaceOrderService.java
    CheckoutSagaHandler.java
    port/
      InventoryPort.java
      PaymentPort.java
      OrderRepository.java
      OutboxPort.java
  domain/
    Order.java
    OrderId.java
    OrderLine.java
    Money.java
    OrderStatus.java
    CheckoutSaga.java
  infrastructure/
    persistence/
      JpaOrderRepository.java
      OrderJpaEntity.java
      SagaJpaEntity.java
      OutboxJpaEntity.java
    inventory/
      InventoryHttpAdapter.java
    payment/
      PaymentHttpAdapter.java
    messaging/
      OrderEventPublisher.java
~~~

Dependency direction:

~~~text
API / Messaging Adapter
        |
        v
Application Use Case
        |
        v
Domain Model

Infrastructure Adapters ---> Application Ports
Infrastructure Adapters ---> External systems
~~~

The domain does not import Spring Web, JPA entities, or HTTP clients. Application can use Spring transaction annotations; if you want domain/application to be purer Java, you can place transaction boundaries in adapter/use case configurations.

## 20. Ports for Inventory and Payment

The Order application layer depends on interfaces defined by Order:

~~~java
public interface InventoryPort {
    ReservationResult reserve(ReserveInventoryRequest request);
    void release(String reservationId, String idempotencyKey);
}

public interface PaymentPort {
    AuthorizationResult authorize(AuthorizePaymentRequest request);
    void voidAuthorization(String paymentId, String idempotencyKey);
}
~~~

Adapters implement these using an HTTP client or by publishing commands to a broker. The interfaces only contain the contracts Order needs; do not expose Inventory/Payment repositories or entities.

### 20.1. Choosing HTTP or Message Broker

| Criterion | HTTP/gRPC | Message Broker |
|---|---|---|
| Immediate response | Well suited | Requires reply pattern or async status |
| Temporal coupling | Caller waits for provider | Producer/consumer decoupled in time |
| Retries | Client needs explicit policy | Broker has redelivery; consumer must still be idempotent |
| Backpressure | Connection/concurrency limits | Queue/backlog, consumer lag |
| Observability | Request-response traces | Trace context in messages |
| Failure handling | Timeouts/5xx | Retries/DLQ/replay |
| Best suited for | Queries/commands needing immediate feedback | Long workflows, event fan-out, burst loads |

There is no single choice. You can reserve inventory via synchronous API for fast feedback and then process payment asynchronously; or use commands/events throughout when checkout can return PENDING. Semantics must be agreed upon with clients and SLOs.

## 21. HTTP Adapter and Timeouts

Illustrative adapter example:

~~~java
@Component
class InventoryHttpAdapter implements InventoryPort {
    private final RestClient restClient;

    InventoryHttpAdapter(RestClient.Builder builder) {
        this.restClient = builder
            .baseUrl("http://inventory-service")
            .build();
    }

    @Override
    public ReservationResult reserve(ReserveInventoryRequest request) {
        return restClient.post()
            .uri("/api/v1/reservations")
            .header("Idempotency-Key", request.idempotencyKey())
            .body(request)
            .retrieve()
            .body(ReservationResult.class);
    }

    @Override
    public void release(String reservationId, String key) {
        restClient.post()
            .uri("/api/v1/reservations/{id}/release", reservationId)
            .header("Idempotency-Key", key)
            .retrieve()
            .toBodilessEntity();
    }
}
~~~

Connect/read/response timeouts must be configured on the HTTP client factory according to the Spring version and implementation. Do not set infinite timeouts. For commands with side effects, timeouts must go hand in hand with idempotency and the ability to query outcomes; retrying a POST without a key can create duplicates.

## 22. Error Mapping and Retry Policy

Not all errors should be retried.

| Error | Recommended Behavior |
|---|---|
| Validation 400 | Do not retry |
| Unauthorized/Forbidden | Do not retry; resolve auth |
| Insufficient stock | Final business outcome for the current attempt |
| 409 idempotency conflict | Do not blindly retry; investigate key/payload |
| 429 rate limited | Retry with backoff/jitter per Retry-After |
| 5xx transient | Bounded retry if the operation is idempotent |
| Connection timeout before sending | Can retry per policy |
| Read timeout after sending side effect | Outcome is UNKNOWN; query by idempotency key |
| Circuit open | Temporarily avoid calling dependency; keep workflow in appropriate state |
| Schema/contract error | Do not retry continuously; alert and fix compatibility |

Retries should have bounded attempts, exponential backoff, and jitter. Do not retry simultaneously at multiple layers without calculating the total call count; three gateway retries, three service retries, and five broker redeliveries can multiply requests dramatically.

## 23. Service-to-Service Security

The three internally communicating services still require authentication and authorization:

- mTLS or an appropriate workload identity mechanism.
- OAuth2 client credentials/service tokens when appropriate.
- Scopes/audiences restricted per API.
- Network policies as an additional layer, not a replacement for authentication.
- Secrets and gateway tokens stored in a secret manager.
- Do not log payment tokens, credentials, or card data.
- Validate tenant/customer authorization at boundaries.
- Do not trust orderId or tenantId in a message if the producer is not authorized to emit that event.
- Audit authorization, capture, void, and refund operations.
- Maintain credential rotation and revocation policies.

Payment Service should have minimum privileges to call the provider; Order Service does not need provider credentials. Inventory does not need to know payment tokens.

## 24. Testing Each Boundary

### 24.1. Domain Unit Tests

Verify invariants without needing a Spring context:

- Order cannot confirm without an inventory reservation or payment authorization.
- Quantity must be positive.
- Do not allow transition from CANCELLED to CONFIRMED.
- Reservation releases only once.
- Payment authorization cannot capture more than the allowed amount.
- Money must have a valid currency.

Transition test example:

~~~java
@Test
void cannotConfirmOrderBeforePaymentAuthorization() {
    Order order = Order.pending(OrderId.of("order-1"));

    assertThrows(
        InvalidOrderTransitionException.class,
        order::confirm
    );
}
~~~

This is an illustrative test; actual domain APIs must be implemented according to the chosen model.

### 24.2. Repository/Integration Tests

Use a production-compatible database or Testcontainers to verify:

- Unique idempotency key.
- Transaction rollback when one item has insufficient stock.
- Optimistic locking and concurrent reservations.
- Outbox written alongside business state.
- Migrations working against existing data.
- Inbox deduplication.

Do not rely solely on H2 if the production database has SQL/locking differences affecting correctness.

### 24.3. Contract Tests

Verify:

- Order requests received by Inventory.
- Reservation results/error codes.
- Payment authorization requests/responses.
- Event schemas and compatibility.
- Consumer handling of new/optional fields.
- Authentication scopes and timeout/error semantics.

Provider verification must run against versioned contracts. Contract tests reduce integration risk but do not replace end-to-end workflows.

### 24.4. Saga Integration Tests

Mandatory scenarios that should be included:

1. Reserve succeeds, authorize succeeds, order CONFIRMED.
2. Inventory rejects, payment is not called.
3. Payment declines, reservation is released.
4. Payment times out but gateway already authorized, reconciliation finds the result.
5. Broker delivers an event twice, side effect occurs only once.
6. Consumer receives events out of order, state does not regress.
7. Order Service restarts after writing outbox, workflow still continues.
8. Inventory release times out, saga remains in COMPENSATION_PENDING and retries safely.
9. Payment authorization succeeds but Order confirm fails, void is processed.
10. A reservation expires while the saga is still waiting on payment; the outcome is coordinated properly.

## 25. Local Development with Spring Boot

The three services and broker/databases can be run locally using Docker Compose or test containers. Each service uses its own database or separate database instances/schemas depending on the testing fidelity required. If using a single local PostgreSQL instance, three separate databases can be created to simulate ownership, even though the physical failure domain remains shared locally.

Example service directory:

~~~text
order-service       :8081  -> order_db
inventory-service   :8082  -> inventory_db
payment-service     :8083  -> payment_db
message-broker      :9092
~~~

Local configuration is only for development; production requires appropriate secrets, network policies, TLS, HA, resource limits, and backups. Never commit real credentials to the repository.

### 25.1. Configuration by Environment

Use environment variables or a secret manager for:

- Database URL/username/password.
- Broker bootstrap servers.
- Service endpoints.
- Timeout/retry settings.
- Payment provider credentials.
- Feature flags and workflow deadlines.

Do not put production credentials in application.yml. Distinguish public configs from secrets.

## 26. Observability Across the Three Services

Each request/order needs a correlationId or trace context propagated through:

~~~text
API Gateway
    |
    v
Order Service
    |---- HTTP/Command ---> Inventory
    |---- HTTP/Command ---> Payment
    |
    +---- Outbox ---> Broker ---> Consumers
~~~

Useful metrics:

| Service | Metric |
|---|---|
| Order | order create rate, pending age, saga duration, cancellation rate |
| Inventory | reservation success/reject, reserve latency, expiry count |
| Payment | authorization success/decline/unknown, gateway latency, void/refund backlog |
| Outbox | oldest unpublished message, publish failures |
| Broker | consumer lag, redelivery, DLQ depth |
| End-to-end | time from request to CONFIRMED/CANCELLED, workflow timeout |

Logs should include orderId, sagaId, messageId, correlationId, and service name at permitted levels; do not log payment tokens or sensitive data. For metric labels, avoid using high-cardinality orderId/customerId.

### 26.1. Business-Oriented Alerts

- Pending orders exceeding age threshold.
- Payment UNKNOWN persisting too long.
- Reservations nearing expiration while the saga is still waiting.
- Increasing outbox oldest age.
- Growing compensation pending backlog.
- Payment void/refund failures.
- Spikes in inventory reservation rejections.
- Growing consumer DLQ.
- Saga duration p95/p99 exceeding SLO.

Alerting only on CPU can miss stuck workflows even when resources are idle.

## 27. SLOs and User Experience

Define SLOs by customer-facing behavior:

- Rate of order creation requests accepted validly.
- Percentage of workflows completing within the target deadline.
- p95/p99 duration from submission to terminal state.
- Percentage of payments reaching a deterministic state within allowed time.
- Inventory reservation accuracy rate.
- Number of orders in unknown states or requiring manual review.

Do not count all PENDING states as errors if the product explicitly publishes asynchronous processing; however, there must be SLOs for completion time and bounds on pending state duration. If the gateway provider suffers an outage, distinguish dependency errors from application bugs and report honest statuses to users.

## 28. Deployment and Schema Evolution

Each service can deploy independently if contracts are compatible.

### 28.1. Expand–Migrate–Contract

When adding a column:

1. **Expand:** add a compatible nullable/default column.
2. Deploy new code capable of reading both old and new schemas.
3. **Migrate:** backfill data in bounded batches.
4. Switch writes/reads to the new field.
5. Verify no consumers still use the old field.
6. **Contract:** remove the old field in a separate release.

Do not deploy a breaking database schema change before consumers still using that schema are updated.

### 28.2. Event Versioning

Consumers may need to read old event versions during a producer rollout. Define compatibility policies and test fixtures. Do not change the meaning of the totalMinor field from one currency unit to another while keeping the same name/version.

### 28.3. Rolling Out Saga Behavior

Changing saga step order or compensation requires special care because in-flight sagas may have been created by an older version. You may need to store a workflow version and ensure new handlers understand old state versions during the transition period.

## 29. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Order accesses Inventory DB | Breaks data ownership | Inventory API/command |
| Payment queries Order DB | Schema and permission coupling | Clear Payment contract |
| One transaction across three services | Long locks, coupling, hard recovery | Saga + local transactions |
| Deduct stock immediately on request without reservation | No clean hold/release mechanism | Reservation lifecycle |
| Retry payment with a new key after timeout | May double-authorize | Idempotency + reconciliation |
| Publish event after commit in two separate operations | Can lose events | Transactional outbox |
| Trust broker delivers exactly once | Duplicate side effects | Inbox/idempotent consumer |
| Network call inside DB transaction | Holds connections/locks and unrollbackable side effects | Commit locally then dispatch |
| Share JPA entities across services | Domain coupling | DTO/schema contracts |
| Return CONFIRMED before saga completes | Wrong user-facing status | Clear pending/async status |
| Release reservation when payment is UNKNOWN | Could both charge money and lose stock | Reconcile before compensating |
| No timeouts | Hanging requests and resource exhaustion | Deadlines and bounded waits |
| Saga without durable state | Restarts lose progress | Persist state/outbox |
| Old event overwrites newer state | Order reverts to old status | Version/state transition guards |
| No manual review path | Workflows hang indefinitely | Reconciliation queue/runbook |

## 30. Step-by-Step Implementation Roadmap

1. **Clarify the domain:** agree on Order, Reservation, Payment, and business states.
2. **Lock down ownership:** determine who owns each service's database and APIs.
3. **Define contracts:** requests/responses, events, error codes, and idempotency semantics.
4. **Build independent services:** domain/application/adapters, separate persistence.
5. **Finalize local transactions:** enforce invariants within each service.
6. **Add outbox/inbox:** ensure durable event emission and duplicate handling.
7. **Implement the saga:** state machine, timeouts, compensation, and reconciliation.
8. **Security:** workload identity, secrets, least privilege, and redaction.
9. **Observability:** traces, metrics, logs, dashboards, and business alerts.
10. **Test failure paths:** duplicates, timeouts, restarts, out-of-order events, gateway unknown.
11. **Canary:** deploy in waves, monitoring SLOs and backlogs.
12. **Operations:** runbooks, backup/restore, support, and manual review procedures.

You can start with a modular monolith if the team is not ready to operate three services. The key is to keep modules and data ownership clear, then split deployments when real needs arise.

## 31. Practical Exercises

### Exercise A — Map Ownership

For the three capabilities Order, Inventory, and Payment:

- List primary data and its owner.
- List the APIs/events each service publishes.
- Specify which data consumers are allowed to keep as snapshots.
- Identify where local transactions occur.
- Find any cross-service DB access paths and propose alternatives.

### Exercise B — Failure Analysis

Given the flow: Inventory has reserved; Payment gateway times out; 5 seconds later the provider returns a successful authorization result, but the initial response was lost.

Design:

- Order/Saga status during the unknown period.
- Idempotency key and Payment query operation.
- How to prevent creating a second authorization.
- When the order may be confirmed.
- If the reservation expires before reconciliation, what business handling is needed?
- Which metrics/alerts detect stuck workflows?

### Exercise C — Duplicate Event

The broker delivers PaymentAuthorized twice. The Order consumer must ensure:

- One payment attempt is not applied twice.
- Order only makes valid state transitions.
- Saga version does not regress.
- Duplicate events are acknowledged per semantics.
- Metrics/logs exist to observe duplicates.

### Exercise D — Compensation

Payment succeeded in authorizing, but the order confirmation step failed because the database was temporarily unavailable. Design:

- Local confirm retries if safe.
- When to transition to void authorization?
- How to ensure void does not invoke duplicate side effects?
- If void fails, where is the compensation status persisted?
- When to escalate to manual review?
- How does support look up the status?

### Exercise E — Contract Evolution

Inventory adds a warehouseId field to its response. Determine:

- Is the field required?
- How do old consumers handle it?
- What do provider and consumer contract tests look like?
- Is a new event version needed?
- When can old response fields be removed?

## 32. Pre-Production Checklist

### Boundaries and Ownership

- [ ] Order owns order state, item snapshots, and checkout saga.
- [ ] Inventory owns stock and reservations.
- [ ] Payment owns payment lifecycle and gateway integration.
- [ ] No service directly accesses another service's database.
- [ ] Domain entities, persistence entities, and API/event DTOs are separated.
- [ ] Every API/event has an owner, version, and compatibility policy.

### Business Correctness

- [ ] Reservations have clear TTL, commit/release/expiry rules.
- [ ] Stock updates have atomic guards and concurrency control.
- [ ] Payments have authorization/capture/void/refund states.
- [ ] Timeouts are distinguished from terminal declines/failures.
- [ ] Sagas have persistent state and valid transitions.
- [ ] Compensation is an idempotent use case with trackable outcomes.
- [ ] Manual reconciliation exists for undetermined states.

### Durability and Recovery

- [ ] Order, saga, and outbox are written in a single local transaction.
- [ ] Inventory/Payment have outboxes for emitted events.
- [ ] Consumers have inbox/deduplication or idempotent processing.
- [ ] Retries have backoff/jitter, bounds, and error classification.
- [ ] Timeouts, circuit breakers, and bounded concurrency are configured.
- [ ] Restarts/rebalances do not lose workflows.
- [ ] Duplicate and out-of-order events have been tested.

### Operations and Security

- [ ] Service-to-service authentication and authorization are configured.
- [ ] Payment tokens/secrets do not appear in logs or unnecessary databases.
- [ ] Trace/correlation IDs span HTTP and messages.
- [ ] Dashboards exist for pending sagas, reservations, payment unknown, and outbox lag.
- [ ] SLOs exist for workflow completion duration and pending states.
- [ ] Backup/restore, runbooks, on-call, and manual review processes are in place.
- [ ] Migration/schema rollouts are compatible with running consumer versions.
- [ ] Canary and rollback plans exist.

## 33. Conclusion

A clear Order–Inventory–Payment design starts with **business and data ownership**. Order orchestrates checkout and holds order state; Inventory is the source of truth for stock/reservations; Payment is the source of truth for transactions and gateway interactions. Each service keeps transactions within its own database and communicates via defined API/event contracts.

When a workflow spans multiple services, do not rely on an ACID transaction across the system. Sagas persist progress state, coordinate steps, and perform compensation when needed. Transactional outbox records events alongside business state; inbox/idempotency handles duplicate deliveries; timeouts and reconciliation handle undetermined outcomes. Spring Boot provides the foundation for implementing controllers, use cases, transactions, persistence, and HTTP adapters, while correctness resides in domain rules, state machines, and contracts.

Good design does more than allow three services to run separately. It enables each team to change and operate what it owns while the entire ordering journey maintains transparent status, recoverability, and consistent data according to business rules.