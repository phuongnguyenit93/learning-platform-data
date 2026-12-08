# Managing Business State and Session State in Microservices

## 1. Why Must These Two Kinds of State Be Distinguished?

A customer opens an e-commerce website, signs in, adds items to a cart, places an order, pays, and returns a few days later to check whether the order has been delivered. The system must remember a great deal of information, yet **not every piece of information has the same meaning, lifespan, or ownership source**.

For instance:

- **Order `ORD-1001` has been paid** is an important business fact. It must remain true even when the customer closes the browser, their login session expires, the application restarts, or an instance is replaced.
- **The customer is currently logged in on this browser** is session/authentication state. It can expire, be revoked, or change independently of the order's status.
- **The user is typing an address into a form without clicking Save** may only be temporary UI state.
- **An instance handling a request holds local variables, threads, and an in-RAM cache**. This data can be lost when the process terminates and is not automatically shared with other instances.

Mixing these states leads to bugs: orders disappearing on logout, requests hitting another replica failing to find the session, payment callbacks arriving after session expiry failing to process, or retries creating two orders and charging twice.

This lesson focuses on **service design**: classifying state, choosing the right storage, protecting consistency, operating multiple instances, and handling failure scenarios in distributed architectures.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **business state**, **session state**, **request/UI state**, and **runtime state**.
2. Choose state storage according to durability, security, validity, and ownership requirements.
3. Design multi-instance applications without relying on sessions or business data stored in a single process's RAM.
4. Model an order lifecycle using valid states and state transitions.
5. Understand idempotency, optimistic locking, transactional outbox, and eventual consistency in business state updates.
6. Compare server-side sessions, token-based authentication, and session affinity.
7. Analyze the effects of timeouts, logouts, restarts, retries, multiple devices, and multiple browser tabs.

## 2. Four Common Classes of State

There are more than just two types. When designing an API, distinguish at least these four classes.

| Type | Representative Question | Examples | Typical Source of Ownership | Lifespan |
| --- | --- | --- | --- | --- |
| **Business/domain state** | What has happened in the business, and what obligations remain? | `Order=PAID`, stock reservation held, refund pending | Bounded Context owning the business capability | Follows business lifecycle and retention/audit policies |
| **Session/authentication state** | Which session does this request belong to, and is it authenticated? | `sessionId`, login status, trusted device | Identity/Auth or session management component | Typically short-lived, with TTL or revocation mechanisms |
| **UI/request state** | What is the user typing, and where is the request in flight? | Search input, unsaved form, request context | Browser/client or request handler | Milliseconds to end of interaction, unless explicitly saved |
| **Runtime state** | What resources does this running application instance hold? | Heap, thread pool, connection pool, local cache | A specific instance | Follows the process/container lifecycle |

**Classification rule:** classify by **meaning and persistence contract**, not solely by data type or storage technology. One JSON string in Redis might be a session; another might be a business snapshot. Sharing a storage engine does not give two objects the same responsibility.

Sometimes an entity changes class by design. For example, a shopping cart may start as temporary browser data; once the business commits to preserving carts across devices and sending reminders, the cart becomes a business capability with a defined owner and storage policy.

## 3. Business State: Data Expressing Facts and Obligations

**Business state** describes the current condition of an object or process according to domain rules. It dictates which subsequent behaviors are permitted.

Example for `Order`:

~~~text
PENDING → STOCK_RESERVED → PAID → FULFILLING → DELIVERED
   |             |           |
   v             v           v
REJECTED       CANCELLED   COMPENSATING
~~~

This diagram is illustrative and does not mean every system must use these exact enums. A system might support returns, partial payments, split deliveries, or cancellation after packing. Those scenarios require corresponding states and invariants.

### 3.1. State Comes with Business Invariants

Suppose `Order` has these fields:

~~~json
{
  "orderId": "ORD-1001",
  "customerId": "CUS-17",
  "status": "PAID",
  "totalAmount": 500000,
  "currency": "VND",
  "paymentId": "PAY-9001",
  "version": 4
}
~~~

Sample invariants:

- An order without valid payment confirmation must not arbitrarily transition to `PAID`.
- A delivery callback must not move an order backward from `DELIVERED` to `FULFILLING`.
- Cancellation may face restrictions once goods have been handed to the carrier.
- Two payment requests for the same obligation must not produce two unintended charges.
- A locked-in order price must not change retroactively just because the product catalog price changes later.

Invariants must be enforced by the **owner of the business model**, regardless of the customer's login or UI state when a callback arrives.

### 3.2. State and History Are Not the Same

`status=PAID` reports the **current condition**. To explain why and when it became `PAID`, the system may need change history:

~~~text
10:00:00 OrderPlaced(orderId=ORD-1001)
10:00:01 StockReserved(reservationId=RES-7)
10:00:03 PaymentSucceeded(paymentId=PAY-9001)
10:00:04 OrderStatusChanged(PENDING/RESERVED -> PAID)
~~~

History can be stored as audit records, domain events, or an event log as needed. **Do not assume** that using events implies Event Sourcing. With current-state storage, a database storing the entity plus a separate audit table can satisfy traceability needs. Event Sourcing is a deeper architectural choice where the event stream itself serves as the source from which state is reconstructed.

### 3.3. The Source of Truth Belongs to the Bounded Context

In a service-oriented system:

- Ordering owns order status and order transition conditions.
- Inventory owns stock levels and reservations.
- Payments owns payment attempts, charges, refunds, and reconciliation.
- Shipping owns shipments and transit status.
- Identity owns accounts, authentication policies, and login sessions if server-side sessions are used.

Ordering can store **`paymentStatus`** as a summary received from Payments, yet that cannot replace the authoritative financial record in Payments. If a payment succeeded while the event is delayed, Ordering may temporarily show `PENDING`. This is a cross-context consistency problem to be designed explicitly—never solved by uncontrolled sharing of database tables.

## 4. Session State: Information About Interaction and Authentication

**Session state** records the context of a series of interactions with a user or client. On traditional websites, sessions are commonly used to correlate requests from the same browser and track authentication progress.

A session may hold:

- A hard-to-guess, securely issued session identifier.
- A reference to the authenticated `userId`/principal.
- Creation time, last access time, expiration, and current authentication level.
- Data needed for short-lived multi-step flows (if unsuitable for storing in a business service).
- Security metadata such as re-authentication timestamps or device policies.

The session **should not be the sole store** for facts like “order is paid,” “which products the customer owns,” or “approved balance.” These facts must persist independently of whether a login session remains valid.

### 4.1. A Session Differs from a User Account

One account can maintain **multiple sessions** across phones, laptops, and browsers. Logging out on one device may end only that session; “log out all devices” requires broader revocation policies.

~~~text
Customer CUS-17
  ├── Session S-01: Chrome laptop, active
  ├── Session S-02: mobile phone, active
  └── Session S-03: old browser, expired
~~~

All three sessions can access the same Order `ORD-1001` **if** the user is authenticated and authorized. The order does not belong to Session `S-01`; it belongs to the identity and business relationship of Customer `CUS-17`.

### 4.2. A Session Differs from a Cookie

A **cookie** is a browser storage/transport mechanism. A cookie usually holds only a **session identifier** or an appropriate credential/token. The **session record** itself may be stored server-side or in signed/encrypted form depending on design.

Cookies can expire or be cleared; doing so does not delete business data. A session can also be maintained without cookies—for instance, a client calling APIs with a bearer token. Even with tokens, security and access-revocation requirements must still be designed.

### 4.3. Do Not Turn the Session into a “Mini Database”

A frequent mistake is stuffing the entire shopping cart, in-progress orders, addresses, locked prices, and payment results into the session. When the session expires, business data is lost or external callbacks cannot finish the flow.

Ask: **If the customer logs out right now, must this data still exist?** If yes, the data likely belongs in durable business state storage or a draft store with an explicit policy.

## 5. Illustrative Flow: Customer Logs In, Places Order, and Returns Later

Suppose there are three Order Service instances and a shared session management system.

~~~mermaid
flowchart TB
    B[Customer browser] --> G[Gateway / Load Balancer]
    G --> I[Identity / Auth]
    G --> A[Order instance A]
    G --> C[Order instance B]
    G --> D[Order instance C]
    I --> SS[(Session Store / Identity State)]
    A --> DB[(Order Database)]
    C --> DB
    D --> DB
    A --> P[Payment Service]
    C --> P
    D --> P
~~~

The diagram is conceptual; requests need not pass through every branch. The Session Store sits outside the Order instances; the Order Database stores Ordering's business state within its service boundary.

A journey might unfold as follows:

1. Customer signs in. Identity authenticates and creates/records session `S-01` or issues an access token per design.
2. Browser calls `POST /orders`. Gateway verifies credentials; Order instance A processes and creates `ORD-1001` in Order Database.
3. Customer calls `GET /orders/ORD-1001`. This request routes to Order instance C. C reads the same business data source and returns the exact order.
4. Customer closes the browser; session `S-01` expires after some time.
5. Payment Service receives a payment webhook, verifies the transaction, and advances the business workflow **without needing the customer's login session to still be alive**.
6. Next day, the customer signs in via session `S-02` and is authorized to read `ORD-1001` based on `customerId` and authorization rules.
7. If Order instance A restarts, committed business data remains available via other instances and durable storage.

No step requires “session `S-01` must hold Order `ORD-1001`.” Sessions and Orders follow **two distinct lifecycles**.

## 6. Stateless Applications Do Not Mean “No State Stored”

Microservices guidance often advises **stateless application instances**. The real meaning is that a request should be handled without requiring a client to return to the **exact same instance** to read important state.

Distinguish:

- **Stateless instance:** holds no long-lived state solely in one process's RAM that future requests rely on; data needing to span instances lives in an appropriate backend store.
- **Stateful domain:** orders, payments, shipments, and reservations still require durable persistence.
- **Stateful session service:** can store sessions in Redis or a database and look them up by `sessionId` from any authorized instance.
- **Token-based authentication:** servers can verify tokens without reading a session record on every request, yet still must design storage and revocation for access rights, refresh tokens, account status, and related policies.

An Order Service with three instances A/B/C sharing an Order Database is an example of **stateless processing instances** while **the service still holds business state**.

### Anti-Pattern When Scaling Out

~~~java
// Do not use an in-JVM Map as the business data source across replicas.
private static final Map<String, Order> orders = new ConcurrentHashMap<>();

public Order create(Order order) {
    orders.put(order.id(), order);
    return order;
}
~~~

If the first request hits A and the second hits B, B has its own `Map` and may return `404`. `ConcurrentHashMap` only coordinates concurrent access **within the same JVM**.

Likewise, storing sessions in a static `Map` inside Order Service causes users to appear “randomly logged in and out” as the load balancer shifts requests across instances.

### Properly Scoped Responsibility Model

~~~text
HTTP request + credential
        |
        v
  [Any instance]
        |
        +--> verify identity / session / token per policy
        |
        +--> read/write business state via domain repository
        |
        +--> return data according to access rights
~~~

A local cache can still help if **the data is reconstructible** and has proper invalidation/TTL strategies. Never confuse a cache with the source of truth.

## 7. Choosing Where to Store Business State

The key questions are: how long must data live, who owns it, are transactions/constraints needed, are queries/audits needed, and who arbitrates concurrent writes?

### 7.1. Service's Transactional Database

Business objects needing local consistency generally reside in the database owned by that context: Order, Payment, Stock Reservation. The database may be relational or NoSQL depending on query patterns and invariants; what matters is **operations protecting integrity correctly**.

Example `Order` record:

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(64) PRIMARY KEY,
    customer_id VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    total_amount BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
~~~

This schema is illustrative. Real systems may add line items, status tables, unique constraints, relations, audits, and monetary handling policies.

### 7.2. Rules and Local Transactions

Example transitioning from `PENDING` to `ACCEPTED` only when the current state is valid:

~~~sql
UPDATE orders
SET status = 'ACCEPTED',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE order_id = 'ORD-1001'
  AND status = 'PENDING'
  AND version = 3;
~~~

If **0 rows** are affected, either state/version changed or the order does not exist. The handler must re-read and return an appropriate result rather than assuming “database error.” Conditional updates or optimistic locking protect invariants when two instances act concurrently.

A Java/Spring-layer pattern illustrating the idea:

~~~java
@Entity
class OrderEntity {
    @Id
    String id;

    @Version
    long version;

    @Enumerated(EnumType.STRING)
    OrderStatus status;

    // other domain fields...
}

@Service
class OrderApplicationService {
    private final OrderRepository orders;

    OrderApplicationService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void accept(String orderId) {
        OrderEntity order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        if (order.status != OrderStatus.PENDING) {
            throw new InvalidOrderTransitionException(order.status);
        }

        order.status = OrderStatus.ACCEPTED;
        // JPA checks @Version at flush/update time.
    }
}
~~~

Classes, enums, and repositories outside the snippet must be defined in the application; this illustrates where conditions are enforced, not a complete project. On optimistic lock conflicts, the application layer must decide whether to return HTTP `409`, re-read, or perform bounded retries if the operation is safe.

### 7.3. Redis/Cache Is Not Automatically a Durable Database

Redis can serve caches, rate-limit state, sessions, or business data in carefully chosen designs with persistence and HA. Even so, **TTL, eviction, replication, durability, and backup policies** must match the cost of data loss. Never put legally binding payment records into a cache key with a short TTL purely for fast reads.

### 7.4. Event Log / Event Sourcing

Some contexts may treat **event history** as the source of truth and rebuild current state from events. This helps when complex state-mutation traceability is needed, yet incurs costs in event versioning, migration, replay, snapshots, side-effect control, and projections. Never adopt it merely because the system already runs Kafka or RabbitMQ.

## 8. Designing the Business State Lifecycle as a State Machine

A strong domain model does more than store an enum; it defines **transition preconditions**, who may trigger them, and how duplicate or late events are handled.

Illustrative order transition table:

| Current State | Signal / Command | Condition | Next State |
| --- | --- | --- | --- |
| `PENDING` | `StockReserved` | Valid reservation for the order | `STOCK_RESERVED` |
| `PENDING` | `StockRejected` | Insufficient stock | `REJECTED` |
| `STOCK_RESERVED` | `PaymentSucceeded` | Matching `paymentId` and amount | `PAID` |
| `STOCK_RESERVED` | `PaymentFailed` | Final decline, must release reservation | `COMPENSATING` |
| `PAID` | `ShipmentCreated` | Valid shipment | `FULFILLING` |
| `FULFILLING` | `ShipmentDelivered` | Valid delivery proof | `DELIVERED` |
| `PAID` | `ShippingFailed` | Policy requires refund/cancel | `COMPENSATING` |
| `COMPENSATING` | `RefundSucceeded` + `StockReleased` | Compensation obligations complete | `CANCELLED` |

**An event is not automatically valid in every state.** If `ShipmentCreated` arrives after `ShipmentDelivered` due to reordered delivery, never move the order backward to `FULFILLING`. If `PaymentSucceeded` arrives after a client timeout, reconcile against the corresponding payment attempt before deciding the next step.

Key properties:

- **Safety:** never permit transitions that violate invariants.
- **Liveness:** processes do not get stuck forever in transient states given timeouts, retries, and exception handling.
- **Idempotency:** receiving the same command/event again creates no unwanted extra effects.
- **Auditability:** tracks who or which signal caused a change and what evidence confirmed it.

A state machine can be implemented with domain method guards, command handlers, and transactions; a dedicated state-machine framework is not mandatory.

## 9. Transactions and Consistency Across Multiple Microservices

Ordering, Inventory, Payments, and Shipping maintain separate databases. A transaction in the Order Database **does not automatically commit or roll back** changes in Payment Service or external payment providers.

### 9.1. Local Transactions

Inside one service, updating the `Order` entity and writing an Outbox event can belong to **one local transaction**.

~~~text
Order DB transaction:
    UPDATE order status
    INSERT outbox event OrderStatusChanged
COMMIT

Outbox publisher:
    read unpublished events
    send to broker
    record checkpoint / mark published
~~~

If the process crashes after commit but before sending the message, the publisher can resend from the outbox. If it publishes and crashes before marking it sent, the message may be sent twice. Consumers therefore need idempotency; do not rely on “system-wide exactly once.”

### 9.2. Sagas for Multi-Step Workflows

A checkout workflow may require:

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Ordering / Saga
    participant I as Inventory
    participant P as Payments
    participant S as Shipping

    O->>I: ReserveStock
    I-->>O: StockReserved
    O->>P: ChargePayment
    P-->>O: PaymentSucceeded
    O->>S: CreateShipment
    S-->>O: ShipmentCreated
~~~

If Payments fails after Inventory reserved stock, the Saga requests `ReleaseStock`. If Payments already confirmed a charge yet Shipping cannot create a shipment and policy demands cancellation, the Saga requests `RefundPayment` and tracks compensation confirmation.

**Important:** a Saga is a stateful business workflow; never store Saga progress solely in a customer's session. The customer may log out, the app may restart, or webhooks may arrive late; the Saga must continue safely.

### 9.3. Eventual Consistency

An order might show `PENDING` briefly even after Payment Service has confirmed payment. This is a transient state while contexts exchange asynchronous messages. Specify acceptable lag and reconciliation mechanisms:

- Payment is the source of truth for financial transactions.
- Ordering keeps a projection/summary state for users.
- Events carry `eventId`, `correlationId`, `orderId`, and appropriate version/sequence numbers.
- Consumers handle duplicates and avoid backward state regressions.
- Monitoring alerts when a step remains pending too long.
- Reconciliation verifies the authoritative source before concluding failure or recharging.

Avoid returning “Failed” merely because the UI timed out waiting. With external transactions, **timeout = unknown outcome** until verified.

## 10. Idempotency Is a Core Requirement for Business State

When a request loses its response, clients or gateways may retry, and the retry may reach a different instance. Checking only local RAM variables can let both requests create two orders or two charges.

Example client order creation:

~~~http
POST /orders HTTP/1.1
Idempotency-Key: checkout-7f21
Content-Type: application/json

{
  "items": [
    { "sku": "BOOK-01", "quantity": 2 }
  ],
  "shippingAddressId": "ADDR-08"
}
~~~

A sound idempotency design:

1. Define the **scope** of the key (e.g., `userId + operation + idempotencyKey`).
2. Bind the key to a **payload fingerprint** and processing status.
3. Use a unique constraint/transaction so two instances cannot execute two operations for one key.
4. On retry with the same key and payload, return the stored result or in-progress status of the **same operation**.
5. On the same key with a different payload, return an appropriate conflict rather than silently reusing an unrelated result.
6. Define retention periods, expired-key handling, and status lookup by `orderId`.
7. For payments, also ensure idempotency and reconciliation at the payment gateway, since an HTTP timeout does not prove no charge occurred.

Idempotency is **business-operation state**. Never store it in a local session attribute on instance A, because a retry may reach instance B or happen after session expiration.

### Race Condition Illustration

~~~text
A receives POST /orders with key K
B receives retry POST /orders with key K

Wrong:
A: SELECT finds no K
B: SELECT finds no K
A: INSERT Order-1
B: INSERT Order-2

Conceptually right:
unique constraint (scope, key)
+ transaction / atomic reservation
+ rule returning the outcome of operation K
~~~

There is not only one SQL technique; equivalent atomic mechanisms work as well. The decisive point is that **the anti-duplication invariant is enforced on shared storage**, not merely in the current thread.

## 11. Managing Sessions Across Multiple Instances

A system running three API instances A/B/C cannot assume a second request returns to A. Sessions must be designed to work across routing.

### 11.1. Sessions in Each Instance's RAM

~~~text
Browser --cookie S-01--> Load Balancer
                         ├── Instance A: knows S-01
                         ├── Instance B: does not know S-01
                         └── Instance C: does not know S-01
~~~

This causes “flaky” logins as clients bounce across backends. If using server-side sessions, all authorized instances must be able to look up the same session and agree on expiration and revocation state.

### 11.2. Shared Session Store

~~~mermaid
flowchart TB
    U[Browser / mobile client] --> G[Gateway]
    G --> A[App instance A]
    G --> B[App instance B]
    G --> C[App instance C]
    A --> R[(Shared Session Store)]
    B --> R
    C --> R
    A --> D[(Business DB)]
    B --> D
    C --> D
~~~

The client sends a session identifier; the instance verifies and loads the session from the **shared store**. A subsequent request hitting B still recognizes the same authenticated user.

The shared session store can use Redis or a database with proper TTL, availability, and security settings. Session data should hold only essential fields, never bloating with business entities.

**Questions to settle up front:**

- When a session expires, does the request get `401` or redirect to login?
- Does sliding expiration refresh when the client is active?
- Which sessions does logout revoke, and within what timeframe?
- Can sessions be lost on Redis failover/eviction?
- Which fields are serialized, and how are session schema changes handled during rolling deployments?
- Are there concurrent-session limits or anomalous-device checks?

### 11.3. Sticky Sessions / Session Affinity

A load balancer can try to pin a client to the same instance. This can sometimes reduce session-store lookups or support legacy apps, yet **it cannot be the sole mechanism ensuring data correctness**:

- An instance can crash or be scaled in.
- Routing can change after deploys, lost affinity cookies, or network changes.
- Hot instances and idle instances can become imbalanced.
- Callbacks from payment providers do not carry browser sessions.

Use affinity only for concrete reasons, while clearly defining failover behavior. Never treat sticky sessions as an excuse to hold orders or payments solely in RAM.

## 12. Server-Side Sessions vs. Token-Based Authentication

Both models have trade-offs, and both can fit multi-microservice architectures.

| Criterion | Server-Side Session | Token-Based Access (e.g., Signed JWT) |
| --- | --- | --- |
| What does the client hold? | Usually a cookie containing a session ID | Access token, sent via `Authorization` or cookie per design |
| How does the server resolve auth state? | Looks up session record or cache | Verifies signature/claims and additional checks |
| Immediate revocation | Can delete/invalidate session in shared store | Self-contained tokens usually need short lifetimes or revocation/introspection |
| Scaling across instances | Requires consistent shared session store/validation | Instances share key/issuer/audience verification policies |
| Session store outage | May cause authenticated requests to fail | Still-valid access tokens may verify if no store call is needed |
| Sensitive data on client | Only an unpredictable identifier | Token may contain readable claims if plain signed JWT |
| Security concerns | Cookie flags, CSRF, fixation, TTL | Signature, audience, issuer, expiry, rotation, storage/XSS/CSRF per transport |

**Do not equate JWT with “more secure” or “100% stateless.”** A signed JWT is usually **not encrypted**: its payload can be read by anyone holding the token. Avoid placing unnecessary sensitive data in claims. Always validate allowed algorithms, signature, issuer, audience, expiry, not-before, and key rotation policies. If immediate logout enforcement is required, define an appropriate real-time revocation or authorization mechanism.

### 12.1. Session Cookies: Critical Settings

Illustrative header:

~~~http
Set-Cookie: SESSION=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- **`Secure`:** the cookie is sent only over secure connections per browser rules.
- **`HttpOnly`:** client scripts cannot read this cookie directly, reducing exposure to certain XSS attacks (though not replacing XSS prevention).
- **`SameSite`:** restricts certain cross-site cookie transmissions; pick `Lax`/`Strict`/`None` to match login and integration flows. `SameSite=None` generally requires `Secure`.
- **`Path`/`Domain`/`Expires`/`Max-Age`:** restrict scope and lifetime strictly as needed.

If your application uses cookies automatically sent on state-changing requests, analyze **CSRF** and apply appropriate protections; `SameSite` alone is not a universal solution in every scenario.

### 12.2. Tokens: Access Tokens vs. Refresh Tokens

Access tokens typically have relatively short lifetimes and are used to call APIs. Refresh tokens obtain new access tokens under policy and generally must be stored, rotated, and revoked securely. Client-side logout does not automatically invalidate self-contained access tokens immediately.

For systems requiring “log out all devices immediately” or “lock account immediately,” define enforcement at the API: server-side session/token checks, policy-based denylists, credential versions, or introspection. Each choice trades off latency, availability, and freshness.

### 12.3. Session Authentication Differs from Business Authorization

**Authentication** answers “who is sending this request?” **Authorization** answers “what is this caller allowed to do with this resource?”

A validly signed-in user is not automatically allowed to view `ORD-1001`. Order Service must enforce access by owner/tenant/role/business policy—such as matching the order's `customerId` or properly granted support-agent permissions. Never accept a client-supplied `customerId` as proof of permission.

## 13. Spring Boot: Example Responsibility Layout

In Java/Spring Boot applications, layering often follows:

~~~text
Security filter / authentication adapter
    -> verifies credential or session
    -> produces authenticated principal
    -> Controller receives request
    -> Application Service checks business authorization
    -> Domain Model enforces invariants
    -> Repository persists business state
~~~

For apps using server-side sessions, tools like **Spring Session** can replace the local `HttpSession` store with a shared backend when properly configured. For bearer-token APIs, Spring Security Resource Server can verify tokens per policy. These are two distinct deployment patterns; avoid enabling both simultaneously without explicitly specifying which routes use which.

### 13.1. Do Not Bring `HttpSession` into the Domain

Bad example:

~~~java
@PostMapping("/orders")
public Order create(HttpSession session) {
    Cart cart = (Cart) session.getAttribute("cart");
    Order order = new Order(cart);
    session.setAttribute("lastOrder", order);
    return order; // No durable business state storage.
}
~~~

If the order lives only in the session, payment callbacks or another session cannot access it. An HTTP session is a transport/authentication mechanism, not an aggregate repository.

### 13.2. API Layer Establishes Identity, Domain Handles Business Logic

Simple pattern:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderApplicationService orders;

    OrderController(OrderApplicationService orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
        @AuthenticationPrincipal AuthenticatedUser user,
        @RequestHeader("Idempotency-Key") String key,
        @RequestBody CreateOrderRequest request
    ) {
        OrderResponse result = orders.create(user.userId(), key, request);
        return ResponseEntity.status(201).body(result);
    }

    @GetMapping("/{orderId}")
    OrderResponse get(
        @AuthenticationPrincipal AuthenticatedUser user,
        @PathVariable String orderId
    ) {
        return orders.getAuthorized(user.userId(), orderId);
    }
}
~~~

**`AuthenticatedUser`, `OrderApplicationService`, `OrderResponse`, and `CreateOrderRequest`** are illustrative types that must be defined. Production systems must also add validation, standard error handling, tenant permissions, async states, and appropriate status codes.

Separation points:

1. Security adapter establishes the principal from a valid session or token.
2. Application Service receives the verified `userId` and verifies access to the `Order`.
3. Domain Service/Aggregate decides business state transitions.
4. Repository reads/writes durable data and protects transactions.
5. Subsequent requests can be processed on any other instance without changing business outcomes.

### 13.3. Pseudo-Configuration Example for Shared Sessions

~~~text
Applications A/B/C:
  - identical session cookie name and security policy
  - identical authorized session store namespace
  - identical serialization of required session data
  - compatible versions of security/session formats

Session store:
  - policy-aligned TTL
  - authentication and network protection configured
  - appropriate capacity, eviction, and HA
  - monitoring and alerting

Business DB:
  - Order aggregate and dedicated transactions
  - version/unique constraints
  - audit and outbox as needed
~~~

Never copy a demo config file and assume your sessions are production-ready for HA/security; what matters is that the **operational constraints** above are satisfied by your stack.

## 14. Multi-Step Workflows: Where Should State Live?

A checkout flow spans address selection, delivery method, price confirmation, and payment. Several data types exist:

| Data | Appropriate Storage by Scenario | Rationale |
| --- | --- | --- |
| Unsaved form inputs | Browser/component state | Acceptable to lose on reload if purely temporary |
| Checkout draft recoverable after login | Draft repository or cart context | Must survive across sessions with business versioning/TTL |
| Customer's saved addresses | Customer Profile | User information with its own lifecycle |
| Time-limited price quote | Pricing Quote context | Has validity terms and an authoritative issuer |
| Price locked at order placement | Order aggregate/snapshot | Needs auditing and must stay fixed if prices change |
| Idempotency key for order creation | Shared operation storage | Must block duplicate retries across instances |
| Created Order | Order Database | Business source of truth |
| Payment attempt | Payment Database | Financial obligation and reconciliation |
| Current login status | Auth/session mechanism | Can expire or be revoked independently of orders |
| Loading spinner | UI state | Not server-side order state |

Do not treat everything with an expiration as session state. A **quote** or **reservation** with a TTL is still a business object because it requires expiration rules, auditing, and affects domain decisions. Conversely, a runtime feature flag may live for a long time without being part of an Order's business state.

### Example: Customer Abandons Checkout

If the business wants to send an abandoned-cart email after 24 hours, it needs a cart/draft model explicitly persisted and governed by data policies. You cannot rely on an `HttpSession` surviving 24 hours and assume every browser hits the same instance.

Also consider privacy, notification consent, and retention limits; never turn session data into an unregulated marketing list.

## 15. When Session State Expires Mid-Flow

Suppose a customer clicks Pay, closes the browser immediately, and a successful callback arrives 30 seconds later.

~~~mermaid
sequenceDiagram
    autonumber
    actor C as Customer
    participant O as Ordering
    participant P as Payments
    participant X as Payment Provider

    C->>O: POST /orders with valid session
    O->>O: Persist Order=PAYMENT_PENDING
    O->>P: Request payment with orderId
    P->>X: Create payment attempt
    C--xO: Browser closes; session expires
    X-->>P: Payment success webhook
    P->>P: Verify + persist PaymentSucceeded
    P-->>O: PaymentSucceeded(orderId, paymentId)
    O->>O: Transition Order to PAID
    Note over O,P: No active browser session needed
~~~

When the callback arrives:

- Payment Service verifies the webhook source via signature or appropriate authentication.
- Payment looks up records by provider reference and stored `paymentId`/`orderId`.
- Ordering handles the event based on business state and domain rules.
- Server-to-server event processing neither needs nor should rely on a customer session cookie.
- If the customer returns later, they authenticate anew before viewing the order.

A payment callback is not a “user-authorized request via cookie.” It uses a different **inter-system trust model** requiring dedicated integration identity and authorization.

## 16. Failure Modes When Confusing Business State and Session State

### 16.1. Logout Loses Orders

**Symptom:** User logs out, logs back in, and cannot see a recently created order.

**Possible cause:** Order was stored only in the session, or orders are queried by `sessionId` instead of owner/tenant identity.

**Proper design:** Persist orders durably linked to `customerId`; use sessions only for authentication and resolving the principal. After re-login, read orders after authorization checks.

### 16.2. Requests Hitting Another Instance Lose Login State

**Symptom:** User logs in on A, next request goes to B, and B returns `401`.

**Cause:** B lacks the session record; the cookie points to an ID stored locally in A.

**Proper design:** shared session store, or a token model verifiable by all instances with an explicit revocation policy.

### 16.3. Process Restart Loses Payment State

**Symptom:** Restarting Payment Service loses track of pending payment attempts.

**Cause:** keeping attempt state only in RAM or a non-durable queue.

**Proper design:** persist attempts, correlations, and references in a durable data store; handle webhooks idempotently; run reconciliation.

### 16.4. Two Browser Tabs Cancel and Edit the Same Order

**Symptom:** Tab A cancels, Tab B clicks confirm shipping and overwrites state, “resurrecting” the order.

**Cause:** updates lack state/version checks.

**Proper design:** domain transitions + optimistic locking or atomic conditional updates. On conflict, return `409`/fresh state so the client decides next steps.

### 16.5. Session Store Outage

**Symptom:** All authenticated APIs return `401`/`503` even though Order Database is healthy.

**Cause:** the session store is a shared dependency; multiple app instances do not remove SPOFs if the shared store or its network fails.

**Proper design:** HA, connection protection, alerts, bounded retries, and fail-closed security behavior. Never open unauthorized order access just because the session store cannot be read.

### 16.6. Issued JWT Remains Valid After Logout

**Symptom:** Client logged out, yet an un-expired old token still succeeds against APIs.

**Cause:** verifying self-contained JWTs without a matching revocation mechanism.

**Proper design:** short-lived access tokens, refresh token rotation/revocation, and risk-appropriate enforcement. Clearly define how quickly single-device logout, global logout, and account locks must take effect.

### 16.7. Stale Cache Produces Wrong Decisions

**Symptom:** Order instance A accepts cancellation based on a stale cache while Order instance B already moved the order to `FULFILLING`.

**Cause:** using a cache as the final authority for an invariant.

**Proper design:** perform conditional updates against the authoritative data source or use appropriate consistency for business decisions; treat caches strictly as read layers with explicit invalidation and staleness tolerances.

## 17. Security and Privacy for Sessions

Sessions and tokens are **credentials**. If leaked, an attacker can act as the user within granted scopes. Apply security controls matched to real threats.

### 17.1. Session Identifiers

- Generate with cryptographically strong randomness and sufficient unpredictability.
- Never use `userId`, email, `orderId`, or sequential strings as session identifiers.
- Rotate/regenerate session IDs upon major authentication changes such as login to prevent session fixation.
- Enforce appropriate TTLs and idle/absolute timeout policies.
- Invalidate sessions on logout or re-authentication per policy.
- Restrict session store access to authorized networks and credentials.

### 17.2. Cookies and Browsers

- Enable `Secure`, `HttpOnly`, appropriate `SameSite`, and HTTPS.
- Protect against CSRF when cookies are sent automatically; use CSRF tokens or framework-equivalent protections.
- Defend against XSS and never place sensitive tokens in URLs, logs, or client-side telemetry.
- For cross-origin apps, understand CORS and cookie credentials; CORS does not replace authorization.

### 17.3. Tokens and Service-to-Service Identity

- Verify signatures, allowed algorithms, issuer, audience, expiry, and key rotation.
- Never trust claims merely because a client sends a well-formed JWT.
- Transmit tokens over HTTPS, minimize scopes and lifetimes, and use secret management.
- Separate service-to-service identities from browser session identities; webhooks and message consumers require their own authentication mechanisms.
- Never include card numbers, passwords, refresh tokens, or sensitive personal data in business events.

### 17.4. Re-Check Authorization at the Domain Boundary

For example, `GET /orders/ORD-1001` must verify the user is allowed to view that order. An active authenticated Session `S-02` is not proof of ownership if `order.customerId` belongs to someone else. Staff may have tenant/role access; that is a separate policy that must be explicitly enforced.

## 18. Consistency When Multiple Instances Update Business State

With concurrent instances, a **shared data source** alone only solves data visibility. Correctness also requires concurrency control.

### 18.1. Lost Updates

Suppose an Order is `version=3`, status `PENDING`. A and B read concurrently:

~~~text
A reads Order v3 PENDING
B reads Order v3 PENDING
A accepts order -> writes v4 ACCEPTED
B cancels order -> overwrites v4 CANCELLED based on stale read
~~~

If both updates are unconditional, one committed decision can be silently overwritten. Use `@Version`/optimistic locking or conditional updates so one writer detects the conflict and acts on the fresh state.

### 18.2. Double Spending or Overselling

Two concurrent requests try to reserve the last unit in stock. Both instances reading `available=1` is insufficient; Inventory must perform an **atomic** reservation, such as a conditional update `available >= quantity` paired with reservation record constraints.

Never use Java `synchronized` in Order instance A to protect stock managed in Inventory instance B. JVM locks do not span instances.

### 18.3. Duplicate and Out-of-Order Events

A consumer may receive `PaymentSucceeded` twice or receive `ShipmentCreated` after `ShipmentDelivered`. You need:

- `eventId` / idempotency keys to prevent duplicate effects;
- current-state checks and valid transition guards;
- version/sequence numbers when per-aggregate ordering matters;
- policies for unknown or inapplicable events, with auditing;
- retry and exception-queue mechanisms rather than silently dropping important errors.

**Broker arrival order** is not always the global causal order of business events. Do not rely on arbitrary machine timestamps to establish all causality.

### 18.4. Aggregated State from Multiple Sources

Suppose a UI displays:

~~~json
{
  "orderId": "ORD-1001",
  "orderStatus": "FULFILLING",
  "paymentStatus": "SUCCEEDED",
  "shipmentStatus": "IN_TRANSIT",
  "lastSyncedAt": "2026-11-11T10:00:00Z"
}
~~~

This may be a read model/projection. `paymentStatus` originates from Payments, `shipmentStatus` from Shipping. If an event arrives late, the projection may lag briefly. API documentation should clarify data freshness and out-of-sync behavior.

## 19. Observability: Tracking State at the Right Level

When investigating issues, separate “where is the order in its lifecycle?” from “is the browser session still valid?” and “which instance failed?”

| Layer | What to Observe | Situations to Detect |
| --- | --- | --- |
| Business | `orderId`, `status`, `version`, Saga step, payment reference | Orders stuck in `PENDING`/`COMPENSATING` |
| Session/Auth | session creations/revocations, active sessions, auth failures | Mass login failures, session store outages |
| Request | `requestId`, `traceId`, masked authenticated principal | Where requests return `401`/`409`/`500` |
| Instance | `instanceId`, CPU, memory, readiness, restarts, connection pools | Failures isolated to one replica |
| Integration | broker lag, dead-letter queue, webhook age, retry counts | Delayed events, unfinished reconciliation |
| Storage | DB latency, locks, conflicts, Redis eviction/TTL | Lost sessions, race conditions, data contention |

An example log sequence:

~~~text
service=gateway requestId=req-1 userRef=U-17 auth=success instance=g1
service=order requestId=req-1 orderId=ORD-1001 state=PENDING instance=order-a
service=payments correlationId=checkout-7f21 paymentId=PAY-9001 result=SUCCEEDED
service=order correlationId=checkout-7f21 orderId=ORD-1001 state=PAID instance=order-c
~~~

Never log raw session IDs, JWTs, authorization headers, passwords, or sensitive payment details. A **suitably hashed/anonymized session reference** may aid support while complying with data privacy policies.

Useful alerts:

- Count of `PAYMENT_PENDING` orders exceeding time thresholds.
- Requested refunds remaining unconfirmed for too long.
- Spikes in optimistic lock conflict rates.
- Spikes in `401` responses coinciding with session store errors.
- A single instance showing high latency or repeated restarts.
- Increasing broker consumer lag delaying projection updates.

## 20. Choosing a Design Based on Requirements

No single state-storage pattern fits every case. Decide from actual requirements.

### Scenario A — Traditional E-Commerce Website with Login

Browser apps using cookies and server-side sessions. When scaling to multiple replicas, use a shared session store, secure session IDs, TTLs, and CSRF protection. Orders remain in the Order Database. Logout affects only the session, not the order.

### Scenario B — Mobile App Calling APIs via Tokens

Clients send access tokens; each API instance verifies tokens against shared trust configuration. Refresh tokens have their own lifecycle; revocation/account-lock needs are met with server-side checks when required. Orders and payments stay in durable storage.

### Scenario C — Payment Service Without Browser Sessions

Providers send webhooks after the customer closes the browser. Payment Service verifies signatures, looks up attempts in its database, updates results idempotently, and emits events. User sessions never determine payment outcomes.

### Scenario D — Cross-Device Shopping Cart

Because the business commits to persisting carts, the cart belongs to a Cart/Ordering context or appropriate persistent store per policy. Logging in on another device retrieves the cart after authentication. Never store the entire cart solely in a single browser's `HttpSession`.

### Scenario E — Background Order Processing Job

A worker consumes `OrderPlaced` events and reserves stock. Job state and idempotency reside in durable storage/queues by design; no cookies or user sessions exist. If the worker restarts, it can reprocess safely.

## 21. Pre-Implementation Design Checklist

For each piece of state, ask:

1. **Meaning:** does this state describe a business fact, an auth session, a request action, or a process resource?
2. **Owner:** which service/context has authority to create and mutate it?
3. **Durability:** if a process restarts, the user logs out, or nodes shift in the cluster, must the data survive?
4. **Consistency:** are there invariants that must be protected via transactions, unique constraints, or versioning?
5. **Lifespan:** when does it expire, and who cleans it up?
6. **Recovery:** on timeouts or lost responses, how is it verified or retried?
7. **Security:** is it a credential or sensitive data? Who may read or modify it?
8. **Scaling:** will requests hitting any instance yield valid outcomes?
9. **Observability:** can we inspect current state, history, failures, and recovery actions?
10. **Change:** when schemas or auth policies change, are old and new instances compatible during rollout?

A good decision record states explicitly:

~~~text
State name: Order.paymentStatus
Type: business state projection
Owner: Ordering (authoritative transaction record lives in Payments)
Storage: Order Database
Lifetime: per order lifecycle and retention policy
Update: PaymentSucceeded/PaymentFailed via idempotent consumer
Consistency: eventual across services; atomic within Ordering
Concurrency: version + transition rules
Recovery: reconcile with Payments if PENDING past threshold
Security: viewable only by authorized user/actor
Session dependency: none
~~~

## 22. Practice Scenarios: One Order and Two Sessions

### Scenario 1 — Closing the Browser Mid-Payment

A customer with session `S-A` creates `ORD-1001`. The browser closes; `S-A` expires. The provider reports `PaymentSucceeded`. Identify which data must survive, which components update the order, and how the customer views the order the next day.

**Hint:** Payment attempt, `orderId`, and business results must persist durably; webhooks use service-to-service identity; Ordering updates from Payment outcomes. The customer signs in with a new session and reads the order after `customerId` authorization checks.

### Scenario 2 — Two Instances Receive the Same Order Creation Request

A and B nearly simultaneously receive `POST /orders` with the same `Idempotency-Key`. Design the unique constraint/scope and consistent responses so only one order is created.

**Hint:** Instances share an atomic idempotency store; same key + payload returns the same operation outcome; different payload returns a conflict.

### Scenario 3 — Storing Cart in `HttpSession`

A user wants to see their cart on both phone and laptop. Currently the cart lives in the laptop's session. Propose business boundaries and an API to sync carts, check permissions, and handle concurrent cart edits.

**Hint:** Treat the cart as business data owned per `userId` with durable storage, versioning, or explicit merge rules—do not force two devices to share one session.

### Scenario 4 — Session Store Disconnected

For 5 minutes the Redis session store is unreachable while Order Database remains healthy. Can the system allow unauthenticated users to update orders? How should errors and recovery behave?

**Hint:** Fail closed for authenticated operations; return appropriate errors, observe the outage, avoid retry storms, and protect the store. Do not equate authentication outages with business data loss.

### Scenario 5 — Delayed Event

`ShipmentDelivered` arrives after Order Service has already recorded `DELIVERED` from another source. What should happen on duplicates? What if the event carries a `shipmentId` that does not belong to the order?

**Hint:** Verify the order–shipment relationship and `eventId`; do not regress state; handle duplicates safely and alert on mismatched sources.

### Scenario 6 — Log Out All Devices

A user holds three active access tokens. Business requires “log out all devices” to take effect rapidly. Explain why clearing cookies on the current device is insufficient, and pick a revocation mechanism based on risk level.

**Hint:** Manage refresh token state and enforce access-token validity via policy (short lifetimes, denylists, introspection, or account/token versions) within acceptable latency bounds.

## 23. Self-Check Questions

1. Why should `Order=PAID` not be stored as a session attribute deleted on logout?
2. Does “stateless instances” mean the entire system holds no business state?
3. Do three Order Service replicas automatically share Java `Map`s and static variables?
4. Why must access to an `orderId` be authorized via identity/business ownership rather than `sessionId`?
5. Which event-loss scenario does Transactional Outbox solve?
6. How long must Saga state live when payment gateway callbacks arrive after the browser closes?
7. When two requests edit `Order` `version=3` simultaneously, what does optimistic locking detect?
8. Do sticky sessions guarantee sessions and business data stay intact when an instance is replaced?
9. Does a signed JWT mean the payload is encrypted and unreadable?
10. With cookie-based authentication, why must CSRF and cookie flags still be evaluated?
11. Is a Payment API timeout sufficient proof that no charge occurred?
12. Which owners hold the authoritative sources for `StockReserved` and `PaymentSucceeded`, and how should Ordering use them?

## 24. Summary

**Business state** reflects domain facts and obligations; it has lifecycles, invariants, owners, and durability needs independent of browser sessions. **Session state** reflects interaction and authentication context; it can expire, be revoked, and vary by device. **Request/UI state** and **runtime state** are even shorter-lived and rarely suitable as sources of business truth.

In multi-instance Microservices, design so requests hitting any instance access consistent data: business state lives in durable stores owned by the right context; sessions use shared stores or well-designed token verification; concurrent updates are guarded by transactions and versioning; side-effecting operations are idempotent; and cross-service workflows use events, outboxes, sagas, and reconciliation as needed. Properly separating state allows systems to scale, restart, fail over, and process late callbacks without sacrificing business correctness.
