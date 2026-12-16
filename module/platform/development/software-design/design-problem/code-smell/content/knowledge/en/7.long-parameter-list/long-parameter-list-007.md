# Splitting Operations or Adjusting Responsibilities to Reduce Parameters

A function taking nine parameters is not automatically wrong. Yet when every call site must memorize the order of `customerId`, `email`, `tier`, `lines`, `zone`, `locale`, and three infrastructure objects, reading code and changing rules becomes expensive. The situation is even more concerning when some parameters are used only for pricing, some only for emailing, and others are persistence dependencies. That can be a **Long Parameter List**: a bloated parameter list exposing poorly aligned responsibility boundaries.

This lesson belongs to the **Long Parameter List** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. Across the module, learners identify Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery, and related signs; verify with context, tests, and metrics; and pick fitting refactorings. This topic highlights a key design move: **reducing parameters by splitting operations or shifting responsibility ownership**, rather than hiding a long list inside a `params` object.

After this lesson, you can:

1. Recognize when a parameter list raises comprehension, testing, and change costs.
2. Group parameters by **usage intent**, **domain data**, and **technical dependencies**.
3. Choose among **Extract Function**, **Split Phase**, **Introduce Parameter Object**, **Preserve Whole Object**, **Move Method**, and **Replace Parameter with Query** based on root cause.
4. Preserve behavior, side-effect order, and API contracts when moving from loose arguments to cleaner boundaries.
5. Spot cases where shrinking parameter count on the surface actually increases **coupling** and hidden dependencies.

## 1. What Does a Long Parameter List Reveal?

**Long Parameter List** is a code smell appearing when a function, constructor, or method demands so many inputs that callers struggle to tell **what each parameter means, which belong together, and which match the function's true responsibility**. It can reflect any of the following:

- **One operation doing too much:** a single function prices an order, saves it, and emails a receipt, so it needs inputs for every step.
- **A concept torn into loose values:** `street`, `city`, `postalCode`, and `country` together describe one `Address`.
- **An object unnecessarily destructured:** the caller already has `customer` yet passes `customer.id`, `customer.email`, and `customer.tier` into a function using all three.
- **Dependencies threaded across layers:** `repository`, `mailer`, `clock`, `logger` travel through intermediate functions even when only one layer uses them.
- **Control flags obscuring an API:** `create(data, true, false, true)` forces readers to look up booleans; multiple flags can also select different behaviors inside one function.

There is no universal rule like "five or more parameters is always a smell." Four unnamed primitive values of the same type at a call site can be harder to read than eight well-named parameters in a specialized numerical algorithm.

### 1.1. Evaluate parameter quality, not just count

| Question | Signal to investigate | What cannot be assumed yet |
| --- | --- | --- |
| Can callers read each argument at the call site? | `process(a, b, true, false)` with same-typed values | Not every boolean is bad; the API may be clear and local |
| Do groups of parameters always travel together? | `customerId, email, tier` repeated across call sites | Does not automatically mandate a class; a value object or raw data may fit |
| Are some parameters used in only one branch? | `email` used only for receipts, `locale` only for rendering | May point to splitting phases or redesigning the API |
| Do parameters represent another component's job? | Pricing policy receives file paths and an SMTP client | Likely misplaced responsibility boundaries |
| Are inputs derivable from the same source? | Passing both `customer` and `customerId` | Possible redundant or inconsistent data |
| Does the parameter list change frequently? | Adding one flag forces edits across dozens of call sites | Possible unstable API or creeping responsibilities |

**Principle:** When proposing a refactoring, state *why* the function receives too much. Merely changing `f(a, b, c, d)` into `f(options)` where `options` stays a grab bag only relocates complexity from the signature to somewhere else.

## 2. Reading a Parameter List as a Responsibility Map

For any suspect function, categorize each parameter into an explainable role:

| Role | Examples | Diagnostic question |
| --- | --- | --- |
| **Use-case input data** | `lines`, `deliveryZone` | Do these values belong to the same business request? |
| **Attributes of one entity** | `customerId`, `customerEmail`, `customerTier` | Should we keep `Customer` or a snapshot whole instead of unpacking it? |
| **Policy configuration** | `discountRate`, `minimumPoints` | Are these policy properties or per-call varying inputs? |
| **Single-phase input** | `recipientEmail` used only for notifications | Should we split phases or move this into a dedicated task? |
| **Technical dependencies** | `inventory`, `orders`, `receipts` | Should a stable coordinator own these dependencies? |
| **Ambient/environment state** | `clock`, `locale`, `requestContext` | Is this an explicitly controlled input or a hidden dependency needing clarity? |

This taxonomy is flexible, not rigid. For instance, `locale` may belong to receipt generation rather than pricing; `clock` may be an injected dependency for testability. What matters is **who needs which data to perform which behavior**.

## 3. Before Refactoring: Checkout with Nine Parameters

Consider an e-commerce checkout use case with simple rules: `GOLD` customers get 10% off items, `REMOTE` delivery adds 50,000 VND. Checkout must reserve inventory, save the order, and send a receipt in order. The example uses integer VND, omits taxes and coupons, and assumes prices and quantities are validated from a trusted source at an appropriate boundary.

Contract types:

~~~typescript
type CustomerTier = "STANDARD" | "GOLD";
type DeliveryZone = "LOCAL" | "REMOTE";
type ReceiptLocale = "vi" | "en";

type OrderLine = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
};

type OrderReceipt = {
  orderId: string;
  totalVnd: number;
};

interface InventoryPort {
  reserve(lines: OrderLine[]): Promise<void>;
}

interface OrderStore {
  save(data: {
    customerId: string;
    lines: OrderLine[];
    totalVnd: number;
  }): Promise<string>;
}

interface ReceiptPort {
  send(data: {
    orderId: string;
    email: string;
    locale: ReceiptLocale;
    totalVnd: number;
  }): Promise<void>;
}
~~~

Initial version:

~~~typescript
async function submitOrder(
  customerId: string,
  customerEmail: string,
  customerTier: CustomerTier,
  lines: OrderLine[],
  deliveryZone: DeliveryZone,
  locale: ReceiptLocale,
  inventory: InventoryPort,
  orders: OrderStore,
  receipts: ReceiptPort
): Promise<OrderReceipt> {
  if (lines.length === 0) {
    throw new Error("Cart is empty");
  }

  const subtotalVnd = lines.reduce(
    (sumVnd, line) => sumVnd + line.unitPriceVnd * line.quantity,
    0
  );
  const discountedVnd = customerTier === "GOLD"
    ? Math.round(subtotalVnd * 0.9)
    : subtotalVnd;
  const totalVnd = discountedVnd +
    (deliveryZone === "REMOTE" ? 50_000 : 0);

  await inventory.reserve(lines);
  const orderId = await orders.save({
    customerId, lines, totalVnd
  });
  await receipts.send({
    orderId,
    email: customerEmail,
    locale,
    totalVnd
  });
  return { orderId, totalVnd };
}
~~~

At a call site, this signature produces:

~~~typescript
const result = await submitOrder(
  "customer-42",
  "user@example.test",
  "GOLD",
  cartLines,
  "REMOTE",
  "vi",
  inventory,
  orders,
  receipts
);
~~~

This function mixes at least **three intents**: calculating total from customer/cart data, coordinating inventory reservation and persistence, and sending a localized email receipt. Adding a receipt option forces changing the whole checkout signature even though pricing cares nothing about receipts. Conversely, modifying discount rules puts email and database code in the same diff and review.

**Do not jump to conclusions from nine parameters alone:** check whether `submitOrder` is a local API, how many callers exist, whether the contract is stable, and whether steps must stay within one transaction. Still, parameters serving **distinct phases** give concrete evidence for adjusting responsibilities.

### 3.1. Reading each parameter to find its rightful home

| Parameter | Which step does it serve? | Candidate organization |
| --- | --- | --- |
| `customerId`, `customerEmail`, `customerTier` | Saving order, sending receipt, discount eligibility | A `CustomerSnapshot` holding related customer fields |
| `lines`, `deliveryZone` | Order input and pricing | `CheckoutCommand` and pricing input |
| `locale` | Only receipt rendering/sending | Inside checkout command or a `ReceiptRequest` |
| `inventory`, `orders`, `receipts` | Side-effecting ports | Dependencies of `CheckoutService`/application service, if lifecycle fits |

You do not have to invent four new classes immediately. Start with **a pure pricing function** and **a command expressing the request**; moving dependencies to a service constructor is an additional decision about lifecycle and ownership.

## 4. After Refactoring: Separating Pricing and Placing Dependencies in the Coordinator

In this design, `CustomerSnapshot` carries the customer fields needed for checkout. `CheckoutCommand` expresses a specific request. Pricing takes only pricing inputs—no email or I/O dependencies.

### 4.1. Creating domain-aligned types

~~~typescript
type CustomerSnapshot = {
  id: string;
  email: string;
  tier: CustomerTier;
};

type CheckoutCommand = {
  customer: CustomerSnapshot;
  lines: OrderLine[];
  deliveryZone: DeliveryZone;
  locale: ReceiptLocale;
};

type QuoteInput = {
  lines: OrderLine[];
  tier: CustomerTier;
  deliveryZone: DeliveryZone;
};
~~~

These types **do not exist merely to reduce argument count**. `CheckoutCommand` models a business message ready for validation and testing; `QuoteInput` bounds exactly what pricing policy needs. `CustomerSnapshot` captures customer data at a point in time, preventing three loose fields from accidentally mixing one customer's ID with another's email.

In production systems, distinguish a **use-case snapshot** from a full domain entity holding invariants and behavior. Never trust sensitive attributes like `tier` or `unitPriceVnd` solely because a client sent them in JSON; resolve or verify them server-side from trusted sources.

### 4.2. Pure function for pricing

~~~typescript
function quoteTotalVnd(input: QuoteInput): number {
  const subtotalVnd = input.lines.reduce(
    (sumVnd, line) => sumVnd + line.unitPriceVnd * line.quantity,
    0
  );
  const discountedVnd = input.tier === "GOLD"
    ? Math.round(subtotalVnd * 0.9)
    : subtotalVnd;

  return discountedVnd +
    (input.deliveryZone === "REMOTE" ? 50_000 : 0);
}
~~~

`quoteTotalVnd` depends on only three pricing inputs. It knows nothing about order IDs, email, locale, inventory, database stores, or receipt delivery. The real win is not "3 parameters became 1," but **removing dependencies unrelated to pricing**.

### 4.3. Service receiving dependencies with the right lifecycle

~~~typescript
class CheckoutService {
  constructor(
    private readonly inventory: InventoryPort,
    private readonly orders: OrderStore,
    private readonly receipts: ReceiptPort
  ) {}

  async submit(command: CheckoutCommand): Promise<OrderReceipt> {
    if (command.lines.length === 0) {
      throw new Error("Cart is empty");
    }

    const totalVnd = quoteTotalVnd({
      lines: command.lines,
      tier: command.customer.tier,
      deliveryZone: command.deliveryZone
    });

    await this.inventory.reserve(command.lines);
    const orderId = await this.orders.save({
      customerId: command.customer.id,
      lines: command.lines,
      totalVnd
    });
    await this.receipts.send({
      orderId,
      email: command.customer.email,
      locale: command.locale,
      totalVnd
    });
    return { orderId, totalVnd };
  }
}
~~~

The call site becomes:

~~~typescript
const checkout = new CheckoutService(
  inventory, orders, receipts
);

const result = await checkout.submit({
  customer: {
    id: "customer-42",
    email: "user@example.test",
    tier: "GOLD"
  },
  lines: cartLines,
  deliveryZone: "REMOTE",
  locale: "vi"
});
~~~

The constructor still has **three dependencies**; they did not vanish from the system. However, use-case callers no longer pass the same infrastructure ports on every order call. Watch **lifecycles**: if inventory, transaction, or tenant contexts change per request, injecting them into a singleton service causes dangerous state sharing. In that case, use a per-request factory, explicit context, or proper DI scoping.

### 4.4. Where did things actually improve?

| Before | After | Verifiable benefit |
| --- | --- | --- |
| Function mixed customer data, cart, and three dependencies | `CheckoutCommand` carries business inputs; service holds ports | Use-case callers deal with fewer infrastructure details |
| Pricing coupled with saving and emailing | `quoteTotalVnd` is a pure function | Pricing tests need no fake inventory or mailer |
| Three customer properties passed loosely | `CustomerSnapshot` binds them conceptually | Prevents mixing fields from different sources |
| Single function edited for pricing or receipt format changes | Clear boundaries per step | Easier to locate edits and narrow review scope |

Here, the **behavioral contract to preserve** is: empty cart throws `"Cart is empty"` before any I/O; 10% discount applies to subtotal before shipping; exact `reserve → save → send` order; identical payloads sent and `OrderReceipt` returned. Restructuring alone does not magically solve transactions, retries, or untrusted input.

## 5. When to Split Operations Instead of Grouping Parameters

A harder case is a function **genuinely doing two separate jobs** that need very different parameters. Suppose `generateAndEmailRevenueReport` accepts report rows, month, format, recipient, storage, email adapter, and layout options. If callers sometimes want to **generate the report without sending it**, or **send an already-generated report**, splitting into two operations may fit better:

~~~typescript
type RevenueRow = {
  day: string;
  amountVnd: number;
};

type ReportDocument = {
  fileName: string;
  body: string;
};

function renderRevenueCsv(
  month: string,
  rows: RevenueRow[]
): ReportDocument {
  const body = [
    "day,amountVnd",
    ...rows.map(row => row.day + "," + row.amountVnd)
  ].join("\n");
  return { fileName: "revenue-" + month + ".csv", body };
}

interface ReportStorage {
  put(document: ReportDocument): Promise<string>;
}

interface ReportNotification {
  sendLink(email: string, link: string): Promise<void>;
}

class ReportPublisher {
  constructor(
    private readonly storage: ReportStorage,
    private readonly notification: ReportNotification
  ) {}

  async publish(
    document: ReportDocument,
    recipientEmail: string
  ): Promise<void> {
    const link = await this.storage.put(document);
    await this.notification.sendLink(recipientEmail, link);
  }
}
~~~

Each operation has a clear responsibility: `renderRevenueCsv` turns rows into a document; `ReportPublisher.publish` stores it and emails the link. Callers decide when to publish:

~~~typescript
const document = renderRevenueCsv("2026-12", revenueRows);
await reportPublisher.publish(document, "finance@example.test");
~~~

This demonstrates **Extract Function / Split Phase** and proper dependency ownership. Consequently, CSV rendering never sees `recipientEmail` or SMTP adapters, and publishing never sees raw revenue rows or column rules.

**Caveat:** if the combined generate-and-send flow previously relied on one transaction, idempotency guarantee, or audit log, splitting into two public calls could expose intermediate states. In that case, keep a **high-level orchestrator method** calling both steps internally instead of letting clients assemble them manually. Fewer parameters must never weaken business invariants.

## 6. Choosing Responsibility Adjustments Over Adding a Parameter Object

These techniques address different root causes. Choose based on verified evidence.

| Technique | When to consider | Example | Pitfall to avoid |
| --- | --- | --- | --- |
| **Extract Function / Split Phase** | One function performs multiple steps with separate data groups | Price separately, save and send afterward | Reordering side effects or breaking transactions |
| **Introduce Parameter Object** | A group of values genuinely forms a cohesive concept | `MoneyRange`, `CheckoutCommand`, `DeliveryAddress` | Creating `Options` with dozens of unrelated fields |
| **Preserve Whole Object** | Caller already has an object and callee needs multiple fields from it | `quote(customer)` instead of three loose customer fields | Coupling a function to a whole entity just to read one value |
| **Move Method** | Behavior lives away from the data/invariants it belongs to | Move `canUseGoldDiscount` to a policy or suitable domain object | Moving solely because a function reads many fields from that object |
| **Replace Parameter with Query** | Value can be fetched safely from a stable source already in scope | Read `customer.id` from `customer` instead of passing both | Reading mutable state, introducing hidden I/O, or breaking snapshots |
| **Move dependencies to owning component** | Ports serve one use case with a matching lifecycle | `CheckoutService` holds `InventoryPort`, `OrderStore` | Misusing singletons for request-scoped dependencies |

### 6.1. When does Introduce Parameter Object make sense?

Example:

~~~typescript
// Four properties describing one shipping address.
function calculateShipping(
  street: string,
  city: string,
  postalCode: string,
  country: string
): number {
  // Signature illustration; pricing policy not implemented.
  throw new Error("Not implemented");
}

type ShippingAddress = {
  street: string;
  city: string;
  postalCode: string;
  country: string;
};

function calculateShippingForAddress(
  address: ShippingAddress
): number {
  // Same policy as calculateShipping after conversion.
  throw new Error("Not implemented");
}
~~~

Here both functions are **signature illustrations**, not runnable implementations. The insight is that `ShippingAddress` carries **domain semantics and invariants**: postal codes must match country rules, addresses may need normalization, and some countries lack postal codes. When such rules exist, an immutable value object beats four loose strings.

Do not create `ShippingAddress` merely to turn "4 parameters into 1" if values do not belong together or change independently. Never bundle dependencies like `clock`, `mailer`, and `repository` alongside domain data into a meaningless `GeneralParams`.

### 6.2. Preserve Whole Object and data access boundaries

Suppose we already have:

~~~typescript
type CustomerProfile = {
  id: string;
  tier: CustomerTier;
  points: number;
};

function qualifiesForGoldDiscount(
  tier: CustomerTier,
  points: number
): boolean {
  return tier === "GOLD" && points >= 500;
}

const isEligible = qualifiesForGoldDiscount(
  customer.tier, customer.points
);
~~~

If this logic belongs to a policy operating on customer info, you can change it to:

~~~typescript
function qualifiesCustomerForGoldDiscount(
  customer: Pick<CustomerProfile, "tier" | "points">
): boolean {
  return customer.tier === "GOLD" && customer.points >= 500;
}

const isEligible = qualifiesCustomerForGoldDiscount(customer);
~~~

The new function accepts the minimal structural shape it needs without coupling to the whole entity. In languages without structural typing like TypeScript, define a small interface/value object or pass the entity directly if appropriate. Avoid forcing domain objects to expose every internal field when behavior should be encapsulated.

### 6.3. Move Method when behavior ownership is misplaced

Suppose **GOLD** discount rules vary by campaign: discount rate and point threshold belong to the policy, not necessarily `Customer` or the checkout handler.

~~~typescript
type LoyaltyCustomer = {
  tier: CustomerTier;
  points: number;
};

class GoldDiscountPolicy {
  constructor(
    private readonly minimumPoints: number,
    private readonly discountRate: number
  ) {}

  apply(
    subtotalVnd: number,
    customer: LoyaltyCustomer
  ): number {
    const eligible =
      customer.tier === "GOLD" &&
      customer.points >= this.minimumPoints;
    return eligible
      ? Math.round(subtotalVnd * (1 - this.discountRate))
      : subtotalVnd;
  }
}

const policy = new GoldDiscountPolicy(500, 0.1);
const totalAfterDiscountVnd = policy.apply(
  200_000,
  { tier: "GOLD", points: 500 }
);
// 180_000
~~~

In a system with multiple pricing policies, `GoldDiscountPolicy` owns the threshold and rate. Callers no longer pass those two config parameters on every price calculation. Yet if a policy is a single fixed expression used in one spot, creating a class just to trim parameters can be overkill; a pure function with explicit config still works well.

The deciding factor for **Move Method** is **who owns the rule**, not which object happens to have the most fields read. If discounts vary by season, campaign, tenant, or policy version, forcing them into `Customer` couples the entity to external policies and increases coupling.

### 6.4. Replace Parameter with Query requires stable conditions

In `submit(customer, customer.id)`, passing `customer.id` is redundant if the callee already receives `customer` and both must match. The callee can safely read `customer.id`. Yet in `submit(customer, exchangeRateSnapshot)`, you cannot drop the **rate snapshot** to query a live rate API: read timing and stability are part of the contract. Likewise, querying the database inside a helper just to eliminate one parameter creates hidden I/O, new failure modes, and harder tests.

Only drop a parameter when the value is **exact, stable, and adds no significant side effects** within the same responsibility boundary.

## 7. How Do You Know the Refactoring Actually Improved Things?

Fewer arguments at one call site is an obvious change, yet **not sufficient**. A 30-field `context` object threaded through 12 layers can make the system far less transparent than the original parameter list.

### 7.1. Positive signs

- **Callers read intent clearly:** `checkout.submit(command)` states the use case; `quoteTotalVnd(input)` states the calculation.
- **Each component receives only what it uses:** pricing knows no email; receipt sender knows no promo rules.
- **Domain units stay intact:** `CustomerSnapshot` keeps one customer's attributes together; `DeliveryAddress` models an address with its own rules.
- **Tests isolate responsibilities:** pricing tests need no fake inventory or database; receipt tests need no full cart setup.
- **Changes stay localized:** adding a discount rule no longer touches notification function signatures.

### 7.2. Signs you merely "hid" parameters

~~~typescript
type EverythingContext = {
  customerId: string;
  email: string;
  tier: CustomerTier;
  lines: OrderLine[];
  zone: DeliveryZone;
  locale: ReceiptLocale;
  inventory: InventoryPort;
  orders: OrderStore;
  receipts: ReceiptPort;
  // More unrelated fields keep getting added over time...
};

async function processEverything(ctx: EverythingContext) {
  // Simply shoves all data and dependencies into one huge bag.
}
~~~

Here the signature shrinks to one parameter, yet the function still touches **every piece of data and every external port**, while `EverythingContext` lacks any shared invariant or responsibility. Adding fields couples countless components to one type; **Large Class / Data Clumps / Shotgun Surgery** risks remain.

A good litmus test: "If receipt formatting changes, do I have to edit or recompile the pricing code?" If the answer is still yes because both depend on `EverythingContext`, the refactoring did not address the root cause.

### 7.3. When keeping many parameters is reasonable

Not every 6–8 parameter signature needs changing. In specialized pure algorithms, parameters may represent independent mathematical dimensions called via a stable API. An internal `interpolate(x, x0, x1, y0, y1)` can match team conventions and test more cleanly than constructing a single-use object.

Still, if callers repeatedly **swap same-typed arguments** or units (coordinates, durations, currencies) matter, named types or value objects remain worth considering. Decide based on actual error frequency and maintenance cost.

## 8. Preserving Behavior and APIs Across Boundary Changes

Refactoring aims to preserve **observable behavior**. In checkout, `totalVnd`, thrown exceptions, call order, persisted fields, and sent receipts are all part of the contract.

### 8.1. Behavioral test matrix to protect

Given one line item `2 × 100,000 VND`:

| Customer tier | Delivery zone | Expected total | Condition to verify |
| --- | --- | ---: | --- |
| STANDARD | LOCAL | **200,000 VND** | No discount, no shipping surcharge |
| GOLD | LOCAL | **180,000 VND** | 10% off subtotal |
| GOLD | REMOTE | **230,000 VND** | 10% discount first, then +50,000 |
| STANDARD | REMOTE | **250,000 VND** | Delivery surcharge only |
| Any | Any, empty cart | **Throws error** | Does not reserve stock / save order / send receipt |

For fractional totals, test **when rounding occurs**, not just round numbers in the table. Changing `Math.round(subtotal * 0.9)` into `Math.round((subtotal + shippingFee) * 0.9)` during extraction silently alters business behavior by discounting the shipping fee too.

### 8.2. Testing side effects with fake dependencies

Using Vitest and the types from sections 3–4, the test below illustrates the refactored `CheckoutService`:

~~~typescript
import { expect, it } from "vitest";

it("calculates total and preserves reserve-save-send order", async () => {
  const calls: string[] = [];
  const inventory: InventoryPort = {
    reserve: async () => { calls.push("reserve"); }
  };
  const orders: OrderStore = {
    save: async () => {
      calls.push("save");
      return "order-7";
    }
  };
  const receipts: ReceiptPort = {
    send: async data => {
      calls.push("send:" + data.locale);
    }
  };

  const service = new CheckoutService(
    inventory, orders, receipts
  );
  const result = await service.submit({
    customer: {
      id: "customer-42",
      email: "user@example.test",
      tier: "GOLD"
    },
    lines: [{ sku: "sku-1", unitPriceVnd: 100_000, quantity: 2 }],
    deliveryZone: "REMOTE",
    locale: "vi"
  });

  expect(result).toEqual({
    orderId: "order-7",
    totalVnd: 230_000
  });
  expect(calls).toEqual(["reserve", "save", "send:vi"]);
});
~~~

Beyond the happy path, verify that if `reserve` fails, `save` and `send` never run; if `save` fails, `send` never runs; and empty carts fail before any I/O. Production systems also need retries, compensation, or outbox handling—those are **separate transactional design decisions**, not automatic benefits of reducing parameters.

### 8.3. Keeping compatibility paths for externally used signatures

If legacy `submitOrder` is called by other modules or clients, provide a **temporary adapter** during migration:

~~~typescript
// Adapter sketch preserving the legacy signature during migration.
async function submitOrderLegacy(
  customerId: string,
  customerEmail: string,
  customerTier: CustomerTier,
  lines: OrderLine[],
  deliveryZone: DeliveryZone,
  locale: ReceiptLocale,
  inventory: InventoryPort,
  orders: OrderStore,
  receipts: ReceiptPort
): Promise<OrderReceipt> {
  const service = new CheckoutService(inventory, orders, receipts);
  return service.submit({
    customer: {
      id: customerId,
      email: customerEmail,
      tier: customerTier
    },
    lines,
    deliveryZone,
    locale
  });
}
~~~

The adapter preserves the old call shape while newer code migrates to `CheckoutService`. For public libraries, account for **semver, deprecation notices, export names, module resolution, type definitions**, and adapter retirement schedules. For HTTP APIs, switching query parameters to JSON bodies is a **protocol change** requiring independent migration. Wrappers help only when they faithfully preserve contracts and have a clear sunset plan.

### 8.4. Subtle differences that can alter behavior

| Risk | Example | How to verify |
| --- | --- | --- |
| **Argument order** | Swapping two strings `customerId` and `email` during migration | Assert exact stored and sent payloads |
| **Defaults / optionals** | `undefined` vs. `null`; new object adds unexpected default | Test omitted arguments and run typecheck |
| **Snapshot vs. re-query** | Pricing reads updated tier mid-checkout | Test mutating context data; define freeze timing |
| **I/O order and count** | Saving order before reserving stock; sending twice | Fake dependencies recording call sequence and counts |
| **Rounding timing** | Discount applied after adding shipping fee | Test boundary and fractional inputs |
| **Dependency lifecycle** | Singleton holds per-request transaction state | Test concurrent requests, inspect DI scopes |
| **Mutable objects** | Caller mutates `CheckoutCommand.lines` after quoting | Enforce immutability, copy/snapshot when needed |
| **Public contracts** | Changing export names, paths, or JSON fields | Consumer tests, build checks, compatibility review |

## 9. Step-by-Step Selection and Refactoring Process

A pragmatic workflow prevents hasty decisions:

1. **Read the contract and callers.** Record caller count, parameter usage, API constraints, and current behavior.
2. **Map parameter dependencies.** Which fields serve pricing, which serve notifications, and which are infrastructure ports?
3. **Identify the primary cause.** Is the function doing multiple jobs, splitting a concept, or placing behavior on the wrong object? Form a testable hypothesis.
4. **Lock down behavior with tests.** Cover domain boundaries, exceptions, written records, and meaningful side-effect ordering.
5. **Extract pure logic before moving I/O where appropriate.** Extract `quoteTotalVnd` with a minimal input while keeping the original formula exact.
6. **Adjust ownership.** Introduce command/value objects for real concepts; scope dependencies properly; use Move Method only where domain ownership is clear.
7. **Migrate call sites deliberately.** Keep time-boxed adapters/deprecations for public APIs; check dynamic callers and config outside the type system.
8. **Run type checks/tests and inspect diffs.** Verify return values, side-effect order, error paths, and forwarded data.
9. **Measure the impact.** Does a discount change still touch email signatures? Do pricing tests still mock inventory?

Not every technique must land in one PR. When risk is high, split into small, reviewable steps targeting one cause at a time.

## 10. Combining Signals with Other Code Smells

Long Parameter List is often a **surface symptom** of misplaced responsibility boundaries, so it often appears alongside other smells in the module.

| Related smell | Possible connection | What to verify before refactoring |
| --- | --- | --- |
| **Long Method** | Multi-phase function needs separate parameter groups | Can steps be cleanly named while preserving order? |
| **Large Class** | Constructor takes many dependencies due to bloated class responsibilities | Are there independent reasons to change, or is it a valid orchestrator? |
| **Duplicate Code** | Callers repeat assembling `customerId, email, tier` or pricing logic | Is there shared domain knowledge to centralize? |
| **Feature Envy** | Function reads many fields of an entity to make decisions for that entity | Does the rule belong to that entity or to a separate policy? |
| **Shotgun Surgery** | Adding a parameter forces editing pass-through layers | Do intermediate layers actually use that data? |

For example, five layers forwarding `customerId, email, tier` unchanged down to the bottom layer may indicate **data clumps** or **pass-through parameters**. Yet if the data is a snapshot that must survive across transactions, confirm snapshot requirements before replacing it with a database re-query.

Do not treat "long constructor" as automatic proof of **Large Class**: an orchestrator may legitimately coordinate several ports. Nor should you move logic into `Customer` just because a function reads several customer fields; it might belong to an independent promotional policy.

## 11. Practice: Diagnose and Choose a Solution

For each scenario, identify whether the **issue lies in operations, data modeling, or responsibility ownership**, then pick a verifiable refactoring direction.

### Scenario A — Two independent phases in one function

`buildAndUploadCsv(rows, month, columnOrder, destination, storage, logger)` converts rows to CSV and uploads the file. Several screens want to preview the CSV without uploading.

**Hint:** `renderCsv` and `uploadCsv` have distinct intents, inputs, and side effects. Extract the pure rendering step and keep an orchestration method to upload afterward if a single combined workflow is still needed. Test CSV formatting independently from storage/logging order. Splitting lets preview callers avoid passing `storage`.

### Scenario B — Parameters belonging to one concept

`shipOrder(orderId, street, city, postalCode, country, courier)` is called in 18 places, and the address fields always appear together.

**Hint:** Check whether `ShippingAddress` has its own invariants/lifecycle and consider **Introduce Parameter Object**. Keep `orderId` and `courier` separate since they play distinct roles. Stuffing `courier` into `ShippingAddress` just to drop down to two parameters corrupts meaning.

### Scenario C — Function receiving derivable data

`calculateTotals(order, order.customerId, order.currency)` takes `order` plus two fields already on `order`.

**Hint:** If `order.customerId` and `order.currency` are immutable snapshots that must always match `order`, consider **Replace Parameter with Query / Preserve Whole Object**. However, if the `currency` parameter is intentionally a **target currency** for conversion, it is not equivalent to `order.currency`; dropping it would break functionality. Always check semantics before removing parameters.

### Scenario D — Control flags hiding multiple operations

`processInvoice(invoice, true, false, true, mailer, storage)` uses `previewOnly`, `persist`, and `notifyCustomer` flags. Some flag combinations are invalid.

**Hint:** First identify **valid business actions**. Consider splitting `previewInvoice` and `issueInvoice`, or defining a meaningful command representing only allowed modes. Turning three booleans into `{ previewOnly, persist, notifyCustomer }` helps readability slightly yet still permits invalid state combinations unless constrained.

### Scenario E — Technical dependencies threaded through layers

`createReceipt(order, customer, template, locale, logger, db, mailer)` is called from an application service that already owns `db`, `mailer`, and `logger`.

**Hint:** Check whether `createReceipt` **renders content** or **sends receipts**. If it only renders, it should not see `db` or `mailer`. If it coordinates sending, it may belong as a `ReceiptSender` with properly scoped dependencies. Avoid dragging all ports into a `ReceiptContext` passed across layers.

### Scenario F — Many parameters that do not necessarily need fixing

An internal algorithm `solveAffineTransform(a, b, c, d, tx, ty)` is called in one place, backed by mathematical docs and solid tests, with clear units and roles.

**Hint:** Insufficient evidence to refactor. If call sites start swapping coefficients or the API expands, an `AffineTransform` structure may help. Base the decision on real maintenance and comprehension cost—not a mechanical six-parameter limit.

## 12. Checklist Before Finalizing the Refactoring

- [ ] Investigated **why** the function had many parameters rather than merely counting them?
- [ ] Separated parameters by **execution phase, domain concept, and dependencies**?
- [ ] When splitting operations, does each new operation have a **single purpose and clear contract**?
- [ ] When introducing a parameter object, is it **meaningful and cohesive**, not an arbitrary `params` bag?
- [ ] When moving a method, does the target object genuinely **own the rule**?
- [ ] When dropping a parameter to query internally, does the fetched value keep the **same snapshot and semantics**?
- [ ] Are dependencies scoped appropriately without creating shared mutable state or hidden I/O?
- [ ] Are edge cases, side-effect order, exceptions, and return values covered by tests?
- [ ] Are public APIs, imports, serialization, and call sites migrated cleanly?
- [ ] Parameter count may be lower, yet did **coupling and change blast radius** actually decrease?

**Remember:** Long Parameter List is usually a prompt to inspect **responsibility boundaries**. When one function performs multiple jobs, split operations with distinct intents; when values form one concept, model that concept; when behavior lives in the wrong place, consider moving it to the rightful owner. Optimize for **readability, testability, low coupling, and safe change**—not simply hitting the smallest possible parameter count on a signature.
