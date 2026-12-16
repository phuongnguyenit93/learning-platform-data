# Distinguishing Domain Objects from DTOs and Data Transfer Structures

A class has fields such as **orderId**, **status**, **totalCents**, and a few getters/setters. It can be a completely reasonable **DTO (Data Transfer Object)** used to return JSON over an API. Yet if that same class is treated as the **domain order**, while all confirmation, payment capture, and shipping rules are scattered across external services, users of the class can directly set **status = "shipped"** even though the order is unpaid. In that case, what is concerning is not the field count, but that **the domain object's responsibilities and invariants lack a clear owner**.

This is why understanding **Data Class** accurately in the Code Smell module matters. The smell name does not mean every simple data structure is wrong, nor that every DTO must become a behavior-rich class. **DTOs, persistence records, read models, and domain objects** serve different purposes. Trying to stuff behavior into a DTO, just like leaving an entity as an unprotected bag of data, both incur maintenance costs.

This lesson belongs to the **Data Class** chapter. We will distinguish object types by **meaning, lifecycle, state ownership, invariants, and usage boundaries**; use pre/post-refactoring TypeScript examples, tests, and integration scenarios to decide when to **Move Method**, **Encapsulate Field**, create a **Value Object**, or keep data-transfer structures intact. Every decision should be verified in context rather than applied mechanically.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between **domain entity**, **value object**, **DTO**, **command/query model**, **persistence record**, and **read model**.
2. Recognize when a Data Class is simply an intentional container and when it is exposing **business responsibilities** to external services.
3. Analyze an **Order** with lifecycle and invariants, then replace public setter APIs with meaningful behaviors.
4. Organize the **HTTP/JSON → DTO → domain → repository → response DTO** boundary without mixing structural validation with business decisions.
5. Write tests for happy paths, forbidden transitions, rehydrated data, and compatibility.
6. Choose refactoring techniques based on actual risk while recognizing connections to Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery.

## 2. “Data-Only” Is Not Automatically a Problem

An object may contain almost only fields because that **is precisely its responsibility**: bringing data from HTTP into the application, converting results to JSON, representing a report row, or storing a state snapshot. In those cases, lacking business methods can be the right design.

Conversely, an object treated as **the decision center of a business domain** that does not control its own state can cause rules to end up in the wrong places:

~~~ts
// API response data: carrying information only is reasonable.
type OrderResponseDto = Readonly<{
  orderId: string;
  status: string;
  totalCents: number;
}>;

// A domain object should not be mutated arbitrarily by direct field assignment.
class OrderData {
  constructor(
    public orderId: string,
    public status: string,
    public totalCents: number
  ) {}
}

const order = new OrderData("ORD-A1B2C3", "draft", 12_500);
order.status = "shipped"; // Bypasses shipping conditions.
~~~

The **OrderResponseDto** object is merely a data shape for exchange. **OrderData**, if used as a business entity, does not enforce valid state transitions. The exact same appearance of “has fields, no methods” can have completely different design quality depending on **role and usage permissions**.

### 2.1. Questions More Important Than Getter/Setter Count

| Question | When the answer points to risk |
| --- | --- |
| Does this object represent a **transfer value** or an **entity with a lifecycle**? | An entity is being used as a publicly mutable DTO |
| Who decides whether state may change? | Multiple controllers/services check and assign fields themselves |
| Which values must always stay consistent? | Fields with an invariant relationship are assigned independently |
| Where do rules live when policy changes? | Must search multiple services outside the object holding the data |
| Is the object loaded from JSON/ORM and immediately trusted as valid? | Unvalidated data enters critical behaviors |
| Are separate calculations or checks needed? | Business logic is duplicated across call sites |

A class with ten getters does **not automatically** have a code smell. A class with only three fields that lets a shipped order be created without payment capture can be a major risk.

## 3. Map of Commonly Confused Model Types

| Type | Purpose | Business decision authority | Examples |
| --- | --- | --- | --- |
| **Domain Entity** | Represents an object with **identity and lifecycle**; guards related invariants | Yes: owns behaviors and state transitions belonging to the entity | **Order**, **Shipment**, **Customer** |
| **Value Object** | Represents a **meaningful value**; typically immutable and compared by value | Can hold operations and invariants of the **value** | **Money**, **DeliveryWindow**, **OrderId** |
| **Request/Response DTO** | Carries data across API, process, or module boundaries | Should not decide domain state itself | **CreateOrderRequestDto**, **OrderResponseDto** |
| **Command/Query Model** | Describes intent to invoke a use case or query criteria | Holds input information; policies execute in appropriate domain/application | **ShipOrderCommand**, **FindOrdersQuery** |
| **Persistence Record / ORM Row** | Maps data to tables, columns, schemas, and storage mechanisms | Should not decide domain policy merely for holding the same fields | **orders** row, **OrderRow** |
| **Read Model / Projection** | Data optimized for display, search, reporting | Usually not the decision source for state transitions | **OrderSummaryView**, dashboard |
| **Domain Service** | Holds domain rules not naturally belonging to one entity/value object | Yes, but responsibilities must stay clear without becoming a dumping ground for every calculation | **PricingPolicy** needing multiple data sources |
| **Application Service** | Orchestrates use cases, repositories, transactions, and adapters | Should not replace the domain in deciding internal invariants | **ShipOrderUseCase** |

Labels do not necessarily correspond to **one class per row**. A DTO can be an interface or type alias; an entity can be mapped via an ORM; a read model can be a JSON object. **Responsibility matters more than syntactic form.**

### 3.1. Identity Differs from Value

Two orders with the same amount, same customer, and same address can still be **two distinct orders**, distinguished by **OrderId** and separate histories. Domain Entities are typically recognized by **identity**, not solely by field equality.

Two **Money(12,500 cents)** values in the same currency, however, can be considered **equal by value**; they do not need separate object IDs. Hence, a type having only numeric fields is not enough to conclude whether it is a DTO or an entity.

### 3.2. Lifecycle Differs from Exchange Format

An Order may progress through **draft → confirmed → shipped**, provided payment is captured before shipping under the example policy. A DTO returned to a client may contain only **status: "shipped"**. That string expresses the current outcome, yet **does not own the rule transitioning confirmed to shipped**.

### 3.3. One Datum Can Appear Across Multiple Models

The value **totalCents** may appear simultaneously in the entity, DTO, database row, and reports. This is not necessarily **Duplicate Code**: each copy has **a distinct purpose and contract**. Problems arise when multiple places **redefine how to compute the total** as independent sources of truth, or use a display copy to make business decisions.

## 4. Signs a Data Class Is Becoming a Code Smell

### 4.1. Public Getters/Setters Without Invariants

~~~ts
class OrderData {
  constructor(
    public status: string,
    public paymentStatus: string,
    public capturedCents: number,
    public totalCents: number
  ) {}
}

const item = new OrderData("draft", "unpaid", 0, 12_500);
item.status = "shipped";
item.paymentStatus = "captured";
item.capturedCents = 500;
~~~

The code above can construct a combination of **shipped, captured, yet insufficient captured amount** with no guard. If this is a DTO describing an error record, it may still be useful. If this is the Order object used for shipping decisions, the design is far too easy to misuse.

### 4.2. External Services Continually Read Fields to Decide Themselves

~~~ts
function canShip(order: OrderData): boolean {
  return order.status === "confirmed" &&
    order.paymentStatus === "captured" &&
    order.capturedCents === order.totalCents;
}
~~~

If multiple services use this formula to decide the same Order transition, that is a sign of **Feature Envy** and latent **Duplicate Code**. Policy sits far from where state changes; someone can still bypass **canShip** and assign fields directly.

Do not rush to **Move Method** just because a function reads many fields: a tax policy might accept Money and Order yet belong to the tax module. Determine **whose invariant this rule is**.

### 4.3. Data and Behavior Change for the Same Reason in Many Places

When adding a **cancelled** status, you may have to update **OrderData**, **OrderWorkflow**, **ShippingService**, **PaymentService**, and many string comparisons. If each place independently defines valid states, that points to **Shotgun Surgery** or scattered responsibilities. Still, updating serializers, UI, and tests when adding a new status can be normal work; the number of edited files **does not prove** a code smell by itself.

### 4.4. Object Is Reduced to a Data Bag Because Logic Was Pushed Elsewhere

A class used to have business methods, and after refactoring has only fields and getters while an application service holds all calculations. This is the moment to ask again: which parts are **internal invariants** belonging to the entity, and which parts are **orchestration** belonging in the application service?

### 4.5. ORMs and Frameworks Make the Design Look Like a Data Class

An ORM may require constructors, getters/setters, or proxies to hydrate data. This does not force the domain to expose all state to external callers. A project can use a **separate persistence model + mapper**, or encapsulate the domain in a framework-compatible way. The choice depends on requirements, performance, and architectural control, not purely class appearance.

## 5. Running Scenario: Orders and Shipping Conditions

We use a simple e-commerce example:

- Order has an ID matching **ORD-** followed by six uppercase letters or digits.
- **totalCents** is a positive integer amount in cents, computed prior to creating the Order.
- Order starts in **draft**, and is **confirm**ed to become **confirmed**.
- Payment starts **unpaid**; after the application verifies the capture outcome from the gateway, the Order is recorded as **captured** with an amount **equal to totalCents**.
- Only a **confirmed** Order with full payment captured may be **ship**ped with a non-empty tracking number.
- Once shipped, an Order cannot be shipped or captured again in the example model.

These are **lesson assumptions**. Many systems support COD, split payments, zero-amount totals, refunds, or cancellations. Those cases require different models and invariants and must not be inferred directly from this example.

### 5.1. A Design That Scatters Responsibility

~~~ts
type OrderStatus = "draft" | "confirmed" | "shipped";
type PaymentStatus = "unpaid" | "captured";

class OrderData {
  constructor(
    public readonly id: string,
    public readonly totalCents: number,
    public status: OrderStatus = "draft",
    public paymentStatus: PaymentStatus = "unpaid",
    public capturedCents = 0,
    public trackingNumber?: string
  ) {}
}

class ShippingService {
  ship(order: OrderData, trackingNumber: string): void {
    if (
      order.status !== "confirmed" ||
      order.paymentStatus !== "captured" ||
      order.capturedCents !== order.totalCents
    ) {
      throw new Error("CANNOT_SHIP");
    }
    order.trackingNumber = trackingNumber;
    order.status = "shipped";
  }
}

const order = new OrderData("ORD-A1B2C3", 12_500);
order.status = "shipped"; // Bypasses ShippingService.
~~~

This snippet **intentionally illustrates a flawed design**. It does not check for empty tracking numbers, does not validate ID or amount at creation, does not prevent callers from assigning status directly, and does not guarantee valid post-error state.

A simple coding mistake can break invariants. When a system has multiple entry points such as APIs, batch jobs, and event handlers, every place must remember to call the right service in the right order. The issue here is not **a class being too small**; the issue is that **ownership of state-transition decisions does not sit where it can protect them**.

### 5.2. Separating Data Boundaries and Decision Boundaries

~~~mermaid
flowchart TD
    DTO["HTTP DTO: raw data"] --> App["Application use case"]
    App --> Order["Order domain entity"]
    Order --> Inv["Invariants and state transitions"]
    App --> Repo["Repository port"]
    Repo --> Row["Persistence record"]
    Order --> Mapper["Response mapper"]
    Mapper --> Response["Response DTO / JSON"]
~~~

The diagram illustrates **responsibilities**. It is not the detailed execution sequence of a transaction. The application service may also need authorization, payment gateway coordination, and consistency mechanisms; Order holds only **the domain rules it owns itself**.

## 6. The Domain Object: Behavior and Invariants Travel with State

In the refactored version, **Order** holds its ID, total amount, and internal states. External callers invoke meaningful behaviors like **confirm**, **recordPaymentCaptured**, and **ship**. There are no public setters for status or paymentStatus.

### 6.1. A Behavior-Clear Order in TypeScript

~~~ts
type OrderStatus = "draft" | "confirmed" | "shipped";
type PaymentStatus = "unpaid" | "captured";

type OrderSnapshot = Readonly<{
  id: string;
  totalCents: number;
  status: OrderStatus;
  paymentStatus: PaymentStatus;
  capturedCents: number;
  trackingNumber?: string;
}>;

class Order {
  private phase: OrderStatus = "draft";
  private paymentPhase: PaymentStatus = "unpaid";
  private capturedAmountCents = 0;
  private tracking?: string;

  private constructor(
    readonly id: string,
    readonly totalCents: number
  ) {}

  private static validateIdentityAndTotal(
    id: string,
    totalCents: number
  ): void {
    if (!/^ORD-[A-Z0-9]{6}$/.test(id)) {
      throw new Error("INVALID_ORDER_ID");
    }
    if (!Number.isSafeInteger(totalCents) || totalCents <= 0) {
      throw new Error("INVALID_ORDER_TOTAL");
    }
  }

  static create(id: string, totalCents: number): Order {
    Order.validateIdentityAndTotal(id, totalCents);
    return new Order(id, totalCents);
  }

  confirm(): void {
    if (this.phase !== "draft") {
      throw new Error("ORDER_NOT_DRAFT");
    }
    this.phase = "confirmed";
  }

  recordPaymentCaptured(amountCents: number): void {
    if (this.phase !== "confirmed") {
      throw new Error("ORDER_NOT_CONFIRMED");
    }
    if (this.paymentPhase !== "unpaid") {
      throw new Error("PAYMENT_ALREADY_CAPTURED");
    }
    if (amountCents !== this.totalCents) {
      throw new Error("CAPTURE_AMOUNT_MISMATCH");
    }
    this.capturedAmountCents = amountCents;
    this.paymentPhase = "captured";
  }

  canShip(): boolean {
    return this.phase === "confirmed" &&
      this.paymentPhase === "captured" &&
      this.capturedAmountCents === this.totalCents;
  }

  ship(trackingNumber: string): void {
    if (!this.canShip()) throw new Error("CANNOT_SHIP");
    if (!trackingNumber.trim()) throw new Error("INVALID_TRACKING");

    this.tracking = trackingNumber;
    this.phase = "shipped";
  }

  get status(): OrderStatus {
    return this.phase;
  }

  snapshot(): OrderSnapshot {
    return {
      id: this.id,
      totalCents: this.totalCents,
      status: this.phase,
      paymentStatus: this.paymentPhase,
      capturedCents: this.capturedAmountCents,
      trackingNumber: this.tracking
    };
  }

  static restore(state: OrderSnapshot): Order {
    Order.validateIdentityAndTotal(state.id, state.totalCents);

    if (!["draft", "confirmed", "shipped"].includes(state.status) ||
        !["unpaid", "captured"].includes(state.paymentStatus)) {
      throw new Error("INVALID_STORED_STATUS");
    }
    if (
      state.paymentStatus === "captured"
        ? state.capturedCents !== state.totalCents
        : state.capturedCents !== 0
    ) {
      throw new Error("INCONSISTENT_PAYMENT");
    }
    if (
      state.status === "draft" &&
      state.paymentStatus !== "unpaid"
    ) {
      throw new Error("DRAFT_CANNOT_HAVE_PAYMENT");
    }
    if (state.status === "shipped") {
      if (
        state.paymentStatus !== "captured" ||
        !state.trackingNumber?.trim()
      ) {
        throw new Error("INCONSISTENT_SHIPMENT");
      }
    } else if (state.trackingNumber !== undefined) {
      throw new Error("TRACKING_REQUIRES_SHIPPED");
    }

    const order = new Order(state.id, state.totalCents);
    order.phase = state.status;
    order.paymentPhase = state.paymentStatus;
    order.capturedAmountCents = state.capturedCents;
    order.tracking = state.trackingNumber;
    return order;
  }
}
~~~

This snippet is a **pure in-memory illustrative domain model**, not executing transactions or calling payment gateways. Only values obeying the example rules are accepted:

- When newly created, Order is always **draft** and **unpaid**.
- Only **confirm()** permits draft → confirmed.
- Only after confirmed can capture be recorded, and the recorded amount must equal total.
- Only **ship()** controls transitioning to shipped, after validating payment and tracking.
- **snapshot()** creates a new object holding primitive values; modifying the snapshot does not directly modify Order.
- **restore()** checks invariants when reloading state, instead of assigning fields unconditionally.

**Order** has more behavior than OrderData yet is not necessarily a **Large Class**: every method relates to the lifecycle and invariants of the same order within this illustrative scope.

### 6.2. Why Not Use Setters?

~~~ts
// Avoid exposing generic APIs for business invariants:
// order.setStatus("shipped")
// order.setCapturedCents(12500)

// Intent-revealing API:
const order = Order.create("ORD-A1B2C3", 12_500);
order.confirm();
order.recordPaymentCaptured(12_500);
order.ship("TRACK-123");
~~~

With generic setters, callers must know which combinations of values and update sequences are valid. With named behaviors, rules sit beside state and can be tested through business scenarios. However, **setters can be reasonable** for display data or pure DTOs; do not ban setters across every class.

### 6.3. Consistency After Errors

In **ship()**, all conditions are checked **before** assigning tracking and phase. If tracking is empty, the method throws and leaves state unchanged. This is a practical benefit of placing behavior near data: we can protect conditions **without falling into a half-updated state** in memory.

This **does not by itself guarantee** atomic database updates under two concurrent requests; that requires repository and transaction mechanisms, discussed later.

## 7. How Does a Domain Entity Differ from a Value Object?

Not every group of fields with invariants is an entity. A **Value Object** is a meaningful value, usually constructed whole, needing no separate identity, and compared by value. An **Entity** has identity and lifecycle: an Order remains the same order even as its status changes.

### 7.1. Money Value Example

~~~ts
class UsdAmount {
  private constructor(readonly cents: number) {}

  static ofCents(cents: number): UsdAmount {
    if (!Number.isSafeInteger(cents) || cents < 0) {
      throw new Error("INVALID_USD_AMOUNT");
    }
    return Object.freeze(new UsdAmount(cents));
  }

  add(other: UsdAmount): UsdAmount {
    const total = this.cents + other.cents;
    return UsdAmount.ofCents(total);
  }

  equals(other: UsdAmount): boolean {
    return this.cents === other.cents;
  }
}
~~~

Two **UsdAmount** instances with identical **cents** are considered equal. There is no need to create an **amountId** for each value. This class is small yet carries **unit and invariants**, so it should not be labeled a Data Class merely for having few methods. The example supports non-negative USD cents only; supporting multiple currencies requires modeling currency and compatible addition. Using integers reduces floating-point errors for cent addition, though overflow checks and rounding policies are still needed for multiplication/division.

### 7.2. Why Does Order Still Use `number` in the Example?

To keep the lesson focused on **Data Class vs. DTO**, **Order** above uses validated **totalCents: number**. A system with multiple currencies or monetary operations might use **Money/UsdAmount** as a value object inside Order. Do not create wrapper objects for every primitive just to “look behavior-rich”; specialized types should solve **a real semantic issue or risk**.

### 7.3. Value Object Invariants vs. Entity Lifecycle Invariants

- **UsdAmount**: non-negative cents and adding two same-unit values without producing invalid numbers.
- **Order**: valid state transitions, full capture before shipping, tracking paired with shipped status.
- **DTO**: which fields are required, which JSON types, key names, and how to serialize.

These verification layers complement each other; **do not cram all of them into one constructor or one DTO**.

## 8. DTOs: Models for Data Transfer Contracts

A **DTO** is a structure designed to carry data across a boundary. It usually has little or no business behavior, because its job is **expressing the transfer contract**, not replacing domain objects.

### 8.1. Request DTOs and Untrusted Data

~~~ts
type CreateOrderRequestDto = Readonly<{
  orderId: string;
  totalCents: number;
}>;

function parseCreateOrderRequest(raw: unknown): CreateOrderRequestDto {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
    throw new Error("INVALID_REQUEST");
  }

  const value = raw as Record<string, unknown>;
  if (
    typeof value.orderId !== "string" ||
    typeof value.totalCents !== "number"
  ) {
    throw new Error("INVALID_REQUEST");
  }

  if (
    !/^ORD-[A-Z0-9]{6}$/.test(value.orderId) ||
    !Number.isSafeInteger(value.totalCents) ||
    value.totalCents <= 0
  ) {
    throw new Error("INVALID_REQUEST");
  }

  return {
    orderId: value.orderId,
    totalCents: value.totalCents
  };
}

function createOrderFromRequest(dto: CreateOrderRequestDto): Order {
  return Order.create(dto.orderId, dto.totalCents);
}
~~~

At the HTTP boundary, data can be **unknown**; never blindly trust TypeScript signatures. **parseCreateOrderRequest** validates the shape and certain data rules of the example contract, returning a typed DTO. **Order.create** still checks domain preconditions in case other callers arrive without going through HTTP.

Having validation at both the boundary and the domain **is not necessarily bad Duplicate Code**: the two layers protect different boundaries. Still, if the same ID regex is defined in multiple places and tends to drift, centralize an owned parser/ID type and reuse it in both spots. Avoid letting a DTO rely solely on compile-time types while ignoring runtime payloads.

### 8.2. Response DTOs Do Not Need to Expose the Whole Entity

~~~ts
type OrderResponseDto = Readonly<{
  orderId: string;
  status: OrderStatus;
  isPaid: boolean;
  trackingNumber: string | null;
}>;

function toOrderResponseDto(order: Order): OrderResponseDto {
  const state = order.snapshot();
  return {
    orderId: state.id,
    status: state.status,
    isPaid: state.paymentStatus === "captured",
    trackingNumber: state.trackingNumber ?? null
  };
}
~~~

The Response DTO omits **totalCents**, **capturedCents**, and internal properties because the illustrative API contract does not need all of them. It renames **id** to **orderId**, surfaces **isPaid** for clients, and uses **null** to represent absent tracking. This is **intentional mapping**, not a signal that the domain must rename its fields to match the API.

If the API actually needs the total amount, add it to the response per contract rather than leaking the entire Order object with all internal state. DTOs can change for display or versioning needs while the domain remains unchanged.

### 8.3. Can a DTO Contain Validation or Methods?

A DTO can contain **technical transport logic** such as serialization, parsing, or schema structure checks. It should not become the place deciding **whether an order may ship**, how discounts are calculated, or refund policies. When methods exist, inspect whether they serve **the protocol boundary** or hold **business rules**.

There is no absolute rule that “DTOs must be methodless classes.” Using interfaces/type aliases + separate parsers is often clear in TypeScript; many frameworks instead use classes and decorators to parse/validate DTOs. Both can be valid.

## 9. How Do Other Data Transfer Structures Differ from DTOs?

“Data transfer structure” is a broad concept. A record, event payload, message, command, or read model can all be **information-carrying structures**, yet their contracts and trust levels differ.

### 9.1. Commands Express Use-Case Intent

~~~ts
type ShipOrderCommand = Readonly<{
  orderId: string;
  trackingNumber: string;
  requestedBy: string;
}>;
~~~

**ShipOrderCommand** describes a request to “ship this order,” which may pass through an application service or message queue. It does not enforce shipping authorization itself. **requestedBy** can be used by the application layer for authorization and auditing, and should never be trusted merely because a request sent a username string.

### 9.2. Event Payloads Announce Something That Happened

~~~ts
type OrderShippedEventV1 = Readonly<{
  eventType: "OrderShipped";
  version: 1;
  orderId: string;
  trackingNumber: string;
  occurredAt: string;
}>;
~~~

This event is **exchange data stating that shipment was recorded**. It does not prove its own trustworthiness: consumers must verify source, schema, version, idempotency, and context. The domain may construct events after valid transitions; the application/persistence layer must ensure reliable emission and storage to prevent loss or duplicate delivery.

### 9.3. Read Models Optimize for Queries

~~~ts
type OrderSearchRow = Readonly<{
  orderId: string;
  customerDisplayName: string;
  statusLabel: string;
  lastUpdatedAt: string;
}>;
~~~

A read model can join data from multiple sources and flatten it for search. It does not have to be a behavior-rich entity; in fact, a simple read model means **less code and easier usage**. If updated asynchronously, it may lag behind the source of truth and **should not make shipping or payment decisions** when policy requires strong consistency.

### 9.4. DTOs, Commands, and Events Need Not Share One Type

All three structures may contain **orderId**, yet:

- Request DTOs change when the input protocol changes.
- Commands change when use-case requirements change.
- Events change when contracts with event consumers are versioned.

Forcing all three to share one large **OrderCommonData** easily creates coupling, so editing a client API can impact event history or external consumers. **Matching field names do not automatically mean duplicated knowledge.**

## 10. Persistence Records and Proper Domain Hydration

The database may store an Order as a row with columns **order_id**, **status**, **payment_status**, **captured_cents**, and **tracking_number**. This row is a **storage structure**, and should not automatically become the business decision-making object.

### 10.1. Database Row Type

~~~ts
type StoredOrderRow = Readonly<{
  order_id: unknown;
  total_cents: unknown;
  order_status: unknown;
  payment_status: unknown;
  captured_cents: unknown;
  tracking_number: unknown;
}>;
~~~

Fields are typed **unknown** in the example because data read from a driver or JSON can have wrong types; the adapter layer must validate before constructing **OrderSnapshot**. In a strongly typed ORM schema, types may be narrower, yet historical data and out-of-range values still need handling.

### 10.2. Mapper Validates Structure Before Calling Domain Restore

~~~ts
function parseStoredOrderRow(row: StoredOrderRow): Order {
  if (
    typeof row.order_id !== "string" ||
    typeof row.total_cents !== "number" ||
    typeof row.captured_cents !== "number"
  ) {
    throw new Error("INVALID_STORED_ORDER_ROW");
  }

  const validOrderStatuses = ["draft", "confirmed", "shipped"];
  const validPaymentStatuses = ["unpaid", "captured"];

  if (
    typeof row.order_status !== "string" ||
    !validOrderStatuses.includes(row.order_status) ||
    typeof row.payment_status !== "string" ||
    !validPaymentStatuses.includes(row.payment_status) ||
    (row.tracking_number !== null &&
      row.tracking_number !== undefined &&
      typeof row.tracking_number !== "string")
  ) {
    throw new Error("INVALID_STORED_ORDER_ROW");
  }

  const snapshot: OrderSnapshot = {
    id: row.order_id,
    totalCents: row.total_cents,
    status: row.order_status as OrderStatus,
    paymentStatus: row.payment_status as PaymentStatus,
    capturedCents: row.captured_cents,
    trackingNumber: row.tracking_number ?? undefined
  };

  return Order.restore(snapshot);
}
~~~

Here, casts **as OrderStatus/PaymentStatus** appear only **after runtime checks** against allowed values; they do not replace validation. The mapper handles column names and primitive types, while **Order.restore** validates **cross-field invariants**: shipped must be fully captured, tracking must be valid, and draft cannot be captured.

In production code, use a tested schema parser or type guard to avoid duplicating enum lists in multiple places. Also check **safe integer values**, though in this example **Order.restore** already validates the total and checks that captured matches total. If **captured_cents** is non-integer yet matches total, then total is also non-integer and gets rejected; if paymentStatus is unpaid while captured is non-zero, it is rejected. When data can represent **NaN**, tighten numeric schema validation at the adapter; in standard JSON, NaN is not a valid number.

### 10.3. Risks of Merging Persistence Models with Domain Entities

If an ORM instantiates objects and assigns fields via setters to hydrate them, invariants can be bypassed. If the domain entity depends on ORM annotations and methods, schema changes can drag domain changes along unnecessarily. **Separating mappers** is one option to protect boundaries, though not mandatory for every project: some ORMs support factories, encapsulation, or separate mapping without extra classes.

What must be ensured is that **rehydrated data enters a valid state**, and business changes are not forced to rely on column details unnecessarily.

## 11. Application Services Should Not Become “God Services”

An **Application Service** orchestrates a use case: loading entities, checking authorization, invoking domain behavior, saving state, and coordinating adapters. It should not become the home for all business conditions that belong in entities or value objects.

~~~ts
interface OrderRepository {
  findById(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

class ShipOrderUseCase {
  constructor(private readonly orders: OrderRepository) {}

  async execute(command: ShipOrderCommand): Promise<OrderResponseDto> {
    // Example assumes requestedBy has already been authenticated at the boundary
    // and an appropriate authorization policy has been invoked.
    const order = await this.orders.findById(command.orderId);
    if (!order) throw new Error("ORDER_NOT_FOUND");

    order.ship(command.trackingNumber);
    await this.orders.save(order);
    return toOrderResponseDto(order);
  }
}
~~~

**ShipOrderUseCase** orchestrates; **Order.ship** enforces state validity conditions. When the policy “must be captured before shipping” changes, decision ownership is clearer.

Still, this snippet **does not implement authorization checks**. Production systems must verify authenticated identity, permission to ship the order, transactions, optimistic locking, and event publishing concerns. Placing a comment assuming permissions were checked **does not permit skipping authorization in production**.

### 11.1. Why Not Put the Repository Inside Order?

If **Order.ship()** calls databases, HTTP providers, or email services itself, the entity becomes coupled to infrastructure and hard to keep purely invariant-focused. The goal is not moving **every behavior** into the entity; only decisions belonging to its responsibility. Application Services still exist to manage workflows and external dependencies.

### 11.2. When a Domain Service Is Right

A pricing rule depending on multiple entities and varied policies, not naturally belonging to a single entity, can live in a **PricingPolicy** or domain service with an explicit contract. Do not move a method onto an entity merely because it reads many fields from that entity. **Feature Envy** must be verified by knowledge ownership, not solely by counting getter calls.

## 12. Tests Distinguishing Transfer Contracts from Domain Invariants

### 12.1. Unit Tests for Order Lifecycle

These tests use **node:assert/strict**, assuming the Order class from section 6 and DTOs/mappers are imported into the test environment.

~~~ts
import assert from "node:assert/strict";

const order = Order.create("ORD-A1B2C3", 12_500);

assert.equal(order.status, "draft");
assert.throws(
  () => order.ship("TRACK-1"),
  /CANNOT_SHIP/
);
assert.throws(
  () => order.recordPaymentCaptured(12_500),
  /ORDER_NOT_CONFIRMED/
);

order.confirm();
assert.throws(
  () => order.recordPaymentCaptured(12_000),
  /CAPTURE_AMOUNT_MISMATCH/
);
assert.equal(order.snapshot().paymentStatus, "unpaid");

order.recordPaymentCaptured(12_500);
assert.throws(
  () => order.ship("  "),
  /INVALID_TRACKING/
);
assert.equal(order.status, "confirmed");

order.ship("TRACK-1");
assert.equal(order.status, "shipped");
assert.equal(order.snapshot().trackingNumber, "TRACK-1");
assert.throws(() => order.ship("TRACK-2"), /CANNOT_SHIP/);
~~~

These tests verify **observable entity behavior**. They do not care how many private fields Order has or whether DTOs are declared as interfaces or classes.

### 12.2. DTO Parsing and Mapping Tests

~~~ts
const dto = parseCreateOrderRequest({
  orderId: "ORD-D4E5F6",
  totalCents: 5_000
});
const anotherOrder = createOrderFromRequest(dto);

assert.equal(anotherOrder.status, "draft");
assert.throws(
  () => parseCreateOrderRequest({
    orderId: "ORD-D4E5F6",
    totalCents: "5000"
  }),
  /INVALID_REQUEST/
);

assert.deepEqual(toOrderResponseDto(anotherOrder), {
  orderId: "ORD-D4E5F6",
  status: "draft",
  isPaid: false,
  trackingNumber: null
});
~~~

At the HTTP boundary, **"5000"** is a string and therefore rejected under the example's **totalCents as number** contract. Another API might intentionally accept money as a decimal string to avoid precision issues; in that case, parsers, DTOs, and tests should reflect **the agreed contract**. Not every monetary string is wrong.

### 12.3. Tests for Data Loaded from Persistence

~~~ts
assert.throws(
  () => parseStoredOrderRow({
    order_id: "ORD-A1B2C3",
    total_cents: 12_500,
    order_status: "shipped",
    payment_status: "unpaid",
    captured_cents: 0,
    tracking_number: "TRACK-1"
  }),
  /INCONSISTENT_SHIPMENT/
);

const storedOrder = parseStoredOrderRow({
  order_id: "ORD-A1B2C3",
  total_cents: 12_500,
  order_status: "confirmed",
  payment_status: "captured",
  captured_cents: 12_500,
  tracking_number: null
});

assert.equal(storedOrder.snapshot().paymentStatus, "captured");
assert.equal(storedOrder.status, "confirmed");
~~~

Testing data rehydration catches **constructor-bypass paths** that creation-only tests miss. Real projects also need integration tests for transactions, SQL/ORM mapping, optimistic concurrency, and historical data.

### 12.4. Test Levels Address Different Questions

| Test type | Core question |
| --- | --- |
| Domain unit tests | Are Order invariants and state transitions correct? |
| Parser/DTO unit tests | Is untrusted input validated against the schema? |
| Mapping tests | Does domain ↔ persistence/response preserve data and field names? |
| Contract tests | Can clients or event consumers still parse payloads when schemas change? |
| Integration tests | Do repositories, transactions, gateways, and concurrency work in real flows? |
| Characterization tests | Before refactoring, what does the system **actually do**, including undocumented behavior? |

Avoid writing tests coupled to internal getters/setters when the goal is protecting behavior; that makes refactoring harder without increasing confidence in business rules.

## 13. Choosing Between a Rich Domain Model and a Transaction Script

Not every system needs every decision inside domain classes. Simple CRUD, reporting, or straightforward workflow apps can be well served by **transaction scripts** with clear transfer data, centralized validation, and thorough tests.

### 13.1. When Behavior-Rich Entities Pay Off

Worth considering when:

- There is a **non-trivial lifecycle and state transitions**.
- Multiple cross-field invariants must be guaranteed together.
- An action is invoked from multiple entry points and you cannot trust every caller to remember conditions.
- Rules change frequently and need a clear **single owner**.
- Separating domain and infrastructure reduces modification risk or eases testing.

### 13.2. When a Data-Centric Approach Can Make Sense

A CSV importer, list view, simple CRUD API, or data transformation pipeline can use **records and pure functions** rather than method-heavy classes. What still matters is:

- Rules have an owner and enforcement point whenever rules exist.
- Invalid data cannot enter critical operations.
- Functions have clear contracts instead of scattering policies everywhere.
- Names, dependencies, and tests support change.

**Data Class is a role-dependent smell**, not a mandate to impose one OOP paradigm across every component. A “rich domain model” can shine in complex business logic, yet forcing it onto every DTO and report creates **Large Class** or needless abstraction.

### 13.3. Signs of an Anemic Domain Model

**Anemic Domain Model** describes when entities hold primarily fields while most domain behavior lives in external services. It warrants review when it causes:

- Multiple services reading and mutating the same entity's state.
- Invariants protected only by “convention of calling the right service.”
- Adding one rule requiring edits across many unrelated places.
- Meaningless domain tests because entities have only getters/setters.

However, **a field-only DTO is not an Anemic Domain Model** merely because it lacks logic. DTOs are not meant to be entities.

## 14. Costs of Mixing Domain, DTOs, and Persistence

### 14.1. Sharing One Class Across Every Layer

If the same **OrderData** is used for HTTP requests, domain logic, database rows, and responses:

- Clients may send **status** or **capturedCents** fields that only the server should decide.
- Adding a DB column or changing mapping alters the public API unexpectedly.
- JSON rules force the domain to carry field names and nullable values foreign to the domain.
- Serializers may read/write private state or bypass checks.
- UI changes add unrelated properties to the entity.

Using one class across layers **is not automatically wrong**, especially in simple apps with stable contracts; just understand those coupling consequences before choosing it.

### 14.2. Splitting Too Many Models Also Has Costs

Conversely, if every field has a wrapper class, every request passes through four mappers, and nearly identical types proliferate with no independent reasons to change, navigation overhead increases. **A DTO and an entity do not have to differ in every field.** They differ because of **responsibilities and contracts**, not to hit a class quota.

### 14.3. Concurrent Update Risks

Order protecting in-memory state does not stop two requests from loading the same record and overwriting each other. A repository can use optimistic concurrency:

~~~sql
-- Illustrative idea, not a complete migration command.
UPDATE orders
SET state_json = :new_state,
    version = version + 1
WHERE order_id = :order_id
  AND version = :expected_version;
~~~

If zero rows update, the application must handle the conflict and **reload current state before re-evaluating rules**, never overwriting with stale data. External gateway captures also need idempotency, failure handling, reconciliation, and appropriate consistency strategies. **Moving behavior into an entity does not replace transaction design.**

## 15. Connections to Other Code Smells in the Module

| Code smell | When Data Class is a related factor | How to evaluate before refactoring |
| --- | --- | --- |
| **Long Method** | External service bundles numerous checks and setters for the same entity | Which steps are entity invariants, and which are integration orchestration? |
| **Large Class** | A data class accumulates unrelated state and field groups without a shared reason to change | Are multiple entities/value objects or independent responsibilities merged together? |
| **Duplicate Code** | The **canShip** check is duplicated across controller, batch job, and service | Do copies share the exact same policy, and who owns that decision? |
| **Feature Envy** | External helper reads deep into Order fields to compute and update state | Should the method move to Order, or does it belong in another policy/service? |
| **Shotgun Surgery** | Changing one invariant forces editing multiple places that mutate state themselves | Can state transitions be centralized without breaking valid boundaries? |

**Move Method** or **Encapsulate Field** often helps when responsibilities sit in the wrong place. **Extract Class** may be needed if an object holds multiple independent responsibility groups. **Introduce Parameter Object** helps when related parameters travel together, though a parameter object is not necessarily a domain entity. Do not pick techniques purely from smell labels; prove the change makes future edits safer.

## 16. Safe Refactoring Process

### Step 1. Identify What Role the Object Plays

Find every place that creates, reads, writes, and serializes the object. Classify usages: domain, HTTP, persistence, messaging, read model, or test fixture. Pay special attention to setters called from controllers, jobs, and event handlers.

### Step 2. Rewrite Rules in Domain Language

For example: “A **shipped** order must have payment captured matching total and a valid tracking number.” Document allowed states, real exceptions like COD, and error handling. If you do not yet understand the business rules, do not rush to move logic into classes.

### Step 3. Gather Tests for Current Behavior

Use characterization tests for existing flows, including undesired quirks that consumers currently depend on. If old behavior is a bug, separate the bug-fix decision from structural changes so reviews stay clear.

### Step 4. Encapsulate State That Needs Protection

Restrict public setters, use intent-revealing methods like **confirm** and **ship**, and move related validation checks into the right owner. Avoid moving SQL queries and HTTP calls into the entity.

### Step 5. Separate Transfer Contracts Where Beneficial

Keep DTOs aligned with API schemas, and use mappers from DTO to domain and domain to response. If external systems depend on it, consider compatibility adapters rather than renaming public fields immediately. Avoid creating multiple types without independent reasons to change.

### Step 6. Verify Restore and Migrations

Test loading old records, missing-field data, invalid statuses, and special historical cases. Migrations or compatibility strategies may be needed; never silently alter the meaning of **paid**, **confirmed**, or nullable fields.

### Step 7. Verify Concurrency and Integrations

Check transactions, version conflicts, events, retries, authorization, and payment-gateway payloads. Domain unit tests do not substitute for tests at these boundaries.

### Step 8. Measure the Outcome on a Change Request

Test the change “only ship once fully captured”: can the editor immediately locate **the decision source**? Are any bypass write paths left? Which tests protect the rule? Is the number of edit sites more reasonable and easier to review?

## 17. Metrics and Evidence to Track

| Evidence | Question it helps answer | Limitations |
| --- | --- | --- |
| Number of public setters and call sites | Are there uncontrolled state-mutation paths? | DTO setters can be completely legitimate |
| Number of places checking the same invariant | Is a domain rule duplicated? | Separate boundaries legitimately need their own validation |
| Number of entity methods | Does the entity hold behavior in the right place? | Many methods do not guarantee proper responsibility |
| Files co-modified in PRs | Is one reason to change scattered across layers? | Mappers/tests/schemas can legitimately update together |
| Invalid-state bugs | Are orders ever shipped before capture? | Bugs also depend on transactions and data sources |
| Difficulty writing business tests | Can behavior be tested through a clear contract? | Extracting classes does not automatically improve test quality |
| Time to locate edit points and review | Are boundaries easier to understand? | Depends on the author and requirement complexity |
| Mapping/serialization overhead | Are there excessive unnecessary conversion layers? | Clear boundaries can be worth mapping cost |

There is no threshold like “a class with three fields is definitely a smell” or “an entity must have at least five methods.” Use metrics to **prioritize investigation**, then verify using a real change request and concrete evidence.

## 18. Common Misconceptions

**“A DTO without logic is bad design.”** False. A DTO's primary job is data transfer, so a pure data structure can be the right choice.

**“Every Data Class must have methods added.”** False. A database row, read model, or command can simply be data; adding misplaced domain behavior causes coupling.

**“An entity must contain everything related to it.”** False. Entities hold internal invariants and decisions, while application services orchestrate repositories, permissions, transactions, and external systems.

**“Using an ORM entity as a domain entity is always wrong.”** There is no absolute rule. What matters is whether the framework permits keeping necessary invariants, access controls, and independence. Some projects fit one model; others need two models and a mapper.

**“Many getters in a service automatically mean Feature Envy.”** Not enough. A service may legitimately orchestrate or format data per its responsibility; only move methods when ownership evidence supports it.

**“DTOs must mirror all domain fields.”** False. DTOs reflect consumer contracts; they can be projections of the domain with mapped names and types.

**“Hiding setters is enough for safety.”** False. ORM rehydration, API authorization, concurrency, other update sources, and transactions still require verification.

**“Separating DTOs and domain violates DRY.”** Certain fields appear in multiple types because of **different contracts**. Duplicate Code warrants addressing when **the same rule** has multiple sources of truth, not when field names resemble each other.

## 19. Scenario Exercises and Suggested Solutions

### Exercise 1. Is This DTO a Data Class Smell?

~~~ts
type PaymentResponseDto = {
  paymentId: string;
  amountCents: number;
  currencyCode: string;
  status: string;
};
~~~

**Question:** Why is a field-only DTO not necessarily a smell?

**Hint:** It serves a **response contract**, not refund or capture business decisions. Evaluate schema and sensitive-data protection; do not add a **capture()** method to the DTO. If this class were instead used as a Payment entity allowing arbitrary status assignment everywhere, that would be a different issue.

### Exercise 2. External Service Mutating State

~~~ts
function cancelOrder(order: OrderData): void {
  if (order.status !== "shipped") {
    order.status = "cancelled";
  }
}
~~~

**Hint:** If cancellation is an Order lifecycle transition, evaluate whether **order.cancel()** with complete guards should be a domain API. However, cancellation may require refunds, releasing inventory, and notifications; **orchestration** can remain in the application service. Do not move the entire integration workflow into the entity.

### Exercise 3. Sharing One Model for API and Persistence

The system serializes the ORM Order straight to JSON. After adding an **internalRiskScore** column, clients begin seeing that field.

**Hint:** The public API is coupled to the storage schema, risking internal data leaks. Use a response DTO or serializer restricting fields; add contract tests to prevent recurrence. You do not need to replace every ORM across the project if only one boundary is at risk, yet sensitive fields must be guarded at export points.

### Exercise 4. Reading Legacy Data

A record with **status=shipped** and **paymentStatus=unpaid** used to be valid because the system supported cash on delivery (COD). After refactoring, **Order.restore** rejects all such records.

**Hint:** That can be an **incompatible business change**, not pure refactoring. If COD remains valid, the model must distinguish payment methods and matching shipping rules. If COD was retired, build a plan for historical records instead of silently rewriting them to captured. Write tests for legacy data and confirm policy.

### Exercise 5. Similar Names, Different Responsibilities

An **OrderResponseDto**, **OrderSnapshot**, and **OrderSearchRow** all contain **orderId** and **status**. The team wants a single **OrderCommonData** to avoid repeating fields.

**Hint:** Examine **reasons to change and contracts**: the API changes with clients, snapshots change with domain/persistence, and search rows change with query needs. Merging them can propagate one change into unrelated places. Only extract shared rules that are genuinely unified, not merely matching field names.

### Exercise 6. Evaluating an Anemic Domain Model

A module has **Customer** holding only getters/setters; **CustomerService** holds **changeEmail**, **activate**, **suspend**, and **delete**. A batch job also directly sets **customer.active = false**.

**Hint:** Signs of scattered domain responsibilities. Verify lifecycle, invariants, and mutation permissions; consider moving **activate/suspend/changeEmail** into Customer if they are intrinsic behaviors. The batch job should call valid domain APIs, while application services keep DB coordination, notifications, and authorization. **delete** may be a storage/retention operation, not necessarily a simple entity method.

### Exercise 7. Refactor Keeps Tests Passing, Yet System Fails

**Order.ship()** unit tests pass, yet two workers load the same stale order version and write back different versions. One update is lost.

**Hint:** This is a **concurrency/persistence** bug, not evidence that the domain method is wrong. The repository needs appropriate versioning or transactions; on conflict, reload and re-evaluate business preconditions. Tests must include concurrent update integration coverage.

## 20. Summary

**Data Class is a context-dependent code smell, not a ban on data-only objects.** A DTO, event payload, read model, or storage record may contain only fields because **that is precisely its responsibility**. Conversely, a domain object with lifecycle and invariants that leaves setters open while all rules sit outside can generate **Feature Envy**, **Duplicate Code**, and **Shotgun Surgery**.

To tell them apart, ask **what the object represents, who makes decisions, which states must always remain valid, and which contract is being protected**. Domain Entities and Value Objects own appropriate behaviors and invariants; DTOs and transfer structures serve protocols; application services orchestrate; repositories handle validated loading and saving.

When refactoring, lock down accepted behavior with tests, choose **Move Method**, **Encapsulate Field**, mappers, or Value Objects when supported by evidence and clear boundaries, and account for APIs, historical data, transactions, and concurrent updates. Success is not having more methods, but ensuring **each rule has a single owner, data crosses boundaries under clear contracts, and business changes become safer and easier to understand**.
