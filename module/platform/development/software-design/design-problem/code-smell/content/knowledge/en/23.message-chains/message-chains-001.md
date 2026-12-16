# Identifying Deep Object Access Chains (Message Chains)

A snippet like `order.getDelivery().getRecipient().getAddress().getServiceArea().getCode()` forces the reader to trace through multiple objects before understanding what the current code wants to do. If multiple services follow that same path to decide shipping fees, dispatch routing groups, or processing permissions, **the internal object structure has leaked to the callers**. When the team responsible for addresses changes the model, many distant places may need edits even though the actual business rules did not change. That is a common symptom of **Message Chains**.

However, **the length of a dot chain does not by itself prove a code smell**. A mapper reading nested JSON, a template rendering read-only data, or a fluent API chain can be completely normal. What needs to be verified is **the degree of dependency on intermediate structures**, **who owns the behavior**, **reasons to change**, and **actual maintenance cost**.

In the **Message Chains** chapter of the Code Smell module, this lesson helps detect risks to responsibility and maintainability in the spirit of the module: not only looking at syntax, but also cross-checking context, tests, change history, and selecting an appropriate refactoring technique. Message Chains can appear alongside Feature Envy, Duplicate Code, Large Class, or Shotgun Surgery; mechanically fixing it by adding getters to every class can merely move the code smell from one place to another.

After this lesson, you will be able to:

- Identify **multi-level call chains** and deeply nested property chains, and distinguish them from valid read-only access chains.
- Explain why code that knows too much about the **path** to a piece of data can be brittle under structural changes.
- Identify **who owns the data, who owns the rule, and who is responsible for orchestration**, rather than merely counting dots.
- Compare **Hide Delegate**, business-meaningful query APIs, **Move Method**, **Extract Class/Function**, and read models/DTOs.
- Write characterization tests to preserve outputs, boundary data, and exceptions when reducing coupling.

## 1. What Are Message Chains and Where Do They Appear?

A call chain can traverse multiple objects:

```ts
// Illustration of the chain's shape; types and methods are assumed.
const zone = order
  .getDelivery()
  .getRecipient()
  .getAddress()
  .getServiceArea()
  .getCode();
```

A similar chain can appear through properties:

```ts
// In a nested data model:
const zone = order.delivery.recipient.address.location.serviceArea.code;
```

**Commonality:** the caller knows the intermediate steps `delivery → recipient → address → location → serviceArea` just to retrieve a single final result. If `recipient.address.location` changes to `delivery.destination`, every caller that directly follows the old path may have to change.

In refactoring terminology, Message Chains often suggests **Hide Delegate** or **Move Method** if the caller also computes logic based on the retrieved data. However, we must distinguish:

| Observation | Why investigate? | Cannot conclude yet |
| --- | --- | --- |
| Multiple calls `getA().getB().getC()` | Caller may know too many intermediate structures | That every chain is wrong |
| Multiple services repeat the same path to `zone.code` | Structural changes may cause widespread edits | That every place belongs in the same class |
| Caller reads multiple fields and computes fees/conditions itself | May expose rules belonging to another object (**Feature Envy**) | That the read object must always compute the fee |
| Mapper reads deeply nested JSON | Mapper is converting an external schema | That all nested JSON reads need getter wrappers |
| ORM traverses multi-level relations | May cause coupling and extra queries depending on loading mode | That any dot triggers a DB query |
| Fluent API `query.where(...).orderBy(...).limit(...)` | Methods may belong to the same intentional builder | That it is definitely a Message Chain needing refactoring |

**The reason a chain usually becomes a code smell is “knowing the path instead of knowing the intent.”** A service needs the *order's delivery zone* but is forced to understand that the zone currently resides inside the recipient's address within the order's delivery details.

## 2. Reading Context: Is Every Long Chain Bad?

### A chain coupled to internal structure

```ts
const fee = order.delivery.recipient.address.location.serviceArea.code
  === "remote" ? 45_000 : 15_000;
```

This illustrative snippet both **traverses multiple layers** and makes a fee decision. If the shipping policy owner lives in a dedicated component, ad-hoc fee calculation at the caller adds risk: the chain leaks structure and the fee rule becomes scattered.

### A chain that is simply a path reading a public schema

```ts
type ApiEnvelope = Readonly<{
  data: Readonly<{
    customer: Readonly<{
      profile: Readonly<{ displayName: string }>;
    }>;
  }>;
}>;

function mapDisplayName(payload: ApiEnvelope): string {
  return payload.data.customer.profile.displayName;
}
```

If the mapper's purpose is specifically to translate an API schema into application data, knowing the `data.customer.profile` structure is **the mapper's responsibility**. Schema versioning and runtime validation may be needed, but it is not necessary to create `ApiEnvelope.getCustomer().getProfile()` just to hide three levels of properties.

### A fluent API chain with explicit intent

```ts
// Illustration of a hypothetical query builder library's syntax:
const query = builder
  .where("status", "paid")
  .orderBy("createdAt", "desc")
  .limit(20);
```

These methods may return the builder itself or a new value representing each step of **a query construction protocol**, rather than traversing different intermediate objects. Dot count is not equivalent to coupling to domain structure.

### Optional chaining can hide errors, not remove dependencies

```ts
const code = order?.delivery?.recipient?.address?.location
  ?.serviceArea?.code;
```

`?.` avoids some `null`/`undefined` access errors, but the caller still knows the exact **path** to the delivery zone. The result can be `undefined`, raising a new question: should the application reject it, ask to select an address, or apply a default policy? Adding `?? "remote"` is not automatically business-correct.

## 3. Example Contract: Shipping Fee Depends on the Zone Locked on the Order

Consider a simplified checkout application. When creating an order, the application stores a **snapshot of the selected shipping address**, not dynamically linked to a default address that could change later in the customer's profile. In that snapshot, the zone code sits fairly deep:

```text
Order
  └── delivery
       └── recipient
            └── address
                 └── location
                      └── serviceArea
                           └── code
```

Rules **for this example only**:

1. `orderId` is non-empty after trimming whitespace. `subtotalVnd` is a non-negative safe integer in VND.
2. Recipient name and street name must be non-empty after `trim()`.
3. The delivery zone is one of `"city"`, `"suburb"`, or `"remote"`.
4. Base fees: `city` 15,000 VND, `suburb` 25,000 VND, `remote` 45,000 VND.
5. For `city` and `suburb`, orders with `subtotalVnd >= 400_000` get free shipping; `remote` does **not** get free shipping in this model.
6. Estimated days: `city` 1 day, `suburb` 2 days, `remote` 5 days. These numbers are illustrative only and do not account for holidays or cutoff times.
7. Orders in the `remote` zone belong to the `"manual-review"` routing group; other zones belong to `"standard-route"`.
8. Invalid data must be detected explicitly; mutating input arrays/objects after creating the order must not silently alter the locked delivery details.

Fee and routing policies **are not necessarily owned by Order**. Order owns the delivery destination snapshot; the fee calculator owns the zone-based rules; the routing component owns the processing group. Distinguishing these owners is central to this lesson.

Shared types used in the TypeScript example:

```ts
type ZoneCode = "city" | "suburb" | "remote";
type RouteGroup = "standard-route" | "manual-review";

type DeliverySnapshot = Readonly<{
  recipient: Readonly<{
    displayName: string;
    address: Readonly<{
      street: string;
      location: Readonly<{
        serviceArea: Readonly<{ code: ZoneCode }>;
      }>;
    }>;
  }>;
}>;

type ShippingQuote = Readonly<{
  orderId: string;
  zoneCode: ZoneCode;
  feeVnd: number;
  estimatedDays: number;
}>;

function parseZoneCode(raw: unknown): ZoneCode {
  if (raw === "city" || raw === "suburb" || raw === "remote") {
    return raw;
  }
  throw new Error("UNSUPPORTED_ZONE");
}

function requireSubtotalVnd(subtotalVnd: number): void {
  if (!Number.isSafeInteger(subtotalVnd) || subtotalVnd < 0) {
    throw new Error("INVALID_SUBTOTAL");
  }
}

function normalizeOrderId(raw: string): string {
  const value = raw.trim();
  if (!value) throw new Error("EMPTY_ORDER_ID");
  return value;
}

function copyDelivery(input: DeliverySnapshot): DeliverySnapshot {
  const name = input.recipient.displayName.trim();
  const street = input.recipient.address.street.trim();
  if (!name) throw new Error("EMPTY_RECIPIENT");
  if (!street) throw new Error("EMPTY_STREET");

  const code = parseZoneCode(
    input.recipient.address.location.serviceArea.code
  );
  return {
    recipient: {
      displayName: name,
      address: {
        street,
        location: { serviceArea: { code } },
      },
    },
  };
}
```

`copyDelivery` intentionally contains a **deep access path at the data conversion boundary**. This is the place responsible for understanding the input shape and creating the snapshot: deep access can be reasonable here. The function assumes data has already passed shape checking at the API layer; TypeScript's `Readonly` does not automatically validate JSON at runtime. If `null` or a malformed structure arrives over the network, a parser checking every field is needed before calling this function.

We also create the business calculations so both before and after versions share the same policy, avoiding mixing structural changes with price changes:

```ts
function shippingFeeForZone(
  zone: ZoneCode,
  subtotalVnd: number
): number {
  requireSubtotalVnd(subtotalVnd);
  switch (zone) {
    case "city":
      return subtotalVnd >= 400_000 ? 0 : 15_000;
    case "suburb":
      return subtotalVnd >= 400_000 ? 0 : 25_000;
    case "remote":
      return 45_000;
  }
}

function estimatedDaysForZone(zone: ZoneCode): number {
  switch (zone) {
    case "city": return 1;
    case "suburb": return 2;
    case "remote": return 5;
  }
}

function routeGroupForZone(zone: ZoneCode): RouteGroup {
  return zone === "remote" ? "manual-review" : "standard-route";
}
```

These functions are **zone-based** policies; they do not need to know the `Order → recipient → address` tree. If per-tenant rate tables or carrier API calls are introduced later, the policy should be redesigned around the new responsibility rather than forcing every `Order` to know provider APIs.

## 4. Before Refactoring: Multiple Callers Know the Same Access Path

Suppose we create an `OrderBefore` holding the delivery snapshot. To protect internal data, the method returning the snapshot creates a **fresh copy**. Even so, its API still exposes the entire structure to callers:

```ts
class OrderBefore {
  readonly id: string;
  readonly subtotalVnd: number;
  private readonly delivery: DeliverySnapshot;

  constructor(
    rawId: string,
    subtotalVnd: number,
    inputDelivery: DeliverySnapshot
  ) {
    this.id = normalizeOrderId(rawId);
    requireSubtotalVnd(subtotalVnd);
    this.subtotalVnd = subtotalVnd;
    this.delivery = copyDelivery(inputDelivery);
  }

  getDeliverySnapshot(): DeliverySnapshot {
    return copyDelivery(this.delivery);
  }
}

function quoteShippingBefore(order: OrderBefore): ShippingQuote {
  const zone = order.getDeliverySnapshot()
    .recipient.address.location.serviceArea.code;

  return {
    orderId: order.id,
    zoneCode: zone,
    feeVnd: shippingFeeForZone(zone, order.subtotalVnd),
    estimatedDays: estimatedDaysForZone(zone),
  };
}

function routeGroupBefore(order: OrderBefore): RouteGroup {
  const zone = order.getDeliverySnapshot()
    .recipient.address.location.serviceArea.code;
  return routeGroupForZone(zone);
}
```

A call site:

```ts
const delivery: DeliverySnapshot = {
  recipient: {
    displayName: "An",
    address: {
      street: "12 Phố Mẫu",
      location: { serviceArea: { code: "suburb" } },
    },
  },
};

const orderBefore = new OrderBefore(" order-15 ", 150_000, delivery);
console.log(quoteShippingBefore(orderBefore));
// { orderId: "order-15", zoneCode: "suburb",
//   feeVnd: 25000, estimatedDays: 2 }
console.log(routeGroupBefore(orderBefore));
// "standard-route"
```

Here, both **shipping quoting** and **routing** know the path to the zone code. Two services have two distinct responsibilities, yet both depend on **how Order stores delivery information**. If `serviceArea` moves to a different level without changing business rules, services that only need `ZoneCode` still have to be modified.

We used `copyDelivery` and avoided returning the internal object directly to prevent reference mutation. That protects **mutability**, but it does **not** solve coupling: a caller still must know `recipient.address.location.serviceArea.code`. These are two separate concerns.

### Which points are symptoms, and which are not yet errors?

- The long path in `copyDelivery` is **mapping at the data boundary**, which is allowed to know the input structure.
- The long path in `quoteShippingBefore` is a **Message Chains candidate**, because this function only needs the fee-calculation zone.
- The long path in `routeGroupBefore` is also a candidate, because the routing function likewise only needs the zone.
- Both functions are returning **correct results** in the example. The code smell is identified due to **change and dependency risk**, not because an existing bug has occurred.

If the real system only has a single caller and this schema is stable public data, the benefit of refactoring may be very small. Conversely, if change history shows that altering an address level forces edits across dozens of services, that is strong evidence the current boundary is causing **Shotgun Surgery**.

## 5. Analyzing by Responsibility Instead of Counting Dots

The **Law of Demeter** (Principle of Least Knowledge) is often interpreted pragmatically: a component should interact through **the contracts of objects it has a direct reason to collaborate with**, rather than needing to understand multiple intermediate layers to reach a piece of data. This is a principle guiding coupling, **not a rule that “each line may contain only one dot.”**

For the example above, we can answer:

| Question | Assessment under the example contract |
| --- | --- |
| Who owns the selected shipping address snapshot? | `Order` |
| Who understands the `recipient.address.location.serviceArea` structure? | `Order` and an appropriate mapper/delivery object |
| Who knows shipping fees by `ZoneCode`? | `shippingFeeForZone` or shipping policy |
| Who knows estimated days by zone? | Delivery estimation policy |
| Who knows the processing group for remote-zone orders? | Dispatch routing policy |
| Does checkout need to know how many address levels exist? | No; it only needs a stable zone concept |

We must also consider **reasons to change**:

1. Changing the **address storage structure** while keeping the zone code unchanged: ideally only the adapter/Order changes, not fee and routing rules.
2. Changing the **remote zone fee** from 45,000 to another price: edit the fee policy, not the address tree.
3. Changing the **approval workflow for remote orders**: edit the routing policy, without forcing `Order` to learn how staff are assigned.
4. Adding **the address locked at order creation** instead of reading the customer's current default address: snapshot ownership and lock timing are domain concerns, not a cosmetic getter change.

If refactoring turns `order.getCustomer().getProfile().getDeliveryAddress().getZoneCode()` into `order.getZoneCode()`, the caller learns less about structure, **but** the name `getZoneCode` may still lack semantic precision: which address's zone, tax zone or delivery zone, and as of what point in time? A meaningful API like `shippingZoneCode()` states the **business intent** clearly.

### Do not move the entire fee policy into Order just because the chain is long

The following approach can cause problems:

```ts
// Illustration of an approach needing careful thought, NOT a default solution:
// order.shippingFeeForCurrentCourier(tenant, weather, providerApi);
```

If real fees depend on provider, weather, tenant, or an independent rate table, `Order` does not own all of that data. It only needs to provide the **locked shipping destination** per its contract; the fee policy or quoting service handles the rest. Moving all I/O, configuration, and policies into Order can turn Message Chains into a Large Class or reverse Feature Envy.

## 6. After Refactoring: Hide Delegate with a Meaningful API

In this lesson, the smallest solution is to add a **purpose-driven** query on `OrderAfter`: `shippingZoneCode()`. It hides the internal path; the policies continue to own fees and routing.

```ts
class OrderAfter {
  readonly id: string;
  readonly subtotalVnd: number;
  private readonly delivery: DeliverySnapshot;

  constructor(
    rawId: string,
    subtotalVnd: number,
    inputDelivery: DeliverySnapshot
  ) {
    this.id = normalizeOrderId(rawId);
    requireSubtotalVnd(subtotalVnd);
    this.subtotalVnd = subtotalVnd;
    this.delivery = copyDelivery(inputDelivery);
  }

  // Stable contract: the order's locked delivery zone.
  shippingZoneCode(): ZoneCode {
    return this.delivery.recipient.address
      .location.serviceArea.code;
  }

  // Snapshot can still be kept for read models or legitimate consumers.
  getDeliverySnapshot(): DeliverySnapshot {
    return copyDelivery(this.delivery);
  }
}

function quoteShippingAfter(order: OrderAfter): ShippingQuote {
  const zone = order.shippingZoneCode();
  return {
    orderId: order.id,
    zoneCode: zone,
    feeVnd: shippingFeeForZone(zone, order.subtotalVnd),
    estimatedDays: estimatedDaysForZone(zone),
  };
}

function routeGroupAfter(order: OrderAfter): RouteGroup {
  return routeGroupForZone(order.shippingZoneCode());
}
```

Quick check:

```ts
const orderAfter = new OrderAfter(" order-15 ", 150_000, delivery);
console.log(quoteShippingAfter(orderAfter));
// { orderId: "order-15", zoneCode: "suburb",
//   feeVnd: 25000, estimatedDays: 2 }
console.log(routeGroupAfter(orderAfter)); // "standard-route"
```

Now, if the storage structure for the zone code changes from `delivery.recipient.address.location.serviceArea.code` to another destination object, **both callers depend only on `shippingZoneCode()`** and need no changes due to that internal change. The returned value has clear meaning without forcing callers to know the path.

```mermaid
flowchart LR
  subgraph Before["Before: two callers know the nested tree"]
    Q1["quoteShippingBefore"] --> A1["getDeliverySnapshot"]
    R1["routeGroupBefore"] --> A1
    A1 --> B1["recipient.address.location.serviceArea.code"]
  end
  subgraph After["After: callers depend on intent"]
    Q2["quoteShippingAfter"] --> API["OrderAfter.shippingZoneCode()"]
    R2["routeGroupAfter"] --> API
    API --> B2["internal delivery details"]
  end
```

### Why is this Hide Delegate and not a new hierarchy?

`OrderAfter` **delegates finding the zone** to data it owns and returns a stable `ZoneCode` type. There is no need to create `AbstractZoneProvider`, `CityZoneProvider`, and subclasses just to return an enum, nor to build a `DeliveryManager` class that merely forwards calls.

On the other hand, you should not add dozens of methods to `Order` such as `recipientName()`, `streetName()`, `locationCode()`, `serviceAreaCode()` just to eliminate every dot everywhere. When multiple callers need to read a group of related data, a **clearly named value object or projection** like `ShippingDestination` can be better than a forest of delegation methods. Choose **the contract suited to the use case**, rather than replacing every dot with a getter.

### What is preserved and what must be verified

| Aspect | Before | After | Expected outcome |
| --- | --- | --- | --- |
| Selected address | Snapshot at Order creation | Snapshot at Order creation | Unchanged |
| Fee and delivery time | Policy by `ZoneCode` | Same policy by `ZoneCode` | Unchanged |
| Routing group | Same `routeGroupForZone` | Same `routeGroupForZone` | Unchanged |
| Zone lookup path in callers | Multi-level chain | `order.shippingZoneCode()` | Reduced coupling |
| Order's internal structure | Details exposed to callers | Hidden behind meaningful API | Easier to change |
| Consumers needing full address | Snapshot API available | Snapshot API still available | Preserved compatibility when needed |

**Do not confuse refactoring with changing business rules:** if `OrderBefore` previously took the zone from the customer profile **at checkout time**, while `OrderAfter` took the snapshot **at order creation time**, results could differ after the customer updates their address. That is a change in contract and data-lock timing, not merely Hide Delegate. In the example, both versions consistently use the snapshot captured at initialization.

## 7. When to Choose Hide Delegate, Move Method, or Projection?

Message Chains arise from multiple sources. No single refactoring technique fits every chain:

| Situation | Option to consider | Why |
| --- | --- | --- |
| Multiple callers only need a **stable concept** from the nearest object | **Hide Delegate**, e.g., `shippingZoneCode()` | Hides internal path without changing policy |
| Caller reads multiple fields of another object and **decides that object's own rules** | **Move Method** if owner matches | Moves invariants/behavior to where the data lives |
| Multiple fields together describe a concept with its own lifecycle | **Extract Class** or value object | Provides a meaningful API / unit of change |
| Caller is a mapper for an external schema/API | **Keep access inside mapper** and build internal DTO/domain model | Mapper is allowed to know external schema; isolates dependency |
| UI needs to read a group of fields for display | **Read model/DTO/projection** | Prevents domain entities from depending on individual screen needs |
| Behavior needs data and policies from multiple aggregates | **Domain policy/service** | Avoids forcing an entity to own rules it does not control |
| Chain is genuinely a fluent query builder | **Can keep as-is** | Not necessarily navigating multiple objects |
| Chain appears only once on a stable schema | **Assess cost before editing** | A new abstraction may cost more than the existing coupling |

### 7.1. Hide Delegate must still express intent

`order.shippingZoneCode()` explains **the value** the caller needs: the locked delivery zone. A method named `getDeepCode()` or `getAddressAreaCodeThroughRecipient()` still reflects **structural** thinking and obscures intent. Naming APIs in business language reduces caller reliance on details.

If `Order` has multiple kinds of zones—such as tax zone, warehouse zone, and delivery zone—calling it simply `zoneCode()` can be misleading. The contract must be precise enough to prevent misuse in a monetary calculation.

### 7.2. Consider a value object instead of dozens of getters

If use cases commonly need zone, postal code, delivery method, and captured timestamp together, a meaningful result object is better than one forwarding method per field:

```ts
type ShippingDestination = Readonly<{
  zoneCode: ZoneCode;
  postalCode: string | null;
  capturedAtMs: number;
}>;

// Possible API in a richer model:
// order.shippingDestination(): ShippingDestination
```

The model above is a **design option when real requirements exist**, not an added specification for `OrderAfter`. When using it, you must determine whether postal code can be missing, who supplies `capturedAtMs`, and where the locked state is stored; do not invent extra dummy fields just to make an example look complex.

A value object is also not a license for every service to drill deeply into further nested properties. It should have a **stable contract aligned with consumer needs**, while cross-field validation belongs to the data owner.

### 7.3. Move Method only when the caller is doing the internal rules' job

Consider a caller iterating over `order.getLineSnapshots()` to check discounts and compute the total amount itself. If Order owns line-item discount invariants, that is a Move Method candidate: replace with `order.amountToChargeVnd()`. However, if the caller is combining data across **multiple orders** to compute monthly sales statistics, a single Order does not own that entire aggregation.

In the shipping example, zone-based fees may be owned by an independent `ShippingPolicy`, because policies change per carrier or contract. Moving `shippingFeeForZone` into `Order` simply because the zone code currently lives in Order could worsen boundaries. **Reducing call count is not a higher priority than rule ownership.**

### 7.4. Extract Function is right only when behavior is shared

A helper like the following can serve as a short-term transition step:

```ts
function deliveryZoneFromSnapshot(
  delivery: DeliverySnapshot
): ZoneCode {
  return delivery.recipient.address.location.serviceArea.code;
}
```

It reduces the number of places needing updates for the **access path**, yet still forces callers to hold and pass a `DeliverySnapshot` with a nested shape. If multiple callers operate directly on `Order` and only need the zone, `order.shippingZoneCode()` states responsibility more clearly. Conversely, for a mapper that already receives a DTO and only wants to reuse the read inside the mapping module, this helper may suffice without adding a method to Order.

### 7.5. Splitting a deep chain into multiple variables does not remove coupling

```ts
// Only changes appearance, does not reduce knowledge of structure:
const delivery = order.getDeliverySnapshot();
const recipient = delivery.recipient;
const address = recipient.address;
const area = address.location.serviceArea;
const code = area.code;
```

The code may be easier to step through in a debugger, yet it still depends on the exact same path. Distinguish **refactoring for readability** from **refactoring to reduce coupling**. Sometimes extracting variables is enough inside a mapper; sometimes it must be replaced by a meaningful API.

## 8. Characterization Tests: Preserving Behavior While Reducing Access Depth

We need to ensure that replacing `order.getDeliverySnapshot().recipient.address.location.serviceArea.code` with `order.shippingZoneCode()` **does not alter** the zone code, fee, estimated days, or routing group. A Vitest example using a shared contract for before/after:

```ts
import { describe, expect, it } from "vitest";

type DeliveryScenario = Readonly<{
  quote(): ShippingQuote;
  routeGroup(): RouteGroup;
  snapshot(): DeliverySnapshot;
}>;

type DeliveryVariant = Readonly<{
  name: string;
  build(
    id: string,
    subtotalVnd: number,
    delivery: DeliverySnapshot
  ): DeliveryScenario;
}>;

const variants: DeliveryVariant[] = [
  {
    name: "before: caller accesses deep chain",
    build(id, subtotal, delivery) {
      const order = new OrderBefore(id, subtotal, delivery);
      return {
        quote: () => quoteShippingBefore(order),
        routeGroup: () => routeGroupBefore(order),
        snapshot: () => order.getDeliverySnapshot(),
      };
    },
  },
  {
    name: "after: caller requests shipping zone",
    build(id, subtotal, delivery) {
      const order = new OrderAfter(id, subtotal, delivery);
      return {
        quote: () => quoteShippingAfter(order),
        routeGroup: () => routeGroupAfter(order),
        snapshot: () => order.getDeliverySnapshot(),
      };
    },
  },
];

function sampleDelivery(zoneCode: ZoneCode): DeliverySnapshot {
  return {
    recipient: {
      displayName: " An ",
      address: {
        street: " 12 Phố Mẫu ",
        location: { serviceArea: { code: zoneCode } },
      },
    },
  };
}

const cases: Array<{
  zoneCode: ZoneCode;
  subtotalVnd: number;
  feeVnd: number;
  estimatedDays: number;
  routeGroup: RouteGroup;
}> = [
  {
    zoneCode: "city",
    subtotalVnd: 399_999,
    feeVnd: 15_000,
    estimatedDays: 1,
    routeGroup: "standard-route",
  },
  {
    zoneCode: "city",
    subtotalVnd: 400_000,
    feeVnd: 0,
    estimatedDays: 1,
    routeGroup: "standard-route",
  },
  {
    zoneCode: "suburb",
    subtotalVnd: 399_999,
    feeVnd: 25_000,
    estimatedDays: 2,
    routeGroup: "standard-route",
  },
  {
    zoneCode: "suburb",
    subtotalVnd: 400_000,
    feeVnd: 0,
    estimatedDays: 2,
    routeGroup: "standard-route",
  },
  {
    zoneCode: "remote",
    subtotalVnd: 900_000,
    feeVnd: 45_000,
    estimatedDays: 5,
    routeGroup: "manual-review",
  },
];

for (const variant of variants) {
  describe(variant.name, () => {
    for (const expected of cases) {
      it(
        expected.zoneCode + " / " + expected.subtotalVnd,
        () => {
          const scenario = variant.build(
            " order-15 ",
            expected.subtotalVnd,
            sampleDelivery(expected.zoneCode)
          );

          expect(scenario.quote()).toEqual({
            orderId: "order-15",
            zoneCode: expected.zoneCode,
            feeVnd: expected.feeVnd,
            estimatedDays: expected.estimatedDays,
          });
          expect(scenario.routeGroup()).toBe(expected.routeGroup);
        }
      );
    }

    it("rejects negative, fractional, or non-finite subtotal", () => {
      for (const subtotal of [-1, 1.5, NaN, Infinity]) {
        expect(() =>
          variant.build("order-15", subtotal, sampleDelivery("city"))
        ).toThrow("INVALID_SUBTOTAL");
      }
    });

    it("rejects unsupported zone", () => {
      const unexpected = "island" as ZoneCode;
      expect(() =>
        variant.build("order-15", 100_000, sampleDelivery(unexpected))
      ).toThrow("UNSUPPORTED_ZONE");
    });

    it("rejects empty order id, recipient, or street", () => {
      expect(() =>
        variant.build("   ", 100_000, sampleDelivery("city"))
      ).toThrow("EMPTY_ORDER_ID");

      const noRecipient: DeliverySnapshot = {
        recipient: {
          displayName: " ",
          address: sampleDelivery("city").recipient.address,
        },
      };
      expect(() =>
        variant.build("order-15", 100_000, noRecipient)
      ).toThrow("EMPTY_RECIPIENT");

      const noStreet: DeliverySnapshot = {
        recipient: {
          displayName: "An",
          address: {
            street: " ",
            location: { serviceArea: { code: "city" } },
          },
        },
      };
      expect(() =>
        variant.build("order-15", 100_000, noStreet)
      ).toThrow("EMPTY_STREET");
    });

    it("normalizes address and returns a copy", () => {
      const scenario = variant.build(
        "order-15", 100_000, sampleDelivery("city")
      );
      expect(scenario.snapshot().recipient.displayName).toBe("An");
      expect(scenario.snapshot().recipient.address.street).toBe("12 Phố Mẫu");

      const external = scenario.snapshot();
      (
        external.recipient.address.location.serviceArea as
          { code: ZoneCode }
      ).code = "remote";
      expect(scenario.quote().zoneCode).toBe("city");
      expect(scenario.routeGroup()).toBe("standard-route");
    });
  });
}
```

The tests protect values **independently according to the specification** (not merely checking that “before and after match”). Because both versions could share a policy bug, explicitly expecting `city` at 400,000 to be free while `remote` still costs 45,000 makes the test meaningful.

### Verifying source data mutation after order creation

Since both constructors use `copyDelivery`, mutating the source object after initialization must not alter the locked zone code:

```ts
it("mutating source address after order creation does not alter locked zone", () => {
  const source = sampleDelivery("city");
  const order = new OrderAfter("order-15", 100_000, source);

  (
    source.recipient.address.location.serviceArea as { code: ZoneCode }
  ).code = "remote";

  expect(order.shippingZoneCode()).toBe("city");
  expect(quoteShippingAfter(order).feeVnd).toBe(15_000);
});
```

This test also asserts the **snapshot at order creation** condition present in the example contract. If the real product wants the latest address at delivery time, that is a **different temporal rule** requiring dedicated design rather than being silently changed in the same Message Chains refactoring.

### Limitations of the illustrative test suite

These tests only verify pure functions and constructors matching the TypeScript shape. They do not test external JSON, ORM lazy loading, concurrent requests updating the order, or carriers. In real application, integration tests are needed for snapshot persistence/restoration, permissions, versioning, address structure changes, and consumers of `getDeliverySnapshot()`. There is no need to invent I/O mock tests in this lesson where no I/O contract is defined.

## 9. Risks Easily Masked by Deep Access

### 9.1. Optional chaining handles missing values, not coupling

Consider this code:

```ts
// Example NOT to apply if a missing address must be a business error:
function unsafeRemoteFee(order: any): number {
  const zone = order?.delivery?.recipient?.address?.location
    ?.serviceArea?.code;
  return zone === "remote" ? 45_000 : 0;
}
```

When a field is missing, `zone` evaluates to `undefined`, the `remote` branch is skipped, and the fee becomes **0 VND**. The feature seems “crash-free,” yet the business rule was altered: **a missing address does not mean free shipping**.

If the system allows draft orders without an address yet, represent that with an explicit contract:

```ts
type Fulfillment =
  | Readonly<{ kind: "pickup"; storeId: string }>
  | Readonly<{
      kind: "delivery";
      destination: DeliverySnapshot;
    }>;

function zoneForDelivery(
  fulfillment: Fulfillment
): ZoneCode {
  if (fulfillment.kind !== "delivery") {
    throw new Error("DELIVERY_NOT_SELECTED");
  }
  return parseZoneCode(
    fulfillment.destination.recipient.address
      .location.serviceArea.code
  );
}
```

Here, `Fulfillment` is a **discriminated union** distinguishing store pickup orders from delivery orders. Deep access sits inside a conversion function with clear responsibility; callers do not have to guess which field might be absent. If both order kinds are needed in a real system, separate fee rules must be added for pickup rather than trying to read `ZoneCode` from non-delivery orders.

### 9.2. ORM chains can hide multiple queries

```ts
// Conceptual illustration; data loading behavior depends on the ORM.
const code = order.customer.profile.address.region.code;
```

If the `customer`, `profile`, `address`, or `region` relations are loaded via **lazy loading**, accessing getters can trigger extra I/O. Inside a loop over many orders, each order can trigger multiple extra queries—the **N+1 query** problem. However, this is **not an inevitable consequence of dots**: with eager loading, projections, or objects already fully in memory, the chain may issue no extra queries at all.

What you should do is inspect the **ORM mechanism, executed SQL, query count, and response time** before drawing conclusions. A projection fetching `shippingZoneCode` in a single query may fit a list screen, but that does not mean all domain code must be shaped after database tables. Avoid turning `order.shippingZoneCode()` into a getter that silently performs network/DB calls when callers assume it is a pure query.

### 9.3. Temporal dependencies can be hidden inside a chain

If `order.customer.profile.defaultAddress` is the **current** address, whereas the business rule needs the address **selected when locking the order**, the same chain can return a type-valid value at the **wrong point in time**. When a customer edits their address after placing an order, historical shipping fees should not change automatically by default.

Therefore, do not only ask “how many objects are traversed?”—also ask:

- Is this address a **snapshot** or a link to a live object?
- When is the delivery zone decided: at order creation, checkout, or handoff to the carrier?
- Which actor has permission to change the value after the order is locked?
- Is the data stored with an appropriate revision/version or timestamp?

Changing the actual delivery address after order creation is **a new business use case** (which may require recalculating fees and requesting confirmation), not simply fixing a setter or shortening Message Chains.

### 9.4. Nullability can reflect real business state

A `draft` order that has not selected shipping yet may lack a `DeliverySnapshot`. If `order.shippingZoneCode()` throws `DELIVERY_NOT_SELECTED` before locking the destination, that may be the appropriate design. Conversely, an order creation screen that must display “address not selected” as a **normal** state should use a result type permitting an unready state rather than treating every `null` as an error.

Do not just add `?.` to dodge exceptions without defining valid states and what `undefined` means. Message Chains are solved through **semantically accurate contracts**, not null-safe syntax.

## 10. Data Boundaries: Domain Objects, DTOs, Mappers, and APIs

Not every layer of an application needs to hide the same level of detail.

### Domain objects should avoid leaking structure into business logic

`OrderAfter.shippingZoneCode()` is a clear contract: the zone of **the shipping address selected for the order**. The fee policy does not need to understand the `recipient` object or the location of the `serviceArea` field. When changing how the delivery snapshot is organized, only the owner/mapping part needs to adapt.

### API DTOs may intentionally expose a nested shape

A JSON response or screen payload might look like:

```json
{
  "orderId": "order-15",
  "delivery": {
    "recipient": {
      "displayName": "An",
      "address": {
        "street": "12 Phố Mẫu",
        "location": {
          "serviceArea": { "code": "suburb" }
        }
      }
    }
  }
}
```

For clients depending on this response, **the nested structure is the public contract**. You cannot arbitrarily flatten levels to “reduce Message Chains” without a versioning/migration plan. Internally, a mapper can convert that response into a `ShippingDestination` or domain entity; from there, business logic depends on the internal model rather than the external schema.

### Read models can be flat to serve query needs

For example, an order list page only needs zone, status, and amount:

```ts
type OrderListRow = Readonly<{
  orderId: string;
  shippingZoneCode: ZoneCode;
  subtotalVnd: number;
  statusLabel: string;
}>;
```

A dedicated list query/projection can read from multiple tables or objects to build `OrderListRow`. This is **proper read-model responsibility**, not proof that `statusLabel` belongs in the `Order` domain entity. If UI layers repeatedly dig through domain data just to extract three columns, such a projection makes the interface more stable.

### Permissions and sensitive data must not be hidden behind an unchecked method

An API like `order.getCustomer().getProfile().getPrivateContact()` may accidentally expose personal data to components that should not see it. Shortening it to `order.privateContact()` **does not solve authorization** if the method still returns the information to any caller. Permissions, intended purpose, serialization boundaries, auditing, and data scoping must be defined at the application/API boundary.

### Do not insert hidden I/O into a getter just to shorten a chain

If `order.shippingZoneCode()` calls a repository, HTTP endpoint, or SDK every time it is read, the method name may leave callers **unaware of its cost and failure modes**. In the example, the API only reads an existing snapshot with no side effects. If information truly must be loaded asynchronously, express that responsibility and call style explicitly in an application service or meaningfully named adapter, then pass the loaded data into policies.

## 11. Refactorings That Look Like They Removed Message Chains Without Fixing the Root Cause

### 11.1. Merely splitting a chain into intermediate variables

`const recipient = order.getDeliverySnapshot().recipient` makes it easier for a debugger to inspect, but if every service still walks from `recipient.address` to `serviceArea.code`, structural coupling remains. This improves readability, not necessarily the code smell.

### 11.2. Adding one getter per level across every class

`Order.getRecipient()`, `Order.getAddress()`, `Order.getLocation()`, `Order.getServiceArea()` can fill classes with forwarding methods that lack clear use cases. A few meaningful APIs are helpful; adding an entire delegation chain just to remove dots can create **Middle Man/Lazy Class** and API bloat.

### 11.3. Moving a method to an object that does not own the policy

Moving `shippingFeeForZone` into `Recipient` merely because `Recipient` holds an address can assign the wrong owner: the recipient does not own shipping rate tables. Moving the calculation into `Order` may also be inappropriate if fees vary independently by carrier or route contract. Separate **required data** from **decision rules**.

### 11.4. Copying every field up to parent objects

A shortcut is adding `order.zoneCode`, `order.regionCode`, `order.addressZone`, `order.customerZone` as parallel mutable fields. If every copy must be synchronized when the address changes, the system develops **multiple sources of truth** and Mutable Data. Meaningful query APIs or immutable snapshots are safer when storing a new derived field is unnecessary.

### 11.5. Treating every chain in a DTO as a bug

A mapper reading `payload.data.order.delivery.address` is normal when its job is processing that schema. Creating layers of forwarding classes/functions inside the mapping layer without reducing any real dependency may only add cost. Prefer isolating schema access inside **an intentional mapping boundary**.

### 11.6. Using `?.` and business-incorrect fallbacks

`const zone = input?.delivery?.address?.zone ?? "city"` can turn an order missing an address into a default inner-city order, causing undercharging. Fallback policies must be specified and tested; if none exist, raise an error or return a missing-data state.

### 11.7. Returning a mutable reference directly in the new API

An `order.shippingDestination()` method returning an internal object that callers can mutate could allow altering the locked address while bypassing validation/versioning. Hide Delegate does not replace **encapsulation**: consider immutable copies or value objects with state-protecting APIs.

### 11.8. Shortening a chain while losing temporal meaning

If before refactoring the system used the locked address, and afterward the new getter reads the current default address, fees may change when a customer edits their profile. You cannot claim refactoring preserved behavior without checking **snapshots, timing, and data sources**.

### 11.9. Hiding ORM queries without measuring performance

A clean-looking helper named `order.shippingZoneCode()` that executes a chain of lazy loads can trigger many queries inside a loop. Observe SQL/traces, pick an appropriate projection or loading strategy. Fewer dots do not guarantee lower latency.

### 11.10. Confusing method chains on a builder with object graph traversal

`query.select(...).where(...).orderBy(...)` can be a clear fluent API protocol. If each call returns the same builder or an immutable query expression, it is not evidence that the service deeply understands domain internals. Examine **the receiver at each step** and **what knowledge callers depend on**, rather than judging by shape.

## 12. Evidence-Based Workflow for Identifying and Addressing Message Chains

A workflow applicable during code review:

1. **List actual chains.** Locate multi-level object access paths across application services, domain logic, controllers, mappers, and reports. Distinguish getters, properties, fluent APIs, and ORM relations. Search or static analysis tools generate a list of **candidates**, not automatic code-smell verdicts.
2. **Record the caller's intent.** Does the caller want “the order's delivery zone,” “the amount to charge,” “display name,” or “an API record”? A long expression may mask a simple need the current API does not yet expose.
3. **Identify the starting point and owner.** Who owns the data? Is it a snapshot, DTO, live entity, or lazy-loaded relation? Which structure is allowed to change independently of the calling feature?
4. **Find places sharing knowledge of the same path.** If multiple callers write `recipient.address.location.serviceArea.code`, assess how many modules a structural change would force to edit. Distinguish callers belonging to the same use case from legitimate mappers.
5. **Check who makes the business decision.** If callers only read a value, Hide Delegate or a projection may suffice. If a caller reads deeply to enforce another object's invariants, consider Move Method. If a rule spans multiple aggregates, pick an appropriate domain policy.
6. **Document the contract and characterization tests.** Protect normal cases, boundaries, errors, data sources, timestamps, permissions, and side effects within realistic scope. In this lesson's example, `remote` must never become free and must not read the customer's latest address in place of the snapshot.
7. **Design APIs in business language.** Prefer names like `shippingZoneCode()` or `shippingDestination()` over `getNestedServiceAreaCode()`. Expose only values and behaviors callers have reason to use.
8. **Migrate callers in a controlled way.** Replace call sites with the new contract; do not delete `getDeliverySnapshot()` while valid consumers remain. Check public APIs, mappers, serialization, and DI before changing signatures.
9. **Review dependencies and performance.** Ensure new getters do not hide I/O; inspect ORM queries under lazy loading; protect permission boundaries and mutable snapshots.
10. **Evaluate actual benefit.** Does an address structure change still ripple across multiple policies? Have fewer places needed to understand the data tree? Did we avoid creating meaningless intermediate classes or forwarding methods?

### Interpreting metrics in proper perspective

| Metric or signal | May suggest | Limitation to remember |
| --- | --- | --- |
| Access depth in an expression | Chain may be hard to understand | No dot-count threshold automatically confirms a smell |
| Number of callers repeating the same address path | Internal structure may be leaked widely | Could be mappers for the same public schema |
| Files edited when changing one data level | Risk of Shotgun Surgery | A specific past change may not reflect all rules |
| Forwarding-only getters on Order | Possible emergence of Middle Man | Some meaningful queries still carry value |
| `undefined` errors after schema change | Coupling and boundary validation may be weak | Does not prove every error came from Message Chains |
| SQL queries when rendering a list | Possible lazy-loading / N+1 | In-memory property access does not necessarily query DB |
| Policy unit tests needing no Order structure | Policy boundary may be cleanly separated | Does not replace mapping, persistence, or API tests |

A metric like “maximum chain length” can help **prioritize where to look**, but it does not understand domain boundaries, APIs, permissions, or data lifecycles. Evaluation should tie to real edits, production bugs, and API clarity.

## 13. Exercises on Identification, Selection, and Behavior Protection

### Scenario A — Fee calculation through a deeply nested chain

```ts
const zone = order.getDeliverySnapshot().recipient
  .address.location.serviceArea.code;
const feeVnd = shippingFeeForZone(zone, order.subtotalVnd);
```

**Question:** Which part is the Message Chains candidate, and is moving the entire `shippingFeeForZone` calculation into `Order` mandatory?

Hint: the service knowing the path to `ZoneCode` is coupling to the delivery structure. `Order.shippingZoneCode()` or a stable `ShippingDestination` contract can hide the detail. Zone-based fees can remain in an independent shipping policy; do not move all fee logic into Order if Order does not own price change reasons.

### Scenario B — A JSON mapper reading five levels

An adapter converts `payload.data.customer.contact.deliveryAddress.geo.zone` into `CustomerDeliveryDto`. It runs only at the boundary and is never copied into business services.

**Question:** Should we create five wrapper classes so every dot becomes a method?

Hint: not by default. The mapper is **responsible** for knowing the external schema, validating data, and producing a stable internal model. If the schema changes, the mapper is the right place to adapt. Adding wrappers just to reduce dot count can make the structure more complex.

### Scenario C — Optional chaining masking an error

```ts
const zone = order?.delivery?.address?.zone ?? "city";
```

**Question:** Why can this style be dangerous if `city` gets lower fees than `remote`?

Hint: an order missing an address is silently treated as `city`. You must define the missing-address state: reject quoting, ask the user to select a destination, or apply an **approved** fallback policy. `?.` only resolves `null` access errors; it does not decide business correctness.

### Scenario D — UI building a read model

An order list page uses `order.customer.profile.displayName`, `order.delivery.recipient.address.street`, and `order.status.label`. A reviewer proposes adding three methods to `Order` to “follow the Law of Demeter.”

**Question:** Is there a clearer alternative?

Hint: an `OrderListRow` or screen-specific DTO may be better than making Order aware of every presentation need. Evaluate whether this is a projection/query or an intrinsic Order business behavior. Do not use dot count as the sole reason to create domain methods.

### Scenario E — Changing structure while preserving meaning

The team changes the model from `address.location.serviceArea.code` to `destination.zoneCode`, while fees and routing remain identical. Three business modules call the old path.

**Question:** Which refactoring makes this change propagate less?

Hint: expose `shippingZoneCode()` or a meaningful shipping destination value object, then migrate callers to that contract. Test before/after across zones and fee thresholds; on the next structural change, policies will not need edits just because the path changed.

### Scenario F — ORM and N+1

An endpoint listing 500 orders uses `order.customer.address.region.code`. SQL logs show hundreds of queries loading relations. The team plans to add `order.shippingZoneCode()` and claim performance is solved.

**Question:** What is that claim missing?

Hint: the new method may still traverse the same lazy-loaded relations. Inspect the ORM query plan, choose appropriate eager loading or projection, and re-measure SQL and latency. Hide Delegate is a **design-coupling** solution, not automatically an N+1 fix.

### Scenario G — Long chain that is a fluent API

```ts
const query = db.select("id").from("orders")
  .where("status", "paid").limit(20);
```

**Question:** Why is there insufficient basis to treat this as Message Chains?

Hint: if the methods compose a query builder under a clear protocol, the caller is not necessarily navigating deeply nested domain objects. Understand the builder's contract, how queries are constructed, and actual risks; do not judge from dots alone.

### Scenario H — Many getters bloating Order

After reading about Message Chains, a team adds `order.recipientName()`, `order.street()`, `order.addressRegion()`, `order.serviceArea()`, `order.postalCode()`, and dozens of other methods, mostly forwarding properties.

**Question:** What problem can arise and how should it be adjusted?

Hint: Order can become a **Middle Man** for every UI need, forcing API changes whenever presentation details change. Group information that truly belongs to one concept into a value object or projection, and keep only business-meaningful APIs needed by multiple use cases.

### Scenario I — Right type, wrong point in time

When the order was placed, the customer chose delivery in `remote`. Later, the customer changed their default address to `city`. A service calculates fees at delivery time via `order.customer.profile.defaultAddress.zone`.

**Question:** What kind of bug is this, and can `order.zoneCode()` alone solve it?

Hint: this may be a bug of **wrong data source and lock timing**. A shortened getter that still reads the current default address preserves the bug. You must decide the order's shipping snapshot, address-change permissions, fee recalculation policy, and behavior for historical orders.

## 14. Review Checklist: Is a Deep Chain Leaking Structure?

### Identification

- Is the caller traversing **multiple distinct objects** or using a fluent API?
- Does the caller need a **business intent** such as delivery zone, or truly the entire nested structure?
- How many places know the same access path? When the schema changes, which places must be edited?
- Is the chain inside a mapper/projection responsible for reading the schema, or inside code making business decisions?
- Are any `null`/`undefined` conditions handled with a fallback lacking a clear policy?

### Choosing Boundaries

- Who owns the data, invariants, and when the data takes effect?
- Does Hide Delegate via a **meaningful** method help callers depend on fewer details?
- When multiple related pieces of data are needed, is a value object or projection better than a series of getters?
- If the caller implements another object's rules, does Move Method have a proper owner, or is a separate domain policy needed?
- Are consumers of existing snapshot/DTO APIs preserved when changing boundaries?

### Verification

- Do tests protect zones, prices, thresholds, estimated days, errors, and routing groups?
- Is the locked snapshot distinguished from the customer's current data?
- Does the new getter trigger extra ORM queries, hidden I/O, or expose mutable references?
- If the API accepts external JSON, are shape and zone-code validation preserved?
- Did the number of places depending on nested structures decrease without adding Middle Man or Large Class?

**Key takeaway:** Message Chains indicates that callers may **know too much about the path to data**. What needs reducing is not dots, but **coupling to intermediate structures outside the caller's responsibility**. Name APIs after intent, keep policies with their true owners, allow mappers/projections to understand schemas when that is their job, and use tests together with real change evidence to decide whether to Hide Delegate, Move Method, or leave as-is.
