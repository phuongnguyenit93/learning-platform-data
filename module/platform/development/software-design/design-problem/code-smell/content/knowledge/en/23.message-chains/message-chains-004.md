# Hiding Navigation with Meaningful Behavior on the Right Object

> **Chapter:** Message Chains  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery, verify responsibility and maintainability risks using context, tests, and metrics, and select an appropriate refactoring technique instead of fixing mechanically.

A snippet like `shipment.deliveryPlan.route.destination.address.countryCode` looks like simple data access. Yet if multiple callers must traverse **the same object chain** to decide the same thing, they are forced to understand internal structure beyond their responsibility. When `deliveryPlan` changes to `fulfillmentPlan`, `route` gets wrapped in another object, or `destination.address` changes format, many places unrelated to route operations may also need edits.

This is a sign of the **Message Chains** code smell: an object wants to accomplish work yet has to ask another object for the next object, then drill through multiple levels to retrieve data or invoke behavior. The danger lies not in the number of `.` characters, but in **callers' dependency on navigation structure**, which can change independently of callers' needs.

An important refactoring direction is **Hide Delegate**: instead of forcing callers to know the path `a.b.c.d`, let callers ask for **a meaningful behavior** where responsibility belongs. When the behavior genuinely uses data belonging to a deeply nested object, it can be combined with **Move Method** to place the rule on the owner, then use a narrow delegating method at an appropriate boundary.

However, **do not delete every access chain by formula**. DTOs/read models designed for traversal, builders/fluent APIs, and data transformations can use chains very clearly. A wrapper changing `getA().getB().getC()` into `getC()` without conveying intent sometimes merely moves a hidden dependency elsewhere; too many wrappers create the **Middle Man** smell.

After this lesson, you will be able to:

- Distinguish navigation chains that **leak internal structure** from valid DTO, query builder, and fluent API chains.
- Find the **behavior or business question** actually behind callers drilling deep through an object graph.
- Choose the right owner for a rule, apply **Move Method** if needed, and **Hide Delegate** at the API callers use.
- Avoid misplacing policies or creating a class that merely forwards dozens of getters.
- Preserve contracts for missing data, results, exceptions, mutation, I/O, and identity after refactoring.
- Write characterization tests and caller tests proving internal structural changes do not break consumers.
- Evaluate improvements via coupling, reasons to change, impact points, and readability, not just chain length.

## 1. When Do Message Chains Begin?

A chain often takes the shape:

```ts
const code =
  shipment.deliveryPlan.route.destination.address.countryCode;
```

The caller wants a `countryCode` yet has to know **deliveryPlan → route → destination → address**. If the caller is only printing one field from a DTO at a serialization boundary, this is not necessarily a smell. If a use case needs to know **whether the route crosses a national border**, then extracts both origin and destination itself to compare them, it is carrying structural knowledge and a rule that could belong to the route object.

### Things to Distinguish

| Symptom | Question | Initial conclusion |
| --- | --- | --- |
| `order.customer.profile.address.city` used only when rendering a DTO | Does the DTO intentionally expose this structure? | May be valid navigation |
| Multiple services use `shipment.plan.route.origin.address.countryCode` and `destination...` | Is there a shared decision about the route? | Candidate Message Chains / Feature Envy |
| `builder.where(...).orderBy(...).limit(...)` | Is this a fluent API with its own contract? | Not Message Chains solely due to many `.` |
| `promise.then(...).catch(...).finally(...)` | Is this an intentional Promise handling pipeline? | Usually does not need Hide Delegate |
| `user.getAccount().getTier().getBenefit().apply(order)` | Who owns the decision to apply benefits? | Need to inspect policy and lifecycle |
| `customer?.profile?.address?.countryCode ?? "VN"` | Is missing data silently assumed to be Vietnam? | Risk of changing contract/fallback; investigate |
| `repository.findById(...).then(...)` | Is this an async chain or object-graph navigation? | Two different issues |

**There is no fixed threshold** such as “three dots is a code smell.” A two-step chain repeated across 20 callers can cause more Shotgun Surgery than a five-step chain appearing once in a data-reading mapper.

### Law of Demeter and Practical Limits

The Law of Demeter is often stated as **talk only to your immediate friends**, avoiding digging into “your friend's friend's friend.” This principle reduces coupling, but it is not an absolute linter.

- An object may need to access **input values or DTOs permitted by contract**.
- A collection pipeline `items.map(...).filter(...)` does not necessarily indicate a domain model leak.
- A forwarding step with a clear, stable, useful name can be better than many deep getters.
- Trying to hide every field in arrays or records can produce **boilerplate and Middle Man**.

The goal is to **minimize unnecessary knowledge** a consumer must carry about how data is organized internally.

## 2. Two Different Techniques: Hide Delegate and Move Method

It is easy to confuse **hiding the path** with **moving the rule**.

**Move Method** places a rule on the object owning the data, invariants, or reason to change. For example, to know whether a route spans two different countries, `DeliveryRoute` owns origin and destination and can therefore own `crossesCountryBorder()`.

**Hide Delegate** gives a caller a closer, more stable contact point—for example `shipment.crossesCountryBorder()`—instead of forcing callers to access `shipment.deliveryPlan.route.crossesCountryBorder()`. `Shipment` can **delegate** to `DeliveryRoute` without duplicating the comparison formula.

| Question | Move Method | Hide Delegate |
| --- | --- | --- |
| Primary problem | Rule sits on the wrong owner | Caller knows too much navigation path |
| Primary change | Move behavior to where data lives | Expose a meaningful API on the object callers directly know |
| Rule location | Object with actual invariants/logic | Not necessarily on facade; facade can call owner |
| Misuse risk | Turns owner into God Class if I/O is moved too | Creates Middle Man if forwarding getters en masse |
| Supporting evidence | Method reads/writes many fields of another object, same reason to change | Many callers repeat deep path; structural changes ripple widely |
| Testing | Invariants and outputs on the new owner | Caller contract unchanged when internal path changes |

A good solution may use **both**, yet only add a delegation layer when useful: for instance, Shipment callers have a common, stable question about Shipment, while the country comparison itself belongs to Route.

## 3. Case Study: Multiple Callers Drilling Deep into a Delivery Route

Suppose a shipment-tracking system receives a record from persistence/API structured as:

```text
ShipmentRecord
└── deliveryPlan
    └── route
        ├── origin
        │   └── address
        │       └── countryCode
        └── destination
            └── address
                └── countryCode
```

The system needs to answer **whether the route goes from one country to a different country**. In the example, the answer depends **only** on two normalized country codes. That **does not imply** the shipment requires customs documents, international fees, or manual inspection; those rules have separate policies depending on region and goods type.

### 3.1. Contract and Assumed Data

In the example:

- `countryCode` is a two-letter country code, **already validated and normalized to uppercase at the data boundary**.
- `origin.address.countryCode !== destination.address.countryCode` means **the route crosses a national border**.
- If both codes are equal, the route is classified as `same-country`, without inferring shipping rights or customs territories.
- The `ShipmentRecord` DTO is a complete snapshot, with no `null` or `undefined` fields within this case's scope.
- Callers need **route group** or **display badge**; they do not need to know `deliveryPlan`, `route`, or `address` layers.
- The example has no I/O inside the border check; loading records from the DB is a responsibility outside domain objects.

These assumptions must be verified against real systems. **If records can lack a route or have empty country codes**, handling must follow the contract rather than silently picking defaults during refactoring.

### 3.2. TypeScript Data Types Before Refactoring

```ts
type AddressRecord = Readonly<{
  countryCode: string;
  city: string;
}>;

type StopRecord = Readonly<{
  address: AddressRecord;
}>;

type RouteRecord = Readonly<{
  origin: StopRecord;
  destination: StopRecord;
}>;

type DeliveryPlanRecord = Readonly<{
  route: RouteRecord;
  carrierCode: string;
}>;

type ShipmentRecord = Readonly<{
  id: string;
  deliveryPlan: DeliveryPlanRecord;
}>;
```

`Readonly<T>` in TypeScript protects **direct properties** at compile time, not deep runtime freezing of the entire object graph. We temporarily assume the repository returns a **stable, valid snapshot** for the duration of the use case. If asynchronous mutations or shared mutable nested objects exist, verify differently.

### 3.3. Before: Callers Repeat the Same Chain

```ts
function shipmentRouteBadgeBefore(record: ShipmentRecord): string {
  const originCountry =
    record.deliveryPlan.route.origin.address.countryCode;
  const destinationCountry =
    record.deliveryPlan.route.destination.address.countryCode;

  return originCountry === destinationCountry
    ? "Cùng quốc gia"
    : "Qua biên giới";
}

function analyticsRouteBucketBefore(
  record: ShipmentRecord
): "same-country" | "cross-border" {
  const from = record.deliveryPlan.route.origin.address.countryCode;
  const to = record.deliveryPlan.route.destination.address.countryCode;

  return from === to ? "same-country" : "cross-border";
}

function routeDiffersByCountryBefore(record: ShipmentRecord): boolean {
  return record.deliveryPlan.route.origin.address.countryCode
    !== record.deliveryPlan.route.destination.address.countryCode;
}
```

All three places know **the path to the same fields** and interpret the same relationship. If tomorrow `DeliveryPlanRecord` moves `route` into `routing.selectedRoute`, all three callers must change. If one caller changes the condition to compare city names instead of country codes, reports can become inconsistent.

The duplication lies in **navigation knowledge and route classification**, not in the three callers returning three identical result types. UI labels and analytics code still have distinct reasons to change; we do not need to put all UI and analytics into one domain class.

### 3.4. Responsibility Matrix Before Changes

| Question/behavior | Fields used | What caller currently does | Appropriate owner |
| --- | --- | --- | --- |
| Do route endpoints have different country codes? | `route.origin.address.countryCode`, `route.destination...` | Compares directly | `DeliveryRoute` |
| Does this shipment have a cross-border route? | The route shipment selected | Must drill through plan and route | Possibly facade `Shipment.crossesCountryBorder()` |
| Vietnamese UI label | Classification result + locale/copywriting | Compares then picks label | Presentation layer |
| Analytics group `cross-border` | Classification result + report schema | Compares then picks bucket | Analytics adapter |
| Load/save `ShipmentRecord` | DTO, DB schema | Not present in the three functions | Repository/mapper |
| Are customs documents required? | Route + goods type + policy | Undefined in example | Policy/use case with separate contract |

**Choose owner by decision, not variable names:** Route owns the data of both route endpoints. Shipment is the API close to callers and knows the active route. Presentation/analytics own **how** that outcome is represented, not the country-code comparison formula.

## 4. After: Put the Rule on Route, Hide the Path Through Shipment

A refactoring can keep `ShipmentRecord` for the storage boundary while creating **domain objects** containing only the required behavior. There is no need to mirror the entire `DeliveryPlan → Stop → Address` tree in the domain if the goal is answering one meaningful question.

### 4.1. Move Method: DeliveryRoute Owns the Comparison

```ts
class DeliveryRoute {
  private constructor(
    private readonly originCountryCode: string,
    private readonly destinationCountryCode: string
  ) {}

  static restore(record: RouteRecord): DeliveryRoute {
    return new DeliveryRoute(
      record.origin.address.countryCode,
      record.destination.address.countryCode
    );
  }

  crossesCountryBorder(): boolean {
    return this.originCountryCode !== this.destinationCountryCode;
  }
}
```

`DeliveryRoute` owns the two values needed for the check. `crossesCountryBorder()` describes a **domain question**, not a “get origin, then get address” step.

Here, `restore()` trusts that country codes are already normalized. It **does not validate untrusted data** and does not handle missing records; those are declared preconditions of the example. Adding new validation or normalization in `restore()` is a contract change requiring separate tests.

### 4.2. Hide Delegate: Shipment Exposes a Meaningful Behavior to Callers

```ts
class Shipment {
  private constructor(
    readonly id: string,
    private readonly route: DeliveryRoute
  ) {}

  static restore(record: ShipmentRecord): Shipment {
    return new Shipment(
      record.id,
      DeliveryRoute.restore(record.deliveryPlan.route)
    );
  }

  crossesCountryBorder(): boolean {
    return this.route.crossesCountryBorder();
  }
}
```

`Shipment.crossesCountryBorder()` is a **delegating method**, yet a **meaningful** one: callers working with Shipment can ask “does this shipment's route cross a national border?” without knowing `route` sits inside `deliveryPlan` or where it is extracted.

It **does not duplicate** the country comparison formula; the rule execution remains on `DeliveryRoute`. If the object graph changes, only the route construction/mapping (or facade implementation when needed) must know the new structure.

If a caller already holds `DeliveryRoute` directly and does not care about Shipment, it can call `route.crossesCountryBorder()` immediately. **No need to add a Shipment wrapper for every call.**

### 4.3. What Do Callers Know After Refactoring?

```ts
function shipmentRouteBadge(shipment: Shipment): string {
  return shipment.crossesCountryBorder()
    ? "Qua biên giới"
    : "Cùng quốc gia";
}

function analyticsRouteBucket(
  shipment: Shipment
): "same-country" | "cross-border" {
  return shipment.crossesCountryBorder()
    ? "cross-border"
    : "same-country";
}

function routeDiffersByCountry(shipment: Shipment): boolean {
  return shipment.crossesCountryBorder();
}
```

In this example, `routeDiffersByCountry` is a compatibility helper if an old caller needed that function name; after migrating all callers and reviewing public APIs, that wrapper may be unnecessary. **Do not keep three meaningless forwarding layers** merely because the old version had three usage sites.

Two callers genuinely hold different responsibilities:

- **Presentation** decides the `"Qua biên giới"` label and can change by language.
- **Analytics** decides the `"cross-border"` bucket and must protect report schemas.

Both rely solely on **one domain classification**. If tomorrow the DTO tree changes, label rendering and bucketing logic do not need edits everywhere.

### 4.4. Before and After Diagram

```mermaid
flowchart LR
    subgraph BEFORE["Before: callers know navigation path"]
      UI1["UI Badge"] --> DTO1["deliveryPlan.route.origin.address.countryCode"]
      AN1["Analytics"] --> DTO1
      Q1["Other Caller"] --> DTO1
    end
    subgraph AFTER["After: ask for meaningful behavior"]
      UI2["UI Badge"] --> S["Shipment.crossesCountryBorder()"]
      AN2["Analytics"] --> S
      Q2["Other Caller"] --> S
      S --> R["DeliveryRoute.crossesCountryBorder()"]
      R --> DATA["origin & destination country codes"]
    end
```

The new graph shows **one place knowing the business decision** and one stable entry point for Shipment callers. However, if the Shipment facade must forward hundreds of methods for every child object, it can itself become **Middle Man/Large Class**. Only add stable behaviors that callers have reason to ask directly at that boundary.

## 5. Verifying the Contract When Switching from Chain to Behavior

Even in an apparently pure refactoring, small changes can alter semantics. Before changing code, write down explicitly:

| Contract | Before version | Expected after version |
| --- | --- | --- |
| **Same-country route** | `"Cùng quốc gia"`, `"same-country"`, `false` | Preserve result |
| **Different-country route** | `"Qua biên giới"`, `"cross-border"`, `true` | Preserve result |
| **Direction VN → TH / TH → VN** | Both are cross-border | Preserve result |
| **Normalized country codes** | Case-sensitive comparison per normalized data | Do not silently change rule |
| **Valid record, route present** | Callers can traverse completely | After version reads completely from record |
| **Missing nested field at runtime** | May throw property-access error | Do not silently turn into `false` |
| **Stable snapshot data** | Callers read from provided snapshot | Domain object restores from same snapshot |
| **UI labels and analytics buckets** | Defined in callers | Keep in callers, do not move into Route |
| **I/O** | Helpers do not call repository or gateway | `crossesCountryBorder()` remains pure |
| **API consumers** | Some callers pass `ShipmentRecord` | Needs adapter if preserving old public signature |

Crucially: switching from `ShipmentRecord` to `Shipment` can be a **parameter type change on the API**. If it is an internal helper and we migrate all callers within a controlled scope, it may be acceptable. If it is a public API, **maintain an adapter** or a versioning plan.

### 5.1. Keeping a Public Adapter When Consumers Still Pass DTOs

```ts
// Example adapter for a public boundary accepting ShipmentRecord.
function shipmentRouteBadgeFromRecord(
  record: ShipmentRecord
): string {
  const shipment = Shipment.restore(record);
  return shipmentRouteBadge(shipment);
}
```

The adapter still accepts and returns the exact external types. In a use case needing both badge and bucket, **create Shipment once**, then pass that domain object into both calculations instead of recreating it in each helper.

If **the exact old exported function name** must be kept, keep that name as an adapter under the current contract. Do not alter every published signature solely because the new domain model looks cleaner.

### 5.2. Not Every Structural Change Preserves Behavior

If the record was previously a shared mutable object and callers could observe mutations occurring **after** constructing `Shipment`, the new version storing two country strings at `restore()` time will not automatically reflect subsequent mutations.

In this lesson, source data is a **stable snapshot**, so both versions are equivalent within the defined scope. If the real system needs “always read the latest route,” you must design an owner or query for current state; do not call a copy a live object. Likewise, if `route` is lazy-loaded by an ORM proxy, `Shipment.restore` can **shift I/O timing** and change errors/transactions. Test at the actual persistence boundary.

## 6. Characterization Tests: Independent Contract Before and After

Examples use **Vitest**. Both the `...Before` functions from Section 3 and the classes/functions from Section 4 are exercised together in tests for comparison, yet expected results must be written independently from the confirmed contract.

### 6.1. Fixture for Valid Records

```ts
import { describe, expect, it } from "vitest";

function routeRecord(
  originCountryCode: string,
  destinationCountryCode: string
): ShipmentRecord {
  return {
    id: "SHP-001",
    deliveryPlan: {
      carrierCode: "CARRIER-DEMO",
      route: {
        origin: {
          address: {
            countryCode: originCountryCode,
            city: "Origin City"
          }
        },
        destination: {
          address: {
            countryCode: destinationCountryCode,
            city: "Destination City"
          }
        }
      }
    }
  };
}

const routeCases = [
  {
    origin: "VN", destination: "VN",
    crosses: false, badge: "Cùng quốc gia",
    bucket: "same-country"
  },
  {
    origin: "VN", destination: "TH",
    crosses: true, badge: "Qua biên giới",
    bucket: "cross-border"
  },
  {
    origin: "TH", destination: "VN",
    crosses: true, badge: "Qua biên giới",
    bucket: "cross-border"
  },
  {
    origin: "SG", destination: "SG",
    crosses: false, badge: "Cùng quốc gia",
    bucket: "same-country"
  }
] as const;
```

### 6.2. Testing Result Table on Both Implementations

```ts
describe("Shipment country-border behavior", () => {
  it.each(routeCases)(
    "$origin -> $destination preserves classification contract",
    ({ origin, destination, crosses, badge, bucket }) => {
      const record = routeRecord(origin, destination);
      const shipment = Shipment.restore(record);

      // Expectations written from contract, not pulled from new policy.
      expect(routeDiffersByCountryBefore(record)).toBe(crosses);
      expect(shipmentRouteBadgeBefore(record)).toBe(badge);
      expect(analyticsRouteBucketBefore(record)).toBe(bucket);

      expect(shipment.crossesCountryBorder()).toBe(crosses);
      expect(shipmentRouteBadge(shipment)).toBe(badge);
      expect(analyticsRouteBucket(shipment)).toBe(bucket);
      expect(shipmentRouteBadgeFromRecord(record)).toBe(badge);
    }
  );
});
```

This test verifies the **classification rule and specific representations**. It does not prove a cross-border route **always requires customs** or supports international tracking—other decisions need separate policies.

### 6.3. Testing No DTO Mutation or Side Effects

```ts
it("classification does not mutate input snapshot", () => {
  const record = routeRecord("VN", "TH");
  const originalCountry =
    record.deliveryPlan.route.origin.address.countryCode;

  const shipment = Shipment.restore(record);

  expect(shipment.crossesCountryBorder()).toBe(true);
  expect(shipment.crossesCountryBorder()).toBe(true);

  expect(
    record.deliveryPlan.route.origin.address.countryCode
  ).toBe(originalCountry);
  expect(record.deliveryPlan.route.destination.address.countryCode)
    .toBe("TH");
});
```

This test protects **non-mutation of the input record during classification**, though it does not prove deep runtime immutability. Here the domain object stores **primitive strings**, with no getter returning the raw route for callers to mutate.

### 6.4. Testing Separation of Responsibilities When Data Is Reorganized

Suppose later `ShipmentRecord` moves `deliveryPlan.route` into a field on a new DTO. We want **badges and analytics unchanged**; we can test the domain object's behavior given a mapped source:

```ts
it("callers depend only on behavior, not DTO path", () => {
  const shipment = Shipment.restore(routeRecord("VN", "TH"));

  expect(shipmentRouteBadge(shipment)).toBe("Qua biên giới");
  expect(analyticsRouteBucket(shipment)).toBe("cross-border");
});
```

This test **does not by itself prove the mapper from the new schema is correct**. When changing stored data, there must be adapter/repository tests or contract tests verifying **accurate origin/destination mapping**, compared against realistic records.

### 6.5. Testing Missing-Data Behavior According to Contract

In the example, `ShipmentRecord` requires a valid route and country codes. If in reality the API allows missing destinations, a concrete decision is needed:

| Desired semantics | Example representation | What not to do |
| --- | --- | --- |
| Missing data is a contract error | Parse/validate input and throw named error | Silently treat as same-country route |
| Missing data is an unrouted state | Return `"UNKNOWN"` in a clearly typed domain query | Mix `undefined` with `false` |
| Business-approved fallback exists | Confirmed policy with tests | Default a country just to avoid TypeError |
| Data is merely not lazy-loaded yet | Use adapter/load with clear async contract | Hide I/O inside an apparently pure getter |

Turning `record.deliveryPlan?.route?.origin...` into a method returning `false` when route is absent can **turn an error into a wrong answer**. If the business rule says “route unknown,” model a meaningful `Unknown`, rather than overloading Boolean as a third state.

## 7. Why Method Names Must Express Behavior, Not Merely Shorten Chains

Compare three options:

```ts
// Only shortens access path, does not help callers understand purpose.
shipment.getDeliveryPlan().getRoute().getDestination().getAddress();

// Hides half the path, still exposes unnecessary details.
shipment.getDestinationAddress().countryCode;

// Directly asks something meaningful to the use case.
shipment.crossesCountryBorder();
```

The third form fits **when callers only need a border decision**. If a caller genuinely needs to generate a shipping label with an address, `crossesCountryBorder()` is not enough; a method like `shipment.shippingDestination()` returning the **needed view DTO** may make sense, or a mapper is permitted to read a clearly published record.

**Do not** create `Shipment.getEverything()` returning the entire object graph so callers keep drilling down. It merely shifts the API from `shipment.plan.route...` to `shipment.getEverything().plan.route...` while coupling remains.

### Method Names Worth Considering

| Caller need | Meaningful name | Avoid confusing with |
| --- | --- | --- |
| Does the route cross a national border? | `crossesCountryBorder()` | `getDestinationCountry() !== getOriginCountry()` in every caller |
| Can the order still be cancelled per confirmed policy? | `canBeCancelledAt(nowMs)` or `cancel(nowMs)` behavior on owner | Status getters followed by scattered `if`s |
| Amount after discount? | `amountDueCents()` on rule owner | `getLines().reduce(...)` in UI |
| Is customer eligible for benefit? | `isEligibleForBenefit(context)` on proper policy | `customer.account.tier.benefit.flags...` |
| Delivery address for label | `shippingDestination()` returning appropriate read model | Arbitrary chained getters |
| UI label by locale | Presentation function accepting classification/locale | Hardcoding Vietnamese strings inside domain entities |

Method names must not overstate the contract: `crossesCountryBorder()` does **not** mean `requiresCustomsDeclaration()`, `isEligibleForInternationalShipping()`, or `isForeignCurrencyPayment()`.

## 8. Choosing the Right Object to Own Behavior: Do Not Stuff Everything into a Facade

The appeal of Hide Delegate is that every caller talks to a single object. Yet if everything gets stuffed into `Shipment`, the object may end up handling pricing, tracking, shipping labels, invoices, customs, analytics, authentication, and DB access.

A question should be split into two levels:

1. **Who actually holds the data and invariants to decide?** In the example, `DeliveryRoute` owns origin/destination and `crossesCountryBorder()`.
2. **Which object do callers hold as a stable communication boundary?** For many use cases, that is `Shipment`; a meaningful delegating method can hide the traversal path.

### Responsibility Matrix

| Behavior | Candidate owner | Why |
| --- | --- | --- |
| Compare a route's two country codes | `DeliveryRoute` | Data belongs to route |
| Ask whether shipment's current route crosses a border | `Shipment` delegating to route | API close to callers, avoids duplicating formula |
| Render localized label | Presentation/formatter | Locale, text, and copywriting change independently |
| Persist shipment state | Repository/mapper | Storage infrastructure |
| Determine if customs docs are required | CustomsPolicy/domain service | Depends on laws and goods types outside route |
| Quote route by carrier/tenant | PricingPolicy | Has policy versions, external data |
| Execute tracking API | Integration adapter/application service | I/O and retries do not belong to Route |
| Publish shipping update events | Use case/outbox | Transaction and integration boundaries |

If a method reads data from **multiple aggregates**, no single object owns the whole decision by default. Consider an explicit domain service/policy rather than forcing `Shipment` to import multiple gateways.

### Boundary Between Hide Delegate and Middle Man

A class with 30 methods merely calling `inner.getX()`, `inner.getY()`, `inner.getZ()` can become a **Middle Man**. Especially if callers always need all those values directly to perform varied jobs, a large facade makes code harder to follow.

When considering a delegating method, ask:

- Does the caller have a **stable business question** or just want an arbitrary field?
- Does the new method **genuinely reduce coupling** or merely hide `.getX()`?
- Does the lower-level owner have enough responsibility to handle it?
- Do multiple callers need this API, or only a single dedicated mapper allowed to see the DTO?
- Will internal structure changes still impact callers?
- Do the new delegating APIs and dependencies make the class harder to maintain?

**If the answers are unclear, keep DTO access or create an external helper/policy** rather than adding methods to the root object.

## 9. Cases Where Call Chains Should Not Be “Hidden”

### 9.1. DTOs/Read Models Intended to Present Structure

```ts
type CustomerProfileView = Readonly<{
  customer: Readonly<{
    contact: Readonly<{
      preferredEmail: string;
    }>;
  }>;
}>;

function renderEmail(view: CustomerProfileView): string {
  return view.customer.contact.preferredEmail;
}
```

If `CustomerProfileView`'s contract is **intentionally a data tree for UI reading**, that navigation is not necessarily a smell. Creating domain classes just to render one field can add pointless overhead. The risk to watch is **multiple domain use cases** relying on internal structure, not a UI reading a DTO.

### 9.2. Fluent APIs and Query Builders

```ts
const query = dbQuery
  .where("status", "PAID")
  .orderBy("created_at", "desc")
  .limit(20);
```

This is a pseudo query API example, not code tied to a specific library. The chain expresses **a pipeline building a query**: each method returns the same builder or a new builder per contract. It differs from hopping from domain object to domain object to extract a field. Do not apply Hide Delegate just to cut dots in a fluent API.

### 9.3. Promise Chains and Array Transformations

```ts
const names = people
  .filter(person => person.active)
  .map(person => person.displayName)
  .sort();
```

Here the chain expresses data transformation steps. There may be performance considerations, side effects, or naming clarity to check, yet it is **not automatically Message Chains**. Avoid turning it into `People.getActiveSortedNames()` if the new name does not belong to People's responsibility or merely adds an unnecessary layer.

### 9.4. No Reasonable Owner Object Exists

A calculation needing `Order`, `Customer`, `Payment`, `PricingPolicy`, and external data does not necessarily belong on `Order`. Putting it all into `order.doEverything()` can create coupling and Large Class. An application/domain service accepting meaningful inputs can be more transparent.

### 9.5. Stable, Non-Repeated Navigation Permitted at a Boundary

Inside a mapper bridging a JSON schema and DB rows, reading `record.deliveryPlan.route.origin.address.countryCode` can be reasonable if the mapper is **tasked with knowing the schema**. The problem appears when services unrelated to mapping also depend on that chain. Draw a boundary where structure is understood, rather than demanding nothing knows what a DTO is.

## 10. Hidden Navigation Can Mask Errors, I/O Costs, and Lifecycles

When moving from a direct chain to a method, check **what side effects the hidden path had**.

### 10.1. Lazy Loading and N+1

`shipment.getPlan().getRoute().getDestination()` might trigger multiple lazy loads in an ORM. Turning it into `shipment.crossesCountryBorder()` hides **I/O from callers' sight** without making the I/O disappear. Called inside a loop over thousands of shipments, it can cause N+1 queries.

Verify:

- Which getters are pure, and which touch the database or network?
- Will the new method be called repeatedly and increase query counts?
- Is fetch join / batch loading needed at the repository?
- Should the API be sync or async? Does it hide a `Promise` behind an apparently pure getter?
- Do error ordering and transaction behavior differ when a lazy relation is missing?

If data requires I/O, do not pretend a synchronous method can return preloaded info. Use an application service/repository to load the **right-sized snapshot**, then call pure domain methods.

### 10.2. Null and Optional Chaining

`shipment.plan?.route?.destination?.address?.countryCode` returns `undefined` if a step is missing. Yet “does it cross a border?” cannot be answered from one missing country code alone.

Valid options **depending on contract**:

- Throw `Missing route` if invariants require the route to always exist.
- Return a three-state type `"SAME_COUNTRY" | "CROSS_BORDER" | "UNKNOWN"` if unrouted is a valid state.
- Require callers to complete data before asking.
- Apply a confirmed, tested fallback policy.

Do not pick `shipment.crossesCountryBorder() === false` when the route is missing, because **false** can be interpreted by callers as “confirmed same country.”

### 10.3. Does Caching Classification Become Stale?

If the route changes during a shipment's lifecycle, a cached `crossesCountryBorder()` without invalidation can return stale results. In the example, `Shipment` holds a snapshot at `restore()` time; if the business has `reroute()`, an owner must update the route and invalidate snapshots/caches or create a new instance.

**A clean method does not guarantee data consistency.** Source of truth, mutation rights, transactions, and versioning must still be clear.

### 10.4. Authorization Does Not Automatically Move with the Method

If callers previously checked address read permission before accessing `destination.address.countryCode`, switching to `shipment.shippingDestination()` without checking permissions can leak data. Keep **authorization at trust boundaries**; domain queries do not replace access control.

### 10.5. Runtime Shape and Serialization Dependencies

A domain class with private fields and methods will not automatically serialize like a flat DTO. If an external API returns `ShipmentRecord`, do not replace it with `JSON.stringify(shipment)` expecting the old schema to remain intact. Use explicit mappers/serializers, keep contract tests, and check external-repo consumers.

## 11. Testing at Boundaries and Side Effects After Hide Delegate

Unit tests for `DeliveryRoute.crossesCountryBorder()` prove the rule, yet do not guarantee the repository maps records accurately or that a use case loads data properly.

### 11.1. Contract of an Application Service Reading Shipments

```ts
interface ShipmentRepository {
  load(id: string): Promise<ShipmentRecord>;
}

interface RouteAudit {
  recordClassification(
    shipmentId: string,
    bucket: "same-country" | "cross-border"
  ): Promise<void>;
}

async function classifyAndAuditShipment(
  id: string,
  repo: ShipmentRepository,
  audit: RouteAudit
): Promise<string> {
  const record = await repo.load(id);
  const shipment = Shipment.restore(record);
  const bucket = analyticsRouteBucket(shipment);

  await audit.recordClassification(shipment.id, bucket);
  return shipmentRouteBadge(shipment);
}
```

The application service keeps responsibility for **load → domain → audit → return**. Do not move repository and audit into `Shipment` merely to hide a chain. Route classification is pure; audit recording can fail and needs testing.

### 11.2. Fake Trace for Order and Data

```ts
it("service preserves load-then-audit order and same classification", async () => {
  const trace: string[] = [];

  const repo: ShipmentRepository = {
    async load(id) {
      trace.push("load:" + id);
      return routeRecord("VN", "TH");
    }
  };

  const audit: RouteAudit = {
    async recordClassification(id, bucket) {
      trace.push("audit:" + id + ":" + bucket);
    }
  };

  const badge = await classifyAndAuditShipment(
    "SHP-001", repo, audit
  );

  expect(badge).toBe("Qua biên giới");
  expect(trace).toEqual([
    "load:SHP-001",
    "audit:SHP-001:cross-border"
  ]);
});
```

With real data or flows, add tests for:

| Case | Contract to verify |
| --- | --- |
| Repository throws | Audit is not called, error propagates |
| Audit throws | Caller gets proper error, no auto-retry unless policy exists |
| Record missing route | Validation/error per contract, never defaults to same-country |
| Swapped origin/destination mapping | Inequality still yields same Boolean, so test **positional mapping separately** if direction matters |
| Concurrent shipments | No shared mutable singleton `currentRoute`/`currentTenant` |
| DB schema change | Mapper constructs right DeliveryRoute and preserves consumer APIs |
| Lazy loader | Query count and transaction remain accurate; avoid N+1 |
| Destination country changes | Cache/snapshot does not return old classification if contract requires latest state |

**Note on “swapped origin/destination” test:** With the predicate `origin !== destination`, swapping endpoints still yields the same Boolean, so classification tests **cannot catch reversed-mapping bugs**. If destination names or leg logic depend on direction, add separate mapper/contract tests. This is why a single Boolean test cannot prove the entire object graph was refactored accurately.

## 12. Safe Refactoring Workflow Without Building a Middle Man

```mermaid
flowchart TD
    A["Find deep call chains and repeated callers"] --> B["Record caller's real need"]
    B --> C["Find owner of data and invariants"]
    C --> D{"Is this a meaningful question or just reading a DTO?"}
    D -- "Valid DTO/boundary" --> E["May keep current navigation"]
    D -- "Unclear" --> F["Check tests, change history, ownership reasons"]
    F --> C
    D -- "Meaningful question" --> G["Lock contract: output, errors, mutation, I/O"]
    G --> H["Move Method to owner when needed"]
    H --> I["Hide Delegate on API near caller when useful"]
    I --> J["Migrate callers, preserve public adapters"]
    J --> K["Test domain, callers, mapper, and side effects"]
    K --> L{"Coupling reduced without creating Middle Man?"}
    L -- "Not yet" --> M["Review boundary / trim forwarding methods"]
    M --> I
    L -- "Pass" --> N["Remove scattered chains and final verification"]
```

### Step 1 — Find chains spreading structure

Use Find References or search names like `getPlan`, `getRoute`, `getDestination`, `address`, and related property accesses. Pay attention to method chains, optional chaining, and helpers consuming nested data. Do not read every dot as a risk: focus on **the same path across multiple callers** or areas with a history of co-edits.

### Step 2 — Rewrite the caller's question in business language

Instead of “caller needs origin and destination country codes,” ask “is the caller trying to distinguish whether a route crosses a border?” This step determines **the method name and owner**.

If a caller genuinely needs a postal code to print a label, acknowledge it needs **data**, rather than turning every data-reading need into a Boolean method.

### Step 3 — Identify owners of data and decisions

Tabulate fields read/written and reasons to change. In the example, `DeliveryRoute` decides about the two route endpoints. `Shipment` can be the use-case facade. UI and analytics only format results. If external policies like customs laws are needed, call an appropriate domain service.

### Step 4 — Lock the contract before changing structure

Test same/different country, direction, missing-data boundaries, label formatting, and report codes. If lazy loading or side effects exist, test call counts and ordering. Specify whether input data is a snapshot or live object.

### Step 5 — Execute Move Method on the right logic

Place `crossesCountryBorder()` on Route or a value object owning both country codes. Do not stuff all shipping calculations into one class. Keep the method pure when its nature is pure classification.

### Step 6 — Hide Delegate at necessary boundaries

Add `Shipment.crossesCountryBorder()` when callers primarily hold Shipment and multiple places ask the same question. Do not create dozens of `getOriginAddress()`, `getOriginCity()` methods just to replace every navigation.

### Step 7 — Migrate callers incrementally and maintain compatibility

For public helpers accepting DTOs, use adapters so contracts do not change unexpectedly. For internal callers, construct the domain object once and pass it into shared functions. If consumers sit outside the repo, check versioning and migration.

### Step 8 — Verify class boundaries after the change

- Does Route keep classification and avoid UI/database dependencies?
- Does Shipment have a meaningful facade without becoming a Middle Man?
- Do UI and analytics know only the classification, not the DTO path?
- Does the mapper own the schema?
- Do missing/invalid data, identity, and async loading keep the same semantics?
- Are any remaining callers still digging deep to make the same decision themselves?

### Step 9 — Evaluate using hypothetical changes

Try replacing internal `deliveryPlan.route` with another storage structure: how many callers are affected? If only the mapper/owner needs edits, coupling may have dropped. Try changing the **Vietnamese badge**: should Route need changes? No. Try adding a **customs policy**: does Shipment start taking on too many dependencies?

This evaluates **reasons to change** rather than merely comparing chain lengths before and after.

## 13. Common Pitfalls

### 13.1. Replacing a getter chain with a shorter getter

Changing `shipment.getPlan().getRoute().getDestination().getAddress()` to `shipment.getDestinationAddress()` can help callers truly needing the address, yet if a caller only wants to know whether the route crosses a border, it still has to fetch origin/destination and compare them itself. Look for **meaningful behavior**, not just fewer tokens.

### 13.2. Forcing Shipment into a “God Facade”

Whenever a service wants a field, another method gets added: `getCarrierCode`, `getWarehouse`, `getCustomerEmail`, `getDiscount`, `getInsurancePolicy`. If the facade merely forwards everything, it enlarges the API surface, coupling, and ripple risk. Consider DTOs/query models for read needs, domain services for policies, and a narrow facade for stable questions.

### 13.3. Putting the formula in the facade instead of the owner

`Shipment.crossesCountryBorder()` reads `route.origin.countryCode` and `route.destination.countryCode` directly while `DeliveryRoute` could own the rule. If other places do the same, duplication only moved. Use **Move Method** to Route, with the facade only delegating meaningfully if needed.

### 13.4. Misinterpreting null as false

A record lacked a route and old code threw an error; new code uses `?.` and returns `false`. Callers may interpret that as “same-country route,” causing bad decisions. Verify how missing data is contracted; model UNKNOWN or throw explicitly when needed.

### 13.5. Hiding expensive I/O inside a method that looks like a simple check

`shipment.crossesCountryBorder()` querying the DB on every call becomes unexpectedly slow and hard to test; it can also trigger N+1. Keep loading in repositories/application services or make an async API with an explicit contract if truly required.

### 13.6. Ignoring stale snapshots

Calling `Shipment.restore(record)` and later having the route updated in the DB leaves the old object reporting old results. That may be right if it is a single-operation snapshot; wrong if callers need the latest data. Decide **snapshot lifecycle** and when reloading is required.

### 13.7. Misjudging two objects that look similar yet differ in ownership

The same comparison `fromCountry !== toCountry` can appear in shipping domain logic, jurisdiction analytics, and customs policy; they may carry different semantics. Do not merge purely on syntactic similarity: they must share the same **reason to change and contract**.

### 13.8. Replacing a public DTO with a domain entity

Classes with private fields, getters, and methods typically do not serialize like DTOs. If returned directly over HTTP/messages, clients may lose fields. Keep adapters/serializers, contract tests, and versioning strategies.

### 13.9. Putting behavior on generated DTOs

Codegen may overwrite any methods added to DTOs. If a DTO is a schema representation, keep it at the boundary and place domain objects or policies where rules are owned.

### 13.10. Overstating unverified behavior to look “clean”

Renaming `crossesCountryBorder()` to `requiresCustomsDeclaration()` without checking policy is a **semantic change**, not merely Rename Method. Routes with differing country codes do not necessarily carry identical customs obligations. Method names must match verified data and rules.

## 14. Metrics for Locating Issues and Measuring Effectiveness

| Signal | Can indicate | Does not prove |
| --- | --- | --- |
| Getter/property chain depth | Where callers know lots of structure | That long chains are always smells |
| Callers repeating the same path into object graph | Coupling and ripple-edit risk | That every caller should call one method |
| Files edited when internal DTO changes | Shotgun Surgery from leaked navigation | External API contracts need no update |
| Places duplicating the same predicate | Duplicate Code / Feature Envy | That predicates truly share semantics |
| Forwarding methods on facade | Middle Man / Large Class risk | That every forwarding method is useless |
| Unit tests needing a DB to check one predicate | Low separation of pure logic | That every DB test indicates bad design |
| Queries/lazy loads per use case | Possible N+1 after Hide Delegate | Using domain methods auto-reduces I/O |
| Bug history from changed access paths | Real maintenance impact | That renaming alone fixed root cause |
| Contract tests protecting DTO and domain | Degree of boundary protection | That tests cover every consumer |

**Do not make “fewer dots” a KPI.** A good outcome is **consumers not needing to understand structures outside their responsibility, clear rule owners, fewer cascading changes, and preserved data/side effects**.

## 15. Applied Exercises

### Exercise A — Finding the behavior behind a chain

A controller uses:

```ts
const origin = shipment.deliveryPlan.route.origin.address.countryCode;
const destination =
  shipment.deliveryPlan.route.destination.address.countryCode;
const badge = origin === destination
  ? "Cùng quốc gia"
  : "Qua biên giới";
```

Which method would you place on `DeliveryRoute`, which on `Shipment`, and what stays in the UI?

*Hint:* Route owns `crossesCountryBorder()`; Shipment can delegate if callers already hold Shipment; UI keeps labels and locale. Do not move Vietnamese strings into Route.

### Exercise B — Nested DTO in a read model

An admin page displays `response.customer.contact.email` directly per API schema, making no business decisions. Should we create `Customer.getContactEmail()` just to hide three dots?

*Hint:* Not enough reason. That can be valid read-model access. Ask whether the DTO intentionally exposes the structure and whether change history shows coupling.

### Exercise C — Missing route

An API allows shipments in `DRAFT` state without `deliveryPlan.route`. When using `shipment.crossesCountryBorder()`, what should it return?

*Hint:* Clarify the contract. Can use `UNKNOWN`/`NOT_ROUTED` or throw explicitly; **never default to false**, because lacking a route does not mean a same-country route.

### Exercise D — Refactoring causing N+1

Previously the repository preloaded routes for 100 shipments; after Hide Delegate, `shipment.crossesCountryBorder()` triggers lazy getters causing two extra queries per shipment. Classification unit tests still pass. How do you detect and handle this?

*Hint:* Measure query counts/traces, add ORM integration tests, consider prefetching/batch loading or projections. Functional behavior may be right while the performance contract degraded.

### Exercise E — Middle Man

A PR adds 25 methods onto `Order` just to call `order.customer.profile.address.xxx`. Callers now have fewer dots, yet Order has tons of getters. What would you review?

*Hint:* Check whether caller needs are business behavior or presentation data. Keep only meaningful/stable facade methods; consider DTOs, read models, mapping, or appropriate policies. Counting getters is insufficient to conclude.

### Exercise F — Classification vs. customs policy

Someone wants to rename `crossesCountryBorder()` to `requiresCustomsDeclaration()` because “crossing a border requires declaration.” What must be asked?

*Hint:* Legal conditions, goods types, countries and customs zones, exceptions, policy versions, and who holds responsibility. Country-code comparison alone does not answer customs obligations; a separate contract is required.

### Exercise G — Snapshot mutated after restoration

A mutable record is passed to `Shipment.restore(record)`. Later another flow mutates `record.deliveryPlan.route.destination.address.countryCode`. The before version read the live object; the after version saved strings during restore. Are the two versions still equivalent?

*Hint:* Not necessarily. Determine whether the record is an immutable snapshot or live data, when reloads/updates apply, and who owns mutation. If semantics change, test and decide explicitly.

### Exercise H — Mapper swaps route endpoints

During a schema change, the mapper accidentally swaps origin and destination. The `crossesCountryBorder()` test for VN → TH still returns true. Why didn't the test catch it, and what should be checked?

*Hint:* The `a !== b` predicate is symmetric, so swapping positions leaves the result unchanged. Add tests mapping direction, specific positions/fields, and direction-dependent use cases.

### Exercise I — Public API of a helper

An external package already uses `shipmentRouteBadgeBefore(record: ShipmentRecord)`. After refactoring, a developer changes it to `shipmentRouteBadge(shipment: Shipment)` and publishes an unversioned update. What problem occurs?

*Hint:* Consumer signature and serialization contracts broke; keep an adapter with the old name/signature or run migration/versioning, testing package consumers as needed.

### Exercise J — Should a domain method perform side effects?

A helper in `DeliveryRoute` wants to call an exchange-rate system to convert fees by country. Should Route make HTTP calls itself to “hide a chain”?

*Hint:* Not by default. Route owns its data and predicate, whereas external prices/exchange rates need a pricing policy/application service fetching data at the right time with I/O, caching, and transaction tests.

### Message Chains Review Sheet Template

```text
Current chain:          shipment.deliveryPlan.route.origin.address.countryCode
Callers:                Badge UI, Analytics, some internal helpers
Real need:              Classify same-country vs cross-border route
Data assumptions:       Valid, normalized country codes, stable snapshot
Decision fields:        Origin + Destination of DeliveryRoute
Business owner:         DeliveryRoute.crossesCountryBorder()
Needed facade:          Shipment.crossesCountryBorder() for Shipment callers
Keep out of domain:     Language labels, analytics buckets, customs policy
Preserved contracts:    Same/cross-border, boundary data errors
Refactoring risks:      Mutable aliases, lazy-load, nulls, public API, serialization
Tests:                  Country table, callers, mapper, I/O if any
Middle Man guard:       Do not add getters for every nested field
Metrics:                Callers coupled to DTO, files edited, query count
Success criteria:       Callers ask for behavior, clear owner, results unchanged
```

## Key Takeaways

**Hide navigation behind meaningful behavior on the right object**, rather than merely shortening dot chains. When multiple callers drill through `a.b.c.d` to make a shared decision, find **the business question**, move the rule to the data owner with **Move Method** if needed, and expose **Hide Delegate** at a boundary close to callers when it truly lowers coupling. Keep UI, analytics, repositories, and external policies in their proper roles; do not turn a facade into a **Middle Man** or an entity into a **Large Class**. Read contracts for missing data, snapshots, mutation, lazy loading, APIs, and side effects, then verify with **independent tests, caller tests, mapper tests, and maintainability metrics**. The goal is **callers less coupled to internal structure, rules with a single clear owner, and no unintended changes in observable behavior**.
