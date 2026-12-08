# RPC and gRPC in Inter-Service Communication

## 1. The Problem: Calling Functionality in Another Service

In a monolithic application, one Java component can invoke a method on another component within the same JVM. For instance, checkout processing calls a stock reservation check method and receives the result immediately. When split into Microservices, Ordering Service and Inventory Service may run in separate processes, machines, or clusters. A similar call must now travel over the network, requiring a target address, protocol, timeout deadline, data serialization, and error handling.

**RPC (Remote Procedure Call)** is a communication paradigm where one program requests another program to execute an operation through an interface resembling a function/procedure call. **gRPC** is a high-performance, multi-language RPC framework with explicit API contracts that typically uses **Protocol Buffers (Protobuf)** as its message and service definition format. Standard gRPC uses HTTP/2 as its transport protocol.

The most important principle when learning RPC: **a remote call does not share the characteristics of an in-memory call**. It can be slow, time out, lose connectivity, be cancelled, receive delayed responses, or complete on the server while the client never receives the reply. Client syntax looking like a method call is merely an abstraction—it does not make the network disappear.

### Learning Objectives

- Explain the differences between in-process function calls, RPC, HTTP REST, and gRPC.
- Read and define gRPC contracts using `.proto` files.
- Understand client stubs, server handlers, serialization, HTTP/2, and service discovery.
- Distinguish the four call types: unary, server streaming, client streaming, and bidirectional streaming.
- Apply deadlines, cancellation, timeouts, retries, idempotency, and protective mechanisms when downstream fails.
- Understand gRPC status codes, metadata, security, versioning, and observability.
- Recognize when gRPC fits well and when HTTP/JSON APIs or messaging are simpler.

## 2. RPC Is a Communication Model; gRPC Is an Implementation

Consider this hypothetical Java snippet:

~~~java
ReservationResult result = inventory.reserve(
    new ReserveStockCommand("ORD-1001", "SKU-1", 2)
);
~~~

If `inventory` is an object in the same JVM, this is an in-process method call. If `inventory` is a client proxy/stub talking to a remote Inventory Service, the syntax may still look like a method call, but the actual steps are:

1. The application invokes the **client stub**.
2. The stub/transport serializes the request data according to the agreed contract.
3. The client routes to an Inventory Service endpoint.
4. Data travels over the network; the server receives and deserializes it.
5. The server-side handler executes business logic, validates data, and accesses necessary systems.
6. The server serializes the response or sends an error status.
7. The client receives the response, deserializes it, and returns the result to the caller.

~~~mermaid
sequenceDiagram
    autonumber
    participant O as Ordering application
    participant C as Inventory gRPC client stub
    participant T as Network / HTTP2
    participant S as Inventory gRPC server
    participant D as Inventory domain

    O->>C: reserveStock(orderId, sku, qty)
    C->>C: Serialize Protobuf message
    C->>T: RPC request
    T->>S: Forward request
    S->>D: Validate and reserve stock
    D-->>S: Reservation result
    S-->>T: RPC response + status
    T-->>C: Response
    C-->>O: Typed result
~~~

A **stub** is client code generated from the contract or created by the framework; it encapsulates translating methods and messages into network requests. A **server handler** is the developer-written code implementing business behavior according to that contract.

RPC exists in many forms and frameworks. REST/HTTP with JSON and RPC can both use HTTP; the core difference typically lies in **the contract and communication model**, not the protocol name. For example, an endpoint `POST /payments/charge` is an HTTP API shaped like a command, even though it is often colloquially called a REST API. Conversely, gRPC also uses HTTP as a transport without requiring REST's resource model.

### What Costs Does a Remote Call Incur?

- Network latency and routing.
- Message serialization/deserialization.
- Connection establishment and maintenance, plus TLS security.
- Processing queues, thread pools, and connection/resource limits on the server.
- Timeouts, cancellations, and retries.
- Possibility that the server or downstream dependencies fail.

Therefore, you should not turn hundreds of fine-grained method calls in a monolith into hundreds of RPC calls on the hot path of a single request without evaluating business boundaries.

## 3. Running Example: Ordering Calls Inventory

Suppose a user creates order `ORD-1001` with two units of `SKU-BOOK-01`. Ordering Service is responsible for persisting the order and coordinating checkout; Inventory Service is responsible for managing available quantities and reservations.

Upon receiving the order, Ordering needs to know **whether Inventory can reserve the stock**. We define a contract:

~~~text
Client: Ordering Service
Provider: Inventory Service
Operation: ReserveStock
Input: orderId, requestId, lineItems(sku, quantity)
Output: reservationId, result
Business errors: insufficient stock, invalid SKU
Technical errors: UNAVAILABLE, DEADLINE_EXCEEDED, RESOURCE_EXHAUSTED
~~~

A successful flow:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Customer
    participant O as Ordering
    participant I as Inventory gRPC
    participant DB as Inventory DB

    U->>O: POST /orders
    O->>O: Create Order PENDING
    O->>I: ReserveStock(orderId, requestId, items)
    I->>DB: Check and reserve stock atomically
    DB-->>I: reservationId=RES-1
    I-->>O: ReserveStockResponse(RESERVED, RES-1)
    O->>O: Update order progress
    O-->>U: 202 Accepted / current status
~~~

An important design point: if the domain treats "insufficient stock" as an expected business outcome, it can return a structured **business result**. If the request is invalid or infrastructure is failing, an appropriate gRPC status reflects the protocol/technical error. Both usages must be clearly defined in the contract; do not arbitrarily treat every business failure as `INTERNAL` or `UNKNOWN`.

### Why Choose Synchronous Here?

Ordering may want the reservation result relatively quickly to return a status to the user. Unary RPC is suitable for short exchanges with clear deadlines and contracts.

However, if stock reservation typically takes a long time or involves many steps, an asynchronous architecture may be a better fit: Ordering emits a command, receives a processing status, and updates when `StockReserved`/`StockRejected` arrives. **RPC does not force** the entire checkout into the customer's single HTTP request.

## 4. Core Components of gRPC

| Component | Role | Key Point |
| --- | --- | --- |
| `.proto` file | Defines message schemas and services/methods | Serves as the contract between producer and consumer |
| Protocol Buffers | Typed data serialization/deserialization mechanism | Typically compact, does not convey all semantics by itself |
| `protoc` + plugin | Generates model classes and client/server stubs | Enables multiple languages to share one contract |
| Client stub | Client-side RPC invocation surface | Offers synchronous/asynchronous APIs depending on language |
| Channel | Manages logical connections to a target | Should be reused; supports configured resolvers/LB |
| Server implementation | Executes operations | Must protect domain invariants and access permissions |
| HTTP/2 | Standard gRPC transport | Supports multiplexed streams, headers/trailers |
| Metadata | Transmits out-of-payload information | Authentication, correlation ID, tracing |
| Deadline/cancellation | Bounds time and terminates unneeded work | Prevents long-running requests from exhausting resources |
| Status code | Reports technical RPC outcome | Distinct from domain results inside the response |
| Interceptor/middleware | Cross-cutting logic | Auth, logging, tracing, metrics, policies |

**Protocol Buffers is a schema and wire format**; it does not automatically guarantee safe messages, non-breaking contracts, or retryable requests. **gRPC is a communication framework**; it does not turn multiple databases into a single shared transaction.

## 5. Defining Contracts with Protocol Buffers

In Protobuf, `.proto` files declare messages with numbered fields and services with methods. Example Inventory contract:

~~~proto
syntax = "proto3";

package shop.inventory.v1;

option java_multiple_files = true;
option java_package = "com.example.shop.inventory.v1";
option java_outer_classname = "InventoryContract";

service InventoryService {
  rpc ReserveStock(ReserveStockRequest)
      returns (ReserveStockResponse);

  rpc GetReservation(GetReservationRequest)
      returns (GetReservationResponse);
}

message StockLine {
  string sku = 1;
  int32 quantity = 2;
}

message ReserveStockRequest {
  string order_id = 1;
  string request_id = 2;
  repeated StockLine lines = 3;
}

enum ReservationStatus {
  RESERVATION_STATUS_UNSPECIFIED = 0;
  RESERVATION_STATUS_RESERVED = 1;
  RESERVATION_STATUS_REJECTED = 2;
}

message ReserveStockResponse {
  ReservationStatus status = 1;
  string reservation_id = 2;
  string reason_code = 3;
}

message GetReservationRequest {
  string reservation_id = 1;
}

message GetReservationResponse {
  string reservation_id = 1;
  string order_id = 2;
  ReservationStatus status = 3;
}
~~~

This is an **illustrative** contract. A production system must specify the uniqueness scope of `request_id`, whether responses need timestamps/expiry/version, how many reservations exist per order, and how `RELEASED`/`EXPIRED` states are modeled.

### Breaking Down Each Part

- **`syntax = "proto3"`**: uses Protobuf 3 syntax.
- **`package shop.inventory.v1`**: logical namespace for messages and services; `v1` denotes contract version 1 per team convention.
- **`java_package`**: Java package for generated code. It does not have to match the `.proto` package.
- **`service InventoryService`**: declares the set of remotely callable methods.
- **`rpc ReserveStock(...) returns (...)`**: a unary method taking one request and returning one response.
- **`message StockLine`**: structured data type exchanged between both sides.
- **`repeated StockLine`**: list of stock line items.
- **Field numbers `1, 2, 3`**: wire-level field identifiers; not cosmetic positions, so they must be carefully managed across versions.
- **Enum value `0 UNSPECIFIED`**: default/unspecified state; consumers must handle missing data or unknown values.

In Java, `protoc` with the gRPC Java plugin generates message builders, base classes for server implementations, and stubs for clients calling `InventoryService`.

## 6. Messages and Schemas: Watch Field Numbers, Types, and Presence

In Protobuf, field numbers are part of the binary contract. Once a schema is published and has consumers, manage changes with the same rigor as a public API.

### Compatibility Principles

1. **Do not change the meaning of an old field** while keeping the same name and field number. Changing from "available quantity" to "reserved quantity" is semantically breaking even though both are `int32`.
2. **Never reuse deleted field numbers.** Use `reserved` to prevent accidental reuse.
3. **Do not arbitrarily change types/encodings.** Some closely related type changes can be wire-compatible under narrow conditions, but require deep understanding and testing; the safer option is usually adding a new field with a new number.
4. **Have conventions for new fields.** Older consumers can generally ignore unknown fields, but a new consumer **requiring** a field that older producers do not send yet breaks concurrent operation.
5. **Distinguish absent from default values.** In proto3, many scalar fields do not track presence in an intuitive nullable-object way. If you need to distinguish "omitted" from "0" or "empty string", consider `optional` fields, `oneof`, or wrappers according to contract needs.
6. **Do not use enum ordinals for arbitrary business logic.** Enum value `0` may appear when a field is missing; consumers must handle unspecified and unknown enum values.
7. **Use contract/version tests** when producers and consumers can deploy independently, especially during rolling deployments.

### Example: Safely Deprecating an Old Field

Suppose the request previously had a `legacy_address` field; when removing it, do not reuse its tag:

~~~proto
message CheckoutRequest {
  string order_id = 1;
  reserved 2;
  reserved "legacy_address";
  string shipping_address_id = 3;
}
~~~

This example shows that field number `2` and the name `legacy_address` are reserved so nobody accidentally redeclares them for another meaning. Before removing a field in practice, you still must verify producers/consumers have migrated; `reserved` **does not by itself guarantee** a safe rollout.

### About JSON Mapping

Protobuf supports JSON mapping, but that does not mean every JSON client can call standard gRPC directly from a browser. Parties must agree on field naming, enum representation, `int64` mapping, and unknown field handling if using a JSON gateway.

## 7. Four gRPC Call Types

gRPC supports four communication patterns, expressed directly in `.proto` syntax.

### 7.1. Unary RPC: One Request, One Response

~~~proto
rpc GetReservation(GetReservationRequest)
    returns (GetReservationResponse);
~~~

**Best for:** reading details, checking preconditions, creating a resource, or executing a command with short expected duration.

**Example:** Ordering queries Inventory for a reservation and receives its current state. Each RPC yields either one result or one gRPC error status.

### 7.2. Server Streaming RPC: One Request, Multiple Response Messages

~~~proto
rpc WatchReservation(WatchReservationRequest)
    returns (stream ReservationUpdate);
~~~

**Best for:** clients tracking progress or receiving multiple results emitted progressively by the server. For example, an internal tool watching reservation updates during an extended process.

The client opens the stream and the server sends messages until completion, cancellation, or error. Never assume a stream lives forever; define reconnection, checkpointing, and policies for duplicate or missed messages.

### 7.3. Client Streaming RPC: Multiple Request Messages, One Final Response

~~~proto
rpc UploadStockChanges(stream StockChange)
    returns (UploadSummary);
~~~

**Best for:** clients sending a sequence of messages in one RPC while the server aggregates/returns a summary when the client finishes sending.

Note: a stream does not automatically provide atomicity across all messages. If the server persisted some changes before the connection dropped, the client must know how to reconcile or rerun safely. For stock mutation operations, appropriate domain transactions/idempotency are required.

### 7.4. Bidirectional Streaming: Both Sides Send Multiple Messages

~~~proto
rpc Synchronize(stream SyncRequest)
    returns (stream SyncResponse);
~~~

Both sides can send messages **independently over time** within the same call. Depending on the application, the server may reply to each request, push periodic updates, or send unpaired messages.

**Best for:** real-time collaboration, device control, bidirectional synchronization, long-lived interactive flows.

**Not suitable by default:** simple CRUD or operations not needing a continuous channel. Streaming increases requirements for lifecycle management, backpressure/flow control, reconnection, timeouts, ordering, and observability.

### Summary

| Type | Client Requests | Server Responses | Common Scenarios |
| --- | --- | --- | --- |
| Unary | 1 message | 1 message | GetOrder, ReserveStock |
| Server streaming | 1 message | Multiple messages | Status tracking, progressively streamed large results |
| Client streaming | Multiple messages | 1 message | Uploading/summarizing many items |
| Bidirectional streaming | Multiple messages | Multiple messages | Synchronization, real-time exchange |

**Do not confuse streaming with durable messaging.** A gRPC stream is generally tied to a live connection/call. If you need long-term event retention, replay for offline consumers, consumer groups, or multi-hour processing, message brokers/logs and appropriate storage serve a different role.

## 8. Walking Through a Unary Call in Detail

When Ordering calls `InventoryService.ReserveStock`, the client typically executes:

~~~text
Service method call
  -> generated stub
  -> Protobuf serialization
  -> gRPC framing + HTTP/2 stream
  -> TLS/HTTP2 network
  -> server gRPC runtime
  -> deserialization + interceptor
  -> service handler
  -> domain logic/database
  -> Protobuf response
  -> gRPC status/trailers
  -> client stub return/exception
~~~

### 8.1. What Does HTTP/2 Provide?

HTTP/2 allows multiple logical streams to share one connection, supporting framing, flow control, headers/trailers, and full-duplex transmission. gRPC leverages these capabilities for unary and streaming calls.

However, **HTTP/2 over TCP does not completely eliminate transport-layer head-of-line blocking** during packet loss, nor does it guarantee lower latency than every HTTP/JSON API. Actual performance depends on request count, payload size, serialization CPU, network, TLS, proxies, and system characteristics.

### 8.2. Responses Carry Data + RPC Status

A Protobuf response may carry `ReservationStatus=REJECTED` due to out-of-stock; that is an expected **business result**. If the server cannot find the queried reservation, it may use gRPC `NOT_FOUND`. If the system is unavailable, it may use `UNAVAILABLE`. Both categories must be handled differently by the client.

**Do not conflate HTTP status with gRPC status.** In standard gRPC, the HTTP/2 layer and gRPC have separate status systems. An apparently successful HTTP connection does not mean the business operation succeeded; gRPC status may carry an error in trailers. Proxies, monitoring, and clients must understand the gRPC protocol rather than inspecting only HTTP status codes.

## 9. Java gRPC Server Example: From Contract to Domain

A project using **grpc-java** has message classes and stubs generated from `.proto` files. The server implements the generated base class. The following sample focuses on the core idea, assuming `OrderReader` and the corresponding `GetOrder` Protobuf definitions exist:

~~~java
import io.grpc.Status;
import io.grpc.stub.StreamObserver;

public final class OrderQueryGrpcService
        extends OrderQueryServiceGrpc.OrderQueryServiceImplBase {

    private final OrderReader reader;

    public OrderQueryGrpcService(OrderReader reader) {
        this.reader = reader;
    }

    @Override
    public void getOrder(
            GetOrderRequest request,
            StreamObserver<GetOrderResponse> observer) {

        if (request.getOrderId().isBlank()) {
            observer.onError(
                Status.INVALID_ARGUMENT
                    .withDescription("order_id is required")
                    .asRuntimeException()
            );
            return;
        }

        try {
            OrderView order = reader.findById(request.getOrderId());

            GetOrderResponse response = GetOrderResponse.newBuilder()
                .setOrderId(order.id())
                .setStatus(order.status())
                .build();

            observer.onNext(response);
            observer.onCompleted();

        } catch (OrderNotFoundException ex) {
            observer.onError(
                Status.NOT_FOUND
                    .withDescription("order not found")
                    .asRuntimeException()
            );
        }
    }
}
~~~

In this example, `OrderReader`, `OrderView`, `OrderNotFoundException`, `OrderQueryServiceGrpc`, `GetOrderRequest`, and `GetOrderResponse` must be defined/generated from your project's contract. Match the status type in `.proto` with the value returned by `order.status()` if using an enum instead of a string.

Key principles:

- **Handlers should not contain all business logic.** They translate Protobuf requests into application-layer commands/queries and map results back to responses.
- **Validation** verifies input validity before calling the domain.
- **Authorization** must exist at the proper boundary, such as service identity and tenant-level order access permissions.
- **`onNext`** sends the response; **`onCompleted`** ends the RPC successfully; **`onError`** terminates with an error. Do not invoke terminal callbacks multiple times or continue sending after termination.
- Never leak full stack traces or sensitive data inside status descriptions sent to clients.
- Have middleware/server handling for unexpected exceptions so internal details are not exposed.

The code above illustrates structure and is not a complete production server with dependency injection, security, telemetry, and thread management.

## 10. Java gRPC Client Example: Stub, Channel, and Deadline

The client uses the generated stub. In this example, the application runs locally and connects directly for learning clarity:

~~~java
import io.grpc.ManagedChannel;
import io.grpc.ManagedChannelBuilder;
import io.grpc.Status;
import io.grpc.StatusRuntimeException;

import java.util.concurrent.TimeUnit;

public final class OrderQueryClientExample {

    public static void main(String[] args) {
        ManagedChannel channel = ManagedChannelBuilder
            .forAddress("localhost", 9090)
            .usePlaintext() // Use only in trusted local environments
            .build();

        try {
            OrderQueryServiceGrpc.OrderQueryServiceBlockingStub stub =
                OrderQueryServiceGrpc.newBlockingStub(channel)
                    .withDeadlineAfter(800, TimeUnit.MILLISECONDS);

            GetOrderRequest request = GetOrderRequest.newBuilder()
                .setOrderId("ORD-1001")
                .build();

            GetOrderResponse response = stub.getOrder(request);
            System.out.println(response.getStatus());

        } catch (StatusRuntimeException ex) {
            if (ex.getStatus().getCode()
                    == Status.Code.DEADLINE_EXCEEDED) {
                System.err.println("Order query deadline exceeded");
            } else {
                System.err.println("RPC failed: "
                    + ex.getStatus().getCode());
            }
        } finally {
            channel.shutdown();
        }
    }
}
~~~

This snippet is a standalone program, so it creates the channel, invokes the RPC, and shuts down. **In long-running server applications**, reuse `ManagedChannel` and manage stubs according to application lifecycle rather than opening a new connection per request. A channel is an abstraction over the target and connection management; it does not necessarily map 1-to-1 to a single TCP socket in every configuration.

Generated APIs, dependency versions, and class names depend on the `.proto` contract and toolchain in use. Examples guide concepts and do not claim specific dependencies or classes exist in a given repository.

### Blocking vs. Asynchronous Stubs

- **Blocking stub** waits synchronously for a unary response; suitable when the execution thread may block within bounds.
- **Async stub** delivers results via callbacks/observers; useful for streaming and non-blocking processing.
- **Future-style stub** helps compose multiple calls and handle asynchronous results depending on the language.

Do not use a blocking stub on an event loop that must never block. In reactive applications, use adapters or non-blocking models suited to the runtime.

## 11. Deadlines, Timeouts, and Cancellation

A **deadline** is the point in time when an RPC is no longer useful to the caller. A client can specify "must complete within 800 ms" using the deadline API. If the deadline expires, the client typically receives `DEADLINE_EXCEEDED`.

Why deadlines are essential:

1. Prevent a slow downstream from holding threads/connections indefinitely.
2. Ensure end-to-end requests do not hang because of one dependent branch.
3. Bound resource consumption across a service chain.
4. Enable controlled fallbacks or "unknown/in-progress" responses.

Example:

~~~text
Client -> Gateway: 1500 ms budget
Gateway -> Ordering: ~1300 ms remaining budget
Ordering -> Inventory: 500 ms deadline
Ordering -> Pricing: 300 ms deadline
Ordering -> Payments: cannot blindly apply a short timeout to monetary outcomes
~~~

**Time budgets** must account for processing and network overhead; never take the full end-to-end timeout and assign it whole to each sequential downstream call. Frameworks may support deadline propagation across services, but applications must verify configuration and actual behavior.

### Timeouts Differ from Business Failures

If `ReserveStock` times out, Inventory may have already committed the reservation while the response was lost. Ordering **must not assume** no reservation was created. Use `requestId`/idempotency keys, lookup APIs by `requestId`/`reservationId`, or reconciliation mechanisms.

For financial operations, timeouts are even riskier: a client calling `ChargePayment` again with a new ID can create a duplicate charge. When the outcome is unclear, query status or retry with the **same operation identity** per the idempotency contract.

### Cancellation Is Not Rollback

A client can cancel an RPC when the user closes the page or a deadline expires. The server should inspect cancellation signals and stop unnecessary work where possible. However, a committed database transaction, a payment request sent to a provider, or an emitted event **is not automatically rolled back** by gRPC client cancellation.

For long-running work, define explicit cancel commands (if permitted by business rules) or compensation workflows instead of relying on connection drops.

## 12. Synchronous Communication and Dependency Chain Risks

Suppose an HTTP request requires:

~~~text
Gateway -> Ordering -> Pricing
                    -> Inventory
                    -> Payments
                    -> Shipping
~~~

Each synchronous call creates a dependency on **availability and latency**. If Ordering waits on Pricing, Inventory, and Payments sequentially, end-to-end latency approximates the sum of all steps plus processing and network overhead.

With deeply nested call chains, one slow downstream service can cascade into upstream request timeouts, exhausted thread pools, and growing connection queues.

### Questions Before Adding an RPC

- Is the result **strictly needed immediately within the customer's request**?
- How fresh does the data need to be for the caller?
- Would one coarser call fit domain boundaries better than ten tiny calls?
- Can background work be offloaded to an event/message broker?
- What will the caller return if downstream exceeds its deadline?
- Could retries cause unwanted side effects?
- Should a projection be read instead of calling multiple contexts per item?
- Can dependency cycles between services be avoided?

For instance, sending a confirmation email should not force an order placement request to wait on SMTP if notifications can run in the background. Conversely, verifying a critical access permission may require synchronous evaluation per security policy.

## 13. Intentional Error and Status Code Handling

gRPC defines standard status codes. Common ones include:

| gRPC Status | Typical Meaning | What Should the Client Do? |
| --- | --- | --- |
| `OK` | RPC completed at protocol level | Still check the business outcome inside the response |
| `INVALID_ARGUMENT` | Invalid request parameters | Fix input; usually do not retry identically |
| `UNAUTHENTICATED` | Missing or invalid credentials | Re-authenticate/refresh token per policy |
| `PERMISSION_DENIED` | Identity known, insufficient privileges | Do not retry blindly; check permissions |
| `NOT_FOUND` | Requested resource not found in valid scope | Handle "not found" per business logic |
| `ALREADY_EXISTS` | Creating an entity that already exists | May be conflict or idempotency replay; follow contract |
| `FAILED_PRECONDITION` | System/business prerequisite not satisfied | Do not treat as transient by default |
| `ABORTED` | Operation aborted due to concurrency/transaction conflict | May retry at a higher level if safe |
| `RESOURCE_EXHAUSTED` | Quota/resource limit exceeded | Backoff, rate limit, shed load |
| `UNAVAILABLE` | Temporarily unreachable or unable to serve | Bounded retry for appropriate operations |
| `DEADLINE_EXCEEDED` | Timeout reached | Server outcome may be unknown; reconcile |
| `CANCELLED` | RPC cancelled | Distinguish client cancellation from business state |
| `INTERNAL` | Internal failure or broken technical invariant | Alert/investigate; do not retry infinitely |
| `UNKNOWN` | Indeterminate failure | Record telemetry and investigate root cause |
| `UNIMPLEMENTED` | Method/operation not implemented | Check contract/version/deployment |

**There is no single retry policy for all statuses.** For example, `UNAVAILABLE` on a read query may allow short-term retries; `UNAVAILABLE` after `ChargePayment` carries the risk that the external charge succeeded. `DEADLINE_EXCEEDED` in particular must be treated as **outcome unknown** whenever side effects exist.

### Domain Errors vs. Transport Errors

For instance, Inventory may return:

~~~json
{
  "status": "RESERVATION_STATUS_REJECTED",
  "reason_code": "INSUFFICIENT_STOCK"
}
~~~

This is an expected outcome of the reserve command. For a request missing `orderId`, the server uses `INVALID_ARGUMENT`. When the database is temporarily unreachable, it may return `UNAVAILABLE`. In practice, some teams use richer gRPC error details or domain-specific error models. The key is that the contract explicitly defines **which errors belong to the business flow and which are RPC/transport errors**, so consumers never guess meaning from free-form description strings.

## 14. Retries, Backoff, Idempotency, and Retry Storms

A request sent to a server may fail before execution, during processing, or after committing but before the response reaches the client. The client cannot always distinguish these three cases.

### 14.1. Bounded Retries

A retry policy for safe operations typically caps attempt count, total elapsed time, and uses backoff with jitter to prevent synchronized retries across clients.

~~~text
Attempt 1 -> UNAVAILABLE
Wait (backoff + jitter)
Attempt 2 -> UNAVAILABLE
Wait longer
Attempt 3 -> OK
Stop
~~~

This example only illustrates how a flow may recover. Real retry policies must also respect remaining deadlines and operation semantics.

### 14.2. Deduplicating Commands with Side Effects

For `ReserveStock`, Ordering sends:

~~~text
orderId   = ORD-1001
requestId = reserve-ORD-1001-v1
lines     = [SKU-BOOK-01 x 2]
~~~

Inventory must store the operation identity and result within a **stable scope**, protected by transactions, unique constraints, or equivalent atomic mechanisms. If the request arrives twice with the same `requestId` and same payload, the outcome should resolve to the **same reservation** instead of reserving stock twice.

If the same `requestId` arrives with a different payload, clear conflict rules must apply. Idempotency keys must be retained long enough to cover retry lifecycles and reconciliation, not just in a single instance's local cache.

### 14.3. Beware Multi-Layer Retries

If the gateway retries 3 times, Ordering retries 3 times, and the Inventory client retries 3 times, request volume can multiply far beyond expectations. Designate **one or a few layers** responsible for retries, cap end-to-end retry budgets, and protect downstream services with rate limits, circuit breakers, and bulkheads.

**Retries cannot fix business errors** like insufficient stock or missing permissions. Aggressive retries can also turn a minor blip into a major overload outage.

## 15. Finding the Right Instance: Name Resolution and Load Balancing

A gRPC client typically calls a **logical target** such as `inventory-service.internal:9090`. That target may represent multiple running instances.

~~~mermaid
flowchart LR
    O[Ordering Service] --> C[gRPC Channel / Stub]
    C --> R[Resolver / Service Discovery]
    R --> A[Inventory A]
    R --> B[Inventory B]
    R --> D[Inventory C]
~~~

The diagram illustrates logical relationships; actual request paths depend on client-side policies, proxies, or a service mesh. The resolver does not necessarily sit on the data path of every request.

Common options:

- **Proxy/server-side balancing:** the gRPC client connects through a proxy/Envoy/ingress or managed service address; the proxy selects the backend.
- **Client-side balancing:** the resolver returns instance addresses and the gRPC client applies a policy such as round-robin when supported and configured.
- **Kubernetes Service:** provides stable DNS names and routing layers; connection/HTTP/2 distribution behavior must be well understood, especially when long-lived connections are maintained.

**Note on long-lived connections:** a single HTTP/2 connection from a client to a virtual IP/proxy may get pinned to one backend depending on infrastructure. This can cause uneven request distribution across pods unless a gRPC-aware proxy or client-side load balancing is used. Do not assume adding replicas immediately spreads load evenly.

### Health and Readiness

A running process does not mean an instance is ready to serve RPCs. Readiness/health policies are essential; the gRPC Health Checking Protocol is one option for reporting server serving status. Kubernetes also provides appropriate probes. Liveness and readiness serve different purposes; never let a temporary downstream failure trigger mass restarts of all upstream instances.

### Connections and Channels

- Reuse managed channels rather than creating a new channel per request.
- Configure connection limits, concurrent streams, and max message sizes as needed.
- Understand idle timeouts, keepalives, proxies/nginx/service meshes, and load balancers in use.
- Avoid sending aggressive keepalive pings to servers/proxies that reject them; connections may be forcibly closed.
- Gracefully shut down channels during application termination.

## 16. Metadata, Interceptors, and Cross-Service Context Propagation

Beyond the Protobuf payload, gRPC supports metadata on requests and responses. Metadata is commonly used for:

- Authorization credentials or service identities.
- Trace context and correlation ID/request ID.
- Locale or regional data requirements when defined in the contract.
- Application-level idempotency keys per policy.
- Routing hints or feature/capability versions when needed.

### Conceptual Example

~~~text
RPC: InventoryService/ReserveStock
Metadata:
  authorization: Bearer <short-lived-service-token>
  x-correlation-id: checkout-1001
  x-request-id: reserve-ORD-1001-v1
Payload:
  order_id: ORD-1001
  request_id: reserve-ORD-1001-v1
  lines: ...
~~~

In real systems, never log raw token values. Credentials in examples are placeholders; any connection carrying credentials must use secure transport.

**Interceptors** centralize cross-cutting concerns such as authentication, tracing, metrics, redacted logging, and shared policies. However, **business rules** such as "in which state an order may be cancelled" must still be enforced at the domain/application boundary. An interceptor knowing `userId` does not automatically authorize that user to view every `orderId`.

### Correlation and Tracing

- **`traceId`/`spanId`:** identifies calls within a distributed trace.
- **`correlationId`:** links activities across a single business journey, which may span multiple traces.
- **`requestId`/`idempotencyKey`:** identifies an operation for deduplication.

These identifiers have distinct roles. Never treat a trace ID as an idempotency key if tracing generates a new ID on every retry.

## 17. Securing gRPC Between Services

gRPC typically runs inside internal networks, but "internal" does not automatically mean trusted. Evaluate the following options:

### 17.1. TLS and mTLS

- **TLS** encrypts the connection and lets clients verify server identity via certificates.
- **Mutual TLS (mTLS)** enables both sides to authenticate each other at the transport layer.
- **Plaintext** should only be used in controlled local/test environments; never send secret tokens over unencrypted connections.

A service mesh can manage mTLS, rotation, and workload policies, though you must still understand boundaries and avoid pushing all business authorization down to the network layer.

### 17.2. Authentication

A server can authenticate clients via mTLS-bound identities, bearer tokens, workload identities, or another agreed mechanism. Payload fields like `orderId` or `customerId` **are not proof of authorization**.

### 17.3. Authorization

Inventory may permit Ordering to invoke `ReserveStock` while forbidding arbitrary services from adjusting stock. Payment Service may allow certain callers to create payment attempts while restricting refunds. Specify permissions by service identity, tenant, and operation.

### 17.4. Protecting Messages and Logs

- Bound maximum message sizes to prevent memory abuse.
- Validate strings, quantities, enums, and business values before processing.
- Never log payment tokens, sensitive user data, or authorization headers.
- Monitor auth failures, TLS handshake errors, permission denials, and anomalous traffic.
- Support key/certificate rotation and trust updates while multiple versions run concurrently.

## 18. gRPC vs. HTTP/JSON: Choosing the Right Tool for the Problem

| Criterion | Standard gRPC | HTTP API + JSON |
| --- | --- | --- |
| Contract | `.proto`, schemas, and generated stubs | OpenAPI/JSON Schema or other API contracts |
| Common payload format | Binary Protobuf | Textual JSON |
| Common transport | HTTP/2 | HTTP/1.1 or HTTP/2 depending on setup |
| Streaming | Framework-level support for 4 RPC modes | Can use streaming/SSE/WebSocket/custom HTTP |
| Multi-language clients | Stubs/models generated from `.proto` | Many SDKs/generators; easy to invoke manually |
| Direct browser calls | Standard gRPC does not fit browser APIs directly; usually needs gRPC-Web/gateway | Ubiquitous via `fetch` and web tooling |
| Manual inspection | Requires gRPC/Protobuf-aware tools | Easy to inspect/curl/debug with JSON |
| Payload efficiency | Can be efficient for small, high-frequency messages | Easy to use; encoding cost may be higher depending on case |
| Contract evolution | Manage field numbers, schemas, and versions | Manage fields, media types, versions, compatibility |
| Network failure risk | Yes | Yes |

**Do not claim gRPC is always faster than REST.** Benchmark your actual workload, serialization, message sizes, connection counts, HTTP/2 configuration, network RTT, TLS, proxies, and resource constraints. For low-traffic endpoints, small payloads, or broad web integrations, gRPC's benefits may not outweigh its operational overhead.

### When gRPC Often Fits Well

- Internal service-to-service communication with strict contracts across multiple languages.
- Need for typed stubs and well-defined API boundaries.
- Relatively high request throughput or binary payloads verified via benchmarks.
- Real-time streaming flows driven by business requirements.
- Team capability to manage Protobuf schemas, code generation, service discovery, observability, and security.

### When HTTP/JSON May Be Better

- Public APIs for partners or browsers.
- Teams or operational tools needing quick inspection and testing with `curl`.
- Simple, low-frequency integrations not needing streaming or dedicated typed clients.
- Proxy/API gateway infrastructure lacking full gRPC support.
- Desire to leverage resource-oriented HTTP caching, semantics, and ecosystem tooling.

An architecture can combine approaches: **Public HTTP/JSON at the Gateway**, **internal gRPC** between services, and a **message broker** for asynchronous tasks. Using multiple protocols should have clear justification rather than forcing every problem onto one transport.

## 19. Browsers, gRPC-Web, and API Gateways

Browsers typically do not expose full low-level HTTP/2 features required by standard gRPC (especially trailer/stream control as expected by standard gRPC runtimes). Consequently, web applications usually:

1. Call HTTP/JSON to a Backend for Frontend (BFF) or API Gateway, which calls internal gRPC; or
2. Use **gRPC-Web** in the browser with a proxy/adapter translating between gRPC-Web and standard gRPC.

~~~mermaid
flowchart LR
    W[Browser] --> H[HTTP JSON / gRPC-Web]
    H --> G[Gateway / BFF / Proxy]
    G -->|gRPC| O[Order Service]
    G -->|gRPC| I[Inventory Service]
~~~

gRPC-Web differs from standard gRPC depending on version and transport, particularly regarding browser streaming modes. Do not assume a browser client can use bidirectional streaming identically to a backend service; verify actual client/proxy support.

Gateways can translate gRPC responses to HTTP statuses/JSON for external APIs. Standardize status mappings, error structures, authorization, deadlines, and trace context propagation across that boundary.

## 20. Version Compatibility, Schema Registries, and Independent Deployment

A Microservice may be upgraded ahead of its consumers. For instance, Inventory v2 is deployed while Ordering v1 is still running. This requires contracts across versions to remain compatible long enough.

### 20.1. Additive Changes First

The safe pattern is usually **expand–migrate–contract**:

1. Producer supports new fields/methods without breaking old fields/methods.
2. New consumers adopt new capabilities using appropriate feature/version strategies.
3. Monitor active consumer versions and contract test results.
4. Remove old contract elements only after confirming no dependent consumers remain and following a clear deprecation schedule.

### 20.2. Do Not Change Field Numbers on Pure Renames

Protobuf relies on field numbers and wire types on the wire. Renaming a field while preserving its number may avoid breaking binary decoding under certain conditions, yet it still affects generated code, JSON mapping, documentation, reflection, and developers. Therefore, **wire compatibility does not imply source/API compatibility for every client**.

### 20.3. When to Introduce a New Package Version

If major semantic shifts or incompatible shapes are unavoidable, publish a new package such as `shop.inventory.v2` and run it alongside `v1` during migration. Do not bump versions for every minor change, yet never disguise breaking changes by reusing old tags.

### 20.4. Contract Tests and Coexisting Versions

Verify at minimum:

- Can Ordering v1 call Inventory v2 during a rolling deployment?
- Does Inventory v1 still understand requests from Ordering v2?
- Could new enum values be mishandled by older consumers?
- Could missing/optional old fields alter business decisions?
- Does new authorization/metadata unexpectedly reject older clients?
- Do proxies/gateways route the updated method paths and packages properly?
- For streams, do older clients handle termination, errors, and reconnection properly?

A `.proto` file compiling cleanly does not prove business usage is compatible.

## 21. Observing and Operating gRPC

To understand why checkout is slow, you need to see which services a request traverses and how long each RPC takes. Instrumentation can be implemented via OpenTelemetry, interceptors/middleware, and proxy/service mesh capabilities.

| Signal Group | Examples | Meaning |
| --- | --- | --- |
| Latency | p50/p95/p99 for `InventoryService/ReserveStock` | Detect slow downstream services |
| Error rate | Rates of `DEADLINE_EXCEEDED`, `UNAVAILABLE`, `INTERNAL` | Distinguish network/dependency/logic errors |
| Throughput | RPC/s by method and service | Observe traffic load |
| Saturation | Active streams, CPU, thread pools, connection pools | Identify resource bottlenecks |
| Retries | Retry count, backoff, retry budget consumption | Prevent retry storms |
| Security | Auth failures, permission denied, TLS errors | Audit access behavior |
| Streaming | Stream duration, messages per stream, cancellations | Detect stuck or aborted streams |
| Backend | DB latency, transaction conflicts, queue lag | Failures behind the handler |
| Tracing | `traceId`, spans, peer service, method | Reconstruct full request journeys |

Example structured log:

~~~text
service=ordering operation=checkout orderId=ORD-1001
rpc.service=shop.inventory.v1.InventoryService
rpc.method=ReserveStock
rpc.status=OK duration_ms=42
correlationId=checkout-1001
~~~

If RPC status is `OK` while the business result is `REJECTED` due to out-of-stock, business metrics must be separated from technical status metrics. You cannot conclude "100% checkout success" merely from 100% RPC `OK`.

### Avoid Unbounded Cardinality

Do not put `orderId`, `userId`, `requestId`, or tokens directly as **labels** on general metrics that generate huge numbers of time series. Those IDs belong in protected logs/traces. Metric labels should favor bounded dimensions like service, method, status, environment, and version.

### Tracing Across RPCs

Callers should propagate trace context using the mechanism supported by their framework/instrumentation. When a request flows from Gateway through Ordering to Inventory, traces reveal time spent at each hop. For multi-minute Sagas, use `correlationId` to link multiple traces rather than forcing the entire lifecycle into a single gigantic trace.

## 22. Common Implementation Mistakes

### Mistake 1 — Missing Deadlines

**Symptom:** When Inventory slows down, Ordering threads stay blocked, queued requests climb, and gateway timeouts cascade.

**Fix:** Set use-case deadlines, bound concurrency, add metrics, and define appropriate fallbacks.

### Mistake 2 — Retrying Every Error Automatically

**Symptom:** `ReserveStock` or `ChargePayment` commands create duplicate side effects on timeouts.

**Fix:** Distinguish transient errors, business rejections, and unknown outcomes; enforce idempotency keys and reconciliation rules before retrying.

### Mistake 3 — Creating a Channel per Request

**Symptom:** Excessive TLS handshakes, sockets, CPU, and connection resources wasted.

**Fix:** Reuse `ManagedChannel` across the application lifecycle, managing shutdown and resource limits.

### Mistake 4 — Chatty, Overly Granular RPCs

**Symptom:** Service A makes 100 RPCs to fetch 100 small items instead of an appropriate query, spiking latency.

**Fix:** Design operations around business boundaries, consider batch APIs or read models; never expose one RPC method per Java getter.

### Mistake 5 — Treating a gRPC Stream as an Event Store

**Symptom:** When a client disconnects, event history is lost and cannot be replayed.

**Fix:** Use a durable broker/log/storage when persistence, replay, and offline consumers are required; a gRPC stream is only a live communication channel.

### Mistake 6 — Ignoring Schema Compatibility

**Symptom:** Producer changes a field number or semantics; consumers decode garbage or crash upon deployment.

**Fix:** Treat `.proto` files as formal contracts with contract tests, versioning, and deprecation workflows.

### Mistake 7 — Treating gRPC Status as Final Business Outcome

**Symptom:** `ReserveStock` returns RPC `OK` with response `REJECTED`; Ordering still marks stock as reserved.

**Fix:** Inspect both gRPC status and domain result. Clearly specify which outcomes represent expected business rejections.

### Mistake 8 — Forgetting Service-to-Service Auth

**Symptom:** Any workload in the cluster can invoke refund methods or read another tenant's orders.

**Fix:** Enforce TLS/mTLS/service identity and operation/data-scoped authorization; never trust internal IPs alone.

### Mistake 9 — Assuming Adding Replicas Always Balances Traffic

**Symptom:** One pod is overloaded while others sit idle due to long-lived HTTP/2 connections or improper LB policies.

**Fix:** Inspect resolvers, proxies, balancing policies, connection reuse, endpoint health, and active stream counts.

### Mistake 10 — Treating Deadline Cancellation as Rollback

**Symptom:** Caller cancels a payment request, but the server already committed before receiving cancellation, leaving business state misunderstood.

**Fix:** Persist operation state durably, assign operation identities, reconcile, and compensate at the domain level.

## 23. Step-by-Step Java and Microservices Lab

Exercise: build two minimal applications, **Ordering Client** and **Inventory Server**. Focus on interfaces, transport, and error handling; you may use one repository with two independent modules.

### Step 1 — Write the Contract

Create `inventory.proto` with `ReserveStock` and `GetReservation` as in the example. Specify:

~~~text
ReserveStock
  order_id: non-empty
  request_id: stable idempotency key
  lines: at least one line, each quantity > 0

Response
  RESERVED: includes reservation_id
  REJECTED: includes business reason_code
~~~

Choose a Java package and schema management approach so both apps generate compatible stubs from the same contract version. Do not copy-paste message definitions manually and risk diverging field numbers.

### Step 2 — Generate Code

Use `protoc` and `grpc-java` codegen to generate message classes and `InventoryServiceGrpc`. If using Gradle, configure a suitable Protobuf Gradle plugin; dependencies should include Protobuf runtime and gRPC runtime/stubs matching your build setup.

Do not arbitrarily pin unverified library versions here; a real project should use a tested version set. What matters is observing that **client and server code are generated from the exact same contract**.

### Step 3 — Implement the Handler in Inventory

Handler responsibilities:

1. Receive the Protobuf request and validate parameters.
2. Convert the request into an internal `ReserveStockCommand`.
3. Invoke `InventoryApplicationService`.
4. Use a local transaction to check quantities and reserve stock.
5. Return `RESERVED` or `REJECTED` per contract.
6. Map technical errors to the proper gRPC status codes.

Never mutate inventory inside callbacks without a transaction, and do not rely solely on `synchronized` across multiple instances.

### Step 4 — Implement the Ordering Client

Ordering creates its channel/stub once for the application lifecycle, sets appropriate deadlines, and sends `ReserveStock` with the same `request_id` on retries. Upon receiving results:

- `RESERVED`: store `reservationId` and continue workflow.
- `REJECTED`: report out-of-stock, do not charge payment.
- `UNAVAILABLE`: apply bounded retry if allowed by contract and deadline.
- `DEADLINE_EXCEEDED`: look up the result for `request_id` before deciding to resend or cancel.
- `INVALID_ARGUMENT`: handle data error, do not retry verbatim.

### Step 5 — Observe with Logs and Tracing

Add `correlationId`, service/method, status, and latency. Strip credentials from all logs. Send a few requests and verify a trace sequence like:

~~~text
Ordering: order=ORD-1001 requestId=resv-1 calling ReserveStock
Inventory: requestId=resv-1 valid qty=2
Inventory: reservation RES-1 committed
Ordering: requestId=resv-1 status=RESERVED reservation=RES-1
~~~

### Step 6 — Inject Controlled Faults

In a test environment:

1. Have Inventory return transient `UNAVAILABLE` before processing.
2. Make Inventory process slower than the deadline.
3. Have Inventory commit a reservation and block the response.
4. Resend the same `request_id` twice.
5. Have two clients simultaneously reserve the last unit in stock.
6. Stop one Inventory replica while requests are in flight.

Expected outcomes: **no duplicate reservations**, no overselling, timeouts are not treated as failure proof, and logs/metrics suffice to determine state.

### Step 7 — Evolve the Contract Controlledly

Add an optional field like `warehouse_id` with a new field number. Test old-client/new-server and new-client/old-server pairs per policy. Then try changing the meaning of an existing field and explain why that is a breaking change even though `.proto` still compiles.

### Step 8 — Evaluate the Architecture

Ask whether `ReserveStock` truly needs to return its result synchronously inside the request. If reserving stock requires a long wait, describe an asynchronous command/event approach and how the UI queries final state. This exercise highlights that **choosing RPC vs. messaging is a business-flow decision**, not merely swapping libraries.

## 24. Case Studies and Self-Check Questions

### Scenario A: Placing an Order Across Three Services

Ordering calls Pricing, Inventory, and Payments sequentially. Pricing takes 250 ms, Inventory takes 700 ms, and Payments takes 900 ms; ignore other overhead. Gateway only grants 1,200 ms for the whole request. Explain why "giving each RPC a 1,200 ms deadline" is flawed and describe an alternative workflow organization.

**Hint:** cumulative latency can exceed the budget even when every individual call stays below 1,200 ms. Long steps can be moved into a Saga returning an in-progress status; deadlines must account for remaining budget.

### Scenario B: Retry After Lost Response

Inventory receives `ReserveStock`, persists the reservation, and the connection drops before sending the response. The client receives `DEADLINE_EXCEEDED`. Design `request_id`, `GetReservationByRequestId`, or reconciliation to avoid reserving stock a second time.

**Hint:** the same operation identity must resolve to one business outcome, enforced via transactions/unique constraints.

### Scenario C: Changing a Field Number

Version v1 has `quantity = 2` in `StockLine`. The Inventory team wants to move `quantity` to field number 4 while still calling it v1. What happens to older consumers? What is a safer evolution path?

**Hint:** field numbers are part of the wire format; changing the number causes older consumers to miss the value and fall back to defaults. Keep the old field or follow a formal schema/version migration path.

### Scenario D: Only One Instance Receives Traffic

Inventory scales from 1 to 5 pods, yet the gRPC client keeps sending most requests to a single pod. Explain the roles of long-lived HTTP/2 connections, Kubernetes Service, client-side LB, and gRPC-aware proxies.

**Hint:** adding replicas only adds potential capacity; backend/connection selection mechanisms determine whether traffic is actually distributed.

### Scenario E: Authorization Failure

Ordering has no permission to call `RefundPayment`, yet the network allows reaching Payments. How should the server respond?

**Hint:** authenticate service identity and enforce operation-level authorization; return `PERMISSION_DENIED` when authenticated but unauthorized. Never treat an "internal" network as authorization.

### Scenario F: Interrupted Stream

A client watches `WatchReservation` over server streaming and loses connectivity after 20 updates. Upon reconnecting, what must the client do to obtain accurate state?

**Hint:** streams do not guarantee replay; you need snapshot APIs, sequences/checkpoints, and policies to ignore duplicate/out-of-order updates; durable history must be stored outside the stream.

### Scenario G: Status OK Despite Business Rejection

`ReserveStock` returns RPC `OK` with response `status=REJECTED`. Ordering transitions the Order to `STOCK_RESERVED`. What bug is this?

**Hint:** the caller checked transport status without inspecting the domain result; contracts must define valid rejection outcomes clearly.

### Self-Check Questions

1. What is the primary difference between an in-process function call and an RPC?
2. Is RPC a concept or a product? Which category does gRPC belong to?
3. How do `.proto` files and generated stubs help multi-language teams?
4. Why must field numbers in Protobuf be protected during schema changes?
5. How does gRPC streaming differ from a durable event log/broker?
6. Does `DEADLINE_EXCEEDED` prove the server did not commit?
7. Why does every side-effecting command need a stable identity/idempotency key?
8. How does `UNAUTHENTICATED` differ from `PERMISSION_DENIED`?
9. Can standard gRPC be called directly from a browser without additional conditions?
10. When should you choose unary gRPC, and when should you switch to an asynchronous workflow?
11. Does a single channel to a service name guarantee traffic is balanced across all instances?
12. Why is an RPC `OK` metric insufficient to conclude business success?
13. Why does both client and server compiling the new `.proto` not prove semantic compatibility?
14. Which context values should be propagated across hops without leaking credentials into logs?
15. Does gRPC automatically solve cross-database transactions, Sagas, or consistency?

## 25. RPC Design Checklist for Microservices

Before adding a new RPC method, document the following items in the API specification:

| Item | Decision Needed |
| --- | --- |
| Business boundary | Which service owns the operation, data, and invariants? |
| `.proto` contract | Package, service, method, request/response, enums, field numbers |
| Semantics | Is the operation a query, side-effecting command, or stream? |
| Input validation | Required/optional fields, data bounds, payload limits |
| Business result | Valid outcomes, rejections, and reason codes |
| Error mapping | gRPC status codes and richer error details if used |
| Deadline | Allowed duration and how remaining budget is propagated |
| Retry | Which errors retry, at which layer, max attempts, backoff, and jitter |
| Idempotency | Key, scope, retention TTL, conflict handling |
| Concurrency | Transactions, unique constraints, versions/invariants |
| Auth | Service identity, TLS/mTLS, method/tenant permissions |
| Routing | Resolver, service discovery, LB, health checks |
| Lifecycle | Channel reuse, shutdown, cancellation, resource limits |
| Compatibility | Schema version, consumer tests, rollout/deprecation |
| Observability | RPC latency/status, tracing, domain metrics |
| Recovery | Reconciliation on timeout, duplicate event handling, manual review |
| Fallback | When downstream is unavailable, what does the client return? |
| Asynchronous alternative | Would an event/queue fit better than waiting on RPC? |

This is a design checklist; each project can expand it based on business criticality.

## 26. Key Takeaways

**RPC** describes a paradigm for invoking remote operations; **gRPC** provides a framework, Protobuf contracts, multi-language stubs, and HTTP/2 transport for unary and streaming calls. Its major benefit is **strongly typed, contract-driven service-to-service communication**, though system correctness still depends on domain design and fault tolerance.

When building Microservices, do not merely ask "is gRPC faster than REST?". Ask: which context owns this operation, what data is needed immediately, what happens if the network times out, could retries duplicate side effects, are old and new versions compatible, and is a synchronous call lengthening the dependency chain too far? Establish clear contracts, pick sensible deadlines, protect idempotency, enforce auth, monitor latency, and prepare recovery paths for ambiguous outcomes. That is the foundation for using gRPC effectively in distributed systems.
