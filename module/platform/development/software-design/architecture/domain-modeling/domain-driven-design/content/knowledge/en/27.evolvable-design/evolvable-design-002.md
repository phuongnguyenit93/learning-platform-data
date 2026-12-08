# Separating Side-Effect-Free Queries from State-Changing Commands

In Domain-Driven Design (DDD), an application both provides information for users to make decisions and executes actions that change business state. Staff may view order details, search for pending orders, confirm an order, or mark a notification as read. These operations may appear side by side on the same screen, yet they carry different semantics for the system.

A **Query** asks the system for information and does not change business state. A **Command** expresses the intent for the system to perform an action that may change state or produce a business impact. Distinguishing the two makes APIs easier to understand, makes caching and retrying safer, and keeps state-transition rules in the right place.

A query can still produce technical effects such as writing logs, updating caches, or recording metrics. What matters is that it does not silently alter the business truth the caller is reading. If "viewing a notification" changes its status from unread to read, that is a separate business action and should be modeled as a command such as `MarkNotificationAsRead`.

## After this lesson

You will be able to:

- Distinguish queries, commands, and events by their meaning.
- Identify hidden business side effects in operations that appear read-only.
- Design query handlers that return data without mutating domain state.
- Design command handlers that load an aggregate, invoke domain behavior, and persist changes.
- Place reading, writing, and side effects in the appropriate layers.
- Understand how queries and commands relate to HTTP methods, caching, retries, and idempotency.
- Choose an appropriate level of CQRS without introducing unnecessary infrastructure.
- Handle access auditing, view counts, read notifications, and reads that require recording.
- Test that queries cause no business state changes and that commands enforce invariants.

## 1. Queries and Commands answer two different questions

A Query answers: "What is the current information?" or "Which items match these criteria?". For example:

- Retrieve order details by code.
- Find orders awaiting payment.
- View account balance.
- Look up transaction history.
- Preview a price quote for display.

A Command answers: "What do I want the system to do?". For example:

- Confirm an order.
- Cancel an order.
- Reserve inventory stock.
- Record a payment.
- Mark a notification as read.
- Register a participation entry.

| Aspect | Query | Command |
| --- | --- | --- |
| Intent | Read information | Request an action |
| Changes business state | No | May do so; must go through domain rules |
| Result | Data/projection | Execution outcome or processing status |
| Typical effects | Database reads, cache, metrics, access logs | Mutate aggregate, record events, schedule tasks |
| Caching | Often cacheable if policy permits | Should not be cached like an ordinary read response |
| Retry | Generally safe regarding business impact | Requires consideration of idempotency and prior effects |
| Example | `GetOrderDetails` | `ConfirmOrder` |

### A Query is not simply a method with "get" in its name

Method names do not dictate semantics. A method named `getAndMarkAsRead()` both reads and mutates state. An endpoint `GET /notifications/{id}` that silently marks a notification as read is still mutating business state despite using HTTP GET.

Conversely, commands do not have to start with `create`, `update`, or `delete`. `ApproveRefund`, `ReserveSeat`, `PublishArticle`, and `MarkNotificationAsRead` express business intent far more clearly than generic CRUD names.

## 2. What is a side effect?

A side effect is a change or impact occurring outside the value returned by an expression or function. In business application design, distinguish between technical side effects and business side effects.

**Business side effects** change facts or state that the domain cares about:

- Transitioning an order from ACCEPTED to CONFIRMED.
- Reducing available quantity or creating a reservation.
- Marking a notification as read.
- Recording that a user accepted terms and conditions.
- Consuming a coupon usage.
- Recording a payment.

**Technical/operational side effects** support system operation:

- Writing access logs or diagnostic logs.
- Incrementing observability metrics.
- Reading from or writing to a cache.
- Recording traces or telemetry.
- Updating access statistics that carry no business decision significance.

The boundary is not always absolute. For example, article view counts may be purely analytical metrics, but in a pay-per-view system or view-based ranking system, they can become business data. Ask: "If this effect did not happen, would the business consider that something failed to be performed?"

### Queries may have technical effects

A query may write an access log for security, increment a metric, or warm a cache. That does not automatically turn it into a command. However, these technical effects must be controlled so the query remains safe under caching, retries, prefetching, or repeated calls.

If recording an access is a business requirement with consequences—such as billing, awarding points, incrementing usage limits, or altering entitlements—model it as a dedicated command or an explicit operation.

## 3. Why should queries not alter business state?

A query that is pure with respect to business state offers several benefits.

### Safe to call repeatedly without creating extra business impact

The UI may reload a page, a browser may retry a request, a proxy may prefetch, or a user may open the same screen multiple times. If the query is read-only, repeated calls will not accidentally confirm an order, consume a coupon, or change notification state.

### Easy to cache

Queries can be cached for an appropriate duration because returning already-read data does not skip an action that needed to execute. Caching still requires freshness, access-control, and invalidation policies, but read-only semantics make those policies much clearer.

### Easy to scale and optimize independently

Queries can use projections, indexes, read replicas, or screen-specific read models. They do not necessarily have to load an entire aggregate just to display a few fields.

### Easy to test

You can verify that a query returns accurate data and never invokes write repositories or aggregate-mutating behaviors. This helps catch unintended side effects introduced during development.

### Reduced coupling between UI and domain lifecycle

The UI can read data via DTOs/projections. It does not need to know how aggregates are persisted or which behaviors must be invoked to gather display data.

## 4. A Command is not just a SQL write statement

A Command expresses a business intent. It should not simply be a request to update arbitrary fields.

Instead of:

~~~java
updateOrderStatus(orderId, "CONFIRMED");
~~~

use:

~~~java
confirmOrder(new ConfirmOrder(orderId, actorId));
~~~

The Application Service loads the aggregate and invokes domain behavior:

~~~java
public void handle(ConfirmOrder command) {
    transactions.required(() -> {
        Order order = orders.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

        accessPolicy.ensureCanConfirm(command.actorId(), order);
        order.confirm(clock.instant());
        orders.save(order);
    });
}
~~~

This example omits constructors and event/outbox handling for brevity. `Order.confirm()` must check invariants such as current state, line-item conditions, and other rules. The Application Service orchestrates, while the aggregate decides whether the behavior is valid.

### Commands can be rejected

Sending a command does not mean the action has happened. `ConfirmOrder` may be rejected because the order is already cancelled or the caller lacks permission. An `OrderConfirmed` event should only be recorded after the confirmation behavior succeeds.

This distinction clarifies:

- Command: a request to perform an action.
- Command outcome: the action succeeded, was rejected, or is pending.
- Event: a fact that occurred after the action succeeded.

## 5. Designing side-effect-free query handlers

A query handler receives read criteria, invokes a query port, and returns a read model/DTO:

~~~java
public record GetOrderDetails(OrderId orderId, UserId actorId) {}

public record OrderDetailsView(
    OrderId orderId,
    String orderNumber,
    String customerName,
    OrderStatus status,
    Money total
) {}

public final class GetOrderDetailsHandler {
    private final OrderQueries queries;
    private final OrderReadAccessPolicy accessPolicy;

    public Optional<OrderDetailsView> handle(GetOrderDetails query) {
        accessPolicy.ensureCanView(query.actorId(), query.orderId());
        return queries.findDetails(query.orderId());
    }
}
~~~

The query handler can enforce read authorization, but it does not call `orders.save()`, does not call `order.confirm()`, and does not emit business events. The query adapter can execute a SQL projection:

~~~sql
SELECT
    o.id,
    o.order_number,
    c.display_name AS customer_name,
    o.status,
    o.total_amount,
    o.currency_code
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.id = :order_id;
~~~

The result is mapped to `OrderDetailsView`. This is a read model, not an aggregate meant to be persisted back.

### Do not load an aggregate just to read

If a query only needs the order number, customer name, and status, loading the entire `Order` along with its associations can trigger extra queries or N+1 issues. A projection can be much more efficient.

However, if a query requires calculations grounded in complex domain behavior or must guarantee an authoritative state-based decision, clarify whether it is truly a query or actually a step within a command/use case.

## 6. Operations that look like reads but are actually commands

Several operations are commonly misdesigned as queries:

| Operation | Why does it have a side effect? | Appropriate modeling |
| --- | --- | --- |
| Mark notification as read | Mutates Notification state | `MarkNotificationAsRead` |
| Consume single-use login token | Token can no longer be reused | `ConsumeLoginToken` |
| Redeem coupon when opening promo page | Records that an entitlement was used | `RedeemCoupon` |
| Record user acceptance of terms | Creates evidence of consent | `AcceptTerms` |
| Hold a seat while viewing schedule | Reserves capacity and affects others | `ReserveSeat` |
| Generate and save an official report release | Creates a business artifact with a lifecycle | `GenerateOfficialReport` |
| Bill for a lookup | Creates a billable usage record | `RecordBillableLookup` |

### The mark-as-read case

If opening a notification page transitions its status to READ, split it into:

1. `GET /notifications/{id}` to read the content.
2. `POST /notifications/{id}/read` to execute the mark-as-read command.

Or the UI can invoke a separate command after the user actually opens the notification. That way, browser prefetching will not accidentally consume the state.

### The view-count case

If view counts are purely for analytics, emit a separate telemetry event and process it asynchronously. If views award loyalty points or incur billing, use a command with clear identity/idempotency to prevent duplicate recording when clients retry.

## 7. HTTP methods and Query/Command semantics

HTTP provides methods with standard semantics. API design should respect them:

| HTTP method | Standard HTTP semantics | Common usage |
| --- | --- | --- |
| GET | Safe: does not request resource state modification | Read details, search, load lists |
| HEAD | Safe, similar to GET without returning a body | Check metadata |
| OPTIONS | Safe, queries communication capabilities | Discover supported methods/headers |
| POST | Performs resource-specific processing; not idempotent by default | Create resource or execute command |
| PUT | Replaces representation; idempotent per HTTP semantics | Update resource to desired state |
| PATCH | Partial modification of representation; not idempotent by default | Partial update |
| DELETE | Requests resource deletion; idempotent per HTTP semantics | Delete/cancel resource per API contract |

GET should not trigger business state changes. For example, never use GET to confirm an order or mark a notification as read.

### HTTP methods do not dictate domain design

A POST endpoint might only request a calculation that does not mutate domain state, yet still use POST due to protocol contracts or payload size. A PUT operation can be designed as idempotent at the API level. Preserve proper HTTP semantics while naming commands and queries according to the business language.

### Safe and idempotent are two different properties

- **Safe:** the client is not asking the server to change resource state; technical side effects such as logs or metrics may still occur.
- **Idempotent:** making the same request multiple times has the same intended effect on state as making it once.

GET is normally both safe and idempotent. PUT and DELETE are defined as idempotent by HTTP semantics, though not safe. POST is not idempotent by default. A POST command can be made idempotent using an idempotency key or operation identifier.

Do not confuse "non-idempotent command" with "command that can never be retried." A command can be retried safely if it has an idempotency contract and the server performs proper deduplication.

## 8. Caching, prefetching, and retries

Pure queries let the system leverage caching and prefetching without triggering unintended business actions.

### Caching

Queries can be cached in browsers, CDNs, API gateways, or the application. However, consider:

- Is the data sensitive?
- Does the cache key include the required tenant, user, or access scope?
- Does the TTL match data freshness requirements?
- When a command succeeds, which caches need invalidation?
- Is there an asynchronous read model where the cache is fresh while the source still lags?

Never cache private data in a shared cache unless cache keys and policies isolate users. Never use a cache as the authoritative source for critical write decisions.

### Prefetching

Browsers may preload links or queries to improve perceived speed. If GET alters business state, prefetching can trigger actions the user never intended. This is a major reason to keep GET safe.

### Retries

Queries can be retried on network errors because repeated reads cause no additional business effects. Results may differ if underlying state changes between reads, but no command is executed twice.

Commands require dedicated retry policies. For example, if an order-confirmation request times out after the server commits and the response is lost, the client does not know whether the action succeeded. Using a command ID or idempotency key lets the client query the result or resend the same request without confirming twice.

## 9. CQRS at the right level

CQRS (Command Query Responsibility Segregation) separates reading and writing responsibilities. At a simple level, this may just mean two distinct handlers and interfaces within the same application sharing one database.

~~~mermaid
flowchart TD
    A[API Adapter]
    Q[Query Handler]
    R[Read Query / Projection]
    C[Command Handler]
    D[Domain Aggregate]
    P[Repository]
    DB[(Database)]
    A -->|Query| Q --> R --> DB
    A -->|Command| C --> P --> DB
    P --> D
    D --> P
~~~

The query side can return DTOs or projections. The command side loads the aggregate, invokes behavior, and persists state. Two separate databases, a message broker, or Event Sourcing are not mandatory.

### When to separate query and command into distinct handlers?

- When read and write responsibilities clearly diverge.
- When queries require projections or multi-table joins.
- When commands require transactions and aggregate behavior.
- When you want to test side effects and access permissions independently.
- When multiple adapters need to invoke the same use case.

### When is separate CQRS unnecessary?

For simple CRUD, a small service may suffice as long as each method clearly conveys whether it is a query or a command. Do not introduce extra interfaces and indirection layers just to follow a pattern when they do not make the code easier to understand.

### CQRS does not mean Event Sourcing

You can separate queries and commands while still storing current state in a relational database. Event Sourcing is an alternative persistence choice where the event history is the authoritative source of truth. You do not need to adopt Event Sourcing just to keep queries from mutating state.

## 10. Queries and commands can share an aggregate with different responsibilities

An aggregate can provide data for querying within the domain/application, but queries should not invoke state-changing behaviors. For example:

~~~java
public final class Subscription {
    private final SubscriptionId id;
    private SubscriptionStatus status;
    private Instant expiresAt;

    public boolean isActiveAt(Instant at) {
        return status == SubscriptionStatus.ACTIVE
            && at.isBefore(expiresAt);
    }

    public void cancel(CancellationReason reason, Instant now) {
        if (status != SubscriptionStatus.ACTIVE) {
            throw new SubscriptionCannotBeCancelledException(id, status);
        }
        status = SubscriptionStatus.CANCELLED;
        // Record SubscriptionCancelled.
    }
}
~~~

`isActiveAt(...)` is a state inquiry that does not modify the aggregate. `cancel(...)` is a mutating behavior that enforces invariants. Still, not every query needs to load the aggregate; query services can read an appropriate projection.

### Keep getters semantically simple as well

Getters should not hide behaviors like auto-renewing a subscription, marking an item as viewed, or updating a business-significant access timestamp. If a method named `getCurrentBalance()` records a lookup fee behind the scenes, its name and boundary are disguising a command.

## 11. Distinguishing Query validation from Command validation

Queries and commands may both need validation, but their objectives differ.

**Query validation** checks read criteria:

- Is the ID formatted validly?
- Is the date range valid?
- Is the page size within allowed limits?
- Are filters and sort fields on the allowlist?
- Does the caller have permission to view the data?

**Command validation** checks an action request:

- Is the input sufficient to express the intent?
- Is the caller authorized to execute the use case?
- Does the aggregate exist?
- Does the current state permit the behavior?
- Are invariants protected under concurrent updates?

Do not treat request validation as a substitute for domain invariants. A client can send a structurally valid command whose action is still disallowed in the current state.

## 12. Access auditing and queries that record access

Some systems must record who viewed sensitive data—for instance, medical staff viewing patient records or support staff viewing account details. This is an important audit requirement, but it does not mean the query must mutate the domain aggregate.

You can separate them:

- The query handler checks authorization and returns the permitted data.
- Audit infrastructure writes an access record with actor, resource, timestamp, and purpose.
- The audit record is stored in a separate boundary without mutating the aggregate just because a view occurred.

If viewing data causes business consequences (such as charging per lookup or consuming an access quota), express that impact as a command or an operation with an explicit contract.

### Auditing should not leak sensitive data in logs

Access logs typically only need actor/resource identifiers, timestamp, authorization outcome, and correlation ID. Avoid dumping entire sensitive payloads or record contents into logs solely to prove access occurred.

### How should queries and audits handle failures?

If auditing is a mandatory legal compliance requirement, define what happens when audit recording fails: reject the read, write to a durable queue, or use another mechanism. Do not leave this decision implicitly dependent on a log statement. It is a security/compliance policy that must be explicitly designed and tested.

## 13. Special cases: previews, checks, and expensive calculations

Not every operation returning a value is a simple query, and not every operation performing computation is a command.

### Price quote previews

A query can compute an estimated quote based on current data without locking the price or creating an order. The result is purely informational. When the user confirms, the `PlaceOrder` command must recalculate or verify the price under the authoritative policy.

If the business wants to lock a price for a period of time, the preview operation may actually create a quote/reservation with a lifecycle. In that case, model it as a command such as `CreateQuote` or `ReservePrice`, rather than pretending it is just a query.

### Capability checks

A `CanCancelOrder` query can answer based on current state so the UI can enable or disable a button. However, that result may become stale by the time the real command arrives. `CancelOrder` must still recheck the condition inside the aggregate and transaction.

A pre-check query is never a guarantee that the subsequent command will succeed.

### Resource-intensive computations

A query may be CPU-intensive without altering domain state. It may require rate limits, timeouts, caching, or asynchronous jobs. If a computation request produces an official artifact, incurs a charge, or claims limited resources, clarify which part is a query and which part is a command.

## 14. Naming and contract design

Clear names help callers understand whether an operation modifies state.

| Ambiguous name | Clear Query | Clear Command |
| --- | --- | --- |
| `processOrder(id)` | `GetOrderDetails(id)` | `ConfirmOrder(id)` |
| `viewNotification(id)` | `GetNotification(id)` | `MarkNotificationAsRead(id)` |
| `checkCoupon(code)` | `GetCouponEligibility(code)` | `RedeemCoupon(code)` |
| `getSeat(id)` | `GetSeatAvailability(id)` | `ReserveSeat(id)` |
| `calculateReport(...)` | `PreviewReport(...)` | `GenerateOfficialReport(...)` if it creates an official artifact |

### Queries usually return projections/DTOs

A query contract should specify criteria, pagination, and return type. For example:

~~~java
public interface OrderQueries {
    Optional<OrderDetailsView> findDetails(OrderId id);
    Page<OrderSummary> search(OrderSearch criteria);
}
~~~

### Commands express intent, not arbitrary patches

~~~java
public record CancelOrder(
    OrderId orderId,
    UserId actorId,
    CancellationReason reason,
    UUID requestId
) {}
~~~

The command states the action, actor, reason, and request identifier explicitly. It should not accept a DTO containing every entity field that lets clients arbitrarily supply status, total amount, version, or approver.

## 15. Testing queries and commands

Tests should verify the semantics of each type of operation.

### Query tests

- Returns the correct projection for current data.
- Applies filtering, sorting, and pagination properly.
- Checks authorization before returning data.
- Does not invoke write repositories or aggregate-mutating behaviors.
- Does not emit domain events as a result of reading.
- Leaves business state unchanged across repeated invocations.
- Does not mix cached data across users or tenants.

For example, calling `GetOrderDetails` multiple times must never alter `Order.status`, total amount, or event history.

### Command tests

- Valid commands invoke the appropriate aggregate behavior.
- Invariants are enforced inside the domain.
- Rejected commands neither persist changes nor emit success events.
- Authorization is verified on the specific resource.
- Transactions and outbox records are handled properly.
- Repeated requests with the same idempotency key do not cause duplicate effects.
- Concurrent updates are detected or handled according to policy.

### Testing for hidden side effects

For queries, you can use fake repositories and spies on event publishers to confirm no write commands occur. Integration tests can read state before and after to verify queries leave domain state untouched. For audits/metrics, test separately that technical effects do not alter business state or leak sensitive data.

## 16. Common mistakes

- **Using GET to execute a command:** prefetching, caching, or retries can trigger unintended actions.
- **Combining reads and writes in one method:** callers do not know whether the operation has side effects.
- **Hiding mutations inside getters:** reading an object changes state or emits events.
- **Letting queries update a business-significant `lastViewedAt`:** turns a read operation into an implicit command.
- **Treating a preview query as a commitment:** data can change before the real command executes.
- **Relying on a pre-check query to guarantee command success:** state can change between the read and the write.
- **Allowing clients to submit an entire entity for updates:** enables unauthorized field edits and bypasses domain behavior.
- **Using write repositories for all queries:** loads aggregates unnecessarily and easily causes N+1 queries.
- **Using audit logging as an excuse for queries to mutate aggregates:** access auditing should have its own boundary and policy.
- **Caching sensitive queries with inadequate keys:** risks serving another user's or tenant's data.
- **Retrying commands without idempotency:** can cause duplicate payments, reservations, or usage counts.
- **Equating commands with events:** a command is a request; an event is a fact that has already happened.
- **Over-applying CQRS:** creating unnecessary layers and infrastructure without real need.
- **Assuming queries can never have any technical side effects:** logs, metrics, and caches may change; what must be protected is business semantics and safe contracts.

## 17. Process for classifying an operation

When designing a new endpoint, method, or use case, ask:

1. **Does the caller want to know something or want the system to do something?**
2. **After the operation, does any business fact change?**
3. **Does it create a reservation, token consumption, fee, audit evidence, or new entitlement?**
4. **If a browser repeats or prefetches the call, are there unwanted consequences?**
5. **If the request times out and retries, could its effect be duplicated?**
6. **Can the query return a projection/DTO without loading the aggregate?**
7. **Which aggregate does the command need to protect invariants?**
8. **Are there technical side effects like audit/metrics, and which policy governs them?**
9. **Does the HTTP method match safe/idempotent semantics?**
10. **Should command and query handlers be separated, or are clear methods in the same service sufficient?**
11. **Could a preview result go stale before the command executes?**
12. **Are there tests proving queries do not mutate domain state and commands do not bypass invariants?**

## Review checklist

- [ ] Queries only provide information and do not alter business facts.
- [ ] Commands express a specific action intent.
- [ ] Events are recorded only after the corresponding fact has occurred.
- [ ] Business side effects are not hidden in getters, query handlers, or GET endpoints.
- [ ] Queries use appropriate read models/projections and return clear DTOs.
- [ ] Commands load the aggregate root and invoke domain behavior.
- [ ] Both queries and commands have appropriate validation and authorization.
- [ ] Preview/check queries are not treated as guarantees for subsequent commands.
- [ ] HTTP GET/HEAD/OPTIONS are kept safe according to their semantics.
- [ ] Command retries support idempotency when required.
- [ ] Caches have clear freshness, authorization, and invalidation policies.
- [ ] Auditing/metrics are separated from business mutations and do not log excessive data.
- [ ] CQRS is applied only to the degree that yields practical value.
- [ ] Tests verify that queries leave domain state unchanged and commands protect invariants.

## Conclusion

Queries answer questions about information without altering business state; commands express the intent to perform an action that may change state. Keeping these two semantics distinct allows the system to leverage caching, prefetching, and retries for reads while forcing every state change through the appropriate application use case and domain behavior. Technical effects such as logging, metrics, or access auditing can still happen during reads, but they must be separated from business side effects. When a read operation genuinely consumes an entitlement, changes state, or creates an obligation, model that part explicitly as a command. This distinction makes APIs easier to understand, easier to test, and helps the DDD model evolve without hiding the impact of each operation.
