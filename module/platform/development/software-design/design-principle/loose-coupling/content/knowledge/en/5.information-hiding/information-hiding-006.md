# Reducing Access Chains Across Multiple Objects

## Lesson Objectives

In loosely coupled design (Loose Coupling), a component should collaborate with objects through clearly scoped contracts. When code repeatedly traverses through multiple objects to fetch data or drive behavior, the caller begins to depend on the internal structure of an entire group of objects. Even a small change to that structure can force edits in many places.

This lesson focuses on identifying and reducing access chains such as `a.getB().getC().getD()` while keeping responsibilities in the right place. After this lesson, you will be able to:

- Recognize access chains that leak object structure.
- Explain the relationship among access chains, encapsulation, information hiding, and the Law of Demeter.
- Move operations back to the object that owns the required data or behavior.
- Design methods and result types named after business intent.
- Distinguish object navigation from intentional method chaining and DTO data access.
- Test behavior across stable boundaries rather than verifying each internal access step.

## 1. What Is an Access Chain Across Multiple Objects?

An access chain appears when a component starts from one object and repeatedly retrieves nested objects or attributes to keep traversing:

```typescript
const city = order.getCustomer().getProfile().getAddress().getCity();
```

This snippet shows that the call site needs to know `Order` contains `Customer`, `Customer` has `Profile`, `Profile` has `Address`, and `Address` has `City`. If this structure changes, the call site may have to change even though the business requirement—"get the shipping city"—remains identical.

A long chain is not automatically a bug. The problem lies in **knowledge of internal structure spreading beyond its ownership boundary**. When multiple modules navigate through the same object graph themselves, they all become coupled to how that group organizes its data.

### Example of Change Propagation

Suppose `Order` initially holds `Customer` directly, and `Customer` holds `Address`. Later the system changes so customers have multiple addresses and each order stores the specific shipping address finalized at purchase time:

```text
Before:
Order -> Customer -> Address -> City

After:
Order -> ShippingAddress -> City
Customer -> AddressBook -> Address
```

If many components write `order.customer.address.city`, every site must learn the new way of selecting an address. Conversely, if external callers simply request `order.shippingDestination()` or `order.createShipmentRequest()`, the structural change can be handled inside the order model.

## 2. Why Access Chains Hurt Maintainability

A navigation chain spanning multiple objects commonly creates one or more of the following issues:

| Issue | Symptom | Consequence |
|---|---|---|
| Structural leakage | Calling modules know nested objects and internal property names. | Changing data structures affects many callers. |
| Depending on details outside one's responsibility | A controller digs through customer profile to build a shipping label. | Business logic scatters away from the object owning the information. |
| Duplicated rules | Multiple places walk the same chain and select data themselves. | Different places may diverge in behavior when rules change. |
| Fragile tests | Tests must construct deeply nested objects or mock intermediate calls. | Tests focus on internal structure and break easily during refactoring. |
| Weak state control | Callers obtain an internal object and read or mutate it directly. | Encapsulation weakens, making it hard to tell who protects invariants. |

Access chains can also force callers to depend on decisions they do not care about. For example, a display page only needs the recipient name, yet it must know the name is stored at `customer.profile.contact.name`. The recipient name is data the invoice or order model can provide through a more meaningful operation.

## 3. Related Principles: Information Hiding and the Law of Demeter

### Information Hiding

Information Hiding requires a module to conceal change-prone decisions and structures inside itself. Outsiders interact through a public contract containing only what consumers truly need.

With access chains, what typically needs hiding includes:

- nested object structures;
- how a value is located within child objects;
- rules for selecting data or computing values from internal state;
- how an object coordinates with child objects to complete an operation.

Information hiding does not mean making every property private or banning every getter. A getter returning stable, meaningful data needed by API consumers can be completely appropriate. The key question is: **does the caller need to know internal structure in order to do its job?**

### Law of Demeter

The Law of Demeter is often expressed as a rule of thumb: an object should send messages only to objects it knows directly, such as:

- itself;
- its direct fields or collaborators;
- objects passed in as parameters;
- objects it creates within the scope of the operation.

It should not routinely reach through an intermediate object to control or explore a deeper object. Writing `order.customer.address.city` is a sign worth examining because `Order` is bypassed as a boundary that could provide suitable behavior.

This is a design heuristic, not a syntax rule about counting dots. A method chain on a builder or pipeline may be an intentional API. An immutable DTO may be read across nested fields when that structure is the published data contract itself. Evaluate structural leakage and change impact rather than simply counting dots.

## 4. Moving Requests Back to the Owning Object

A frequently effective improvement is replacing "fetch data across several objects and decide yourself" with "ask the owning object to perform a meaningful operation." This is often called *Tell, Don't Ask*: tell an object what to do rather than querying multiple pieces of its state and acting on them externally.

### Example 1: Calculating Membership Discount

Version that navigates and acts from outside:

```typescript
if (order.getCustomer().getMembership().getTier() === "GOLD") {
  order.setDiscount(order.getSubtotal() * 0.1);
}
```

This snippet forces the caller to know that a customer has a membership, membership has a tier, and the `GOLD` tier receives a specific discount rate. The discount rule also sits outside the object managing the order.

You can move the behavior into the domain model:

```typescript
class Order {
  constructor(
    private readonly customer: Customer,
    private readonly subtotal: Money,
    private discount: Money,
  ) {}

  applyEligibleMembershipDiscount(): void {
    const rate = this.customer.membershipDiscountRate();
    this.discount = this.subtotal.multiply(rate);
  }
}

class Customer {
  constructor(private readonly membership: Membership) {}

  membershipDiscountRate(): number {
    return this.membership.discountRate();
  }
}

class Membership {
  constructor(private readonly tier: string) {}

  discountRate(): number {
    return this.tier === "GOLD" ? 0.1 : 0;
  }
}
```

The caller simply invokes:

```typescript
order.applyEligibleMembershipDiscount();
```

`Order` collaborates with its direct collaborator `Customer`; `Customer` is responsible for understanding its membership. Callers do not need to know which class represents membership or what tiers exist. In a real system, the rule might live in a separate `DiscountPolicy` if shared or changed independently; the principle remains to keep the decision with the appropriate owner.

### Example 2: Creating a Shipment Request

Version navigating from a service:

```typescript
async function dispatch(order: Order, carrier: CarrierGateway) {
  const customer = order.customer;
  const address = customer.profile.shippingAddress;

  await carrier.createLabel({
    orderId: order.id,
    recipient: customer.profile.fullName,
    street: address.street,
    city: address.city,
    postalCode: address.postalCode,
    itemCount: order.items.length,
  });
}
```

The service must know how `Order` holds `Customer`, how `Customer` holds `Profile`, how the profile stores addresses, and how the order stores items. If the customer or shipping address model changes, this service may have to change.

We can let the order model provide an intentional shipment description:

```typescript
type ShipmentRequest = Readonly<{
  orderId: string;
  recipient: string;
  street: string;
  city: string;
  postalCode: string;
  itemCount: number;
}>;

class Customer {
  constructor(
    private readonly profile: CustomerProfile,
  ) {}

  shippingRecipient(): Readonly<{ name: string; address: ShippingAddress }> {
    return {
      name: this.profile.fullName(),
      address: this.profile.shippingAddressSnapshot(),
    };
  }
}

class Order {
  constructor(
    private readonly id: string,
    private readonly customer: Customer,
    private readonly items: readonly OrderItem[],
  ) {}

  createShipmentRequest(): ShipmentRequest {
    const recipient = this.customer.shippingRecipient();

    return {
      orderId: this.id,
      recipient: recipient.name,
      street: recipient.address.street,
      city: recipient.address.city,
      postalCode: recipient.address.postalCode,
      itemCount: this.items.length,
    };
  }
}

async function dispatch(order: Order, carrier: CarrierGateway) {
  await carrier.createLabel(order.createShipmentRequest());
}
```

The service simply asks `Order` to create a `ShipmentRequest`, then passes that request to the carrier gateway. `ShipmentRequest` is immutable data created intentionally for the communication boundary; it is not an internal object through which outsiders could mutate order state.

In the example, `Order` still coordinates with `Customer` and the `OrderItem` entries it directly owns. What matters is that the service does not need to know property paths inside those objects. If creating shipment requests grows complex or is shared across flows, a factory or domain service with a clear contract can be extracted and passed the required data.

## 5. Ways to Refactor Access Chains

There is no single replacement for every chain. Choose based on the kind of work the caller is performing.

| Situation | Typically Suitable Improvement | Example API Name |
|---|---|---|
| Caller needs to invoke behavior on a child object | Add a meaningful operation on the owning object or aggregate root. | `order.cancel()` |
| Caller needs a value computed across multiple objects | Provide an intent-named query returning a value or value object. | `invoice.customerDisplayName()` |
| Caller needs data for another boundary | Create an immutable DTO/command/query result with a clearly published structure. | `order.createShipmentRequest()` |
| Multiple places repeat the same rule | Move the rule into a clearly responsible domain object, policy, or domain service. | `discountPolicy.calculateFor(order)` |
| Caller must coordinate multiple independent collaborators | Keep orchestration in an application service, calling only directly injected collaborators. | `checkoutService.checkout(command)` |
| A child object needs to be independently replaceable | Publish a small interface/port and let adapters implement it. | `PaymentGateway.authorize()` |

### 5.1. Add Intent-Revealing Methods

Instead of exposing the entire data path, provide a method that answers the consumer's actual question:

```typescript
// Structural access
const canShip = order.customer.address.isDeliverable();

// Intent-revealing query
const canShip = order.hasDeliverableDestination();
```

The new method hides how the shipping address is determined. If the rule changes to check service regions or address status, the change stays inside `Order` or the collaborator `Order` uses.

### 5.2. Return Purpose-Built Value Objects or DTOs

Sometimes the caller truly needs a set of data. When so, return a result type designed for that need:

```typescript
type CustomerSummary = Readonly<{
  displayName: string;
  contactEmail: string;
}>;

class Customer {
  summary(): CustomerSummary {
    return {
      displayName: this.profile.displayName(),
      contactEmail: this.contact.email(),
    };
  }
}
```

The returned object should be small in scope, immutable if possible, and free of references that could mutate internal state. Name it after its intended use—such as `CustomerSummary`—instead of returning the entire entity or an internal object with an unclear contract.

### 5.3. Keep Orchestration in Application Services When Appropriate

Do not force all behavior into entities. An application service can coordinate multiple independent collaborators:

```typescript
class CheckoutApplicationService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly payments: PaymentGateway,
    private readonly receipts: ReceiptSender,
  ) {}

  async checkout(command: CheckoutCommand): Promise<void> {
    const order = await this.orders.get(command.orderId);
    const payment = await this.payments.authorize(order.paymentRequest());
    order.markPaid(payment.reference);
    await this.orders.save(order);
    await this.receipts.send(order.receiptDetails());
  }
}
```

The application service knows directly the collaborators it orchestrates via constructor injection. It does not need to traverse `order.customer.profile...` to hunt for data. Entities remain responsible for protecting rules and providing meaningful data/behavior for the use case.

## 6. Method Chaining Is Not Always a Bad Access Chain

Do not apply a rule of "any chain with multiple dots must be refactored." Distinguish navigation through internal objects from fluent APIs designed for chaining operations.

| Code Form | Assessment |
|---|---|
| `order.customer.profile.address.city` | Usually navigation through internal structure; check whether `Order` can provide the destination. |
| `query.where(...).orderBy(...).limit(20)` | Likely an intentional fluent API; each step configures the same query builder. |
| `items.filter(...).map(...).sort(...)` | Collection processing pipeline; does not necessarily leak internal object structure. |
| `builder.withHeader(...).withTimeout(...).build()` | Builder designed to chain configuration operations. |
| `response.data.customer.address.city` | May be acceptable if `response.data` is a published API DTO; consider versioning and data contract stability. |

Ask: are the steps navigating through internal collaborators? Must the caller know the ownership structure of another component? Could the chain break from an implementation change without any change in the caller's requirements? If the answers indicate structural leakage, redesign the boundary.

## 7. Safe Refactoring Process

When you spot a notable access chain, proceed step by step to preserve current behavior.

### Step 1: Identify the Caller's Intent

Read the full expression and surrounding statements to understand what the final result is used for. For instance, `order.customer.address.city` might be used for display, calculating shipping fees, or checking delivery zones. Those three purposes may call for three different contracts.

### Step 2: Identify Who Owns the Data and Rules

Find the object that owns the relevant state, invariants, and rules. If building a shipment description from order data, the `Order` aggregate may be the right place. If the rule is a policy shared across multiple aggregates, a policy or domain service may fit better.

### Step 3: Design a Small, Intent-Named Contract

Choose a method expressing the business action or question. Avoid creating a method that merely renames the old path while still returning the whole child object—such as `getCustomerAddressObject()` if callers still have to dig into that object.

### Step 4: Move Logic Inside the Right Boundary

Move selection, calculation, or manipulation rules to the object owning the information. If data must cross a boundary, create a clearly scoped value object or DTO. Keep implementation decisions on the provider side.

### Step 5: Update Callers

Replace the navigation chain with the new call. Search for other places repeating the same chain or rule to migrate them in a controlled way. Do not expand changes into unrelated APIs.

### Step 6: Test Behavior and Boundaries

Verify observable outcomes, edge cases, and object invariants. Add contract tests if the API is used by other modules or adapters. Tests should not depend on how many times internal getters were invoked if call counts are not part of public behavior.

### Step 7: Evaluate Hiding After Refactoring

Check whether callers still need to know child object structures, whether the new method has a clear name and proper responsibility, and whether internal structural changes still ripple outward. If you merely moved the chain from one helper into another helper that still exposes the same internal path, coupling has not dropped meaningfully.

## 8. Testing After Reducing Access Chains

The goal of testing is to verify behavior and contracts, not lock down internal structures.

| Test Type | What to Verify | Example |
|---|---|---|
| Domain object unit test | The object enforces rules based on its state. | `Order.applyEligibleMembershipDiscount()` applies the correct discount rate. |
| Application service unit test | The use case orchestrates collaborators properly and handles outcomes/errors. | Upon payment success, the order is marked paid. |
| Contract test | Public result types or operations preserve promised semantics. | `ShipmentRequest` always includes a valid recipient and address per the contract. |
| Integration test | Adapters or persistence mappings work properly with infrastructure. | The repository accurately reconstructs orders and finalized shipping addresses. |

Example behavior test for an order:

```typescript
it("creates a shipment request from the order's saved destination", () => {
  const customer = Customer.withShippingAddress({
    name: "Lan Nguyen",
    street: "12 Example Street",
    city: "Da Nang",
    postalCode: "550000",
  });
  const order = Order.withCustomerAndItems("ORD-100", customer, [itemA, itemB]);

  expect(order.createShipmentRequest()).toEqual({
    orderId: "ORD-100",
    recipient: "Lan Nguyen",
    street: "12 Example Street",
    city: "Da Nang",
    postalCode: "550000",
    itemCount: 2,
  });
});
```

The test verifies the data published for the shipping use case. It does not need to assert which getters `Order` called on `Customer` or `CustomerProfile` or in what order. Internal organization can change as long as the output and contract remain accurate.

## 9. Counterproductive Refactoring Patterns

- **Simply wrapping the chain in a caller-side helper:** `getCity(order)` may still know the entire `Order → Customer → Address` structure. If the helper lives in an external module, the dependency is merely hidden inside a function.
- **Adding getters for every child object:** turning `a.b.c.d` into `a.getB().getC().getD()` does not reduce the knowledge callers need.
- **Creating a pass-through facade:** a facade that forwards nested getters and returns raw internal objects may still leak structure while adding an unnecessary layer.
- **Pushing all logic into one giant entity:** an object can bloat if given responsibilities that do not belong to it. Choose aggregates, policies, or domain services based on ownership and cohesion.
- **Banning every getter or property access:** this can make APIs awkward and force creation of pointless methods. Getters for stable, meaningful values still have a place.
- **Returning mutable internal objects:** callers can alter internal state without passing through protection rules. Prefer immutable value objects or copied DTOs.
- **Confusing method chaining with internal navigation:** builders and pipelines can be intentional fluent APIs; do not break them just to reduce dots.
- **Mocking the entire object graph:** tests needing nested mocks just to traverse a chain usually indicate the caller's contract depends too heavily on structure.

## 10. Self-Assessment Checklist

- [ ] Have I identified the true business purpose of the access chain?
- [ ] Does the caller currently know another component's internal object structure?
- [ ] Have I identified the right object owning the data, invariants, and rules?
- [ ] Can reading multiple pieces of state be replaced by an intent-named action or query?
- [ ] If data must be returned, is the result a small, clear, stable value object/DTO?
- [ ] Does the application service orchestrate only the direct collaborators it actually needs?
- [ ] Have I distinguished navigation chains from builders, pipelines, and public DTOs?
- [ ] Do tests focus on behavior and contracts instead of internal getter structure?
- [ ] Would a change in child object structure still force external modules to edit?

Reducing access chains across multiple objects strengthens encapsulation and information hiding. Find places where callers know too much about structure, identify the business intent, move behavior to the proper owner, and publish only a small, suitable contract. The desired outcome is components collaborating through clear behavior so internal implementation changes ripple outward less often.
