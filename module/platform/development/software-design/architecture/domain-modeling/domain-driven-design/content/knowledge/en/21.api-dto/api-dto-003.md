# Designing Action-Oriented APIs Instead of Exposing Model Setters

In Domain-Driven Design (DDD), an API is the boundary through which users or other systems request a business capability. Therefore, the API should express what the caller wants to achieve, such as placing an order, confirming an order, cancelling an order, approving a request, or issuing a refund. An API should not accidentally turn the internal structure of the Domain Model into a set of public setters for clients to mutate state directly.

For example, instead of letting a client send a `PATCH` to directly set an order's status to `CONFIRMED`, the API can provide an order confirmation action. Application receives the request, loads the Order Aggregate, calls the `confirm()` behavior, saves the change, and returns the result. The Aggregate itself checks whether the order is eligible for confirmation. The client only requests an action; it does not decide how internal state is assigned.

Action-oriented design does not mean every API must become arbitrary RPC. You can preserve HTTP's resource-oriented structure, using `POST` on an action resource or sub-resource when representing business state transitions. For data that can genuinely be edited independently, `PUT` or `PATCH` remains appropriate. What should be avoided is mechanically mapping every setter on the model into a public endpoint.

## 1. An API Is a Contract of Business Capabilities

A good API answers three questions:

- What can the caller ask the system to do?
- What conditions determine whether the request is accepted?
- What outcome is returned after the system processes it?

These questions tie the API to use cases and business language. For example, in a sales Bounded Context:

| Caller's Intent | API Action That Can Be Expressed |
|---|---|
| Create an order | Place order |
| Finalize a draft order | Confirm order |
| Stop processing an undelivered order | Cancel order |
| Record that an order was handed over for shipping | Mark as shipped |
| Return a collected payment | Refund |
| Approve a request | Approve request |

Action names should use terminology shared by domain experts and the development team. If the business calls it confirming an order, the API should express `confirm order` rather than `update status`.

### 1.1. The API Is Not a Mirror of the Domain Model

A Domain Model may have dozens of internal methods to protect invariants, perform calculations, or coordinate objects. Not every method is a capability that should be exposed to callers.

For example, `Order` might have methods like:

- `addLine()`
- `removeLine()`
- `recalculateSubtotal()`
- `changeStatusInternally()`
- `confirm()`
- `cancel()`

A public API should not automatically create an endpoint for every method. It should expose only the actions that actors or integrating systems actually need to request. Some methods are purely internal implementation details inside the Aggregate.

### 1.2. Actions Express Intent; Setters Only Express Manipulation

Compare:

| Setter-Based API | Business-Intent API |
|---|---|
| `PATCH /orders/123` with `status=CONFIRMED` | `POST /orders/123/confirmations` |
| `PATCH /orders/123` with `status=CANCELLED` | `POST /orders/123/cancellations` |
| `PATCH /loan-requests/456` with `approved=true` | `POST /loan-requests/456/approvals` |
| `PATCH /shipments/789` with `delivered=true` | `POST /shipments/789/delivery-confirmations` |

In the right column, the caller requests an action. The system can reject it if conditions are invalid and can record the actor, timestamp, reason, or business event.

## 2. Why Model Setters Should Not Be Exposed

A setter typically changes a single attribute. However, a business state transition usually involves multiple conditions, multiple attributes, and meaningful side effects.

For example, confirming an order might require:

- The order is in `DRAFT` status.
- The order has at least one valid line item.
- Prices and sales terms have been finalized.
- Inventory has been reserved or the reservation process succeeded.
- The actor has permission to confirm.

Upon successful confirmation, the system may:

- Transition the order status.
- Record the confirmation timestamp.
- Store the confirming user.
- Record an `OrderConfirmed` Domain Event.
- Trigger payment or downstream fulfillment steps.

A request setting `status=CONFIRMED` fails to express these conditions and outcomes.

### 2.1. Public Setters Easily Break Invariants

Suppose the Aggregate has:

~~~java
public void setStatus(OrderStatus status) {
    this.status = status;
}
~~~

If the API or Application calls this setter directly, any flow can set an Order to `CONFIRMED`, `SHIPPED`, or `CANCELLED` without passing through the corresponding rules.

Instead, the Aggregate provides meaningful behavior:

~~~java
public void confirm() {
    if (status != OrderStatus.DRAFT) {
        throw new OrderCannotBeConfirmed(status);
    }
    if (lines.isEmpty()) {
        throw new EmptyOrderCannotBeConfirmed();
    }

    status = OrderStatus.CONFIRMED;
    confirmedAt = clock.instant();
    raise(new OrderConfirmed(id, confirmedAt));
}
~~~

This behavior checks conditions, changes state, records the timestamp, and emits a domain event. Those details are protected inside the Aggregate Root.

### 2.2. Setters Expose Storage Structure

If an API is designed around individual Entity fields, clients become coupled to internal property names and structures. When the Domain evolves from a simple status to a state machine or multiple Value Objects, the API may be forced to change as well.

A use-case-oriented API keeps the contract more stable because it expresses business intent. Internally, the Domain can change how it implements that behavior as long as the public behavior and outcomes remain faithful to the commitment.

### 2.3. Setters Create Mass Assignment Risks

If a request is bound directly to an Entity or an overly broad DTO, callers may submit fields the endpoint never intended to allow changing, such as:

- `status`
- `approvedBy`
- `discountRate`
- `totalAmount`
- `paymentState`
- `internalNote`

The API should use a request DTO containing only data the caller is authorized to supply. System-decided values must come from trusted sources or be calculated within the Domain.

## 3. Resource-Oriented APIs Can Still Express Actions

Action-oriented design does not require abandoning REST. HTTP provides methods and resources to express operations. You can choose a consistent routing convention.

### 3.1. Sub-Resources Representing Action Outcomes

A common approach is creating a sub-resource representing the action or its outcome:

~~~http
POST /orders/123/confirmations
POST /orders/123/cancellations
POST /loan-requests/456/approvals
POST /shipments/789/delivery-confirmations
~~~

For instance, `POST /orders/123/confirmations` can create a confirmation record or a processed confirmation request. This fits well when the action carries its own data—such as reason, actor, timestamp, or an outcome that needs to be queried.

### 3.2. Explicit Action Endpoints

Some APIs choose routes that directly express the verb:

~~~http
POST /orders/123/confirm
POST /orders/123/cancel
POST /loan-requests/456/approve
~~~

This style is easy to read and fits command-heavy APIs. It still uses the HTTP method appropriately: `POST` asks the server to perform an action.

### 3.3. Choose a Consistent Convention

No single URL pattern fits every organization. Choose a consistent representation across the API and consider:

- Does the action create a distinct outcome resource?
- Is there a need to query the history or processing status of the action?
- Does the action have its own input data?
- Can it complete synchronously within the request, or does it need asynchronous processing?
- What resource conventions does the existing API already use?

Avoid arbitrary routes like `/doConfirmOrder` or `/changeStatusToConfirmed`. Route names should be stable, intuitive, and tied to resources or use cases.

## 4. Distinguishing Attribute Updates from Business State Transitions

Not every `PATCH` is wrong. Some attributes genuinely can be edited independently, such as display names, delivery notes, or a delivery address during a specific phase.

The distinction lies in whether changing the field carries its own business meaning and requires protecting preconditions.

| Change | Typical Appropriate API |
|---|---|
| Edit profile display name | `PATCH /customers/123` |
| Change delivery address while order is draft | `PATCH /orders/123/delivery-address` |
| Confirm order | `POST /orders/123/confirmations` |
| Cancel order with reason | `POST /orders/123/cancellations` |
| Approve loan | `POST /loan-requests/456/approvals` |
| Record delivery completed | `POST /shipments/789/delivery-confirmations` |

### 4.1. PUT and PATCH Still Have Their Place

- `PUT` generally replaces the entire representation of a resource according to the API contract.
- `PATCH` generally applies a partial modification to a resource.
- `POST` generally creates a resource or requests the execution of an action.

HTTP methods have distinct semantics. Do not use `PUT`/`PATCH` as a shortcut to bypass domain rules. If a change triggers a state machine transition, consider a named use case.

### 4.2. Field Updates Still Need Domain Behavior

Even when an API allows `PATCH` on a field, Application should not call arbitrary setters if that change is subject to business conditions.

Example:

~~~java
public void changeDeliveryAddress(Address newAddress) {
    if (status != OrderStatus.DRAFT) {
        throw new AddressCannotBeChangedAfterConfirmation();
    }
    deliveryAddress = Objects.requireNonNull(newAddress);
}
~~~

`PATCH /orders/123/delivery-address` can invoke the `ChangeOrderDeliveryAddress` use case. Application loads the Order, converts the DTO into an `Address` Value Object, calls `changeDeliveryAddress()`, and saves the Aggregate. The rule still lives in the Domain.

## 5. Modeling State Transitions Inside the Aggregate

An Aggregate typically has a lifecycle or state machine. Not every state can transition to every other state.

Example:

~~~mermaid
flowchart TD
    DRAFT -->|confirm| CONFIRMED
    DRAFT -->|cancel| CANCELLED
    CONFIRMED -->|cancel, if allowed| CANCELLED
    CONFIRMED -->|ship| SHIPPED
    SHIPPED -->|deliver| DELIVERED
~~~

The Aggregate Root is where valid state transitions are protected:

~~~java
public void ship(ShipmentId shipmentId) {
    if (status != OrderStatus.CONFIRMED) {
        throw new OrderCannotBeShipped(status);
    }
    this.shipmentId = Objects.requireNonNull(shipmentId);
    this.status = OrderStatus.SHIPPED;
    raise(new OrderShipped(id, shipmentId));
}
~~~

Do not let clients send `PATCH status=SHIPPED`. The client requests marking the order as shipped or confirming handover; the system checks conditions and executes the behavior.

### 5.1. State Transitions May Require Additional Data

An action like `cancel` may require:

- Cancellation reason.
- Acting actor.
- Request source.
- Request timestamp.
- External system reference ID.

This data belongs in the request DTO or command and is then converted into appropriate domain types. Do not use a single `status` field to replace the full meaning of the action.

## 6. Flow from HTTP API to Aggregate

A common flow in DDD:

1. Controller receives the request and validates data structure.
2. Controller converts the request into a command with use-case meaning.
3. Application checks use-case-level permissions and loads the Aggregate.
4. Application invokes domain behavior.
5. Aggregate checks invariants, transitions state, and records Domain Events.
6. Application saves the Aggregate within an appropriate transaction.
7. Application returns a result; the adapter converts it into an HTTP response.

~~~mermaid
sequenceDiagram
    actor Client
    participant API as API Controller
    participant App as Application Service
    participant Repo as Repository
    participant Order as Order Aggregate
    Client->>API: POST /orders/123/confirmations
    API->>API: Validate request shape
    API->>App: ConfirmOrderCommand
    App->>Repo: findById(orderId)
    Repo-->>App: Order
    App->>Order: confirm(actor, time)
    Order->>Order: Check invariants
    Order->>Order: Change state and record event
    App->>Repo: save(order)
    App-->>API: ConfirmOrderResult
    API-->>Client: 200 / 201 response
~~~

The Controller does not need to know which fields `Order` modifies. Application does not set `status` directly. The Aggregate knows nothing about HTTP, URLs, or JSON.

## 7. Example: Order Confirmation API

Suppose an order can only be confirmed when:

- It is in `DRAFT` status.
- It has at least one order line.
- The delivery address is valid.

### 7.1. Request DTO

If the confirmation action needs no additional data, the request body can be empty. If a note or confirmation details are needed, use a dedicated DTO:

~~~java
public record ConfirmOrderRequest(
        String confirmationNote
) {}
~~~

Do not accept a new `status` from the client. The next state is decided by the Aggregate.

### 7.2. Command

~~~java
public record ConfirmOrderCommand(
        OrderId orderId,
        String confirmationNote
) {}
~~~

The actor ID is obtained from the authenticated security context in Application, rather than accepting an arbitrary `actorId` in the body. The command reflects the use-case request and contains only the data needed to process it.

### 7.3. Aggregate

~~~java
public final class Order extends AggregateRoot {
    private final OrderId id;
    private final List<OrderLine> lines;
    private final Address deliveryAddress;
    private OrderStatus status;
    private Instant confirmedAt;
    private UserId confirmedBy;
    private String confirmationNote;

    public void confirm(UserId actorId, Instant now, String note) {
        if (status != OrderStatus.DRAFT) {
            throw new OrderCannotBeConfirmed(status);
        }
        if (lines.isEmpty()) {
            throw new EmptyOrderCannotBeConfirmed();
        }
        if (!deliveryAddress.isDeliverable()) {
            throw new InvalidDeliveryAddress();
        }

        status = OrderStatus.CONFIRMED;
        confirmedAt = Objects.requireNonNull(now);
        confirmedBy = Objects.requireNonNull(actorId);
        confirmationNote = note;
        raise(new OrderConfirmed(id, confirmedAt, actorId));
    }
}
~~~

The example assumes domain types and the `AggregateRoot` class are already defined. In a real application, address rules may be protected by an `Address` Value Object or an appropriate domain policy. The Aggregate records the event after the behavior succeeds.

### 7.4. Application Service

~~~java
public final class ConfirmOrderService {
    private final OrderRepository orders;
    private final CurrentUser currentUser;
    private final Clock clock;

    public ConfirmOrderService(
            OrderRepository orders,
            CurrentUser currentUser,
            Clock clock
    ) {
        this.orders = orders;
        this.currentUser = currentUser;
        this.clock = clock;
    }

    public ConfirmOrderResult handle(ConfirmOrderCommand command) {
        Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFound(command.orderId()));

        order.confirm(
                currentUser.id(),
                clock.instant(),
                command.confirmationNote()
        );
        orders.save(order);

        return new ConfirmOrderResult(
                order.id(),
                order.status(),
                order.confirmedAt()
        );
    }
}
~~~

The example shows Application loading the Aggregate, providing the actor and timestamp, invoking the behavior, and saving the outcome. If the command contains `actorId`, the use case must ensure that value comes from the authenticated identity rather than caller-supplied data.

### 7.5. Controller

~~~java
@RestController
@RequestMapping("/orders")
public final class OrderController {
    private final ConfirmOrderService confirmOrder;

    @PostMapping("/{orderId}/confirmations")
    public ResponseEntity<ConfirmOrderResponse> confirm(
            @PathVariable String orderId,
            @Valid @RequestBody ConfirmOrderRequest request
    ) {
        ConfirmOrderResult result = confirmOrder.handle(
                new ConfirmOrderCommand(
                        new OrderId(orderId),
                        request.confirmationNote()
                )
        );

        return ResponseEntity.ok(
                new ConfirmOrderResponse(
                        result.orderId().value(),
                        result.status().name(),
                        result.confirmedAt()
                )
        );
    }
}
~~~

This is a simplified structural example, not a complete copy-paste controller. `ConfirmOrderService` obtains the actor from `CurrentUser`, an adapter providing the authenticated identity. The Controller handles only protocol concerns and mapping.

## 8. Designing an Order Cancellation API with a Reason

Order cancellation clearly illustrates why an API should express actions. A request may include:

~~~java
public record CancelOrderRequest(
        @NotBlank
        @Size(max = 500)
        String reason
) {}
~~~

Route:

~~~http
POST /orders/123/cancellations
Content-Type: application/json

{
  "reason": "Customer requested cancellation"
}
~~~

Application converts the request into `CancelOrderCommand`, obtains the authenticated actor, loads the Order, and calls:

~~~java
order.cancel(
        new CancellationReason(command.reason()),
        actor.id(),
        clock.instant()
);
~~~

The Aggregate decides whether the order can be cancelled in its current state. If it has already been delivered, the action may be rejected or routed to a return process. The API should not let clients directly set `status=CANCELLED`.

## 9. Action-Oriented APIs Do Not Mean Turning Every Operation into an Endpoint

Do not turn every Domain method into an endpoint. Expose an action only when it represents a goal or capability an actor needs to invoke.

What to avoid:

~~~http
POST /orders/123/set-status
POST /orders/123/recalculate-total
POST /orders/123/set-confirmed-at
POST /orders/123/set-customer-id
~~~

These routes still expose internal structure dressed up as verbs. They do not express clear business goals.

Consider instead:

~~~http
POST /orders/123/confirmations
POST /orders/123/cancellations
POST /orders/123/refunds
~~~

Operations like recalculating totals can be internal details executed when adding or modifying order lines. There is no need to expose them if callers have no business reason to request them separately.

## 10. Action-Based Authorization

When an API exposes actions, access permissions can be tied to specific meanings:

| Action | Possible Required Permission |
|---|---|
| View order | `order:read` |
| Edit address while draft | `order:edit` |
| Confirm order | `order:confirm` |
| Cancel order | `order:cancel` |
| Refund payment | `payment:refund` |
| Approve request | `request:approve` |

Do not merely check whether the caller has permission to `PATCH` a resource. Someone allowed to edit a note may not have permission to approve or issue a refund.

Application or an authorization policy checks whether the actor is permitted to execute the use case. The Aggregate continues to protect domain invariants. These two checks do not replace each other:

- Authorization answers whether the actor is permitted to request the action.
- Domain answers whether the action is valid in the current state and business conditions.

## 11. Input Validation and Domain Rules

An API must distinguish:

### Structural Validation

Checks that the request has the right shape:

- Required fields are present.
- Reason is non-empty.
- Strings do not exceed limits.
- Identifiers match the expected format.
- Data types can be parsed.

### Semantic Validation

Checks business meaning:

- Can the order be confirmed?
- Can a delivered order be cancelled?
- Has the request already been approved?
- Does the account have sufficient balance for the transfer?
- Can the user change the address at the current stage?

Structural validation usually sits at the adapter/request boundary. Semantic validation belongs in the appropriate Aggregate, Value Object, Domain Service, or Policy. Do not perform checks only in the Controller, because the use case may also be invoked by a message consumer or another adapter.

## 12. HTTP Response Codes for Actions

HTTP status codes should reflect the communication outcome and processing state:

| Situation | Possible Status Code | Notes |
|---|---:|---|
| Action completed synchronously | 200 OK | May return a response describing the new state. |
| Outcome resource created | 201 Created | E.g., creating a cancellation record. |
| Request accepted for async processing | 202 Accepted | Returns an operation ID or tracking URL. |
| Malformed request | 400 Bad Request | Boundary validation failure. |
| Aggregate not found | 404 Not Found | Per API contract. |
| Conflict with current state | 409 Conflict | E.g., order already delivered so cannot be cancelled. |
| Unauthorized action | 403 Forbidden | Actor lacks permission. |
| Missing or invalid authentication | 401 Unauthorized | Per authentication mechanism. |
| Business condition not met | 422 Unprocessable Content | Can be used if the API convention distinguishes it from conflict. |

There is no single mapping for all applications. What matters is choosing a consistent convention and returning stable error codes so clients can handle them.

### 12.1. Do Not Return Success Just Because the Request Reached the Server

If an action is processed asynchronously, `202 Accepted` means the server has accepted the request for processing, not that the business operation is complete. The response should include an operation ID or resource for the client to track status.

## 13. Idempotency for Action Endpoints

`POST` is normally not considered idempotent under HTTP semantics. Yet some business actions must tolerate client retries caused by timeouts or lost connections.

For example, a client sends a refund request, the server executes it successfully, but the response is lost. The client retries; if the system executes the refund again, financial loss can occur.

One approach is accepting an `Idempotency-Key`:

~~~http
POST /payments/456/refunds
Idempotency-Key: refund-request-789
Content-Type: application/json

{
  "amount": "250000",
  "currency": "VND",
  "reason": "Order cancelled"
}
~~~

Application stores the key and outcome within a transaction or suitable mechanism. When the same key is sent again, the system returns the recorded outcome instead of executing the side effect again.

The idempotency key should be bound to the actor, operation, and relevant request content. If the same key is sent with a different payload, the API should reject it rather than silently returning the old result.

Do not assume every action endpoint is automatically idempotent. Evaluate based on the business risk.

## 14. Concurrency and State Updates

Two callers can request an action on the same Aggregate concurrently:

~~~text
Request A: confirm order-123
Request B: cancel order-123
~~~

If both load the old version, the system needs a mechanism to protect concurrent updates. Options include:

- Optimistic locking using the Aggregate's version.
- Conditional updates in persistence.
- Pessimistic locking when requirements warrant it.
- State transition checks inside the Aggregate.

Optimistic locking example:

~~~http
POST /orders/123/confirmations
If-Match: "order-v7"
~~~

If the current version is no longer `v7`, the server can return `412 Precondition Failed` or a conflict error according to the contract. Even with `If-Match`, the Aggregate must still verify valid state because a version check does not replace domain rules.

## 15. Asynchronous Actions and Intermediate States

Some actions cannot finish immediately within an HTTP request:

- Approvals requiring multiple steps.
- Payments waiting for a provider's response.
- Shipments waiting for carrier confirmation.
- Workflows coordinating multiple Bounded Contexts.

The API can return `202 Accepted` and an operation resource:

~~~http
POST /orders/123/confirmations

HTTP/1.1 202 Accepted
Location: /operations/op-789
~~~

The client queries:

~~~http
GET /operations/op-789
~~~

The response might indicate:

~~~json
{
  "operationId": "op-789",
  "status": "PENDING",
  "submittedAt": "2026-11-18T10:15:00Z"
}
~~~

Application or a Process Manager orchestrates the workflow and updates the operation status. Do not return `CONFIRMED` right upon receiving the request if the business steps have not yet completed.

## 16. API Actions and Domain Events

An action endpoint receives an intent; a Domain Event records a fact that has occurred.

Example:

~~~text
POST /orders/123/cancellations
        |
        v
CancelOrderCommand
        |
        v
Order.cancel()
        |
        v
OrderCancelled Domain Event
~~~

A command can be rejected. A Domain Event is recorded only after the behavior succeeds. Application saves the Aggregate and events according to its transaction strategy; Integration Events can be published after commit or via a Transactional Outbox.

Do not emit `OrderCancelled` as soon as the Controller receives the request. A request does not prove the order has been cancelled.

## 17. Do Not Turn the API into a Generic CRUD Layer

CRUD is useful for managing simple data, but not every Aggregate fits freeform CRUD.

A comparison table:

| Direct CRUD Style | Meaningful Use Case |
|---|---|
| Update status | Confirm, Cancel, Reject, Ship |
| Update approved flag | Approve or Reject request |
| Update payment state | Capture, Refund, Void payment |
| Update inventory quantity | Receive stock, Reserve, Release reservation |
| Delete subscription | Cancel subscription or End subscription |

The actions on the right can record reasons, actors, timestamps, events, and history. They express business processes better than updating a field.

### 17.1. Not All CRUD Is Wrong

CRUD still fits reference data or configuration with simple lifecycles, for example:

- Editing a display label name.
- Updating a category description.
- Changing a UI preference.

However, when an operation has conditions, state transitions, side effects, or audit significance, model it as an explicit action.

## 18. Action DTOs Should Contain Necessary Data

Each action can have its own request DTO:

| Action | Request DTO May Include |
|---|---|
| ConfirmOrder | Confirmation note if needed |
| CancelOrder | Cancellation reason |
| ApproveLoan | Credit limit, approval note per authority |
| RefundPayment | Amount, reason, transaction reference |
| ShipOrder | Tracking code, carrier |

Do not create a generic DTO with all optional fields such as:

~~~java
public record UpdateOrderRequest(
        String status,
        String cancellationReason,
        String shipmentId,
        String paymentState,
        String approvedBy,
        BigDecimal discount
) {}
~~~

This DTO allows many invalid field combinations and makes it hard for the API to tell what action the caller is requesting. Separating requests by use case makes validation, authorization, and auditing clearer.

## 19. Auditing and Action History

Action endpoints provide a natural point to record business history:

- Who performed it?
- What action?
- When?
- For what reason?
- What were the before and after states?
- Which channel did the request come from?
- Is there a correlation ID for tracing?

Do not trust a client-supplied actor ID. The actor must come from the authenticated security context. Reasons and metadata should be validated against policy, and storing unnecessary sensitive data should be avoided.

An audit record can be written in the same transaction as the business change if atomicity is required. Domain Events can supply information for history or downstream consumers, though compliance auditing may require separate storage with specific retention and access controls.

## 20. Designing APIs for Multiple Actor Types

The same action may be called by end users, internal staff, or integrating systems. Separate endpoints are not strictly necessary if the use case is the same and authorization can distinguish the actors.

Examples:

- Customer requests order cancellation.
- Support staff cancels an order on the customer's request.
- Anti-fraud system requests locking an order.

Actors may have different permissions and reasons. Application determines identity and permissions; Domain protects invariants and business policies. If the processes genuinely differ, separate use cases or commands can be introduced rather than stuffing confusing flags into a single request.

## 21. Organizing Controllers and Application Services

Controllers should be thin:

~~~java
@PostMapping("/{orderId}/cancellations")
public ResponseEntity<CancelOrderResponse> cancel(
        @PathVariable String orderId,
        @Valid @RequestBody CancelOrderRequest request
) {
    CancelOrderResult result = cancelOrder.handle(
            new CancelOrderCommand(
                    new OrderId(orderId),
                    new CancellationReason(request.reason())
            )
    );
    return ResponseEntity.ok(cancelMapper.toResponse(result));
}
~~~

The Application Service expresses the sequence:

~~~java
public CancelOrderResult handle(CancelOrderCommand command) {
    Order order = orders.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFound(command.orderId()));

    order.cancel(command.reason(), currentUser.id(), clock.instant());
    orders.save(order);

    return CancelOrderResult.from(order);
}
~~~

The Aggregate owns the rules:

~~~java
public void cancel(
        CancellationReason reason,
        UserId actorId,
        Instant occurredAt
) {
    if (status != OrderStatus.DRAFT && status != OrderStatus.CONFIRMED) {
        throw new OrderCannotBeCancelled(status);
    }
    status = OrderStatus.CANCELLED;
    cancellationReason = reason;
    cancelledBy = actorId;
    cancelledAt = occurredAt;
    raise(new OrderCancelled(id, reason, actorId, occurredAt));
}
~~~

The code snippets are illustrative; the types and dependencies are assumed to exist. The Controller handles HTTP, Application orchestrates, and the Aggregate protects rules. Each class has a clear reason to change.

## 22. Testing Action-Oriented APIs

Tests should verify both the contract and behavior:

### API Contract Tests

- Route and HTTP method are correct.
- Request DTO accepts only published fields.
- Response has a stable schema.
- Error codes and error structures are consistent.

### Application Tests

- Command is routed to the right use case.
- Aggregate is loaded by ID.
- Behavior is invoked and the result is saved.
- External systems are called only when the workflow requires it.

### Domain Tests

- Valid actions transition state properly.
- Invalid actions are rejected.
- State is not mutated when an action fails.
- Domain Events are recorded only when the action succeeds.

### Authorization Tests

- Authorized actors are allowed to execute.
- Unauthorized actors are rejected.
- Permission to edit a field does not automatically grant permission to perform sensitive actions.

Example test table:

| Current State | Action | Expected Outcome |
|---|---|---|
| DRAFT | Confirm | CONFIRMED |
| CONFIRMED | Confirm again | Returns idempotent result or conflict per policy |
| SHIPPED | Cancel | Rejected or transitioned to return process |
| DRAFT | Cancel | CANCELLED |
| DELIVERED | Ship | Rejected |

## 23. Common Mistakes

### Exposing Status Setters via PATCH

Clients can create invalid states and bypass Aggregate rules. Expose business actions instead.

### Creating an Endpoint for Every Domain Method

Not every internal method is an API capability. Expose only the use cases actors truly need.

### Using Action Routes While Still Bypassing the Domain

A `/confirm` route does no good if Application simply calls `setStatus(CONFIRMED)`. Aggregate behavior must still protect invariants.

### Cramming All Changes into One UpdateRequest

An overly broad DTO with many optional fields obscures intent and increases mass assignment risk. Use separate requests for different actions.

### Confusing Authorization with Business Rules

An actor having permission to confirm does not mean every Order can be confirmed. Both access permissions and domain conditions must be checked.

### Assuming POST Is Always Safe on Retry

`POST` can create duplicate side effects. Use idempotency keys or appropriate business invariants.

### Using Action Endpoints for Every Simple Field

An attribute that can genuinely be edited independently can still use `PATCH`. You do not need a command endpoint for every description edit.

### Putting State Transitions in the Controller

Controllers should not read `status`, decide the next state, and assign fields. They only forward requests to use cases.

### Not Defining Asynchronous Outcomes

If an action requires multiple contexts or takes a long time, do not return a completed result upon initial acceptance. Use `202` and an operation resource when appropriate.

## 24. Workflow for Designing Action-Oriented APIs

When designing a state-changing endpoint, follow these steps:

1. **Identify the actor's intent:** what business goal do they want to accomplish?
2. **Identify the owning resource and Aggregate:** which object is responsible for protecting state?
3. **Identify valid state transitions:** preconditions, postconditions, and related invariants.
4. **Design the route and HTTP method:** sub-resource or action endpoint following a consistent convention.
5. **Design the Request DTO:** accept only data the caller is allowed to supply.
6. **Design the Command:** translate the request into a meaningful use case.
7. **Design the Application Service:** load the Aggregate, check permissions, invoke behavior, and save.
8. **Design the Domain behavior:** Aggregate checks conditions and records events if needed.
9. **Define errors, idempotency, and concurrency:** handle retries, conflicts, and concurrent updates.
10. **Design the Response:** return the actual status/result, or an operation resource if asynchronous.
11. **Test contracts, application, domain, and authorization.**

~~~mermaid
flowchart TD
    A[Actor Wants to Achieve a Goal] --> B[Identify Use Case and Resource]
    B --> C[Identify Owning Aggregate]
    C --> D[Identify Conditions and State Transitions]
    D --> E[Design Action Route and Request DTO]
    E --> F[Map to Command]
    F --> G[Application Orchestrates]
    G --> H[Aggregate Executes Behavior]
    H --> I{Valid?}
    I -->|No| J[Return Business Error]
    I -->|Yes| K[Save Aggregate and Domain Event]
    K --> L[Return Result or Operation Status]
~~~

## 25. Design Checklist

- [ ] The API expresses the business goal the caller wants to achieve.
- [ ] Internal setters or status fields are not exposed as a way to control the Aggregate.
- [ ] Resources and routes have clear, consistent names.
- [ ] `PUT`/`PATCH` is used only for data genuinely permitted to be updated under the contract.
- [ ] Business state transitions are expressed via appropriate use cases/actions.
- [ ] Request DTOs contain only data the caller is allowed to send.
- [ ] Actors and permissions come from authenticated sources, not self-declared data.
- [ ] Application loads the Aggregate and orchestrates the use case.
- [ ] The Aggregate protects invariants and transitions state.
- [ ] Domain Events are recorded only after behavior succeeds.
- [ ] Retries and duplicates are handled according to idempotency requirements.
- [ ] Concurrent updates have appropriate version/concurrency mechanisms.
- [ ] Business errors and protocol errors are mapped consistently.
- [ ] Asynchronous actions return a pending status and appropriate tracking mechanism.
- [ ] Tests cover API contracts, Application, Domain, and authorization.

## 26. Conclusion

Designing action-oriented APIs ensures the communication contract reflects business intent instead of exposing model setters. Callers request confirmation, cancellation, approval, shipment, or refund; Application orchestrates the use case; and the Aggregate checks invariants, performs state transitions, and records events. APIs can use sub-resources or action routes, while `PUT`/`PATCH` remains suitable for attributes that can genuinely be edited independently.

You do not need to turn every Domain method into an endpoint, nor should you bundle every change into a generic update DTO. Start from the actor's goal, identify the Aggregate that owns the rules, and then design the route, command, response, and safeguards accordingly. This keeps the API stable in business language, limits mass assignment, and allows the domain model to evolve without exposing its internal structure.
