# Relating the Principle of Least Knowledge to Interface Design

A checkout screen only needs to answer the question **“What is the estimated shipping fee for this cart?”** Yet in a layered system, the presenter might walk through `cart.customer.profile.defaultAddress.geography.zone.code`, read `cart.customer.membership.tier`, open `cart.fulfillment.preference.serviceLevel`, and calculate the fee itself. When the address team changes how zones are stored, the checkout screen must change. When discount policies change, the presenter, API, and background jobs all have to change together. Those are signs of **Message Chains** and the risk of depending on details outside the caller's responsibility.

The **Principle of Least Knowledge** (often associated with the **Law of Demeter**) offers a guiding direction: each component should communicate through **collaborators and contracts close to its own responsibility**, rather than needing to know paths across an object graph. However, this is not a ban on every dot. Fluent APIs, DTOs, immutable value objects, and mappers can intentionally allow multi-level access.

The lesson **“Relating the Principle of Least Knowledge to Interface Design”** belongs to the **Message Chains** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. It places Message Chains alongside identifying code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**: observe context, tests, and change history to identify responsibility/maintainability risks, then choose a refactoring that genuinely improves interfaces rather than making mechanical edits.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain Message Chains and the Principle of Least Knowledge through both harmful and benign examples.
- Distinguish **knowing a direct collaborator** from **knowing internal structures and contracts of multiple intermediate objects**.
- Analyze interfaces from consumer needs: **what the consumer wants to do/ask**, minimal data, access permissions, errors, and lifecycle.
- Spot where the same access chain appears across UI, APIs, use cases, reports, or workers.
- Distinguish **Message Chains**, **Inappropriate Intimacy**, **Feature Envy**, **Data Class**, **Middle Man**, and **Global Data**.
- Weigh `Hide Delegate`, `Move Method`, `Extract Function`, **domain policies**, **application ports**, and narrow projections/read models.
- Understand why turning every chain into forwarding getters, an `EverythingFacade`, or `AppContext` fails to address root causes.
- Write tests for behavior, contracts, schema resilience, access permissions, and historical states.
- Evaluate refactorings by **scope of change, granted capabilities, and contract stability**, not merely by how many dots were removed.

## 2. What Are Message Chains?

A message chain occurs when a caller walks across multiple intermediate objects to obtain information or invoke behavior on a distant object:

~~~typescript
const zoneCode =
  cart.customer.profile.defaultAddress.geography.zone.code;
~~~

Or:

~~~typescript
cart.getCustomer()
  .getProfile()
  .getDefaultAddress()
  .getGeography()
  .getZoneCode();
~~~

Both cause caller code to **know the detailed path** from `Cart` through `Customer`, `Profile`, `Address`, and `Geography` to `Zone`. If intermediate objects change names or organization, the caller may have to change even though its own need has not changed.

A suspicious chain typically exhibits one or more characteristics:

- The caller only needs one answer yet must **walk through multiple navigation steps**.
- The caller must know nulls can occur at every level and pick fallbacks itself.
- The caller assembles rules from internal fields of other objects.
- The caller receives mutable references and can alter deep state.
- The same chain appears in multiple places with inconsistent error handling.
- One internal schema change forces edits across modules that do not own the schema.
- Caller tests must construct entire object graphs or mock dozens of getters.

### 2.1. Message Chains Differs from “Code with Many Dots”

~~~typescript
const slug = "  Hello World  "
  .trim()
  .toLowerCase()
  .replaceAll(" ", "-");
~~~

Here the method chain operates on a string value through a stable public API. It does not require code to understand hidden domain collaborators. Similarly, a builder or query DSL designed for chaining is a valid interface choice.

Conversely, even a single access level can carry risk:

~~~typescript
order.status = "PAID";
~~~

If `Order` has complex payment invariants, a short assignment can break more rules than a long fluent chain. **Syntax is only a signal to investigate, not a verdict.**

### 2.2. Deep Access for Reading Differs from Deep Access for Writing

~~~typescript
// Reading data from a public DTO.
const city = response.shippingAddress.city;

// Walking through objects and mutating business state directly.
order.payment.capture.state = "REFUNDED";
~~~

The first statement can follow a DTO contract. The second may bypass whether the gateway actually refunded the payment. When reading a chain, note **whether the caller is observing, deciding, or mutating state**.

## 3. Principle of Least Knowledge

A practical phrasing of the Law of Demeter is:

> Let a component work with objects it has a direct relationship with and communicate through their behavior/contracts, rather than rummaging through an entire internal graph.

In classic object-oriented formulations, “close” objects typically include the current object itself, parameters, locally created components, and direct collaborators properly owned or received. This is a **guideline for reducing dependency on distant structures**, not a mechanical rule based on dot counts.

### 3.1. One Task, Multiple Levels of Knowledge

Suppose we need to compute the shipping fee for cart `cart-1`.

| What does the caller know? | Example | Initial assessment |
| --- | --- | --- |
| **Goal** | “Get estimated shipping fee for cart-1” | Matches UI needs |
| **Direct contract** | `shippingQuotes.quoteForCart(request)` | Clear functional boundary |
| **Minimal policy facts** | `zone, serviceLevel, memberTier` | Fits when acting as pricing inputs |
| **Object nesting path** | `cart.customer.profile.address.zone.code` | Can couple UI to internal structure |
| **Partner implementation** | `provider.rateTable.zones[...].surcharge` | Should not leak into checkout UI |
| **Excess write access** | `cart.customer.profile.defaultAddress = ...` | Major risk if UI only needs to read fee |

The “least knowledge” principle does not mean **hiding all data**. It requires each party to **know only the concepts and capabilities serving its own responsibility**.

### 3.2. “What Do You Want to Do?” Instead of “How Do You Store Data?”

Good interface design usually starts from the consumer's question:

- The presenter wants to **display a shipping quote**.
- The pricing policy wants to **compute a fee from normalized facts**.
- The address adapter wants to **translate geography schemas into domain-meaningful zones**.
- The repository wants to **store/load structures per schema**.
- The checkout command wants to **lock the price and create the order** with write-time checks.

If a presenter must understand address structure, membership policy, and how to call a pricing provider, responsibilities have slid out of their specialized homes.

### 3.3. Do Not Confuse Principle of Least Knowledge with Principle of Least Privilege

The two principles are related yet distinct:

- **Least Knowledge:** restricts knowledge about details and traversal paths through collaborators.
- **Least Privilege:** grants only the minimum required permissions/capabilities—for instance, a query service has no database write privilege.

An interface can be short yet hand `DatabaseClient` or `AdminToken` to every consumer; that fails least privilege. Conversely, a DTO containing many fields yet strictly read-only can fit an integration task.

## 4. End-to-End Scenario: Presenter Knows Too Much About Cart

Suppose the checkout page displays an estimated shipping fee. There are two delivery zones in the example:

| Zone | STANDARD | EXPRESS |
| --- | ---: | ---: |
| `INNER` | 20,000 VND | 50,000 VND |
| `OUTER` | 40,000 VND | 70,000 VND |

`GOLD` members receive an extra 5,000 VND shipping discount, with a minimum fee of 0. These are **hypothetical numbers for learning**, not a real business policy. The example omits taxes, multiple currencies, cart limits, policy versions, and real SLAs.

### 4.1. Initial Data Structure

~~~typescript
type DeliveryZone = "INNER" | "OUTER";
type ServiceLevel = "STANDARD" | "EXPRESS";
type MemberTier = "REGULAR" | "GOLD";

type CartBefore = Readonly<{
  id: string;
  customer: {
    profile: {
      membership: { tier: MemberTier };
      defaultAddress: {
        geography: {
          zone: { code: DeliveryZone };
        };
      };
    };
  };
  fulfillment: {
    preference: { serviceLevel: ServiceLevel };
  };
}>;
~~~

`CartBefore` is an example-only type, without null handling, versioning, schema validation, or API authorization. In a real design, selecting a shipping address may be independent of the customer's default address and must be confirmed at checkout.

### 4.2. Presenter Reads Deeply and Computes Prices Itself

~~~typescript
class CheckoutPresenterBefore {
  shippingFeeVnd(cart: CartBefore): number {
    const zone =
      cart.customer.profile.defaultAddress.geography.zone.code;
    const service =
      cart.fulfillment.preference.serviceLevel;
    const tier =
      cart.customer.profile.membership.tier;

    let baseFeeVnd: number;

    if (zone === "INNER") {
      baseFeeVnd = service === "EXPRESS" ? 50_000 : 20_000;
    } else {
      baseFeeVnd = service === "EXPRESS" ? 70_000 : 40_000;
    }

    return Math.max(
      0,
      baseFeeVnd - (tier === "GOLD" ? 5_000 : 0)
    );
  }
}
~~~

The problem is not just **three access chains**. The presenter has taken on responsibilities to:

1. Understand the `Customer.Profile.DefaultAddress.Geography.Zone` structure.
2. Understand how `Cart` stores shipping service level.
3. Understand where membership is stored.
4. Own the `INNER/OUTER` fee table and `GOLD` discount.
5. Assume all of that information always exists and is sufficiently fresh.

When a policy raises EXPRESS fees, the presenter must change. When the address team changes the zone model, the presenter must also change. When an order-creation worker uses similar logic, fee rules can be duplicated and drift.

### 4.3. Dependency Map Before Refactoring

~~~mermaid
flowchart TD
    UI["CheckoutPresenter"] --> C["Cart"]
    C --> CU["Customer"]
    CU --> PR["Profile"]
    PR --> AD["DefaultAddress"]
    AD --> GE["Geography"]
    GE --> Z["Zone.code"]
    C --> FU["Fulfillment.preference.serviceLevel"]
    PR --> ME["Membership.tier"]
    UI --> P["Computes fee policy itself"]
    UI --> R["Renders UI"]
~~~

In this diagram, the presenter is impacted whenever an underlying link changes. Most of those links **are not necessary interface contracts for rendering fees**.

## 5. Deciding Which Responsibility Should Know What

A sound direction splits responsibilities clearly:

| Component | Needs to know | Does not need to know |
| --- | --- | --- |
| **Checkout presenter** | Valid cart ID or request, quote result, display formatting | Deep structure of Cart, ORM, internal fee tables |
| **Shipping quote query** | How to provide an estimate for an authorized request | Shipping provider JSON fields |
| **Facts reader/mapper** | How to read facts from the current schema | UI rendering or sending emails |
| **Shipping pricing policy** | Zone, service level, tier, and fee formula | Customer graph, database, HTTP controllers |
| **Checkout command** | Price snapshot and order-lock conditions | Old preview results as permanent proof |
| **Provider adapter** | Partner schema and error contract | How many decimals the UI displays |

This table does not mandate one microservice per row. Components can live in **the same application and module**, yet expose narrow enough interfaces for each responsibility to evolve independently.

### 5.1. Outputs Should Reflect the Consumer's Question

The presenter asks “what is the estimated shipping fee?”; a narrow result is:

~~~typescript
type ShippingQuoteView = Readonly<{
  cartId: string;
  feeVnd: number;
  currency: "VND";
  serviceLevel: ServiceLevel;
  estimated: true;
}>;
~~~

No need to return the entire `CartBefore`, `CustomerProfile`, `AddressGraph`, and `ProviderSettings`. The `estimated` field reminds callers that the quote **is not a locked fee** and may need recalculation at checkout.

### 5.2. Inputs Should Reflect the Consumer's Responsibility

~~~typescript
type ShippingQuoteRequest = Readonly<{
  cartId: string;
  actorId: string;
}>;
~~~

This is an internal payload **after actor identity has been authenticated**. Never take an arbitrary client-supplied `actorId` and treat it as proof of access permission. Auth steps at HTTP/worker boundaries and tenant-scoping during data reads must still be verified.

### 5.3. Narrow Interface for the Consumer

~~~typescript
interface ShippingQuoteReader {
  quoteForCart(
    request: ShippingQuoteRequest
  ): Promise<ShippingQuoteView>;
}
~~~

The presenter depends on **one capability matching its duty**: requesting a quote for a cart. It does not need `getCustomer()` or `getAddress()`, and certainly must not receive permission to call `reserveStock` or `chargePayment` just to render.

## 6. Presenter After Refactoring: Relying on Contracts, Not Deep Structure

~~~typescript
class CheckoutPresenter {
  constructor(private readonly quotes: ShippingQuoteReader) {}

  async shippingFeeLabel(
    request: ShippingQuoteRequest
  ): Promise<string> {
    const quote = await this.quotes.quoteForCart(request);
    return "Phí giao hàng dự kiến: " +
      quote.feeVnd.toLocaleString("vi-VN") +
      " " + quote.currency;
  }
}
~~~

What changed:

- The presenter knows `ShippingQuoteReader` as a **direct collaborator**.
- The presenter does not know whether addresses live in `customer.profile.defaultAddress` or `cart.shippingAddress`.
- The presenter does not compute fees itself, so a pricing ticket does not force UI edits if the output contract stays stable.
- The presenter has no write permission to change prices or order states.
- `quoteForCart`'s error and permission contracts can be tested independently.

This is not merely “reducing dots.” It reduces **the internal knowledge needed** for a component to fulfill its responsibility.

### 6.1. A New Interface Is Not Always Necessary

If there is only one pure function and one caller in the same module, splitting into `formatShippingQuote(quote)` and `calculateShippingFee(facts)` may already suffice. The `ShippingQuoteReader` interface adds value when isolating **rules, data sources, permissions, or dependencies** from the presenter. Avoid creating an interface for every tiny call just to add another layer.

## 7. Domain Policy Receives Minimal Facts, Not the Whole Object Graph

To solve the quoting problem, the policy only needs three values:

~~~typescript
type ShippingPricingFacts = Readonly<{
  zone: DeliveryZone;
  serviceLevel: ServiceLevel;
  memberTier: MemberTier;
}>;

class ShippingPricingPolicy {
  feeVnd(facts: ShippingPricingFacts): number {
    const baseFees: Readonly<
      Record<DeliveryZone, Record<ServiceLevel, number>>
    > = {
      INNER: {
        STANDARD: 20_000,
        EXPRESS: 50_000
      },
      OUTER: {
        STANDARD: 40_000,
        EXPRESS: 70_000
      }
    };

    const base = baseFees[facts.zone][facts.serviceLevel];
    const memberDiscountVnd =
      facts.memberTier === "GOLD" ? 5_000 : 0;

    return Math.max(0, base - memberDiscountVnd);
  }
}
~~~

In the example, `zone`, `serviceLevel`, and `memberTier` are closed union types. **TypeScript does not validate JSON at runtime**; when data arrives from a database or API, validate it before building `ShippingPricingFacts`.

The function does not need:

- `Cart`, `Customer`, and nested field access paths.
- Database connection.
- Shipping partners or order-creation permissions.
- Payment tokens and email sending.
- An `EverythingContext` packed with every dependency.

That is an **interface designed around the minimal information actually needed**, rather than passing the whole object graph under a renamed parameter.

### 7.1. Schema Translation Must Happen Where the Schema Is Known

An adapter/reader may know that addresses are stored at `customer.profile.defaultAddress.geography.zone.code`. That is the **responsibility of reading and mapping data**. When the structure changes, the adapter is allowed to change; the presenter and pricing policy do not need to understand schema versions.

You cannot make every detail disappear from the entire system: **some place responsible for schema conversion needs to know the schema**. Least knowledge aims at **isolating knowledge**, not denying its existence.

## 8. Query Service Connects Direct Collaborators

An application class can combine permission checks, reader, and pricing policy:

~~~typescript
interface CartQuoteFactsReader {
  readFactsForCart(
    cartId: string
  ): Promise<ShippingPricingFacts | null>;
}

interface QuoteAccessPolicy {
  canReadQuote(
    actorId: string,
    cartId: string
  ): Promise<boolean>;
}

class CheckoutShippingQuoteService implements ShippingQuoteReader {
  constructor(
    private readonly access: QuoteAccessPolicy,
    private readonly factsReader: CartQuoteFactsReader,
    private readonly pricing: ShippingPricingPolicy
  ) {}

  async quoteForCart(
    request: ShippingQuoteRequest
  ): Promise<ShippingQuoteView> {
    if (!(await this.access.canReadQuote(
      request.actorId,
      request.cartId
    ))) {
      throw new Error("Quote unavailable");
    }

    const facts = await this.factsReader.readFactsForCart(
      request.cartId
    );

    if (facts === null) {
      throw new Error("Quote unavailable");
    }

    return {
      cartId: request.cartId,
      feeVnd: this.pricing.feeVnd(facts),
      currency: "VND",
      serviceLevel: facts.serviceLevel,
      estimated: true
    };
  }
}
~~~

The example uses the same `"Quote unavailable"` error to avoid leaking cart existence through differing error messages. A real API must consider HTTP status codes, internal logging, view permissions, and product contracts. `QuoteAccessPolicy` here is a **boundary assumed to perform proper authentication**, not security proven by an interface alone.

**Important note on tenant isolation:** checking permissions in one port and reading data in another still requires ensuring the reader enforces tenant/actor scoping properly. For sensitive data or concurrent updates, queries may need permission constraints directly in storage or an appropriate transaction; do not treat check-then-read as unconditionally safe.

### 8.1. Where Are Deep Details Still Needed?

The `CartQuoteFactsReader` implementation may have to read the current schema and convert it into `ShippingPricingFacts`. That is an **adapter with clear responsibility**, not a presenter walking across a graph.

In real code, projections can be fetched directly from SQL or a read model:

~~~typescript
type ShippingQuoteRow = Readonly<{
  zoneCode: string;
  requestedService: string;
  membershipTier: string;
}>;

// The adapter must validate/map each field before returning
// ShippingPricingFacts to the domain policy.
~~~

When running SQL queries or reading events, verify schema versions, permissions, consistency, and nullable data. Never cast `ShippingQuoteRow as ShippingPricingFacts` carelessly just to make TypeScript pass.

### 8.2. Dependency Map After Refactoring

~~~mermaid
flowchart TD
    P["CheckoutPresenter"] --> Q["ShippingQuoteReader<br/>quoteForCart(request)"]
    Q --> A["QuoteAccessPolicy"]
    Q --> R["CartQuoteFactsReader<br/>projection / adapter"]
    R --> S["Cart + Customer + Address schema"]
    Q --> D["ShippingPricingPolicy<br/>feeVnd(facts)"]
    D --> F["ShippingPricingFacts<br/>zone / service / tier"]
    Q --> V["ShippingQuoteView"]
    V --> P
~~~

**Only the facts-reading adapter needs to know storage structure.** The presenter knows one direct interface and the presentation result; the pricing policy knows the facts meaningful to itself.

## 9. Interfaces Are Promises, Not Just Groups of Methods

A good interface clarifies at least these aspects:

| Aspect | Question to answer | Example `ShippingQuoteReader` |
| --- | --- | --- |
| **Purpose** | What does the consumer want to ask/do? | Get estimated shipping fee for a cart |
| **Input** | What info is needed? | Cart ID and authenticated actor |
| **Output** | What does the consumer need to know? | Fee, currency, service level, estimated |
| **Permissions** | Who is allowed to call? | Actor authorized to view the cart |
| **Side effects** | Does it mutate business state? | Must not create shipments or reserve stock |
| **Timing** | Can the data go stale? | Yes, preview only |
| **Errors** | What happens when missing/unauthorized? | Contract defines appropriate error codes |
| **Versioning** | When external schemas change, does contract hold? | Reader translates schema into facts |
| **Performance** | Does calling trigger unexpected I/O? | Described as an asynchronous query |
| **Testing** | What must remain stable? | Prices, access permissions, no mutation |

Simply adding `getShippingFee()` without clarifying **who locks the price, when, and whether it can change after preview** can leave an interface that looks simple on the surface yet is ambiguous.

### 9.1. Queries and Commands Need Different Contracts

`quoteForCart` is a query; `placeOrder` is a command. Users may view quotes many times, while an order is created only upon confirmation. A fee-fetching query must never accidentally write `cart.reservedInventory` or call a payment gateway.

If checkout uses a fee from an earlier preview, policies may have changed. The order-placement command must re-verify conditions, currency, and timing, and store a **locked price snapshot** per contract, protected with concurrency/idempotency controls. The Principle of Least Knowledge does not replace transactional rules.

### 9.2. Avoid Interfaces Returning Overly Broad Objects

~~~typescript
interface EverythingReader {
  getEntireCartGraph(cartId: string): Promise<CartBefore>;
}
~~~

This interface has a new name yet still hands the presenter the entire graph. If callers continue reading `customer.profile.defaultAddress...`, coupling drops barely at all. Ask **how many fields the consumer actually uses and why**, then build an appropriate projection.

### 9.3. Avoid Meaninglessly Fragmented Interfaces

~~~typescript
interface CheckoutLookup {
  getCustomer(cartId: string): Promise<Customer>;
  getProfile(customerId: string): Promise<Profile>;
  getAddress(profileId: string): Promise<Address>;
  getZone(addressId: string): Promise<Zone>;
}
~~~

The presenter now calls four methods instead of four fields. It still must know the path across collaborators and can trigger multiple I/O round-trips. This is a **message chain turned into a request chain**, not a clear improvement. A single query serving the checkout question is usually far better.

## 10. Hide Delegate: Hiding a Path When a Boundary Is Worth Keeping

**Hide Delegate** can move navigating a collaborator into a suitable place:

~~~typescript
// Before: caller must know the address and zone pairing.
const zone = cart.customer.profile.defaultAddress.geography.zone.code;

// After: a dedicated boundary returns the exact info.
const zone = await deliveryFactsReader.zoneForCart(cart.id);
~~~

The second snippet reduces caller knowledge of structure, yet ask further:

- Is `deliveryFactsReader` truly the owner of mapping and validation?
- Does the caller need `zone` specifically, or actually only the **estimated shipping fee**?
- Does fetching `zone` require actor/tenant checks?
- Does the new method increase round-trips or cause N+1 queries?
- When the schema changes, is there exactly one boundary to edit?

If the presenter only needs the fee, `quoteForCart` usually fits better than `zoneForCart` because it stays close to **consumer intent**. Conversely, for a policy genuinely needing `zone`, a narrow facts reader makes sense.

### 10.1. Hide Delegate Differs from Creating a Middle Man

~~~typescript
class CartFacade {
  constructor(private readonly cart: CartBefore) {}

  getCustomer() {
    return this.cart.customer;
  }

  getFulfillment() {
    return this.cart.fulfillment;
  }
}
~~~

Then the caller still writes:

~~~typescript
const zone = facade.getCustomer()
  .profile.defaultAddress.geography.zone.code;
~~~

`CartFacade` merely adds a forwarding layer without hiding the structure callers actually depend on. This can be a valueless **Middle Man**.

A facade can be useful when protecting a **stable public API**, coordinating permissions, or encapsulating a meaningful workflow. Do not add facades merely to reduce import counts.

## 11. Move Method: Moving Behavior to Where Responsibility Lives

If `CheckoutPresenterBefore.shippingFeeVnd` computes fee policy using three cart fields, **Move Method** is a candidate. Yet the question “move it where?” matters most.

### 11.1. Do Not Default to Moving Everything into Cart

A hasty option:

~~~typescript
cart.calculateShippingFeeVnd();
~~~

It may be right **if Cart owns and holds sufficient info for the fee rule**. Yet in many systems, fees depend on time-varying rate tables, zones, carriers, tenants, memberships, currencies, and external promotions. Cramming all of that into `Cart` risks turning it into a **Large Class/God Object** or forcing it to call multiple services itself.

### 11.2. Move to a Dedicated Policy

~~~typescript
const feeVnd = pricingPolicy.feeVnd(facts);
~~~

`ShippingPricingPolicy` owns the formula; `CartQuoteFactsReader` owns building facts from data; `CheckoutPresenter` owns presentation. This aligns with **three distinct reasons to change**.

### 11.3. When a Method Belongs to a Value Object

If `Money` holds amount and currency, operations like `add` or `isZero` can belong on the Value Object when protecting currency invariants. `Money` does not need to call a pricing provider itself.

Rule for placing behavior:

> Behavior should live where information, authority, and **reasons to change** align; not merely where most of the read fields currently sit.

## 12. Tell, Don't Ask: Related, Yet Does Not Rule Out Queries

**Tell, Don't Ask** reminds us that a caller should not continuously read state and mutate another object itself when that object should protect behavior.

Suspicious design:

~~~typescript
if (
  order.payment.capture.state === "CAPTURED" &&
  order.fulfillment.shipment.state === "NOT_DISPATCHED"
) {
  order.status = "CANCEL_REQUESTED";
}
~~~

If that is an order-cancellation decision, an operation like `requestCancellation()` or a domain policy with explicit inputs fits better: the rule lives in one place and callers cannot assign status directly.

However, **Tell, Don't Ask does not forbid every query**. Dashboards fetch data to draw charts; APIs return DTOs; pure calculations accept immutable records. The goal is **not letting multiple consumers re-implement the same invariants or mutate state through deep structures**.

### 12.1. A Named Method That Is Still Too Broad

~~~typescript
order.doEverythingForCheckout();
~~~

The method name obscures intent and can hide payment, inventory, shipping, email, and persistence. A short interface does not equal good design if **permissions and side effects are ambiguous**.

### 12.2. Operations Should Express Outcomes and Errors

For example: `order.requestCancellation()` should clarify preconditions, resulting state, and errors when the order cannot be cancelled. If it must call a gateway, express dependencies and handle transactions appropriately; avoid hiding I/O inside an apparently pure getter or method.

## 13. Message Chains and Inappropriate Intimacy Are Not Identical

A Message Chain is **an interaction shape across multiple intermediate objects**. Inappropriate Intimacy is **excessive dependency on each other's internal details or rules**. They can appear together:

~~~typescript
const refundable =
  order.payment.capture.refundPolicy.isEligible;
~~~

Yet cases also differ:

~~~typescript
order.payment.capture.status = "REFUNDED";
~~~

Even a moderate chain can carry write-permission risk. Conversely:

~~~typescript
const name = apiResponse.customer.profile.displayName;
~~~

can be a valid operation on a contracted public DTO.

| Phenomenon | Symptom | Direction to investigate |
| --- | --- | --- |
| **Message Chains** | Caller traverses multiple object levels | Does it need to know the path? |
| **Inappropriate Intimacy** | Caller reads/mutates internal details and rules | Who owns invariants/behavior? |
| **Feature Envy** | Method continually uses another object's data | Where should the method move? |
| **Data Class** | Object mainly has data/getters/setters, behavior sits outside | Are there rules that should be centralized? |
| **Middle Man** | Object merely forwards calls without protecting a contract | What value does the middle layer add? |
| **Global Data** | Shared object/context read/written everywhere | Are scope, ownership, and permissions sound? |

Seeing `a.b.c` does not require attaching all of these labels. A useful diagnosis explains **the mechanism causing cascading changes or broken invariants**.

## 14. Fluent APIs, Builders, and DSLs: Legitimate Exceptions

A chain can itself be the intentionally published interface:

~~~typescript
const normalized = "  Hello World  "
  .trim()
  .toLowerCase()
  .replaceAll(" ", "-");
~~~

Or:

~~~typescript
const statement = queryBuilder
  .select("id", "status")
  .from("orders")
  .where("status", "=", "PLACED")
  .orderBy("createdAt");
~~~

If methods return a builder with a clear contract, the caller does not have to understand multiple nested domain objects. This is usually a **fluent API** expressing a task.

### 14.1. Fluent APIs Can Also Be Misused

~~~typescript
paymentBuilder
  .withOrder(order)
  .withCustomer(customer)
  .withDb(db)
  .withAdminToken(secret)
  .executeRefund();
~~~

A short or smooth chain does not prove least privilege or safe boundaries. Inspect dependencies, side effects, permissions, and security. A builder accepting both database and secret may grant excessive capability.

### 14.2. Optional Chaining Does Not Automatically Cure Message Chains

~~~typescript
const zone =
  cart?.customer?.profile?.defaultAddress?.geography?.zone?.code
  ?? "INNER";
~~~

`?.` prevents some errors on null/undefined values, yet **does not reduce structural knowledge**. Defaulting to `INNER` can also underprice fees when the address is missing. In sensitive workflows, an error or “cannot quote yet” state may be required instead of guessing a zone.

### 14.3. Exploring Data-Oriented Style

A pure function processing immutable records against a public schema can read needed fields while staying maintainable. Least knowledge is about **managing knowledge boundaries**, not forcing every operation into `object.method()` or banning `function(data)`.

## 15. DTOs, Read Models, and Adapters Can Be Designed to Expose Data

Context matters greatly:

| Code area | Is field access reasonable? | What to protect |
| --- | --- | --- |
| HTTP DTO | Yes, when fields are the public contract | Versioning, validation, access permissions |
| CQRS read model | Yes, to serve screens/reports | Projections, scalability, stale data |
| Event payload | Yes, because consumers need event schemas | Event versions, replay/historical semantics |
| Persistence mapper | Yes, to translate database structures | Do not leak ORM/SQL into the domain |
| Provider adapter | Yes, to parse external schemas | Data validation, error handling, compatibility |
| Domain entity | Be cautious with mutable fields and deep graphs | Invariants, lifecycle, responsibilities |
| Immutable value object | Potentially, if fields are the value contract | Do not expose unintended mutability |
| Fluent/DSL | Potentially, if chaining is the interface | Method contracts, explicit side effects |

### 15.1. Adapters Should Know Partner Schemas, Callers Should Not

A response from a shipping carrier might be:

~~~json
{
  "meta": { "schemaVersion": 2 },
  "data": {
    "fee": {
      "amountMinor": 50000,
      "currency": "VND"
    }
  }
}
~~~

An adapter may need to read `raw.data.fee.amountMinor`, verify schema version, and map it into `ShippingQuoteView`. That is its rightful responsibility. Yet if presenters, checkout commands, notifications, and reports all read that field path directly, the provider's schema has **leaked across the boundary**.

### 15.2. Deep Access Does Not Mean Validated

A TypeScript cast like `raw as ProviderQuoteResponse` performs no runtime validation. Before using values to charge money or create orders, the adapter must verify non-negative integer amounts, supported currencies, error codes, versions, and authorization to use the data.

Do not build long getter chains to dodge validation. A boundary adds value when it **genuinely understands and normalizes data**.

## 16. Small Interfaces Help Limit Permissions and Dependencies

To display shipping fees, the presenter needs `ShippingQuoteReader`, not:

~~~typescript
interface ApplicationEverythingContext {
  db: unknown;
  paymentGateway: unknown;
  shippingProvider: unknown;
  mailer: unknown;
  currentUserId: string;
  currentTenantId: string;
  quoteForCart(id: string): Promise<ShippingQuoteView>;
}
~~~

Passing an `EverythingContext` into every component can create problems:

- Consumers gain access to unnecessary resources.
- Real dependencies are obscured in signatures.
- Request-scoped values like `currentTenantId` can be retained in process-wide singletons.
- Tests must construct many unrelated fakes.
- One change to context structure ripples across many modules.

Passing one big object **does not reduce coupling** compared to global imports. Well-designed interfaces have clear scope, lifetime, and authority.

### 16.1. Constructor Injection Differs from Service Locator

~~~typescript
class CheckoutPresenter {
  constructor(private readonly quotes: ShippingQuoteReader) {}
}
~~~

Here the collaborator is declared explicitly in the constructor. Conversely:

~~~typescript
class CheckoutPresenterUsingLocator {
  async show(cartId: string): Promise<ShippingQuoteView> {
    const quotes = ServiceLocator.get<ShippingQuoteReader>(
      "shippingQuotes"
    );
    return quotes.quoteForCart({
      cartId,
      actorId: "actor-from-example"
    });
  }
}
~~~

This locator example has an undefined placeholder `ServiceLocator` and placeholder `actorId`—**not production code**. The point is showing dependencies resolved dynamically inside a method. A DI container at the **composition root** can make sense; domain/presenters pulling services from a global registry distort “least knowledge” because every consumer knows the container.

### 16.2. A Narrow Interface Does Not Guarantee Authorization

If a caller obtains `ShippingQuoteReader` yet sets someone else's `actorId`, the API can still be accessed improperly. Authority must originate from an authenticated boundary and adapters/queries must enforce tenant scoping/authorization. Interfaces narrow capability surfaces; they do not replace security controls.

## 17. Keeping the Right Information Owner: Sometimes Data, Sometimes Operations

The question “should we call a method or receive data?” can be decided by classifying **who owns the decision**.

### 17.1. When the consumer only needs a domain decision

For example, “can the order transition to `CANCEL_REQUESTED`?” may fit `order.requestCancellation()` or `CancellationPolicy.assess(facts)`. Callers should not assemble conditions from `order.payment.capture.state` and `shipment.state`.

### 17.2. When the consumer needs to present data

An `OrderSummaryDto` with `id`, `statusLabel`, and `totalVnd` can make sense. Putting `renderPdf` or `sendEmail` onto the entity just because it holds the data can create a Large Class.

### 17.3. When the consumer needs an algorithm over facts

`ShippingPricingPolicy.feeVnd(facts)` is a suitable solution: the policy knows minimal data and makes the decision itself. `Cart` itself does not need to know carrier rates or discount policies for every market.

### 17.4. When the consumer performs I/O

`ShippingProviderAdapter.quote(...)` is a port with an explicit contract. It can perform network calls, time out, and return errors; it should not masquerade as a pure getter. When composing multiple systems, an application use case coordinates transactions/idempotency as required.

## 18. Refactoring Techniques and Conditions for Use

| Verified signal | Candidate | What to check |
| --- | --- | --- |
| Caller reads deeply to obtain a meaningful piece of info | **Hide Delegate**, projection/read model | Does the new layer protect a contract or just forward? |
| Method decides based on another object's state | **Move Method** or domain policy | Whose invariants does the behavior belong to? |
| A long chain hides multiple decisions | **Extract Function**, **Decompose Conditional** | Do not mix side effects into queries |
| Object exposes mutable fields | **Encapsulate Field**, immutable snapshot | Are there meaningful state-changing operations? |
| Caller receives whole graph just to use a few fields | **Introduce Parameter Object** with cohesive facts | Does it turn into an EverythingContext? |
| Multiple services depend on external schema | Adapter / Anti-Corruption Layer | Versioning, validation, error mapping |
| UI needs multiple fields for a screen | Use-case-specific read projection/query | Avoid N+1 queries or overfetching |
| Same business rule duplicated across callers | Shared policy with identical semantics | Are rules and versions genuinely identical? |
| Interface has too many unrelated methods | Interface Segregation, split ports by capability | Avoid creating dozens of valueless interfaces |
| Method calls distant objects sequentially to write | Command / use-case orchestration | Transactions, side-effect order, idempotency |

**No single technique fits every Message Chain.** Sometimes the best move is **leaving it alone** when the chain belongs to a contracted public schema with negligible maintenance pain.

## 19. Testing the Presenter: No Need to Construct a Deep Cart Graph

After refactoring, tests can use a fake matching the interface:

~~~typescript
describe("CheckoutPresenter", () => {
  it("formats shipping quote without knowing cart internals", async () => {
    const reader: ShippingQuoteReader = {
      async quoteForCart(request) {
        expect(request).toEqual({
          cartId: "cart-1",
          actorId: "user-1"
        });
        return {
          cartId: "cart-1",
          feeVnd: 45_000,
          currency: "VND",
          serviceLevel: "EXPRESS",
          estimated: true
        };
      }
    };

    const presenter = new CheckoutPresenter(reader);

    await expect(presenter.shippingFeeLabel({
      cartId: "cart-1",
      actorId: "user-1"
    })).resolves.toBe(
      "Phí giao hàng dự kiến: 45.000 VND"
    );
  });
});
~~~

The test only needs the `ShippingQuoteReader` collaborator and a quote result. No need to build `Customer.Profile.Address.Geography.Zone` or stub internal getters. That is a **visible benefit** of interface boundaries: tests tie to **presentation behavior** rather than storage structure.

**Limitation:** presenter tests do not prove the policy computed correctly, the reader enforces valid permissions, or the adapter handles new schemas. Those responsibilities need separate tests.

## 20. Testing Pricing Policy: Matrix by Facts, Not by Graph

~~~typescript
describe("ShippingPricingPolicy", () => {
  const policy = new ShippingPricingPolicy();

  it.each([
    ["INNER", "STANDARD", "REGULAR", 20_000],
    ["INNER", "STANDARD", "GOLD", 15_000],
    ["INNER", "EXPRESS", "REGULAR", 50_000],
    ["INNER", "EXPRESS", "GOLD", 45_000],
    ["OUTER", "STANDARD", "REGULAR", 40_000],
    ["OUTER", "STANDARD", "GOLD", 35_000],
    ["OUTER", "EXPRESS", "REGULAR", 70_000],
    ["OUTER", "EXPRESS", "GOLD", 65_000]
  ] as const)(
    "%s %s %s => %i VND",
    (zone, serviceLevel, memberTier, expected) => {
      expect(policy.feeVnd({
        zone,
        serviceLevel,
        memberTier
      })).toBe(expected);
    }
  );
});
~~~

The test structure reflects **one policy** accepting facts. If addresses later live in a different schema, pricing tests do not change merely because field paths changed.

### 20.1. Preserving the Policy Version of Locked Data

`ShippingPricingPolicy` here describes **the current rule in the example**. An order whose shipping fee was locked last month must use a **fee snapshot** or the policy version effective then for reconciliation. Never pull all historical orders and recompute them with the current policy just to “unify interfaces.”

## 21. Testing the Use Case: Permissions First, Mapping Second

~~~typescript
describe("CheckoutShippingQuoteService", () => {
  const pricing = new ShippingPricingPolicy();

  it("does not read facts for an unauthorized request", async () => {
    const readFactsForCart = jest.fn();
    const service = new CheckoutShippingQuoteService(
      {
        canReadQuote: jest.fn().mockResolvedValue(false)
      },
      { readFactsForCart },
      pricing
    );

    await expect(service.quoteForCart({
      cartId: "cart-private",
      actorId: "unknown"
    })).rejects.toThrow("Quote unavailable");

    expect(readFactsForCart).not.toHaveBeenCalled();
  });

  it("returns a quote for authorized normalized facts", async () => {
    const service = new CheckoutShippingQuoteService(
      { canReadQuote: async () => true },
      {
        readFactsForCart: async () => ({
          zone: "OUTER",
          serviceLevel: "EXPRESS",
          memberTier: "GOLD"
        })
      },
      pricing
    );

    await expect(service.quoteForCart({
      cartId: "cart-1",
      actorId: "user-1"
    })).resolves.toEqual({
      cartId: "cart-1",
      feeVnd: 65_000,
      currency: "VND",
      serviceLevel: "EXPRESS",
      estimated: true
    });
  });
});
~~~

These are **use-case-level contract tests with fake dependencies**. They do not yet prove a real database enforces tenant scoping or that an actor cannot guess another cart's ID. Integration/security tests are needed, especially when authorization and data queries live in separate systems.

### 21.1. What to Test After the Source Schema Changes?

Suppose the old schema:

~~~text
customer.profile.defaultAddress.geography.zone.code
~~~

and the new schema:

~~~text
cart.delivery.destinationZoneId
~~~

`CartQuoteFactsReader` contract tests should verify mapping for supported data/versions, while `CheckoutPresenter` and `ShippingPricingPolicy` keep their inputs/outputs untouched. That demonstrates refactoring shrank the blast radius when internals change.

### 21.2. Consumer Contract Tests and UI Snapshots

If `ShippingQuoteView` is returned via a public API, fields `feeVnd`, `currency`, `serviceLevel`, and `estimated` may be published contracts. Check versioning, null/unknown cases, and display behavior. Do not change public JSON merely because internal classes changed, unless an explicit migration plan exists.

## 22. A Counterexample: Over-Refactoring into Multiple Round-Trips

Before:

~~~typescript
const zone =
  cart.customer.profile.defaultAddress.geography.zone.code;
~~~

Someone tries to apply the Law of Demeter by rewriting it as:

~~~typescript
const customer = await customerService.getCustomer(cart.customerId);
const profile = await profileService.getProfile(customer.id);
const address = await addressService.getDefaultAddress(profile.id);
const zone = await geographyService.getZone(address.zoneId);
~~~

The code no longer has a long single-line field chain, yet:

- The presenter still knows four navigation steps.
- Each step may make network/DB calls, increasing latency and failure risk.
- Can cause **N+1 queries** when called for each cart in a list.
- Permissions across every boundary must be checked; a service might expose more data than needed.
- If data changes between reads, results can become inconsistent.

This is not an improvement under Least Knowledge—it simply **turns structural dependency into service-call orchestration dependency**.

### 22.1. A Consumer-Intent Query Can Be Better

~~~typescript
const quote = await shippingQuotes.quoteForCart({
  cartId: "cart-1",
  actorId: "user-1"
});
~~~

The implementation can optimize queries, batching, or projections as needed. The presenter is not tied to how data is assembled.

### 22.2. Do Not Promise the New Query Is Always Faster

An easy-to-read narrow interface with a poor implementation may still call multiple services or load the whole graph underneath. Measure query counts, latency, cache hits, overfetching, and error rates per use case. **Reducing structural coupling** and **improving runtime performance** are separate criteria.

## 23. Avoid Creating Interfaces That Hide Inconsistent State

A shipping-quote query needs facts on address, membership, and service selection. Facts can change while being read.

Example timeline:

~~~text
T0: User selects an address in zone INNER.
T1: Reader loads zone = INNER.
T2: User switches address to OUTER.
T3: Reader loads serviceLevel = EXPRESS.
T4: Quote returns fee based on zone INNER and serviceLevel EXPRESS.
~~~

The result can be a **snapshot representing no consistent state** of the cart if the contract requires a point-in-time snapshot. Splitting interfaces does not solve TOCTOU or races by itself.

Depending on business rules, you may need to:

- Read facts from a properly versioned snapshot.
- Include `cartVersion`/`quoteVersion` in the result when needed.
- Recompute and lock the fee inside the checkout command.
- Use optimistic concurrency or transactions to verify records haven't changed.
- Persist time-bounded quote snapshots if the product guarantees quoted prices.
- Define clear policies when address/membership sources are unavailable.

**The Law of Demeter reduces knowledge**; it does not replace data consistency.

## 24. Interfaces Should Not Leak Internal Provider Dependencies

A UI contract should not look like:

~~~typescript
type LeakyQuote = Readonly<{
  rateApiResponse: {
    data: {
      prices: {
        baseMinor: number;
        surchargeMinor: number;
      };
    };
  };
}>;
~~~

Callers are forced to know how the provider splits money into base and surcharge and sum them themselves. If the partner changes format, UI, API, and reports all break.

A normalized result:

~~~typescript
type ShippingQuoteView = Readonly<{
  cartId: string;
  feeVnd: number;
  currency: "VND";
  serviceLevel: ServiceLevel;
  estimated: true;
}>;
~~~

This shrinks the surface consumers must know. **That does not mean adapters may fabricate or omit required details.** If the UI must display taxes/surcharges per legal requirements, the contract must represent those items explicitly. Never hide meaningful information solely to keep an interface small.

### 24.1. A Good Interface Does Not Necessarily Have the Fewest Fields

A `QuoteBreakdown` may need `baseFee`, `surcharge`, `discount`, and `tax` if the product mandates itemized transparency. Use **what consumers actually need and business invariants** as the criterion, not minimizing field counts absolutely.

## 25. Incremental Refactoring Without Rewriting the Whole Graph at Once

### Step 1 — Pick a concrete change scenario

Example ticket:

> “The address team is moving delivery-address zone from `customer.profile.defaultAddress.geography.zone.code` into a cart read model. Customer shipping fees and UI must remain accurate; do not increase provider call counts.”

This gives a concrete target for measuring improvement.

### Step 2 — Find all callers of the deep path

Locate reads of `defaultAddress`, `geography.zone`, `membership.tier`, `serviceLevel`, fee helpers, and API routes. Inspect consumers within supported scope, including jobs, events, or plugins if present.

**Do not treat text search as complete proof** when reflection, dynamic mapping, serialized JSON, or external-repo clients exist.

### Step 3 — Classify each access

- Is an adapter translating a schema? **Can keep**.
- Is a UI rendering contracted DTO fields? **Can keep**.
- Is a service making pricing decisions from the graph itself? **Candidate for moving responsibility**.
- Is a caller mutating nested mutable state? **Prioritize for invariants and write permissions**.
- Is it an intentional fluent chain? **Do not alter needlessly**.

### Step 4 — Capture existing behavior in tests

Protect quote outputs across zone/service/tier, unauthorized errors, VND formatting, and missing-data cases. If bugs exist currently, document bug-fix acceptance criteria explicitly rather than calling everything behavior-preserving refactoring.

### Step 5 — Place a narrow contract at the right boundary

Introduce `ShippingPricingFacts`, `ShippingQuoteView`, and `ShippingQuoteReader` where appropriate. Do not immediately invent `CartEverythingService` or `EverythingContext`.

### Step 6 — Separate policies from data paths

Move the pricing formula into `ShippingPricingPolicy` or a pure domain function. The mapper/reader turns the old model into facts, then test the policy independently of schemas.

### Step 7 — Migrate one caller with tests

Switch checkout presenter to `quoteForCart`. Keep public APIs/DTOs if needed. Afterward, verify the presenter no longer reads the graph directly to compute fees.

### Step 8 — Verify side effects, permissions, and performance

Queries must not create shipments or mutate state. Authorization is enforced at the boundary; do not leak other carts' info. Check query counts, latency, and consistency of aggregated data.

### Step 9 — Migrate remaining callers by responsibility

If historical reports need locked fee snapshots, they **must not** call the current pricing query merely to “share policy.” Distinguish versioned policies and read-model meanings.

### Step 10 — Remove redundant internal APIs/fields under control

Once consumers have migrated, narrow old getters/setters or entry points if they hold no remaining responsibility. For public APIs, schema versions, or archived data, plan deprecation/migration before deletion.

## 26. Evidence from Change History and Metrics

A hypothetical PR table:

| Ticket | Before refactoring | Desired after refactoring |
| --- | --- | --- |
| Change address structure | Presenter, checkout service, notifications, and mapper all edit | Primarily adapter/reader mapping |
| Increase EXPRESS fee | Presenter and two workers edit the same formula | Pricing policy and policy tests |
| Change VND display format | Pricing helper also gets edited | Presenter/formatter |
| Add OUTER zone | Multiple places compute fees themselves | Policy + adapter if schema changes |
| Add quote view permission | Each caller checks permissions itself | Clear access policy / query boundary |
| Reconcile historical order fees | Using current policy causes discrepancies | Uses right historical snapshot/version |

Real data can be messier; the point is asking **which responsibility a change actually belongs to, and why unrelated places had to edit?**

### 26.1. Supporting Diagnostic Measures

| Measure/signal | What it can indicate | Limitation |
| --- | --- | --- |
| Count of deep access chains | Multiple places know graph structure | DTOs/fluent APIs can be legitimate |
| Presenter fan-out | Presenter knows many dependencies | A complex screen may legitimately need independent queries |
| Model edits breaking UI tests | Schema coupling may be high | Valid public contract changes also update tests |
| Fixtures constructing graphs | Tests must know many details | Integration tests may need real data |
| Change coupling between UI and persistence | Boundary may be leaking | Distinguish intentional shared contract edits |
| “Exposed but unused” fields | Interface may be broader than needed | May legitimately serve other consumers |
| N+1 / latency | Query boundaries may be too granular | Fewer interface methods is not automatically fast |
| Permission errors | Missing auth/tenant isolation | Do not blame all bugs on Message Chains |
| Duplicated fee rules | Duplicate Code, drifting edits | May be distinct policy versions |
| Rollback rate after schema migrations | Consumers know internal details too broadly | Analyze exact root causes |

There is no universal threshold like “three dots = smell.” Metrics only help **pick candidates to inspect**; they do not identify causes and fixes in place of reading the code.

## 27. When Should You Not Refactor Message Chains?

Reasonable cases to keep as-is:

1. **Public DTO with clear schema:** callers intentionally read fields; no domain rules are scattered.
2. **Fluent builder/DSL:** chaining is the intentional interface; methods do not expose domain graphs.
3. **Simple immutable value objects:** reading components of a value does not break invariants.
4. **Dedicated mapper/adapter:** code assigned to convert external schemas into domain types.
5. **Single short, low-churn access:** adding an abstraction layer does not clarify responsibility.
6. **Performance-critical projection:** data retrieved against a committed schema where extra mapping costs overhead without improving boundaries.
7. **Contract requiring breakdown visibility:** reports need itemized fee breakdowns and cannot hide them inside a single number.

Even in these cases, still verify permissions, null safety, versioning, and mutable data. “Not a smell” does not mean “zero risk.”

## 28. Common Mistakes Applying the Principle of Least Knowledge

### Mistake 1 — Counting dots and adding getters for everything

`getA().getB().getC()` turns into `getC()`, yet callers still check rules and mutate state themselves. Syntax shrank without necessarily reducing semantic dependency.

### Mistake 2 — Building a facade that forwards every method

An `EverythingFacade` knowing database, payments, addresses, shipping, and email can simply become a **Middle Man** or **Large Class**. Define interfaces around real use cases/capabilities.

### Mistake 3 — Moving all data-reading behavior into entities

Shipping fees by carrier, exchange rate, and time may belong to separate policies, not Cart. Do not build a God Object just to eliminate a chain.

### Mistake 4 — Replacing one deep access with multiple remote calls

Stepping through customer service, profile service, address service, and geography service still forces callers to know structure and can raise latency/N+1. Design queries/ports around consumer intent.

### Mistake 5 — Hiding authorization behind an interface and skipping tests

A short `quoteForCart(cartId)` does not prove callers have permission to view the cart. Auth boundaries and tenant scoping still must be verified.

### Mistake 6 — Using optional chaining and defaulting business values

`zone ?? "INNER"` can undercharge fees for missing data. Null handling must follow policy, not serve as a default workaround for Message Chains.

### Mistake 7 — Handing out an entire context just to use one capability

`AppContext` or mutable service locators widen dependencies and let one request affect another. Inject narrow collaborators or pass facts with clear lifetimes.

### Mistake 8 — Moving rules into getters with side effects

A `getCurrentQuote` getter that creates shipments or reserves stock is no longer a harmless query. Separate read decisions from write commands.

### Mistake 9 — Ignoring historical data and public contracts

Renaming fields in persistence does not allow deleting v1 event parsers or changing committed JSON responses. Use adapters/versioning when needed.

### Mistake 10 — Testing only stub interfaces, never real mappers

Presenter and policy unit tests can pass while the adapter maps `OUTER` to `INNER` incorrectly. Contract/integration tests are needed at data boundaries.

### Mistake 11 — Treating display logic and pricing logic as one responsibility

Putting VND formatting inside pricing policy forces domain edits when locales change. Keep fee decisions separate from presentation.

### Mistake 12 — Merging different policy versions because they share facts

Two v1/v2 fee rules using the same zone and tier cannot necessarily drop one version. Locked orders may require old snapshots or policies for reconciliation.

### Mistake 13 — Over-splitting interfaces into meaningless types

A small pure function does not need an abstract factory, interface, implementation, and registry. Choose an abstraction level sufficient to protect real boundaries.

### Mistake 14 — Assuming a nicely named method guarantees good design

`cart.doAllCheckoutWork()` can conceal payment, inventory, and email; inspect **contracts, side effects, and permissions**, not just names.

## 29. Practice Exercises

### Exercise A — Is a DTO chain a Law of Demeter violation?

~~~typescript
const city = response.customer.shippingAddress.city;
~~~

`response` is a DTO from a stable versioned API, used only for display.

**Hint:** Not yet evidence of a smell. This may be a committed public schema. Check null possibilities, versioning, and whether consumers make domain decisions from fields.

### Exercise B — Presenter computing fees from the graph

~~~typescript
const zone = cart.customer.profile.address.zone.code;
const tier = cart.customer.membership.tier;
const fee = computeFee(zone, tier);
~~~

Multiple presenters and workers duplicate the same rule.

**Hint:** Signal of Message Chains + Duplicate Code. Choose a shared business fee policy; presenters should receive quotes/projections instead of traversing the graph themselves.

### Exercise C — Is Hide Delegate enough?

A team replaces a long chain with `cart.getShippingZone()`, yet callers still write `if (zone === ... && tier === ...)` to decide fees.

**Hint:** Reduced structural dependency for getting zone, yet pricing rules remain scattered. Check policy ownership; directly ask `quoteForCart` or use `ShippingPricingPolicy`.

### Exercise D — Forwarding facade

`CartFacade.getCustomer()` returns the raw `Customer`; callers continue with `.profile.defaultAddress...`.

**Hint:** This can be a valueless Middle Man; the interface did not restrict knowledge. Redesign around the information/actions callers actually need.

### Exercise E — Fluent API

`query.select(...).where(...).orderBy(...).limit(...)` builds a query in a public DSL.

**Hint:** Method chaining does not equal Message Chains smell. Evaluate contracts, purity/side effects, and whether callers depend on internals of unrelated objects.

### Exercise F — Move fee into Cart?

Fees depend on carrier, zone, tenant policy, and timing. A team proposes `cart.calculateShippingFee()` to “talk to Cart.”

**Hint:** Not automatically right. Cart may not own policies/data sources. Consider facts reader + pricing policy + quote service, avoiding Large Class.

### Exercise G — Provider schema change

A carrier changes `result.data.price.amountMinor` to `quote.fee.totalMinor`. Ten presenters and workers must update.

**Hint:** Provider schema leaked out of the adapter. Map into a stable domain quote at the boundary; test all supported provider versions.

### Exercise H — Query vs. command

`getDeliveryQuote(cartId)` calls `reserveStock` and decrements inventory itself.

**Hint:** Query masks side effects. Separate preview/read from checkout/reservation commands, clarifying retries/idempotency and decision timing.

### Exercise I — Null fallback

`cart?.customer?.address?.zone ?? "INNER"`. The customer has not picked an address yet, and the system quotes INNER fees.

**Hint:** Optional chaining does not solve missing-data contracts. Returning a “cannot quote yet” state may be required instead of assigning a low-priced zone.

### Exercise J — Adding fields to a DTO

UI needs to display an itemized fee breakdown of base, surcharge, and discount. The team worries the quote interface has too many fields so it returns only total.

**Hint:** The goal is **matching consumer needs**, not fewest fields. If itemized breakdown has business meaning, design a narrow result carrying those items with a clear contract.

### Exercise K — Bypassed authorization

The presenter calls `quoteForCart({ cartId, actorId })`, yet actorId comes directly from the HTTP body and the reader skips tenant checks.

**Hint:** Narrow interfaces do not enforce permissions. Actor must come from an auth boundary; enforce permissions/tenant scoping at data access and test cross-tenant access.

### Exercise L — Historical pricing data

A reconciliation worker uses the new `ShippingPricingPolicy` to recompute fees for orders locked under an old policy.

**Hint:** Misuses the current policy. Read fee snapshots or historical policy versions, rather than forcing every query through “one shared interface” when meanings differ.

### Exercise M — One change breaks many tests

Changing `defaultAddress.geography.zone.code` to `selectedDestination.zoneId` breaks presenter, pricing, email, and adapter tests simultaneously.

**Hint:** Investigate why components that do not own the schema had to build that graph. Move mapping to the adapter, test policy with facts, and test presenter with quote views.

### Exercise N — Must a pattern always be used?

A small screen only displays `cart.totalVnd`, with no side effects and a stable contract. A team wants `CartTotalProviderFactory` because of the Principle of Least Knowledge.

**Hint:** Unnecessary. A clearly contracted public field or small pure function can be the simplest solution. Add abstractions only for real risks or change needs.

## 30. Interface and Message Chains Analysis Checklist

- [ ] I identified **which answer/action the consumer needs** before designing methods.
- [ ] I do not conclude a smell solely from dots, getters, or expression length.
- [ ] I know whether the chain reads a DTO, immutable value, builder, adapter, or domain entity.
- [ ] I distinguish **reading data**, **business decisions**, and **mutating state**.
- [ ] I traced callers, requirements, errors, and actual change history.
- [ ] I know who owns the schema, policies, permissions, and data lifecycle.
- [ ] Callers do not need deep structural knowledge just to run a simple use case.
- [ ] Interfaces are designed around **intention**, not merely forwarding getters.
- [ ] Passed data/facts have **cohesion** and do not become an `EverythingContext`.
- [ ] Places that genuinely must map schemas are isolated in adapters/readers.
- [ ] Policies stay independent of ORMs/providers/DTOs when not needed.
- [ ] I do not put pricing, email, and payments onto an entity merely because it holds data.
- [ ] Queries do not silently cause business side effects; commands have explicit write contracts.
- [ ] Access permissions and tenant isolation are enforced at appropriate boundaries.
- [ ] I checked null handling, stale state, and data-lock timing.
- [ ] I protected public APIs, events, historical data, and policy versions during schema changes.
- [ ] Presenter tests need no internal graph setup; policy tests use clean facts.
- [ ] Mapper/adapter tests verify real schemas and error cases.
- [ ] I checked performance, round-trips, and N+1 when replacing field chains with service calls.
- [ ] I avoided forwarding-only facades or pointlessly fragmented interfaces.
- [ ] After refactoring, a change in one area **ripples less to unrelated responsibilities**.

## 31. Conclusion

**The Principle of Least Knowledge is a principle for designing interfaces along responsibility boundaries, not a dot-counting rule.** Message Chains deserve investigation when a consumer must know intermediate steps, substructures, and internal rules it does not own. A schema change can then force unnecessary edits across UI, business logic, workers, and tests.

Start from **the consumer's real question or action**. If the presenter only needs the delivery fee, give it a quote interface; if the policy needs zone/tier/service, pass meaningful facts; if an adapter must read deep JSON, contain that knowledge in the adapter. Also check permissions, staleness, side effects, historical data, and performance, because short interfaces do not solve those automatically.

Refactoring succeeds when **each component needs less unrelated detail, dependencies are explicit, and responsibility-aligned changes have smaller blast radii**—even when in certain places we deliberately keep a completely valid call chain.
