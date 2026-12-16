# Moving a Method or Slice of Behavior to Where Appropriate Data Lives

A shipping application has a **ShippingUseCase** that checks order status, checks payment status, queries the carrier, updates the status to **shipped**, and saves to the database. When the policy "unpaid orders cannot ship" changes, a developer updates the condition in the use case; meanwhile, a separate batch job updates **Order.status** directly, bypassing that check. The problem is not just a long function: **a rule belonging to Order's lifecycle lives outside the place that can protect that state**.

This is a sign of **Misplaced Behavior**. Behavior may live in a class, function, module, or service that is not the natural owner of the data and decisions it executes. Two key techniques are **Move Method / Move Function** (moving an entire method or function to an appropriate home) and **Extract Function then Move Function** (moving only the slice of behavior that genuinely belongs elsewhere). Yet reading many fields of an object does not automatically mean a method must move into that object: **integration rules, transactions, access control, and presentation formatting** often belong in other layers.

In the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module—which teaches recognizing Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to evaluate responsibility and maintainability risks—this lesson practices **finding decision ownership using context, tests, dependencies, and change history**, rather than relying on a hunch that "this method belongs in that class."

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize signs of **Feature Envy**, externalized object behavior, public setters exposing invariants, and use cases absorbing domain responsibilities.
2. Distinguish **most-used data** from **rule ownership**: entity, value object, domain service, application service, adapter, and presentation.
3. Choose when to **Move Method** intact and when to **Extract Method/Function first and move only the appropriate slice**.
4. Refactor a TypeScript example from **CheckoutCalculator** reading Cart data to calculations owned by Cart, preserving behavior and numeric safety.
5. Separate Order state-transition rules from a shipping flow involving authorization, carriers, and repositories.
6. Design tests protecting invariants, error/side-effect ordering, and compatibility when moving responsibilities.
7. Evaluate refactorings via cohesion, coupling, change scope, and testability—not line counts or number of methods moved.

## 2. What Does Placing Behavior Properly Mean?

**Behavior** is logic that makes a decision or performs a transformation, such as calculating merchandise subtotal, checking a state transition, formatting an invoice, or sending notifications. **Placement** is the class or module responsible for publishing and enforcing that behavior.

A reasonable home typically satisfies these criteria:

- **Owns the knowledge or invariant:** where is "when can an order ship" or "how does Money add" defined?
- **Has the relevant data without over-exposing internals:** can make the decision without needing numerous external getters/setters.
- **Shares the same reason to change:** when the policy changes, is this component the primary place that should change?
- **Avoids undesirable reverse dependencies:** an entity need not import an HTTP client or ORM just to perform pure behavior.
- **Can protect its contract:** are all critical write paths enforced at the same boundary?
- **Easy to test via observable behavior:** tests can invoke the method and assert outputs/invariants without simulating the entire system for a pure calculation.

This does not mean **"wherever data lives, all code using that data must move there."** For instance, HTML rendering an Order uses many Order fields, yet **UI decisions** still belong to presentation; permission checks over user and Order can belong to an authorization policy; calling a carrier belongs to an adapter/use case.

### 2.1. Priority Question: Who Owns the Decision?

| Question | Direction to Consider |
| --- | --- |
| Does the behavior change an Order invariant? | Look at a method on **Order / aggregate** |
| Arithmetic over a Money value? | Look at a **Money value object** |
| Rule combining multiple entities where none naturally owns it? | Look at a **domain service / policy** |
| Loading data, calling external services, saving, and publishing events? | Look at an **application service** and adapters |
| Converting an object to JSON, HTML, or report formats? | Look at a **mapper / presentation / serializer** |
| Translating SDK errors, making network calls, and retrying? | Look at an **infrastructure adapter** |

Class names are only hints; final decisions rest on **contracts and dependency directions**.

## 3. Signs Behavior Is Misplaced

### 3.1. Method Constantly "Peeking" at Another Object's Data

~~~ts
function canShip(order: {
  status: string;
  paymentCaptured: boolean;
}): boolean {
  return order.status === "confirmed" &&
    order.paymentCaptured;
}
~~~

If **canShip** is an **intrinsic rule of Order's lifecycle**, placing it in a helper outside Order can lead to **Feature Envy**: the helper knows Order's states intimately while Order fails to guard that decision. Yet if the helper is a **policy** combining Order with warehouse stock limits and carrier regulations, moving the whole helper into Order may be wrong.

### 3.2. Caller Checks Conditions and Mutates State Directly

~~~ts
// Illustrating a design that is easy to misuse.
if (order.status === "confirmed" && order.paymentCaptured) {
  order.status = "shipped";
}
~~~

Getting two statements right in one caller is not enough. A second caller may omit the condition or check a slightly different variant. When the condition belongs to **Order's invariants**, an API such as **order.ship(tracking)** combines **validation and state transition** in the owning object.

### 3.3. A Small Change Requires Editing Multiple Decision Sites

When the rule "orders must capture full payment before shipping" changes, controllers, jobs, and event consumers must each edit separate **if** branches. That can be **Duplicate Code** and **Shotgun Surgery** rooted in misplaced decision logic. However, updating tests, serializers, and docs for a real requirement change is **not automatically** a smell.

### 3.4. Object Reduced to Getters/Setters While Services Hold Most Logic

An entity resembling a **Data Class** can become "anemic": all business behavior sits outside while the entity merely provides raw data. This is suspect when a decision needed to protect invariants is scattered—**not a command to turn every DTO into a domain object**.

### 3.5. Module Dependencies Point the Wrong Way

If **Order** must import an HTTP client just to call a carrier, or **Money** must know HTML templates to render itself, behavior has been pushed too deep into domain. This is the flip side of Misplaced Behavior: **over-moving also creates misplaced behavior**.

## 4. Five Tests Before Move Method

| Test | How to Perform | What to Avoid |
| --- | --- | --- |
| **Ownership** | Write one sentence stating who decides the rule | Simply counting accessed fields |
| **Cohesion** | Check whether the method shares reasons to change with target | Turning an entity into a Large Class holding everything |
| **Coupling** | Inspect parameters, imports, adapters, and dependency direction after moving | Pulling HTTP, DB, or UI into domain |
| **Invariant** | Verify the method guards state across all write paths | Moving only the check while leaving setters open to bypass |
| **Compatibility** | Check public APIs, ORMs, DI, serializers, and other consumers | Deleting old methods before migrating callers |

A strong indicator is **a method using substantial target-object data to make a decision belonging to that target's lifecycle**, while the source class merely forwards or orchestrates. Conversely, if a method spans **two or more boundaries**, consider **moving only the intrinsic decision slice**.

## 5. First Example: Order Subtotal Placed Outside Cart

Suppose **Cart** owns its line items. Illustrative contract:

- Each line has SKU, **unitPriceCents**, and **quantity**.
- Money uses integer **cents**; quantity is a positive integer.
- Cart returns **subtotalCents** of its added lines; no taxes, shipping, or promotions.
- Cart prevents callers from mutating line items through exposed references.
- Total must be a JavaScript **safe integer**, throwing an error if exceeded.

Here is the concrete problem: **calculating merchandise subtotal** belongs to Cart; **CheckoutUseCase** may need subtotal to coordinate payment or quoting.

### 5.1. Before: CheckoutCalculator Reads Deeply into Cart Data

~~~ts
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
}>;

class Cart {
  private readonly lines: readonly CartLine[];

  constructor(lines: readonly CartLine[]) {
    this.lines = lines.map(line => ({ ...line }));
  }

  getLines(): readonly CartLine[] {
    return this.lines.map(line => ({ ...line }));
  }
}

class CheckoutCalculator {
  subtotalCents(cart: Cart): number {
    let total = 0;
    for (const line of cart.getLines()) {
      if (
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitPriceCents) ||
        line.unitPriceCents < 0
      ) {
        throw new Error("INVALID_CART_LINE");
      }
      const amount = line.unitPriceCents * line.quantity;
      if (
        !Number.isSafeInteger(amount) ||
        !Number.isSafeInteger(total + amount)
      ) {
        throw new Error("CART_TOTAL_OVERFLOW");
      }
      total += amount;
    }
    return total;
  }
}
~~~

In this version, Cart only holds lines and a getter. **CheckoutCalculator** pulls every line to compute subtotal itself. If other places—quoting, batch ordering, or mobile cart previews—also need subtotal, callers can diverge with different calculations and constraints.

**Point to verify:** if subtotal calculation is a shared policy belonging to Cart, keeping it in CheckoutCalculator may be **Misplaced Behavior**. Yet if the calculator owns a **channel-specific post-discount final price** formula, moving that entire calculation into Cart may be wrong.

### 5.2. Choosing Which Slice of Behavior to Move

From the specification, we can separate:

1. **Single-line invariants and amount multiplication:** controlled by Cart or a line-item value object.
2. **Merchandise subtotal:** owned by Cart, as it derives directly from the lines it holds.
3. **Discount/tax/shipping policies:** do not automatically belong to Cart; may belong to separate policies.
4. **Persisting Cart and calling the payment gateway:** belongs to application/infrastructure, not moved into Cart just to "group code."

This is **responsibility-driven Move Method**, rather than dumping all checkout code into domain.

### 5.3. After: Cart Validates Inputs and Computes Subtotal Itself

~~~ts
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
}>;

class Cart {
  private readonly lines: readonly CartLine[];

  constructor(lines: readonly CartLine[]) {
    const copies = lines.map(line => {
      this.assertValidLine(line);
      return Object.freeze({ ...line });
    });
    this.lines = Object.freeze(copies);
  }

  private assertValidLine(line: CartLine): void {
    if (
      !Number.isSafeInteger(line.quantity) ||
      line.quantity <= 0 ||
      !Number.isSafeInteger(line.unitPriceCents) ||
      line.unitPriceCents < 0
    ) {
      throw new Error("INVALID_CART_LINE");
    }
  }

  subtotalCents(): number {
    let total = 0;
    for (const line of this.lines) {
      const amount = line.unitPriceCents * line.quantity;
      if (
        !Number.isSafeInteger(amount) ||
        !Number.isSafeInteger(total + amount)
      ) {
        throw new Error("CART_TOTAL_OVERFLOW");
      }
      total += amount;
    }
    return total;
  }

  lineCount(): number {
    return this.lines.length;
  }
}

class CheckoutQuoteService {
  subtotalCents(cart: Cart): number {
    return cart.subtotalCents();
  }
}
~~~

This is a **replacement version**, not a second `Cart` class declared in the same TypeScript file as Section 5.1. **CheckoutQuoteService** remains an illustrative caller; if it only forwards a single method, it can be removed in a separate change **once confirmed not to be a public facade or important integration boundary**.

In the new design, Cart:

- Validates line items upon construction rather than waiting for an external calculator call.
- Denies callers write access to **lines**.
- Owns the **subtotalCents** calculation with consistent semantics for consumers.
- Exposes intention-revealing methods instead of forcing callers to read every line to calculate totals.

**Behavior-preservation note:** moving validation from `subtotalCents()` into the constructor causes errors to surface **earlier**. If legacy callers were allowed to construct Cart with invalid lines and fix them later, that is a contract change; separate **Encapsulate Field / invariant tightening** from the move-function refactor. This example assumes **Cart is created from a complete list of valid lines** and does not support invalid draft states.

### 5.4. Testing Calculation Behavior After the Move

~~~ts
import assert from "node:assert/strict";

const cart = new Cart([
  { sku: "A", quantity: 2, unitPriceCents: 1_500 },
  { sku: "B", quantity: 1, unitPriceCents: 700 }
]);

assert.equal(cart.subtotalCents(), 3_700);
assert.equal(cart.lineCount(), 2);
assert.equal(cart.subtotalCents(), 3_700);

assert.throws(
  () => new Cart([
    { sku: "BAD", quantity: 0, unitPriceCents: 100 }
  ]),
  /INVALID_CART_LINE/
);

assert.throws(
  () => new Cart([
    { sku: "BIG", quantity: 2, unitPriceCents: Number.MAX_SAFE_INTEGER }
  ]).subtotalCents(),
  /CART_TOTAL_OVERFLOW/
);
~~~

Tests prove **Cart** computes subtotal without depending on CheckoutCalculator, while documenting error behavior. For real data, add tests for line-count limits, currency types, cart statuses, and unvalidated JSON inputs.

## 6. When Moving an Entire Method Is a Good Choice

A method can move intact when:

1. **Most of its logic** belongs to a single rule owned by the target object.
2. It performs no I/O or side effects belonging to the source class's responsibilities.
3. It does not require the target object to accept "foreign" dependencies like an HTTP client, request context, or ORM transaction.
4. After moving, the **target API** expresses named behavior and protects invariants better.
5. Callers are updated or given appropriate compatibility layers.

For instance, **subtotal** calculation usually depends only on Cart and confirmed Cart pricing rules. Conversely, a method that computes subtotal, applies vouchers, calls the payment gateway, and saves an invoice **should not move wholesale into Cart**.

### 6.1. Move Method Is More Than Moving Lines of Code

Moving a method may require:

- Replacing parameter **cart: Cart** with **this** inside Cart.
- Replacing external data getters with encapsulated state access.
- Adjusting API names, imports, and dependencies.
- Relocating or centralizing object-level validation.
- Removing the old call path once callers are migrated and tests pass.

Moving "the exact code body" while leaving all fields public and letting callers recompute logic does not fix the root cause.

## 7. Second Example: ShippingUseCase Mixes Domain Decisions and Integration

Shipping involves more behavioral kinds than subtotal calculation. Suppose the order policy states:

- Order starts in **draft** and can be **confirmed**.
- Only orders that are **confirmed** and have **payment captured** may transition to **shipped**.
- Tracking number must be non-empty.
- An already shipped Order cannot be shipped twice.
- Caller's shipping permission and carrier tracking-number validity are **rules external to Order**.

This is an **illustrative** policy, not a universal law: COD orders or installment payments may require different rules. Calling carriers, ensuring transactionality, and enforcing security must be designed separately.

### 7.1. Before: One Use Case Both Decides and Assigns State

~~~ts
type LegacyOrderStatus = "draft" | "confirmed" | "shipped";

type LegacyOrder = {
  id: string;
  destinationCountry: string;
  status: LegacyOrderStatus;
  paymentCaptured: boolean;
  trackingNumber?: string;
};

type ShipCommand = Readonly<{
  orderId: string;
  trackingNumber: string;
  actorId: string;
}>;

interface LegacyOrderRepository {
  findById(id: string): Promise<LegacyOrder | null>;
  save(order: LegacyOrder): Promise<void>;
}

interface ShippingAuthorization {
  assertCanShip(actorId: string, orderId: string): Promise<void>;
}

interface CarrierTrackingPolicy {
  assertTrackingSupported(
    destinationCountry: string,
    trackingNumber: string
  ): Promise<void>;
}

class LegacyShipOrderUseCase {
  constructor(
    private readonly orders: LegacyOrderRepository,
    private readonly authorization: ShippingAuthorization,
    private readonly carrier: CarrierTrackingPolicy
  ) {}

  async execute(command: ShipCommand): Promise<void> {
    const order = await this.orders.findById(command.orderId);
    if (!order) throw new Error("ORDER_NOT_FOUND");

    await this.authorization.assertCanShip(
      command.actorId, order.id
    );

    if (
      order.status !== "confirmed" ||
      !order.paymentCaptured
    ) {
      throw new Error("CANNOT_SHIP");
    }
    if (!command.trackingNumber.trim()) {
      throw new Error("INVALID_TRACKING");
    }

    await this.carrier.assertTrackingSupported(
      order.destinationCountry,
      command.trackingNumber
    );

    order.status = "shipped";
    order.trackingNumber = command.trackingNumber;
    await this.orders.save(order);
  }
}
~~~

This is the **before-refactoring** model, which also exposes a public **order.status** write path. The use case knows **both Order's internal rules** and infrastructure. If a batch job needs to ship an order, it can assign fields directly without going through conditions. This is a case where **execute()** must not move wholesale into Order, because execute also contains **authorization**, **carrier**, and **repository**.

### 7.2. Grouping Behavior by Owner

| Part of execute() | Appropriate Responsible Place | Why |
| --- | --- | --- |
| Find Order by ID | Repository / application service | I/O and storage mechanism |
| Check actor permission for Order | Application / authorization policy | Combines identity, roles, and security context |
| Check confirmed and captured | **Order** | State-transition invariant |
| Check non-empty tracking when shipping | **Order** | Minimum requirement of shipped state |
| Validate tracking per carrier/country | Carrier adapter/policy | Depends on rules external to Order |
| Record shipped/tracking state | **Order** | Internal state transitions must be controlled |
| Persist Order and transaction | Repository/application | Persistence and concurrency |

This analysis shows we need to **move a slice of behavior**, not force the use case into a giant method on Order.

### 7.3. Boundary Sketch After Moving

~~~mermaid
flowchart TD
    Client["Ship command"] --> UseCase["ShipOrderUseCase: orchestrates"]
    UseCase --> Auth["Authorization policy"]
    UseCase --> Carrier["Carrier tracking policy"]
    UseCase --> Repo["OrderRepository"]
    UseCase --> Order["Order.ship(tracking)"]
    Order --> Invariant["Invariants: confirmed, captured, tracking"]
    Repo --> Database["Database / version check"]
~~~

The diagram illustrates **responsibilities**, not an assertion that network calls and DB writes automatically share one transaction. In real protocols, you must design carrier confirmation timing, idempotency, and failure recovery.

## 8. After Refactoring: Order Owns State Transitions

### 8.1. Domain Entity with Meaningful Behavior

~~~ts
type OrderStatus = "draft" | "confirmed" | "shipped";

class Order {
  private phase: OrderStatus = "draft";
  private captured = false;
  private shipmentTracking?: string;

  private constructor(
    readonly id: string,
    readonly destinationCountry: string
  ) {}

  static create(id: string, destinationCountry: string): Order {
    if (!id.trim() || !destinationCountry.trim()) {
      throw new Error("INVALID_ORDER_IDENTITY");
    }
    return new Order(id, destinationCountry);
  }

  get status(): OrderStatus {
    return this.phase;
  }

  get paymentCaptured(): boolean {
    return this.captured;
  }

  get trackingNumber(): string | undefined {
    return this.shipmentTracking;
  }

  confirm(): void {
    if (this.phase !== "draft") throw new Error("NOT_DRAFT");
    this.phase = "confirmed";
  }

  recordPaymentCaptured(): void {
    if (this.phase !== "confirmed") {
      throw new Error("NOT_CONFIRMED");
    }
    this.captured = true;
  }

  canShip(): boolean {
    return this.phase === "confirmed" && this.captured;
  }

  ship(trackingNumber: string): void {
    if (!this.canShip()) throw new Error("CANNOT_SHIP");
    if (!trackingNumber.trim()) throw new Error("INVALID_TRACKING");

    this.shipmentTracking = trackingNumber;
    this.phase = "shipped";
  }
}
~~~

The key point is **Order.ship() validates preconditions before assigning state**. External callers have no generic setter to jump from `draft` to `shipped`. **canShip()** can help the orchestrating layer avoid an unnecessary carrier call, yet **ship() must still re-check**; never assume every caller checked `canShip` first.

This model covers **in-memory state** only, without snapshot/restore. When loading the entity from a database, the repository must reconstruct it through a mechanism preserving invariants, rather than using reflection or public setters to assemble invalid combinations.

### 8.2. Use Case Retains Exact Integration Parts

~~~ts
interface OrderRepository {
  findById(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

class ShipOrderUseCase {
  constructor(
    private readonly orders: OrderRepository,
    private readonly authorization: ShippingAuthorization,
    private readonly carrier: CarrierTrackingPolicy
  ) {}

  async execute(command: ShipCommand): Promise<void> {
    const order = await this.orders.findById(command.orderId);
    if (!order) throw new Error("ORDER_NOT_FOUND");

    await this.authorization.assertCanShip(
      command.actorId, order.id
    );

    // Check early to avoid unnecessary I/O.
    if (!order.canShip()) throw new Error("CANNOT_SHIP");
    if (!command.trackingNumber.trim()) {
      throw new Error("INVALID_TRACKING");
    }

    await this.carrier.assertTrackingSupported(
      order.destinationCountry,
      command.trackingNumber
    );

    // Domain re-checks; this is the actual state-transition path.
    order.ship(command.trackingNumber);
    await this.orders.save(order);
  }
}
~~~

This snippet **preserves the orchestration role** of the use case; it no longer mutates internal fields directly. The **non-empty tracking** check runs early before querying the carrier and is checked again by Order. The two checks serve different purposes: avoiding wasted I/O at the application layer and **keeping invariants unbypassable** in domain. If policy duplication needs to be avoided, a complete validation API on Order can be called again on transition; avoid letting **two rule sets drift apart over time**.

### 8.3. Do Not Confuse Invariant Protection with Transaction Protection

Suppose two requests load Order version 7 concurrently before shipping. Each Order instance validates internally, yet both can still **save()** their stale snapshot and cause a **lost update**, or generate two shipping labels. Repositories may need **optimistic concurrency/versioning**, transactions, or idempotency. **Move Method keeps a single instance valid; it does not replace database concurrency control**.

If **carrier.assertTrackingSupported()** is a pure query, calling it before save makes sense for this example. If it actually **registers a label, charges a fee, or creates a shipment** externally, you must redesign ordering, retries, sagas/outbox, or compensation; never imply an HTTP call participates inside a database transaction.

## 9. Tests Proving Responsibility Moved Properly

### 9.1. Direct Unit Tests on Order

~~~ts
import assert from "node:assert/strict";

const order = Order.create("ORD-A1B2C3", "VN");

assert.equal(order.status, "draft");
assert.equal(order.canShip(), false);
assert.throws(
  () => order.ship("TRACK-1"),
  /CANNOT_SHIP/
);

order.confirm();
assert.equal(order.canShip(), false);
assert.throws(
  () => order.ship("TRACK-1"),
  /CANNOT_SHIP/
);

order.recordPaymentCaptured();
assert.equal(order.canShip(), true);
assert.throws(
  () => order.ship("   "),
  /INVALID_TRACKING/
);
assert.equal(order.status, "confirmed");

order.ship("TRACK-1");
assert.equal(order.status, "shipped");
assert.equal(order.trackingNumber, "TRACK-1");
assert.throws(
  () => order.ship("TRACK-2"),
  /CANNOT_SHIP/
);
~~~

These assertions target **Order's invariants and state transitions**, independent of HTTP, repositories, or carriers. Tests show **ship() does not mutate state when throwing**, and new callers need not duplicate confirmed/captured checks.

### 9.2. Use-Case Boundary Tests

In integration tests, verify:

- **Authorization denied:** carrier is not called and Order is not saved.
- **Order not found:** returns error per contract, no shipment created.
- **Order ineligible:** external adapter is not called, shipped state is not saved.
- **Invalid tracking:** domain or application error is properly expressed, no new state.
- **Carrier rejects:** Order is not saved as shipped.
- **Repository save fails:** error is handled without falsely declaring shipment success.
- **Two concurrent calls:** repository/versioning or transaction behaves per policy.
- **Retry after timeout:** does not silently emit two external shipments.

A passing test calling **Order.ship()** directly **does not prove** transactional, authorization, or distributed-consistency properties. Each layer must be verified according to its responsibility.

### 9.3. Preserving Behavior and Legacy Error Handling

If previous code allowed repeated **recordPaymentCaptured()** calls or supported COD payments, refactoring does not automatically allow banning or altering them. Such changes require dedicated tests and separate business requirements. In this lesson, versions are simplified to explain **responsibilities**, not a full production migration.

## 10. Moving a Slice of Behavior: Extract Function Before Move

Many real methods contain **two or three kinds of responsibility**. Moving the entire method into an entity can break architecture. A helpful sequence is:

1. **Extract the pure logic** or invariant check into a named function.
2. **Write tests at the current level** to lock down inputs, outputs, and side-effect ordering.
3. **Move the extracted piece to the proper owner**.
4. **Keep orchestration** in the source class, replacing the extracted block with a named call.
5. **Remove old update paths only** after migrating callers and protecting compatibility.

In ShippingUseCase, the check:

~~~ts
// Domain rule slice before moving:
function isEligibleForShipment(
  status: OrderStatus,
  paymentCaptured: boolean
): boolean {
  return status === "confirmed" && paymentCaptured;
}
~~~

can serve as an intermediate step before becoming **Order.canShip()**; afterward, **Order.ship()** holds both validation and transition. However, if you only move **isEligibleForShipment** while leaving **order.status = "shipped"** public, callers still have a bypass path. **Moving a predicate does not mean the invariant is encapsulated**.

### 10.1. Distinguishing Extract Function and Move Function

**Extract Function** separates logic into a named unit, potentially staying in the same module. **Move Function** changes ownership, imports, and how callers access it. Both steps should be verified incrementally when risk is high: restructure internally first, verify tests pass, then transfer ownership.

### 10.2. Do Not Move Adjacent I/O Just Because It Sits Next to Checks

In a shipping method, **await carrier.validateTracking(...)** may sit directly below the **order.status** check. Proximity in a file does not prove shared responsibility. Domain should keep only the rules and data it owns; adapters keep provider details, and use cases orchestrate.

## 11. Having Data Does Not Mean Owning All Responsibilities

A mechanical reading of Feature Envy is: **"if a method reads many properties of X, move it to X."** This can be wrong because **data storage location** and **decision ownership** do not always coincide.

### 11.1. Invoice Formatting Belongs to Presentation

~~~ts
type InvoiceViewData = Readonly<{
  invoiceNo: string;
  customerName: string;
  totalCents: number;
}>;

function renderInvoiceHeading(data: InvoiceViewData): string {
  return "Invoice " + data.invoiceNo +
    " - " + data.customerName;
}
~~~

This function reads multiple fields of an Invoice view, yet it serves **display formatting**. Moving it into the Invoice domain entity can couple domain to UI/localization. If producing HTML, untrusted data must also be escaped; this snippet creates a plain text string only, **not a safe HTML builder**.

### 11.2. Tax Policies Do Not Automatically Belong to Money

~~~ts
type TaxContext = Readonly<{
  country: string;
  category: string;
  taxableCents: number;
}>;

interface TaxPolicy {
  taxCents(context: TaxContext): number;
}
~~~

Although tax operates on monetary amounts, **Money** should own addition/subtraction and currency-unit invariants. Tax rules belong to **TaxPolicy** because they depend on country, item category, effective date, and regulations. Putting them into Money just because it reads **cents** forces Money to know unrelated business rules.

### 11.3. Decisions Spanning Multiple Aggregates

A rule "accept a new order when customer is not blocked, inventory is available, and credit limit permits" depends on multiple objects and may need fresh data from different sources. You cannot default to placing everything inside Customer or Order just because one object has more fields. A **domain service/policy** can own the pure decision; an **application service** handles loading data, permissions, and transactions.

### 11.4. External System Rules

A carrier enforces country-specific tracking-number formats. That rule does not necessarily belong to Order, as it can change when an adapter or provider changes. Order may require only **non-empty tracking**, while **CarrierTrackingPolicy** checks the carrier contract.

## 12. When Data Is a DTO or Record, Where Should Functions Live?

Not every system uses behavior-rich domain entities. Data in TypeScript can be immutable objects paired with pure functions:

~~~ts
type OrderState = Readonly<{
  status: "draft" | "confirmed" | "shipped";
  paymentCaptured: boolean;
}>;

function canShipOrder(state: OrderState): boolean {
  return state.status === "confirmed" &&
    state.paymentCaptured;
}
~~~

In a codebase following **functional core**, placing **canShipOrder** directly in the **order-domain** module can be the **appropriate home**, even without an `Order` class. The principle remains **knowledge ownership and dependency boundaries**, not requiring methods to look like **this.canShip()**.

Conversely, if **OrderState** is solely an **HTTP DTO**, adding domain methods onto the DTO class can blur untrusted payloads with authoritative state. Parse/validate, map into domain or pass to appropriate policies before mutating truth.

### 12.1. Data Class and DTO Do Not Share the Same Expectations

- **DTO / response model:** may have fields only, since its responsibility is transporting data.
- **Persistence row:** mirrors storage schema and loaded/saved data, not the full domain contract.
- **Domain entity:** if it has a lifecycle and invariants, it should provide controlled state-mutation paths.
- **Value object:** may have very few methods yet must express clear values and invariants.

Therefore, **Move Method** into an entity is not a blanket technique to "cure" every Data Class. First identify **which object holds business responsibility**.

## 13. Cohesion and Coupling: Measuring Boundary Quality After Move

**Cohesion** describes how tightly parts of a module/class work together for one meaningful responsibility. **Coupling** describes dependency strength between components. Move Method is generally expected to **increase cohesion** in the behavior owner and **reduce unnecessary coupling** between callers and internal data.

### 13.1. Positive Indicators

Before refactoring, three callers read **status** and **paymentCaptured**, deciding transitions themselves. After refactoring, all three invoke **order.ship()** through an appropriate use case. Internal policy sits in one place, internal data need not be fully exposed, and tests cover transition paths.

### 13.2. Negative Indicators

Suppose a team moves **ShipOrderUseCase.execute()** intact into Order. Now Order imports **OrderRepository**, **CarrierSdk**, **AuthClient**, and **Logger**, and handles retries. When the carrier SDK changes, domain Order must change. File count shrinks, yet infrastructure coupling **rises**, creating **Large Class** risk and heavier domain tests.

### 13.3. Evaluation Table

| Signal | After a Good Move | After a Suspect Move |
| --- | --- | --- |
| Reason to change | One rule clearly belongs to its owner | Entity absorbs UI, API, and persistence |
| Internal data | Fewer getters/setters exposed | More fields must be made public for moved code to work |
| Dependency direction | Domain knows nothing of external adapters | Domain imports SDK/ORM/HTTP |
| Tests | Pure rules become easier to test | Must spin up network and DB to test a calculation |
| Callers | Call named behavioral APIs | Still check/mutate state across many places |
| Edit scope | One policy edited mainly in one spot | Editing one policy ripples across unrelated domains |

There are no absolute numeric thresholds for cohesion or coupling; metrics help **ask questions**, alongside inspecting business rules and change history.

## 14. Method Names and Access Control After Moving

A refactoring should improve the **API's vocabulary**:

~~~ts
// Overly generic API, easy to bypass rules:
// order.setStatus("shipped");
// order.setPaymentCaptured(true);

// Intention-revealing business API:
order.confirm();
order.recordPaymentCaptured();
order.ship("TRACK-1");
~~~

The name **ship()** states intent clearly and establishes a single checkpoint before changing status. Fields used to guard invariants should have restricted write access, rather than moving the check while leaving public setters open.

However, **TypeScript `private`** does not replace data validation during ORM/JSON restoration and does not solve database concurrency. Compile-time **readonly** still requires environment-appropriate runtime handling. Snapshots returned from an entity must avoid giving callers mutable references to internal state.

### 14.1. When Legacy Public APIs Have Consumers

If **CheckoutCalculator.subtotalCents(cart)** is used by clients outside the package, deleting it immediately to force **cart.subtotalCents()** can break compatibility. A temporary adapter class:

~~~ts
class LegacyCheckoutCalculator {
  subtotalCents(cart: Cart): number {
    return cart.subtotalCents();
  }
}
~~~

can assist migration. This class is a **time-bounded compatibility bridge**, not a place to keep evolving separate pricing rules. Once all consumers migrate and a versioning/deprecation plan is met, consider removing it.

### 14.2. Do Not Change Exceptions Accidentally

If the old method returned `false` when ineligible while the new method throws **CANNOT_SHIP**, that is a contract change. You can offer **canShip()** for queries and **ship()** for state-changing commands, yet callers must be migrated per expectation. Evaluate error types, error ordering, and before/after side effects.

## 15. Step-by-Step Safe Refactoring Workflow

### Step 1. Pick One Hard-to-Maintain Behavior

For example: "Changing shipment conditions requires editing three places and a batch job bypasses them"; or "CheckoutCalculator and OrderPreview both compute Cart subtotal manually." Describe **a concrete consequence** rather than saying "method is in the wrong class."

### Step 2. Map Data, Callers, and Decision Sites

List which fields the method reads, who owns them, how many places write them, where side effects occur, and whether calls enter via API, jobs, events, or DI. Check external package consumers if public interfaces are involved.

### Step 3. State Rules and Invariants in Domain Language

For example, "Order transitions from confirmed to shipped only once payment is captured" or "Cart subtotal equals the sum of quantity × unitPriceCents across all valid lines." Note edge cases like COD, refunds, negative quantities, currencies, or discounts if required.

### Step 4. Lock Current Behavior with Tests

Write characterization and contract tests for outputs, errors, side effects, and ordering. Do not rush to "fix" business rules while moving a method, or it becomes hard to tell structural bugs from policy changes.

### Step 5. Decide Between Moving Whole or Moving a Slice

- **Move the whole method** when it truly belongs to one owner and pulls no external dependencies.
- **Extract Function then Move Function** when the source method mixes domain decisions with I/O or presentation.
- **Keep the method as is** if it is a properly placed domain service, adapter, or use case.

### Step 6. Make Small Changes, Testing After Each Step

Place the new method on the target, migrate some callers, and keep adapters if compatibility requires it. Encapsulate write paths that could bypass invariants. Run unit tests, type-checks, and relevant integration/contract tests.

### Step 7. Verify Dependency Direction and Concurrency

Check whether the target class imports infrastructure, becomes overloaded, restores valid state, and whether repositories detect overlapping updates. For events/queues, watch idempotency and duplicate messages.

### Step 8. Clean Up Old Paths After Verification

Remove duplicated methods, getters/setters, imports, and branches **only after** confirming no consumers remain or following a compatibility plan. Never leave two decision sources coexisting indefinitely.

### Step 9. Validate with the Next Real Change

Test a policy tweak or add a new caller. Can maintainers locate the decision faster? Are edit sites and impacted tests more reasonable? If not, revisit responsibility allocation.

## 16. Related Refactoring Options

| Technique | When Appropriate | Caveats |
| --- | --- | --- |
| **Move Method / Move Function** | A behavior has a clear owner yet sits in another module/class | Check APIs, dependencies, and tests |
| **Extract Function** | Only part of a method needs extraction or naming | Do not over-fragment into confusing tiny flows |
| **Encapsulate Field** | Callers can mutate state bypassing invariants | Handle ORM, serialization, and legacy data |
| **Extract Class** | A group of responsibilities and data lacks its own owner | Avoid creating pass-through-only classes |
| **Inline Class/Function** | Intermediate wrapper loses value after moving behavior | Do not break public facades/adapters |
| **Introduce Parameter Object** | Related parameters consistently travel together | Parameter Objects do not automatically become domain entities |
| **Replace Primitive with Object** | Primitives hide units/rules like Money or OrderId | Do not wrap every string indiscriminately |
| **Keep Domain Service / Policy** | Rule truly spans multiple entities or separate domain knowledge | Do not force into entities just for reading a few fields |

These techniques are **tools**, not a checklist to complete. A successful refactoring can be just a **small Move Method with solid tests**.

## 17. Relationship to the Module's Code Smells

| Code Smell | What Misplaced Behavior Can Cause or Hide | Verification Question |
| --- | --- | --- |
| **Long Method** | Use case mixes domain invariants with I/O and branching | Can decision slices be extracted and moved to the owner? |
| **Large Class** | Service gathers rules of many entities, or entity absorbs too many moved methods | How many independent reasons to change are bundled here? |
| **Duplicate Code** | Multiple callers compute totals or check shipping conditions | Is this **the same knowledge** or merely similar syntax? |
| **Feature Envy** | External method digs into entity data to make the entity's decision | Does the decision truly belong to the entity or a domain service/presentation? |
| **Shotgun Surgery** | Changing one invariant requires editing controller, batch, handler, and service | Can we establish one guarded, unbypassable update path? |

One smell can be a **symptom of another**, yet relationships are not strictly one-way. For example, keeping a **tax policy** outside Money may be right rather than Feature Envy; a **Long Method** in a compiler might be an algorithm with one cohesive responsibility. Always inspect code, ownership, and real requirements.

### 17.1. Relationship with Data Class

If Order has only fields and setters, services end up carrying its invariants. Yet moving behavior into **OrderResponseDto** simply because the DTO holds similar fields is wrong: DTOs transport data per contract and do not own Order's lifecycle.

### 17.2. Relationship with Premature Abstraction

When unsure where behavior belongs, teams may invent **UniversalBusinessService** and speculative interfaces for every future case. That usually obscures ownership further. Identify an **existing** concept and need before creating new abstractions.

## 18. Measurements and Evidence to Confirm Improvement

| Observation | Reference Value | Limitation |
| --- | --- | --- |
| External methods reading many fields of one entity | Feature Envy candidates | Presentation and multi-object policies also read data |
| Public setters and state-update paths | Invariant bypass risk | DTOs/records having setters is normal |
| Files touched for one policy change | Possible Shotgun Surgery? | Legitimate schemas, tests, and consumers still need updates |
| Files commonly co-changing in PRs | Are behavior and data split across wrong responsibilities? | One PR can bundle multiple requirements |
| Class dependencies after Move | Did infrastructure coupling increase? | Not every dependency is bad |
| Unit tests needing DB/network mocks to check one rule | Is a rule sitting in use case / infrastructure? | End-to-end integration tests remain necessary |
| Invalid-state or data-drift bugs | Are guarded update paths missing? | Bugs can also stem from transactions and retries |
| Time to find edit site, review, and rollback | Are boundaries more maintainable? | Depends on experience, data, and change scale |

### 18.1. A Small Change Experiment

Give someone unfamiliar with the module a requirement: **"Block shipping when payment is not captured, while still letting the API display confirmed status."** Compare both versions on:

1. How many places must be read to find the rule source.
2. How many write paths could bypass the condition.
3. Which tests confirm state does not change on error.
4. Whether external adapters, ORMs, or UI must be needlessly touched.
5. Review duration and remaining ambiguous questions.

Results provide **contextual evidence**; there is no arithmetic rule that "fewer two files is always better." The aim is **clear responsibility and fewer change-induced errors**.

## 19. Mistakes When Moving Methods

**"Method uses lots of X's data, so always Move into X."** False. Formatters, serializers, reports, and orchestrating services have different reasons to change than entities.

**"Once we have domain methods, strip all logic from the application service."** Wrong. Application still needs authorization, repositories, transactions, I/O, retries, and multi-object coordination.

**"Just move the canShip check into Order."** Insufficient if callers still have **setStatus("shipped")** to skip checks. State-transition behavior must be guarded too.

**"Move Method only changes structure."** Not necessarily if it alters validation timing, error types, call order, or public APIs. For pure refactoring, verify observable behavior before and after.

**"Domain methods guarantee safety under concurrent requests."** No. Each instance may be valid while two transactions still overwrite one another; concurrency control is needed at storage.

**"A big entity proves behavior is in the right place."** No. Dumping tax, UI, HTTP, and payment into Order creates a Large Class.

**"Adding a new interface always solves coupling."** No. An interface without a clear contract or owner just adds indirection; keep boundaries with genuine value.

**"Better naming fixes the smell."** No. Renaming **CommonOrderManager** to **OrderDomainCoordinator** while still letting every service mutate status directly does not fix scattered responsibility.

## 20. Case Exercises and Suggested Solutions

### Exercise 1. Finding Misplaced Behavior

~~~ts
class Customer {
  constructor(
    readonly registeredAt: Date,
    readonly emailVerified: boolean
  ) {}
}

function eligibleForWelcomeBonus(customer: Customer): boolean {
  return customer.emailVerified;
}
~~~

**Question:** Should **eligibleForWelcomeBonus** move into Customer?

**Hint:** Insufficient information. If this is an eligibility invariant tied to Customer's lifecycle and owned solely by Customer, placing it near domain makes sense. If it is a **marketing policy** changing independently, it belongs to **WelcomeBonusPolicy** despite reading a Customer field. Names and field counts alone are inconclusive.

### Exercise 2. Which Slice of a Use Case to Move?

A **RefundUseCase** reads **Payment.capturedAmount**, checks the refund does not exceed captured amount, calls the payment gateway, records the refund, and publishes an event. The team wants to move all of **execute()** into Payment.

**Hint:** Consider moving the **allowed-refund invariant** and internal transition into Payment or an owning policy, while keeping **gateway, repository, transaction, and events** in orchestration/adapters. Clarify partial/multiple refunds, remaining refundable balance, and concurrent updates, avoiding letting Payment know SDKs.

### Exercise 3. When Not to Move Method?

~~~ts
function renderOrderCard(order: Order): string {
  return "Order: " + order.id + " - " + order.status;
}
~~~

**Hint:** This is likely presentation: it depends on language, UI, templates, and display rules, not domain, despite reading two Order fields. If output is HTML, untrusted data must be escaped; pulling HTML into Order introduces unnecessary coupling.

### Exercise 4. Duplicated Rule

API, background job, and event consumer all check **order.status === "confirmed" && order.paymentCaptured** before setting **status = "shipped"**.

**Hint:** If this is an Order invariant, consider **order.ship(tracking)** checking and transitioning state in one place. Migrate callers through an appropriate use case; close bypass setters; write error-path tests and ensure persistence handles concurrent writes.

### Exercise 5. Who Owns Subtotal Calculation?

Cart holds a list of **CartLine** with quantity/price; CheckoutService and CartPreviewService both iterate the lines to compute the exact same subtotal under the exact same policy.

**Hint:** This is a **Move Method** candidate into Cart or a cart value object after confirming subtotal shares the same meaning. Test normal cases, empty cart, overflow, invalid data, and all callers. If one service calculates **post-promotion price**, do not merge it into subtotal.

### Exercise 6. Is a Domain Service Needed?

A discount rule needs Customer transaction history, promotional seasons, and a threshold configured by marketing.

**Hint:** A **DiscountPolicy** or domain service with explicit inputs and contracts can own it rather than cramming it into Customer or Order. The application service loads data and picks the requested policy version. If I/O exists, separate loading from calculation for testability.

### Exercise 7. Refactoring Across an API Boundary

**InvoiceCalculator** is a public API used by multiple modules, currently only computing **invoice.total** from Invoice lines. The team wants to move the method to Invoice and immediately delete the old class.

**Hint:** Ownership may be right, yet immediate deletion breaks consumers. Keep a forwarding adapter during deprecation/migration, verify contract tests and versioning, then delete on schedule. Do not keep two distinct total formulas alive.

### Exercise 8. Tests Pass Yet Production Breaks

Unit tests for **order.ship()** pass, yet when two workers load the same Order concurrently, one writes `shipped` while the other writes `confirmed` from a stale copy.

**Hint:** This is an **optimistic concurrency / lost update** issue at the repository. Protecting invariants per instance is necessary but insufficient. Add versioning/transactions and concurrency integration tests; on conflict, reload and re-evaluate rules rather than overwriting blindly.

## 21. Move Method Decision Checklist

Before proposing a Move Method, confirm:

1. **What is the behavior doing**, and what outcome do users/callers observe?
2. **Which data truly belongs to the decision's owner?**
3. **Who has authority to change the rule**, and which component does this behavior co-change with?
4. Does the method contain **I/O, authorization, transactions, UI**, or infrastructure details?
5. Does moving the **whole method** make sense, or should only a slice be extracted?
6. After moving, do any **setters/bypass paths** or duplicate policies remain?
7. Do callers and **public APIs** need compatibility bridges or versioning?
8. Do tests verify **outputs, errors, side effects, and post-error state**?
9. Are there **concurrency, ORM hydration, or message retry** risks at the state storage boundary?
10. After moving, are dependency direction and readability **genuinely better**, or merely fewer lines in one file?

If you cannot answer who owns a rule, verify business context first; moving code arbitrarily can make things worse. Once ownership and tests are clear, make the **smallest** change to limit risk and preserve separation of responsibilities.

## 22. Summary

**Misplaced Behavior is not mechanically "a method far from data"; it is a mismatch between where logic sits and who actually owns the responsibility or invariant.** An external helper reading many Order fields can signal Feature Envy if it makes decisions belonging to Order's lifecycle. Yet HTML formatters, tax policies, or workflows calling multiple services can rightly live outside entities.

**Move Method / Move Function** fits when an entire behavior belongs to a clear owner; **Extract Function then Move** fits when a use case mixes domain logic with permissions, I/O, and persistence. While moving, protect behavior with tests, check compatibility and bypassable write paths, and account for transactions, concurrency, and historical data.

The goal of refactoring is **each decision having one clear accountable owner, objects protecting their invariants, layers depending in the right direction, and maintainers knowing where to edit when requirements change**—not moving every method into whichever class holds the most fields.
