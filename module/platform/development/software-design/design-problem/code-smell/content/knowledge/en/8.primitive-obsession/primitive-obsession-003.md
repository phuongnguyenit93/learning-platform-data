# Recognizing Strings Representing Money, Identifiers, Addresses, and Statuses

Suppose a retail system passes four strings together: **"12.30"** is a monetary amount, **"ORD-A1B2C3"** is an order ID, **"12 Đường A, Quận B"** is an address, and **"confirmed"** is a status. In TypeScript, all four can be declared as **string**. The compiler does not automatically know that one string must be added under monetary rules, one string must not be confused with a customer ID, an address is needed for delivery, and a status may only transition through valid steps.

That is the starting point for recognizing **Primitive Obsession**: using simple types such as string, number, or boolean to carry rich domain meanings, forcing validation rules and valid operations to be reinterpreted in many places. However, **seeing a string is not automatically a code smell**. Data in JSON, forms, logs, and input interfaces often begins as strings; many free-form or strictly local values also do not need a dedicated class.

This lesson focuses on distinguishing **string as a representation format** from **the domain concept represented by the string**, examining money, identifiers, addresses, and statuses specifically. The evaluation approach aligns with the Code Smell module: use context, tests, and maintenance evidence to decide when to create value objects, specialized types, enums, or state-transition APIs; avoid mechanically replacing every primitive.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why two strings with the same technical type can still carry **different semantics, units, rules, and lifecycles**.
2. Recognize signs of Primitive Obsession in flows handling **money**, **identifiers**, **addresses**, and **statuses**.
3. Distinguish **untrusted input**, **validated domain values**, and **serialized representations** used for data exchange.
4. Apply techniques such as **Replace Primitive with Object**, **Introduce Parameter Object**, specialized ID types, unions/enums, and state-transition APIs when there is a clear design reason.
5. Preserve correct behavior with tests and evaluate risks regarding compatibility, complexity, performance, and change scope.

## 2. String Is a Storage Type, Not Necessarily a Domain Type

A string can represent free-form text, money, a phone number, a customer ID, an appointment date, a status, an address, or a JSON snippet. These values may look alike at the character level yet **differ in their valid operations**.

| Value | String form you may encounter | Questions a plain string type cannot answer |
| --- | --- | --- |
| Money | **"12.30"** | Which currency? Are decimals valid? Can it be added to a value in another currency? |
| Identifier | **"ORD-A1B2C3"** | Order, customer, or payment ID? Does this format belong to the current system? |
| Address | **"12 Đường A, Quận B"** | Does it include country, city, postal code, or secondary address lines? Is it sufficient for shipping? |
| Status | **"paid"** | Status of a payment or an order? Is transitioning from the current status to this value allowed? |
| Free-form text | **"Deliver after 5 PM"** | This may genuinely just be a note, requiring no dedicated domain object |

**Primitive Obsession** is suspect when code exhibits one or more signs:

- The same **string** type stands in for multiple concepts, making arguments easy to pass in the wrong order.
- The same parsing, format-checking, or unit-conversion rules appear repeatedly across multiple modules.
- Functions keep inspecting which characters or prefix a string contains, or whether it equals a "magic string," to make business decisions.
- Related values always travel together in a long parameter group, without a named concept or contract for that group.
- Code repeatedly concatenates/splits strings and then assumes the data is valid.
- A string can be updated directly without checking the previous state or transition permissions.

Yet you should not immediately replace every string with a class. Check **which meaning actually needs protection**, change frequency, how many places consume the data, and the added cost of specialized types.

### 2.1. Critical Boundary: Untrusted Data vs. Domain Data

~~~mermaid
flowchart LR
    A["HTTP / form / JSON: raw string"] --> B["Parse, validate structure"]
    B --> C["Meaningful domain value"]
    C --> D["Business rules and behavior"]
    D --> E["Serialize per API / storage contract"]
~~~

At the HTTP boundary, **strings are normal**: that is how many protocols exchange data. Primitive Obsession usually arises when the rest of the application continues treating every value as a string and repeatedly guessing and re-checking its meaning. Validated conversion at the boundary lets internal code work with **values that carry a contract**.

Conversely, a specialized TypeScript type protects only at compile time. Data from the network or database still requires **runtime validation**; a type cast with **as** does not validate data on its own.

## 3. Money: Decimal Strings Do Not Carry Enough Monetary Rules

### 3.1. Suspicious Sign

~~~ts
function calculateInvoiceTotal(price: string, shipping: string): string {
  return String(Number(price) + Number(shipping));
}

calculateInvoiceTotal("0.10", "0.20"); // May yield "0.30000000000000004".
~~~

This example has several distinct issues:

1. **"0.10"** does not state whether it is USD, VND, or another unit.
2. **Number** uses binary floating-point, where certain decimals cannot be represented accurately; results can drift if added and rounded arbitrarily.
3. **Number("")** yields 0 and **Number("1e3")** yields 1000; both may violate the monetary input contract.
4. There are no rules for decimal places, negative numbers, maximum magnitude, or compatible currencies.
5. Returning a string forces downstream consumers to parse and decide formatting again.

This is a case **at risk of Primitive Obsession**, because monetary validation rules and operations are being inferred from strings at every usage site. If you only need to display an amount already computed accurately by the domain, a pre-formatted string in the UI can be completely appropriate.

### 3.2. Explicit Model: Minor Units and Currency

For a simple system using only USD, amounts can be represented in **cents**, using integers and a responsible type. The example below uses **bigint** to avoid floating-point error when adding integers; real systems also need amount bounds per their contract.

~~~ts
class UsdAmount {
  private constructor(readonly cents: bigint) {}

  static fromDecimalString(raw: string): UsdAmount {
    const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(raw);
    if (!match) throw new Error("INVALID_USD_AMOUNT");

    const whole = BigInt(match[1]);
    const fraction = BigInt((match[2] ?? "").padEnd(2, "0"));
    return new UsdAmount(whole * 100n + fraction);
  }

  add(other: UsdAmount): UsdAmount {
    return new UsdAmount(this.cents + other.cents);
  }

  toDecimalString(): string {
    const whole = this.cents / 100n;
    const fraction = (this.cents % 100n).toString().padStart(2, "0");
    return whole.toString() + "." + fraction;
  }
}

const total = UsdAmount.fromDecimalString("0.10")
  .add(UsdAmount.fromDecimalString("0.20"));

console.log(total.toDecimalString()); // "0.30"
~~~

This example intentionally accepts only **non-negative USD amounts**, with at most two decimal places and a period as the decimal separator, disallowing currency symbols, commas, or spaces. **UsdAmount** gathers parsing, unit, and addition rules in one place, so a caller cannot accidentally add a **CustomerId** to money.

Keep the example's limitations in mind:

- **VND, JPY**, and many other currencies have minor-unit rules different from USD; never assume every currency has two decimal places.
- **bigint** does not automatically serialize to JSON with a plain **JSON.stringify** call. The API boundary must convert it to a decimal string or an agreed format.
- If supporting multiple currencies, the model needs a **currency code** along with operations that permit addition only when currencies match; foreign exchange is a separate domain operation with rates and timestamps.
- Division, allocation, taxes, unit rounding, and value limits need specific policies; the class above does not handle those cases.

Naming it **Money**, **UsdAmount**, or **Price** must reflect its actual scope. List price, collected amount, and refunded amount may share unit types yet still have **distinct meanings and lifecycles**.

### 3.3. When Is a String Still Appropriate for Money?

In an input form **"12.30"** or a public JSON API specifying money as a decimal string, using a string is normal. The key is to **parse and validate at the boundary**, then pass the verified value into calculation logic. If you merely store a string to display notification text verbatim, a Money object may be unnecessary.

## 4. Identifiers: Strings with the Same Technical Type but Different Roles

### 4.1. Sign: Swapped IDs Still Pass the Compiler

~~~ts
function loadOrder(orderId: string): Promise<OrderRecord> {
  // Example signature: query an order by ID.
  throw new Error("NOT_IMPLEMENTED");
}

function loadCustomer(customerId: string): Promise<CustomerRecord> {
  throw new Error("NOT_IMPLEMENTED");
}

declare const customerId: string;
loadOrder(customerId); // Valid as string type, yet wrong domain.
~~~

**OrderRecord** and **CustomerRecord** are purely illustrative models. The important point is that a customer ID string can be passed into the order-loading function without TypeScript objecting.

When a system has many IDs, a shared primitive type increases the risk of mixing up **orderId**, **customerId**, **invoiceId**, and **paymentId**; relying solely on parameter names is easy to miss in multi-argument functions.

### 4.2. Specialized Identifier Types and Boundary Validation

A lightweight option in TypeScript is a **branded type**: at runtime the data remains a string, yet the compiler distinguishes different ID kinds.

~~~ts
declare const idBrand: unique symbol;

type OrderId = string & {
  readonly [idBrand]: "OrderId";
};

type CustomerId = string & {
  readonly [idBrand]: "CustomerId";
};

function parseOrderId(value: unknown): OrderId {
  if (
    typeof value !== "string" ||
    !/^ORD-[A-Z0-9]{6}$/.test(value)
  ) {
    throw new Error("INVALID_ORDER_ID");
  }
  return value as OrderId;
}

function parseCustomerId(value: unknown): CustomerId {
  if (
    typeof value !== "string" ||
    !/^CUS-[A-Z0-9]{6}$/.test(value)
  ) {
    throw new Error("INVALID_CUSTOMER_ID");
  }
  return value as CustomerId;
}

function findOrder(id: OrderId): void {
  // Use validated order ID.
}

const orderId = parseOrderId("ORD-A1B2C3");
const customerId = parseCustomerId("CUS-A1B2C3");
findOrder(orderId);
// findOrder(customerId); // TypeScript reports a type error.
~~~

The **ORD-** and **CUS-** patterns merely illustrate a **hypothetical format contract**; do not impose them on a real system if IDs are UUIDs, ULIDs, auto-increment integers, or opaque unprefixed strings. If an ID is issued by an external system, validate only what the protocol actually guarantees.

**A branded type is a compile-time guardrail**, not a security mechanism: developers can still cast, and data from JSON/databases does not automatically become an OrderId. Therefore, **parseOrderId** is where runtime checking happens while centralizing format rules. Use a real value object if an ID needs behavior, normalization, comparison, or stricter runtime boundaries.

### 4.3. Distinguish Structural Validity from Business Existence

An order ID with a valid format **does not prove that order exists**. Validating structure is different from checking a data store, access permissions, or ownership relationships. Do not name a regex-only check **validateOrderExists**. Express each accurately:

- **parseOrderId**: reads and validates the representation format.
- **findOrder**: queries an order matching the ID.
- **canAccessOrder**: checks access permissions in the user's context.

These three operations may sit in different layers. Specialized ID types reduce mix-ups without replacing permission checks or data constraints.

## 5. Addresses: Free-Form String, Value Object, or Multi-Part Data?

### 5.1. Risks of a Single Address String

~~~ts
function createShipment(address: string): void {
  const parts = address.split(",");
  const city = parts[1]?.trim();
  // Assumes every address shares the same comma-delimited structure.
  console.log(city);
}
~~~

An address formatted as **"Street, ward, city, country"** quickly turns into unreliable data if multiple modules split it themselves. Address conventions vary by country, language, and user input habits. Commas can appear inside building names; an incomplete address or one with special landmarks will not necessarily split along a universal structure.

If the system needs to calculate shipping fees by country, generate labels by city, and check service coverage areas, a single string **does not provide the meaningful fields reliably**.

### 5.2. A Data Type Reflecting Real Needs

~~~ts
type PostalAddress = Readonly<{
  line1: string;
  line2?: string;
  city: string;
  countryCode: string;
  postalCode?: string;
}>;

function createPostalAddress(input: {
  line1: string;
  line2?: string;
  city: string;
  countryCode: string;
  postalCode?: string;
}): PostalAddress {
  const line1 = input.line1.trim();
  const city = input.city.trim();
  const countryCode = input.countryCode.trim().toUpperCase();

  if (!line1 || !city || !/^[A-Z]{2}$/.test(countryCode)) {
    throw new Error("INVALID_ADDRESS_FIELDS");
  }

  return Object.freeze({
    line1,
    ...(input.line2?.trim() ? { line2: input.line2.trim() } : {}),
    city,
    countryCode,
    ...(input.postalCode?.trim()
      ? { postalCode: input.postalCode.trim() }
      : {})
  });
}

const shippingAddress = createPostalAddress({
  line1: "12 Example Street",
  city: "Ho Chi Minh City",
  countryCode: "VN"
});
~~~

**PostalAddress** is an example of a data group with shared meaning. The factory checks the minimum fields of the **illustrative contract**, returns an object whose fields cannot be reassigned at the TypeScript level, and shallow-freezes it at runtime.

However, **this is not a global shipping-address validator**:

- Two alphabetical characters do not prove **countryCode** belongs to the list of supported countries.
- Some countries or regions use different address structures; do not enforce postal codes with a single regex.
- Verifying that an address exists and is deliverable may require reference data, carrier normalization, or recipient confirmation.
- **Object.freeze** freezes only direct properties; if an object contains nested data, consider an appropriate immutability mechanism.
- Shipping and billing addresses may share fields yet follow different business rules; do not merge them automatically if they need to evolve independently.

A free-form address for internal notes or a product that does not yet process individual components can still be an **appropriate string**. **Introduce Parameter Object** adds value when related fields consistently travel together or must be validated, compared, or formatted under the same contract.

### 5.3. An Address Is Not Forever Immutable Across Time

Users can update their account address; a placed order may need to keep a **snapshot of the shipping address at confirmation time**. Therefore ask **who owns which address copy and whether it should change with the profile address**. Creating a value object solves only the shape of the value; ownership and lifecycle remain separate design questions.

## 6. Statuses: Constant Strings Do Not Protect Lifecycle

### 6.1. Typos and Values Outside the Allowed Set

~~~ts
function sendOrder(order: { status: string }): void {
  if (order.status === "confirmed") {
    order.status = "shippd"; // Typo, yet still a valid string.
  }
}
~~~

A **status: string** field permits any value, including typos. Adding a **union type** or enum is a small step to describe the allowed value set:

~~~ts
type OrderStatus = "draft" | "confirmed" | "shipped" | "cancelled";

function renderOrderStatus(status: OrderStatus): string {
  switch (status) {
    case "draft": return "Draft";
    case "confirmed": return "Confirmed";
    case "shipped": return "Shipped";
    case "cancelled": return "Cancelled";
  }
}
~~~

TypeScript prevents **"shippd"** in type-checked code, yet a union **does not guarantee valid state transitions**. A direct assignment from **draft** to **shipped** still compiles if the field is mutable.

### 6.2. State-Transition Rules Need Behavior

~~~ts
class Order {
  private phase: OrderStatus = "draft";

  get status(): OrderStatus {
    return this.phase;
  }

  confirm(): void {
    if (this.phase !== "draft") {
      throw new Error("CANNOT_CONFIRM");
    }
    this.phase = "confirmed";
  }

  ship(): void {
    if (this.phase !== "confirmed") {
      throw new Error("CANNOT_SHIP");
    }
    this.phase = "shipped";
  }

  cancel(): void {
    if (this.phase !== "draft" && this.phase !== "confirmed") {
      throw new Error("CANNOT_CANCEL");
    }
    this.phase = "cancelled";
  }
}
~~~

The **Order** class holds internal state and permits only transitions defined in the illustrative model. There is no public setter allowing callers to assign **status** arbitrarily. This addresses the **lifecycle**, going further than replacing a string with an enum.

In a real product, transitioning to **shipped** may require a tracking number, payment confirmation, and inventory verification; those conditions must come from business rules and be verified with tests. Cancelling an order may trigger a refund or release reserved stock. The example above **only illustrates transition control**, not a complete lifecycle.

### 6.3. Do Not Confuse Statuses of Different Objects

**paid** may be a status belonging to **Payment**, whereas **confirmed** and **shipped** belong to **Order**. If both use **status: string**, assigning **"paid"** as an order status can slip through the code. Use **OrderStatus** and **PaymentStatus** to separate the two concepts, and let the appropriate component orchestrate their relationship.

When reading from or writing to JSON or a database, status strings still need parsing and validation:

~~~ts
function parseOrderStatus(value: unknown): OrderStatus {
  if (
    value === "draft" ||
    value === "confirmed" ||
    value === "shipped" ||
    value === "cancelled"
  ) {
    return value;
  }
  throw new Error("INVALID_ORDER_STATUS");
}
~~~

**Belonging to the valid value set** does not mean the next status is **valid relative to the previous status**. These are two separate verification layers: structural validation on input ingestion, and transition validation when executing behavior.

## 7. Combined Example: Four Strings Entering One Request

An endpoint receives a request to create a shipment order. The initial source code may look concise:

~~~ts
function registerShipment(
  orderId: string,
  customerId: string,
  declaredValue: string,
  shipTo: string,
  status: string
): void {
  if (status === "confirmed") {
    console.log(orderId, customerId, Number(declaredValue), shipTo);
  }
}
~~~

This function has no way to distinguish order ID from customer ID; it can receive malformed monetary amounts, incomplete addresses, misspelled statuses, or syntactically valid statuses that violate the lifecycle. Looking merely at **line count** hides these risks.

A more meaningful organization separates the **input DTO** from the **validated command**, with each field obeying its own rules:

~~~ts
type ShipmentRequestDto = {
  orderId: unknown;
  customerId: unknown;
  declaredValueUsd: unknown;
  shippingAddress: unknown;
  orderStatus: unknown;
};

type RegisterShipmentCommand = Readonly<{
  orderId: OrderId;
  customerId: CustomerId;
  declaredValue: UsdAmount;
  shippingAddress: PostalAddress;
  orderStatus: OrderStatus;
}>;

function parseShipmentRequest(
  raw: ShipmentRequestDto
): RegisterShipmentCommand {
  if (typeof raw.declaredValueUsd !== "string") {
    throw new Error("INVALID_DECLARED_VALUE");
  }
  if (
    typeof raw.shippingAddress !== "object" ||
    raw.shippingAddress === null ||
    Array.isArray(raw.shippingAddress)
  ) {
    throw new Error("INVALID_ADDRESS");
  }

  const address = raw.shippingAddress as Record<string, unknown>;
  if (
    typeof address.line1 !== "string" ||
    typeof address.city !== "string" ||
    typeof address.countryCode !== "string" ||
    (address.line2 !== undefined && typeof address.line2 !== "string") ||
    (address.postalCode !== undefined &&
      typeof address.postalCode !== "string")
  ) {
    throw new Error("INVALID_ADDRESS");
  }

  return {
    orderId: parseOrderId(raw.orderId),
    customerId: parseCustomerId(raw.customerId),
    declaredValue: UsdAmount.fromDecimalString(raw.declaredValueUsd),
    shippingAddress: createPostalAddress({
      line1: address.line1,
      line2: address.line2 as string | undefined,
      city: address.city,
      countryCode: address.countryCode,
      postalCode: address.postalCode as string | undefined
    }),
    orderStatus: parseOrderStatus(raw.orderStatus)
  };
}
~~~

This example combines the functions and types introduced above; the declarations are grouped in the same chapter for sequential learning, not as a standalone file with a full persistence API. **parseShipmentRequest** is responsible only for **checking input shape and input semantics**. It does not prove the order exists, that the customer has permission to create a shipment, that the declared amount matches the order's amount, or that the order is actually eligible to transition to shipped.

In a real implementation, the use case must **load authoritative state** from the repository, verify the order–customer relationship and action permissions, and request the state transition through the domain. **Do not trust an orderStatus field sent by the client to decide that an order is confirmed**: that is merely input data, not the source of truth. If the client has no reason to send status, remove it from the DTO and read directly from Order.

The key takeaway is that remodeling strings **clarifies the contract** while exposing business checks that data types alone cannot solve.

## 8. Choosing the Right Refactoring Technique

| Verified sign | Improvement direction that may fit | Risk of mechanical application |
| --- | --- | --- |
| Money strings parsed and added in many places | **Replace Primitive with Object**, using a monetary type and proper rounding policy | Creating a generic Money while forgetting currency or using wrong units |
| Multiple IDs of type string easily swapped | **Branded types**, value objects, or specialized ID types with parsers | Imposing arbitrary regexes that reject valid IDs; mistaking casts for runtime checks |
| Address components always travel together | **Introduce Parameter Object**, **Extract Class**, or value object | Forcing every global address into a rigid structure, losing free-form user data |
| Status passed arbitrarily as a string | Union/enum with parser and **Encapsulate Field** | Changing only the type while leaving callers free to mutate it, bypassing lifecycle |
| Many places validate the same value | Centralize **rule ownership**, move methods to the rightful place | Merging syntactically similar rules belonging to independent business flows |
| Function takes many strings of the same kind | **Introduce Parameter Object** or split responsibilities when needed | Dumping all parameters into a data bag with no invariants or meaning |

A sound strategy usually starts at **input boundaries** before moving deeper into the domain. For example, instead of changing every field system-wide at once, first create **OrderId** and its parser at the API, migrate one tested use case to the new type, and then expand to related callers. An incremental approach lowers the risk of breaking contracts.

### 8.1. Naming and Responsibility Must Go Together

A **Money** class exposing a single public string field where callers still parse, add, and round on their own does not solve Primitive Obsession. Likewise, an **Address** class wrapping a string while callers keep calling **split(",")** externally adds almost no value.

A **value object** is genuinely useful when it carries **value semantics**, valid operations, invariants, or validation rules. You do not have to use a class: a **readonly record**, union type, branded type, constructor/factory, and pure functions with clear contracts can achieve the same goal.

### 8.2. Boundary Between Data Type and State Owner

An **OrderStatus** is a state-classification type; **Order** itself or the lifecycle-owning component is responsible for deciding transitions. Creating an enum while still letting every controller, batch job, and repository mutate status directly leaves **Shotgun Surgery** and invariant violations intact.

Conversely, **Money** typically carries **value** semantics and can be created immutably without needing an entity lifecycle. Choose the model according to the nature of the concept—do not force everything into the same object structure.

## 9. Verifying with Tests and Changing Data

### 9.1. Testing Valid and Invalid Boundary Values

Example with the parsers above:

~~~ts
import assert from "node:assert/strict";

assert.equal(
  UsdAmount.fromDecimalString("12.3").toDecimalString(),
  "12.30"
);
assert.equal(
  UsdAmount.fromDecimalString("0.10")
    .add(UsdAmount.fromDecimalString("0.20"))
    .toDecimalString(),
  "0.30"
);
assert.throws(
  () => UsdAmount.fromDecimalString("12,30"),
  /INVALID_USD_AMOUNT/
);
assert.throws(
  () => UsdAmount.fromDecimalString("12.345"),
  /INVALID_USD_AMOUNT/
);

assert.equal(parseOrderId("ORD-A1B2C3"), "ORD-A1B2C3");
assert.throws(
  () => parseOrderId("CUS-A1B2C3"),
  /INVALID_ORDER_ID/
);
assert.throws(
  () => parseOrderStatus("shippd"),
  /INVALID_ORDER_STATUS/
);
~~~

These tests prove only the stated cases. For **Money**, also test numeric limits, negative numbers (if allowed), currency conversion, division, and allocation. For **IDs**, test real ID contracts as well as non-existent or unauthorized scenarios. For **Addresses**, test international addresses, Unicode, supported regions, postal data, and preserving user-entered text where needed.

### 9.2. Testing State Rules in the Domain

~~~ts
const order = new Order();
assert.throws(() => order.ship(), /CANNOT_SHIP/);
order.confirm();
order.ship();
assert.equal(order.status, "shipped");
assert.throws(() => order.cancel(), /CANNOT_CANCEL/);
~~~

This example shows that unit tests must protect **state transitions**, not merely verify that an enum lists all labels. In a real system, test with records rehydrated from the database, concurrent requests, and adapter behavior if status participates in distributed transactions.

### 9.3. Choosing Metrics That Answer the Right Questions

| Evidence | Question to answer | Limitation |
| --- | --- | --- |
| Count of same-type primitive parameters | Is there risk of swapping roles, especially in multi-argument functions? | A few clearly scoped local strings are not a problem |
| Number of places parsing/formatting the same value | Are rules duplicated and prone to drifting apart? | Must distinguish shared policy from independent contracts |
| Bugs from wrong units, statuses, or IDs | Is Primitive Obsession causing real cost? | Bugs can stem from causes other than data types |
| History of PRs/commits changing together | Is a decision about money, ID, or status scattered across modules? | A single commit may bundle multiple reasons to change |
| Ability to test parsers/value objects in isolation | Are contracts explicit and guarded at boundaries? | Parser tests do not replace business and integration tests |
| Review, investigation, and bug-fix time | Does the new model help readers grasp meaning faster? | Depends on team experience and change size |

Metrics like **new class count**, **lines reduced**, or **primitive ratio** are only clues. Adding many wrappers can make a design more complex even when the ratio of strings in the domain drops.

## 10. Relating Primitive Obsession to Other Code Smells

| Smell | Observable relationship | Investigation direction |
| --- | --- | --- |
| **Long Method** | One method parses money, splits addresses, checks statuses, and handles policies | Which steps are distinct rules needing names and contracts? |
| **Large Class** | One class holds unrelated status strings, IDs, money, and validation logic | Which responsibility groups change independently, and which invariants belong together? |
| **Duplicate Code** | ID regexes, money formulas, or status strings are checked repeatedly | Do they truly share one contract; where can a parser or policy be centralized? |
| **Feature Envy** | An external service repeatedly reads an object's string fields to decide validity itself | Should the rule live near the value object/entity owning the data? |
| **Shotgun Surgery** | Adding a new status requires editing many string-comparison branches across modules | Can transition rules or decoders be consolidated behind an appropriate boundary? |

Having many strings **does not automatically create** other smells. For instance, an integration system forwarding JSON containing many strings is completely normal. Only when **business-meaningful rules** are scattered, depend in the wrong direction, or force unrelated edits for a single change is there basis to improve structure.

## 11. Cases Where You Should Not Create New Objects

- **Display data or free-form text:** messages, short titles, and product descriptions can be semantically right as strings.
- **Local values with no dedicated rules:** a short string parameter in a single formatting function rarely justifies a value object.
- **Transport contracts requiring strings:** JSON, CSV, URL queries, and external protocols commonly use strings; **convert at the boundary** rather than forcing domain types onto raw payloads.
- **Unverified information:** guessing a regex pattern for Money or ID can create flawed validation that rejects valid data.
- **Wrapping without adding a contract:** a class holding only **value: string** with a public setter and no invariants rarely helps maintainability.
- **Too much abstraction for one operation:** a small app can use a type alias, union, or parser function instead of a full class hierarchy and factories.

The goal is to make **valid behavior easy to express, invalid behavior hard to occur, and meaning clear at usage sites**. There is no requirement for every primitive to vanish from the domain.

## 12. Evidence-Based Refactoring Workflow

1. **Pick a concrete bug or change request.** For example: decimal rounding mismatch on invoices, swapped order and customer IDs, wrong shipping address, or illegal status transition.
2. **Trace the value's path.** Record where it enters, is parsed, validated, converted, computed, persisted, and displayed. Find where policies are decided.
3. **Define the business contract.** For money: unit, currency, decimal places, rounding. For IDs: ID kind and guaranteed format. For addresses: fields genuinely needed. For statuses: allowed set and valid transitions.
4. **Separate structural change from behavior change.** Converting a string to a value object must preserve current rules if it is pure refactoring. Changing API formats, rejecting previously accepted statuses, or altering rounding is a contract change requiring an explicit decision.
5. **Add tests at appropriate boundaries.** Use characterization tests if legacy behavior is unclear; unit tests for parsers/value objects; integration tests for APIs, databases, and external systems.
6. **Take one small step.** Introduce a parser in one place, create a specialized type, switch one use case to the new type, then gradually remove duplicated parsing. Use adapters/mappings for compatibility if needed.
7. **Verify after refactoring.** Can callers still swap IDs? Are there two sources of truth for status? Do serializers and consumers still read money and addresses accurately? Do all critical tests pass?
8. **Measure again on real requests.** Compare the number of places needing edits, bug rate, review effort, and ease of locating rule ownership. Expand the model only when clear benefits appear.

### Deployment Situations Requiring Caution

If database records previously used **"12,30"** per locale, switching the parser to **"12.30"** can render legacy records unreadable. If a status column holds historical values like **"paid"** and **"payment_completed"**, switching to an enum without migration will cause load failures. If an address was stored as one free-form string, auto-splitting into city/country can lose user-entered information.

Therefore, beyond unit tests, include **representative legacy data samples, a compatibility plan, conversion rules, and detection for non-conforming records**. Never alter or discard historical data just to satisfy a new type.

## 13. Case Studies and Suggested Solutions

### Case 1. Both Monetary Amounts Are Strings

~~~ts
function issueRefund(amount: string, currency: string): void {
  // ...
}
~~~

**Question:** Should you immediately create a Money class?

**Hint:** Not enough data yet. You need to know the usage sites, whether money is added/subtracted/divided, number formats, supported currencies, and what the system must guarantee. If refund logic already performs multiple operations or many places check currency independently, a Money value object is a strong candidate. If the function simply forwards payloads to an external API, boundary parsing and transport data may suffice.

### Case 2. Identifiers Sharing the Same Shape

~~~ts
function linkInvoice(orderId: string, invoiceId: string): void {
  // ...
}
~~~

**Question:** Will swapping argument order be caught by TypeScript?

**Hint:** No, if both are strings. You can use specialized **OrderId** and **InvoiceId** types; validate when reading from APIs/databases. If helpful, use a parameter object with named fields to prevent positional mix-ups. However, ID types do not verify that the order or invoice exists or belongs to the same customer.

### Case 3. Single-Line Address

The system stores shipping addresses in an **addressText** field, but a new business requirement needs the country to select a carrier.

**Hint:** Do not write a universal **split(",")** for all addresses. Determine whether new records should require a separate countryCode input or use a normalization service; preserve stored address strings to avoid losing data. You can introduce **PostalAddress** as the contract for new orders and define a strategy for legacy records missing fields.

### Case 4. Correctly Spelled Status Can Still Be Wrong

An order in **draft** status is written directly as **shipped**. **OrderStatus** already declares all four valid labels.

**Hint:** Unions/enums guarantee only that a value belongs to an accepted set; they do not validate **transitions**. You need an Order API or state machine restricting before/after states, along with tests for forbidden transitions. For status sent from clients, always consult the system's authoritative source of truth.

### Case 5. When Primitive Obsession Leads to Shotgun Surgery

Adding a **refunded** status requires editing six files comparing directly against **"paid"**, **"pending"**, and **"failed"**; two other files refer to the refund status with a different string.

**Hint:** Determine whether this status belongs to **Payment** or **Order**, and check valid flows before adding the label. Consolidate the status set, parser, and transition logic in the rightful owner. Reporting adapters, storage, tests, and docs may still legitimately require updates; the number of edited files alone does not prove bad design.

## 14. Key Takeaways

**Primitive Obsession does not mean banning strings.** A raw string can be ideal at communication boundaries or for free-form text. The smell appears when a program repeatedly **guesses and re-implements the semantics** of money, identifiers, addresses, and statuses from strings lacking a clear contract.

Money needs accurate units, currencies, and operations; IDs need distinct roles and validation boundaries; addresses need structures suited to international requirements and data preservation; statuses need both a value set and lifecycle rules. Choose a **value object, specialized type alias, parser, parameter object, or state-transition API** according to actual responsibility, then verify with tests and subsequent changes. Design improvements aim to **reduce confusion and maintenance cost**, not to maximize the number of new types and classes.
