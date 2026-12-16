# Analyzing Callers Coupled to Internal Structure Through Multi-Step Access

A shipping orchestration service receives an **Order** and wants the destination postal code. Instead of asking the order for the **selected shipping destination**, the service navigates **order.fulfillment.shipment.destination.postalCode**. Several other places walk that same path to check supported zones, generate shipping labels, or log events. When Order's internal model changes from **shipment.destination** to **delivery.location**, callers must be edited even though **the business rule for determining the shipping destination has not changed**.

This situation suggests the **Message Chains** code smell: the caller must know **multiple intermediate layers** to reach the data or behavior it actually needs. What is concerning is not simply a long line of code, but **dependency on internal structure** of distant objects, which increases coupling and causes data-model changes to spill outside the owner's scope.

However, a chain of dots **is not automatically a code smell**. Traversing JSON in an adapter, walking a syntax tree, using an intentionally designed fluent API, or transforming an immutable data record can be completely reasonable. This lesson belongs to the **Message Chains** chapter of the Code Smell module, focusing on how to **analyze the nature of an access path, verify change impact, and choose ways to reduce structural dependency without mechanical refactoring**.

## Learning Objectives

After this lesson, you will be able to:

1. Identify Message Chains through multi-step access paths such as **a.getB().getC().getD()** or **a.b.c.d**, and accurately describe the coupling risk they introduce.
2. Distinguish access through **collaborators/objects with distinct responsibilities** from valid operations on **plain data structures, DTOs, ASTs, or fluent APIs**.
3. Gather evidence from callers, public contracts, change history, tests, and dependency diagrams to assess whether refactoring is genuinely needed.
4. Choose where to place **semantic queries or behaviors** using Hide Delegate, Extract Function, Move Method, domain queries/selectors, or adapters.
5. Avoid cosmetic fixes such as replacing a long chain with a cascade of intermediate getters, using optional chaining to mask error states, or pulling I/O into the domain.
6. Test before and after refactoring to preserve data, error codes, side-effect ordering, and compatibility when changing access paths.

## 1. What Problem Is Message Chains?

A *message chain* appears when an object calls a second object, obtains a third object, continues to obtain a fourth object, and only then performs the intended work:

~~~typescript
const postalCode =
  order.getFulfillment()
    .getShipment()
    .getDestination()
    .getPostalCode();
~~~

In property-access form:

~~~typescript
const postalCode =
  order.fulfillment.shipment.destination.postalCode;
~~~

Both forms can create similar risks. The second line has no method calls, yet the caller still needs to know **Fulfillment contains Shipment, Shipment contains Destination, and Destination stores postalCode**.

### 1.1. Why Does the Risk Emerge?

Suppose the caller's responsibility is **scheduling delivery**. The caller needs to know the **shipping destination**, not necessarily which internal classes—**Fulfillment**, **Shipment**, and **Destination**—Order uses internally.

When a service has to understand that structure:

- **Internal representation changes leak outward:** moving a field, renaming an intermediate class, or splitting an aggregate can force many callers to change.
- **Encapsulation boundaries weaken:** callers begin depending on how Order is assembled rather than the capabilities Order publishes.
- **Responsibility scatters:** multiple callers decide “which address is the effective shipping address” on their own and risk choosing differently.
- **Null/undefined checks proliferate:** every layer might be absent, leading callers to write their own fallbacks.
- **Rule ownership becomes hard to find:** locating a calculation requires tracing through intermediate objects and external helpers.

These consequences are **hypotheses to verify**, not certainties triggered merely because one line contains three dots.

### 1.2. Relation to the Law of Demeter

The **Law of Demeter (principle of least knowledge of internal structure)** is commonly stated concisely: an object should interact primarily with **direct collaborators it is permitted to know**, rather than walking across their entire object network.

This is a **heuristic about dependency degree**, not a syntactic rule that “each line may have only one dot.” Expressions like **Math.max(a, b)** or **data.items.map(...)** contain multiple dots without necessarily being Message Chains. Conversely, getters split across lines can still create the same coupling:

~~~typescript
const fulfillment = order.getFulfillment();
const shipment = fulfillment.getShipment();
const destination = shipment.getDestination();
const postalCode = destination.getPostalCode();
~~~

**Breaking lines, adding intermediate variables, or using optional chaining does not automatically change which objects the caller must know.** To reduce coupling, you must change **the contract between components** or move decisions to the rightful owner.

## 2. Distinguishing Structural Chains from Intentional Chains

Not every call chain deserves fixing. Before diagnosing, determine **the nature of each link**.

| Access kind | Example | When is it suspicious? | When can it be reasonable? |
| --- | --- | --- | --- |
| **Traversing domain objects** | order.fulfillment.shipment.destination.postalCode | Callers outside Order must know how Order nests structures and make business decisions themselves. | Caller is an internal component of the same model across an intentionally exposed boundary. |
| **Reading DTO or JSON** | payload.data.items[0].sku | Multiple application layers depend directly on a partner's schema. | Inside an adapter/parser responsible for the data contract. |
| **Traversing a tree structure** | node.children[0].value | Non-owner callers know many unstable structural details. | Inside AST, DOM, expression, or data-tree traversal algorithms. |
| **Fluent API / Builder** | query.where(...).orderBy(...).limit(...) | Chain depends on unstable exposed internals. | Methods return a builder under an API designed for composing operations. |
| **Optional chain** | order?.customer?.profile?.email | Layers may be missing, forcing callers to guess business fallbacks. | A UI simply renders genuinely optional data. |
| **Chain through service locator** | context.services.get("x").client.send(...) | Caller depends on resolution and infrastructure details. | Technical boundary is explicitly published with a clear rationale. |
| **Immutable value record** | point.coordinates.latitude | Not a smell by itself; inspect ownership and churn. | Data has a stable schema published for reading and computation. |

**A multi-level access path may be valid in an adapter yet suspicious in a domain service.** Context matters more than syntax.

### 2.1. The Difference Between “Knowing a Value” and “Knowing the Path to a Value”

A caller may need the **shipping postal code** to invoke a carrier. That is a valid need.

However, the caller may **not need to know**:

1. That the order has a fulfillment object.
2. That fulfillment currently holds a shipment.
3. That shipment has a destination.
4. That destination stores postalCode.

The business need is one thing; the current access path is an **implementation detail**. Separating the two clarifies which **stable concept** the public API should express.

### 2.2. Testing Reasons to Change

Try two hypothetical changes:

- **Internal structural change:** Shipment is merged into Fulfillment, while the shipping address does not change. Which callers must be edited?
- **Business rule change:** the effective shipping address must come from the order snapshot rather than the customer's default address. Which places are choosing the address on their own?

If many callers outside the ownership scope must change in these two scenarios, Message Chains may have led to **structural coupling or leaked rules**. If only one adapter knows the external structure and the rest rely on a stable concept, the current model may already be sound.

## 3. Case Study: Order and the Order's Shipping Destination

We use a TypeScript example with **illustrative domain types**. Assume the system only considers home-delivery orders, and the destination is locked in **Order** at order creation time.

Current storage structure:

~~~typescript
type ShippingAddress = Readonly<{
  countryCode: string;
  postalCode: string;
  streetLine: string;
}>;

type ShipmentData = Readonly<{
  destination: ShippingAddress;
}>;

type FulfillmentData = Readonly<{
  shipment: ShipmentData;
}>;

type OrderSnapshot = Readonly<{
  orderId: string;
  fulfillment: FulfillmentData;
}>;
~~~

A shipping partner only needs **orderId, countryCode, and postalCode** to select a service zone in the example.

~~~typescript
type ShippingRequest = Readonly<{
  orderId: string;
  countryCode: string;
  postalCode: string;
}>;

interface CourierPort {
  schedule(request: ShippingRequest): Promise<string>;
}
~~~

**Note:** this is a hypothetical contract. In reality, scheduling usually requires the full address, contact details, shipping service, privacy policies, and proper area codes. We limit it to three fields to focus on **data dependency paths**. Postal code is a **string**, because it may contain leading zeros or characters depending on country regulations.

### 3.1. Before Version: Caller Traverses Three Nested Levels

~~~typescript
async function scheduleShipmentBefore(
  order: OrderSnapshot,
  courier: CourierPort
): Promise<string> {
  return courier.schedule({
    orderId: order.orderId,
    countryCode:
      order.fulfillment.shipment.destination.countryCode,
    postalCode:
      order.fulfillment.shipment.destination.postalCode
  });
}
~~~

**scheduleShipmentBefore** has a legitimate responsibility: **calling CourierPort**. Yet it currently understands:

- Order has fulfillment.
- Fulfillment has shipment.
- Shipment has destination.
- Country and postal code live inside destination.

Suppose another use case validates the delivery zone and an API mapper also reads the same chain. When **fulfillment.shipment.destination** changes to **delivery.location**, all of those places are affected **even though the final data needed has not changed**.

### 3.2. Blurred Boundaries

We can separate two responsibilities:

1. **Order/domain boundary:** which shipping destination is the order's effective destination?
2. **Application/integration boundary:** using that destination, which carrier is invoked and how is the result handled?

If we move the entire **scheduleShipmentBefore** function into Order, Order will have to know **CourierPort** and I/O operations. That is not necessarily an improvement; it can turn Message Chains into **Misplaced Behavior** or unwanted layer dependencies.

**The initial goal** should be clarifying **how to obtain stable delivery information**, while keeping scheduling in the orchestration layer.

## 4. Analyzing Dependencies Before Editing

A small diagram helps show which details the caller currently knows:

~~~mermaid
flowchart LR
  CALLER["Shipping Use Case"] --> ORDER["OrderSnapshot"]
  CALLER -. "knows shape" .-> FULL["fulfillment"]
  CALLER -. "knows shape" .-> SHIP["shipment"]
  CALLER -. "knows shape" .-> DEST["destination"]
  CALLER --> PORT["CourierPort"]
  ORDER --> FULL --> SHIP --> DEST
~~~

The path **OrderSnapshot → Fulfillment → Shipment → Destination** may be a reasonable internal model. Risk arises when **callers outside that model must navigate the entire path**.

### 4.1. Specific Questions for the Caller

- Does the caller truly need the **locked shipping address**, or the **customer's default address**?
- Does the access path belong to a **stable public contract**, or is it merely readable by coincidence because fields are public?
- Are multiple callers **selecting the same concept** via that chain, or does each caller have a different responsibility?
- If one link is renamed or split/merged, how many files outside the owning module must change?
- Does the caller supply its own fallback when **shipment/destination** is absent? Is that optional data or an invalid state?
- Are there tests verifying the exact **per-order destination**, rather than defaulting to the customer's current address?

### 4.2. Tabulating What the Caller Knows

| Detail | Does the caller need to know? | Reason |
| --- | --- | --- |
| Order identifier | Yes | Needed to reference the order when scheduling. |
| Shipping country and postal code | Yes, per the illustrative contract | CourierPort needs routing info. |
| Full address and how it is stored | Not always | Only needed if the use case/courier requires it. |
| Existence of intermediate Fulfillment layer | Usually no | Internal structure of the Order model. |
| Existence of intermediate Shipment layer | Usually no | Caller only needs the address query result. |
| Whether data comes from DB tables or events | No | Belongs to repository/adapter. |
| How valid addresses are determined | Should not be inferred at each caller | Needs a rule owner or validation boundary. |
| Specific courier SDK | Not in domain | Belongs to the port's adapter. |

Good API design typically **reduces unnecessary details**, rather than trying to hide every piece of data a consumer has good reason to use.

## 5. First Option: Extract Function with a Clear Domain Name

There is no need to immediately turn OrderSnapshot into a class. We can place a **named domain query/selector** inside the module owning Order data.

~~~typescript
type ShippingDestination = Readonly<{
  countryCode: string;
  postalCode: string;
}>;

function shippingDestinationOf(
  order: OrderSnapshot
): ShippingDestination {
  const address =
    order.fulfillment.shipment.destination;

  return Object.freeze({
    countryCode: address.countryCode,
    postalCode: address.postalCode
  });
}
~~~

Then the use case calls:

~~~typescript
async function scheduleShipmentAfter(
  order: OrderSnapshot,
  courier: CourierPort
): Promise<string> {
  const destination = shippingDestinationOf(order);

  return courier.schedule({
    orderId: order.orderId,
    countryCode: destination.countryCode,
    postalCode: destination.postalCode
  });
}
~~~

**Meaningful differences:**

- Callers no longer need to know the path through **fulfillment.shipment.destination** to determine the delivery point.
- A single place named **shippingDestinationOf** owns the structural detail.
- **CourierPort** is still invoked in the use case and is not pulled into Order.
- The returned contract is **ShippingDestination**, containing exactly the data callers need in the example.
- The result is constructed as a **new object** with primitive fields; callers do not receive mutable references to the entire internal structure.

### 5.1. Do Not Mistake Extract Function for a Coupling Silver Bullet

If **shippingDestinationOf** is declared directly inside the use case's own file while other places continue copying the old access path, the architectural gain is minimal. A locally extracted function only aids readability; it **has not yet established a stable owner**.

The coupling reduction is clearer when:

1. The query resides in the **Order-owning module** or an appropriate adapter boundary.
2. Callers needing the same semantics use that query.
3. Path details can change inside the module without forcing every caller to update.
4. Returned data is **sufficient for the use case**, without passing the entire object graph outward.

If another place still needs the full address because it has a different responsibility, a corresponding contract can exist. Do not force every caller onto the same three-field projection.

### 5.2. When Order Changes Structure, What Must Change?

For example, suppose the domain team changes the representation to:

~~~typescript
type OrderSnapshotV2 = Readonly<{
  orderId: string;
  delivery: Readonly<{
    location: ShippingAddress;
  }>;
}>;

function shippingDestinationOfV2(
  order: OrderSnapshotV2
): ShippingDestination {
  const address = order.delivery.location;

  return Object.freeze({
    countryCode: address.countryCode,
    postalCode: address.postalCode
  });
}
~~~

The two functions in this lesson are **two illustrative versions**. In a real codebase, you can replace the implementation of the same **shippingDestinationOf** inside the Order module after migrating the input type, or keep a compatibility adapter for consumers still using the old schema.

What is protected is **the ShippingDestination concept and the division of responsibilities**, not a guarantee that no caller will ever need type or import updates. If callers still depend directly on the old snapshot type for other tasks, those dependencies may still require migration.

## 6. Second Option: Hide Delegate via a Domain Object API

If the codebase organizes Order as an entity with behavior and encapsulated state, we can have Order expose a named query capability:

~~~typescript
class Order {
  private constructor(
    private readonly snapshot: OrderSnapshot
  ) {}

  static fromSnapshot(snapshot: OrderSnapshot): Order {
    // This example accepts a snapshot already validated at the boundary.
    return new Order(snapshot);
  }

  get id(): string {
    return this.snapshot.orderId;
  }

  shippingDestination(): ShippingDestination {
    const address =
      this.snapshot.fulfillment.shipment.destination;

    return Object.freeze({
      countryCode: address.countryCode,
      postalCode: address.postalCode
    });
  }
}
~~~

The use case only knows:

~~~typescript
async function scheduleWithDomainOrder(
  order: Order,
  courier: CourierPort
): Promise<string> {
  const destination = order.shippingDestination();

  return courier.schedule({
    orderId: order.id,
    countryCode: destination.countryCode,
    postalCode: destination.postalCode
  });
}
~~~

**Hide Delegate** here does not require creating **getShipment()**, **getDestination()**, and **getPostalCode()** step by step. We publish a **business-meaningful capability**: “the order's shipping destination.”

**Example limitation:** **Order.fromSnapshot** assumes the data is already validated; it performs neither a deep clone nor runtime type validation. A real system needs a trustworthy creation/rehydration boundary checking required fields and address rules. If the snapshot could be mutated through an external alias, copy/freeze it or design appropriate state storage. Do not assume a private constructor guarantees runtime immutability.

### 6.1. Define Semantic APIs Instead of Adding a New Getter Chain

The two approaches below differ:

~~~typescript
// Approach A: caller still walks through multiple structures.
order.getFulfillment()
  .getShipment()
  .getDestination()
  .getPostalCode();

// Approach B: caller asks directly for the concept it needs.
order.shippingDestination().postalCode;
~~~

Approach B spares callers from knowing **Fulfillment/Shipment**. However, if every field gets wrapped in a method:

~~~typescript
order.getShippingCountryCode();
order.getShippingPostalCode();
order.getShippingStreetLine();
order.getShippingCity();
order.getShippingRegion();
~~~

and the class merely forwards dozens of getters, **Middle Man** risk may arise. A clearly named immutable **ShippingDestination** usually fits better than wrapping every primitive without a separate reason.

### 6.2. Should the Method Live on Order or a Policy?

If data **that Order truly owns** is needed, **order.shippingDestination()** can be a reasonable API.

If the question is **“Is this order eligible for cross-border delivery?”**, the answer may depend on **origin warehouse country**, shipping regulations, and carrier policies—not only Order's data. A **ShippingEligibilityPolicy** receiving OrderDestination and verified origin information may fit better. Do not force every calculation reading Order data into an Order method just to eliminate dots.

## 7. Message Chains and Tell, Don't Ask

The **Tell, Don't Ask** principle encourages asking an object to **perform behavior it is responsible for**, rather than pulling out all of its state and making decisions on its behalf.

A suspicious example:

~~~typescript
function cancelIfNotPaid(order: MutableOrder): void {
  if (order.payment.status === "UNPAID") {
    order.status = "CANCELLED";
  }
}
~~~

If **Order** owns the confirmation/cancellation lifecycle and payment conditions, callers reading status and mutating state directly easily break invariants. An API such as **order.cancelIfEligible()** or **order.requestCancellation(...)** can protect meaning better.

However, **do not turn Tell, Don't Ask into “every query must be a method on an entity.”** Presenters need to read data for display; serializers need to read DTOs; a domain policy may need facts from multiple aggregates. In such cases, querying data via a **well-contracted projection** and deciding at the rightful owner remains reasonable.

### 7.1. Questions to Distinguish Queries from Decisions

- Does the caller only need **to know a value** to call another port?
- Or is the caller **making validity decisions on behalf of the data owner**?
- Can the rule change without changing the data structure?
- Would moving the decision into Order force Order to know external infrastructure, APIs, or policies?

If the caller is orchestrating I/O, it is usually better to **keep orchestration in the application service** and move only intrinsic semantic parts into the domain.

## 8. Why Optional Chaining Cannot Remove Message Chains

A common quick fix:

~~~typescript
const postalCode =
  order?.fulfillment?.shipment?.destination?.postalCode;
~~~

This expression avoids some property access errors on **null/undefined**, yet the caller still knows **the exact nested layers**. Replacing **shipment.destination** with **delivery.location** requires editing the same chain.

It also raises a new question: **what does postalCode being undefined mean?**

- Is the order **PICKUP** rather than home delivery?
- Was delivery data not loaded yet?
- Is the database snapshot missing a required field?
- Has the order not reached the stage with a destination?
- Did an external API omit postal codes for a certain country?

Those cases have **different business handling** and should not be collapsed into a single default fallback.

### 8.1. Implicit Fallbacks Can Hide Invalid Data

~~~typescript
const code =
  order?.fulfillment?.shipment?.destination?.postalCode
  ?? "00000";
~~~

If **"00000"** is not a valid contract value for a legitimate case, defaulting to it can send a delivery request to the wrong zone. **Not knowing an address** is not equivalent to **an address with code 00000**.

If a destination is mandatory, the parser or constructor must reject missing input. If certain order types lack an address, use a **discriminated state type** so callers know which kind they are handling.

### 8.2. A Nullable Field Is Sometimes Completely Reasonable

A summary page might render **customer?.profile?.middleName** because a middle name is genuinely optional. If the UI simply needs to display optional data, optional chaining can be clear without adding extra layers or forwarding methods.

**Distinction:** null checks at data boundaries or on truly optional values are not a problem; many null checks trying to guess **internal structure or lifecycle** signal a need to review the model.

## 9. Message Chains Through Phase-Dependent State

Some message chains grow long because code walks through data that may not exist yet:

~~~typescript
session.checkout.quote.shipping.destination.postalCode
~~~

If **checkout** has phases **DRAFT**, **QUOTED**, and **RESERVED**, the access chain may be invalid before a quote exists. Then the problem is not only Message Chains, but also **Temporary Field** or an **unclear state model**.

### 9.1. Representing Phases with Required Data

~~~typescript
type DraftState = Readonly<{
  kind: "DRAFT";
  orderId: string;
}>;

type QuotedState = Readonly<{
  kind: "QUOTED";
  orderId: string;
  destination: ShippingDestination;
}>;

type CheckoutState = DraftState | QuotedState;
~~~

A function requiring **QuotedState** can use the destination without walking through potentially missing layers:

~~~typescript
function quoteDestination(
  state: QuotedState
): ShippingDestination {
  return state.destination;
}
~~~

In type-checked code, **DraftState** does not match this signature. However, JSON/DB data still needs a runtime parser; TypeScript unions do not automatically prevent fake data or unsafe casts.

### 9.2. Do Not Add an Intermediate Function Just to Wrap Null Checks

If the real issue is “DRAFT has no destination yet,” creating **session.getShippingPostalCode()** that returns **undefined** does not clarify the precondition. Better designs may be **phase transitions** or **functions accepting only QuotedState**, depending on the domain model.

### 9.3. Do Not Introduce State Classes When the Problem Is Simply Normal Nested Data

If a DTO is completely stable and always carries an address, creating four state classes just to shorten an access path can be **Premature Generalization**. Choose the least complex structure that protects the required responsibilities.

## 10. When Data Comes from an API or Database: Put Navigation in the Adapter

Suppose a shipping partner returns:

~~~json
{
  "payload": {
    "shipment": {
      "destination": {
        "country": "VN",
        "zip": "00500"
      }
    }
  }
}
~~~

The partner has the right to change structure per contract version. The **adapter** is the logical place to know the **payload.shipment.destination.zip** path. What is suspicious is letting this path appear across multiple domain services and use cases.

### 10.1. Small Parser Validating Data Instead of Casting

~~~typescript
function objectRecord(value: unknown): Record<string, unknown> {
  if (typeof value !== "object" || value === null ||
      Array.isArray(value)) {
    throw new Error("INVALID_OBJECT");
  }
  return value as Record<string, unknown>;
}

function nonBlankString(value: unknown, name: string): string {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error("INVALID_" + name);
  }
  return value;
}

function parsePartnerDestination(
  raw: unknown
): ShippingDestination {
  const root = objectRecord(raw);
  const payload = objectRecord(root.payload);
  const shipment = objectRecord(payload.shipment);
  const destination = objectRecord(shipment.destination);

  return Object.freeze({
    countryCode: nonBlankString(
      destination.country,
      "COUNTRY_CODE"
    ),
    postalCode: nonBlankString(
      destination.zip,
      "POSTAL_CODE"
    )
  });
}
~~~

This parser **knows multi-level structure** because its job is **translating an external contract into an internal data type**. That can be a **well-placed** dependency. Do not move the parser into the Order domain if doing so makes Order aware of a specific partner's **payload**, **shipment**, or **zip** fields.

### 10.2. What If the API Changes Structure?

Only the adapter needs to know the changed details; consumers receiving **ShippingDestination** still rely on countryCode/postalCode per the internal contract. When the system runs V1 and V2 concurrently, two parsers or a version selector with explicit rules may be needed, without forcing the domain to know both schemas.

### 10.3. Avoid Letting Raw Data Leak Across Layers

~~~typescript
// Easily couples multiple callers to the external API:
function regionFromRawPartnerResponse(raw: any): string {
  return raw.payload.shipment.destination.zip;
}
~~~

Using **any** can hide missing-field errors until runtime. If many places receive raw data, each place may interpret zip differently. Parsing at the boundary makes error boundaries and data semantics easier to verify.

**Note:** the parser above only checks non-blank strings; it does not validate whether a country is supported or whether a postal code matches country rules. Those conditions belong to confirmed system contracts or policies and must not be invented during a Message Chains refactoring.

## 11. Cases Where Long Chains Are Worth Keeping

### 11.1. Fluent APIs Designed for Composing Steps

~~~typescript
const query = db
  .selectFrom("orders")
  .where("status", "=", "OPEN")
  .orderBy("created_at", "desc")
  .limit(50);
~~~

This is a **fluent API**: each call expresses a query-building step, not callers walking across internal objects of an aggregate. If the API is stably designed and readers understand each step, the chain can be very readable.

You should not create **db.buildMyOpenOrdersQuery()** for every single variant merely because a line has multiple dots. A reused business query may deserve naming, but the reason is **shared query policy**, not dot count.

### 11.2. Tree Traversal, ASTs, and Data Structures

~~~typescript
type ExpressionNode = Readonly<{
  kind: string;
  children: ReadonlyArray<ExpressionNode>;
}>;
~~~

A parsing algorithm may traverse **children** across many levels. If its actual job is **traversing a tree structure**, knowing the tree's shape is reasonable. Still, when external consumers must walk an AST themselves to obtain a stable concept, a named **visitor/query** can reduce coupling.

### 11.3. DTOs or Report Export Data

A renderer may read **report.sections[0].totals.netVnd** because the report schema is its contract. If the renderer and schema are managed together, direct access can be simpler than layers of forwarding classes.

Check **ownership and change lifecycle**: read-only published data may be intentionally structured for caller navigation. Judge this differently from callers secretly manipulating an entity's internal state.

### 11.4. Plain Values with Stable Structure

~~~typescript
type Coordinate = Readonly<{
  latitude: number;
  longitude: number;
}>;

type GeoPoint = Readonly<{
  coordinate: Coordinate;
}>;
~~~

**point.coordinate.latitude** is not inherently an encapsulation violation if this is a plain data model with a published schema. Creating **point.getLatitude()** just to shorten the path can add indirection without improving meaning.

### 11.5. When a Chain Belongs to a Public API

A library may already publish **client.orders.v2.create(...)** as an intentional navigation API. Changing it purely to obey a mechanical reading of the Law of Demeter can cause unnecessary breaking changes.

## 12. Hide Delegate, Move Method, or a Projection?

Three techniques are commonly suggested, none universally right.

| Situation | Appropriate choice | Limitation |
| --- | --- | --- |
| Callers need a **named capability** of Order without knowing the access path. | **Hide Delegate**: order.shippingDestination(). | If every field gets a wrapper, risks becoming Middle Man. |
| Multiple callers interpret the same internal rule of Order themselves. | **Move Method** or behavior in the Order module. | Do not pull database, notifications, or HTTP into the domain. |
| Codebase uses immutable records and pure functions. | **Domain query/selector** like shippingDestinationOf(order). | Place in the owning module; do not extract only inside the caller. |
| Callers need a stable group of data. | **Projection/Parameter Object** such as ShippingDestination. | Do not return the whole object graph just to avoid adding a type. |
| Multiple places know external JSON/DB structure. | **Adapter/Mapper** at the integration boundary. | Do not let the domain learn partner schemas. |
| Caller needs an algorithm using data from multiple sources. | **Domain Policy/Application Service** with explicit inputs. | Do not force one entity to carry cross-aggregate business rules. |
| Chain is solely a fluent API or responsible tree traversal. | **Keep as-is** when no risk is confirmed. | Still need tests and public contract management. |

### 12.1. “Move Method” Can Pick the Wrong Owner

Suppose a service must determine **which carrier is cheapest** given quotes from multiple partners. The method might read **order.fulfillment.shipment.destination** and **courierQuotes**.

Moving the quote-fetching and partner-selection logic into **Order** because it reads Order's address creates unnecessary dependencies on partner APIs. Better:

1. Order or the Order module provides **ShippingDestination**.
2. Application service fetches quotes through ports.
3. Partner-selection policy receives quote data and required criteria.
4. Application service orchestrates dispatch commands and persistence.

**Move the behavior that belongs to Order, not necessarily the entire use case.**

### 12.2. “Extract Function” Inside the Caller Can Still Leak Structure

~~~typescript
function getPostalCode(order: OrderSnapshot): string {
  return order.fulfillment.shipment.destination.postalCode;
}
~~~

If this is a private helper inside **ShippingUseCase**, and another service has its own similar helper, we merely **changed the form of duplication**. Check whether the query belongs in the Order module or an adapter, and whether a more meaningful projection than a bare string is warranted.

### 12.3. “Introduce Parameter Object” Does Not Fix Everything

A named **ShippingDestination** object is better than passing two unlabeled strings. Yet if callers must still navigate Order themselves to construct it in many places, **structural knowledge remains scattered**. Establish who owns building the projection and validating it.

## 13. Do Not Expose New Dependencies When Shortening Old Chains

A failed refactoring can reduce dot count while introducing new dependencies.

### 13.1. Over-Moving Example

~~~typescript
class OrderWithCourier {
  async scheduleShipment(courier: CourierPort): Promise<string> {
    // Now the entity must directly orchestrate infrastructure.
    throw new Error("Implementation intentionally omitted");
  }
}
~~~

This might fit in a specific architecture if Order were truly an orchestration service boundary, but for a **domain entity** representing order data/state, network operations usually should not be pulled in simply in the name of “Tell, Don't Ask.”

### 13.2. Comparing Dependencies Before and After

~~~mermaid
flowchart TD
  subgraph Risk["Initial Risk"]
    SC["Shipping Use Case"] -. "knows each link" .-> SN["Order/Fulfillment/Shipment/Destination"]
    SC --> CP["CourierPort"]
  end
  subgraph Preferred["An Appropriate Split"]
    AC["Shipping Use Case"] --> PQ["Order domain query / API"]
    PQ --> OI["Order internal structure"]
    AC --> CO["CourierPort"]
  end
~~~

The coupling-reduction direction is **keeping dependencies pointed at meaningful contracts**, rather than moving I/O dependencies along with the refactored method.

### 13.3. Four Things to Measure After the Change

- **How many callers outside the module still know the internal structure?**
- **Does changing the address storage path still force multiple services to edit?**
- **Did we have to add dozens of getters/setters so callers could keep their old habits?**
- **Did the domain start importing SDKs, repositories, presenters, or use cases?**

If **a.b.c.d** was merely replaced with **a.getD()** while every call site still interprets D using the same rule, examine whether responsibilities genuinely improved.

## 14. Before–After Testing: Accurate Data and Stable Side Effects

In the example, the **ShippingRequest** contract has three fields. Tests must protect **postal codes as strings**, the order's own destination, and the number of CourierPort calls.

### 14.1. Independent Expected Table

| ID | Order ID | Country | Postal code | Expected ShippingRequest |
| --- | --- | --- | --- | --- |
| A | O-101 | VN | 00500 | O-101 / VN / 00500 |
| B | O-102 | US | 02108 | O-102 / US / 02108 |
| C | O-103 | JP | 100-0001 | O-103 / JP / 100-0001 |

These values are **illustrative fixtures**, not claims that specific postal codes are valid for all service types. Expected outputs are written from the **input/output contract**, not generated by calling the new implementation, to prevent self-confirming tests.

### 14.2. Testing Outputs and Port Invocations

~~~typescript
function orderFixture(
  orderId: string,
  countryCode: string,
  postalCode: string
): OrderSnapshot {
  return {
    orderId,
    fulfillment: {
      shipment: {
        destination: {
          countryCode,
          postalCode,
          streetLine: "Example"
        }
      }
    }
  };
}

describe("shipping request mapping", () => {
  const cases = [
    ["O-101", "VN", "00500"],
    ["O-102", "US", "02108"],
    ["O-103", "JP", "100-0001"]
  ] as const;

  for (const [orderId, countryCode, postalCode] of cases) {
    it("preserves destination for " + orderId, async () => {
      const capturedBefore: ShippingRequest[] = [];
      const courierBefore: CourierPort = {
        schedule: async request => {
          capturedBefore.push(request);
          return "SCHEDULE-1";
        }
      };

      const capturedAfter: ShippingRequest[] = [];
      const courierAfter: CourierPort = {
        schedule: async request => {
          capturedAfter.push(request);
          return "SCHEDULE-1";
        }
      };

      const order = orderFixture(
        orderId,
        countryCode,
        postalCode
      );

      const oldResult = await scheduleShipmentBefore(
        order,
        courierBefore
      );

      const newResult = await scheduleShipmentAfter(
        order,
        courierAfter
      );

      const expected: ShippingRequest = {
        orderId,
        countryCode,
        postalCode
      };

      expect(oldResult).toBe("SCHEDULE-1");
      expect(newResult).toBe("SCHEDULE-1");
      expect(capturedBefore).toEqual([expected]);
      expect(capturedAfter).toEqual([expected]);
    });
  }
});
~~~

Tests in Jest/Vitest style. They verify:

- **Port return value** is unchanged.
- **CourierPort is called once** in each version.
- Postal code **stays a string and preserves leading zeros**, rather than being converted to a number.
- Input received by the adapter is meaningful, validated data.

**Comparing newResult to oldResult alone is insufficient**: both could send the wrong country or postal code. Therefore, the test also includes an **independent expected value**.

### 14.3. Testing the Domain Query

~~~typescript
it("projects the shipping destination without exposing the graph", () => {
  const order = orderFixture("O-104", "VN", "00500");

  const destination = shippingDestinationOf(order);

  expect(destination).toEqual({
    countryCode: "VN",
    postalCode: "00500"
  });

  expect(Object.keys(destination).sort()).toEqual([
    "countryCode",
    "postalCode"
  ]);
});
~~~

If Order's implementation changes later, this test still protects the **ShippingDestination contract**, while snapshot/mapper detail tests stay in the module responsible for data. There is no need to test private helpers step-by-step if they are not part of the contract.

### 14.4. Testing the Adapter for External Data

~~~typescript
describe("partner destination parser", () => {
  it("extracts a valid destination", () => {
    expect(parsePartnerDestination({
      payload: {
        shipment: {
          destination: {
            country: "VN",
            zip: "00500"
          }
        }
      }
    })).toEqual({
      countryCode: "VN",
      postalCode: "00500"
    });
  });

  it("rejects missing required structure", () => {
    expect(() => parsePartnerDestination({
      payload: {}
    })).toThrow("INVALID_OBJECT");
  });

  it("rejects a blank postal code", () => {
    expect(() => parsePartnerDestination({
      payload: {
        shipment: {
          destination: {
            country: "VN",
            zip: " "
          }
        }
      }
    })).toThrow("INVALID_POSTAL_CODE");
  });
});
~~~

**Parser** tests can differ from **domain query** tests because their responsibilities differ. Separating the two boundaries makes external data errors easy to catch without coupling every caller to partner field names.

## 15. Preserving Errors When Changing Access Paths

A deep chain can throw **TypeError** if a layer is missing. Good refactoring may want to replace that with a clear business error, yet we must distinguish:

- **Behavior-preserving refactoring:** valid inputs and published contracts must produce equivalent outcomes.
- **Bug fixing / stricter validation:** missing or mistyped data rejected with a new error code must be treated as an intentional change.
- **Input contract changes:** callers start passing a new Order or different DTO, potentially requiring adapters and compatibility plans.

For example, if an old API returned **null** when no address existed, changing it to **throw** can break clients. Replacing runtime errors with domain errors must not be equated with a non-breaking structural change.

### 15.1. Missing Input Should Not Become a Fake Default

~~~typescript
function shippingPostalOrUnknown(
  order: Partial<OrderSnapshot>
): string {
  // Illustrates a dangerous idea only:
  return order.fulfillment?.shipment?.destination?.postalCode
    ?? "UNKNOWN";
}
~~~

If **UNKNOWN** is sent into the delivery system as a valid postal code, the application may generate bad requests. Return a **Result**, a non-home-delivery state type, or a specified error, depending on the true business semantics.

### 15.2. When Both Pickup and Home Delivery Exist

If an Order can be **PICKUP** or **HOME**, a clearer model is:

~~~typescript
type FulfillmentChoice =
  | Readonly<{
      kind: "PICKUP";
      storeId: string;
    }>
  | Readonly<{
      kind: "HOME";
      destination: ShippingDestination;
    }>;

function homeDestination(
  fulfillment: FulfillmentChoice
): ShippingDestination | null {
  return fulfillment.kind === "HOME"
    ? fulfillment.destination
    : null;
}
~~~

Here **null** has clear meaning: **PICKUP has no home delivery address**. A use case handling only HOME can accept the HOME type directly so no null check is required. A use case handling both must branch on **kind**.

**Reducing Message Chains** does not mean hiding the business distinction between pickup and home delivery.

## 16. Diagnostic Signals: Length Is Not the Only Measure

Useful signals include:

| Signal | Why useful | Limitation |
| --- | --- | --- |
| **Access chain depth** | Suggests callers may know multiple layers. | Fluent APIs, DTOs, and ASTs can legitimately be deep. |
| **Number of callers using the same path** | Shows blast radius when structure changes. | For stable public contracts, many consumers are normal. |
| **Modules outside owner knowing nested details** | Assesses structural leakage across boundaries. | Intentional dependencies may still be acceptable. |
| **Churn when changing a link** | Measures cost of cascading edits. | A genuine business change may validly span layers. |
| **Fallbacks/null checks along the path** | Suggests unclear state or optional semantics. | Boundary validation may be appropriate responsibility. |
| **Places independently selecting the same concept** | Suggests scattered policy. | Two use cases may need two different address types. |
| **Exposure of mutable state** | Callers could mutate intermediate objects and break invariants. | Immutable data published for reading differs from mutable entities. |
| **Difficulty testing decisions** | Many mocks needed to walk a chain may signal coupling. | Some integration tests require real collaborators. |
| **New dependencies after refactoring** | Detects moving methods creating wrong-layer coupling. | Adding a properly owned type/value object may be reasonable. |

**There is no mandatory threshold** like “three dots is a smell” or “chains longer than four methods must Move Method.” Use metrics to **ask questions**, alongside ownership and change history.

### 16.1. A Change-Impact Experiment

Write a hypothesis: **Order changes how destination is stored, while scheduling requirements remain unchanged**.

List the files expected to change:

- If ten use cases and screens must change merely to swap **fulfillment.shipment.destination** for **delivery.location**, structural coupling is likely present.
- If only the **Order module** and one mapper must change, while services calling **shippingDestination()** or **shippingDestinationOf()** stay untouched, the boundary has proven its value.
- If all ten places genuinely have **new distinct business requirements**, do not label every edit Shotgun Surgery.

File counts only carry meaning when you know **why** each file had to change.

## 17. Fixes That Easily Create New Smells

### 17.1. Creating an intermediate class for every link

~~~typescript
const postal = order
  .getOrderFacade()
  .getFulfillmentFacade()
  .getShipmentFacade()
  .getDestinationFacade()
  .getPostalCode();
~~~

Class count increases while callers still traverse a long chain; navigation grows even more complex. If the facades merely forward calls, **Middle Man** can appear.

**How to avoid:** expose a capability or projection matching **the concept the caller needs**, rather than adding wrappers to mirror every step.

### 17.2. Creating a method named overly specifically for one consumer

For example, **order.getPostalCodeForCourierXTemplateY()** forces the domain to know a partner's template version details. A neutral **ShippingDestination** can be better; formatting for Courier X belongs in the adapter.

**How to avoid:** name domain APIs after **stable domain semantics**, and name adapters after external contracts.

### 17.3. Pulling I/O into entities during Move Method

Order starts importing CourierClient or calling HTTP directly just because a service reads several Order fields. This shortens one chain line while introducing **infrastructure dependencies**.

**How to avoid:** move data queries/intrinsic behavior into the domain; keep courier calls in application/adapter layers.

### 17.4. Using optional chaining to mask modeling errors

Many **?.** chains and **?? default** expressions can turn invalid states into seemingly valid data. If a destination is mandatory for home delivery, validate at the boundary and use types expressing that requirement.

### 17.5. Creating “CommonUtils” holding every access path

A **DomainUtils** file containing **getOrderPostal**, **getCustomerEmail**, **getPaymentStatus**, and dozens of other helpers can blur responsibility. Even if chains shrink at callers, structural knowledge accumulates in a place without conceptual ownership.

**How to avoid:** group queries by the responsible domain or adapter, not by the fact that they are all “getters.”

### 17.6. Replacing a chain with a getter returning an internal mutable object

~~~typescript
// Dangerous if callers can mutate destination inside Order.
const destination = order.getInternalDestination();
destination.postalCode = "00000";
~~~

A getter may shorten the chain while breaking encapsulation if it returns a mutable reference. Consider value objects, defensive snapshots, or guarded behavior APIs. TypeScript's **Readonly** is static type protection and does not stop JavaScript aliases from mutating data.

### 17.7. Merging queries with the same shape but different semantics

**Shipping address at order placement**, **customer's current default address**, and **billing address** may all contain postalCode/countryCode yet have **different ownership and lifecycles**.

Merging them into an ambiguous **getAddress()** can cause callers to receive the wrong data. Name them by purpose and specification.

### 17.8. Caching with the wrong lifetime

A service caches **lastDestination** to avoid walking the chain, then reuses it for another request. The result can be the previous order's address.

**How to avoid:** use explicit stateful queries, per-request context, properly keyed/invalidated caches, or avoid caching until needed.

### 17.9. Building a generic deep accessor to hide all structures

A helper like **getPath(order, "fulfillment.shipment.destination.postalCode")** does not reduce coupling: the path string remains internal structure at the caller, now also stripped of type checking.

**How to avoid:** use **named queries with clear contracts**, rather than turning access paths into strings to avoid refactoring.

### 17.10. Changing structure and rules at the same time

While switching to shippingDestinationOf, the author simultaneously changes address selection from **the order's address** to **the customer's current default address**. Tests checking matching addresses still pass.

**How to avoid:** test cases where data **differs by source and time**, separating policy changes from hiding access paths.

## 18. Safe Refactoring Workflow

### Step 1 — Record the suspicious access path

For example: **order.fulfillment.shipment.destination.postalCode** appears in the shipping use case, zone filter, and mapper.

Do not decide immediately just because the path is long. Record **what each caller wants to achieve**, not merely the copied chain.

### Step 2 — Identify owners and boundaries

Who owns Order? Is **Fulfillment/Shipment** an internal detail, a published DTO, or an integration model? If it is an external schema, the adapter may be the right place to navigate. If it is a domain entity, avoid forcing use cases to know deep structure.

### Step 3 — Map dependencies

Find sites accessing the same path, places performing their own null checks, places using the result to make decisions, and places performing side effects. Note cascading change risks and modules coupled to the structure.

### Step 4 — State the stable meaning of the data

In the example, that is the **Order's ShippingDestination**, not “the postalCode field at the fourth level.” Identify the fields callers actually need, their lifecycle, and how they differ from the customer's current address.

### Step 5 — Write tests and an expected table

Include tests with postal codes **having leading zeros**, multiple countries, missing required data, and the CourierPort call contract. Protect exact call counts, error codes, and side-effect ordering if part of the contract.

### Step 6 — Try the smallest change

Start with a **named domain query/selector** or a **shippingDestination()** method if that fits the architecture. No need to build a new hierarchy just to replace one access path.

### Step 7 — Migrate callers with the same need

Callers needing the **order's shipping destination** switch to the new API. Presenters or adapters with different responsibilities can continue using their own data contracts.

### Step 8 — Preserve compatibility if external consumers exist

If the old snapshot or getter belongs to a public API, do not delete it immediately. Keep a time-bounded adapter/wrapper, measure usage, and publish a migration plan. If it is strictly private implementation, the change scope can be smaller.

### Step 9 — Inspect the dependency graph after refactoring

Check whether Order imports CourierPort, logger, database, or presenters; whether queries live in the right module; whether forwarding-only classes appeared; and whether mutable references leaked.

### Step 10 — Re-measure with a hypothetical change

Simulate moving **shipment.destination** to a different structure. How many callers outside the module must change? When address policy changes, is there a single decision point? If benefits are unclear or the new abstraction makes code harder, consider keeping the access path at a reasonable boundary.

## 19. Relationship to Other Code Smells

| Code smell | Relationship to Message Chains |
| --- | --- |
| **Feature Envy** | Caller digs into another object's data and executes many of that object's own rules itself. |
| **Misplaced Behavior** | Logic belonging to Order may sit in ShippingUseCase; however, orchestration I/O should stay in the use case. |
| **Shotgun Surgery** | Changing one level of Order forces edits across many callers outside the owning module. |
| **Middle Man** | Overusing Hide Delegate can create many forwarding-only methods. |
| **Data Class** | A model exposing many fields can tempt callers to infer state and rules; however, DTOs/immutable records are not inherently wrong. |
| **Temporary Field** | A chain has many nullable segments because data exists only in one phase. |
| **Primitive Obsession** | A semantically rich address or zone code is passed around as an untyped/unclear string. |
| **Duplicate Code** | Multiple callers copy the same access path and the same fallback/validation. |
| **Large Class** | Pulling all data-reading behavior into Order can bloat the entity with UI, integration, and policies. |
| **Premature Generalization** | Building a generic navigation framework for a simple access path adds premature complexity. |

**These are hypotheses, not automatic diagnoses.** A change that reduces Message Chains can increase Middle Man or Misplaced Behavior if responsibilities are not clarified.

## 20. Situational Exercises

### Exercise A — Order structure change forces edits in ten services

Ten use cases read **order.fulfillment.shipment.destination.postalCode**. The domain team is preparing to change to **order.delivery.location.postalCode**, while destination semantics stay the same.

**Analysis approach:** Strong signal of structural coupling. Propose a named query/domain API **shippingDestination** at the Order owner, test results, and migrate callers sharing the same need. Do not move courier/network calls into Order.

### Exercise B — Parser reading multi-level JSON

A V1 adapter extracts **payload.shipment.destination.zip** from an external response, validates required fields, and returns **ShippingDestination**.

**Analysis approach:** The chain lives in the right place responsible for schema translation. Not necessarily a smell. Just ensure remaining services do not depend directly on the V1 path and the adapter's contract tests are clear.

### Exercise C — Library builder chain

A query builder writes **select().where().orderBy().limit()**. A reviewer wants a wrapper so only one dot remains.

**Analysis approach:** A fluent chain may be an intentional public API; dots are not the criterion. Extract a query only if there is a reused policy or genuine complexity.

### Exercise D — Optional chaining returning a fake code

A use case uses **order?.delivery?.address?.postalCode ?? "00000"** and calls the courier, even though home-delivery orders require an address.

**Analysis approach:** Optional chaining does not solve missing-data contracts. Parsers/constructors must protect required fields and handle invalid states with appropriate errors, avoiding fake codes unless approved by the business.

### Exercise E — Getter returning a mutable reference

**order.getDeliveryAddress()** returns an internal object with a public **postalCode**. Callers mutate the code directly, bypassing validation.

**Analysis approach:** Shorter access path, worse encapsulation. Needs defensive projection/snapshot, value object, or guarded update behavior, depending on ownership.

### Exercise F — A domain policy needs data from two aggregates

A rule determining cross-border delivery depends on **warehouse origin** and **shipping destination**. Someone wants to put all logic in Order just because Order holds destination.

**Analysis approach:** If Order does not own warehouse origin and regional policy, a domain policy receiving both facts may be the right place. Do not pull StoreRepository into Order just to eliminate a call chain.

### Exercise G — Three different address types

Order has **shippingDestination**, Customer has **defaultAddress**, and Invoice has **billingAddress**. A shared helper **getPostalCode(object)** tries to return the postal code for all three.

**Analysis approach:** Identical field structure does not mean identical semantics. Keep names aligned with roles and lifecycles, avoiding conflating sources of truth.

### Exercise H — Extracted function still in the wrong module

A developer turns a long chain into **getPostalCode(order)** but places separate helpers in five services. When Order's structure changes, all five helpers still require edits.

**Analysis approach:** Extract Function improves local readability without reducing cross-module coupling. A single owner is needed for queries sharing the same semantics.

### Exercise I — Removing a chain by pulling an SDK into the entity

The old service called **order.delivery.address** and then CourierSDK. After refactoring, **Order.scheduleViaCourierSdk()** makes network calls directly.

**Analysis approach:** May shorten the access path while introducing infrastructure coupling in the domain. Keep Order supplying facts/internal transitions; let the application service handle I/O, transactions, and retries.

### Exercise J — Traversing an AST in a compiler

A compiler algorithm walks **node.children[i].children[j]** extensively because it analyzes tree structure.

**Analysis approach:** That may be a legitimate responsibility. Evaluate whether a traversal API/visitor reduces duplicated logic, rather than mechanically applying Hide Delegate.

### Exercise K — Chain in a published public API

An SDK exposes **client.orders.v2.create(...)** and many external parties use it. The team wants to shorten it to **client.createOrder(...)** and delete the old API immediately.

**Analysis approach:** Check compatibility contracts. An intentionally designed public API chain is not automatically a smell; if adding a new API, apply deprecation/versioning and check consumers.

### Exercise L — Refactoring changes address source

Before refactoring, the courier used the address locked on Order; after refactoring, **shippingDestinationOf** reads the customer's current default address.

**Analysis approach:** This is a semantic change, not merely hiding structure. Test scenarios where the two addresses differ, confirm the source of truth, and separate business decisions from structural refactoring.

## 21. Code Review Checklist

Before proposing to change a Message Chain, answer:

- **Boundary:** is the chain inside an adapter/algorithm authorized to know the schema, or in a caller outside the owner?
- **Semantics:** what fact does the caller truly want to know or what behavior does it want to perform?
- **Stability:** is the path a public contract or an internal detail liable to change?
- **Dependencies:** how many modules outside the owner know the intermediate layers?
- **Rules:** is the caller only reading data or making decisions belonging to another object?
- **Nulls:** is a missing link a valid case, an unready state, or erroneous data?
- **Encapsulation:** does the new API expose mutable references or require adding setters?
- **Owner:** should the query/method live in the domain, pure-function module, adapter, presenter, or policy?
- **New dependencies:** does moving behavior bring repositories, SDKs, HTTP, UI, or import cycles into the domain?
- **Duplication:** do those callers genuinely need the exact same projection/source of truth?
- **Tests:** are there independent expected results, boundary values, string postal codes, errors, and side effects?
- **Compatibility:** do external consumers depend on the old schema/path/getters?
- **Effectiveness:** would an internal structural change still ripple to multiple use cases?

A pull request review comment might read:

> **Symptom:** multiple use cases access **order.fulfillment.shipment.destination** to get countryCode/postalCode, even though they only need the order's delivery destination.  
> **Risk:** changing Order storage details forces caller edits; some places choose addresses and fallbacks inconsistently.  
> **Proposed scope:** add **shippingDestinationOf(order)** in the Order module (or **order.shippingDestination()** if using behavioral entities), returning **ShippingDestination** with the needed data.  
> **Unchanged scope:** ShippingUseCase still calls CourierPort; the adapter still owns external schema and provider validation.  
> **Verification:** test VN/US/JP fixtures with postal codes preserving leading zeros, compare before–after requests, and verify the port is called once; test parser errors at the boundary.  
> **Design constraints:** do not return mutable references, do not add getters for every link, do not pull CourierSDK into Order.  
> **Success criterion:** when **Shipment → Delivery** changes internally, use cases do not need to re-walk the structure to find the destination.

## Conclusion

**Message Chains** are suspicious when **a caller must understand multiple internal structural layers of another object** to retrieve a fact or perform a decision it does not truly own. The risk lies in **coupling and cascading changes**, not in the number of dots in an expression. Intentionally designed chains in fluent APIs, adapters, DTOs, or tree-traversal algorithms can be completely reasonable.

When evidence confirms a problem, identify **the concept the caller genuinely needs**, pick the rightful owner for the query or behavior, and expose an API/projection with a clear name and contract. Use Hide Delegate, Extract Function, Move Method, or adapters according to context; do not move I/O into entities, do not expose mutable state, and do not turn one long chain into layers of Middle Man.

**Refactoring is valuable when callers depend less on internal structure, important rules have clear owners, behavior is protected by tests, and the system can evolve its model without dragging along unnecessary edits.**
