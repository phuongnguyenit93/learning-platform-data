# Designing Services Without Local Session State When Scaling Out

> Topic: **Software Architecture → System Architecture → Microservices**  
> Knowledge Group: **Service Design**

## Learning Objectives

After this lesson, learners will be able to:

- Explain why a service deployed as multiple **instances/replicas** must avoid relying on sessions held solely in one instance's memory.
- Distinguish **request state**, **session state**, **business state**, **caches**, **job state**, and **long-lived connections**.
- Design two common approaches: per-request authentication using verifiable tokens or using a **shared session store**.
- Point out how Spring Boot stores or avoids storing `HttpSession`, why singletons and static maps easily become hidden state, and how to move required data to shared sources.
- Ensure data mutations remain correct when requests are handled by different replicas across retries, timeouts, restarts, or rolling deployments.
- Propose tests and observability signals to verify that a service can genuinely scale out safely.

## 1. Opening Scenario: One Service, Three Running Replicas

An e-commerce system has a Cart Service. Initially, the service runs on a single JVM and stores carts in an in-RAM `Map`. As traffic grows, the team deploys three replicas:

~~~text
                        +---------------------+
Web/Mobile ------------>| Gateway /           |
                        | Load Balancer       |
                        +---+--------+--------+
                            |        |        |
                            v        v        v
                         +-----+  +-----+  +-----+
                         |  A  |  |  B  |  |  C  |
                         +-----+  +-----+  +-----+
                            Cart Service replicas
~~~

The first call hits A, and the application stores `user-7`'s cart in A's RAM. The next call hits B, where that data does not exist. When A restarts, A's data disappears completely. Users experience carts appearing and disappearing even though every container is running normally.

~~~java
// Illustrative anti-pattern: data lives only inside a single process.
@Service
public class LocalCartStore {
    private final Map<String, List<CartItem>> carts =
        new ConcurrentHashMap<>();

    public void add(String userId, CartItem item) {
        carts.computeIfAbsent(userId, key -> new ArrayList<>())
             .add(item);
    }
}
~~~

`ConcurrentHashMap` handles some concurrent access within **one JVM**; it does not synchronize across three JVMs and does not make the inner `List` atomic by itself. Bugs can occur even inside a single instance if multiple threads mutate that list concurrently.

**Design requirement:** any healthy replica must be able to authenticate and process a valid request without knowing which instance handled the user's previous request. Durable or shared data must reside in an appropriate store outside a replica's private memory.

### 1.1. Service vs. Instance

- **Service:** a logical component providing a capability and contract, such as Cart Service.
- **Instance/replica:** a specific running copy of the service, such as container A, B, or C.
- **Load balancer:** picks an eligible instance to receive a request according to configuration.
- **Session affinity:** attempts to route requests from the same client to one instance.
- **State sharing:** allows multiple instances to read and update necessary state under consistency rules.

Increasing the replica count does not create additional business services. One service can run three processes executing identical code and contracts, yet each process has its own RAM, threads, connections, and lifecycle.

## 2. Understanding “Stateless” Correctly

In this lesson, **stateless at the instance/request-handling tier** means:

> An instance needs no private memory accumulating information from earlier requests by the same user in order to understand, authenticate, and fulfill the current request.

That **does not mean the application stores no data**. Orders, payment transactions, carts, and workflows are still vital business state that must be stored in a database or durable mechanism owned by the service.

| Data Kind | Examples | Where It Can Live | Scaling Requirement |
| --- | --- | --- | --- |
| Short-lived request state | Local variables, DTOs, validation results | Instance memory for the duration of the request | No subsequent request may depend on that memory. |
| Identity/session | User ID, session ID, login info | Verifiable credentials or shared session store | Any other replica authenticates the same user. |
| Business state | Cart, order, payment, reservation | Owner's database/data store | Survives restarts and enforces concurrency control. |
| Acceleration cache | Frequently read catalog data | Local/distributed cache with TTL/invalidation | Losing cache neither loses source of truth nor breaks invariants. |
| Job state | Job ID, execution step, progress | Durable queue, database, object storage | New workers can resume or retry safely. |
| Connection state | Socket, stream buffer, heartbeat | Memory of the instance owning the connection | Has reconnect/resume rules if required. |

### 2.1. Stateless HTTP Does Not Automatically Mean a Stateless Application

HTTP sends independent requests, yet an application can bind a cookie to an `HttpSession` record sitting in server RAM. The application layer itself introduces inter-request dependency. Even an API labeled REST or returning JSON can still stash `currentUser`, carts, or checkout progress in a singleton.

Here, statelessness is a **service design property**, not an automatic badge earned by using HTTP, REST, Spring, or Kubernetes.

### 2.2. Mental Formula for a Request

~~~text
Request processing outcome
  =
Input + verified identity
      + authorization on resources
      + business state from authoritative owner
      + business rules
      + explicit dependencies
~~~

Nowhere is “the RAM of whichever instance handled the last request” a required input.

### 2.3. Statelessness Does Not Prevent Concurrent Update Bugs

If A and B read the same cart and update it simultaneously, the database still needs transaction, version, or write rules. Statelessness only frees replicas from holding local sessions; it does not automatically prevent lost updates, race conditions, or duplicate payments.

## 3. Common Places Local Session State Hides

### 3.1. `HttpSession` Existing Only in One Container

~~~java
@GetMapping("/account")
public AccountView account(HttpSession session) {
    String userId = (String) session.getAttribute("userId");
    return accountService.findForUser(userId);
}
~~~

If the container stores sessions in-process, requests hitting B cannot read sessions created on A. You can still use `HttpSession` if the **backing session store is shared**; the issue is where the data lives and whether instances can access it.

### 3.2. Mutable Singletons or Static Fields

~~~java
@Service
public class CheckoutService {
    private String currentCustomerId;

    public void begin(String customerId) {
        this.currentCustomerId = customerId;
    }
}
~~~

This is broken even on a single JVM: threads overwrite each other's user data. In Spring, a singleton service is shared across all requests. Never hold user-specific state in mutable fields; pass identity and operation IDs via parameters and fetch data from proper stores.

### 3.3. In-Memory Caches Becoming the Source of Truth

If carts live only in an embedded mock Redis, a private Caffeine cache, or a `Map`, losing the cache means losing business state. A true cache can always be cleared and repopulated from the database without sacrificing correctness.

A local rate limiter can help protect a single process, yet if the limit is 100 requests/minute **for the whole service**, three instances counting independently can allow far more than intended.

### 3.4. Temp Files, Locks, Schedulers, Background Threads

Other symptoms:

- Uploading a file to A's local disk causes a finalize request hitting B to fail to find it.
- Using `synchronized` to lock updates for the same SKU still lets JVM B update concurrently with A.
- Every replica starts a scheduled job sending invoices, producing N duplicate sends.
- Keeping a `Future` for a long-running task in an API's `Map` prevents clients routed to another replica from polling results.
- Maintaining a WebSocket registry solely on A prevents a worker on C from pushing events directly to a user connected to A.

Recognize these as forms of **hidden state** and decide how to share, checkpoint, or tolerate loss on failover.

## 4. Model A: Each Request Carries Verifiable Credentials

For APIs, a common pattern uses an **access token** issued by an identity provider. Every request sends the token; any replica verifies it and enforces permissions using a consistent policy configuration.

~~~text
+--------+       Login         +--------------------+
| Client | ------------------> | Identity Provider  |
+----+---+                     +---------+----------+
     |                                   |
     | <----------- Access Token --------+
     |
     | Authorization: Bearer <token>
     v
+--------------------+
| Load Balancer      |
+----+---------+-----+
     |         |
     v         v
  API A      API B  -----> Business Database
~~~

The first request hits A and the second hits B, yet both succeed because B needs no RAM session created by A. B relies on a valid token and durable business data.

### 4.1. JWTs Can Be Verified Locally

A properly signed JWT carries claims such as subject, issuer, audience, and expiration. The resource server verifies the signature and claims using configured keys and trust policies.

Keep in mind:

- A **signed** JWT is not automatically **encrypted**. Payloads are readable; avoid putting passwords, secret tokens, or unnecessary PII inside.
- Checking the signature alone is not enough. Always verify issuer, audience, expiry, allowed algorithms, permissions, and applicability conditions.
- Long-lived tokens complicate early revocation; use short lifetimes, revocation mechanisms, or live permission checks as required.
- Refresh tokens and login state may still be managed by the identity provider. A stateless API does not mean the entire system is stateless.
- Token verification must stay consistent across replicas during key rotation and rolling deployments.

### 4.2. Opaque Tokens Can Also Avoid Local Sessions

An opaque token is typically a reference string; the resource server looks it up or introspects it against the auth system, optionally caching per policy. Both JWTs and opaque tokens support API replicas without local sessions. Choose based on security, latency, revocation, availability, and identity architecture needs.

### 4.3. HTTP Example

~~~http
GET /v1/orders/ord-1001 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Upon receiving the request, the replica:

1. Verifies the token's issuer, audience, and expiration.
2. Resolves the principal and permissions per contract.
3. Checks **authorization for `ord-1001`**, not merely whether the request is authenticated.
4. Queries the Order database or permitted read model.
5. Returns the response without storing `currentUser` in a static field or local `Map` for later reuse.

If a user swaps `orderId` in the URL to view someone else's order, the service must block it with object-level authorization. A valid token does not grant access to every resource.

## 5. Model B: Keeping Server-Side Sessions in a Shared Store

A traditional web app may prefer cookies and server-side `HttpSession`. In that case, store sessions in a **shared store** such as Redis or a database instead of process memory.

~~~text
Browser
  |
  | Cookie: SESSION=abc123
  v
Load Balancer
  +------> Service A -------+
  +------> Service B -------+----> Shared Session Store
  +------> Service C -------+         |
                                       +--> Expiry/logout
Business data -----------------------> Business Database
~~~

A and C both look up the same session ID in the store, so requests need not return to the originating instance. The cookie usually carries only an unpredictable session identifier; actual session attributes live server-side.

### 5.1. Requirements for Shared Sessions

- **TTL:** how long until a session expires? Is expiration sliding or fixed?
- **Logout:** must invalidate the session per policy, not merely clear client UI state.
- **Session fixation:** rotate the session ID upon login or privilege elevation.
- **Concurrent updates:** two requests updating the same session object can overwrite each other; shared stores do not automatically make arbitrary object mutations atomic.
- **Serialization:** v1 and v2 during rolling deployments must read the same session format.
- **Availability:** if Redis fails, all replicas may be impacted; design appropriate HA and error handling.
- **Security:** `Secure`/`HttpOnly`/`SameSite` cookies, TLS, CSRF protection for cookie auth, store access controls, and secret management.
- **Data limits:** avoid storing JPA entities or large, rapidly changing business objects inside sessions.

Storing sessions in Redis does not make Redis the source of truth for payments, orders, or inventory. That data still belongs in business databases with proper transactions and durability.

### 5.2. Comparing the Two Models

| Aspect | Per-Request Verified Token | Shared Server-Side Session |
| --- | --- | --- |
| Depends on prior replica's RAM | No | No |
| Stores login state on API server | Usually unnecessary with Bearer JWT | Yes, in shared store |
| Early logout / revocation | Needs matching token/revocation policy | Can invalidate session in store |
| Queries shared store per request | JWT can avoid; opaque token may require | Usually yes |
| Shared-resource risks | Identity/key policy and business stores | Session store is a shared dependency |
| Typical clients | Mobile/API/SPA per security model | Traditional browser web sessions |
| Key concerns | Validation, expiry, credential theft, scopes | CSRF, cookies, TTL, serialization, concurrent writes |

Both are valid approaches under different constraints. There is no universal rule that “every microservice must use JWTs.”

## 6. Why Sticky Sessions Are Not Enough

**Sticky sessions / session affinity** try to route requests from one client to the same instance. This can temporarily mask local-session bugs:

~~~text
Client X -> Load Balancer -> A -> session in A's RAM
Client Y -> Load Balancer -> B -> session in B's RAM
~~~

Yet if A crashes or is replaced during deployment, X's session is still lost. If X generates heavy traffic, affinity skews load onto A. Message consumers, callbacks, and background jobs do not necessarily follow affinity.

Sticky sessions can make sense for long-lived connections or temporary migrations, but they are **not a mechanism to protect business data or resilience**. Always specify what happens when a user reconnects to another node.

## 7. Designing a Shopping Cart Without Replica RAM

Suppose Cart Service handles reading and updating carts:

~~~text
Client
 | POST /v1/carts/current/items
 v
Load Balancer
 |                 |
 v                 v
Cart Replica A   Cart Replica B
 |                 |
 +--------+--------+
          |
      Cart Database
      carts, cart_items,
      version, customer_id
~~~

Adding an item through A must commit to the shared store. A read through B reflects committed operations according to the system's consistency semantics. Caches may be added for performance, but must never override authoritative business results after source data changes.

### 7.1. Choosing Ownership and Sources of Truth

| State | Owner | Principle |
| --- | --- | --- |
| Login identity | Identity/Auth | Verify claims issued by trusted source; never trust client-asserted `userId` |
| Shopping cart | Cart capability | Store matching business-accepted TTL and durability |
| Orders | Order | Transactions, transition history, and authorization |
| Stock / reservations | Inventory | Concurrency rules and oversell prevention |
| Payment attempts | Payment | Transaction IDs, idempotency, reconciliation |
| User profile | User/Profile | Store with explicit owner and access rules |
| Catalog cache | Catalog or cache layer | Reconstructible data, TTL/invalidation |
| Report generation job | Report/Job owner | Durable ID, progress, checkpoints, and outputs |

Stateless instances do not grant every service free license to write to the same tables. **Data ownership** remains essential even when multiple replicas of one service share one database.

### 7.2. Passing Identity per Request

A cart-update API might accept:

~~~http
POST /v1/carts/current/items HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: add-cart-item-op-981
Content-Type: application/json

{
  "sku": "book-01",
  "quantity": 2
}
~~~

The service identifies the customer from the verified token or session, checks permissions, applies business logic, updates the database, and returns the result. An `Idempotency-Key` header works only when the provider actually persists and enforces logical operations under a clear contract.

### 7.3. Do Not Confuse “Add 2” with “Set Quantity to 2”

- `POST add-items` with `quantity: 2` may mean **increment by two**. Blind retries can add twice.
- `PUT item-quantity` with `quantity: 2` may mean **set quantity to two**. Repeating the same operation causes fewer side effects, though concurrency and authorization still matter.

The contract must state exact semantics. Picking a particular HTTP verb alone does not guarantee correctness across replicas.

## 8. Spring Boot Example: Bearer API Without `HttpSession`

The following example assumes Spring Security and OAuth2 Resource Server compatible with the project's Spring Boot version.

### 8.1. `SecurityFilterChain`

~~~java
@Configuration
@EnableWebSecurity
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers("/v1/carts/**").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .csrf(csrf -> csrf.disable())
            .build();
    }
}
~~~

This is an **example for APIs using Bearer tokens in the `Authorization` header**, not cookies sent automatically by a browser. For cookie- or session-authenticated apps, never blindly copy `csrf.disable()`. The snippet also omits imports, dependencies, exception handlers, audience validation, and ownership checks—all of which must be built in a real system.

Configure a trusted issuer:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test/issuer
~~~

The URI above is illustrative. Production requires a real issuer, HTTPS, key rotation, and valid audience/scope checks. Setting `SessionCreationPolicy.STATELESS` alone does not prevent business code from storing state in the wrong place.

### 8.2. Controller Without Mutable User Fields

~~~java
@RestController
@RequestMapping("/v1/carts")
public class CartController {

    private final CartApplicationService cartService;

    public CartController(CartApplicationService cartService) {
        this.cartService = cartService;
    }

    @GetMapping("/current")
    public CartView current(@AuthenticationPrincipal Jwt jwt) {
        return cartService.findForCustomer(jwt.getSubject());
    }

    @PostMapping("/current/items")
    public CartView addItem(
            @AuthenticationPrincipal Jwt jwt,
            @RequestBody AddItemRequest input) {
        return cartService.addItem(
            jwt.getSubject(), input.sku(), input.quantity());
    }
}

public record AddItemRequest(String sku, int quantity) {}
~~~

`CartApplicationService` must validate inputs, map subject → customer if needed, verify ownership, manage transactions, and enforce concurrency rules. The key point is that **user data travels with the request**, never stored in a singleton's `currentCustomerId` field.

### 8.3. Handling Concurrency in the Database

An anti-pattern when two replicas update concurrently:

~~~text
t0: A reads quantity=1, version=7
t1: B reads quantity=1, version=7
t2: A writes quantity=2
t3: B writes quantity=2
~~~

If both A and B meant “increment by 1,” the right result is 3; this read–modify–write pattern loses an update.

You can use version-based optimistic locking:

~~~sql
UPDATE cart_items
SET quantity = :newQuantity,
    version = version + 1
WHERE cart_id = :cartId
  AND sku = :sku
  AND version = :expectedVersion;
~~~

If 0 rows are updated, the application must handle the conflict, re-query, and decide whether to retry per contract. For certain increment/decrement operations, an atomic database `UPDATE` may be even better. Never use a single-JVM `synchronized` block to guard records accessed across multiple JVMs.

## 9. Spring Session with Redis Example

When an app needs server-side `HttpSession`, Spring Session can replace in-process session memory with a shared Redis store.

~~~yaml
spring:
  session:
    store-type: redis
    timeout: 30m
  data:
    redis:
      host: redis.internal.example.test
      port: 6379
      ssl:
        enabled: true

server:
  servlet:
    session:
      cookie:
        http-only: true
        secure: true
        same-site: lax
~~~

This configuration is illustrative and requires Spring Session Redis dependencies, a Redis client, and settings matching your actual version. Never treat sample hostnames or policies as production defaults. Every replica must point to the same store with proper network/TLS security, secrets, HA, TTLs, and session serialization.

### 9.1. Pitfalls When Multiple Versions Read the Same Session

During a rolling deployment, replica A runs v1 while B runs v2. If the session holds a serialized Java object readable only by v1's class definition, B may fail to deserialize it. Restrict sessions to minimal data in a version-compatible format; avoid storing complex domain entities or implementation-coupled object graphs.

### 9.2. What If the Shared Session Store Fails?

If Redis becomes unavailable, multiple replicas may fail authentication simultaneously. You need health/metrics, timeouts, bounded retries, failover capability, and secure error handling. **Never skip login checks to “degrade gracefully” when the session store cannot be read.** Adding Redis moves state off instances; it does not eliminate shared failure modes.

## 10. Idempotency and Timeouts When an Instance Vanishes

Stateless instances remove session affinity problems, yet the problem of **a request committing before the response is lost** remains.

~~~text
Client            Replica A              Database
  | POST /orders      |                      |
  |------------------>| BEGIN                |
  |                   | INSERT order         |
  |                   |--------------------->|
  |                   | COMMIT                |
  |                   |<---------------------|
  |  response lost    X crash                |
  | ...timeout...     |                      |
  |
  | retry POST /orders
  v
Replica B
~~~

B has none of A's RAM. With a durable database and persisted operation ID, B can tell that the request already succeeded and return the same logical result instead of creating a second order.

### 10.1. Designing Logical Operation Keys

One approach:

1. Client sends `Idempotency-Key` with the payload per contract.
2. Service checks the key scoped by user, operation type, and applicable TTL.
3. Key absent: create an operation record and execute business logic with appropriate transactions/unique constraints.
4. Key exists with matching payload: return stored result or in-progress status.
5. Key exists with different payload: reject per contract.
6. Two replicas receiving the same key **concurrently** must be safely arbitrated by database/coordination constraints.

Never generate a fresh key on each retry of one logical operation. For payments, combine idempotency with external gateway reconciliation in case a side effect occurred while the response was uncertain.

### 10.2. Local Transactions Are Not Cross-Service Transactions

If Cart, Order, and Payment are separate services, each owns its own local transaction. A process crash can leave their states temporarily out of sync. Outboxes, message idempotency, sagas, and reconciliation may be required; a shared session store cannot replace those business-consistency mechanisms.

## 11. Uploading and Storing Files at Scale

If the first request uploads a chunk to A's disk, a subsequent request hitting B will not find that chunk:

~~~text
Chunk 1 -> A -> local disk A
Chunk 2 -> B -> local disk B
Finalize -> C -> complete data not found
~~~

A better design uses object storage and a shared `uploadId`:

- API issues an `uploadId` and time-limited signed URLs where appropriate.
- Client uploads parts directly to object storage or a shared upload service.
- Server persists metadata, owner, size, checksum, status, and TTL of the upload.
- Any replica can validate and finalize according to authorization and committed metadata.
- Clean up abandoned uploads, scan content, and enforce limits per policy.

Local temporary files can still work for single-request processing if losing the file along with that request is acceptable. Any data accessed by a later request on another node or expected to survive restarts must be persisted appropriately.

## 12. Background Jobs and Schedulers

A report-generation job taking five minutes should never live solely as a `Future` in one API replica's RAM.

~~~text
Client -> POST /reports
              |
              v
           API A
              |
          create jobId
              |
              v
        Job Database / Queue
              |
       +------+------+
       |             |
     Worker 1      Worker 2
              |
              v
        Object Storage
              |
Client -> GET /reports/jobs/{jobId} -> API B -> Job Database
~~~

Clients can poll progress through any replica. If a worker dies, the task can be reassigned via lease/ack and must tolerate safe retries.

A scheduler started inside every replica can run the same task N times. Options include a dedicated scheduler, properly designed distributed locks/leases, work queues, or event-based workflows. Distributed locks carry timeout, lease-expiry, and fencing risks; side-effecting jobs still require idempotency.

## 13. WebSockets, SSE, and Long-Lived Connections

A specific WebSocket or TCP connection **always binds to one instance for its lifetime**. Socket objects, buffers, and heartbeats can stay local. What matters is defining which state may be lost on reconnect and which business state must persist.

For instance, a user holds a WebSocket on A while an Order event is processed on B. If B broadcasts only to sockets in B's RAM, the user on A misses it. Use a pub/sub broker for fan-out or appropriate event routing.

If events must still arrive after a disconnect, plain pub/sub may not suffice because it does not retain history. You need an event log, cursor/sequence, or a state-sync endpoint backed by durable storage.

### 13.1. Connection State Differs from Business State

- Socket objects and heartbeats: can be local and recreated on reconnect.
- Identity/authorization: must be verified at connection setup and enforced per policy throughout the connection's life.
- Critical business notifications: must be persisted/reconciled if zero loss is required.
- Cursor or `lastEventId`: enables resuming when a connection moves to another node.
- Presence/online status: usually ephemeral data with TTL and specific semantics, not absolute proof a user is currently online.

Request-level statelessness does not prohibit using memory for short-lived data, stream buffers, or connection-local state.

## 14. Security Without In-RAM Sessions

### 14.1. Bearer Tokens

- Verify issuer, audience, signature, trusted algorithms, expiration, and permissions.
- Never log raw access tokens or place tokens in URLs where they leak easily.
- Account for token lifetimes, rotation, revocation, and permission updates.
- Enforce HTTPS and least-privilege scopes.
- Enforce object-level authorization: `GET /orders/{id}` must never return another customer's order.
- Never assume data inside a signed JWT is confidential.
- For SPAs/browsers, select credential handling based on XSS/CSRF threat models rather than recommending one universal token-storage spot for every app.

### 14.2. Cookies + Sessions

- Cookies must carry unpredictable session IDs; configure `Secure`/`HttpOnly` and appropriate `SameSite`.
- Implement CSRF protection for state-changing actions whenever cookies are sent automatically.
- Rotate session IDs after login or privilege escalation where appropriate.
- Support logout, expiry, invalidation, and concurrent-session policies.
- Data in Redis/database session stores requires restricted access and TLS.
- If the session store fails, deny access securely (fail closed) rather than permitting unauthenticated requests.

### 14.3. Never Tie Permissions to a Replica's Address

A new replica lacks a user's past request history, yet it must evaluate the **exact same authorization policy**. Never assume every internal request arriving through a gateway is automatically trusted. Services must know the identity source and trust boundary for every request type.

## 15. Configuration and Operating Multiple Replicas

### 15.1. Consistent Configuration

All replicas running the same contract version must agree on:

- Issuer/audience, key discovery, permissions, and token validation settings.
- Session store endpoints, namespaces, TTLs, and serializers if sharing `HttpSession`.
- Compatible database schemas and migrations.
- Timeouts, retries, feature flags, and resource limits per policy.
- Correlation IDs and tracing to follow requests across replicas.

One replica holding stale keys or clock skew can cause sporadic `401` errors as the load balancer shifts traffic. Track errors per instance and version to spot these fast.

### 15.2. Health Checks Do Not Guarantee Every Business Flow Is Healthy

- **Liveness:** whether the process must be restarted.
- **Readiness:** whether the instance should accept new traffic.
- **Dependency status:** whether DB, Redis, broker, or identity provider meet required capacity.

Avoid triggering mass restarts across all replicas simply because a shared dependency slows down briefly. Design readiness around actual serving capability and prevent cascading restarts.

### 15.3. Rolling Deployments and Graceful Shutdown

~~~text
T0: A, B run old version
T1: C (new version) boots and passes readiness
T2: Load balancer adds C
T3: A enters drain, stops accepting new requests
T4: In-flight requests on A finish or hit deadline
T5: B, C keep serving; no need to copy HttpSession RAM from A
~~~

Even without local sessions, rollouts must still handle in-flight requests, post-commit tasks, long-running jobs, and schema/token/session compatibility between old and new versions. **Having no local session** enables scaling, yet does not automatically guarantee zero downtime.

## 16. Migration Plan for an App Still Holding Local Sessions

### Phase 1 — Inventory State

Catalog every place retaining data beyond a request: `HttpSession`, static maps, singletons, local caches, temp files, RAM queues, schedulers, WebSocket registries. Document consumers, lifespans, durability needs, sources of truth, and behavior if a replica dies.

### Phase 2 — Define Identity/Session Model

Choose per-replica verifiable Bearer tokens or a shared session store if `HttpSession` remains needed. Document logout, CSRF, credential rotation, permissions, and compatibility rules.

### Phase 3 — Move Business State

Migrate carts, orders, payments, and progress to shared stores with clear ownership, transactions, concurrency control, and TTLs. Stop treating RAM as an authoritative copy alongside the database.

### Phase 4 — Move Coordination

Move uploads to shared storage, jobs to queues/workers with job IDs, and critical messages to durable mechanisms. Move cluster-wide locks and counters to systems with valid semantics. Define idempotency for retried operations.

### Phase 5 — Standardize Contracts and Observability

Ensure compatible token/session configs; log service, instance, version, `requestId`, `traceId`, and `operationId` appropriately. Never log tokens or sensitive data. Monitor auth/session lookup/retry errors per replica.

### Phase 6 — Multi-Instance Testing

Run at least two replicas behind a load balancer that alternates traffic between them. Force the same user to read and write across different replicas, kill a replica, and verify committed data. Test mixed-version rollouts and dependency failures.

### Phase 7 — Controlled Rollout

Shift traffic gradually per operational policy. Watch login failure rates, session lookups, cart consistency, duplicate operations, latency, and shared-store saturation. Keep a rollback path compatible with newly written data.

## 17. Mandatory Tests to Prove Safe Scale-Out

### 17.1. Alternating Requests Across Replicas

~~~text
Given:
  A, B, C are serving.
  User U has valid credentials.
  U's Cart is in shared store at version=3.

When:
  POST add item hits A.
  GET cart hits B.
  POST update quantity hits C.
  GET cart hits A.

Then:
  All four requests authenticate and authorize properly.
  Committed operations reflect per contract.
  No step relies on a prior instance's RAM.
~~~

### 17.2. Restarting the Replica That Created the Session

Log in or start a session on A. Kill A. Use the still-valid cookie/token to send a request to B. Expect B to authenticate (if policy and store allow) and read the right data. Also test logout/expiry and revoked access.

### 17.3. Crash After Commit

~~~text
Given:
  POST /orders with Idempotency-Key K.
When:
  Replica A commits the order and crashes before returning a response.
  Client retries the same logical operation via Replica B.
Then:
  No duplicate order is created by the retry.
  B queries or returns the committed operation result.
~~~

### 17.4. Concurrent Updates

Have A and B update the same Cart or reservation nearly simultaneously. Verify lost updates, optimistic locking, business invariants, state versions, and actual side-effect counts. Do not merely assert that both HTTP requests returned `200`.

### 17.5. Shared Session Store Unavailability

Disconnect Redis or throttle the store in staging. Verify authentication is not bypassed; timeouts are bounded; no retry storm occurs; alerts fire; and recovery behaves per policy. With JWTs, test key rotation while instances refresh cached keys at different times.

### 17.6. Mixed-Version Rolling Deployment

Run A-v1 and B-v2 concurrently. Route alternating requests across them; check token/session formats, database schemas, event payloads, and contracts. If sessions serialize complex Java objects, verify cross-version deserialization.

### 17.7. Job and Upload State

Start a job or upload on A, continue via B, then kill A. Verify the job can resume/retry per rules and the file remains accessible. Do not test only the single-node happy path.

## 18. Operational Metrics and Fault Diagnosis

| Signal Group | What to Observe |
| --- | --- |
| Routing / load balance | Requests per instance, load skew, errors per instance and version |
| Authentication | Unusual `401`/`403` rates, token validation latency, session lookup failures |
| Shared session store | Redis latency, timeouts, evictions, connections, failover, memory |
| Business state | Missing carts, duplicate orders/charges, lost updates, inconsistent statuses |
| Retries | Attempts per operation, timeout rates, idempotency hits, retry amplification |
| Background jobs | Backlog, lease expiry, dead-letter queues, overdue jobs, retry counts |
| Deployments | Errors during drain/restart, mixed-version compatibility |
| Capacity | P95/P99, CPU, thread pools, DB locks, connections, and saturation |
| Security | Object-level authorization failures, permission changes, revocation lag |

Distinguish **service-level** from **instance-level** metrics. Service-wide averages can mask a misconfigured replica, whereas one unhealthy replica need not bring down the entire service.

### 18.1. Diagnosing from Symptoms

**Sporadic logins:** check local sessions, cookie affinity, Redis TTLs, trust keys/issuers, clock skew, and load-balancer distribution.

**Carts disappearing after scale-out:** look for in-memory cart maps, local caches treated as truth, uncommitted writes, or mismatched read versions.

**Replicas increase but throughput stalls:** measure database contention, downstream dependencies, queues, and network hops. Removing RAM sessions does not give the DB infinite capacity.

**Jobs running N times:** look for schedulers started inside all N instances without ownership/lease coordination.

**Only users connected to one node receive events:** inspect WebSocket routing and pub/sub/replay mechanisms.

## 19. Common Misconceptions

**“Stateless means no database needed.”** False. Business state still needs durable persistence; stateless here means no reliance on local per-instance session state across requests.

**“Using JWTs guarantees the app is stateless.”** False. Code might still hold carts or `currentUser` in a singleton. Tokens must also be validated and properly authorized.

**“Adding Redis eliminates all session bugs.”** False. Redis solves shared placement, not concurrent writes, expiry, serialization, HA, or security on its own.

**“Sticky sessions are safe enough.”** False. Affinity does not protect data when a replica dies, gets replaced, or when jobs/callbacks land on another node.

**“`ConcurrentHashMap` syncs across Pods.”** False. It exists only within the JVM hosting it.

**“All local caches are wrong.”** False. Read caches work well when cache loss never breaks correctness, backed by invalidation and a source of truth.

**“One `synchronized` lock protects the whole cluster.”** False. Other replicas have separate locks; shared invariants must be guarded at shared data/coordination layers.

**“No sessions means no idempotency needed.”** False. A replica can crash right after commit, and the client retries against another node.

**“Sockets/WebSockets must also be completely stateless.”** False. Connection-local state still exists; critical state needs reconnect/resume support.

**“Adding replicas automatically increases availability.”** Not necessarily. Shared bottlenecks may remain at the database, session store, or identity provider.

## 20. Applied Exercises

### Exercise 1 — Random Session Drops on Three Pods

A Spring Boot app stores `HttpSession` inside the container and runs three Pods. Clients get logged out sporadically between requests.

**Task:** explain the root cause, propose two fixes, and describe how to test after the change.

**Hint:** Per-replica Bearer token verification or a shared Spring Session store if `HttpSession` is retained. Test logging in on A, sending the next request to B, and restarting A.

### Exercise 2 — Finding Hidden Session Data

~~~java
@Service
public class RegistrationService {
    private final Map<String, RegistrationDraft> drafts =
        new ConcurrentHashMap<>();

    public void start(String userId, RegistrationDraft draft) {
        drafts.put(userId, draft);
    }

    public RegistrationDraft finish(String userId) {
        return drafts.remove(userId);
    }
}
~~~

**Task:** identify failures when a user starts on A and finishes on B, when A restarts, and when two requests modify the draft concurrently. Propose `registrationId`, ownership, TTL, versioning, and a shared store.

### Exercise 3 — Payment Timeout After Commit

A Payment API commits successfully, yet the response is lost. The client retries on a different replica.

**Task:** design an idempotency key, payment operation record, and result lookup mechanism. Explain why stateless tokens alone do not prevent double charging.

### Exercise 4 — Classifying State

Determine how to handle: catalog cache, customer shopping cart, open socket, five-minute report job, local stock lock, tenant-wide rate limit, and temporary upload file. For each, specify whether local storage is allowed, what happens if a replica dies, and where the source of truth lives.

### Exercise 5 — Plan to Scale from One to Three Replicas

An app currently uses cookie login, RAM carts, local-disk file uploads, and an in-process scheduled job.

**Task:** build a migration plan, priority order, failover tests, new shared failure points, and rollback criteria. Explain why increasing replica count alone does not fix each bug.

### Exercise 6 — Rolling Deployment

Version v1 stores a `UserSession` object containing a `role` enum. Version v2 modifies the class/enum. Both versions read the same Redis session store during a rolling deploy.

**Task:** explain potential compatibility failures and propose a minimal versioned session format or an appropriate expand/contract rollout strategy.

## 21. Pre-Scale-Out Service Checklist

This checklist helps capture required decisions; it does not replace real testing.

- [ ] Requests can authenticate and authorize independently of which instance handled earlier requests.
- [ ] No `currentUser`, session, or cart lives solely in a mutable singleton or static `Map`.
- [ ] If using `HttpSession`, every replica reaches a shared session store with proper TTL and security.
- [ ] Business state has an owner, durable storage, transactions, and concurrency control.
- [ ] Local caches can be discarded without breaking correctness.
- [ ] Every side-effecting operation has a retry/idempotency strategy for lost responses.
- [ ] Local `synchronized` blocks are never used as cluster-wide consistency mechanisms.
- [ ] Service-wide rate limits and counters have proper shared semantics.
- [ ] Uploads, long-running jobs, and critical events use recoverable stores, queues, or checkpoints.
- [ ] WebSockets/SSE have appropriate event distribution and reconnect/resume support.
- [ ] Tokens/cookies/sessions enforce security, expiry, authorization, and CSRF/revocation aligned with the real architecture.
- [ ] Auth configs, schemas, and contracts are compatible across concurrently running versions.
- [ ] Readiness, graceful shutdown, and rollback plans are defined.
- [ ] Tested alternating requests across replicas, killing nodes, and retrying after committed writes.
- [ ] Database, Redis, broker, and identity provider have capacity, monitoring, and fault-tolerance plans.

## 22. Key Takeaways

**Designing for horizontal scaling means designing so a fresh instance can serve any request without needing an older instance's private “memory.”** You can use per-request verifiable tokens or a shared session store; either way, business state stays in explicitly owned durable stores.

Three principles to remember:

1. **User sessions must never depend on one replica's RAM.**
2. **Business state must be durable, concurrency-protected, and recoverable.**
3. **Statelessness alone is not enough for correctness:** you also need authorization, idempotency, timeouts, transactions, bounded retries, and failover testing.

When reviewing an architecture diagram with a load balancer in front of three containers, ask: **“If the next request lands on a brand-new instance and the old instance disappears right now, does the system still know who the user is, what permissions they hold, where the operation stands, and how to proceed?”** If the answer is backed by clear contracts, durable data, and real tests, the service has a solid foundation to scale horizontally.
