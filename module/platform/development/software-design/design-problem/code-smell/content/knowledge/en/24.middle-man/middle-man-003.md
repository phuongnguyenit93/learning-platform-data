# Eliminating Unnecessary Forwarding That Only Increases Navigation Cost

An order lookup request passes through **OrderController → OrderLookupFacade → OrderLookupService → OrderSummaryReader**. When needing to change how data is read, a developer opens the first three classes only to find each one calls the identically named method on the next class and returns the exact result. The intermediary classes check no invariants, transform no data, control neither errors nor access permissions, and protect no distinct public contract. The call path is longer, yet design value has not increased.

This may be a **Middle Man (redundant intermediary)**: a class, function, or module that exists primarily to **delegate/forward** work to another place while owning no responsibility clear enough to offset navigation overhead, extra dependencies, dependency injection registrations, and maintenance cost. Refactoring techniques may include **Remove Middle Man**, **Inline Class**, **Inline Function**, or pointing callers to an existing contract. However, a thin controller, stable facade, adapter, permission-checking class, or transaction boundary **is not automatically a smell** even if its method body is only a few lines long.

In the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, learners practice identifying Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery using context, tests, and change evidence, and then choosing a refactoring rather than making mechanical edits. This lesson belongs to the **Middle Man** chapter and centers on the question: **“Which responsibility or contract does this forwarding layer protect? If it is removed, what is actually lost?”**

## 1. Learning Objectives

After this lesson, you can:

1. Identify **Middle Man** from forward-only methods, behaviorless wrapper chains, and thin classes lacking an independent reason to change.
2. Distinguish **valuable delegation** from **redundant delegation** based on security, API contracts, infrastructure isolation, transactions, auditing, caching, use-case organization, and ownership.
3. Read a call graph to identify which step merely increases **navigation cost** and which step genuinely transforms or protects data.
4. Refactor a TypeScript example from **Controller → Facade → Service → Reader** to a shorter path while preserving permission checks, not-found handling, and response contracts.
5. Choose **Remove Middle Man**, **Inline Class**, **Inline Function**, or keeping an **Adapter/Facade/Port** with verified reasoning.
6. Write unit/contract/integration tests protecting outputs, errors, call counts, check ordering, side effects, and compatibility.
7. Evaluate effectiveness through clarity of responsibility, dependencies, change scope, and time to locate edit points; avoid drawing conclusions solely from class or line counts.

## 2. What Is a Middle Man, and What Is Not?

**Delegation** is when one component asks another component to do work. Delegation is an important design tool: a controller passes a request into a use case; an application service asks a repository to read data; an adapter calls an SDK using the provider's protocol. Having delegation does not mean having a smell.

**Middle Man** appears when most of a component's value is merely **forwarding calls** while callers still have to navigate a more complex path, and the intermediary class hides no boundary or rule that needs to be preserved.

Condensed example:

~~~ts
class OrderLookupFacade {
  constructor(private readonly service: OrderLookupService) {}

  findById(id: string) {
    return this.service.findById(id);
  }
}
~~~

The snippet above is **a candidate for inspection**, not yet sufficient evidence for deletion. If the facade is a versioned public API with many consumers, it has compatibility value. If it protects auditing via a decorator or a DI container interceptor, the responsibility may **not be visible in the method body**. Conversely, if it is only an internal class with no distinct contract or side effects, it may be a redundant navigation step.

### 2.1. The Decision Question

> If the caller directly calls the delegated component, are **behavior, access control, contracts, coupling level, and modifiability** still properly preserved?

If the answer is **yes**, the intermediary layer can be removed. If the answer is **no** because it protects an important responsibility, **keep or clarify that responsibility** instead of deleting just to reduce class count.

### 2.2. Quick Comparison

| Signal | Suspected redundant intermediary | Potentially justified intermediary |
| --- | --- | --- |
| Method | Only calls identically named method, passing parameters/results verbatim | Checks permissions, maps DTOs, applies transactions, or translates protocols |
| Contract | No independent consumers, no clear boundary | Public API, infrastructure boundary, or committed port |
| Reason to change | Only changes in lockstep with the underlying service | Has its own policy, lifecycle, or versioning |
| Side effects | None, or adds meaningless logging | Required auditing, metrics, timeouts, or idempotency |
| Dependencies | Adds a class name and wiring without reducing coupling | Isolates an SDK/ORM or enforces dependency direction |
| When removed | Callers lose a hop with no behavior lost | May lose permissions, compatibility, or provider substitutability |

**“Having no logic in the method body”** is not a sufficient condition. You must also inspect metadata, decorators, DI configuration, interceptors, consumers, and runtime execution.

## 3. Signals of a Forwarding Layer Worth Investigating

### 3.1. Multiple Methods Sharing the Same Delegation Pattern

~~~ts
class CustomerRelay {
  constructor(private readonly customers: CustomerService) {}

  get(id: string) {
    return this.customers.get(id);
  }

  list() {
    return this.customers.list();
  }

  updateName(id: string, name: string) {
    return this.customers.updateName(id, name);
  }
}
~~~

If every method simply **passes the exact parameters and returns the exact result**, the class may own no independent decision. However, do not conclude it is useless before checking **public APIs, lifecycles, tracing, interceptors, and permissions**.

### 3.2. Long Call Path Where Each Step Cannot Explain What It Does

~~~mermaid
flowchart LR
    A["Controller"] --> B["OrderFacade"]
    B --> C["OrderCoordinator"]
    C --> D["OrderQueryService"]
    D --> E["OrderReader"]
    E --> F["Data source"]
~~~

A long call path can be valid if the layers correspond to **protocol, application, domain, and infrastructure**. But if B, C, and D all just call **getById(id)** unchanged, modifying a query forces readers through impressive-sounding names that actually hold no responsibility.

### 3.3. DI Container Has Too Many Forwarding Bindings

For instance, **OrderFacade → OrderService → OrderManager → OrderRepository** each have one implementation and add no independent behavior. To run a business test, the author has to instantiate or mock multiple forward-only objects. This is a **testing and navigation cost**, especially when a tiny change requires updating a chain of constructors.

Conversely, **dependency injection** might attach security or monitoring decorators to those bindings. Having **one implementation** should not be treated as conclusive proof that an interface or adapter is unnecessary.

### 3.4. A Rename or Contract Change Must Pass Through Many Wrappers

If renaming **findById** or adding a genuinely required parameter forces synchronized edits across multiple facades/services/helpers that do not even process that parameter, this can signal **Shotgun Surgery** caused by forwarding layers. You still must verify whether those edits exist to preserve **a public contract or anti-corruption layer**.

### 3.5. Class Exists Only to “Look Architectural”

Names like **UniversalCoordinator**, **AbstractMediator**, or **GenericDelegator** are not errors by themselves. The signal is that the team cannot explain:

- Which invariant/contract does that component protect?
- What will change independently in this class?
- Who uses it as a boundary?
- If it is removed, **what** will callers depend on directly?

Lacking clear answers is a reason to **investigate**, not to delete automatically.

## 4. Running Scenario: Reading an Order Summary

Suppose an API has an internal endpoint for viewing an order summary, with an illustrative contract:

1. Receives an authenticated **actorId** and an **orderId** matching **ORD-** plus six uppercase letters/digits.
2. **Checks permission to view the order before reading the summary**; an unauthorized actor must not query order data.
3. If the order does not exist, returns a business error mapped by the HTTP layer to an appropriate status.
4. If it exists, returns **orderId**, **status**, and **totalCents** accurately from the read data; does not expose the entire entity or DB record.
5. The **OrderSummaryReader** layer is responsible for reading the projection; query changes belong to infrastructure, not the controller.

These conditions are **assumptions for learning**, not complete security for a real API. In a multi-tenant system, read permissions may need to be enforced directly inside the query or through a leak-resistant policy; checking permissions before reading does not by itself address concurrent permission changes or specific transaction requirements.

### 4.1. Shared TypeScript Contracts

~~~ts
type OrderStatus = "draft" | "confirmed" | "shipped";

type OrderSummary = Readonly<{
  id: string;
  status: OrderStatus;
  totalCents: number;
}>;

type OrderResponseDto = Readonly<{
  orderId: string;
  status: OrderStatus;
  totalCents: number;
}>;

interface OrderSummaryReader {
  findById(id: string): Promise<OrderSummary | null>;
}

interface OrderSummaryAuthorizer {
  assertCanRead(actorId: string, orderId: string): Promise<void>;
}

function assertValidOrderId(orderId: string): void {
  if (!/^ORD-[A-Z0-9]{6}$/.test(orderId)) {
    throw new Error("INVALID_ORDER_ID");
  }
}

function toOrderResponseDto(summary: OrderSummary): OrderResponseDto {
  return {
    orderId: summary.id,
    status: summary.status,
    totalCents: summary.totalCents
  };
}
~~~

In this example, **OrderSummary** is a read model already validated by the storage layer, and **OrderResponseDto** is the response contract. In production, you must validate untrusted data sources, status/cent validity, permissions, tenants, HTTP error encoding, and sensitive information at their respective boundaries.

### 4.2. Illustrative Reader: Different Role from a Middle Man

~~~ts
class InMemoryOrderSummaryReader implements OrderSummaryReader {
  constructor(
    private readonly records: ReadonlyMap<string, OrderSummary>
  ) {}

  async findById(id: string): Promise<OrderSummary | null> {
    const found = this.records.get(id);
    return found ? { ...found } : null;
  }
}
~~~

This is a **simulated adapter for illustration/testing**, not SQL query code. It hides storage details and returns a copy of primitive-only data, so callers do not receive a reference to the internal Map. In a real system, the reader may use SQL, a search index, or another API and must define data freshness guarantees.

## 5. Before Refactoring: Two Classes That Only Forward

~~~ts
class OrderLookupService {
  constructor(private readonly reader: OrderSummaryReader) {}

  findById(id: string): Promise<OrderSummary | null> {
    return this.reader.findById(id);
  }
}

class OrderLookupFacade {
  constructor(private readonly service: OrderLookupService) {}

  findById(id: string): Promise<OrderSummary | null> {
    return this.service.findById(id);
  }
}

class OrderControllerBefore {
  constructor(
    private readonly facade: OrderLookupFacade,
    private readonly authorization: OrderSummaryAuthorizer
  ) {}

  async get(actorId: string, orderId: string): Promise<OrderResponseDto> {
    assertValidOrderId(orderId);
    await this.authorization.assertCanRead(actorId, orderId);

    const summary = await this.facade.findById(orderId);
    if (summary === null) throw new Error("ORDER_NOT_FOUND");

    return toOrderResponseDto(summary);
  }
}
~~~

**OrderLookupService** and **OrderLookupFacade** share the same signature as **OrderSummaryReader**, merely passing the ID and returning the Promise. Within the example's scope:

- They do not validate, transform data, apply rules, or limit read counts.
- They have no external public consumers or separate versioning.
- They carry no transaction, permission, audit, or caching logic.
- They do not alter errors, results, or the call lifecycle.

Thus both classes are **Middle Man candidates**. Conversely, **OrderControllerBefore** still performs **orderId validation, authorization calls, and response mapping**, so its responsibility is not mere forwarding.

### 5.1. Navigation Cost of the Call Path

~~~mermaid
flowchart LR
    A["OrderControllerBefore"] --> B["OrderLookupFacade"]
    B --> C["OrderLookupService"]
    C --> D["OrderSummaryReader"]
    D --> E["Projection / DB"]
~~~

When asking “where is the orderId data filtered?”, a maintainer has to read two extra classes just to confirm they do nothing. Each time another read method is added, the team may have to add the signature in three places without creating new behavior. This is a **real cost**, even though the runtime overhead of two in-process function calls is usually tiny compared to data querying.

### 5.2. Do Not Conclude by Class Count Alone

A five-box call path is not enough to prove a smell. If **OrderLookupService** is used by multiple entry points and holds a mandatory policy, while the facade is a stable public API, both might be worth keeping. **This lesson intentionally assumes the two classes add no extra value** to establish the basis for refactoring.

## 6. After Refactoring: Controller Uses the Read Contract Directly

Once verified that no hidden consumers or behavior exist in the two intermediary classes, the controller can depend directly on **OrderSummaryReader**:

~~~ts
class OrderControllerAfter {
  constructor(
    private readonly reader: OrderSummaryReader,
    private readonly authorization: OrderSummaryAuthorizer
  ) {}

  async get(actorId: string, orderId: string): Promise<OrderResponseDto> {
    assertValidOrderId(orderId);
    await this.authorization.assertCanRead(actorId, orderId);

    const summary = await this.reader.findById(orderId);
    if (summary === null) throw new Error("ORDER_NOT_FOUND");

    return toOrderResponseDto(summary);
  }
}
~~~

**What changed**: the constructor receives the reader instead of the facade. **What stayed unchanged**: orderId is validated, the actor is authorized before querying, missing data still reports an error, and response mapping remains intact.

~~~mermaid
flowchart LR
    A["OrderControllerAfter"] --> B["OrderSummaryReader"]
    B --> C["Projection / DB"]
    A --> D["OrderSummaryAuthorizer"]
~~~

This is an example of **Remove Middle Man**: removing two internal classes that hold no responsibility, letting the caller speak to a valuable boundary. **OrderSummaryReader** may remain a necessary port because it hides the data source from the controller; **OrderSummaryAuthorizer** remains the security policy that must be invoked.

### 6.1. Why Not Delete the Reader Too?

If the controller writes SQL or calls the database SDK directly instead of using the reader, it can become tied to query details, infrastructure error codes, schemas, and connections. In a tiny application, direct calls might make sense, but **this example deliberately keeps the read boundary** to illustrate that “reducing layers” differs from “removing every abstraction.”

### 6.2. When the Application Service Must Be Kept

If orders are read through **multiple entry points**—HTTP, batch, GraphQL, event consumer—and **all** must enforce permission checks, tenant checks, masking policies, or auditing, moving that responsibility out of a shared service into only an HTTP controller can open bypass paths. In that case, **an application service or centralized policy/decorator** has real value. Do not extrapolate from a single-endpoint example that every application should let controllers call repositories directly.

### 6.3. Do Not Confuse Structural Changes with Business Changes

If the facade previously had caching or returned **null** instead of throwing, deleting it without migrating that policy will change behavior. In this lesson, the two wrappers are **purely forwarding**; that is the precondition for the substitution to preserve the contract. Production code requires verification via tests and runtime observation rather than trusting class names alone.

## 7. Tests Proving Behavior Is Preserved

The test examples below use **node:assert/strict**, assuming the types/classes in sections 4–6 reside in the same test module or are properly imported. Verify **results and check ordering**, not class count as an end in itself.

### 7.1. Both Call Paths Return the Same Result

~~~ts
import assert from "node:assert/strict";

const readIds: string[] = [];
const authorizationCalls: string[] = [];

const reader: OrderSummaryReader = {
  async findById(id: string) {
    readIds.push(id);
    return {
      id,
      status: "confirmed" as const,
      totalCents: 12_500
    };
  }
};

const authorization: OrderSummaryAuthorizer = {
  async assertCanRead(actorId: string, orderId: string) {
    authorizationCalls.push(actorId + ":" + orderId);
  }
};

const oldController = new OrderControllerBefore(
  new OrderLookupFacade(new OrderLookupService(reader)),
  authorization
);
const newController = new OrderControllerAfter(reader, authorization);

const oldResponse = await oldController.get("ACTOR-1", "ORD-A1B2C3");
const newResponse = await newController.get("ACTOR-1", "ORD-A1B2C3");

assert.deepEqual(newResponse, oldResponse);
assert.deepEqual(newResponse, {
  orderId: "ORD-A1B2C3",
  status: "confirmed",
  totalCents: 12_500
});
assert.deepEqual(readIds, ["ORD-A1B2C3", "ORD-A1B2C3"]);
assert.deepEqual(authorizationCalls, [
  "ACTOR-1:ORD-A1B2C3",
  "ACTOR-1:ORD-A1B2C3"
]);
~~~

The two calls in the test execute **sequentially**, because the goal is to compare before/after outputs. If the reader holds mutable state or a cache, test on independent fixtures so the prior call does not affect the next result.

### 7.2. Testing That Permission Checks Are Not Lost

~~~ts
const deniedReadIds: string[] = [];
const deniedReader: OrderSummaryReader = {
  async findById(id: string) {
    deniedReadIds.push(id);
    return null;
  }
};

const deniedAuthorization: OrderSummaryAuthorizer = {
  async assertCanRead() {
    throw new Error("FORBIDDEN");
  }
};

const deniedController = new OrderControllerAfter(
  deniedReader,
  deniedAuthorization
);

await assert.rejects(
  () => deniedController.get("ACTOR-X", "ORD-A1B2C3"),
  /FORBIDDEN/
);
assert.deepEqual(deniedReadIds, []);

await assert.rejects(
  () => deniedController.get("ACTOR-X", "BAD"),
  /INVALID_ORDER_ID/
);
~~~

What matters is that **authorization runs before the reader is called** and invalid-input errors do not “disappear” when wrappers are removed. In a real security system, behavior when an unauthorized actor requests an existing vs. non-existent orderId also depends on anti-enumeration policy; tests must reflect the approved contract.

### 7.3. Testing Not Found, Adapter Errors, and Response Schema

~~~ts
const notFoundReader: OrderSummaryReader = {
  async findById() {
    return null;
  }
};
const allowAll: OrderSummaryAuthorizer = {
  async assertCanRead() {}
};
const controller = new OrderControllerAfter(
  notFoundReader, allowAll
);

await assert.rejects(
  () => controller.get("ACTOR-1", "ORD-A1B2C3"),
  /ORDER_NOT_FOUND/
);
~~~

If the reader throws an infrastructure error, the controller or error-handling boundary must map it according to the shared contract. Do not silently convert database errors into **ORDER_NOT_FOUND** just because the call path was shortened. Real endpoints also need contract tests for **HTTP status, JSON response, headers, authorization, and tracing/auditing**.

## 8. Process to Verify Whether a Class Truly “Only Forwards”

Before deleting, examine both **static call paths and runtime behavior**:

1. **Read methods:** is there mapping, validation, error transformation, caching, retry, or a business rule?
2. **Read instantiation sites:** does the DI container attach interceptors, decorators, scopes, or lazy proxies?
3. **Check consumers:** is the class exported from a package, invoked via reflection, plugins, or a public API?
4. **Check side effects:** do auditing, tracing, metrics, transactions, rate limits, or event publishing occur?
5. **Check dependency direction:** does removing the class force the domain to import an SDK, database, or HTTP?
6. **Check lifecycle:** does the class hold state, caches, mutexes, or dedicated resources?
7. **Check history:** what requirement prompted adding the wrapper? Does that reason still exist?
8. **Check failure behavior:** does it alter error types, exception ordering, timeouts, or null results?

Do not decide using only a tool that searches for **one-line methods**. A one-line method may be wrapped by an **authorization decorator**, whereas a twenty-line method may still only validate and forward multiple parameters with no value.

### 8.1. Candidate Analysis Table

| Finding | Initial interpretation | Next action |
| --- | --- | --- |
| Every method only calls the next layer | Middle Man candidate | Check consumers, DI, and side effects |
| Has a transaction annotation | May be a transaction boundary | Verify where the transaction actually begins |
| Exported as a public package API | Has a contract with consumers | Plan compatibility/deprecation |
| Translates SDK errors to domain errors | Valuable anti-corruption/adapter | Keep or clarify naming |
| Only renames parameters and forwards | May be redundant or a minimal mapper | Check whether schemas and change sources differ |
| Has cache with TTL and invalidation | Owns read-data responsibility | Test caching before considering merging |
| Used by both HTTP and batch | May centralize shared policy | Do not move policy solely into the controller |

## 9. When Not to Delete: Security and Tenant Boundaries

A wrapper can protect a policy that underlying code **cannot or should not know about**:

~~~ts
interface ScopedOrderReader {
  findForActor(
    actorId: string,
    orderId: string
  ): Promise<OrderSummary | null>;
}

class AuthorizedOrderReader implements ScopedOrderReader {
  constructor(
    private readonly reader: OrderSummaryReader,
    private readonly authorizer: OrderSummaryAuthorizer
  ) {}

  async findForActor(
    actorId: string,
    orderId: string
  ): Promise<OrderSummary | null> {
    await this.authorizer.assertCanRead(actorId, orderId);
    return this.reader.findById(orderId);
  }
}
~~~

In this example, the wrapper adds an **authorization rule** before reading. It can be a valuable boundary if multiple callers must comply with the same policy. Replacing it with a direct **reader.findById()** call drops the permission check. A multi-tenant design may need a **scoped database query** rather than splitting authorization and reading; this depends on the threat model and consistency requirements.

### 9.1. Short Method, Non-Trivial Access Control

If authorization is applied via decorators, middleware, or DI interceptors, the method code sometimes is literally **return reader.findById(id)**. Deleting the wrapper without inspecting runtime configuration can drop a **security boundary** while simple unit tests of the method stay green.

### 9.2. Keep Responsibilities Where They Cannot Be Bypassed

If there are multiple entry points, a rule placed only in an HTTP controller can be bypassed by a batch job. Check where **every caller must pass through** and who can access the internal repository. Keeping a security wrapper or scoped reader contract is a well-founded choice, not automatically a Middle Man.

## 10. When Not to Delete: Adapters and Anti-Corruption Layers

An adapter may be only a few lines long yet **translate from an external contract to the application's contract**:

~~~ts
type CaptureRequest = Readonly<{
  orderId: string;
  amountCents: number;
}>;

type CaptureResult = Readonly<{
  providerReference: string;
}>;

interface PaymentGateway {
  capture(request: CaptureRequest): Promise<CaptureResult>;
}

interface ExternalPaymentSdk {
  charge(args: {
    reference: string;
    minorUnits: number;
  }): Promise<{ transactionCode: string }>;
}

class PaymentSdkAdapter implements PaymentGateway {
  constructor(private readonly sdk: ExternalPaymentSdk) {}

  async capture(request: CaptureRequest): Promise<CaptureResult> {
    const result = await this.sdk.charge({
      reference: request.orderId,
      minorUnits: request.amountCents
    });
    return { providerReference: result.transactionCode };
  }
}
~~~

The adapter translates **reference/minorUnits** into the application's language and keeps SDK details in infrastructure. Even with a single provider, the adapter has value for **dependency direction** and an independent contract. If the SDK returns errors, the adapter may also need to normalize timeouts, retryable errors, transaction codes, and idempotency; the example omits those policies.

**Do not move the adapter into a domain entity** just to eliminate a class. The Order domain should not import payment SDKs, configuration keys, or network error codes to enforce a pure invariant.

### 10.1. Very Short Mappers Can Still Be Useful

A one-line mapper from **id** to **orderId** can be worth keeping if **the API schema and domain evolve independently**. For instance, **toOrderResponseDto()** in section 4 retains control over which data is emitted. If there is no contract needing isolation and the mapper is genuinely an identity function, consider inlining it. Decide based on **boundaries**, not just function length.

### 10.2. A Facade Can Be a Real Product Surface

An SDK publishing **Client.getOrder(id)**—even if internally backed by multiple endpoints/formats—is a valuable facade. Even when the method currently forwards to a single backend, it may be a **public contract used by customers**. Deleting it causes a breaking change; versioning, compatibility, and support obligations must be considered.

## 11. When Not to Delete: Transactions, Idempotency, and Auditing

An orchestrating class can add behavior invisible if you only look at the return statement:

~~~ts
interface PaymentCaptureUseCase {
  capture(orderId: string): Promise<void>;
}

interface IdempotencyStore {
  executeOnce(
    key: string,
    operation: () => Promise<void>
  ): Promise<void>;
}

class IdempotentCaptureDecorator implements PaymentCaptureUseCase {
  constructor(
    private readonly inner: PaymentCaptureUseCase,
    private readonly idempotency: IdempotencyStore
  ) {}

  capture(orderId: string): Promise<void> {
    return this.idempotency.executeOnce(
      "capture:" + orderId,
      () => this.inner.capture(orderId)
    );
  }
}
~~~

This is **illustrative responsibility code**, not a complete payment system. **executeOnce** must be implemented with durable mechanisms and explicit contracts for errors, transactions, results, and locking; an in-memory lock is insufficient across multiple processes. Yet this decorator **does not merely forward**: it requires idempotency so a single capture intent does not produce duplicate effects.

### 11.1. How Do Auditing and Logging Differ?

A wrapper that only writes debug logs may not be worth keeping if logging already exists in infrastructure. Conversely, a **mandatory audit trail** for data access or payments can be an **operational/compliance responsibility**. Deleting an audit wrapper to reduce call depth is a significant functional change.

### 11.2. Transaction Boundaries Can Live Outside the Code Body

A method with a transaction annotation/decorator often looks like forwarding, yet the framework **opens and commits/rolls back the transaction** when the call passes through that proxy. Calling the implementation directly can lose the transaction; this change must be tested at the integration layer, not just with mocked unit tests.

### 11.3. Caching Has a Contract Too

A cache wrapper may handle **TTL, invalidation, stampede prevention, and consistency**. Removing it increases read costs or changes data behavior. Conversely, a cache with no consumers, negligible load reduction, and stale-read risks may need context-appropriate simplification. Do not delete or keep based on method count.

## 12. How Does Middle Man Differ from Feature Envy, Lazy Class, and Message Chains?

| Concept | Focus | Distinguishing question |
| --- | --- | --- |
| **Middle Man** | Class primarily forwards calls elsewhere with little independent value | “If callers call behind it directly, what responsibility is lost?” |
| **Lazy Class** | Class does not carry enough value to justify its existence | “Does it have a role worth separating, even without delegating?” |
| **Feature Envy** | A method cares more about another class's data than its own | “Which object or policy does this behavior belong to?” |
| **Message Chains** | Caller navigates through multiple objects to reach data/behavior | “Is it relying on the internal structure of the chain?” |
| **Inappropriate Intimacy** | Two components know too much about each other's details | “Are representations and update rights leaking?” |
| **Speculative Generality** | Building extension points for unverified future variants | “Does this class exist for a real need or an anticipated future?” |

Smells can overlap. A forward-only **OrderFacade** is typically a Middle Man and may simultaneously be a Lazy Class. Yet an **AuthorizedOrderReader**, even with only two methods, holds a real security contract; do not label it just because it is simple.

### 12.1. Deleting a Middle Man Can Create Inappropriate Intimacy

If a wrapper provided a meaningful **order.canShip()**, and after removing it callers read **order.payment.status**, **order.fulfillment.phase**, and assemble the condition themselves, the refactoring **exposed details and scattered responsibility**. You may need Move Method onto Order rather than deleting a meaningful entry point outright.

### 12.2. Deleting a Middle Man Can Create Feature Envy

If a controller starts iterating over OrderLine items and computing subtotals just to avoid **CartService**, we have pulled a domain rule out to the transport layer. Identify the rule's owner and move it to the right place rather than treating the entry-point caller as the home for all logic.

## 13. Choosing the Right Refactoring Technique

### 13.1. Remove Middle Man

Have callers directly call the collaborator performing the behavior when the wrapper adds no value and has no consumers/contracts to retain. For example, removing **OrderLookupFacade** and **OrderLookupService** within the illustrative scope.

### 13.2. Inline Class

If a class has virtually no responsibility besides forwarding or holding a few fields wholly belonging to another class, move the appropriate methods/fields to the responsible owner and remove the class. Do not apply if the class is a **DTO, port, adapter, or boundary with a distinct role**.

### 13.3. Inline Function

If a helper only calls another helper and its name adds no extra semantics, replace callers with the direct call. However, a helper may be a **public API**, security guard, or domain name clarifying intent; check first.

### 13.4. Move Method/Move Function

Sometimes a wrapper exists because behavior was placed in the wrong spot. Instead of just deleting the class, move the decision logic to its proper owner. For instance, the **Cart subtotal** rule belongs on Cart or a responsible policy, while DB connections remain in the repository.

### 13.5. Collapse Hierarchy

If an abstract class with a single subclass merely forwards **super.method()** with no valuable extension point, consider collapsing the hierarchy. However, frameworks, DI proxies, and public subclassing contracts may require keeping it.

### 13.6. Keep the Facade but Name It After Its Real Value

If a facade attaches transactions, auditing, or security, naming it **AuthorizedOrderReader**, **TransactionalCheckout**, or **PaymentSdkAdapter** can make its responsibility clearer. “Middle man” can be a **misdiagnosis caused by an overly generic name**, not a redundant structure.

## 14. Preserving Behavior When Shortening the Call Path

A forwarding layer can accidentally or intentionally alter many things:

- **Input:** normalizing IDs, injecting tenantId, checking required fields.
- **Output:** DTO mapping, sorting, filtering sensitive fields, or turning null into an error.
- **Errors:** catching exceptions, mapping system errors, or performing retries.
- **Ordering:** authorizing before reading, logging before committing, updating before publishing.
- **Side effects:** auditing, metrics, caching, rate limiting, events/outbox.
- **Concurrency:** transactions, locks, versioning, or idempotency.
- **Lifecycle:** initializing clients, binding request context, releasing resources.
- **Contract:** public package exports, REST responses, method signatures, default params.

If a class previously did any item on this list, removing it **is no longer pure Remove Middle Man** if that responsibility is lost. You must either **keep the class** or **move the responsibility accurately to the right place** and test it.

### 14.1. Promises and Errors Are Not Always “Trivial Details”

A **return inner.execute()** method usually preserves Promise rejection, whereas **async/await** can alter stack traces and where errors are handled; a wrapper with **try/catch/finally** also alters errors or cleans up resources. Do not delete just by eyeballing a return line when the method handles cleanup, timeouts, or context propagation via async local storage.

### 14.2. Call Count Is Observable Behavior in Some Contracts

If an adapter promises to send at most one payment command for the same requestId, removing a dedup layer can increase provider calls even if the HTTP response looks identical. In that case, **tests comparing only JSON are insufficient**; side effects, idempotency, and persistence must be tested.

## 15. Public APIs and Non-Breaking Consumer Migration

Suppose **OrderLookupFacade** is exported from an internal SDK and multiple modules cannot upgrade simultaneously. Even if the current implementation merely forwards, immediate deletion is a breaking change.

A generally safe plan:

1. Point new internal callers to **OrderSummaryReader** or the new use case.
2. Keep a **compatibility facade** for a period if required by public contracts.
3. Mark deprecation and document the migration path.
4. Use contract tests to ensure the old facade still returns the right data/errors.
5. Track real consumers; remove the facade at the permitted version and time.

~~~ts
/** @deprecated New callers should use the appropriate OrderSummaryReader. */
class LegacyOrderLookupFacade {
  constructor(private readonly reader: OrderSummaryReader) {}

  findById(id: string): Promise<OrderSummary | null> {
    return this.reader.findById(id);
  }
}
~~~

In this case, **deliberate forwarding to protect compatibility** has real value. Do not hastily call it a code smell to delete; instead, establish an **end-of-life plan or maintenance ownership** for the old API.

### 15.1. When Can a Compatibility Layer Live Long-Term?

If a package has committed to supporting an old API for years, a forwarding layer can exist long-term as a boundary. It carries maintenance cost, yet that cost is paid to honor customer contracts. Its value can only be judged by factoring in **compatibility obligations**.

## 16. Targeted Tests Before/After Refactoring

### 16.1. Business Outcome Tests

Use the same data and expectations for old/new, as in section 7. For real APIs, also verify **status codes, JSON schemas, important headers, and errors**.

### 16.2. Ordering, Permission, and Missing-Data Tests

Test **authorization before read**, no leaks on denial, not-found not turning into forbidden against policy, and infrastructure errors handled per contract. If there are multiple entry points, verify they do not bypass security.

### 16.3. Side-Effect and Transaction Tests

If removing a transaction decorator, run integration tests against a real DB to confirm rollback on failure. If removing an idempotency wrapper, run retry-after-timeout tests. If removing caching, check latency, load, and freshness.

### 16.4. Initialization Configuration Tests

If the application uses a DI container, check **bindings, scopes, proxies, and startup** after deleting classes. Unit tests instantiating classes directly may miss a missing runtime binding.

### 16.5. Compatibility Tests

If you must retain a legacy API adapter, write contract tests for both old and new methods. Remove exports only when versioning policy allows; do not use a green single-module build to assume all external consumers are safe.

### 16.6. Trace-Based Performance Tests

An internal forwarding function usually has tiny CPU cost; the main benefit of removing it may be **reading comprehension effort**. However, if each “middle man” corresponds to a real network hop, RPC, or serialization step, shortening the call path can reduce latency and failure points. Measure **p95/p99, timeout rate, RPC count, and tracing**, rather than counting static methods and guessing speed.

## 17. Step-by-Step Refactoring Workflow

### Step 1. Pick a Concrete Change Flow

For example: “Changing how OrderSummary is read forces edits through two forward-only classes.” Record the call path and symptoms: places to open, wiring to edit, and tests needing mocks.

### Step 2. Label the Function at Each Stop

For each class, note: validation, authorization, mapping, domain rule, transaction, caching, adapter, public contract, or **delegation only**. Never remove a layer whose effect you do not understand.

### Step 3. Find Consumers Outside the Main Path

Check other modules, batch jobs, plugins/reflection, DI config, monitoring/tracing, subclasses, and public APIs. A class that looks redundant in a controller may be a shared system entry point.

### Step 4. Record Behavior with Tests/Traces

Before editing, test inputs/outputs, errors, call ordering, and side effects. Note transaction or security decorators if present. Separate bugfixes from call-path shortening if possible.

### Step 5. Choose the Target Contract That Still Holds Value

In the example, that is **OrderSummaryReader**. Do not make the controller depend on SQL/Map details just to delete one more class.

### Step 6. Migrate One Caller, Verify, Then Proceed

Update constructors/call sites, update DI, and test. Avoid editing the entire system at once without strong integration tests. Migrate remaining consumers onto the same contract.

### Step 7. Delete Redundant Classes Once No Consumers Remain

Once all references and API compatibility are checked, remove wrappers, bindings, imports, tests asserting only forwarding, and unused config. Do not delete tests protecting prior contracts.

### Step 8. Compare Modifiability

Can maintainers now immediately spot **where permissions are checked, where data is read, and where mapping happens** from the call graph? Are there fewer dependencies and duplicate names? Are results and errors preserved? If shortening broke a boundary, consider restoring a meaningful layer.

## 18. Navigation Cost: What Can Be Observed

| Signal | Question it helps answer | Limitations |
| --- | --- | --- |
| Call chain depth | How many hops must be followed to find real logic? | Multiple layers may be valuable boundaries |
| Forward-only method ratio | Does the class hold its own decisions/contracts? | A short method may still carry interceptors |
| DI binding count | Does startup/testing wire many forwarding classes? | DI may manage real scopes and decorators |
| Files edited on signature change | Does a small change ripple through empty wrappers? | Public contracts may legitimately need updates |
| Time to locate execution point | Do newcomers open many files to find logic? | Varies by IDE tooling and experience |
| Mocks per use case | Are many forward-only classes mocked? | Some boundary mocks are necessary |
| Caller dependency/fan-out after deletion | Did cost drop or did callers learn more internals? | Dependency count alone does not tell quality |
| Change in p95/p99 and RPC count | Are redundant network hops adding latency? | Varies by load, cache, and environment |
| Regressions and review comments | Did refactoring improve maintainability? | Must compare equivalent changes |

There are no universal thresholds such as **“more than two forwards is a smell”**, **“one implementation means delete the interface”**, or **“methods under three lines are redundant”**. Metrics help pick investigation targets; final decisions rest on **real contracts and responsibilities**.

### 18.1. Navigation Cost Differs from Runtime Cost

Traversing multiple methods within **the same process** is rarely a major performance bottleneck compared to network/DB calls, and compilers/runtimes can optimize some calls. However, each layer still carries **cognitive, DI, testing, and maintenance costs**. Conversely, an API gateway that actually introduces a network hop can substantially affect timeouts and latency; verify with traces.

## 19. Connection to the Five Core Code Smells

| Code smell | How Middle Man may relate | Verification question |
| --- | --- | --- |
| **Long Method** | Team splits a Long Method into forward-only helpers, fragmenting the flow | Do helpers have clear names/contracts or just add navigation hops? |
| **Large Class** | A manager hoards multiple forwarding facades lacking a shared reason to change | Can interfaces be narrowed and valueless delegations removed? |
| **Duplicate Code** | Multiple wrappers repeat identical signatures and pointless mappings | Is it truly the same rule or distinct contracts that must stay? |
| **Feature Envy** | Wrapper reads an entity's data only to call another service | Is behavior in the wrong owner or is it a reasonable adapter? |
| **Shotgun Surgery** | Changing one contract requires updating multiple parallel forwarding layers | Which layers merely echo the same change without adding responsibility? |

**Middle Man** can result from **Speculative Generality** (“building a Facade/Manager just in case the future needs it”) or from mechanical layering to “look architectural.” Yet not every pure orchestration layer is wrong; each boundary must be judged by responsibility and modifiability.

### 19.1. Beware Inappropriate Intimacy

If removing a facade causes the controller to directly mutate **order.status** or use **repository.internalRows**, we decreased call depth while increasing coupling to internal details. Refactoring must preserve **meaningful contracts** and protect invariants.

### 19.2. Do Not Use DRY to Merge Different Contracts

Two wrappers with identically named **get(id)** methods—where one enforces tenant permission rules and the other returns a cached public projection—do not necessarily share the same responsibility. Merging or inlining them for syntactic similarity can corrupt policies. **Syntactic duplication is not semantic duplication.**

## 20. Common Mistakes

**“A class with only one method is a Middle Man.”** Not necessarily. An adapter, policy, or single-behavior interface can be a critical boundary.

**“A thin controller is a code smell.”** Not automatically. A controller may intentionally just accept requests, validate input, dispatch a use case, and map responses. The HTTP boundary still has value.

**“Just deleting intermediary classes gives noticeable speedups.”** Not guaranteed. In-process calls are usually cheap; the common win is less navigation effort. For network hops, measure.

**“A forwarding layer with no logic in its method body has no side effects.”** Can be false due to externally attached middleware, decorators, interceptors, transactions, or tracing.

**“Keep every facade for future extensibility.”** Not necessarily. An interface/class without current demand and protecting no real contract can create Speculative Generality.

**“Deleting the adapter and calling the SDK directly reduces coupling.”** Usually the opposite if domain/application code begins knowing the provider's error types, payloads, and lifecycle.

**“An interface with only one implementation must be removed.”** No such rule exists. A single port can still isolate persistence or a payment gateway.

**“If removing a cache wrapper returns the same data, it is equivalent.”** Not quite. TTL, freshness, database load, timeouts, and error policies can change.

**“The forwarding method is a public API, so just update all consumers in this repo.”** Out-of-repo consumers may exist; a deprecation/versioning plan is required.

**“Avoiding middle man means callers must know the implementation.”** No. Callers should call **the right owner and the right contract**, not touch raw fields, SQL, Maps, or SDKs by default.

## 21. Case-Study Exercises and Solution Hints

### Exercise 1. Should Two Delegating Classes Be Kept?

~~~ts
class ProductFacade {
  constructor(private readonly service: ProductService) {}

  list() {
    return this.service.list();
  }
}
~~~

**Hint:** Cannot conclude from this snippet alone. If ProductFacade is an internal class with no interceptors, policies, or dedicated consumers, it is a Remove Middle Man candidate. If it is exported as a stable API or holds security controls, it has real responsibility. Check instantiation and usage first.

### Exercise 2. Should a Thin Controller Be Deleted?

A controller receives a request, checks permissions, calls a use case, and converts the result to JSON; total length is only about ten lines.

**Hint:** Do not delete just because it is short. HTTP, authorization, and serialization are meaningful boundaries. You can keep the thin controller while deleting two internal relay classes that add no value.

### Exercise 3. Facade with Hidden Transaction

An **execute()** method only returns **inner.execute()**, but the DI container configures a transaction interceptor on the facade.

**Hint:** If callers switch to calling inner directly, the transaction may be lost. Verify interceptors and test rollback with the database first. Either keep the facade and rename it after its responsibility, or move the transaction boundary to the proper place.

### Exercise 4. One-Method Payment Adapter

**PaymentSdkAdapter.capture()** only calls the SDK and renames **transactionCode** to **providerReference**. The team wants to delete the class to reduce file count.

**Hint:** The adapter protects the contract and dependency direction. Deleting it could expose provider types and errors to domain/application code. Small line count does not negate the value of an anti-corruption boundary.

### Exercise 5. A Facade Existing “Just in Case”

The application has only one CSV export format, yet the team built **ExporterFacade → ExportManager → ExportFactory → CsvExporter**; the initial layers only forward and no plugins/other formats exist.

**Hint:** Signs of Middle Man combined with Speculative Generality. Verify contracts and consumers, then consider calling the responsible CSV export function or class directly. Do not drop necessary validation/encoding/escaping, and do not assume PDF will arrive soon.

### Exercise 6. Cutting a Layer Drops Permissions

The team deleted **AuthorizedOrderReader** because its last method merely called the reader. Later, a new batch job calls the repository directly and leaks another tenant's orders.

**Hint:** This is a broken refactoring because it removed a security boundary. Centralize access control where it cannot be bypassed or use properly scoped queries, testing non-HTTP entry points as well. Do not merely re-add the class name while leaving the permission mechanism unguarded.

### Exercise 7. Compatibility Class Exported in an SDK

**LegacyOrderFacade** only calls the new reader, yet many customers use an older SDK version whose contract is still supported.

**Hint:** The forwarding layer has compatibility value. You can deprecate it and track consumers on a plan, but immediate deletion is a breaking change. Effort to remove the class must be weighed against support obligations.

### Exercise 8. A Large Manager with Many Forwarding Methods

**AppManager** has 30 forwarding methods for Catalog, Order, Payment, and Customer; each feature has its own owner and the manager orchestrates no workflow.

**Hint:** Likely both Large Class and Middle Man. Evaluate whether a shared public facade/permission check exists. If not, point callers to the appropriate contracts, avoiding a central routing hub while preventing callers from coupling to internal details.

### Exercise 9. Eliminating an RPC Hop

A request hits two separate gateways before reaching the read service; one gateway merely forwards HTTP with no auth, caching, rate limiting, or necessary routing.

**Hint:** Removing the network hop can reduce latency and failure points. However, check DNS, TLS, service discovery, observability, load balancing, contracts, and failover. Measure real traces before/after; do not rely on class count in code.

### Exercise 10. Deleting a Wrapper Causes Test Count to Drop Sharply

Before refactoring, the team had 40 tests asserting **Facade.findById(id)** called **Service.findById(id)**, but few tests for authorization or not found.

**Hint:** You can drop tests that solely lock down delegation after removing the class. However, **add/keep behavioral tests**, security, responses, and failure modes. “Fewer tests” is not a win if contract protection decreases.

## 22. Review Checklist Before Removing an Intermediary Layer

1. **What is the actual call path?** Can it be traced from entry point to real execution?
2. **What value does this layer add?** Validation, policy, transaction, audit, cache, mapping, adapter, or public contract?
3. **What behavior might be hidden outside the method body?** Decorators, DI proxies, interceptors, middleware, instrumentation?
4. **If deleted, what will callers depend on?** Meaningful contracts or raw representations, SDKs, and SQL?
5. **Are there consumers outside this repo/module?** Is versioning or a compatibility facade needed?
6. **Do error ordering and side effects change?** Authorization, not found, retries, auditing, idempotency?
7. **Are data sources and concurrency** properly protected?
8. **Should part of the logic be Moved before Inlining?** Avoid shifting policy to the wrong layer.
9. **Which tests prove before/after results and side effects?** Unit, contract, DI, and integration?
10. **Did navigation cost actually drop?** Do maintainers immediately know where to edit without losing critical boundaries?

If no valuable responsibility or contract is found, and tests show direct replacement preserves behavior, **Remove Middle Man** can simplify the design. If a real boundary exists, **keeping it and naming it after its responsibility** may be better than deleting it.

## 23. Summary

**Middle Man is a sign that a class or function primarily forwards elsewhere without creating enough value to justify an extra navigation layer.** When a **Controller → Facade → Service → Reader** flow has two classes merely passing parameters and results verbatim, removing those classes can reduce dependencies, wiring, and reading effort. Yet deleting by method count, function length, or class count is unfounded.

Inspect **contracts, access control, adapters, transactions, caching, auditing, consumers, and runtime behavior** before making changes. Use **Remove Middle Man, Inline Class/Function, or Move Method** when responsibilities align; keep facades/ports/decorators when they protect real boundaries. Tests must verify **outcomes, errors, ordering, and side effects**, not just that the code has fewer classes.

The goal is **a path short enough to see who does what, while keeping the boundaries needed to protect invariants, security, and independent changeability**. A maintainable design is not a design with zero intermediaries, but a design where **every remaining intermediary can justify its value**.
