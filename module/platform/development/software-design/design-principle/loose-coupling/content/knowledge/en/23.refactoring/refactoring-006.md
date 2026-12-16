# Moving Internal Detail Access Back to the Owner

When a component needs data or behavior from another component, it should ask for exactly what it needs through a meaningful contract. If the caller has to traverse multiple child objects, read internal fields, assemble data itself, or directly mutate another object's state, knowledge about internal organization has leaked outside its owner.

For example, a use case needing the shipping city might traverse `Customer -> Profile -> Address -> City`. When the profile structure changes, every caller reading that chain may have to change. A better design lets `Customer` or an address object provide shipping information through an intention-revealing method. The caller knows the business request, while the owner retains control over how data is retrieved and represented.

This lesson focuses on moving access to internal details back to the component that owns the data or rules. Doing so strengthens encapsulation, reduces coupling to object structure, protects invariants, and makes collaboration contracts more stable. At the same time, you must distinguish encapsulating behavior from dumping all logic into one giant object or turning every query into an unnecessary method call.

## 1. Identify scattered access to internal details

### 1.1. Callers know too much about object structure

A common symptom is a caller traversing multiple attribute levels to obtain one value:

~~~ts
const city = order.customer.profile.address.city;
const postalCode = order.customer.profile.address.postalCode;
~~~

The caller wants the delivery location, yet must know that `Customer` has `Profile`, `Profile` has `Address`, and `Address` has `City` and `PostalCode`. If this structure changes, the caller is affected even though the business need remains retrieving the delivery address.

Another form is callers iterating over internal collections themselves:

~~~ts
const total = order.lines.reduce(
  (sum, line) => sum + line.quantity * line.unitPriceMinorUnits,
  0,
);
~~~

If total amount is a concept owned by `Order`, different callers computing totals themselves can produce inconsistent logic, forget rounding rules, or miss special line types.

### 1.2. Callers enforce rules belonging to the owner

For example, a caller checks state and then mutates fields:

~~~ts
if (order.status === "PENDING" && payment.approved) {
  order.status = "CONFIRMED";
  order.confirmedAt = now;
}
~~~

The order confirmation rule lives in the caller. Another caller might forget to check the `PENDING` status, omit updating `confirmedAt`, or confirm when payment is invalid.

If `Order` owns the confirmation lifecycle and invariants, callers should ask `Order` to execute the state transition. The owner checks preconditions and updates all related fields consistently.

### 1.3. Common signals in code review

| Signal | Question to ask |
|---|---|
| Long access chains across multiple objects | Does the caller need to know the internal structure? |
| Multiple callers calculating the same value | Which object owns that rule? |
| Caller reads multiple fields to assemble a result | Can the owner offer a clearer business concept? |
| Caller mutates multiple related fields | Are there invariants that must be protected together? |
| Multiple tests construct deep object graphs | Which internal structure are tests coupled to? |
| Multiple callers break when owner renames fields | Is the public contract exposing representation? |
| A class constantly uses another class's data | Are there signs of Feature Envy? |

Not every access chain is wrong. An immutable DTO designed to represent nested data can be read directly in a mapping or presentation layer. Assess whether the caller is using an intentional public contract or depending on a representation the owner wants to keep private.

### 1.4. Feature Envy and Tell, Don't Ask

Feature Envy occurs when a method repeatedly uses another object's data to perform work belonging to that other object. Tell, Don't Ask is a principle encouraging callers to send an intention-expressing request to the owner instead of extracting data and making decisions outside.

For example:

- Ask: fetch status, total amount, and line items, then decide externally whether to confirm the order.
- Tell: ask `Order` to confirm with the payment authorization and timestamp; `Order` checks its invariants itself.

This principle does not mean all getters are evil or callers may never read data. It helps decide where behavior and rule ownership belong.

## 2. Identify the right owner of data and behavior

### 2.1. The owner has authority to maintain meaning and validity

The component owning data is usually where the system:

- Creates and mutates that data.
- Protects related invariants.
- Knows how to interpret the data.
- Decides which states are valid.
- Can change representation without forcing callers to change.

For example:

| Data or rule | Typical appropriate owner |
|---|---|
| Order total, line items, and status | `Order` or an assigned domain service |
| Address normalization rules | `Address` value object |
| Limits and available balance | `Account` or `Balance` domain component |
| Inventory hold state | Inventory reservation |
| Mapping vendor responses to internal models | Integration adapter |
| Querying and paginating data | Query/repository boundary |
| Coordinating multi-step business flows | Application use case or process manager |

An owner is not necessarily an entity. Rules may belong to a value object, domain service, aggregate, adapter, or application service. Base decisions on business ownership and change boundaries, not merely class names.

### 2.2. Place behavior alongside the data it protects

If a rule requires multiple fields of `Order`, placing that rule inside `Order` saves callers from reading each field individually.

For example, `Order` can offer:

- `totalAmount()`
- `canBeCancelled()`
- `confirm(paymentAuthorization, time)`
- `changeShippingAddress(address)`

Each method should express a meaningful action or question. Avoid creating APIs that merely wrap a field with a renamed getter without protecting invariants or reducing coupling.

### 2.3. Distinguish owners from orchestrators

An application use case may need to coordinate several owners. For instance, `PlaceOrder` calls `InventoryReservation`, `PaymentAuthorization`, and `OrderRepository`. You do not need to move the entire workflow into `Order` just to reduce how often callers access objects.

A reasonable split:

- `Order` owns order state and lifecycle rules.
- `Inventory` owns reservation state.
- Payment adapter communicates with the provider.
- `PlaceOrder` orchestrates the use case steps and handles outcomes across owners.

Moving internal details back to owners does not eliminate orchestration. It lets each owner guard its own contract so the orchestrator does not need to know internal implementations.

### 2.4. Use value objects for concepts with independent meaning

`Address` is a good candidate for a value object: it can validate formatting, normalize fields, and provide an immutable representation.

~~~ts
type AddressInput = {
  line1: string;
  city: string;
  postalCode: string;
  countryCode: string;
};

type AddressSnapshot = Readonly<{
  line1: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;

class Address {
  private constructor(
    private readonly line1: string,
    private readonly city: string,
    private readonly postalCode: string,
    private readonly countryCode: string,
  ) {}

  static create(input: AddressInput): Address {
    if (!input.city.trim() || !input.countryCode.trim()) {
      throw new Error("City and country are required");
    }

    return new Address(
      input.line1.trim(),
      input.city.trim(),
      input.postalCode.trim(),
      input.countryCode.toUpperCase(),
    );
  }

  toDeliveryLabel(): string {
    return [
      this.line1,
      this.city,
      this.postalCode,
      this.countryCode,
    ].filter(Boolean).join(", ");
  }

  snapshot(): AddressSnapshot {
    return {
      line1: this.line1,
      city: this.city,
      postalCode: this.postalCode,
      countryCode: this.countryCode,
    };
  }
}
~~~

Callers use `Address` via its contract without knowing which fields store the data. If address later adds regions or country-specific rules, changes can stay localized in the owner.

## 3. Example: moving address access back to the owner

### 3.1. Before refactoring: caller traverses the object graph

Suppose a service generates shipping labels:

~~~ts
type CustomerProfile = {
  displayName: string;
  address: {
    line1: string;
    city: string;
    postalCode: string;
    countryCode: string;
  };
};

type Customer = {
  id: string;
  profile: CustomerProfile;
};

type Order = {
  id: string;
  customer: Customer;
};

function createShippingLabel(order: Order): string {
  const address = order.customer.profile.address;

  return [
    order.customer.profile.displayName,
    address.line1,
    address.city,
    address.postalCode,
    address.countryCode,
  ].join("\n");
}
~~~

This service knows `Customer` holds `Profile`, `Profile` holds `address`, and the exact field names. If `Customer` switches from a nested profile to a `ContactDetails` object, every caller reading the old structure must be modified.

### 3.2. After refactoring: owner provides an intention-revealing contract

Move shipping address retrieval to `Customer`:

~~~ts
type ShippingAddress = Readonly<{
  recipientName: string;
  line1: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;

class Customer {
  constructor(
    private readonly id: string,
    private readonly displayName: string,
    private readonly address: Address,
  ) {}

  shippingAddress(): ShippingAddress {
    const address = this.address.snapshot();

    return {
      recipientName: this.displayName,
      ...address,
    };
  }
}

function createShippingLabel(order: Order): string {
  const address = order.customer.shippingAddress();

  return [
    address.recipientName,
    address.line1,
    address.city,
    address.postalCode,
    address.countryCode,
  ].join("\n");
}
~~~

The caller only knows `Customer` can provide a shipping address. The `Profile` structure and how addresses are stored remain inside the owner.

In real code, `Address` can provide an immutable snapshot instead of many getters. This example deliberately demonstrates a concrete contract; avoid exposing individual getters just to recreate the old object graph.

### 3.3. When to return a snapshot versus a value object?

Two common choices exist:

- Return an immutable value object if the caller needs to keep using a concept with its own behavior.
- Return an immutable DTO/snapshot if the caller needs data to display, serialize, or pass across boundaries.

Never return an internal mutable object that the caller can edit directly. Returning a reference to a mutable collection or object lets callers alter state without passing through the owner's validation.

### 3.4. Do not push unsuitable presentation responsibilities into the domain

If `createShippingLabel` is simply text formatting for a specific carrier, it may belong in an adapter or presentation service. `Customer` should supply valid delivery data; the adapter decides the format required by the provider.

Putting every format, template, or serialization rule into `Customer` makes the owner know too much about external consumers. Keep domain data and rules in the owner, and protocol transformations in adapters.

## 4. Example: moving lifecycle rules back to Order

### 4.1. Before refactoring: caller mutates multiple fields itself

~~~ts
type OrderStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type MutableOrder = {
  id: string;
  status: OrderStatus;
  confirmedAt?: Date;
  transactionId?: string;
};

function confirmOrder(
  order: MutableOrder,
  paymentApproved: boolean,
  now: Date,
): void {
  if (order.status !== "PENDING") {
    throw new Error("Order is not pending");
  }

  if (!paymentApproved) {
    throw new Error("Payment is not approved");
  }

  order.status = "CONFIRMED";
  order.confirmedAt = now;
}
~~~

Confirmation rules sit outside `Order`. Every caller must remember to check status, verify payment result, and update all fields in sync.

### 4.2. After refactoring: Order protects invariants

~~~ts
type PaymentAuthorization = {
  approved: boolean;
  transactionId: string;
};

type OrderStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

class Order {
  private status: OrderStatus = "PENDING";
  private confirmedAt?: Date;
  private transactionId?: string;

  constructor(private readonly id: string) {}

  orderId(): string {
    return this.id;
  }

  assertCanBeConfirmed(): void {
    if (this.status !== "PENDING") {
      throw new Error("Order is not pending");
    }
  }

  confirm(
    payment: PaymentAuthorization,
    now: Date,
  ): void {
    this.assertCanBeConfirmed();

    if (!payment.approved || !payment.transactionId) {
      throw new Error("Valid payment authorization is required");
    }

    this.status = "CONFIRMED";
    this.confirmedAt = new Date(now.getTime());
    this.transactionId = payment.transactionId;
  }

  currentStatus(): OrderStatus {
    return this.status;
  }

  confirmationDetails(): {
    confirmedAt: Date;
    transactionId: string;
  } | null {
    if (!this.confirmedAt || !this.transactionId) {
      return null;
    }

    return {
      confirmedAt: new Date(this.confirmedAt.getTime()),
      transactionId: this.transactionId,
    };
  }
}
~~~

The caller asks `Order` to confirm. `Order` validates preconditions and updates related state in one place. Internal fields cannot be arbitrarily mutated by callers.

The example copies `Date` objects to prevent callers from mutating internal `Date` instances by reference. In real systems, use immutable `Instant`/value objects and appropriate persistence mappers.

### 4.3. Caller still orchestrates results from Payment

The application service remains responsible for calling the payment provider and passing the result into `Order`:

~~~ts
interface PaymentAuthorizationGateway {
  authorize(orderId: string): Promise<PaymentAuthorization>;
}

interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface Clock {
  now(): Date;
}

class ConfirmOrder {
  constructor(
    private readonly payments: PaymentAuthorizationGateway,
    private readonly orders: OrderRepository,
    private readonly clock: Clock,
  ) {}

  async execute(order: Order): Promise<void> {
    order.assertCanBeConfirmed();
    const authorization = await this.payments.authorize(order.orderId());
    order.confirm(authorization, this.clock.now());
    await this.orders.save(order);
  }
}
~~~

In this example, `ConfirmOrder` orchestrates a use case. `PaymentAuthorizationGateway` is an external port; `Order` holds confirmation rules. The caller does not directly read or assign state fields.

In a distributed flow, handling a scenario where payment was authorized yet saving `Order` fails requires idempotency, retries, and possibly compensating actions. Moving rules back to owners does not by itself solve atomicity across multiple systems.

## 5. Apply encapsulation to collections and nested objects

### 5.1. Do not expose mutable collections

If `Order` exposes its line-item array directly, callers can add, delete, or edit lines without going through rules:

~~~ts
const lines = order.lines;
lines.push(newLine);
~~~

The owner loses control over quantities, totals, or valid statuses.

Instead, keep the collection private and expose meaningful operations:

~~~ts
type OrderStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinorUnits: number;
}>;

class Order {
  private readonly lines: OrderLine[] = [];
  private status: OrderStatus = "PENDING";

  addLine(line: OrderLine): void {
    if (this.status !== "PENDING") {
      throw new Error("Cannot change a confirmed order");
    }

    if (line.quantity <= 0) {
      throw new Error("Quantity must be positive");
    }

    this.lines.push(line);
  }

  lineItems(): readonly OrderLine[] {
    return this.lines.map((line) => ({ ...line }));
  }

  totalMinorUnits(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.quantity * line.unitPriceMinorUnits,
      0,
    );
  }
}
~~~

This example assumes `OrderLine` is immutable or safely copyable. Marking only the return type as `readonly` is insufficient if inner objects remain mutable and shared by reference. Use immutable value objects or return suitably copied snapshots.

### 5.2. Replace generic setters with business actions

APIs like `setStatus("CONFIRMED")` or `setBalance(0)` allow callers to bypass business preconditions.

Prefer intention-expressing actions:

- `confirm(payment, time)`
- `cancel(reason)`
- `reserve(quantity)`
- `release(reservationId)`
- `changeAddress(address)`

The owner decides which operations are valid and updates related state. Do not create methods for every field if no behavior or invariant needs protection.

### 5.3. Do not return internal persistence entities outside

ORM entities can contain lazy-loaded relationships, proxies, mutable collections, or persistence metadata. If application or API layers receive these entities directly, outer layers can accidentally trigger queries, mutate state, or couple to mapping details.

Repositories/adapters should convert persistence entities to domain objects or contracted DTOs. The domain does not need to know about lazy-loading proxies or database column names.

## 6. Apply Tell, Don't Ask without creating a God Object

### 6.1. Move behavior to the owner when the owner has full context

A rule belongs in the owner if the owner has sufficient data and responsibility to protect it. For example, `Order` calculates total from its lines; `Address` normalizes addresses; `Account` checks balance before recording a debit.

Do not move logic into an owner merely because it holds one field used in a calculation. Ask which domain the rule belongs to and who owns the invariant.

### 6.2. Keep orchestration in the application layer

If behavior must coordinate multiple aggregates or services, an application use case can serve as the orchestrator:

~~~ts
type TransferInput = {
  sourceAccountId: string;
  targetAccountId: string;
  amount: number;
};

interface Account {
  debit(amount: number): void;
  credit(amount: number): void;
}

interface AccountRepository {
  get(accountId: string): Promise<Account>;
  save(account: Account): Promise<void>;
}

interface TransferLedger {
  record(source: Account, target: Account, amount: number): Promise<void>;
}

class TransferFunds {
  constructor(
    private readonly accounts: AccountRepository,
    private readonly ledger: TransferLedger,
  ) {}

  async execute(input: TransferInput): Promise<void> {
    const source = await this.accounts.get(input.sourceAccountId);
    const target = await this.accounts.get(input.targetAccountId);

    source.debit(input.amount);
    target.credit(input.amount);

    await this.ledger.record(source, target, input.amount);
    await this.accounts.save(source);
    await this.accounts.save(target);
  }
}
~~~

`Account` owns debit/credit rules. `TransferFunds` coordinates both accounts and the ledger. Do not force one `Account` to know how to look up another `Account` or access its own repository.

This example illustrates responsibility boundaries only. An actual money transfer requires appropriate transactions or distributed workflows, currency checks, idempotency, concurrency handling, and compensation.

### 6.3. Avoid turning an owner into a catch-all service

An object should not accept every dependency and expose dozens of methods just to spare callers from calling other objects. That can create a God Object and concentrate coupling.

An owner needs:

- One clear responsibility.
- Control over its data or rules.
- A small API tailored to consumer needs.
- No orchestration of out-of-scope capabilities.
- No unnecessary knowledge of infrastructure details.

If a method requires multiple external dependencies, check whether it is actually orchestration belonging in the application layer.

### 6.4. Tell, Don't Ask does not forbid queries

A read query such as fetching a display name or creation date does not need to be turned into a command. Reading data is valid when callers need it and the contract is clearly designed.

The principle helps most when callers pull out many details to execute a rule themselves or depend on internal representation. Avoid creating `getX`-style methods purely as syntax wrappers if callers still need to know the whole structure and assemble logic themselves.

## 7. Design public APIs around caller needs

### 7.1. Expose intent, hide representation

A good API tells callers what they can ask for:

~~~ts
interface OrderView {
  id: string;
  status: OrderStatus;
  totalMinorUnits: number;
}

interface OrderApplication {
  confirm(orderId: string): Promise<void>;
  cancel(orderId: string, reason: string): Promise<void>;
  getSummary(orderId: string): Promise<OrderView>;
}
~~~

Callers do not need to know how `Order` stores line items, payment metadata, or internal state. The application boundary offers suitable commands and queries.

### 7.2. Use DTOs for data crossing boundaries

DTOs fit when data crosses API, message, module, or process boundaries. DTOs should represent stable schemas and avoid exposing internal mutable objects.

A DTO does not need to carry domain behavior. Convert between DTOs and domain models at boundaries.

### 7.3. Separate commands and queries when goals differ

Commands request state changes; queries return data to read. The two may require different APIs and models.

For example:

- `ConfirmOrder` is a command.
- `GetOrderSummary` is a query.
- The `Order` domain object protects confirmation rules.
- The `OrderSummary` DTO serves screens or APIs.

Do not force clients to load an entire aggregate just to display a summary. Equally, do not let clients mutate aggregates via a generic update DTO if doing so bypasses invariants.

### 7.4. Match encapsulation level to the boundary

Within a single module, rich domain objects can be used. Across service boundaries, exchange DTOs, commands, or event schemas. Do not pass live runtime objects, proxies, or internal classes over the network.

Encapsulation depth depends on scope:

- Within an object: private fields and methods.
- Within a module: small public API, package-private implementations.
- Between services: versioned API/message contracts.
- With databases: repositories/adapters and mapping models.

## 8. Testing after moving access back to the owner

### 8.1. Test invariants at the owner

Once `Order` owns confirmation, tests for `Order` should check:

- Only `PENDING` orders can be confirmed.
- Payment must be approved and have a transaction ID.
- `confirmedAt` and `transactionId` are updated together.
- Calling `confirm` a second time is rejected or handled idempotently per contract.

Tests do not need to construct application services, repositories, or HTTP clients to verify these rules.

### 8.2. Test callers through contracts

Tests for `ConfirmOrder` should focus on orchestration:

- Obtaining authorization from the payment port.
- Calling `Order`'s confirm behavior.
- Saving `Order` after successful confirmation.
- Not saving if authorization or confirmation fails.

You do not need to re-test every internal detail of `Order` inside caller tests if invariants already have dedicated tests.

### 8.3. Tests should not depend on representation

A useful check is changing how data is stored inside the owner while preserving the public contract. If many caller tests break simply because internal structure changed, the boundary may still be leaking.

For example, replacing `Customer.profile.address` with `Customer.contactAddress` should not break tests of `ShippingLabelService` if the service only calls `shippingAddress()`.

### 8.4. Contract tests and integration tests

If an owner exposes APIs to multiple modules or adapters, contract tests can protect semantics. Integration tests verify persistence mapping, serialization, and real transactions.

Do not rely on domain unit tests to assume database mappings work. Likewise, avoid using integration tests for every pure validation branch.

## 9. Workflow for refactoring internal detail access

When discovering callers reaching deep into another object, follow these steps:

1. **Locate access paths:** note the chain of fields, getters, collections, or setters callers use.
2. **Identify intent:** does the caller need data for display, calculation, or state mutation?
3. **Locate the owner:** determine which component owns the data and related invariants.
4. **Name by intent:** create a method or value object expressing the caller's need without copying the getter chain.
5. **Move rules to the owner:** move validation, calculations, or state transitions needing protection to the right place.
6. **Tighten state mutability:** convert fields to private, immutable collections, or snapshots.
7. **Update callers:** switch to the new contract and remove access to the old representation.
8. **Extract adapters if needed:** keep vendor formats, ORM, and transport at boundaries.
9. **Write tests:** verify invariants in the owner and orchestration in callers.
10. **Find remaining consumers:** check imports, getter chains, direct field mutations, and public API leaks.
11. **Remove old APIs:** delete only after all callers have migrated and compatibility is addressed.
12. **Re-measure impact:** check whether the number of consumers depending on internal structure and test complexity decreased.

Avoid changing representation and removing the old API in a single step if multiple uncontrolled consumers exist. Add the new API, migrate callers, then deprecate and remove the old API on schedule.

## 10. Common mistakes when moving access to owners

### 10.1. Merely wrapping a getter chain in a new method

If the new method still returns the whole mutable object graph, callers remain coupled to internal structure. Return meaningful concepts or snapshots and restrict mutation rights.

### 10.2. Putting all logic into entities

An entity should not handle HTTP, SQL, email, logging, or provider calls simply because it owns data. Keep domain behavior in the domain; keep I/O and orchestration at adapter/application boundaries.

### 10.3. Creating too many getters and setters

An API with dozens of getters/setters can still expose representation. Expose only data callers genuinely need and provide actions that protect invariants.

### 10.4. Returning internal collections directly

Callers can mutate the collection and break invariants. Return immutable views or snapshots, and expose validated mutation methods.

### 10.5. Moving logic to the wrong owner

If a report aggregates data across multiple aggregates, do not force one aggregate to access repositories or call other aggregates. A query service or read model may be a better fit.

### 10.6. Treating Tell, Don't Ask as an absolute rule

Not every query must become a command. Callers still need to read data through clear APIs. Use the principle to reduce logic tied to internal details, not to invent unnecessary abstractions.

### 10.7. Keeping old and new APIs side by side indefinitely

Two ways of accessing the same state can create inconsistent behavior. Plan migration, deprecation, and removal of the old API once consumers move.

## 11. Review checklist

- [ ] Are callers traversing multiple object levels to obtain a business concept?
- [ ] Are callers computing values the owner should be responsible for?
- [ ] Are callers mutating multiple related fields directly and risking broken invariants?
- [ ] Has the true owner of the data and rules been identified?
- [ ] Does the new API express intent rather than exposing representation?
- [ ] Are returned collections and objects immutable or safely copied?
- [ ] Is domain behavior kept separate from HTTP, ORM, and vendor SDKs?
- [ ] Does multi-owner orchestration remain in an appropriate application layer?
- [ ] Is a query/read model more suitable than loading a full aggregate?
- [ ] Are DTOs and domain objects converted at boundaries?
- [ ] Are invariant tests at the owner and orchestration tests at callers clearly separated?
- [ ] Do any consumers still access the legacy structure directly?
- [ ] Is there a plan to deprecate and remove the old API?
- [ ] Did the refactor reduce leaked internal knowledge rather than just reducing line or getter counts?

**Conclusion:** When callers must know numerous fields, child objects, or internal rules of another component, representation changes ripple across many places. Move protected access and behavior back to the true owner, expose intention-revealing contracts, keep collections and state controlled, and let the application layer continue orchestrating independent owners. Use DTOs/read models at appropriate read boundaries and keep adapters outside the domain. The goal is for each component to guard its own data and rules so callers only need to know what they can request and the outcomes they are promised.
