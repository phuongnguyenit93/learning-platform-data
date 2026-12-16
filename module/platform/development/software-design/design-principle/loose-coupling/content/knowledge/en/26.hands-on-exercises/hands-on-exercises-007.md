# Replacing Global State with Explicit Ownership

Mutable state needs a clear owner: which component is allowed to create, read, update, and end its lifecycle? When state is placed in static variables, shared singletons, or a global context, many components can read and write without expressing ownership in APIs. Bugs often surface only when two requests execute concurrently, one test leaves data behind for the next test, or a small change breaks multiple business flows.

This hands-on exercise starts with a checkout cart stored in a static `Map`. Multiple services can modify the cart by accessing the map directly. We will step through determining the state's lifecycle, moving data into an aggregate with clear responsibilities, putting persistence behind a repository port, passing session identifiers explicitly, and testing the boundaries.

The goal is not to eliminate every static variable. Immutable constants and pure functions can be shared safely. What needs to change is mutable business state that lacks an owner or is shared unintentionally.

## 1. Learning Outcomes

After this exercise, you will be able to:

- Identify mutable global state and uncontrolled read/write paths.
- Distinguish shared immutable data from business state requiring ownership.
- Determine the owner and lifecycle of state per request, business session, or aggregate.
- Encapsulate invariants inside an aggregate instead of letting multiple services mutate fields arbitrarily.
- Use repository ports and dependency injection to isolate storage mechanisms.
- Pass required identifiers or context explicitly through APIs.
- Write tests proving two sessions are isolated, tests do not leak state, and concurrent updates are handled.

## 2. Context: A Checkout Cart Using Global State

A checkout application initially runs in a single process. The development team stores open carts in a static map:

~~~java
public final class GlobalCartStore {
    private static final Map<String, List<CartLine>> CARTS =
            new HashMap<>();

    private GlobalCartStore() {}

    public static List<CartLine> get(String customerId) {
        return CARTS.computeIfAbsent(
                customerId,
                ignored -> new ArrayList<>()
        );
    }
}
~~~

Services access the map directly:

~~~java
public final class CartService {
    public void add(
            String customerId,
            ProductId productId,
            int quantity
    ) {
        List<CartLine> lines = GlobalCartStore.get(customerId);
        lines.add(new CartLine(productId, quantity));
    }
}
~~~

Another service also accesses it directly:

~~~java
public final class CheckoutService {
    public CheckoutResult checkout(String customerId) {
        List<CartLine> lines = GlobalCartStore.get(customerId);
        // Calculate total, create order, and clear cart
        ...
    }
}
~~~

The code looks simple, yet the state causes multiple problems:

- Any class can obtain the mutable list and add, remove, or modify lines.
- There is no single point enforcing quantity, pricing, or cart status rules.
- `HashMap` and `ArrayList` are not safe when multiple requests update concurrently.
- Tests can leave carts behind from previous runs.
- It is unclear which customer, tenant, device, or checkout session a cart belongs to.
- Running multiple application instances creates separate copies of the map.
- Clearing the cart and creating the order may not be atomic; retried requests can process the same cart multiple times.

The core issue is not just using `static`. Mutable business state is being shared without an owner responsible for protecting valid transitions.

## 3. Step 1 — Find the State and Every Access Point

Before refactoring, compile an inventory:

| Question | What to Identify |
| --- | --- |
| Which data can change? | Cart line items, quantities, promo codes, status |
| Who creates the state? | First request, add-item action, or checkout |
| Who reads the state? | Cart API, pricing, checkout, support |
| Who updates the state? | Cart service, promotion service, checkout |
| Who ends the lifecycle? | Successful checkout, cart cancellation, expiration |
| How long does the state live? | One request, one checkout session, or until completion |
| Can concurrent access occur? | Multiple tabs, retries, mobile and web simultaneously |
| Must it be persisted durably? | Must carts survive restarts or span multiple instances |

Find all access points by searching code for field names, getters, setters, and static methods. Do not search only where the map is created; search where collection references are retained and elements inside are mutated.

Draw the read/write flow:

~~~mermaid
flowchart TD
    A[Cart API] --> G[GlobalCartStore]
    B[Checkout API] --> G
    C[Promotion Service] --> G
    D[Support Tool] --> G
    G --> S[Shared mutable cart list]
    S --> A
    S --> B
    S --> C
    S --> D
~~~

The diagram shows multiple components able to mutate the same data. No aggregate or service controls all transitions yet.

### Exercise 1

In the sample codebase or a module you work on:

1. Find at least one mutable static field or singleton holding a mutable collection.
2. List every place that reads and writes it.
3. Document business rules currently scattered across callers.
4. Identify the intended lifecycle and termination conditions.
5. Describe one scenario that could cause a race condition or test pollution.

**Deliverable:** a current ownership table and a brief dependency/read-write diagram.

## 4. Step 2 — Identify Who Truly Owns the State

State should belong to the component responsible for maintaining its consistency. For a checkout cart, we can establish:

- A `CheckoutDraft` represents a specific cart session.
- `CheckoutDraft` controls adding lines, changing quantities, and applying valid options.
- `CheckoutDraftRepository` is responsible for finding and saving drafts.
- `CartApplicationService` orchestrates use cases and calls the repository.
- The API adapter authenticates callers, extracts session identifiers, and calls the application service.

Do not use customer ID as the key if one customer can have multiple independent carts, such as multiple draft orders or multiple devices. Choose an identifier reflecting true identity and lifecycle, such as `CheckoutId`. If tenant or account is part of the security boundary, authorization checks must accompany loading the draft.

~~~mermaid
flowchart TB
    API[Cart API adapter]
    APP[CartApplicationService]
    PORT[CheckoutDraftRepository port]
    AGG[CheckoutDraft aggregate]
    DB[Repository adapter / database]
    API --> APP
    APP --> PORT
    PORT --> DB
    DB --> AGG
    APP --> AGG
~~~

Ownership is expressed by responsibility:

| Component | Responsibility |
| --- | --- |
| `CheckoutDraft` | Protects state and invariants of one session |
| `CartApplicationService` | Orchestrates use case, checks authorization, and saves changes |
| `CheckoutDraftRepository` | Loads/saves aggregate by identity |
| API adapter | Translates requests into commands and returns responses |
| Database adapter | Maps aggregate to storage and handles versioning/transactions |

## 5. Step 3 — Encapsulate State Inside an Aggregate

Instead of returning a mutable list externally, the aggregate keeps its collection private and exposes only meaningful behaviors:

~~~java
public final class CheckoutDraft {
    private final CheckoutId id;
    private final CustomerId customerId;
    private final List<CartLine> lines = new ArrayList<>();
    private DraftStatus status = DraftStatus.OPEN;
    private OrderId orderId;

    public CheckoutDraft(
            CheckoutId id,
            CustomerId customerId
    ) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
    }

    public void add(ProductId productId, int quantity) {
        ensureOpen();
        if (quantity <= 0) {
            throw new InvalidQuantityException(quantity);
        }
        lines.add(new CartLine(productId, quantity));
    }

    public void remove(ProductId productId) {
        ensureOpen();
        lines.removeIf(line -> line.productId().equals(productId));
    }

    public List<CartLine> lines() {
        return List.copyOf(lines);
    }

    public DraftStatus status() {
        return status;
    }

    public CheckoutId id() {
        return id;
    }

    public CustomerId customerId() {
        return customerId;
    }

    public void submit(OrderId orderId) {
        ensureOpen();
        if (lines.isEmpty()) {
            throw new EmptyDraftException(id);
        }
        this.orderId = Objects.requireNonNull(orderId);
        this.status = DraftStatus.SUBMITTED;
    }

    public void close() {
        ensureOpen();
        this.status = DraftStatus.CLOSED;
    }

    private void ensureOpen() {
        if (status != DraftStatus.OPEN) {
            throw new DraftAlreadyClosedException(id);
        }
    }
}
~~~

Key points:

- The mutable collection is `private`.
- Callers never receive a reference that can mutate the collection.
- Every change passes through a method named in business terms.
- The aggregate validates its own status before allowing updates.
- `lines()` returns an unmodifiable copy, preventing ownership leakage.

In real production code, `CartLine` should also be an immutable value object. If quantity needs to be increased for an existing product, define `increaseQuantity` or `changeQuantity` explicitly and enforce bounds. Never let callers mutate line fields directly.

### Exercise 2

Move the cart list into private state inside `CheckoutDraft`.

1. Remove getters returning mutable collections.
2. Add methods for each business action.
3. Ensure a checked-out draft cannot be modified.
4. Add validation for valid quantities.
5. Return an immutable snapshot for queries or response mapping.

**Deliverable:** an aggregate that prevents external code from mutating collections directly, with tests covering basic invariants.

## 6. Step 4 — Declare a Repository Port

Cart state needs to outlive a single request and may be accessed across multiple instances. It should not be kept in a process-local static map. Put storage behind a port:

~~~java
public interface CheckoutDraftRepository {
    Optional<CheckoutDraft> findById(CheckoutId id);

    void save(CheckoutDraft draft);

    void delete(CheckoutId id);
}
~~~

The application service depends on this contract:

~~~java
public final class CartApplicationService {
    private final CheckoutDraftRepository drafts;

    public CartApplicationService(CheckoutDraftRepository drafts) {
        this.drafts = Objects.requireNonNull(drafts);
    }

    public void addItem(
            CheckoutId checkoutId,
            CustomerId customerId,
            ProductId productId,
            int quantity
    ) {
        CheckoutDraft draft = drafts.findById(checkoutId)
                .orElseThrow(() -> new DraftNotFoundException(checkoutId));

        ensureOwner(draft, customerId);
        draft.add(productId, quantity);
        drafts.save(draft);
    }

    private void ensureOwner(
            CheckoutDraft draft,
            CustomerId customerId
    ) {
        if (!draft.customerId().equals(customerId)) {
            throw new DraftAccessDeniedException(draft.id());
        }
    }
}
~~~

This example assumes the aggregate exposes `customerId()` to verify ownership. Authorization policy can live in the application layer or a dedicated policy depending on architecture, but authorization checks must occur before returning or modifying data. Never trust a `customerId` sent by the client without verifying it against the authenticated principal.

The repository adapter can use a database, document store, or an in-memory implementation for tests. The application service does not need to know the storage mechanism.

The repository should return an aggregate loaded for the current operation, rather than holding a shared mutable instance across requests. With ORMs, understand persistence contexts and transaction scopes to avoid accidentally sharing entities across threads. With in-memory adapters, use a fresh instance per test or explicit synchronization and versioning; never turn it into a global static cache.

## 7. Step 5 — Pass Identity Explicitly Through the API

Global state often hides a question: whose state or which session is the caller operating on? Put identity into the command:

~~~java
public record AddCartItemCommand(
        CheckoutId checkoutId,
        ProductId productId,
        int quantity
) {}
~~~

The principal is extracted at the security boundary:

~~~java
@RestController
public final class CartController {
    private final CartApplicationService carts;

    public CartController(CartApplicationService carts) {
        this.carts = carts;
    }

    @PostMapping("/checkouts/{checkoutId}/items")
    public void addItem(
            @PathVariable CheckoutId checkoutId,
            @RequestBody AddItemRequest request,
            Authentication authentication
    ) {
        CustomerId customerId = customerIdOf(authentication);
        carts.addItem(
                checkoutId,
                customerId,
                request.productId(),
                request.quantity()
        );
    }
}
~~~

The controller is a concrete adapter, so it may know HTTP and Spring Security. The application service receives internal identifier types and ports—not `HttpServletRequest`, `SecurityContextHolder`, or `ApplicationContext`.

Do not use `ThreadLocal` or a static current-user field to pass identity through business code. That breaks easily across thread pools, async execution, or reactive pipelines. Passing identity or a narrow context through calls makes dependencies and ownership visible.

## 8. Step 6 — Wire Implementations at the Composition Root

The application service receives the repository via constructor. The composition root or framework wiring selects the adapter:

~~~java
@Configuration
class CartConfiguration {
    @Bean
    CartApplicationService cartApplicationService(
            CheckoutDraftRepository drafts
    ) {
        return new CartApplicationService(drafts);
    }
}
~~~

The database adapter is registered separately:

~~~java
@Repository
public final class JpaCheckoutDraftRepository
        implements CheckoutDraftRepository {
    // Maps aggregate to entity and persists via JPA.
}
~~~

The container only constructs the object graph. It must never be passed into `CheckoutDraft` or `CartApplicationService` so those classes look up beans themselves.

For tests, an in-memory repository can be passed directly. For production, wiring provides the database adapter. State ownership belongs to the aggregate and repository, while the container owns only dependency instantiation.

## 9. Step 7 — Protect Concurrent Updates

Removing a static map does not automatically eliminate all race conditions. If two requests load the same draft, each mutates its own copy, and both save, the later update can overwrite the earlier one.

For example:

1. Request A reads version 4.
2. Request B reads version 4.
3. A adds product X and saves version 5.
4. B adds product Y based on version 4 and overwrites version 5.
5. Product X can be lost.

If state is stored in a database, optimistic locking can be used:

~~~java
@Entity
class CheckoutDraftEntity {
    @Id
    private UUID id;

    @Version
    private long version;

    // Persistence fields
}
~~~

When two transactions update the same version, one transaction receives an optimistic lock conflict. The application must decide whether to return a retryable error, reload and reapply the command, or ask the caller to retry. Do not retry blindly if the command has external side effects outside the database.

Other mechanisms depending on requirements:

- Transactions with row locks when updates must be serialized.
- Atomic updates for a single simple transformation.
- Partitioning by `CheckoutId` so the same session is processed sequentially.
- Idempotency keys so retried requests do not produce duplicate side effects.

Select the mechanism based on invariants and actual load. `ConcurrentHashMap` protects only individual map operations; it does not automatically protect an aggregate's read-modify-write sequence or consistency across multiple instances.

## 10. Step 8 — Write Tests Proving Ownership

Tests must demonstrate that state belongs to each individual draft and no mutable references leak.

~~~java
@Test
void twoCheckoutDraftsDoNotShareLines() {
    CheckoutDraft first = new CheckoutDraft(
            CheckoutId.random(),
            CustomerId.of("customer-1")
    );
    CheckoutDraft second = new CheckoutDraft(
            CheckoutId.random(),
            CustomerId.of("customer-2")
    );

    first.add(ProductId.of("book"), 1);

    assertEquals(1, first.lines().size());
    assertTrue(second.lines().isEmpty());
}
~~~

Snapshot test:

~~~java
@Test
void returnedLinesCannotMutateDraftState() {
    CheckoutDraft draft = anOpenDraft();
    draft.add(ProductId.of("book"), 1);

    List<CartLine> snapshot = draft.lines();

    assertThrows(
            UnsupportedOperationException.class,
            () -> snapshot.clear()
    );
    assertEquals(1, draft.lines().size());
}
~~~

Invariant test:

~~~java
@Test
void closedDraftCannotBeChanged() {
    CheckoutDraft draft = anOpenDraft();
    draft.close();

    assertThrows(
            DraftAlreadyClosedException.class,
            () -> draft.add(ProductId.of("book"), 1)
    );
}
~~~

These tests run independently without resetting static maps or relying on specific test order. If tests still need to clean global state before/after runs, an unremoved global access path may still exist.

## 11. Step 9 — Test the Repository and Application Boundary

Use a fake repository to test the use case:

~~~java
final class InMemoryCheckoutDraftRepository
        implements CheckoutDraftRepository {
    private final Map<CheckoutId, CheckoutDraft> data = new HashMap<>();

    @Override
    public Optional<CheckoutDraft> findById(CheckoutId id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(CheckoutDraft draft) {
        data.put(draft.id(), draft);
    }

    @Override
    public void delete(CheckoutId id) {
        data.remove(id);
    }
}
~~~

This example suits single-threaded tests. If a fake is used in parallel tests, instantiate a separate instance per test or use appropriate data structures and synchronization. Never turn the fake into a shared static singleton.

Use case test:

~~~java
@Test
void addingItemChangesOnlyTheOwnedDraft() {
    var repository = new InMemoryCheckoutDraftRepository();
    var draft = anOpenDraftFor(CustomerId.of("customer-1"));
    repository.save(draft);
    var service = new CartApplicationService(repository);

    service.addItem(
            draft.id(),
            CustomerId.of("customer-1"),
            ProductId.of("book"),
            2
    );

    assertEquals(2, draft.lines().get(0).quantity());
}
~~~

Add a test rejecting access to another customer's draft. This test protects data ownership and authorization, not just the line-addition result.

## 12. Step 10 — Verify Test Isolation and Parallel Execution

A well-isolated test must pass whether it runs before or after other tests. Make sure to:

- Create a new aggregate in each test.
- Create a new fake repository in each test.
- Avoid holding mutable fixtures in static fields.
- Avoid depending on test execution order.
- Run the suite with parallel execution if the build supports it.
- Verify test data does not leak into other tests.

Example test that catches leftover state:

~~~java
@Test
void freshRepositoryStartsWithoutDrafts() {
    var repository = new InMemoryCheckoutDraftRepository();

    assertTrue(repository.findById(CheckoutId.of("unknown")).isEmpty());
}
~~~

If the repository is shared via a singleton across tests, this test can fail depending on execution order. Creating a dedicated repository per test makes fixture lifecycles explicit.

For database integration tests, use transaction rollbacks or a separate schema/database per test. However, do not rely on rollback if code performs side effects outside the transaction such as publishing events or calling providers; those side effects need fakes or separate boundary tests.

## 13. Step 11 — Define Lifecycle and State Cleanup

Ownership includes ending the lifecycle. A draft can be:

- Created when a customer starts checkout.
- Updated while its status remains `OPEN`.
- Transitioned to `SUBMITTED` when an order is created successfully.
- Transitioned to `EXPIRED` after a period of inactivity.
- Cancelled upon customer request or system policy.

Do not delete data merely because another service thinks it is no longer needed. Define transitions inside the owning aggregate or use case. If history is needed, transition to a terminal state rather than physically deleting immediately.

Example:

~~~java
public void submit(OrderId orderId) {
    ensureOpen();
    if (lines.isEmpty()) {
        throw new EmptyDraftException(id);
    }
    this.status = DraftStatus.SUBMITTED;
    this.orderId = Objects.requireNonNull(orderId);
}
~~~

`submit()` here illustrates an internal aggregate transition; in the earlier class example, the `orderId` field and `submit`/`close` methods belong together in `CheckoutDraft`. In practice, creating an order and transitioning the draft to `SUBMITTED` require a transaction or workflow ensuring half-completed operations do not occur. Across multiple systems, use idempotency and explicit workflow states rather than relying on a global variable.

## 14. Extension Exercise: Replace Global Current Tenant

Another anti-pattern is storing the current tenant in a static field:

~~~java
public final class CurrentTenant {
    public static String id;
}
~~~

Each request assigns the tenant before processing. Two concurrent requests can overwrite each other's value, causing queries to run against the wrong tenant.

Replace with an immutable value object:

~~~java
public record TenantContext(TenantId tenantId) {}
~~~

Pass it across boundaries where tenant isolation applies:

~~~java
public interface TenantOrderQuery {
    List<OrderSummary> findForTenant(
            TenantContext tenant,
            OrderFilter filter
    );
}
~~~

The context holds only tenant identity, not a container of repositories or services. The adapter must verify the tenant from the authenticated principal and enforce tenant conditions in queries. Never trust a client-supplied tenant ID without authorization.

### Exercise 3

Find a mutable `CurrentUser`, `CurrentTenant`, `CurrentRequest`, `CurrentTransaction`, or `GlobalSettings` in your codebase.

1. Identify who writes the value and who reads it.
2. Identify execution paths that may run concurrently or asynchronously.
3. Replace it with an explicitly passed immutable context or appropriately scoped dependency.
4. Write a test proving two requests with two tenants/users cannot see each other's data.
5. Verify logs, traces, and error paths do not accidentally use stale context.

**Deliverable:** a code change and tests protecting isolation.

## 15. Insufficient Fixes

Some changes make code look safer without solving ownership:

| Fix | Why It Is Insufficient | Better Approach |
| --- | --- | --- |
| Changing `HashMap` to `ConcurrentHashMap` | Does not protect aggregate invariants or read-modify-write | Encapsulation and transactions/versioning |
| Adding `synchronized` around a static map | Retains global ownership and can lock the whole system | Choose an owner matching lifecycle and persistence |
| Resetting the map in `BeforeEach` | Tests still rely on global state cleanup | Separate fixture/repository per test |
| Changing `static` to a singleton bean | Multiple requests still share mutable state | Singletons hold stateless dependencies; state belongs to aggregates |
| Putting the map into `ApplicationContext` | Only relocates global state | Repository with clear contract and storage lifecycle |
| Using `ThreadLocal` for current user | Unsafe across async/reactive boundaries if mismanaged | Pass explicit context or security abstraction |
| Copying collections without invariant checks | Callers can still create invalid business state via other APIs | Aggregate methods validate transitions |

## 16. Exercise Completion Criteria

A refactoring is satisfactory when:

- No read/write paths to mutable global state remain for the checkout cart.
- Every draft has a defined identity and owner.
- The aggregate keeps collections private and guards transitions.
- Callers receive only snapshots or query models, never mutable references.
- The application service receives the repository port via constructor.
- The API extracts customer/tenant identity from an authenticated source and passes it explicitly.
- The storage adapter supports the required lifecycle and handles concurrent updates.
- Tests prove two drafts are independent and tests do not depend on execution order.
- Tests check access control, terminal states, and retry/idempotency as required.
- The test suite runs reliably without resetting global state.

### Capstone Exercise

Refactor a small module:

1. Select a mutable global state with at least two consumers.
2. Draw a read/write diagram and describe the current lifecycle.
3. Identify the new aggregate or owner.
4. Encapsulate state and turn mutations into meaningful methods.
5. Define a port for persistence or resources if state must outlive a request.
6. Pass required identity/context through the API.
7. Wire implementations at the composition root.
8. Write appropriate unit tests, application tests, and integration/contract tests.
9. Run related isolation and concurrency tests.
10. Document which consumers became less coupled and how future changes will be constrained.

### Self-Assessment Questions

1. Does the state being refactored belong to a request, session, aggregate, or application?
2. Who has permission to mutate the state and who has read-only access?
3. Which invariants must be protected in one single place?
4. Why can a thread-safe collection still suffer lost updates?
5. When is a context object valid data and when does it become a service locator?
6. Which test proves two sessions are independent?
7. When running multiple application instances, where is state stored and synchronized?
8. When a request retries after a timeout, how do you avoid creating an order or charging twice?

## 17. Conclusion

Replacing global state with explicit ownership begins by identifying who owns the data, how long it lives, and which behaviors may change it. Aggregates protect invariants; repository ports manage storage; application services orchestrate; adapters extract identity and context at authenticated boundaries; the composition root wires implementations.

When ownership is expressed in code structure, components can no longer arbitrarily mutate shared state. Tests can build isolated fixtures, requests can run concurrently with clear isolation, and storage or runtime changes rarely leak into business logic. Changing `static` to a singleton or concurrent collection only alters the storage mechanism; explicit ownership and lifecycle are what must be designed clearly.
