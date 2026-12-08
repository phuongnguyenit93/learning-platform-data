# Designing Use Case Inputs, Outputs, and Boundaries

In Domain-Driven Design (DDD), a use case describes a goal that an actor wants to achieve through the system. A use case must clearly define its input data, observable outcomes, and the scope of work the application is responsible for coordinating. These three elements form the contract between the caller and the application layer.

Designing a contract is not just choosing fields for a request DTO. Inputs must express business intent and supply enough data to execute the action; outputs must clearly communicate what happened; boundaries must define what is performed within the use case, what belongs to the Aggregate, and what must be coordinated through other systems.

If inputs accept too much data that the client has no authority to decide, the system may mistakenly trust prices, statuses, or identities. If outputs directly return an Entity or persistence structure, the API exposes internal models. If boundaries are unclear, an operation might perform partial updates, call external services inside a transaction, or accidentally execute the same request multiple times.

This lesson uses an order confirmation example to demonstrate how to design input contracts, output contracts, and use case boundaries that are testable, protect domain rules, and evolve cleanly over time.

## Learning Objectives

After this lesson, you will be able to:

- Describe a use case by its goal, actor, preconditions, outcomes, and alternative flows.
- Design command/input contracts that express intent instead of copying all screen data.
- Distinguish client-supplied data from system-determined identity and metadata.
- Layer input validation, access authorization, and domain invariants appropriately.
- Design stable use case outputs without exposing Aggregates or persistence models.
- Distinguish rejected business outcomes from technical failures.
- Define transaction, Aggregate, and external integration boundaries.
- Handle optimistic concurrency, idempotency, and retried requests.
- Test input contracts, outputs, and use case branches.

## 1. A Use Case Is a Goal with a Clear Contract

A use case describes a meaningful action for an actor or another process. For example:

- A customer places an order.
- A staff member confirms an order.
- A customer requests an order cancellation.
- A staff member changes the shipping address.
- The system records a payment outcome.

A use case name should express business intent using a clear verb. An operation like `UpdateOrder` can be too generic because it does not convey what the caller wants to change or which rules apply. `ConfirmOrder` or `ChangeShippingAddress` expresses a much more specific intent.

A use case description typically includes:

| Component | Question to answer |
| --- | --- |
| Goal | What outcome does the actor want to achieve? |
| Actor/trigger | Who or which event initiates it? |
| Preconditions | What must be true before starting? |
| Input | What data does the system need to execute? |
| Main flow | How do the successful steps unfold? |
| Alternative flows | What other business outcomes exist? |
| Output | What does the caller observe after processing? |
| Boundary | Which changes belong to this use case and transaction? |

A use case does not have to map one-to-one to a screen or an endpoint. The same use case can be invoked from a REST API, a message handler, a CLI, or another interface. Conversely, a single screen can invoke multiple different use cases.

### Example: Confirming an Order

The goal is to transition a valid order from DRAFT to CONFIRMED according to sales policy. The actor may be a sales representative or an authorized automated workflow.

Illustrative conditions and rules:

- The order must exist.
- The actor must have permission to confirm that order.
- The order must still be in DRAFT status.
- The order must have at least one line item.
- The order version the actor is acting upon must still be current.
- After successful confirmation, the system persists the state and records an `OrderConfirmed` event.

Alternative branches may include order not found, actor unauthorized, order already confirmed, empty order, or data modified by a concurrent operation.

A well-designed use case clarifies these outcomes before designing requests/responses or writing controllers.

## 2. Designing Inputs Around Business Intent

Use case inputs are usually represented by a command or input model. A command describes what the caller wants the system to do. It should not be a verbatim copy of an entire Entity or UI screen state.

For example, `ConfirmOrder` only needs the information identifying the order and required control metadata:

- `orderId`: the order to confirm.
- `expectedVersion`: the version the caller read, if the use case uses optimistic concurrency.
- `idempotencyKey`: a request identifier when the client may retry.
- `actor identity`: the identity of the calling user or system, obtained from a trusted authentication context.
- `correlation metadata`: tracing information if needed.

There is no need to resend the entire list of `OrderLine` items, line prices, or the new status. That data already belongs to `Order` and must be loaded from an authoritative source.

### Commands Express Intent, Not Arbitrary Updates

A generic request like the following easily exposes too much control:

```java
public record UpdateOrderRequest(
    UUID orderId,
    String status,
    BigDecimal total,
    String currency,
    List<OrderLineRequest> lines
) {}
```

A client could send `status=CONFIRMED` or alter the total itself, even though those are values the system must decide according to domain rules. This design turns the use case into a generic data-writing operation.

A dedicated input is safer and clearer in intent:

```java
public record ConfirmOrderRequest(
    UUID orderId,
    long expectedVersion,
    String idempotencyKey
) {}
```

The request at the HTTP boundary remains a transport type. The application layer can translate it into an internal command:

```java
public record ConfirmOrderCommand(
    OrderId orderId,
    long expectedVersion,
    UserId actorId,
    IdempotencyKey idempotencyKey,
    CorrelationId correlationId,
    CommandFingerprint fingerprint
) {}

public record CommandFingerprint(String value) {}
```

Dedicated ID types help avoid accidentally mixing up UUIDs across different concepts. Commands can be immutable so data cannot be altered after being received.

`CommandFingerprint` is a value generated by the application from a canonical representation of the business fields that affect the outcome. Do not accept a fingerprint as a trusted value from the request body; even if passed via a header, the server must compute or verify it itself.

### Do Not Trust Client-Declared Identity

A request should not be allowed to decide who is calling simply by sending `actorId` in JSON. The adapter extracts the identity from the verified security context or authentication credentials and places it into the command.

Similarly, do not trust values such as:

- A client-calculated final price.
- A target order status sent by the client.
- Self-declared ownership or roles from the client.
- Unverified totals, taxes, or discount amounts.
- System timestamps if the client can arbitrarily change them.

Clients may send choices or input values allowed by the business, such as product codes, quantities, a new shipping address, or a delivery method. The system must validate and recalculate any values under its authority.

### Distinguishing Business Data from Control Metadata

| Category | Examples | Source and usage |
| --- | --- | --- |
| Business data | orderId, productId, quantity, shippingAddress | Supplied by actor or resolved from domain sources |
| Caller identity | userId, clientId, service identity | Obtained from a trusted authentication mechanism |
| Concurrency control | expectedVersion, etag | Used to detect stale data |
| Idempotency | idempotencyKey | Used to identify retried requests |
| Tracing | correlationId, causationId | Used to link logs, events, and workflows |
| Infrastructure | traceparent, request timestamp | Managed by adapters or middleware |

Not every use case needs all metadata. Include in the contract only values with a clear purpose and define who is responsible for producing them.

## 3. Validating Inputs at the Right Layer

Validation is not a single step. Different kinds of checks have different owners.

### Structural and Format Validation at the Edge

A presentation adapter or input mapper can verify:

- Required fields are present.
- UUIDs, dates, and numbers have valid formats.
- Strings do not exceed length limits.
- JSON is well-formed.
- Quantities are positive if that is a basic input contract constraint.
- Enum values belong to the supported transport set.

These checks reject unparseable requests or requests that violate the communication contract. They do not replace domain rules.

### Authorization and Application Preconditions in the Application Service

The application layer can check whether the actor has permission to invoke the use case, load the right resource within the tenant scope, resolve required data, and coordinate the flow.

For example, a user may be authenticated but not permitted to confirm orders belonging to another store. This is application-level access control. However, a rule such as a shipped order cannot be cancelled under sales policy must be protected by the domain model so all callers obey it.

### Protecting Invariants in the Domain Model

An Aggregate or Domain Service checks business conditions that must always hold true:

- An Order can only be confirmed from a valid status.
- An Order must have at least one line item.
- Quantities must be greater than zero.
- Totals and currencies must be consistent.
- No behavior may leave an Aggregate in an invalid state.

Do not place these checks solely in a controller. A message handler or batch job may interact with the same Aggregate without going through the controller.

| Check type | Example | Appropriate place |
| --- | --- | --- |
| Format | Malformed UUID, missing JSON field | Adapter / input validation |
| Access control | User lacks permission on orderId | Application/security policy |
| Existence | Order not found | Application Service / Repository result |
| Domain invariant | Cannot confirm an empty order | Aggregate / Domain Service |
| Concurrency | Version has changed | Repository / transaction / concurrency policy |
| Technical | Database unavailable | Infrastructure and error handling |

A single condition may need to be checked at multiple layers for different reasons. For example, positive quantity can be checked early to return a friendly request error, while `OrderLine` must still protect its own invariant so it never depends on adapters.

## 4. Designing Outputs Around What the Caller Needs to Know

An output contract describes the use case outcome. It does not need to return the entire Aggregate or Entity that was modified.

After confirming an order, the caller typically needs to know:

- Which order was confirmed.
- Its new status.
- The confirmation timestamp.
- The new version if the client needs to perform subsequent updates.
- A reference code or next-step navigation details.

A concise result might look like:

```java
public record ConfirmOrderResponse(
    UUID orderId,
    String status,
    Instant confirmedAt,
    long version
) {}
```

The Application Service or presenter translates domain data into the output model. Never return a JPA Entity or an Aggregate with mutable collections directly across an API, as that exposes internal structure, risks lazy-loading issues, and couples clients to the persistence model.

### Outputs Do Not Have to Be a Single DTO

A use case can have multiple valid business outcomes. For example:

- Confirmed.
- Order not found.
- Not eligible for confirmation.
- Stale version.
- Actor unauthorized.

These can be represented with explicit result types:

```java
public sealed interface ConfirmOrderResult
    permits OrderConfirmed, OrderNotFound, ConfirmationRejected,
            OrderVersionConflict, ConfirmationForbidden {}

public record OrderConfirmed(
    OrderId orderId,
    OrderStatus status,
    Instant confirmedAt,
    long version
) implements ConfirmOrderResult {}

public record OrderNotFound(
    OrderId orderId
) implements ConfirmOrderResult {}

public record ConfirmationRejected(
    String reasonCode,
    String message
) implements ConfirmOrderResult {}

public record OrderVersionConflict(
    long expectedVersion,
    long actualVersion
) implements ConfirmOrderResult {}

public record ConfirmationForbidden()
    implements ConfirmOrderResult {}
```

This is one design option for the application boundary. A project may also use `Result`/`Either`, typed exceptions, or another response convention. What matters is that predictable business outcomes are expressed explicitly and not mixed with unexpected infrastructure failures.

### Do Not Return Domain Events as the Default Response

A Domain Event records what happened so other components can react. An output contract returns the outcome to the use case caller. They may share some data, but their purposes differ.

For example, `OrderConfirmed` may be written to an Outbox for Billing or Delivery to process. The order confirmation API might only return `orderId`, `status`, and `version`. The caller does not need to know the full internal event structure or the list of consumers.

## 5. Distinguishing Business Outcomes from Technical Failures

Not every unsuccessful case is an exception. A use case can end in a business-rejected outcome while the system is still operating normally.

| Situation | Classification | Suggested representation |
| --- | --- | --- |
| Order does not exist | Not found outcome | NotFound result |
| Order already confirmed | Business state rejection | Rejected result or typed domain error |
| Actor lacks permission | Access denial | Forbidden result/security error |
| Stale version | Concurrency conflict | Conflict result |
| Malformed request | Input contract error | Validation response |
| Database timeout | Transient technical failure | Exception/error boundary |
| Broker unavailable | Integration failure | Retry or technical error per policy |
| Bug or violated internal assumption | Unexpected failure | Exception and observability |

Do not force clients to parse stack traces or internal exception messages. Adapters translate use case outcomes into HTTP, message responses, or an appropriate interface format.

Common HTTP mapping examples:

- `200`/`204` for successful operations that do not create a new resource.
- `201` when the use case creates a new resource and the API contract uses those semantics.
- `400` or `422` for invalid input or unaccepted business conditions, per API convention.
- `401`/`403` for authentication or authorization failures.
- `404` when a resource does not exist and security policy allows disclosing that fact.
- `409` for version or state conflicts.
- `5xx` for technical failures that the server cannot handle normally.

These are guidelines, not mandatory mappings for every API. Define them consistently and never let HTTP status codes dictate the domain model.

## 6. Defining Use Case Boundaries

A use case boundary defines the portion of work the application layer coordinates for a goal. It typically begins when an adapter invokes an input port and ends when the application returns a result or acknowledges accepting an asynchronous job.

An order confirmation flow might consist of:

1. The REST controller receives the request and authenticated actor.
2. The controller converts the request into `ConfirmOrderCommand`.
3. The Application Service checks permissions and loads `Order`.
4. `Order` checks invariants and performs confirmation.
5. The repository persists the Aggregate within a transaction.
6. The Outbox records the Integration Event in the same transaction.
7. The Application Service returns `ConfirmOrderResult`.
8. The publisher dispatches the event asynchronously after commit.

```mermaid
sequenceDiagram
    participant Client
    participant API as REST Adapter
    participant App as ConfirmOrder Use Case
    participant Repo as Order Repository
    participant Order as Order Aggregate
    participant DB as Database + Outbox
    participant Pub as Event Publisher
    participant Broker

    Client->>API: ConfirmOrderRequest
    API->>App: ConfirmOrderCommand
    App->>Repo: findById(orderId)
    Repo-->>App: Order
    App->>Order: confirm()
    Order-->>App: confirmed
    App->>Repo: save(Order)
    App->>DB: Commit Order + Outbox
    DB-->>App: Commit success
    App-->>API: ConfirmOrderResult
    API-->>Client: Response DTO
    Pub->>DB: Read pending Outbox
    Pub->>Broker: Publish OrderConfirmed
```

This diagram illustrates the conceptual flow. The Repository and Outbox may share a single Unit of Work; separate database calls as drawn are not strictly required. The key point is that Aggregate changes and Outbox records must be committed consistently if the system uses a transactional outbox.

### Use Case Boundary Is Not Controller Boundary

A controller is a communication adapter, typically handling HTTP, request parsing, and response mapping. A use case is an application contract that can be invoked by multiple adapters.

If all rules are placed inside the controller, a message handler executing the same business logic might bypass checks. If an application service can only be called by a specific controller, use case reusability is restricted.

### Use Case Boundary Is Not Aggregate Boundary

A single use case can coordinate one or more Aggregates. An Aggregate defines the consistency boundary of the domain model; a use case defines the application's goal and sequence of work.

For example, `PlaceOrder` might create `Order`, ask `Inventory` to reserve stock, and ask `Billing` to initiate payment. Each Aggregate still protects its own invariants. The use case coordinates outcomes among them and must handle intermediate states or eventual consistency when a single transaction cannot be used.

## 7. Transaction Boundaries and External Side Effects

A use case typically has one write transaction for changes that must be atomic within the same database. The transaction boundary should wrap loading the Aggregate, executing behavior, and saving changes under the concurrency policy.

Do not keep a database transaction open while calling an external API with unpredictable latency. Doing so holds locks longer, increases contention, and makes it impossible for a rollback to undo effects already committed in an external system.

For an operation like confirming an order and sending a notification:

- Write the `Order` state and Outbox entry in one transaction.
- Commit the transaction.
- The publisher dispatches the event.
- A consumer sends the email or performs the next side effect.
- The consumer uses idempotency to tolerate duplicate message deliveries.

If a use case must call an external provider before it can complete, clearly define intermediate states, timeouts, retries, idempotency keys, and reconciliation mechanisms. Never assume a database rollback will revert a transaction already accepted by an external system.

### A Use Case May Have Multiple Steps Without One Long Transaction

A multi-step process can be coordinated using a Saga or process manager. Each step has its own local transaction, events, or outcomes. If a step fails, the system can run compensating actions according to policy.

Use case inputs and outputs must clearly indicate whether processing is complete or merely accepted for background execution. Never return a business-level "success" if the system has only enqueued the work.

## 8. Concurrency and Expected Version

A client might read `Order` at version 5 while another staff member updates the order and saves version 6. If the first client submits a confirm command based on stale data, the system needs a policy to decide whether to accept it.

Optimistic concurrency commonly uses `expectedVersion` or an ETag:

- The client sends the version it read.
- The repository or persistence layer checks the current version.
- If the version does not match, the write fails or returns a conflict result.
- The Application Service can reload or ask the actor to re-confirm based on the new state.

Example input:

```java
public record ChangeShippingAddressCommand(
    OrderId orderId,
    Address newAddress,
    long expectedVersion,
    UserId actorId
) {}
```

Not every use case needs a client-supplied `expectedVersion`. Some use cases only need optimistic locking at the persistence layer. Expose a public version when the caller needs to know which snapshot it is acting on or when the API requires HTTP `If-Match`-style semantics.

Do not automatically retry a command with business side effects after a conflict without re-evaluating conditions. An operation that was valid on the old version might no longer be valid on the new version.

## 9. Idempotency and Retried Requests

Clients may resend requests due to timeouts, dropped connections, or double clicks. If a use case creates orders, charges payments, or makes reservations, repeated execution can cause duplicate side effects.

An idempotency key enables the system to recognize retries of the same intent. A common implementation approach:

1. The client generates a stable key for one logical operation.
2. The Application Service looks up the key scoped by actor/tenant/use case and compares the command fingerprint.
3. If already completed, it returns the stored result.
4. If still in progress, it returns an appropriate status or asks to try again later.
5. If not present, it claims the key and executes the use case.
6. It persists the result alongside processing status in an appropriate transaction.

Idempotency keys need a clear scope and retention window. The scope typically includes the use case name along with the actor or tenant; the fingerprint detects cases where a client accidentally reuses a key for a different payload. When the same key is sent with different command content, the system should reject it rather than returning an old result for a new intent. If a replayed result contains sensitive data, appropriate authentication and authorization policies must be applied before returning it. Do not use `orderId` as the key if a single order can receive multiple distinct valid commands. Never generate a new key on each retry, as the system will fail to recognize the same request.

For external side effects such as a payment provider, pass a corresponding key if the provider supports it. Local database idempotency alone does not guarantee an external API executes only once.

## 10. Synchronous and Asynchronous Results

Not every use case can return a final outcome immediately within a single request.

### Synchronous Processing

Use when the operation can complete within an acceptable time and the caller needs the result right away—for example, updating a shipping address or confirming an order within a single context.

The response can include the new status and version so the caller can update the UI.

### Accepting Asynchronous Work

For long-running tasks or tasks coordinating multiple systems, the API can return an accepted outcome:

- `operationId` or `jobId`.
- `ACCEPTED`/`PENDING` status.
- Acceptance timestamp.
- A way to query progress status.

This only confirms that the system has accepted the work; it does not mean the business operation is finished. When the process concludes, the final outcome can be queried or delivered via notifications/events.

```java
public record OperationAccepted(
    UUID operationId,
    String status,
    Instant acceptedAt
) {}

public record OperationStatus(
    UUID operationId,
    String status,
    String resultReference,
    String failureCode
) {}
```

Do not use the same "success" response for both meanings: business completion and accepted for processing. The contract must make the status explicit so clients do not display incorrect outcomes.

## 11. Keeping Output Contracts Stable as the Model Evolves

An Aggregate's internal structure may change, but a use case output contract should only change when caller needs change. A response DTO decouples the API from internal details such as:

- Internal field names of the Aggregate.
- Collection structures and child entities.
- ORM proxies or lazy associations.
- Internal audit fields.
- How statuses are represented in the database.

When adding fields, consider backward compatibility with older clients. Adding optional fields is generally more compatible than removing or changing the meaning of existing fields. If a use case has multiple adapters, each adapter can have its own response model while still relying on the same application outcome.

Do not return the entire Aggregate just because a response needs a few fields. Likewise, avoid creating a single giant DTO shared across all use cases. Outputs should be sufficient for the specific goal and exclude sensitive data the caller is not permitted to see.

## 12. Java Example: Implementing the ConfirmOrder Use Case

The example below combines command, result, application service, and ports. Interfaces such as `Authorizer`, `UnitOfWork`, and `Repository` are simplified to focus on boundaries.

```java
public record ConfirmOrderCommand(
    OrderId orderId,
    long expectedVersion,
    UserId actorId,
    IdempotencyKey idempotencyKey,
    CorrelationId correlationId,
    CommandFingerprint fingerprint
) {}

public sealed interface ConfirmOrderResult
    permits Confirmed, NotFound, Rejected, Conflict, Forbidden,
            ConfirmationInProgress {}

public record Confirmed(
    OrderId orderId,
    OrderStatus status,
    Instant confirmedAt,
    long version
) implements ConfirmOrderResult {}

public record NotFound(OrderId orderId)
    implements ConfirmOrderResult {}

public record Rejected(String reasonCode)
    implements ConfirmOrderResult {}

public record Conflict(long expected, long actual)
    implements ConfirmOrderResult {}

public record Forbidden()
    implements ConfirmOrderResult {}

public record ConfirmationInProgress()
    implements ConfirmOrderResult {}

public record IdempotencyScope(
    String useCase,
    UserId actorId,
    IdempotencyKey key
) {}

public interface IdempotencyStore {
    // Atomic claim: false means the same key/fingerprint already exists;
    // a reused key with a different fingerprint must be rejected.
    boolean tryClaim(IdempotencyScope scope, CommandFingerprint fingerprint);
    Optional<ConfirmOrderResult> findResult(
        IdempotencyScope scope,
        CommandFingerprint fingerprint
    );
    void storeResult(
        IdempotencyScope scope,
        CommandFingerprint fingerprint,
        ConfirmOrderResult result
    );
}

public final class ConfirmOrderUseCase {
    private final OrderRepository orders;
    private final OrderAuthorizer authorizer;
    private final IdempotencyStore idempotency;
    private final UnitOfWork unitOfWork;
    private final Clock clock;

    public ConfirmOrderUseCase(
        OrderRepository orders,
        OrderAuthorizer authorizer,
        IdempotencyStore idempotency,
        UnitOfWork unitOfWork,
        Clock clock
    ) {
        this.orders = orders;
        this.authorizer = authorizer;
        this.idempotency = idempotency;
        this.unitOfWork = unitOfWork;
        this.clock = clock;
    }

    public ConfirmOrderResult handle(ConfirmOrderCommand command) {
        var scope = new IdempotencyScope(
            "ConfirmOrder",
            command.actorId(),
            command.idempotencyKey()
        );

        return unitOfWork.execute(() -> {
            var order = orders.findById(command.orderId());
            if (order.isEmpty()) {
                return new NotFound(command.orderId());
            }

            if (!authorizer.canConfirm(command.actorId(), order.get())) {
                return new Forbidden();
            }

            if (!idempotency.tryClaim(scope, command.fingerprint())) {
                return idempotency.findResult(scope, command.fingerprint())
                    .orElseGet(ConfirmationInProgress::new);
            }

            if (order.get().version() != command.expectedVersion()) {
                Conflict result = new Conflict(
                    command.expectedVersion(),
                    order.get().version()
                );
                idempotency.storeResult(scope, command.fingerprint(), result);
                return result;
            }

            try {
                order.get().confirm(clock.instant());
            } catch (OrderRuleViolation ex) {
                Rejected result = new Rejected(ex.reasonCode());
                idempotency.storeResult(scope, command.fingerprint(), result);
                return result;
            }

            orders.save(order.get());

            Confirmed result = new Confirmed(
                order.get().id(),
                order.get().status(),
                order.get().confirmedAt(),
                order.get().version() + 1
            );

            idempotency.storeResult(scope, command.fingerprint(), result);
            return result;
        });
    }
}
```

This is an architectural sketch, not a production-complete implementation of idempotency or optimistic locking. In a real system:

- Claiming the idempotency key must protect against two concurrent requests.
- Keys must be scoped by use case and actor/tenant; the fingerprint must match the original command.
- Claiming must use a unique constraint or equivalent atomic mechanism within the same transaction; reusing a key with a different fingerprint must be rejected. Terminal outcomes after claiming, including `Rejected` or `Conflict`, must be stored so retries do not get stuck in an in-progress state.
- Outcomes and idempotency state must be persisted consistently.
- The actual post-save version should be retrieved from the Aggregate/Repository or concurrency mechanism rather than assuming it always increments by one if persistence uses a different convention.
- Domain Events and Outbox records must be written in the same transaction if the use case emits events.
- Database optimistic locking errors must be mapped to `Conflict`.
- Hiding the existence of an order from unauthorized actors may require returning the same `NotFound` result per security policy.

The example illustrates how responsibilities are separated: the command carries intent, the use case coordinates, the Aggregate protects rules, the Repository persists, and the result returns stable information to the caller.

## 13. Testing Use Case Contracts and Boundaries

Tests should cover valid inputs, invalid inputs, business outcomes, and boundary failures.

### Testing the Input Contract

- Missing `orderId` or invalid ID format.
- Negative `expectedVersion` or mismatch with contract rules.
- Missing `idempotencyKey` when required by the use case.
- Actor identity obtained from security context rather than a client-supplied body field.
- Disallowed fields such as `status` or `total` rejected or ignored per contract.

### Testing Use Case Outcomes

- Valid order is confirmed and returns the expected ID, status, timestamp, and version.
- Missing order returns `NotFound`.
- Unauthorized actor returns `Forbidden` per policy.
- Order violating invariants returns `Rejected`.
- Stale version returns `Conflict`.
- Database errors are not converted into fake business outcomes.

### Testing Boundaries and Side Effects

- Aggregate is loaded and saved within an appropriate transaction.
- Outbox record is written in the same transaction as the Aggregate change.
- Transaction rollback leaves no successful idempotency result behind.
- Resending the same idempotency key returns the previous result without repeating side effects.
- Two concurrent commands do not break invariants.
- API responses do not expose Entities, ORM types, or internal fields.
- The use case can be invoked from another adapter without duplicating domain rules.

Some tests require a real database or test container to verify transactions, unique constraints, and optimistic locking. Mocks only verify code-level interactions, not persistence semantics.

## 14. Common Mistakes

- **Using an Entity as a request DTO:** clients can send internal fields and unintentionally control domain state.
- **Using a single UpdateRequest for every action:** obscures business intent and per-use-case preconditions.
- **Trusting actorId or role from the request body:** callers can spoof identity.
- **Letting clients decide price or status:** authoritative domain data is altered externally.
- **Validating only in the controller:** other callers can bypass invariants.
- **Turning every failure into an exception:** normal business outcomes are mixed with technical errors.
- **Returning Aggregates or JPA Entities directly:** couples the API to internal models and risks unintended lazy data loading.
- **Returning "success" when merely enqueued:** callers mistakenly believe the work is complete.
- **Keeping a transaction open while calling external APIs:** prolongs locks, and rollback cannot undo external side effects.
- **Not controlling retried requests:** creates duplicate orders, payments, or notifications.
- **Retrying stale commands after a conflict without re-evaluation:** behavior may no longer be valid under the new state.
- **Equating use case boundary with Aggregate boundary:** a single use case can coordinate multiple Aggregates while each Aggregate preserves its own invariants.

## 15. Workflow for Designing a Use Case

When starting a new use case, you can follow this sequence:

1. **Describe the goal.** Write one sentence stating what the actor wants to achieve.
2. **List flows and outcomes.** Document the happy path, rejection branches, errors, and preconditions.
3. **Design the input contract.** Accept only data needed for the intent; separate actor identity and metadata.
4. **Layer validation.** Place structural checks at the adapter, permissions/orchestration in application, and invariants in domain.
5. **Design the output contract.** Return data the caller needs and predictable business outcomes.
6. **Identify participating Aggregates.** Clarify which Roots protect rules and which operations mutate state.
7. **Define the transaction boundary.** Select changes that must be atomic; use an Outbox for consistent publishing.
8. **Assess concurrency and idempotency.** Add versions or keys when there is risk of conflicting updates or duplicate submissions.
9. **Choose synchronous/asynchronous communication.** Distinguish completion from acceptance for processing.
10. **Write tests by outcome.** Cover happy paths, alternate flows, concurrency, and failures.
11. **Review the contract.** Ensure adapters do not leak domain models or internal data.

Review checklist:

- [ ] Does the use case name clearly express a business intent?
- [ ] Does the input contract contain only necessary data?
- [ ] Does actor identity come from a trusted authentication source?
- [ ] Are clients prevented from deciding price, status, or ownership?
- [ ] Is validation placed at the right layers?
- [ ] Does the output contract avoid exposing Aggregates or persistence models?
- [ ] Are business outcomes and technical failures distinguished?
- [ ] Are transaction and Aggregate boundaries defined?
- [ ] Are external side effects coordinated after commit or via an appropriate workflow?
- [ ] Are `expectedVersion` and idempotency policies applied when needed?
- [ ] Do responses distinguish completed processing from accepted-for-processing?
- [ ] Do tests cover error branches, retries, and concurrent contention?

## Conclusion

A use case has a clear contract when its inputs accurately express intent, its outcomes accurately reflect what occurred, and its boundaries define the responsibilities of the application layer, Aggregates, and external systems. Input contracts should not grant clients arbitrary control over domain state; output contracts should not expose internal structures; validation must be placed in the right layers so all callers obey business rules.

Design use cases around business goals, coordinate state changes through Aggregate Roots, return stable results, and determine transaction, concurrency, and idempotency policies based on real risks. When done well, REST APIs, message handlers, and other interfaces can share application behavior without duplicating rules or blurring domain boundaries.
