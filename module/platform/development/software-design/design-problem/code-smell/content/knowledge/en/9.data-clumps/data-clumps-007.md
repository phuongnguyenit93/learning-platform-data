# Distinguishing Data Clumps from Primitive Obsession and Long Parameter List

> **Chapter:** Data Clumps  
> **Focus:** Spot data groups with shared meaning that frequently travel together, then distinguish them from primitive-type issues and overly long function signatures. Only introduce objects or domain types when backed by evidence of responsibility, invariants, and maintenance benefit.

## Learning Objectives

After this lesson, you can:

1. Accurately explain **Data Clumps**, **Primitive Obsession**, and **Long Parameter List**; show why all three code smells can co-occur without being synonymous.
2. Detect a data clump in parameter lists, fields across multiple classes, local variables, or cross-layer calls.
3. Distinguish **values traveling together for a domain concept** from parameters that happen to sit side by side in a single use case.
4. Use the "drop one element from the group" test, change history, callers, tests, data, and invariants to test hypotheses.
5. Choose **Introduce Parameter Object**, **Preserve Whole Object**, **Extract Class**, **Value Object**, or keep as-is based on actual responsibility; preserve behavior when refactoring.

## 1. Three Code Smells Viewed Through Three Different Questions

The following symptoms often appear together:

~~~typescript
function createShipment(
  orderId: string,
  street: string,
  city: string,
  postalCode: string,
  countryCode: string,
  requestedAt: Date
): void {
  // ...
}
~~~

Just looking at this signature, we see **many parameters**; the address parameters appear related, and each address field is typed only as **string**. Yet to decide on a refactoring, separate three questions:

| Code Smell | Primary Question | Unit of Observation | What *Cannot* Yet Be Concluded |
| --- | --- | --- | --- |
| **Data Clumps** | Does a **group of values** consistently travel together across multiple locations, expressing one concept? | Field groups, parameters, local variables, or data passed across calls. | Many parameters do not automatically form a clump worth extracting. |
| **Primitive Obsession** | Are we using **string/number/boolean** to represent a domain concept with its own rules, units, or valid values? | One or more primitive values, even in a single-parameter function. | Not every string/number needs a class. |
| **Long Parameter List** | Does the function signature force callers and readers to manage **too many arguments**, risking mix-ups or hindering change? | A function/constructor and its call sites. | Not every parameter needs to be stuffed into one single object. |

**Core distinction:** Data Clumps is about **relationships among pieces of data**; Primitive Obsession is about **expressing semantics via types**; Long Parameter List is about **the call interface and caller burden**.

### 1.1. They Can Co-Occur Without Being the Same Problem

In the opening example:

- **street + city + postalCode + countryCode** can be Data Clumps if they repeatedly appear next to each other across other features and share the meaning of **shipping address**.
- They are represented as **string**; if the application must guarantee valid country codes, market-specific address formatting, or forbid swapping billing and shipping addresses, Primitive Obsession is also present.
- The function has six parameters, which can cause Long Parameter List because it is hard to tell city, postalCode, or countryCode apart in an all-string call.

An **Introduce Parameter Object** change may alleviate all three symptoms in this example. However, if those four strings have independent reasons to change, merging them can produce the wrong model. Verify semantics before picking a technique.

## 2. Identifying Data Clumps: Which Data Truly Belongs Together?

**Data Clumps** are groups of values that tend to appear and be used together across multiple places in code, suggesting the group may represent an **unnamed or unencapsulated concept**.

Common examples:

| Value Group | Where It May Appear | Concept to Verify |
| --- | --- | --- |
| **street, city, postalCode, countryCode** | Shipping API parameters, label formatting, address storage. | **DeliveryAddress** or a postal address, if sharing the same contract. |
| **amount, currencyCode** | Pricing, invoicing, payment processing. | **Money** or a currency-bound monetary value. |
| **startAt, endAt** | Report filters, scheduling, conflict checks. | **TimeInterval**, if sharing interval semantics and boundary rules. |
| **latitude, longitude** | Distance calculation, maps, geofence checks. | **GeoPoint**, with coordinate system and units if needed. |
| **width, height, unit** | Image processing, area, parcel size. | **Dimensions**, with validity rules and shared meaning. |
| **min, max** | Limits, filters, value domains. | **Range**, only when value type and constraints are clear. |

A group of two values can also be Data Clumps. Conversely, five values appearing in a single method are not enough to prove they form a concept.

### 2.1. Where Can Data Clumps Live?

**In function signatures and calls:**

~~~typescript
function formatAddress(
  street: string, city: string, postalCode: string, countryCode: string
): string {
  return [street, city, postalCode, countryCode].join(", ");
}

function calculateDeliveryZone(
  street: string, city: string, postalCode: string, countryCode: string
): string {
  return countryCode === "VN" ? "DOMESTIC" : "INTERNATIONAL";
}
~~~

**In fields of multiple classes:**

~~~typescript
class DeliveryRequest {
  street = "";
  city = "";
  postalCode = "";
  countryCode = "";
}

class ShippingLabel {
  street = "";
  city = "";
  postalCode = "";
  countryCode = "";
}
~~~

If both classes represent a delivery address under the same definition, the four fields may be a clump. Yet if **ShippingLabel** is an issued snapshot while **DeliveryRequest** is unapproved input, they may have **different lifecycles and invariants**. Do not share a mutable object when editing the request address must not alter an already-printed label.

**In local variables and long call paths:**

~~~typescript
const street = input.street;
const city = input.city;
const postalCode = input.postalCode;
const countryCode = input.countryCode;

validateDestination(street, city, postalCode, countryCode);
quoteDelivery(street, city, postalCode, countryCode);
renderDeliveryLabel(street, city, postalCode, countryCode);
~~~

Each variable has a clear name, yet the entire group must pass through multiple steps. If those steps genuinely process the same **address**, passing an object with a clear contract can reduce confusion and reveal meaning.

### 2.2. The "If We Drop One Element" Test

A helpful heuristic when suspecting Data Clumps:

1. Write down the data group that frequently travels together.
2. Mentally drop one value from the group: **does what remains still represent the same concept?**
3. Ask further: **are the values created, validated, passed, and changed together?**
4. Check for shared invariants, such as **startAt < endAt**, **min <= max**, or **amount requiring a currency unit**.

For instance, **amount** lacks sufficient meaning without **currencyCode** in a multi-currency system. The two values have a domain relationship worth naming **Money**.

This test is only a **heuristic**, not a formal law. Addresses in some countries do not require a postal code; missing one field does not necessarily destroy the address concept. Product specifications and supported countries determine which fields are required and which invariants hold.

### 2.3. "Traveling Together" Must Be Understood in Context

Parameters **userId**, **password**, and **requestId** regularly appear in a login use case, yet do not automatically form a long-lived **UserIdentityPasswordRequestId**. They have different reasons to exist: identity, credential, and request correlation.

Conversely, **latitude + longitude** usually represent a point even if they appear in only a few places. Their shared meaning may be strong enough to introduce **GeoPoint**, especially if argument ordering or coordinate bounds must be protected.

**Do not enforce a "must repeat N times" threshold.** Frequency is evidence, whereas meaning, ownership, and change consequences decide the design.

## 3. Primitive Obsession: Can Exist Even Without a Clump

Consider a function with just **one** parameter:

~~~typescript
function markOrderPaid(orderId: string): void {
  // ...
}
~~~

There is no repeated group of values, nor a long parameter list. However, if order identifiers have a mandatory format and can easily be swapped with **customerId**, using **string** for every ID can be Primitive Obsession.

One TypeScript type-level improvement is a **branded type** when IDs need to be distinguished in code:

~~~typescript
declare const orderIdBrand: unique symbol;
type OrderId = string & { readonly [orderIdBrand]: true };

function parseOrderId(raw: string): OrderId {
  if (!/^ord_[a-z0-9]+$/.test(raw)) {
    throw new Error("Invalid order ID");
  }
  return raw as OrderId;
}

function markOrderPaid(orderId: OrderId): void {
  // ...
}
~~~

This type helps the compiler prevent passing arbitrary **string** values in type-checked code, while **parseOrderId** validates data at runtime per the illustrative rule. It **does not guard against explicit type assertions**; someone using **as OrderId** can still bypass validation. The regex rule is an example assumption, not a universal ID format for every product.

### 3.1. When Do Data Clumps and Primitive Obsession Intersect?

~~~typescript
function quotePrice(amount: number, currencyCode: string): number {
  // ...
}
~~~

**amount + currencyCode** can simultaneously be:

- **Data Clumps** if the two values repeat across pricing, reporting, and payment.
- **Primitive Obsession** if the system fails to protect units, precision, minor units, or forbid adding amounts of different currencies.

In that case, a **Money value object** with valid operations and invariants can be better than merely creating **PriceParameters** holding two primitive fields. Yet if the pair is passed once with no significant invariants and a very simple monetary model, a clearly named record may suffice.

### 3.2. Creating an Object Does Not Automatically Cure Primitive Obsession

~~~typescript
type LooseMoney = {
  amount: number;
  currency: string;
};
~~~

This record partially helps with **passing together**, yet still permits **amount = NaN**, **currency = "???"**, or cross-currency addition written manually by callers. When real invariants are required, control construction and operations on the value.

A class named **Money** containing only public fields and getters/setters may offer no more value than a record. The goal is **encapsulating the concept's rules**, not turning every primitive into a class.

## 4. Long Parameter List: An Issue at the Function Call Boundary

**Long Parameter List** refers to a function having so many parameters that its signature, argument order, call sites, or API evolution become hard to manage. There is no single numeric threshold; difficulty depends on types, meaning, and usage.

Example:

~~~typescript
function publishOrder(
  orderId: string,
  actorId: string,
  correlationId: string,
  requestedAt: Date,
  dryRun: boolean,
  locale: string,
  retryLimit: number
): void {
  // ...
}
~~~

The function has seven parameters, several of which are easily confused because they share the **string** type. Yet they **do not necessarily form Data Clumps**: orderId, actorId, correlationId, locale, and retryLimit serve distinct purposes. Dumping all of them into **OrderPublishEverything** does not create a cohesive domain concept.

You can use a **command/request object** at the application boundary:

~~~typescript
type PublishOrderCommand = {
  orderId: string;
  actorId: string;
  correlationId: string;
  requestedAt: Date;
  dryRun: boolean;
  locale: string;
  retryLimit: number;
};

function publishOrder(command: PublishOrderCommand): void {
  // ...
}
~~~

This can mitigate **Long Parameter List** through named properties, making it convenient to pass across use-case layers. However, a command object does not automatically create a data group with **shared lifecycle and invariants**. It is a data shape for a call, not necessarily a domain value object.

### 4.1. Long Parameter List Can Exist Without Data Clumps

In a statistical calculation, a single function might require **dataset**, **samplingMethod**, **confidenceLevel**, **seed**, and **outputFormat**. The parameters describe different aspects of the task; if they are rarely passed as a group elsewhere, there are no Data Clumps. An **options object** can make calls easier to read without forcing it to become a domain entity.

### 4.2. Data Clumps Can Exist Without Long Parameter List

~~~typescript
class MapPin {
  constructor(
    readonly latitude: number,
    readonly longitude: number
  ) {}
}

class DeliveryLocation {
  constructor(
    readonly latitude: number,
    readonly longitude: number
  ) {}
}
~~~

Each constructor has only two parameters—not long. Yet if the same coordinate pair appears throughout the system, it may suggest **GeoPoint**. Even then, verify both places share the same coordinate system and meaning; **MapPin** and **DeliveryLocation** may have separate constraints despite both using a point.

### 4.3. A Function Having Both Data Clumps and Long Parameter List

The opening function **createShipment(orderId, street, city, postalCode, countryCode, requestedAt)** exhibits both symptoms. Grouping the four address values into **DeliveryAddress** shortens the signature while expressing a reusable concept. **orderId** and **requestedAt** remain independent parameters because they do not belong to an address's contents.

## 5. Diagnostic Diagram: Avoiding Diagnosis by Parameter Count Alone

~~~mermaid
flowchart TD
    A["Observe multiple values or parameters"] --> B{"Same group appears and changes in multiple places?"}
    B -- "Yes" --> C["Data Clumps candidate"]
    B -- "No / Unclear" --> D["Do not conclude Data Clumps yet"]
    C --> E{"Group has a shared concept and contract?"}
    E -- "Yes" --> F["Consider Parameter Object / Value Object"]
    E -- "No" --> G["Keep boundary; check syntactic duplication"]
    D --> H{"Signature hard to use due to many parameters?"}
    H -- "Yes" --> I["Long Parameter List: consider options/command object"]
    H -- "No" --> J["May keep as-is"]
    F --> K{"Primitive types allow out-of-range/wrong-unit values?"}
    I --> K
    G --> K
    J --> K
    K -- "Yes" --> L["Check Primitive Obsession and invariants"]
    K -- "No" --> M["Evaluate real cost, tests, and behavior"]
    L --> M
~~~

The diagram is a questioning framework, not an automated selector of refactorings. A data group may **not repeat often** yet still deserve its own type due to critical invariants; conversely, a group repeating many times may be protocol fields intentionally kept flat at integration boundaries.

## 6. Running Example: Delivery Address Passed Through Multiple Functions

Suppose an application receives requests to create shipments, classify shipping zones, and format labels. To focus on data organization, the example uses illustrative rules:

- If country code is **"VN"**, the shipping zone is **DOMESTIC**; other codes are **INTERNATIONAL**.
- The address label joins **street, city, postalCode, countryCode** in order, separated by comma and space.
- Order ID is preserved when creating Shipment.
- The initial version **does not validate** street/city/postalCode/countryCode; initial refactoring will not alter input acceptance.

These rules are purely the example's contract. Real postal address formats depend on countries, regions, supported code tables, and integration requirements.

### 6.1. Before Refactoring: Four Address Fields Appearing Together

~~~typescript
type Shipment = {
  orderId: string;
  destinationLabel: string;
  zone: "DOMESTIC" | "INTERNATIONAL";
};

function formatDeliveryLabelBefore(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): string {
  return [street, city, postalCode, countryCode].join(", ");
}

function classifyDeliveryZoneBefore(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): Shipment["zone"] {
  // The first three parameters are unused in the current zone rule,
  // yet callers must still pass the whole clump.
  return countryCode === "VN" ? "DOMESTIC" : "INTERNATIONAL";
}

function createShipmentBefore(
  orderId: string,
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): Shipment {
  return {
    orderId,
    destinationLabel: formatDeliveryLabelBefore(
      street, city, postalCode, countryCode
    ),
    zone: classifyDeliveryZoneBefore(
      street, city, postalCode, countryCode
    )
  };
}
~~~

**Scoped observations:**

1. **street, city, postalCode, countryCode** always travel together across calls. This is a clear **Data Clumps** candidate.
2. **createShipmentBefore** has five parameters, four of which are **string**, making positional swaps easy. This is a **Long Parameter List** signal.
3. **countryCode** is an unconstrained string; empty or malformed values are accepted. If the domain has specific code sets and invariants, this can indicate **Primitive Obsession**.
4. **classifyDeliveryZoneBefore** uses only **countryCode**; the other three parameters do not serve the current policy. When designing a shared object, do not assume every function must accept the **entire object** if a single field expresses the need better.

Parameter count is only a clue. The main reason to group is that **the four fields together represent an address at the shipment-creation boundary**, passed consistently across steps.

### 6.2. Small Refactoring: Naming the Clump and Preserving Behavior

Create a named data type expressing meaning; in the first step, preserve **the exact same data structure and calculations** without adding validation:

~~~typescript
type DeliveryAddress = Readonly<{
  street: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;

function formatDeliveryLabel(address: DeliveryAddress): string {
  return [
    address.street,
    address.city,
    address.postalCode,
    address.countryCode
  ].join(", ");
}

function classifyDeliveryZone(countryCode: string): Shipment["zone"] {
  return countryCode === "VN" ? "DOMESTIC" : "INTERNATIONAL";
}

function createShipment(
  orderId: string,
  deliveryAddress: DeliveryAddress
): Shipment {
  return {
    orderId,
    destinationLabel: formatDeliveryLabel(deliveryAddress),
    zone: classifyDeliveryZone(deliveryAddress.countryCode)
  };
}
~~~

Notable points:

- **Introduce Parameter Object:** the four-field group gets a name and is passed as one **DeliveryAddress** value.
- **Long Parameter List** is shortened at **createShipment**; call sites use named fields to reduce string-swapping bugs.
- **classifyDeliveryZone** is narrowed to **countryCode**, since currently only one value is needed. Merging Data Clumps does not mean every related function must accept the full object.
- **Readonly** blocks reassigning properties on variables typed as DeliveryAddress during TypeScript type-checking; it does not freeze objects at runtime. If snapshots must be preserved, choose appropriate creation and storage mechanisms.
- The "VN means DOMESTIC" rule and label formatting are unchanged, so this step can be verified as a **behavior-preserving refactoring**.

Example call site:

~~~typescript
const address: DeliveryAddress = {
  street: "12 Example Street",
  city: "Ho Chi Minh City",
  postalCode: "700000",
  countryCode: "VN"
};

const shipment = createShipment("ord-42", address);

// shipment.destinationLabel:
// "12 Example Street, Ho Chi Minh City, 700000, VN"
// shipment.zone: "DOMESTIC"
~~~

In real implementations, label format and postal codes must be confirmed with shipping carriers; the example string does not represent a mandatory real-world format.

### 6.3. Follow-Up Refactoring: Add Invariants Only When Required

If the product requires that **a valid delivery address must have street, city, countryCode** and country code must be two uppercase Latin letters, you can create a validating factory:

~~~typescript
function createDeliveryAddress(
  input: DeliveryAddress
): DeliveryAddress {
  if (!input.street.trim() || !input.city.trim()) {
    throw new Error("Street and city are required");
  }

  if (!/^[A-Z]{2}$/.test(input.countryCode)) {
    throw new Error("Country code must be two uppercase letters");
  }

  return Object.freeze({ ...input });
}
~~~

**Scope notes:**

- The regular expression checks only the two-letter **format**, not whether the code belongs to the system's accepted country list.
- Postal code may not be mandatory for every address; confirm per-country specifications before enforcing a rule.
- **trim()** in the example is only used to check emptiness, without altering the displayed string.
- The factory **throws errors** on inputs the earlier version could accept. Therefore, **adding validation is a behavior/contract change** that must be confirmed and tested separately, not silently bundled into parameter grouping.

If address data is untrusted input from JSON, **type DeliveryAddress** provides no runtime protection. Parse/validate before constructing the domain value; **as DeliveryAddress** is not a validity check.

### 6.4. Why a Complex Class Hierarchy Is Not Needed Yet

With this small current contract, a **clearly named record** and a few pure functions can meet the need. Immediately creating **AddressFactory → AddressBuilder → AddressValidatorStrategy → GeoAddressRegistry** just to wrap four strings increases comprehension and testing overhead.

Only when addresses have genuine variants, country-specific formatting, controlled normalization, equality comparisons, conversions, or invariants enforced in many places does a **value object** with behavior become worth considering. Decide based on **context, DRY, KISS, and YAGNI**, not pressure that "every primitive parameter must become a class".

## 7. Cases That Look Like Data Clumps but Should Not Be Merged

### 7.1. Same Shape, Different Business Concepts

Two calls have **startAt/endAt**:

~~~typescript
function reserveRoom(startAt: Date, endAt: Date): void {
  // Room reservation interval.
}

function queryReport(startAt: Date, endAt: Date): void {
  // Report data filter interval.
}
~~~

They share names and types, yet may differ in **inclusive/exclusive boundary rules**, time zone, effective dates, and whether empty gaps are allowed. A **BookingPeriod** with invariant **start < end** may not fit a **ReportFilterPeriod** that allows equal endpoints or inclusive bounds. Do not introduce a **CommonDateRange** merely due to structural similarity.

If the application has standardized both interval types under the exact same definition such as **[startInclusive, endExclusive)**, a base structure can be shared *when contracts genuinely match*, while keeping specific policies separate.

### 7.2. Multiple Parameters Serving One Action Without a Shared Lifecycle

A function **submitPayment(orderId, payerId, amount, currency, idempotencyKey, correlationId)** has many parameters. **amount + currency** can be **Money**, whereas **idempotencyKey** serves duplicate-request protection and **correlationId** serves tracing. Bundling all six into a domain value object named **PaymentDetails** obscures distinct responsibilities.

You can consider a **SubmitPaymentCommand** at the application boundary, with **amount** represented by **Money** if invariants are needed. The command serves the use-case call; Money serves monetary rules.

### 7.3. Fields Repeated Due to Protocol or Exchange Formats

An API uses flat JSON:

~~~json
{
  "street": "12 Example Street",
  "city": "Ho Chi Minh City",
  "postalCode": "700000",
  "countryCode": "VN"
}
~~~

Even when the domain uses **DeliveryAddress**, a partner API may still require four flat fields. Mapping **DTO → domain object** at the adapter is sound; there is no need to alter protocol contracts merely to make internal code look tidy. Changing external JSON structure is an **API change**, not pure refactoring.

### 7.4. Data with Different Lifecycles

**billingAddress** and **deliveryAddress** can contain the same fields. Yet billing address is stored with a finalized invoice, whereas delivery address may change before carrier handoff. Sharing one mutable object for both could let a delivery address edit corrupt a historical invoice.

You can **share an immutable data shape or pure formatting functions** when semantics match, while keeping snapshot boundaries and edit permissions separate for each role. If the domain needs strong distinction, have separate **BillingAddress** and **DeliveryAddress** despite similar structure.

### 7.5. Merging into a Responsibility-Free "Parameter Bag"

An object carrying 15 fields because they "often appear together" across functions can force every function to accept all 15 fields even when using only two. Dependencies become **hidden inside the object**, cohesion drops, and schema changes affect many callers. Re-examine which smaller group shares a **reason to change and invariants**.

## 8. Choosing the Right Refactoring Technique

| Verified Signal | Technique to Consider | Purpose | What to Avoid |
| --- | --- | --- | --- |
| A group of values is consistently passed together with a clear domain name. | **Introduce Parameter Object**. | Name the clump, reduce argument ordering mistakes and signature edit cost. | Wrapping unrelated parameters just to shorten functions. |
| Callers already hold an object containing fields currently passed separately. | **Preserve Whole Object**. | Pass the suitable object directly instead of unpacking and reassembling. | Passing a whole entity with excess permissions/state to a function needing two values, creating coupling. |
| A group of fields and methods maintains one invariant and changes independently from the rest. | **Extract Class** or **Value Object**. | Bring related data and behavior under one owner. | Extracting methods while leaving data on the old class, spawning getters or circular dependencies. |
| A primitive is easily confused with another kind or has its own valid domain. | **Introduce Value Object**, branded type, enum/union, or factory validation. | Protect semantics, units, and valid values. | Assuming type definitions validate JSON at runtime. |
| A function has too many parameters without a clear domain clump. | **Command/Options Object**, split responsibilities, or simplify API. | Make calls easier for callers and clarify argument meanings. | Calling a command object a domain entity and forcing everyone to share it. |
| A group repeats, yet places follow different contracts. | **Keep separate**; optionally share pure operations where contracts truly match. | Avoid creating false coupling between independent policies. | Merging based on field names or occurrence count. |
| Multiple places apply the same rule to a data group. | Centralize **policy/domain behavior**, use result at consumers. | Reduce accompanying Duplicate Code / Shotgun Surgery. | Creating a data object while leaving decision logic duplicated everywhere. |

### 8.1. How Does Introduce Parameter Object Differ from Extract Class?

**Introduce Parameter Object** usually starts from **function interfaces**: multiple related parameters are replaced with one parameter representing the group. That object can start as an immutable record without methods.

**Extract Class** usually starts from **an existing class**: finding a group of fields and methods belonging to an independent responsibility and moving both related data and behavior into a new component. Some Data Clumps lead to Extract Class if the value group has its own rules, though not every data clump demands a class with behavior.

### 8.2. Preserve Whole Object Can Increase Coupling If Misapplied

Suppose a label-formatting function only needs **DeliveryAddress**, yet the caller passes the entire **Order** because "Order has an address":

~~~typescript
function formatLabelFromOrder(order: Order): string {
  return [
    order.customer.name,
    order.delivery.street,
    order.delivery.city
  ].join(", ");
}
~~~

If the actual goal is formatting an address, depending on **Order** and **customer** exposes the function to unrelated changes. Clarify expected functionality: a shipping label may need the **recipient's name**, so a clearly named **ShippingLabelInput** can make sense; if only formatting the address, passing **DeliveryAddress** suffices.

The principle is not "always pass the biggest object", but **pass minimal information carrying sufficient semantics and invariants** to fulfill the responsibility.

## 9. Testing Before and After Grouping Data

A proper refactoring must preserve observable behavior of existing code unless a separate requirement change is confirmed. To compare both versions in Section 6, you can use tests:

~~~typescript
// Jest/Vitest example using functions and types defined in Section 6.
describe("DeliveryAddress refactoring", () => {
  const examples: Array<{
    orderId: string;
    address: DeliveryAddress;
  }> = [
    {
      orderId: "ord-1",
      address: {
        street: "12 Example Street",
        city: "Ho Chi Minh City",
        postalCode: "700000",
        countryCode: "VN"
      }
    },
    {
      orderId: "ord-2",
      address: {
        street: "45 Example Road",
        city: "Singapore",
        postalCode: "123456",
        countryCode: "SG"
      }
    }
  ];

  it.each(examples)("preserves shipment for $orderId", ({
    orderId, address
  }) => {
    const before = createShipmentBefore(
      orderId,
      address.street,
      address.city,
      address.postalCode,
      address.countryCode
    );

    const after = createShipment(orderId, address);
    expect(after).toEqual(before);
  });

  it("keeps the exact domestic label and zone", () => {
    expect(createShipment(examples[0].orderId, examples[0].address))
      .toEqual({
        orderId: "ord-1",
        destinationLabel:
          "12 Example Street, Ho Chi Minh City, 700000, VN",
        zone: "DOMESTIC"
      });
  });
});
~~~

These tests help preserve **formatting and zone classification** for a few inputs. They do not prove every address is valid, do not replace runtime validation, and do not guarantee every real-world shipping contract.

### 9.1. Testing Common Data Clumps Pitfalls

- **Parameter order swaps:** passing **postalCode** instead of **city** may still compile in a multi-string version; using an object with named fields reduces this error probability.
- **Missing fields:** if **countryCode** is missing at a JSON boundary, define parsing/validation rather than hiding the bug behind a TypeScript cast.
- **Cross-field invariants:** for **TimeInterval**, test **start < end** if required; for **Money**, test rejecting cross-currency addition.
- **Lifecycle changes:** is a printed address snapshot affected when the original input is edited?
- **External contracts:** if an API requires flat fields, test that DTO serialization does not change when the domain switches to an object.
- **Multi-policy interactions:** if multiple places use the same object yet decide their own rules, check whether the policy needs centralization.

### 9.2. Do Not Mix New Validation into the Structural Change Step

In our example, **createShipmentBefore** accepts any countryCode, whereas the illustrative **createDeliveryAddress** rejects malformed values. If one PR both bundles parameters and adds checks, failing tests make it hard to tell whether a failure came from **refactoring** or a **requirement change**.

A more controllable sequence is: protect old behavior with tests → introduce type/parameter object preserving behavior → update callers → re-test → then add validation per confirmed specification in a separate change.

## 10. Using Evidence and Metrics to Diagnose

Do not set a threshold like "four or more parameters are always Data Clumps". Worthwhile evidence includes:

| Source | How to Use | Limitation |
| --- | --- | --- |
| **Field/parameter group search** | Check which name pairs/groups consistently travel together in classes, functions, and callers. | Identical names do not guarantee shared semantics. |
| **Call graphs and data flow** | Trace where the value group is created, passed, validated, and used. | Dynamic calls / DI or mappers can obscure data paths. |
| **Commit/PR history** | See whether adding a new field forces editing many signatures and calls; look for missed-update bugs. | Many files changing for renames/formatting do not prove Data Clumps. |
| **Tests, specs, and real data** | Determine invariants, optional fields, country scope, and missing-data behavior. | High coverage does not prove the right abstraction. |
| **Parameter count stats** | Spot Long Parameter Lists for API review. | Many parameters do not automatically form a domain data group. |
| **Churn, coupling, defects** | Prioritize high-change areas prone to swapped arguments and multi-file coordination. | Metrics do not replace understanding why changes occur. |
| **Domain owners** | Verify whether the value group shares lifecycle, edit rights, and meaning. | Must cross-check against contracts and actual behavior. |

A **meaningful maintainability measure** is: when adding **provinceCode** to an address, how many functions must change signatures, how many call sites must add an argument, and how many places must edit the same rule? Once **DeliveryAddress** exists, many pass-through points can keep their signatures; if integration still needs the new field, updating mappings and validation is appropriate.

**Fewer signatures to edit is a benefit, not sufficient proof**: if the object has become a "data bag" with too many unrelated fields, comprehension cost and coupling can increase.

## 11. Verifiable Data Clumps Refactoring Workflow

### Step 1 — State the Symptom with Concrete Examples

Write: "**street, city, postalCode, countryCode** are passed together across four shipping functions; adding a new field forces editing four signatures and multiple callers". Avoid immediately saying "we must create an Address class" before understanding the data.

### Step 2 — Draw the Group's Boundary and Meaning

Ask whether this is a **shipping address**, **billing address**, **customer saved address**, or another variant. Groups with identical fields can differ in lifecycle and invariants. Identify which fields are required, which are optional, and who may modify them.

### Step 3 — Separate the Three Diagnoses

- If calls are mainly awkward due to many independent parameters, check **Long Parameter List** and options/command objects.
- If a field group regularly travels together with one meaning, check **Data Clumps** and parameter/value objects.
- If primitives allow passing wrong IDs/units/states or fail to protect invariants, check **Primitive Obsession** and domain types/validation.

Multiple causes can coexist; choose an organization addressing **evidenced causes**, without forcing every situation into one technique.

### Step 4 — Inspect All Callers and Historical Data

See which methods genuinely need the whole group and which need only one field; check external APIs, serialization, legacy data, and finalized snapshots. **Do not pass the whole object across every layer** if doing so merely increases coupling.

### Step 5 — Add Tests Protecting Behavior

Record current outcomes for valid inputs, missing cases, boundary units/formats, and error contracts. If existing behavior is known to be buggy, separate the bug fix from structural changes for clarity.

### Step 6 — Put the Meaningful Clump into an Explicit Contract

Create a simple record/value object, updating signatures and callers step by step. If invariants are needed, decide on factories/constructors at the appropriate validation point; avoid adding pass-through wrapper classes with no behavior.

### Step 7 — Re-Measure and Look for Counter-Evidence

Simulate adding an address field or changing a formatting rule. Are fewer places making the same decision? Is data flow easier to trace? Do tests still preserve behavior? Did it create excessive coupling to one large object? If the new object exposes functions to unrelated data, consider narrowing or splitting by responsibility.

## 12. Practice Scenarios

### Scenario A — Two Numbers Representing a Geographic Point

~~~typescript
function distanceToWarehouse(lat: number, lng: number): number {
  // ...
}

function isInsideServiceArea(lat: number, lng: number): boolean {
  // ...
}
~~~

**Diagnosis:** two numbers regularly travel together and are easy to swap; this is a Data Clumps candidate even without Long Parameter List. If requirements include latitude/longitude bounds and a defined coordinate system, **GeoPoint** with validation can also address Primitive Obsession. Test **lat** in [-90, 90] and **lng** in [-180, 180] per the confirmed coordinate system; do not assume every system is WGS84 if the product uses another standard.

### Scenario B — Seven Parameters Without a Clear Group

~~~typescript
function renderReport(
  reportId: string,
  audience: string,
  locale: string,
  requestedAt: Date,
  includeCharts: boolean,
  dryRun: boolean,
  outputPath: string
): void {
  // ...
}
~~~

**Diagnosis:** prone to Long Parameter List. Yet **reportId**, **locale**, **dryRun**, and **outputPath** do not naturally form a shared domain value object just because they are parameters of one function. A **RenderReportOptions/Command** with named fields can improve the API if the use-case contract warrants it, while also checking whether the function mixes too many responsibilities.

### Scenario C — A Single Email

~~~typescript
function sendReceiptTo(email: string): void {
  // ...
}
~~~

**Diagnosis:** only one parameter, so neither Data Clumps nor Long Parameter List applies. If the system must distinguish verified emails from arbitrary strings, validate format, or track verification state, Primitive Obsession may apply. If not, a string with boundary validation can suffice. Do not create many classes merely to avoid primitives.

### Scenario D — Syntactically Identical start/end with Different Bounds

A log filter uses **start <= t < end**, while a room booking calendar treats both days **including the end day**. Both pass **startAt/endAt** across several functions.

**Diagnosis:** these can be two **semantically distinct** Data Clumps that should not be merged into one **UniversalRange** lacking boundary rules. Name the types and document inclusive/exclusive semantics, time zones, and effective times. If sharing an underlying type, still protect each domain's contract.

### Scenario E — Object Created, Yet Code Smells Remain

The team changed **amount, currency** into **PaymentData {amount, currency}**, yet every service still validates currency codes manually, rounds differently, and adds amounts of mismatched units.

**Diagnosis:** Parameter Object reduced parameter count only; **Primitive Obsession around currency and domain rules** remains unaddressed. Confirm the Money concept, unit representation, invariants, and calculation owner before choosing a value object or policy.

### Scenario F — Same Fields, Two Independent Snapshots

**DeliveryAddress** is finalized for a shipment, while **CustomerSavedAddress** remains editable by the customer. Both share street/city/postalCode/countryCode.

**Diagnosis:** an immutable data structure or formatting helper can be reused appropriately; however, do not share one mutable object across both lifecycles. Protect historical data and restrict edits to the authorized owner.

## 13. Self-Check Exercises

### Exercise 1 — Naming the Right Code Smell

One function has 8 parameters, mostly used only in that single feature with no stable data group. Another function takes 2 parameters **amount** and **currency**, two values that frequently travel together across multiple modules.

**Question:** How should the two cases be diagnosed?

**Hint:** The 8-parameter function is a Long Parameter List candidate, not necessarily Data Clumps. **amount + currency** is a Data Clumps candidate and potentially Primitive Obsession if currency rules are unprotected. Verify shared semantics and invariants before creating Money.

### Exercise 2 — Should All start/end Pairs Be Merged?

Class schedules, log filters, and promotion periods all use **start/end**. Someone proposes one system-wide **DateRange** class.

**Question:** What must be confirmed?

**Hint:** Compare **time types** (Date/Instant/LocalDate), time zones, open/closed intervals, whether equality is allowed, effective dates, and edit permissions. If contracts differ, keep concepts separate; pure calculations may be shared without forcing identical invariants.

### Exercise 3 — Root Cause Still Unresolved

The team refactored **createShipment(id, street, city, postalCode, countryCode)** to **createShipment(id, address)**. Three other features still check **countryCode === "VN"** independently to determine fees and free-shipping eligibility.

**Question:** Has the refactoring resolved all risks?

**Hint:** It resolved Data Clumps / Long Parameter List at the call interface, yet **shipping policy** may remain scattered (Duplicate Code / Shotgun Surgery). Check whether those places enforce the same rule and whether policy should be centralized and results passed instead.

### Exercise 4 — Is Validation Just Refactoring?

Previously, addresses with an empty countryCode were still saved. Upon creating **DeliveryAddress**, the constructor starts rejecting empty values.

**Question:** What requires attention?

**Hint:** This is a behavior change for previously accepted inputs. If required by spec, add validation with tests and a legacy-data plan; if not yet confirmed, group data while preserving behavior first, then confirm policy in a separate change.

### Exercise 5 — Splitting an Overly Broad Object

A **RequestContext** class has 25 fields passed to every helper. Since adding one reporting field, 12 modules depending on context all had to update. Only 4 fields are actually needed for shipping.

**Question:** Should you keep passing the whole RequestContext?

**Hint:** Narrow the contract. Define a **ShippingInput/DeliveryAddress** type with minimal yet meaningful data, separated from authorization or reporting fields. A Parameter Object should not become a God Object.

### Exercise 6 — Swapping Two Same-Typed Parameters

Both **calculateDistance(latitude, longitude)** and **calculateDistance(longitude, latitude)** compile when both are **number**.

**Question:** How can mistakes be reduced?

**Hint:** Use **GeoPoint {latitude, longitude}** or an appropriate domain type with validation and tests. This handles the data clump and lowers argument-swapping risk; if multiple coordinate systems exist, the contract must specify the datum.

### Exercise 7 — Adding a New Field

Before refactoring, adding **provinceCode** forced editing six function signatures taking the address clump. After refactoring, only **DeliveryAddress** and ingress mappings needed the new field.

**Question:** Does that prove the refactoring is a complete success?

**Hint:** It signals an interface improvement, yet is not enough by itself. Check whether the field was exposed where unneeded, whether serialization, tests, and historical data changed, and whether comprehension cost, invariants, and policy modifiability improved.

## 14. Diagnostic Note Template for Code Review

| Field | Question to Answer |
| --- | --- |
| **Symptom** | Which field/parameter group repeats? Which signature is long? Which primitive lacks semantics? |
| **Suspected concept** | Does the group represent Address, Money, TimeInterval, GeoPoint, or merely single-call data? |
| **Co-travel evidence** | Where are the values created, passed, validated, stored, and changed together? |
| **Invariants and units** | Are there cross-field constraints, valid value contracts, units, or distinct lifecycles? |
| **Callers and boundaries** | Which functions use the whole group, and which use only part? Are there APIs/DTOs or historical snapshots? |
| **Alternative hypotheses** | Could the group be coincidental syntax, belong to two independent policies, or be a protocol format? |
| **Actual impact** | Have swapped parameters, omitted fields, broken invariants, or multi-site edits occurred? |
| **Minimal sufficient refactoring** | Keep as-is, Introduce Parameter Object, Preserve Whole Object, Value Object, Extract Class, or command object? |
| **Tests and behavior preservation** | Which edge cases, runtime errors, serialization, and historical data must be preserved? |
| **Success criteria** | Callers easier to read, smaller change scope, clearer responsibilities, no extra coupling, and passing tests. |

## Key Takeaways

- **Data Clumps:** values **related in meaning** that frequently appear together; examine the data group before deciding on naming and encapsulation.
- **Primitive Obsession:** primitive types **failing to express or protect** domain semantics, units, valid values, or invariants; can occur even with a single parameter.
- **Long Parameter List:** a function signature making it **hard for callers to pass, understand, or change** many arguments; a long list does not automatically prove Data Clumps.
- **The three smells can overlap without being synonymous.** A parameter object can shorten an API without enforcing domain invariants; a value object can be useful even if a function takes only one parameter.
- **Context-driven refactoring:** inspect callers, contracts, data, and change history; use tests to preserve behavior, avoiding merging concepts that merely share shape.
- **Simple enough to maintain:** pick a record, domain type, or behavioral class based on real need; avoid creating giant "parameter bags" or new class hierarchies just to reduce parameter counts.

When encountering a list of parameters, ask three questions in order: **"Do these values form a shared concept?"**, **"Do the current types protect that concept's meaning and invariants?"**, and **"Does the current way of passing data make the function hard for callers to use?"**. Each answer points to a different kind of refactoring, and only evidence in the code alongside business requirements tells you how much change is genuinely needed.
