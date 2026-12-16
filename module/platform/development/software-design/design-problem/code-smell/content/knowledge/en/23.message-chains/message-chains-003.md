# Distinguishing Fluent API Operation Chains from Chains That Expose Internal Relationships

These two code snippets both contain multiple dots, yet they are not necessarily suffering from the same issue:

```ts
// Case A: the API user expresses steps to construct a request.
const request = new ShipmentRequestBuilder()
  .forOrder("ORD-01")
  .toZone("remote")
  .withPriority("express")
  .build();

// Case B: the caller must know the traversal path through internal objects.
const zone = order.delivery.shippingPlan.destination.zone;
```

Case A can be a reasonable **fluent API**: each operation is part of a request-building contract, named after intent, and the caller does not need to know how the builder stores data. Case B can be the **Message Chains** code smell: the caller must know that `Order` contains `delivery`, inside `delivery` is `shippingPlan`, inside that is `destination`, and only then can `zone` be retrieved. If the internal structure changes, multiple callers may have to change together.

However, **you cannot conclude anything merely by counting dots**. A `filter().map().reduce()` chain can be clear in intent; a `getA().getB().getC()` chain can be an appropriate boundary representation when converting a DTO; and a poorly designed fluent builder can also hide shared state or dangerous call-order dependencies.

In the **Message Chains** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, the lesson **“Distinguishing Fluent API Operation Chains from Chains That Expose Internal Relationships”** aims at identifying responsibility and maintainability risks, similar to code smells such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery*. Rather than applying mechanical rules, learners verify context, contracts, tests, and reasons to change to pick the right refactoring.

**Learning objectives:** identify harmful Message Chains; distinguish traversal across internal relationships from intentional fluent APIs or pipelines; understand the limits of the *Law of Demeter*; use **Hide Delegate / Move Function / Encapsulate Collection** when appropriate; avoid creating *Middle Man*; and protect behavior with before/after tests.

## 1. What Problem Is Message Chains Really?

**Message Chains** typically appear when one object calls another, receives a next object, and keeps asking deeper across multiple layers. The chain may use methods:

```ts
const city = order.getCustomer()
  .getProfile()
  .getAddress()
  .getCity();
```

Or property reads:

```ts
const city = order.customer.profile.address.city;
```

The two forms differ syntactically yet raise the same question: **is the caller depending on the internal relationship structure of an object with which it should communicate through a narrower contract?**

If a caller belongs to a shipping-fee calculation use case yet must know how `Order` organizes `delivery`, `shippingPlan`, and `destination`, changing how data is stored can ripple into edits across quoting services, reports, notifications, and tests.

### Three Categories of Potential Cost

| Risk | Mechanism | Observable symptom |
| --- | --- | --- |
| **Structural coupling** | Caller knows multiple internal relationships. | Changing one nested field forces multiple modules to edit together. |
| **Leaked business knowledge** | Caller derives a concept itself from deeply nested fields. | Different places compute `zone`, validity, or fees inconsistently. |
| **Null/undefined propagation** | Any link might not exist and callers must defend at every level. | `?.`, `??`, and nested conditionals scattered across code. |

Not every cost occurs in every long chain. With a **public DTO having a fixed schema**, callers are permitted to read that structure. With a **domain model whose internal structure should be encapsulated**, digging deep is more suspicious.

## 2. A Fluent API Is Not Equivalent to an Internal Relationship Chain

A *fluent interface* is an API design style allowing operations to be chained using intent-expressing names. Methods may return `this`, a new builder, or a next stage with a clear contract; the user is **performing a sequence of operations permitted by the API**, not necessarily walking child objects.

```ts
const query = new QueryBuilder()
  .from("orders")
  .whereStatus("paid")
  .limit(20)
  .build();
```

This example is an **illustrative API**, not tied to a specific SQL library. Steps `from`, `whereStatus`, and `limit` express a query. The caller does not need to know whether QueryBuilder uses an AST, strings, or internal objects.

| Criterion | Intentional Fluent API | Structure-Exposing Chain |
| --- | --- | --- |
| **Purpose of each dot** | Adds configuration/operation per contract. | Traverses a relationship to reach a deeper object. |
| **What does the caller know?** | Valid business or query operations. | Internal object layers and intermediate field names. |
| **Returned object** | May be the same builder or a stage with a designed API. | Usually a collaborator/data object belonging to the internal model. |
| **If internal structure changes** | Callers usually remain unchanged if public API is stable. | Callers may have to change the whole path. |
| **If a step is added** | May be a meaningful new API capability. | May be an extra traversal layer and a new dependency. |
| **Distinct risks** | Call order, builder state, option combinations, and reusability. | Coupling, nulls, misidentified owner, and *Shotgun Surgery*. |

**Core point:** the difference lies in the **published contract and responsibility** of each operation, not line wrapping or dot count.

### A Chain Can Also Be a Data Pipeline

```ts
const paidTotalVnd = orders
  .filter(order => order.status === "paid")
  .map(order => order.totalVnd)
  .reduce((sum, amountVnd) => sum + amountVnd, 0);
```

This is a **transformation pipeline over a data collection**. `filter` and `map` produce result sets; `reduce` aggregates them. It does not require reading deep internal relationships of an entity at every step. A pipeline can still suffer from *Long Method*, allocate many intermediate arrays, or contain callbacks with side effects, yet it is not automatically *Message Chains* merely for having consecutive method calls.

## 3. Why Counting Dots Is Not Enough

Compare:

```ts
// Many dots, yet potentially a clear API.
const command = builder
  .forOrder("ORD-01")
  .toZone("city")
  .build();

// Few dots, yet already exposing part of internal structure.
const region = order.shipping.destination;

// Optional chaining only makes reading safer against nullish values.
const postal = order.customer?.profile?.address?.postalCode;
```

A chain like `order.shipping.destination` can already cause coupling if `shipping` is not part of the public contract. Conversely, a long chain of DSL methods can be very stable and readable.

**Optional chaining `?.` does not cure Message Chains.** It only stops access when a link is `null` or `undefined` and returns `undefined` instead of throwing a property-access error in that situation. The caller **still knows the entire path**; changing `profile.address` to `contact.shippingAddress` still forces the caller to update.

Arbitrary fallbacks are especially dangerous:

```ts
// Suspicious example: missing info is interpreted as city zone.
const zone = order.delivery?.shippingPlan?.destination?.zone ?? "city";
```

If a missing address is a **data error**, defaulting to `"city"` can miscalculate fees, misroute orders, or hide bugs. If business rules genuinely allow a fallback, **clearly define who owns that rule and test it**, rather than picking a value just to avoid `undefined`.

## 4. Real-World Case: Multiple Callers Must Know the Path to Delivery Zone

Assume a system has confirmed the following contract:

1. An order has a **shipping address locked at order creation time**.
2. Delivery zones currently include `"city"` and `"remote"`.
3. For standard shipping fees, orders with a post-discount amount of **500,000 VND** or more are free.
4. Below the threshold, `city` fee is **25,000 VND**, and `remote` fee is **45,000 VND**.
5. Monetary inputs and zones are already validated at the boundary; the lesson focuses on access structure rather than building a full address/pricing system.

### 4.1. Structure Before Refactoring

```ts
type DeliveryZone = "city" | "remote";

type LegacyOrder = Readonly<{
  id: string;
  delivery: Readonly<{
    shippingPlan: Readonly<{
      destination: Readonly<{
        zone: DeliveryZone;
        postalCode: string;
      }>;
    }>;
  }>;
}>;

function standardShippingFeeVnd(
  zone: DeliveryZone,
  amountAfterDiscountVnd: number
): number {
  if (amountAfterDiscountVnd >= 500_000) return 0;
  return zone === "city" ? 25_000 : 45_000;
}

export function quoteShippingFeeBefore(
  order: LegacyOrder,
  amountAfterDiscountVnd: number
): number {
  const zone = order.delivery.shippingPlan.destination.zone;
  return standardShippingFeeVnd(zone, amountAfterDiscountVnd);
}
```

Here, the **fee calculation** belongs to the shipping policy module and already resides in `standardShippingFeeVnd`. The smell is not the formula, but that `quoteShippingFeeBefore` must know **three intermediate relationships** just to obtain one business fact: **the zone of the destination locked on the Order**.

Suppose reporting code also exists:

```ts
function shippingZoneForReport(order: LegacyOrder): string {
  return order.delivery.shippingPlan.destination.zone;
}
```

If Order changes its organization from `delivery.shippingPlan.destination` to `fulfillment.destination`, both quoting and reporting must be edited. If ten more such callers appear, this is a **Shotgun Surgery symptom caused by coupling to internal structure**, not necessarily because the fee rule was duplicated.

### 4.2. Ownership Questions Before Hiding the Chain

Seeing `.delivery.shippingPlan.destination.zone` does not mean moving it blindly to `Customer` or `ShippingAddress`:

- Does **Order** own the **locked shipping address**, or merely reference a Customer preference?
- Is `zone` a stable fact of the order or a classification specific to **one carrier**?
- Does the caller want a **business concept** (delivery zone), or merely a field to serialize JSON?
- Is the internal path a committed public API for external consumers or an implementation detail?
- Are there `pickup` orders without a destination, or policies with more zones?

In this case, **Order owns the locked destination**, and `zone` is a standard fact of the Order's destination. Therefore, there is good basis to create a narrow Order API so callers get the **meaning** without knowing the path.

## 5. Refactoring: Right-Sized Hide Delegate

### 5.1. Have Order Publish a Stable Business Concept

```ts
type DeliveryZone = "city" | "remote";

type Destination = Readonly<{
  zone: DeliveryZone;
  postalCode: string;
}>;

export class Order {
  constructor(
    readonly id: string,
    private readonly fulfillment: Readonly<{
      shippingPlan: Readonly<{
        destination: Destination;
      }>;
    }>
  ) {}

  deliveryZone(): DeliveryZone {
    return this.fulfillment.shippingPlan.destination.zone;
  }
}

function standardShippingFeeVnd(
  zone: DeliveryZone,
  amountAfterDiscountVnd: number
): number {
  if (amountAfterDiscountVnd >= 500_000) return 0;
  return zone === "city" ? 25_000 : 45_000;
}

export function quoteShippingFeeVnd(
  order: Order,
  amountAfterDiscountVnd: number
): number {
  return standardShippingFeeVnd(
    order.deliveryZone(),
    amountAfterDiscountVnd
  );
}
```

This is a **replacement model version** for `LegacyOrder` in Section 4, not code running simultaneously in the same file. Internally, the path still has three levels, yet **only the single place owning that structure** reads them. Callers do not need to know where Order stores the data internally.

Importantly, `Order.deliveryZone()` only **returns a fact about the order**. Free-shipping thresholds and zone fee rules **remain in the shipping policy**, rather than pushing everything into Order. Moving all fees, campaigns, customer tiers, and carrier rate tables into Order can create *Large Class* or reverse *Feature Envy*.

### 5.2. Evidence of Reduced Coupling

Suppose storage later changes to:

```ts
class Order {
  constructor(
    readonly id: string,
    private readonly shippingDestination: Readonly<{
      zone: DeliveryZone;
      postalCode: string;
    }>
  ) {}

  deliveryZone(): DeliveryZone {
    return this.shippingDestination.zone;
  }
}
```

This section only illustrates **how Order can be re-implemented** after a change; replace the same-named class in Section 5.1 rather than adding a second class to the same module. Code calling `order.deliveryZone()` can remain intact. That is the verifiable benefit of **Hide Delegate**: reducing how many callers must know relationship paths.

If `Order` merely forwards dozens of meaningless getters like `getCustomerProfileAddressPostalCode()`, the solution can create a new *Middle Man*. **Hide structure at valuable business boundaries**, rather than generating one method per leaf field.

## 6. Before/After Tests: Protecting Behavior and Reducing Structural Coupling

### 6.1. Characterization Tests for Fee Calculation

```ts
import { expect, it } from "vitest";
import { Order, quoteShippingFeeVnd } from "./shipping";

const cityOrder = new Order("ORD-01", {
  shippingPlan: {
    destination: { zone: "city", postalCode: "700000" },
  },
});

const remoteOrder = new Order("ORD-02", {
  shippingPlan: {
    destination: { zone: "remote", postalCode: "900000" },
  },
});

it("keeps city fee below threshold", () => {
  expect(quoteShippingFeeVnd(cityOrder, 499_999)).toBe(25_000);
});

it("keeps remote fee below threshold", () => {
  expect(quoteShippingFeeVnd(remoteOrder, 499_999)).toBe(45_000);
});

it("grants free shipping at and above threshold", () => {
  expect(quoteShippingFeeVnd(cityOrder, 500_000)).toBe(0);
  expect(quoteShippingFeeVnd(remoteOrder, 500_001)).toBe(0);
});

it("Order exposes delivery zone per contract", () => {
  expect(cityOrder.deliveryZone()).toBe("city");
  expect(remoteOrder.deliveryZone()).toBe("remote");
});
```

Tests assume `Order` and `quoteShippingFeeVnd` are exported from `shipping.ts`. TypeScript snippets are standalone examples; place type definitions and exports in real modules when using them. Postal values here are hypothetical data, with **no geographic inference from postalCode**.

### 6.2. Which Tests Will Be Fragile After Structural Changes?

If unit tests for `quoteShippingFeeVnd` **deeply construct all Order details in every case**, changing Order's structure can still force many fixtures to update. We can create a **test factory with clear ownership**:

```ts
function orderInZone(zone: DeliveryZone, id = "ORD-TEST"): Order {
  return new Order(id, {
    shippingPlan: {
      destination: { zone, postalCode: "TEST-POSTAL" },
    },
  });
}

it("threshold is evaluated based on Order's zone", () => {
  expect(quoteShippingFeeVnd(orderInZone("city"), 100_000))
    .toBe(25_000);
  expect(quoteShippingFeeVnd(orderInZone("remote"), 100_000))
    .toBe(45_000);
});
```

Thus, business tests do not need to repeat nested structures in every case. If you want to completely isolate the policy, test the pure function `standardShippingFeeVnd(zone, amount)` directly in the pricing module; only a small set of integration/domain tests need to verify Order supplies the right zone.

**Do not mock every entity or getter just to have fewer dots.** That can couple tests tightly to interactions rather than behavior. Prefer clear fixtures and verifying contracts that truly matter.

### 6.3. Compatibility Risks When Changing Models

`LegacyOrder` is a structural record; the new `Order` is a class with a constructor and method. Changing from a record to a class in a real application **can affect serialization, ORMs, public APIs, and data creation sites**. Do not claim it is an unconditionally compatible refactoring.

If the codebase follows a data-oriented style or must preserve DTOs, an alternative is a **function in the domain module**:

```ts
function deliveryZoneOfOrder(order: LegacyOrder): DeliveryZone {
  return order.delivery.shippingPlan.destination.zone;
}

function quoteLegacyOrder(
  order: LegacyOrder,
  amountVnd: number
): number {
  return standardShippingFeeVnd(
    deliveryZoneOfOrder(order),
    amountVnd
  );
}
```

The `deliveryZoneOfOrder` function centralizes the access path in one place **while still accepting the old record**. Using a function or a method is a decision about boundaries, style, and public contracts; the goal is **fewer places knowing relationship details**, not forcing classes everywhere.

## 7. Why Not Move Every Deep-Chain Snippet into Order?

A problem that easily arises after learning the *Law of Demeter* is creating a flood of pass-through methods:

```ts
// Design risking Middle Man if it only forwards mechanically.
order.customerName();
order.customerEmail();
order.customerPhone();
order.customerAddressCity();
order.customerAddressStreet();
order.customerAddressPostalCode();
```

If `Order` does not own and should not protect this information, routing every getter through Order makes the class know too much about Customer, Contact, Address, and each consumer's needs. Check **which object actually owns the constraint**:

| Question caller needs to solve | Potentially appropriate location | Why? |
| --- | --- | --- |
| Delivery zone **locked on the order** | `Order.deliveryZone()` or Order domain function | Order owns the destination snapshot in the hypothetical case. |
| **Customer's current** contact address | `CustomerContact` / contact module | Not an immutable attribute of an order. |
| Fees by zone, customer tier, and promotions | `ShippingFeePolicy` / pricing function | Cross-object policy; do not place all of it on Order. |
| JSON formatting per carrier's API | Carrier adapter | Depends on external schema, not domain core. |
| Building a reporting read-model from multiple entities | Projection/mapper | Aggregating across sources is that boundary's purpose. |
| Orchestrating order creation, stock reservation, and events | Application service | Owns use-case ordering and side effects. |

A *Message Chain* inside an application service can signal a need to **Extract Function** or **Move Function** to centralize knowledge. Yet if a function is an adapter converting a published schema, reading deep DTO fields can be its **legitimate duty**.

## 8. Complete Fluent Builder: An Operation Chain with a Clear Contract

Consider an API for creating shipment requests. Users call chained methods to declare **order**, **zone**, and **priority**.

```ts
type DeliveryZone = "city" | "remote";
type Priority = "normal" | "express";

type ShipmentRequest = Readonly<{
  orderId: string;
  zone: DeliveryZone;
  priority: Priority;
}>;

export class ShipmentRequestBuilder {
  private orderId: string | undefined;
  private zone: DeliveryZone | undefined;
  private priority: Priority = "normal";

  forOrder(rawId: string): this {
    const id = rawId.trim();
    if (id.length === 0) {
      throw new Error("Order ID is required");
    }
    this.orderId = id;
    return this;
  }

  toZone(zone: DeliveryZone): this {
    this.zone = zone;
    return this;
  }

  withPriority(priority: Priority): this {
    this.priority = priority;
    return this;
  }

  build(): ShipmentRequest {
    const { orderId, zone, priority } = this;
    if (orderId === undefined || zone === undefined) {
      throw new Error("Order and zone must be provided");
    }
    return { orderId, zone, priority };
  }
}
```

This snippet is **fluent** because:

1. `forOrder`, `toZone`, and `withPriority` are **public operations designed for callers**.
2. Each method returns `this`, allowing a configuration chain to be expressed.
3. Callers do not need to know how internal fields `orderId`, `zone`, or `priority` are stored.
4. `build` creates a **new request value**, validating required fields before returning the result.

### 8.1. Testing the Builder as an API, Not Just Dot Count

```ts
import { expect, it } from "vitest";
import { ShipmentRequestBuilder } from "./shipment-request";

it("creates request via valid fluent chain", () => {
  const request = new ShipmentRequestBuilder()
    .forOrder(" ORD-01 ")
    .toZone("remote")
    .withPriority("express")
    .build();

  expect(request).toEqual({
    orderId: "ORD-01",
    zone: "remote",
    priority: "express",
  });
});

it("uses default priority when unspecified", () => {
  expect(new ShipmentRequestBuilder()
    .forOrder("ORD-02")
    .toZone("city")
    .build()
  ).toEqual({
    orderId: "ORD-02",
    zone: "city",
    priority: "normal",
  });
});

it("does not build request missing order or zone", () => {
  expect(() => new ShipmentRequestBuilder().build())
    .toThrow("Order and zone must be provided");
  expect(() => new ShipmentRequestBuilder()
    .forOrder("ORD-03")
    .build()
  ).toThrow("Order and zone must be provided");
});

it("rejects blank order ID", () => {
  expect(() => new ShipmentRequestBuilder().forOrder("  "))
    .toThrow("Order ID is required");
});
```

Tests assume the class is exported from `shipment-request.ts`. They verify the builder's **required-state contract** without needing to know whether the builder uses private fields, a Map, or an internal object.

### 8.2. A Builder with a Clean Chain Can Still Have Lifecycle Bugs

The example above uses a **mutable builder**. If the same instance is reused across multiple requests, previous options can persist:

```ts
const reused = new ShipmentRequestBuilder();

const first = reused
  .forOrder("ORD-A")
  .toZone("remote")
  .withPriority("express")
  .build();

const second = reused
  .forOrder("ORD-B")
  .toZone("city")
  .build();

console.log(first.priority);  // "express"
console.log(second.priority); // "express", does not reset to "normal"
```

This is not *Message Chains* exposing internal relationships, but a **mutable state and reuse risk**. In the example, the safe usage contract is **creating a new builder per request**, or designing a reset API / immutable builder with a clear lifecycle if reuse is genuinely required.

For builders with async methods or shared across requests, interleaved calls must also be considered. **Fluent does not imply thread-safe, immutable, or order-independent.**

### 8.3. A Good Fluent API Still Requires Weighing Cost

Not every object needs a builder. If there are only two required fields:

```ts
function createShipmentRequest(
  orderId: string,
  zone: DeliveryZone
): ShipmentRequest {
  if (orderId.trim().length === 0) {
    throw new Error("Order ID is required");
  }
  return {
    orderId: orderId.trim(),
    zone,
    priority: "normal",
  };
}
```

A function or object literal can be clearer and easier to test. Choose a builder when **it makes the operation contract easier to use**, not merely to chain multiple methods on one line.

## 9. Optional Chaining, Nullable Graphs, and Data Semantics

Suppose a response from another system has an optional structure:

```ts
type ExternalOrderDto = Readonly<{
  delivery?: Readonly<{
    shippingPlan?: Readonly<{
      destination?: Readonly<{
        zone?: "city" | "remote";
      }>;
    }>;
  }>;
}>;

function zoneFromDto(
  dto: ExternalOrderDto
): "city" | "remote" {
  const zone = dto.delivery?.shippingPlan?.destination?.zone;
  if (zone === undefined) {
    throw new Error("Missing delivery zone");
  }
  return zone;
}
```

Inside an **adapter/boundary** responsible for understanding an external schema, reading a nested DTO is reasonable: the code is **translating data**, not arbitrarily poking into a domain object's internals.

What matters is **containing schema knowledge at the boundary**. After producing a validated fact/domain model, pricing and workflow modules should use a contract like `zoneFromDto(dto)` or `order.deliveryZone()`, rather than everyone copying `dto.delivery?.shippingPlan?.destination?.zone`.

### 9.1. Optional Chaining Does Not Validate Runtime Data

`?.` only guards property access on nullish values. If JSON sends `zone: "moon"`, a TypeScript type annotation **does not make the runtime value valid**. The boundary must perform domain validation:

```ts
function parseDeliveryZone(value: unknown): "city" | "remote" {
  if (value === "city" || value === "remote") {
    return value;
  }
  throw new Error("Unsupported delivery zone");
}
```

When replacing `zone?: "city" | "remote"` with `unknown` for untrusted data, this parser can validate values before passing them into the domain. The `zoneFromDto` example above assumes the DTO was already decoded under a valid schema; it does not replace real input validation.

### 9.2. Do Not Hide Errors with Unapproved Defaults

```ts
// Looks safe against undefined, yet can skew policy.
const zone = dto.delivery?.shippingPlan?.destination?.zone ?? "city";
```

If the business did not define missing zone as `city`, such a fallback **turns a data error into a fake valid quote**. Distinguish:

- **Genuinely optional:** lacking a zone is a valid state, and callers have a dedicated branch.
- **Missing required data:** must return an error or request completion.
- **Approved default:** there is a policy choosing the default, with a clear name, tests, and owner.

This is a question of **semantics and contracts**, not a trick for writing shorter code.

## 10. Law of Demeter: A Dependency Guideline, Not a Method-Counting Rule

The *Law of Demeter* is often phrased as an object communicating with close collaborators rather than walking into “a friend of a friend.” The goal is **limiting knowledge of internal networks** that callers must hold.

Example:

```ts
// Caller must know the object chain.
const email = order.customer.profile.contact.email;

// A clearer boundary if the task is sending a receipt to the confirmed contact.
const recipient = order.receiptRecipient();
```

The second solution is only reasonable **if Order actually owns the receipt recipient info** under its contract. If the current email lives in an external Customer service, putting `receiptRecipient` on Order might force Order to know user APIs or hold data it does not own. In that case, an **application service/policy** coordinating contact retrieval may be more accurate.

### Important Exceptions and Distinctions

| Case | Recommended reading |
| --- | --- |
| Fluent API returning same builder or valid stage | Do not judge by method count; check contract, lifecycle, side effects. |
| Pipeline `filter().map().reduce()` | Evaluate clarity, multiple reads, and callback mutations; do not auto-label Message Chains. |
| Adapter reading JSON/DTO/ORM per schema | Nested access may be the **primary job** at the boundary. |
| Domain object repeatedly dissected by multiple services | Stronger sign of exposed structure; consider intent-based APIs. |
| Policy needing facts from multiple entities | Place policy at the rule's true owner, rather than forcing everything into one entity. |
| Pass-through method merely renaming a getter | Weigh **Middle Man** risk and actual abstraction stability. |

Thus, the *Law of Demeter* is a **coupling heuristic**, not a requirement that “each line may have only one dot.”

## 11. When Refactoring Message Chains Can Introduce New Smells

You should not inspect refactored code and conclude it is better merely because the chain is shorter.

### 11.1. Middle Man

```ts
// Before:
order.customer.profile.contact.email;

// After:
order.email();
```

If Order does not own email and `email()` merely forwards layer by layer, the risk does not vanish: **coupling may shift into Order**, turning Order into a forwarding hub for everywhere else. Hiding structure is valuable **when the method expresses important, stable intent**, not when adding a new getter for every field.

### 11.2. Reverse Feature Envy

If `Order.shippingFeeVnd()` needs to read Customer tier, Campaign, Carrier zone, and prices across multiple other objects, pushing all fee calculation into Order so callers call one method can make **Order overly interested in other objects' data**. A policy reading explicitly supplied facts is usually more sensible.

### 11.3. Long Parameter List and Primitive Obsession

Hiding a chain behind one method:

```text
order.quoteShipping(
  customerTier,
  campaignCode,
  zone,
  provider,
  taxMode,
  currency,
  ...
);
```

This is a **call sketch**, where `...` stands for additional parameters, not runnable TypeScript. Even though callers no longer use a property chain, the new API may bundle too many decisions not owned by Order. Design **single-responsibility inputs/policies** rather than dumping all data into one method.

### 11.4. Duplicate Code and Shotgun Surgery

If every caller writes `order.customer.profile.contact.email` and handles missing data itself, model changes cause widespread edits. Yet **do not extract a meaningless generic utility function just to shorten a chain**:

```ts
type LegacyOrderLike = Readonly<{
  customer: Readonly<{
    profile: Readonly<{
      contact: Readonly<{ email: string }>;
    }>;
  }>;
}>;

function getDeepEmail(order: LegacyOrderLike): string {
  return order.customer.profile.contact.email;
}
```

`LegacyOrderLike` is a type illustrating a deep structure. The function itself still belongs in the module owning the relationship or in an adapter with clear responsibility. Placing it in `GlobalUtils` imported by many layers may obscure coupling rather than remove it.

### 11.5. Unintended Contract Changes

If previously `order.customer?.profile?.contact?.email` returned `undefined` when no contact existed, while the new `order.receiptRecipient()` throws an error or returns a default email, that is a **behavior change**, not merely Hide Delegate. Explicitly specify and test nullability, errors, and defaults instead of treating the two expressions as equivalent.

## 12. Choosing the Right Refactoring Technique for the Role

| Observation | Candidate option | Conditions to verify |
| --- | --- | --- |
| Multiple callers walk deep into the same internal structure for one business fact | **Hide Delegate** via intent-named API | Owner object/module truly owns the fact; overall coupling drops. |
| Calculation relies primarily on one object's data/invariants | **Move Function/Method** to owner or domain module | Does not pull infrastructure or external policies into owner. |
| Chains access a vendor DTO in multiple places | **Adapter/Mapper**, parse data at boundary | Preserves external contract, validates runtime, returns clear internal data. |
| Multiple callers must understand a child collection | **Encapsulate Collection / domain query method** | Does not return a mutable collection callers can still mutate freely. |
| A policy reads multiple objects | **Domain service/policy** accepting facts | Shares one reason to change and has tests across real variants. |
| Fluent builder is hard to use due to required states | **Step builder / validation / constructor** as appropriate | No invalid states, no unnecessary complexity. |
| Fluent builder gets reused and leaks options | **Per-use builder** or immutable builder if needed | Test reuse/concurrency and `build` semantics. |
| An object becomes a bag of forwarding getters | **Remove Middle Man** or redesign boundary | Keep methods carrying real semantics; avoid mechanical pass-throughs. |

**Not every chain needs fixing.** If a pure pipeline or DSL already has a sound contract, leave it alone. If an adapter is required to understand a vendor schema, altering it could erase a needed boundary.

## 13. Verifying with Change History and Metrics

Static analysis tools can help locate deep chains, yet struggle to distinguish business intent.

| Signal | Investigation value | Limitation |
| --- | --- | --- |
| Consecutive access levels | Highlights where callers know many intermediate objects. | No threshold like “4 dots is a smell.” |
| Callers repeating the same access path | Suggests scattered structural knowledge. | Public DTOs may legitimately use the same schema in many places. |
| Files changed when the model changes | Evidence of coupling and *Shotgun Surgery* risk. | Major business changes may legitimately touch many files. |
| `?.`, `??` chains with differing fallbacks | May indicate inconsistent missing-data semantics. | Some genuinely optional fields need caller handling. |
| Getter-forwarding-only methods | Risk of *Middle Man*. | A stable facade serving external contracts still has value. |
| Bug history from changed object relationships | Demonstrates real cost of leaked structure. | Zero bug reports does not mean zero coupling. |
| Tests depending on building nested fixtures | Sign that tests know too much internals. | Domain/integration tests sometimes need real models. |
| Path traced while debugging a request | Does the fluent API express intent or hide too much state? | Must inspect the use case, not just line length. |

A practical measurement is **changing the internal structure in one place and seeing how many callers are affected**. If `Order.deliveryZone()` stays unchanged and only code inside Order updates, the boundary has proved its worth. Yet if achieving that required adding 20 pass-through methods, re-evaluate the overall design.

## 14. Decision Workflow

```mermaid
flowchart TD
    A["Encounter multi-call / multi-property chain"] --> B["Identify what the chain is doing"]
    B --> C{"Operating under public fluent/DSL contract?"}
    C -- "Yes" --> D["Check order, builder state, errors, tests"]
    C -- "No" --> E{"Converting data at boundary?"}
    E -- "Yes" --> F["Keep traversal in adapter and validate schema"]
    E -- "No" --> G["Inspect data source, owner, and reason to change"]
    G --> H{"Caller knows unnecessary internal structure?"}
    H -- "No" --> I["Keep; do not refactor for dot count"]
    H -- "Yes" --> J["Pick intent-based API, Move Function, or Policy"]
    J --> K["Assess Middle Man / Feature Envy risk"]
    D --> L["Test and verify behavior"]
    F --> L
    I --> L
    K --> L
    L --> M["Review diff, verify contract, and stop when sufficient"]
```

### Steps to Apply During Review

1. **Record the chain and usage intent.** Does the caller need “delivery zone,” “Customer's current address,” or “configuring a request”?
2. **Classify:** relationship traversal, fluent API/DSL, collection pipeline, DTO adapter, or combining multiple domain objects.
3. **Identify owner and boundary.** Who is responsible for keeping the fact valid, who changes the schema, and who must understand internals?
4. **Read callers and history.** Is the same path duplicated? How many places had to change during past structural edits?
5. **Assess nullability and errors.** Does the chain have valid fallbacks or is it hiding missing data?
6. **Write characterization tests.** Outputs, boundary conditions, errors, side effects, call sites, and public APIs.
7. **Pick a small change.** Centralize one fact in a domain module, add one narrow method, or contain traversal in an adapter.
8. **Check for new smells.** Did it make an entity aware of policies/infrastructure? Did it create a Middle Man or a stateful builder?
9. **Run typecheck/tests and read the diff.** For DTOs/serialization/public exports, add risk-appropriate contract tests.
10. **Stop once helpful boundaries are clear.** Do not tear apart a clean pipeline/DSL simply because it is long.

## 15. Practice Exercise: Orders, Vouchers, and Request-Building APIs

A system has both a **data-reading chain** and a **request-building chain**:

```ts
type VoucherStatus = "active" | "expired";

type Voucher = Readonly<{
  code: string;
  status: VoucherStatus;
}>;

type OrderDto = Readonly<{
  id: string;
  marketing: Readonly<{
    promotion: Readonly<{
      voucher: Voucher | null;
    }>;
  }>;
}>;

function voucherCode(order: OrderDto): string | null {
  return order.marketing.promotion.voucher?.code ?? null;
}

const request = new ShipmentRequestBuilder()
  .forOrder("ORD-EXERCISE")
  .toZone("city")
  .withPriority("normal")
  .build();
```

Product assumptions:

- `OrderDto` is an **external schema** sent by the marketing system; when voucher is `null`, there is no voucher code.
- Expired vouchers must not be counted as valid; callers need to know the status.
- The logistics system only needs `orderId`, `zone`, and `priority` to construct `ShipmentRequest`.
- In this exercise, deciding whether a voucher applies **belongs to the promotion application policy**, not the shipping API.

### Questions

1. Between the two chains, which is a **fluent API**? Which traverses deep DTO relationships?
2. Is reading `order.marketing.promotion.voucher` always Feature Envy or Message Chains needing fixes? What boundary would change the conclusion?
3. If five other services also read `order.marketing.promotion.voucher?.code`, and marketing changes the schema to `benefits.voucher`, what technique should be chosen?
4. Should `order.voucherCode()` be added to **every** Order object just to make it shorter? When does it have meaning, and when does it become Middle Man?
5. Why does `voucherCode` in the snippet return a code **without proving the voucher is valid**?
6. Write a valid parse/fact function returning `string | null` when a voucher is active, and tests for active, expired, and null.
7. If the builder is shared between two shipping dispatches, what must be checked when the first sets `express` and the second omits priority?
8. If a learner changes `?? null` to `?? "WELCOME"` just to avoid null, is that a behavior-preserving refactoring?

### Solution Guide

**Questions 1–2:** The chain `new ShipmentRequestBuilder().forOrder(...).toZone(...).withPriority(...).build()` is a fluent API expressing contract steps. `order.marketing.promotion.voucher` is DTO traversal. If located in a **marketing adapter** translating external schemas, that traversal can fit its role; if scattered across domain services, coupling to the marketing schema should be reduced.

**Question 3:** Place the conversion in **an adapter/module owning marketing data**, returning a validated internal fact. When the external schema changes, update the adapter and contract tests; consumers of the fact do not need to know every DTO layer.

**Question 4:** If Order is a **domain object owning applied vouchers** and `appliedVoucherCode()` has stable semantics, that method has value. If Order merely forwards the marketing service's object tree, adding getters for every field is a form of Middle Man; a dedicated adapter or policy may be more accurate.

**Questions 5–6:** The old `voucherCode` only checks voucher existence, not `status`. A clearer intent-driven function:

```ts
function activeVoucherCode(order: OrderDto): string | null {
  const voucher = order.marketing.promotion.voucher;
  return voucher !== null && voucher.status === "active"
    ? voucher.code
    : null;
}
```

This separates **the active-voucher fact** from DTO structure in one place. It assumes `status` was already validated against the schema; real validity may also depend on time, merchant, usage limits, and other policies.

```ts
import { expect, it } from "vitest";
import { activeVoucherCode } from "./marketing-adapter";

function dtoWithVoucher(voucher: Voucher | null): OrderDto {
  return {
    id: "ORD-TEST",
    marketing: { promotion: { voucher } },
  };
}

it("returns code for active voucher", () => {
  expect(activeVoucherCode(dtoWithVoucher({
    code: "SAVE10", status: "active",
  }))).toBe("SAVE10");
});

it("does not treat expired voucher as active", () => {
  expect(activeVoucherCode(dtoWithVoucher({
    code: "OLD10", status: "expired",
  }))).toBeNull();
});

it("null voucher returns null", () => {
  expect(activeVoucherCode(dtoWithVoucher(null))).toBeNull();
});
```

Example tests assume types and functions are exported from the adapter module in a real project. **Do not read unvalidated JSON, attach the `OrderDto` type, and assume runtime data is guaranteed valid.**

**Question 7:** The builder in the example is **mutable**. If reused, `priority` may remain `express` on the second dispatch. Create a new builder per request, or design a reset/immutable builder per contract and test its lifecycle. This is a state bug, **not proof that every fluent chain is Message Chains**.

**Question 8:** Replacing `null` with `"WELCOME"` is a **rule change**: an order with no voucher gets assigned a new code. It requires separate requirements and acceptance tests, not bundling into a refactoring aimed at reducing relationship chains.

## 16. Checklist: Valid Operation Chain or Exposed Structure?

1. **Is the chain building operations or navigating relationships?** Can business intent be read from the method names?
2. **Is this a fluent API/DSL with a public contract?** Are steps documented and order-tested?
3. **Is it a collection-transformation pipeline?** Are there side effects, multiple reads, or large intermediates to inspect?
4. **Does the caller know intermediate objects it should not know?** Does this force edits in many places when the model changes?
5. **Is the source object a domain model or an external DTO/schema?** Is traversal inside an adapter or has it spread into business logic?
6. **Which fact does the caller truly need?** Can an **intent-based** API be exposed instead of a getter per level?
7. **Is the owner of the fact or invariant clear?** Did a multi-object policy accidentally get pulled into one entity?
8. **Does Hide Delegate create Middle Man?** One responsible method or dozens of forwarding getters?
9. **Is optional chaining hiding missing data?** Are defaults approved, or just avoiding errors?
10. **Is runtime validation placed at the right boundary?** TypeScript types do not check external JSON automatically.
11. **Are public contracts protected?** Does moving from DTO to class impact serialization, ORM, or APIs?
12. **Is the fluent builder state-safe?** Are reset, reuse, concurrency, and `build` validation handled?
13. **Do tests cover boundaries and errors?** Price results, missing data, default options, and operation order?
14. **Did refactoring reduce places knowing structure or merely shift coupling?** Is there evidence from callers and actual diffs?
15. **Did it introduce other smells?** Reverse Feature Envy, Middle Man, Large Class, Long Parameter List, or premature generalization?
16. **Do you know when to stop?** Do not alter a clear fluent API/pipeline solely to reduce dot count.

**Conclusion:** A **fluent API** operation chain expresses how to use an intentional contract; a suspicious **Message Chain** forces callers to understand an internal relationship network to achieve a goal they should not own. Evaluate **intent, owner, boundary, reasons to change, and observable behavior** instead of counting dots. Use Hide Delegate or domain/adapter functions to centralize knowledge when coupling genuinely drops; keep policies in the right place and avoid creating Middle Man; and inspect builder lifecycles as well as optional-chaining semantics. A good refactoring does not merely shorten chains—it makes **internal changes propagate outward less** while contracts stay protected by tests.
