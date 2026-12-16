# Separating State by Request, Session, or Component When Needed

An application typically has data with varying lifetimes. Some data is needed only during a single processing pass, some is tied to a user's working session, and some serves only a UI widget or a single module. Dumping everything into global variables, stateful singletons, or a shared store lets concurrent flows accidentally read and overwrite each other's data.

Loosely coupled design requires selecting an appropriate *lifetime/scope* for each kind of state: *request-scoped*, *session-scoped*, or *component-scoped*. Separating scopes restricts where data is visible and modifiable, reduces sharing of mutable state, and clarifies which component is responsible for durable data.

After this lesson, learners will be able to classify state by lifetime, pick appropriate scopes, avoid using singleton or global state for per-request/per-user/per-component data, and test isolation and collaboration boundaries.

## 1. What Is State Scope?

State scope defines **how long state lives, who can access it, and who has authority to modify it**. Common scopes include:

- **Request-scoped:** data meaningful only during a single request or specific task execution.
- **Session-scoped:** data tied to a user interaction session, potentially spanning multiple requests.
- **Component-scoped:** data serving only a single object, module, or UI component over its lifetime.
- **Application-wide shared:** data accessed across many requests or components, typically intended for immutable configuration, controlled caches, or business state managed by a single owner.
- **Durable storage:** data that must survive across sessions, runs, or deployments; it requires a persistent store and a clear business owner.

Scope is not merely where a variable is declared. It is an architectural decision about lifetime, access permissions, consistency, and update accountability. Choosing a scope that is too broad causes unnecessary data sharing; choosing one that is too narrow can lose data across steps that must coordinate or create hard-to-sync duplicates.

## 2. Why Separate State?

### 2.1. Prevent Data Leakage Between Requests

If a shared service stores `currentUserId` in a mutable field, two concurrent requests can overwrite each other's value. Processing results can end up attached to the wrong user, tenant, or permissions.

### 2.2. Reduce Contention and Overwrites

State belonging to a single request or component does not need to be shared with other flows. Narrowing scope reduces how many places can write, reduces locking needs, and clarifies where synchronization is actually required.

### 2.3. Clarify Lifetime and Responsibility

Temporary data can be freed when a request ends; session data can expire on logout or timeout; UI state can disappear when a component unmounts. Explicit lifetimes prevent retaining data too long or deleting it prematurely.

### 2.4. Support Independent Testing

When state is bounded to a request or component, tests can construct a fresh scope for each case. Tests become less dependent on execution order and less affected by leftover data from prior cases.

## 3. Request-Scoped State

Request-scoped state exists for the duration of handling one specific request. It suits data needed throughout a request that must not persist to the next request.

Examples:

- Correlation ID or trace ID to link logs and traces for a request.
- Language, timezone, or formatting preferences resolved for the current request.
- Verified authentication details and permission scopes allowed during that execution.
- An accumulator or intermediate data structure serving a single use case.
- A short-lived cache of data read within the same request to avoid duplicate queries.

Do not store durable business data, shopping cart state needed beyond the request, or outcomes requiring reprocessing after the request ends in request scope. Once the request finishes, this scope should be released.

### 3.1. Avoid Storing the Current Request in a Mutable Singleton

The example below is dangerous in concurrent applications:

```java
class RequestTracker {
    // One instance shared by many requests.
    private String currentUserId;

    void beginRequest(String userId) {
        currentUserId = userId;
    }

    void process() {
        // May read another request's userId.
        audit(currentUserId);
    }

    private void audit(String userId) {
        // Write audit...
    }
}
```

If request A writes `user-A`, and request B writes `user-B` before A calls `process`, request A may write an audit record under B's identity. Because the bug depends on execution timing, it is hard to reproduce.

### 3.2. Pass Per-Request Data Explicitly

A clearer approach creates an immutable context per request and passes it to operations that need it:

```java
record RequestContext(
    String requestId,
    String actorId,
    String tenantId,
    String locale
) {}

class OrderApplicationService {
    OrderResult createOrder(
        RequestContext context,
        CreateOrderCommand command
    ) {
        // Uses the context of the specific request being processed.
        audit(context.actorId(), context.requestId());
        return createForTenant(context.tenantId(), command);
    }

    private void audit(String actorId, String requestId) {
        // Write audit...
    }

    private OrderResult createForTenant(
        String tenantId,
        CreateOrderCommand command
    ) {
        // Process use case...
        return new OrderResult("created");
    }
}
```

Each request has its own `RequestContext`. The service can be a stateless singleton because per-request data is passed via parameters rather than stored in shared fields. Context should contain only values that are needed and immutable for that processing pass; do not turn it into an arbitrary grab-bag holding every dependency or application object.

### 3.3. Be Careful with ThreadLocal and Async Processing

Some frameworks provide request context or thread-bound context storage. This can be convenient, but you must ensure context is cleared after the request and propagated properly when work hops to another thread, executor, coroutine, or message handler. `ThreadLocal` does not automatically follow async work; misused, it can lose context or leak data across tasks reusing pooled threads.

For background tasks or async processing, pass required values explicitly inside commands/messages or use framework-supported, tested context propagation. Never assume the original request still exists after the response has been sent.

## 4. Session-Scoped State

Session-scoped state persists across multiple requests within a single interactive session. It fits short-term information that must be maintained as a user navigates screens or sends consecutive requests.

Examples may include:

- A temporary shopping cart ID or unpersisted selections before becoming an order.
- Session language or UI preferences.
- State of a multi-step flow, such as the current step of a wizard form.
- A short-lived reference to an in-progress transaction.

A session should not become a store for entire user profiles, authoritative permissions, or long-lived business state. Critical data should be persisted by the owning component and re-verified on each relevant operation.

### 4.1. Store Only Needed Information

For instance, a session can hold `cartId` instead of holding an entire ORM entity graph for the cart. When reading or updating the cart, the application sends requests to `CartService`, the owner of cart state.

```java
record UserSession(String sessionId, String cartId, String locale) {}

class CheckoutController {
    private final CartPort carts;

    CheckoutController(CartPort carts) {
        this.carts = carts;
    }

    CartSummary currentCart(UserSession session) {
        return carts.getSummary(session.cartId());
    }
}
```

The session retains the reference and preferences needed for the experience; `CartPort` manages cart data. If the cart must survive logout, cross-device login, or session expiration, cart data needs durable storage per business policy.

### 4.2. Managing Expiration and Logout

Sessions have their own lifecycle. The system must define maximum idle timeouts, absolute expiration times, how sessions are invalidated on logout, and how in-progress data is handled. If sessions span multiple application instances, use an appropriate shared store or routing/synchronization design so subsequent requests find the right session.

Never assume sessions always live in a single instance's memory. Load balancers may route the next request to a different instance; distributed deployments need a session store or explicitly designed routing and synchronization.

### 4.3. Beware Concurrent Updates in the Same Session

A user may open multiple tabs or trigger concurrent requests within one session. If two requests simultaneously mutate a cart object stored in the session, lost updates can still happen. Session scope isolates users from other sessions, yet does not automatically serialize operations within the same session.

For critical state, use versioning, optimistic locking, transactions, or atomic updates at the owner. Do not treat session scope as a business-data synchronization mechanism.

## 5. Component-Scoped State

Component-scoped state belongs to the lifecycle of a specific component. This concept applies to user interfaces, application modules, or dedicated processing objects.

In a UI, state needed solely by one widget can live inside that component:

- Open/closed state of a dropdown menu.
- Unsaved input text in a search box.
- Currently selected tab in a panel.
- Error or loading display state for a UI section.
- Temporary filters affecting only one list.

React example:

```jsx
import { useState } from "react";

function SearchPanel() {
  const [query, setQuery] = useState("");
  const [expanded, setExpanded] = useState(false);

  return (
    <section>
      <button onClick={() => setExpanded(value => !value)}>
        Filters
      </button>
      {expanded && (
        <input
          value={query}
          onChange={event => setQuery(event.target.value)}
          aria-label="Search keywords"
        />
      )}
    </section>
  );
}
```

`query` and `expanded` serve only `SearchPanel`. Other components have no need to read or directly alter those two values. When the component unmounts from the UI, local state can be garbage-collected.

If state must be shared across multiple components in the same UI flow, lift it to a common parent or a clearly scoped store. Do not place every UI state into a global store just because multiple places can access it. If state must survive page reloads, devices, or sessions, choose an appropriate persistent store instead of relying on component lifecycle.

## 6. Comparing State Scopes

| Scope | Lifetime | Good Fit For | Avoid |
|---|---|---|---|
| Request-scoped | One request or task | Request ID, locale, actor context, intermediate data | Storing state needed in subsequent requests |
| Session-scoped | Multiple requests in one session | Temporary cart ID, form steps, session preferences | Storing entire authoritative business state or unnecessary sensitive data |
| Component-scoped | Lifetime of one component/module | Selected tab, unsaved input, loading state | Data that must outlive component destruction |
| Application-wide shared | Application or cache lifetime | Immutable config, synchronized caches with eviction policies | Storing current user info in mutable singletons |
| Durable storage | Across requests, sessions, and restarts | Orders, accounts, saved carts | Keeping only in request/session memory |

Choose the smallest scope that satisfies lifetime and sharing needs. When multiple components need data, decide whether they need the same source of truth or just a read copy; that determines whether to use APIs, events, read models, or caches.

## 7. Application-Wide Shared State: When Is It Reasonable?

Not all shared state is bad. An application may need:

- Configuration loaded once and immutable for the instance's lifetime.
- Immutable lookup tables or rarely changing reference data.
- Caches with clear ownership, keys, expiration policies, and invalidation mechanisms.
- Connection pools or shared resources managed safely by libraries.

Risk emerges when shared mutable state contains per-request or per-user data, or when multiple components can write without coordination rules. When using a shared cache for business data, establish that the cache is only a copy, who updates it, how stale data is handled, and which source is authoritative.

A stateless singleton can be safely used across concurrent requests if it stores no mutable per-request data in instance fields and its dependencies also satisfy concurrency requirements. A singleton does not mean global state is safe; examine the entire object graph it holds.

## 8. Distinguishing Scope from Data Ownership

Scope answers how long data lives and who can see it. **Ownership** answers which component is accountable for meaning, rules, and updates to the data. The two concepts are related, not interchangeable.

For example, `UserSession` may hold a `cartId` at session scope, while `CartService` still owns the contents and rules of the shopping cart. A `RequestContext` may carry `tenantId`, yet the request context has no authority to decide which tenants are authorized; that must be authenticated and authorized at business boundaries.

Never treat placing data in a dedicated scope as an authorization control. Identity, tenant, permissions, and validity must still be checked whenever impactful operations run.

## 9. Organizing Dependencies by Scope

Dependency Injection containers typically support multiple scopes, so you must understand each object's lifetime:

- A singleton service should be stateless or hold only concurrency-safe dependencies.
- A request-scoped object should only be accessed within its corresponding request; injecting it into a singleton requires an appropriate proxy/provider mechanism or passing context explicitly.
- A session-scoped object must be protected against concurrent requests within the same session and have an expiration policy.
- A component-scoped store should be created and disposed alongside the component that owns it.

Never inject a short-lived object into a long-lived object in a way that keeps a reference alive past its valid scope. For instance, a singleton holding a request object directly may keep referencing request data after the request ends. Use factories/providers, framework proxies, or call-site parameters, and verify actual lifetimes with tests.

Dependency Inversion still applies here: consumers depend on abstractions for needed capabilities. Dependency Injection selects the implementation and appropriate scope. However, dependency scope must match consumer lifetime; abstractions do not automatically solve lifetime mismatches.

## 10. Migrating State Out of Globals or Mutable Singletons

When discovering state held in too broad a scope, refactor step by step:

1. **Identify the data and its true lifetime.** Determine whether it belongs to a request, session, component, application, or durable storage.
2. **Find all reads and writes.** Locate consumers, writers, async flows, and initialization/cleanup sites.
3. **Select the owner.** Identify the module or service responsible for rules and source of truth.
4. **Create a dedicated scope.** Use per-request context, a session store, or local component state depending on lifetime.
5. **Pass data via explicit contracts.** Use parameters, commands, queries, or ports instead of accessing global variables.
6. **Persist durable data in the owner's store.** Do not rely on ephemeral memory if data must survive requests, sessions, or restarts.
7. **Handle concurrency and expiration.** Add transactions, versioning, locks, idempotency, or expiration policies as needed.
8. **Remove legacy access paths.** Delete global state only after consumers have migrated and tests confirm behavior.

Do not split state solely to add extra layers or stores. If two values always share the same owner, lifetime, and consistency rules, keeping them together can make sense. Split when lifetime, access permissions, reasons for change, or sharing levels differ.

## 11. Testing Isolation and Lifecycles

Tests must prove data from one scope does not leak into another and is released on time.

1. **Request isolation tests:** run two concurrent requests with different actors/tenants and confirm outputs, logs, and audit entries use the right context.
2. **Request cleanup tests:** confirm per-request context or resources are cleared after request completion, including error paths.
3. **Session lifecycle tests:** confirm data persists across requests in the same session, stays isolated across two sessions, and is deleted/expired per policy.
4. **Concurrent requests in one session tests:** verify cart updates or multi-step flows do not lose data when a user opens multiple tabs.
5. **Component lifecycle tests:** confirm local state does not leak across component instances and unmount/remount behavior matches requirements.
6. **Singleton thread-safety tests:** send concurrent calls to a shared service and confirm no request data is retained in instance fields.
7. **Context propagation tests:** verify actor, tenant, or trace context propagates properly across executors, messages, or async tasks.

Unit tests alone are usually insufficient for distributed session stores, thread reuse, or database concurrency. Those behaviors require integration tests or testing in an environment configured equivalently to production.

## 12. Common Mistakes When Choosing Scope

| Mistake | Consequence | Resolution |
|---|---|---|
| Storing `currentUser` in a mutable singleton | Concurrent requests can mix up identities | Pass request context or use proper request scope |
| Storing full entities in session | Session bloats, couples to ORM, and is hard to sync | Store needed IDs/references; business data stays with owner |
| Using global store for all UI state | Components become interdependent and hard to test | Keep state in component or appropriate common parent |
| Using request scope for multi-request data | Data vanishes after the request | Use session or durable storage per requirements |
| Assuming sessions eliminate race conditions | Multiple tabs can update the same session concurrently | Use versioning, transactions, or synchronization at owner |
| Using `ThreadLocal` for async tasks without propagating context | Lost context or data leaks across reused threads | Pass context explicitly or use tested propagation |
| Confusing private scope with authorization | Users can access data outside permitted boundaries | Enforce authorization and tenant checks at every boundary |

## 13. Self-Assessment Checklist

- Should the data live for one request, one session, one component, or durably?
- Who is the business owner and source of truth for the data?
- Do any global variables or mutable singletons hold per-request or per-user data?
- Which components genuinely need to read or modify the data?
- Does request context propagate accurately across asynchronous processing?
- Do sessions have clear expiration, logout, and distributed storage policies?
- Is component state placed in the smallest appropriate scope?
- Have concurrent requests, repeated updates, and consistency been addressed?
- Do tests verify isolation, cleanup, expiration, and context propagation?

When state is accessed from multiple places, determine whether those places need the same source of truth or merely a read copy. Choose scope by lifetime, choose owner by business responsibility, and publish contracts suited to each need.

## Conclusion

Separating state by request, session, or component constrains lifetime and access scope to match actual needs. Request scope suits per-execution context and temporary data; session scope suits short-term data across multiple requests; component scope suits local state for a UI section or module. Business data needing durability must still belong to a clear owner and persistent store. Combining appropriate scopes with explicit contracts, Dependency Injection, concurrency control, and boundary testing reduces unnecessary state sharing and improves maintainability.
