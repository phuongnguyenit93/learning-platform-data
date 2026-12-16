# Inlining Classes or Moving Methods to Appropriate Owners When Boundaries Stop Being Useful

An ordering application once split code into many classes for extensibility. A few years later, one class retains only a single forwarding method to another class; a helper checking shipping eligibility constantly reads internal state of **Order**; every time a rule changes, a developer must open three or four files just to see where behavior lives. Each class looks neat on its own, yet **the overall design is harder to understand**.

This is a situation to examine **low-value structures**: a class or method boundary that no longer carries a clear responsibility, protects no invariant, hides no important dependency, or merely adds an extra navigation step. Two techniques that may fit are **Inline Class** (merging a class into an appropriate place) and **Move Method** (moving behavior to the owner of the data or decision). Even so, not every short class or single-statement method is useless.

In the Code Smell module, use signals such as **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery** to form hypotheses, then check them against context, tests, and real changes. The goal of this lesson is not to delete the most classes, but to **place responsibilities properly, preserve useful boundaries, and lower maintenance cost**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain **why a structure becomes low-value**, distinguishing it from a small abstraction with an important contract.
2. Recognize pass-through classes, middlemen, overly small classes lacking responsibility, and methods showing signs of **Feature Envy**.
3. Decide when to apply **Inline Class**, **Move Method**, **Inline Method**, rename, or **keep** the boundary.
4. Analyze **cohesion**, **coupling**, invariants, lifecycles, reasons to change, and public API impact before moving code.
5. Refactor a TypeScript example step by step, protecting behavior with tests and checking transaction, access control, and persistence risks.
6. Evaluate benefits by **reading time, change scope, layers traversed, and regression bugs**, rather than using line count as the sole criterion.

## 2. What Makes a Boundary Still Useful?

A **design boundary** is where a component exposes a contract to the outside and hides a group of internal decisions or details. A class, function, module, or interface can create such a boundary. A boundary is worth keeping when it helps:

- **Own a concrete responsibility**: who decides pricing policies, who orchestrates ordering, who persists data?
- **Protect invariants**: the object prevents callers from creating invalid states.
- **Separate reasons to change**: switching email providers does not force the domain to modify billing rules.
- **Provide an independently usable contract**: callers understand what needs to happen without depending on internal structure.
- **Manage lifecycle or dependencies**: managing resources, transactions, retry mechanisms, caching, or access control.
- **Support testing at the right boundary**: policies have clear inputs/outputs and can be tested without booting the entire system.

Conversely, a class can have low value when **no decision belongs to it**, it merely repeats another API, and every change passes through both the intermediary and the target class.

### 2.1. Shortness Does Not Determine Value

~~~ts
// A short function, yet it names an important policy.
function canCancelOrder(status: "draft" | "paid" | "shipped"): boolean {
  return status === "draft";
}

// A forwarding class that may not create any new responsibility.
class OrderStatusForwarder {
  constructor(private readonly order: Order) {}
  currentStatus() {
    return this.order.status;
  }
}
~~~

**Order** in the illustrative snippet is assumed to expose a readable **status** property. The **canCancelOrder** function can be valuable if cancellation policy is a verified concept with a clear owner; conversely, if multiple callers check it and mutate status themselves, the cancellation rule may belong directly inside the **Order** entity. Meanwhile, **OrderStatusForwarder** simply returns data from Order; **if it has no additional responsibility**, it is a candidate to merge.

A single-method class can still be very useful when it is an **adapter** protecting a contract with an external service, a decorator logging access, a swappable strategy, or a stable interface used by many consumers. Context must be read before concluding.

### 2.2. The Question: "If We Delete This Boundary, What Do We Lose?"

If we remove class **X**, what actually disappears?

| What Is Lost When Removing X | Design Meaning |
| --- | --- |
| A clearly named rule, invariant, or responsibility | **Consider keeping** or moving the responsibility intact |
| Ability to swap infrastructure without editing the domain | **Consider keeping** the adapter/port boundary |
| A public contract used by external clients | Has **compatibility risk**; do not delete directly |
| A control point for transactions, retries, or security | Do not merge before verifying behavioral equivalence |
| Only one forwarding hop and one intermediate object | **Inline Class candidate**, if no other need exists |
| Only a method name clearly expressing a rule | The name/function may be worth keeping even if its enclosing class no longer fits |

Thus, the question is not "How many lines does X have?" but **"What is X hiding or owning that outsiders need protection from?"**

## 3. Common Signs of Low-Value Structures

### 3.1. Middle Man: An Intermediate Class That Only Forwards Calls

~~~ts
class CustomerGateway {
  constructor(private readonly repository: CustomerRepository) {}

  find(id: string) {
    return this.repository.find(id);
  }
}
~~~

If **CustomerGateway** only has **find** and does no data conversion, access control, transaction management, or durable contract preservation, callers traverse a layer without gaining meaning. However, the name **Gateway** can signal an intentionally designed infrastructure boundary. Do not delete it before understanding its architectural purpose.

### 3.2. Lazy Class: A Class With Too Little Real Responsibility

A class once used for complex policies may have lost most of its behavior after the product retired an old feature. Now it holds only a getter or simple calculation, instantiated solely by one other object. If all edits happen alongside that object, merging can be a reasonable option.

Do not label every small value object a Lazy Class: **OrderId**, **Money**, or **DeliveryWindow** may be only a few lines yet protect units, identifier types, or critical invariants.

### 3.3. Feature Envy: Behavior Living Far From the Data It Uses

A method receives an **Order** object and repeatedly reads **order.status**, **order.paymentCaptured**, and **order.totalCents** to decide a rule belonging to Order itself. It may be in the wrong place. **Move Method** into Order places behavior next to the data and invariants to protect.

Yet an application coordinating multiple aggregates and adapters must also inspect their states. That is **not automatically** Feature Envy. Distinguish an **object's internal decision** from **workflow coordination across multiple objects**.

### 3.4. Forwarding Layers Left Behind by Previous Refactoring

After several rounds of Extract Class, a feature might travel along:

~~~text
CheckoutUseCase
  -> OrderTotalsFacade
  -> CartSummaryService
  -> Cart
  -> subtotalCents()
~~~

If the two middle classes have no independent contracts, side effects, caching, or responsibilities, reading the subtotal formula requires navigating multiple files. That path is a **clue**, not proof: check whether the facade/service plays an important role for APIs, DI, or other consumers.

### 3.5. Measurable Signs That Still Require Root-Cause Analysis

- Multiple methods consist of a single call to the same collaborator.
- A class is instantiated in only one place and always shares the exact lifecycle of its parent.
- Many PRs modify both the intermediate class and target class for the same requirement.
- The helper has few meaningful unit tests of its own; tests must wire the whole chain to observe one behavior.
- Verifying an invariant requires tracing multiple setters or services.
- The same policy appears in both the intermediate class and the implementing class, creating two sources of truth.

Do not use "only one call site" or "no dedicated test" as an automatic deletion rule. A security check, audit step, or integration boundary may be called in only one place yet remain critical.

## 4. Two Distinct Operations: Inline Class and Move Method

| Technique | When to Consider | What to Ensure |
| --- | --- | --- |
| **Inline Class** | A class no longer has a responsibility worth separating and almost always moves with another class | Data/behavior merge into the **right owner**, without losing invariants or contracts |
| **Move Method** | A function sits in class A yet mainly uses data/rules belonging to class B | Method moves to the **behavior owner**, with APIs and tests preserving results |
| **Inline Method/Function** | A helper merely hides an assignment or forwarding call whose name adds no meaning | Flow remains readable and side-effect boundaries are not lost |
| **Rename Method/Class** | Boundary is right, yet the name obscures intent | New name accurately reflects the contract without breaking public APIs |
| **Keep structure as-is** | Class is small yet hides infrastructure, protects rules, or has an independent lifecycle | Do not trade clear responsibility just to lower type count |

**Inline Class** typically reduces class count; **Move Method** may not reduce class count. A good refactoring may move a single method to its proper place while the original class retains other responsibilities worth keeping.

## 5. Example 1: A Class Only Forwarding Cart Subtotal Calculation

Suppose **Cart** owns the item list and how merchandise subtotal is calculated. **CartTotalProxy** was created during an earlier refactoring, yet now simply returns Cart's exact result. In this illustrative scenario, there are no other consumers, no caching, no format conversion, and no public contract to preserve on the Proxy.

### 5.1. Before: A Boundary With No Independent Responsibility

~~~ts
type CartItem = Readonly<{
  unitPriceCents: number;
  quantity: number;
}>;

class Cart {
  private readonly items: CartItem[];

  constructor(items: readonly CartItem[]) {
    this.items = items.map(item => ({ ...item }));
  }

  subtotalCents(): number {
    return this.items.reduce(
      (sum, item) => sum + item.unitPriceCents * item.quantity,
      0
    );
  }
}

class CartTotalProxy {
  constructor(private readonly cart: Cart) {}

  totalCents(): number {
    return this.cart.subtotalCents();
  }
}

class CheckoutQuote {
  constructor(private readonly totals: CartTotalProxy) {}

  subtotalCents(): number {
    return this.totals.totalCents();
  }
}

const cart = new Cart([{ unitPriceCents: 1_500, quantity: 2 }]);
const quote = new CheckoutQuote(new CartTotalProxy(cart));
console.log(quote.subtotalCents()); // 3000
~~~

To find the subtotal, readers trace **CheckoutQuote → CartTotalProxy → Cart**. **CartTotalProxy** does nothing extra and prevents no invalid conditions. If pricing rules change, only **Cart** holds the real formula. In this confirmed context, the Proxy can be viewed as **Middle Man/Lazy Class**.

In this example, prices and quantities are assumed validated before constructing Cart. A real system must validate **safe integers, non-negative prices, valid quantities, overflow-free totals, and currency units** at the responsible boundary; Inline Class must never drop existing validations.

### 5.2. After: Inline the Forwarding Boundary Into the Caller

~~~ts
// Cart and CartItem remain the same as above.

class CheckoutQuote {
  constructor(private readonly cart: Cart) {}

  subtotalCents(): number {
    return this.cart.subtotalCents();
  }
}

const cart = new Cart([{ unitPriceCents: 1_500, quantity: 2 }]);
const quote = new CheckoutQuote(cart);
console.log(quote.subtotalCents()); // 3000
~~~

This is an **alternative version** of CheckoutQuote, not code declaring two same-named classes in one file. The Proxy class is no longer needed; **Cart** continues owning the calculation. **CheckoutQuote** can still be a useful structure if it coordinates quote calculation, taxes, or other application-level information. If CheckoutQuote also merely forwards with no separate contract, you may examine **Inline Method or removing that layer too**, based on usage context.

### 5.3. Why Not Move the Calculation Out Into CheckoutQuote?

A wrong way to "merge" is moving the **subtotalCents** formula out of Cart into CheckoutQuote, then exposing Cart's items directly:

~~~ts
// Illustrating the hazard: not recommended.
class CheckoutQuoteWithLeakedData {
  constructor(private readonly items: CartItem[]) {}

  subtotalCents(): number {
    return this.items.reduce(
      (sum, item) => sum + item.unitPriceCents * item.quantity,
      0
    );
  }
}
~~~

If Cart owns the item list and merchandise subtotal invariants, moving the formula to an outside class can create **Feature Envy** and cause multiple consumers to recompute subtotals themselves. Merging low-value structures means **removing unnecessary layers**, not arbitrarily stripping rules from their rightful owner.

### 5.4. Behavioral Checks When Applying Inline Class

| Check | Before Removing CartTotalProxy |
| --- | --- |
| Any external consumers? | Find every direct reference to Proxy, including API/DI/config |
| Does Proxy hold state? | Caching, counters, timestamps, or lazy-loading can create behavior |
| Does Proxy control exceptions? | Does it translate error types, log, retry, or apply fallbacks? |
| Any lifecycle differences? | Is the instance shared, recreated per request, or per session? |
| Are references/outputs compatible? | Preserve exact results, ordering, and error conditions |

A class with a single method call can still form an important boundary if it **genuinely** performs any of the above.

## 6. Example 2: Moving Shipping Eligibility to the State Owner

An order workflow needs to decide **when an Order can be marked as handed off for shipping**. The illustrative model assumes:

- Order starts in **draft**, and can **confirm** to become **confirmed**.
- Only a **confirmed** Order with **captured payment** recorded may transition to **shipped**.
- When **shipping**, a tracking number must have content.
- An order cannot be **shipped** twice in this simplified model.

This is an **example policy**, not a universal rule: systems supporting **COD (cash on delivery)** require different conditions. Real systems must also account for inventory, shipments, external transactions, and cancellation/refund workflows.

### 6.1. Before: Helper Validates While Another Object Mutates State

~~~ts
type OrderStatus = "draft" | "confirmed" | "shipped";

class Order {
  private phase: OrderStatus = "draft";
  private paymentCaptured = false;
  private trackingNumber?: string;

  constructor(readonly id: string) {}

  get status(): OrderStatus {
    return this.phase;
  }

  get isPaymentCaptured(): boolean {
    return this.paymentCaptured;
  }

  confirm(): void {
    if (this.phase !== "draft") throw new Error("NOT_DRAFT");
    this.phase = "confirmed";
  }

  recordCapturedPayment(): void {
    if (this.phase !== "confirmed") throw new Error("NOT_CONFIRMED");
    this.paymentCaptured = true;
  }

  // Overly wide API: callers can bypass the rule.
  markShippedUnsafe(tracking: string): void {
    this.phase = "shipped";
    this.trackingNumber = tracking;
  }
}

class ShippingEligibility {
  static canShip(order: Order): boolean {
    return order.status === "confirmed" &&
      order.isPaymentCaptured;
  }
}

class ShippingWorkflow {
  ship(order: Order, trackingNumber: string): void {
    if (!ShippingEligibility.canShip(order)) {
      throw new Error("CANNOT_SHIP");
    }
    if (!trackingNumber.trim()) throw new Error("INVALID_TRACKING");
    order.markShippedUnsafe(trackingNumber);
  }
}
~~~

**ShippingEligibility** only reads Order properties and decides an invariant belonging to Order itself. **ShippingWorkflow** must run the check and then call an update API named **markShippedUnsafe**. Any other consumer can call **markShippedUnsafe** directly, bypassing the payment condition. If multiple workflows ship orders, every site must remember the rule.

This is a case of **suspected Feature Envy and misplaced behavior ownership**. Not every helper checking Order state is wrong; however, under these assumptions, the condition for Order moving from **confirmed** to **shipped** is an **internal invariant of Order**, so it belongs close to where state transitions occur.

### 6.2. After: Move Method and Encapsulate the State Transition

~~~ts
type OrderStatus = "draft" | "confirmed" | "shipped";

class Order {
  private phase: OrderStatus = "draft";
  private paymentCaptured = false;
  private trackingNumber?: string;

  constructor(readonly id: string) {}

  get status(): OrderStatus {
    return this.phase;
  }

  get shipmentTrackingNumber(): string | undefined {
    return this.trackingNumber;
  }

  confirm(): void {
    if (this.phase !== "draft") throw new Error("NOT_DRAFT");
    this.phase = "confirmed";
  }

  recordCapturedPayment(): void {
    if (this.phase !== "confirmed") throw new Error("NOT_CONFIRMED");
    this.paymentCaptured = true;
  }

  canShip(): boolean {
    return this.phase === "confirmed" && this.paymentCaptured;
  }

  ship(trackingNumber: string): void {
    if (!this.canShip()) throw new Error("CANNOT_SHIP");
    if (!trackingNumber.trim()) throw new Error("INVALID_TRACKING");

    this.trackingNumber = trackingNumber;
    this.phase = "shipped";
  }
}

class ShippingWorkflow {
  ship(order: Order, trackingNumber: string): void {
    order.ship(trackingNumber);
    // If writing to database, emitting events, or calling carriers,
    // coordinate and verify them at the appropriate layer.
  }
}
~~~

This is the **post-refactoring version**; the two **Order** definitions are shown in separate blocks for comparison and should not be pasted directly into the same TypeScript file. In the new version:

1. **Order** is the sole place allowing the transition to shipped and validating conditions before mutating state.
2. **ShippingWorkflow** still retains application-flow orchestration; it does not necessarily need deletion.
3. **ShippingEligibility** is no longer needed once all its rules belong to **Order.canShip**.
4. Callers no longer have a public **markShippedUnsafe** API to bypass checks.
5. The **canShip** guard and **ship** action stay together, lowering the risk of checking in one place and updating in another.

In this example, **recordCapturedPayment** still permits repeated calls once Order is confirmed, matching the prior version. This merely sets an internal flag and **does not guarantee an external payment gateway will not charge twice**. If business rules require detecting duplicate captures or idempotency keys, design and test that rule separately. During refactoring, keep accepted existing behavior intact; **Move Method does not grant permission to change business rules**.

### 6.3. Do Not Push All Application Workflows Into Entities

**Order.ship** can own internal state transitions; it **should not automatically** own HTTP calls to carriers, database writes, opening transactions, or sending emails. Those dependencies usually belong in application services/adapters with separate boundaries. Merging the entire use case into Order can shift Feature Envy into **Large Class** and leak infrastructure details into the domain.

One boundary option:

~~~mermaid
flowchart TD
    API["API / shipment request"] --> UC["ShippingWorkflow: orchestration"]
    UC --> Repo["OrderRepository: load and save"]
    UC --> O["Order.ship: enforce invariants and transition state"]
    UC --> Ext["Adapter: waybill / events"]
~~~

The diagram illustrates roles, **without asserting call order or transaction scope**. In a real system, design ordering, transactions, and adapter failure handling according to specific requirements.

## 7. Comparing Boundaries Before and After via Responsibility Questions

| Question | Before | After Appropriate Fix |
| --- | --- | --- |
| Who calculates subtotal? | Cart, through a proxy class | Cart; consumer calls Cart directly |
| Does Proxy add any rule? | No, purely forwarding | Proxy removed if no other contract exists |
| Who decides eligibility to ship? | ShippingEligibility outside Order | Order.canShip and Order.ship |
| Who actually changes Order status? | An update API callable arbitrarily | Order.ship with pre-update check |
| Who coordinates persistence / adapters? | Workflow | Workflow retains orchestration responsibility |
| Where must a shipping policy change be made? | Possibly searching both helper and state setter | Primarily at the Order boundary, with related tests |
| Is the benefit certain? | Cannot infer from class names alone | Verify via real changes, tests, and reviews |

**Key lesson:** merging low-value classes and Move Method are **two techniques that can work together**, yet should not be applied as automatic tricks to shorten code. They are means to **return decisions to their rightful owner**.

## 8. When Must You Not Merge a Class Even Though It Looks Very Small?

### 8.1. Adapters or Ports Keeping Dependencies Pointing the Right Way

~~~ts
interface ReceiptSender {
  send(orderId: string): Promise<void>;
}

class EmailReceiptSender implements ReceiptSender {
  constructor(private readonly provider: EmailProvider) {}

  async send(orderId: string): Promise<void> {
    await this.provider.sendReceipt(orderId);
  }
}
~~~

**EmailProvider** is assumed to be an existing infrastructure contract. Even though **EmailReceiptSender** has only one method and mainly forwards the call, it may decouple the system from the email provider/SDK. When switching providers, the domain or use case only needs to know **ReceiptSender**. Merging the provider directly into the use case can create heavier coupling than the cost of one small class.

If the application is small, has one fixed integration, and needs no isolation, that layer may add little value. Base the decision on real requirements, not deleting solely because of "one method."

### 8.2. Small Value Objects Protecting Invariants

~~~ts
class OrderId {
  private constructor(readonly value: string) {}

  static parse(raw: string): OrderId {
    if (!/^ORD-[A-Z0-9]{6}$/.test(raw)) {
      throw new Error("INVALID_ORDER_ID");
    }
    return new OrderId(raw);
  }
}
~~~

This is a **hypothetical** ID format contract. **OrderId** has little behavior, yet distinguishes order IDs, centralizes parsing rules, and prevents mixing up ID types. Collapsing into an unvalidated **string** can lose domain information.

### 8.3. Access Control, Transaction, and Audit Boundaries

A small decorator or facade may:

- Check permissions before executing an operation.
- Attach required audit events.
- Catch and translate external errors into application errors per contract.
- Manage retries, timeouts, or circuit breakers.
- Establish a transaction or unit-of-work.
- Keep a public API stable while underlying implementations evolve.

If you inline these duties into callers just to delete a class, code can become more prone to security or consistency bugs. Before applying Inline Class, inspect not only visible method logic, but also **dependency injection, decorators, annotations, runtime proxies, interceptors, configs, and service registrations**.

### 8.4. A Small Class With a Different Reason to Change

A function **formatReceiptForLocale** may be only a few lines, yet belong to presentation/notification rather than the **Order** entity. If formatting changes due to UI design while Order's business logic stays unchanged, moving the method into Order mixes responsibilities. A small class with a distinct reason to change still has value.

## 9. How to Determine the Right Home for a Method

Before moving, evaluate several criteria:

| Question | If Answer Is "Yes" | Meaning |
| --- | --- | --- |
| Does the function read many internal fields of one object? | Possible Feature Envy | Check who owns the data/invariants |
| Does the function decide valid transitions of that object itself? | Rule tied to object's lifecycle | Consider placing the method on the entity/aggregate |
| Does the function coordinate multiple aggregates or services? | Likely a use-case responsibility | Do not rush to move it into one entity |
| Does the function read technical config or call external systems? | Has infrastructure dependencies | Look for an appropriate adapter/application service |
| Does the function mainly transform data for display? | Changes for UI reasons | Do not move automatically into the domain |
| Is the same logic duplicated in several places? | Possible Duplicate Code | Check whether it is shared knowledge or syntactic coincidence |
| Will moving introduce a dependency cycle? | Coupling may worsen | Revisit dependency direction and module boundaries |

**Feature Envy is a hypothesis**, not a mandate to move a method to whichever class has the most getters. A method needing data from three objects to coordinate a workflow may properly belong in an application service. A tax function using a **Money** value does not necessarily belong on Money if tax rules are owned by a Tax module.

### 9.1. Do Not Break the Target Object's Cohesion

Suppose **Customer** holds a name, email, and address list. An external function uses those attributes to render an HTML email template. Moving the HTML rendering function into Customer can couple the entity to presentation, even though the method uses lots of Customer data. **Data ownership** and **formatting decision ownership** are not always the same.

### 9.2. Rules Spanning Multiple Objects Need Their Own Owner

If a shipping decision depends simultaneously on Order status, current inventory, and carrier constraints, you cannot necessarily stuff everything into **Order.ship**. You can let Order protect its own invariants while a use case or policy coordinates checks against external data sources. What matters is clarifying **who knows what and who is responsible for each condition**.

## 10. Testing Before, During, and After Merging or Moving

### 10.1. Testing Preserved Behavior When Removing a Forwarding Class

~~~ts
import assert from "node:assert/strict";

// Cart and CheckoutQuote from the AFTER version in section 5.
const cart = new Cart([
  { unitPriceCents: 1_500, quantity: 2 },
  { unitPriceCents: 700, quantity: 1 }
]);
const quote = new CheckoutQuote(cart);

assert.equal(cart.subtotalCents(), 3_700);
assert.equal(quote.subtotalCents(), 3_700);
~~~

This test proves the two ways of reading the subtotal in the **after version** agree on one scenario. In real refactoring, keep previous tests and add appropriate cases: empty cart, invalid data, overflow, and currency unit contracts. If CartTotalProxy previously held caching or custom rounding, deleting it can alter behavior; detect this before editing.

### 10.2. Testing State-Transition Conditions

~~~ts
// Order from the AFTER version in section 6.
const order = new Order("ORD-A1B2C3");
const flow = new ShippingWorkflow();

assert.throws(() => flow.ship(order, "TRACK-1"), /CANNOT_SHIP/);
order.confirm();
assert.throws(() => flow.ship(order, "TRACK-1"), /CANNOT_SHIP/);

order.recordCapturedPayment();
assert.throws(() => flow.ship(order, " "), /INVALID_TRACKING/);
assert.equal(order.status, "confirmed"); // Error does not mutate status.

flow.ship(order, "TRACK-1");
assert.equal(order.status, "shipped");
assert.equal(order.shipmentTrackingNumber, "TRACK-1");
assert.throws(() => flow.ship(order, "TRACK-2"), /CANNOT_SHIP/);
~~~

The test above illustrates the **post-refactoring behavior**. To verify **pure refactoring**, write tests before changing anything characterizing **accepted legacy behavior** and ensure the new version satisfies those exact cases. If you want to tighten business rules, split that into a separate requirement and test.

### 10.3. Cases Where Unit Tests Are Not Enough

In a real system, moving a method can affect:

- **Serialization/ORM**: field names, getters/setters, hydration mechanisms, and invariant-restoring factories.
- **Dependency injection**: where old services are wired/instantiated, singleton vs. per-request lifecycles.
- **Events and logging**: are events still emitted at the right time and right count?
- **Transactions and concurrency**: does changing check/write order introduce lost updates or retry errors?
- **Public API**: can callers outside the package still call old method/class names?
- **Authorization**: does the new call path still pass through permission checks as before?

Corresponding integration or contract tests are needed. Green unit tests on an entity do not prove gateways, persistence, transactions, or external users are unaffected.

## 11. A Safe Refactoring Workflow

### Step 1. Describe the Problem With a Concrete Requirement

For example: "To change shipping conditions, the team must open **ShippingEligibility**, **ShippingWorkflow**, and **Order**; the rule can be bypassed via **markShippedUnsafe**." That is more concrete than saying "there are too many classes."

### Step 2. Map Responsibilities and Call Sites

See which class creates instances, which uses APIs, and where data, invariants, and side effects live. For intermediate classes, check everything **that cannot be inferred from the method code alone**: DI, middleware, subclasses, runtime proxies, serializers, and public consumers.

### Step 3. Lock Down the Current Behavioral Contract

List valid inputs, outputs, exceptions, side effects, call ordering, transactions, and retry behavior. Add **characterization tests** if legacy code lacks tests or behavior is ambiguous.

### Step 4. Pick the Smallest Change

- Just a confusing name? **Rename**.
- A short forwarding helper with no separate responsibility? **Inline Function**.
- An entire class reduced to a forwarding layer with no contract to keep? **Inline Class**.
- A method sitting far from the behavior owner? **Move Method**.
- Identical logic expressing the same policy? Consider **Extract Function** or placing it in a shared policy.

**You do not need to apply all techniques in a single refactoring.**

### Step 5. Move Intact Behavior and Update Call Sites

When applying Move Method, preserve parameters, conditions, error handling, and side-effect order. When applying Inline Class, move necessary data/behavior to the new owner, then migrate callers one by one. If the old class belongs to a public API, a **temporary compatibility facade** may be needed rather than immediate deletion.

### Step 6. Run Tests, Type-Check, and Inspect the Diff

Verify error paths as well. Look for unused calls, changed public method names, duplicated checks, circular imports, and dependencies appearing in modules that should not know about them.

### Step 7. Confirm the New Boundary Is Better

Replay the requirement from Step 1: do maintainers know where to edit? Are there fewer places to understand while behavior remains testable? If removing a class forces adding public setters, pushing logic to callers, or creating more branches, the refactoring may not yield a net benefit.

### Step 8. Monitor Subsequent Changes

Watch similar PRs: comprehension effort, edit sites, review difficulty, regression bugs, and rollbacks. **Success is lowering real change cost**, not merely reducing file count.

## 12. Metrics to Watch and Their Limitations

| Observation | What Signal Can It Provide? | Why Is It Not Enough to Conclude? |
| --- | --- | --- |
| Few-line classes/methods | Candidates for Lazy Class or redundant helpers | Value objects and short adapters can be very useful |
| Ratio of forwarding-only methods | Many intermediate layers worth investigating | Layers may enforce DI, security, or transactions |
| Call-chain depth when reading one rule | How many classes a reader must navigate | Layering with clear responsibilities remains legitimate |
| Fan-in/fan-out, dependency count | Suggests high or low coupling | Must distinguish stable contracts from volatile details |
| Co-changing file groups in PRs | Reasons to change may be scattered | One PR can bundle multiple independent requirements |
| Cohesion of methods/fields | Does the class still have one clear responsibility? | Cohesion metrics are clues; domain and lifecycle reading is required |
| Number of places allowed to mutate state | Possible invariant-bypass paths | Frameworks/ORMs have legitimate mechanisms that must be verified |
| Review time, regression bugs | Did refactoring improve maintainability? | Depends on task complexity, team skill, and tooling |

There is no universal threshold such as "delete any class under 20 lines" or "inline chains deeper than three layers." A small change at a **protocol boundary** may require several classes yet still be cheaper and safer than merging everything into one class.

### 12.1. A Comprehension Experiment

Pick a requirement such as "Disallow shipping when payment is not captured." Show someone unfamiliar with the module both versions of the code and ask them to identify:

1. Where is the shipping condition **decided**?
2. Where is Order status **mutated**?
3. If the condition changes, which tests must be updated?
4. Is there any API letting callers **bypass checks**?

Record the number of places opened, misunderstandings, and reader confidence. This is reference evidence, not an absolute scientific measurement; consider it alongside change history and real impact.

## 13. Relationships With Other Code Smells

| Code Smell | How Low-Value Structures Relate | How to Avoid Mechanical Fixes |
| --- | --- | --- |
| **Long Method** | Many overly fragmented methods hide single lines and obscure flow | Inline helpers adding no meaning, yet keep functions expressing a policy/invariant |
| **Large Class** | One class absorbs too many duties, or careless merging bloats the target | Do not inline everything into one class; pick the right owner per group |
| **Duplicate Code** | After removing a middleman, callers may duplicate rules themselves | Keep one decision source for shared knowledge; do not merge policies with mere syntactic similarity |
| **Feature Envy** | An external helper reads deep into Order/Cart data to make decisions | Move Method when the decision belongs to the data/invariant owner |
| **Shotgun Surgery** | One change traverses multiple proxies, wrappers, or setters across modules | Remove unnecessary layers and centralize real duties, while keeping needed consumers/adapters |

One refactoring can reduce one smell while amplifying another: uncontrolled **Inline Class** can worsen **Large Class**; **Move Method** into an unsuitable entity can increase infrastructure coupling. Always evaluate **the whole system after moving code**, not only the spot where code disappeared.

## 14. Common Misunderstandings

**"A class with one method is definitely useless."** False. That class may be an adapter, a policy with its own invariants, a value object, or a security boundary. Understand the contract before deleting.

**"Fewer files mean lower coupling."** Not necessarily. Merging an adapter into the domain can increase coupling to external SDKs even as file count drops. Meaningful coupling is **dependency kind and reason to change**, not file count.

**"A method using Order data must move into Order."** Not necessarily. An HTML formatting function using Order data belongs to presentation; an integration flow between Order and warehouse may belong to an application service. **Move Method** only fits when the decision truly belongs to Order.

**"Removing a middle class is refactoring, so tests aren't needed."** Wrong. Order of side effects, exceptions, caching, DI, public APIs, and transactions can change. Observable behavior must be verified.

**"Once checks live in Order, all API checks can be removed."** Incorrect. The domain enforces business invariants; APIs still need data-type and permission validation, and repositories still need transaction consistency.

**"Low-value structures should be removed immediately upon discovery."** Not necessarily. If the code area is stable, tests are lacking, compatibility risk is high, or expected benefit is small, prioritize adding tests and wait for a change with clear context.

## 15. Case Exercises and Suggested Answers

### Exercise 1. Should This Class Be Merged?

~~~ts
class InvoiceTotalReader {
  constructor(private readonly invoice: Invoice) {}

  totalCents(): number {
    return this.invoice.totalCents();
  }
}
~~~

**Hint:** If the class has only one forwarding call, is instantiated in one place, and hides no protocol, cache, permission, or public API, **Inline Class** may fit. Yet if **InvoiceTotalReader** is an adapter letting another system read invoices via a stable interface, the boundary may be worth keeping. **Invoice** here is an illustrative type; there is no need to invent extra classes in the exercise.

### Exercise 2. Move the Method or Keep a Service?

~~~ts
function canCloseAccount(account: Account): boolean {
  return account.balanceCents === 0 &&
    account.activeDisputes === 0;
}
~~~

**Hint:** If **balanceCents** and **activeDisputes** are data belonging to Account's invariants and Account owns the closure rule, consider **account.canClose()** or **account.close()** holding both check and transition. If **activeDisputes** must query an independent disputes service at closure time, the coordination workflow may belong in an application service. Identify the source of truth and consistency requirements.

### Exercise 3. Why Not Inline an Adapter?

A **PaymentGatewayAdapter** class has only three lines: map request, call external SDK, convert error into **PaymentGatewayUnavailable**. The team suggests merging it into **CheckoutService** for fewer classes.

**Hint:** Those three lines form a meaningful **integration boundary**: hiding the SDK, mapping data, and translating errors. Merging forces CheckoutService to know provider details and exposes it when the SDK changes. Keep unless clear evidence shows net benefit without losing the contract.

### Exercise 4. Dangerous Update API After Move Method

Previously **ShipmentService** checked **order.isPaid** then called **order.setShipped(true)**. After refactoring, the author moved the check into **order.canShip()**, yet left **setShipped(true)** public.

**Hint:** The root issue is unresolved: callers can still bypass the rule. Consider an **order.ship(trackingNumber)** method that checks preconditions and mutates state as one meaningful action, while restricting or removing direct mutation paths. Persistence and concurrent updates still need separate protection.

### Exercise 5. When Does Reducing Classes Increase Large Class?

A module has **Order**, **PricePolicy**, **NotificationAdapter**, and **ShippingScheduler**, each around 20–30 lines. The team wants to merge all of them into **Order** to "avoid small structures."

**Hint:** That risks creating **Large Class**: pricing policy, mail integration, and scheduling can change for completely different reasons. Keep boundaries with distinct responsibilities and lifecycles; merge only classes carrying no real meaning, such as a forwarding wrapper protecting nothing.

### Exercise 6. Designing a Test-Backed Refactoring Plan

A **ReportController** calls **ReportFacade**, which calls **ReportService**, which calls **ReportQuery**. The team suspects **ReportFacade** only forwards, yet is unsure if external consumers exist.

**Hint:** First trace consumers and public contracts, DI/config, errors, and logging; write characterization tests for observable outputs and side effects; inline the facade only after proving no independent responsibility remains. If external APIs use the facade, keep a compatibility layer during migration. Measure again how many places must be read to edit a report query afterward.

## 16. Summary

**Low-value structure is not synonymous with small structure.** A class or method becomes a merge candidate when its boundary **no longer protects a decision, invariant, dependency, or contract worth keeping**, instead forcing readers and maintainers through extra steps.

**Inline Class** fits removing intermediate classes with no independent responsibility; **Move Method** fits when behavior sits far from the data or rule owner. Keeping a small class intact may be right if it is an adapter, value object, policy, or transaction/security boundary. Clarify **reasons to change, decision ownership, side effects, and compatibility** before editing, then use tests and maintenance evidence to evaluate the outcome.

The destination of refactoring is not a diagram with the fewest boxes, but **a design where every boundary has a reason to exist, readers easily find where to make changes, and behavior remains safely protected**.
