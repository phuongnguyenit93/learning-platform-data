# Handling Repeated Parameter Groups While Keeping Input Meaning Clear

When multiple functions repeatedly take the same group of parameters, it can be a sign of **Data Clumps**: a group of data that often appears together but has not yet been modeled as a named concept with its own rules. For instance, several functions might all accept `street`, `city`, `postalCode`, and `countryCode`; another group might all take `startDate`, `endDate`, and `timezone`. Readers have to remember the meaning of each positional slot, callers easily swap arguments, and validation gets duplicated.

A common solution is **Extract Parameter Object**: grouping semantically related parameters into a named object. When the data group has its own identity, rules, or invariants, a **Value Object** can be used. However, do not group parameters merely because they share a data type. Two fields both being `string` does not mean they form one concept; two functions both accepting `id` does not prove they share a policy.

Within the **Scenarios and Practice** chapter of the Code Smell module, this lesson teaches how to identify repeated parameter groups, verify relationships among the data, choose an appropriate modeling level, and migrate safely. It connects Data Clumps with Duplicate Code, Long Method, Feature Envy, and Shotgun Surgery: a well-modeled data group consolidates validation and semantics in one place, whereas a poor abstraction introduces new coupling.

After this lesson, you will be able to:

- Detect Data Clumps across function signatures, fields, constructors, and call sites.
- Distinguish meaningful data groups from parameters that merely co-occur by coincidence.
- Choose between parameter objects, value objects, domain entities, or keeping parameters separate.
- Decide naming, visibility, mutability, and validation for a data group.
- Refactor step by step without altering parameter order or unintended behavior.
- Write tests for invariants, boundary cases, and backward compatibility.
- Recognize when a new object is just a data bag or an overly broad shared abstraction.

## 1. What Are Data Clumps?

**Data Clumps** are groups of values that repeatedly appear together in multiple places across a system, yet are still passed or stored as discrete variables. The values typically share a business relationship or together form a single unit of data.

Example:

```ts
function calculateShipping(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): number {
  // ...
}

function validateDeliveryAddress(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): string[] {
  // ...
}

function formatAddress(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): string {
  // ...
}
```

Four parameters repeat across three functions. If all four describe a delivery address, they likely belong to a named concept such as `DeliveryAddress`.

### 1.1. Why Do Discrete Parameter Groups Cause Friction?

- **Hard-to-read call sites:** four consecutive strings do not reveal order or meaning if caller variable names are unclear.
- **Swapped arguments:** `city` and `postalCode` are both strings, so the compiler will not catch transposition.
- **Duplicated validation:** each function checks blank fields, postal code format, or country codes independently.
- **Spreading changes:** adding a field like `region` forces edits across many signatures and callers.
- **Scattered semantics:** each place may interpret addresses, date ranges, or money amounts slightly differently.
- **Hard to test conceptually:** there is no single place to test invariants of the data group as a whole.

### 1.2. Data Clumps Do Not Only Appear in Parameter Lists

Data groups can appear in:

- Parameters of multiple functions/methods.
- Fields of multiple classes.
- Local variables passed together across multiple layers.
- Columns in records/database rows always read and updated as a unit.
- Elements within event payloads or API requests.

The notable signal is that the group of fields is usually **created, passed, validated, stored, or changed together**.

## 2. Identify by Evidence, Not Parameter Count Alone

A function with eight parameters does not automatically have Data Clumps. A group of three parameters repeating across multiple use cases can be much more telling. Investigate:

1. Which parameters appear together across multiple signatures?
2. Do they form a single concept in the domain language?
3. Are they created and validated together?
4. Are they consistently passed as a unit across layers?
5. When one field changes, are the remaining fields related?
6. Do they share invariants or conversion rules?

### 2.1. Strong Signals

| Signal | Example | Why Worth Investigating |
| --- | --- | --- |
| Co-occurring in multiple signatures | `startDate`, `endDate`, `timezone` in 5 functions | May represent a semantic date interval |
| Validated together | `amount` and `currency` must be valid together | May be `Money` |
| Created from the same input | Address fields collected from the same form | May be `Address` |
| Crossing multiple layers together | Controller → service → repository always pass 4 fields | May be missing a named object |
| Changing together in PRs | Adding `countryCode` touches 6 call sites | Possible change coupling |
| Shared invariants | `startAt` must precede `endAt` | May be `DateRange` |

### 2.2. Weak or Misleading Signals

- Multiple parameters of the same type without shared meaning.
- Fields appearing together simply because one function is overly broad.
- Two data groups sharing names yet belonging to different bounded contexts.
- A group of fields appearing at a single call site with no invariants.
- An object created solely to shrink parameter counts with no semantics.

Occurrence count is one piece of evidence, not a conclusion. Inspect code and callers to see if the group truly shares an owner.

## 3. Distinguishing Parameter Object, Value Object, and Entity

The three modeling approaches serve different goals.

| Kind | Purpose | Identity | Example |
| --- | --- | --- | --- |
| **Parameter Object** | Groups frequently co-occurring parameters to make signatures readable | Usually needs no separate identity | `SearchCriteria` |
| **Value Object** | Represents a domain value with semantics, value equality, and invariants | No separate identity | `Money`, `DateRange`, `PostalAddress` |
| **Entity** | Represents an object with its own identity and lifecycle | Has stable identity | `Customer`, `Order` |

A parameter object can evolve into a value object if the data group gains its own rules and behavior. Yet there is no need to turn every parameter object into a full domain object.

### 3.1. When Is a Parameter Object Enough?

For example, a report query accepting multiple filters:

```ts
type ReportFilters = {
  fromDate?: string;
  toDate?: string;
  status?: "draft" | "posted" | "void";
  ownerId?: string;
  includeArchived?: boolean;
};

function searchReports(filters: ReportFilters): Report[] {
  // ...
  return [];
}
```

If the object mainly groups inputs and has no complex invariants yet, a parameter object suffices. Do not add factories, repositories, or domain services just to wrap a simple input structure.

### 3.2. When Does a Value Object Fit?

If the data group has rules that must always hold, place invariants close to the data:

- `Money` never mixes amounts and currencies arbitrarily.
- `DateRange` ensures start date is not after end date.
- `EmailAddress` normalizes and validates format per contract.
- `PostalAddress` carries country-specific semantics.

Value objects should normally be immutable: construct a valid instance and forbid mutating individual fields in ways that could break invariants.

### 3.3. When Is an Entity Needed?

If the data has identity, history, lifecycle, or needs change tracking over time, an entity may fit. For instance, `DeliveryAddress` stored as a customer's default address with its own ID is an entity in the address-management context. By contrast, a snapshot address on an order can be an immutable value object preserving the exact data at order placement.

## 4. Running Scenario: Delivery Address

Suppose a sales system has functions accepting four address fields. The same address is used to check delivery eligibility, calculate fees, and print labels.

### 4.1. Before Refactoring

```ts
type DeliveryQuote = {
  feeMinor: number;
  estimatedDays: number;
};

function validateAddress(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): string[] {
  const errors: string[] = [];
  if (!street.trim()) errors.push("STREET_REQUIRED");
  if (!city.trim()) errors.push("CITY_REQUIRED");
  if (!postalCode.trim()) errors.push("POSTAL_CODE_REQUIRED");
  if (!/^[A-Z]{2}$/.test(countryCode)) {
    errors.push("INVALID_COUNTRY_CODE");
  }
  return errors;
}

function quoteDelivery(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): DeliveryQuote {
  const errors = validateAddress(
    street, city, postalCode, countryCode
  );
  if (errors.length > 0) throw new Error(errors.join(","));

  return {
    feeMinor: countryCode === "VN" ? 30_000 : 80_000,
    estimatedDays: countryCode === "VN" ? 2 : 7,
  };
}

function printLabel(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): string {
  return [street, city, postalCode, countryCode].join(", ");
}
```

Here the parameter group repeats and represents a delivery address. Before refactoring, check one question: are validation rules identical across all countries? For example, postal codes may be optional in some countries or follow different formats. If rules differ, the object should hold the country code and apply an appropriate policy rather than hardcoding one global regex.

### 4.2. Call Site Before Refactoring

```ts
const quote = quoteDelivery(
  form.street,
  form.city,
  form.postalCode,
  form.countryCode
);
```

Readers must remember the order of four strings. If `city` and `postalCode` are swapped, TypeScript still compiles.

## 5. Refactoring via Extract Parameter Object

Start by creating a named type, then migrate function signatures and callers. When complex invariants are not yet required, a type/interface works well:

```ts
type DeliveryAddressInput = Readonly<{
  street: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;

function validateAddress(
  address: DeliveryAddressInput
): string[] {
  const errors: string[] = [];
  if (!address.street.trim()) errors.push("STREET_REQUIRED");
  if (!address.city.trim()) errors.push("CITY_REQUIRED");
  if (!address.postalCode.trim()) {
    errors.push("POSTAL_CODE_REQUIRED");
  }
  if (!/^[A-Z]{2}$/.test(address.countryCode)) {
    errors.push("INVALID_COUNTRY_CODE");
  }
  return errors;
}

function quoteDelivery(
  address: DeliveryAddressInput
): DeliveryQuote {
  const errors = validateAddress(address);
  if (errors.length > 0) throw new Error(errors.join(","));

  return {
    feeMinor: address.countryCode === "VN" ? 30_000 : 80_000,
    estimatedDays: address.countryCode === "VN" ? 2 : 7,
  };
}

function printLabel(address: DeliveryAddressInput): string {
  return [
    address.street,
    address.city,
    address.postalCode,
    address.countryCode,
  ].join(", ");
}
```

Call sites become clearer:

```ts
const address: DeliveryAddressInput = {
  street: form.street,
  city: form.city,
  postalCode: form.postalCode,
  countryCode: form.countryCode,
};

const quote = quoteDelivery(address);
```

The compiler protects field names and object shape. However, an object literal can still hold invalid values. TypeScript types do not validate runtime data arriving from HTTP, JSON, or databases.

## 6. Promoting a Parameter Object to a Value Object When Invariants Exist

If the address has construction validity rules and serves as a domain concept, close the constructor and allow creation only through a factory:

```ts
type AddressInput = Readonly<{
  street: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;

type AddressError =
  | "STREET_REQUIRED"
  | "CITY_REQUIRED"
  | "POSTAL_CODE_REQUIRED"
  | "INVALID_COUNTRY_CODE";

class DeliveryAddress {
  private constructor(
    readonly street: string,
    readonly city: string,
    readonly postalCode: string,
    readonly countryCode: string
  ) {}

  static create(input: AddressInput):
    | { ok: true; value: DeliveryAddress }
    | { ok: false; errors: AddressError[] } {
    const errors: AddressError[] = [];

    if (!input.street.trim()) errors.push("STREET_REQUIRED");
    if (!input.city.trim()) errors.push("CITY_REQUIRED");
    if (!input.postalCode.trim()) {
      errors.push("POSTAL_CODE_REQUIRED");
    }
    if (!/^[A-Z]{2}$/.test(input.countryCode)) {
      errors.push("INVALID_COUNTRY_CODE");
    }

    if (errors.length > 0) return { ok: false, errors };

    return {
      ok: true,
      value: new DeliveryAddress(
        input.street.trim(),
        input.city.trim(),
        input.postalCode.trim(),
        input.countryCode,
      ),
    };
  }
}
```

This example shows a factory returning explicit errors rather than constructing an invalid object. In production systems, address validation depends on country and delivery carrier; do not treat a two-letter regex as a full international address rule. Use country-specific policies or validation adapters.

### 6.1. Invariants Should Belong to the Right Owner

Place rules close to the object when:

- All consumers must obey the same invariants.
- Rules do not depend on a specific use case.
- The object can guarantee valid state after construction.
- Changing the rule needs a single clear owner.

Keep validation at the application layer when:

- Rules apply only to one workflow.
- Outcomes depend on permissions, feature flags, or external data.
- Errors must conform to a specific protocol/API shape.
- Validation requires I/O or calling external providers.

Do not put HTTP statuses, database lookups, or notification sending inside a Value Object. Value objects should focus on data semantics.

### 6.2. Immutability vs. Mutability

If an object is shared across places, mutable fields can be modified after validation:

```ts
type MutableAddress = {
  street: string;
  city: string;
};

const address: MutableAddress = {
  street: "1 Main Road",
  city: "Hanoi",
};

validateAddress(address);
address.city = "";
// The object was validated but is no longer valid.
```

Using `readonly`, immutable value objects, or creating new instances on updates preserves invariants. To update part of an address, provide a method returning a new validated instance.

## 7. Do Not Group Parameters Just Because They Share a Type

A common refactoring mistake is bundling unrelated strings or numbers into a generic object. That lowers parameter count while erasing domain meaning.

Consider two functions:

```ts
function loadCustomer(customerId: string): Customer {
  // ...
  throw new Error("example");
}

function loadOrder(orderId: string): Order {
  // ...
  throw new Error("example");
}
```

Do not create a single `Identifier` object just because both are strings when customer IDs and order IDs have different semantics, validation, formats, or owners.

### 7.1. Use Branded Types When Distinguishing Primitives

TypeScript can distinguish primitives using brands:

```ts
type CustomerId = string & { readonly __brand: "CustomerId" };
type OrderId = string & { readonly __brand: "OrderId" };

function loadCustomer(id: CustomerId): Customer {
  // ...
  throw new Error("example");
}

function loadOrder(id: OrderId): Order {
  // ...
  throw new Error("example");
}
```

Brands prevent swapping two IDs of the same primitive at compile time when created via proper factories/validators. They do not validate runtime data on their own and must not be cast arbitrarily at call sites.

### 7.2. Groups with Identical Fields but Different Meanings

Examples:

- `BillingAddress` and `ShippingAddress` may differ in validation, privacy, and snapshot timing.
- `CreatedAt` and `ExpiresAt` are both timestamps yet carry different semantics.
- `NetAmount` and `TaxableAmount` are both monetary values with different meanings.
- `SourceAccount` and `DestinationAccount` both have account IDs yet follow different authorization rules.

If two data groups belong to different contexts, consider separate types. Do not force one global abstraction just to cut line count.

## 8. Other Parameter Groups: `Money` and `DateRange`

### 8.1. `Money`: Amount Always Travels with Currency

If several functions take `amount` and `currency` separately, model them together:

```ts
type CurrencyCode = "VND" | "USD" | "EUR";

class Money {
  private constructor(
    readonly minorUnits: bigint,
    readonly currency: CurrencyCode
  ) {}

  static of(
    minorUnits: bigint,
    currency: CurrencyCode
  ): Money {
    return new Money(minorUnits, currency);
  }

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new Error("CURRENCY_MISMATCH");
    }
    return Money.of(
      this.minorUnits + other.minorUnits,
      this.currency
    );
  }
}
```

Here `Money` protects the invariant of adding amounts in the same currency. Real systems also need scale, rounding, exchange rates, and currency metadata per contract. The example uses `bigint` to illustrate integer minor units; serializing `bigint` over JSON must be handled explicitly.

### 8.2. `DateRange`: Start and End Have a Relationship

```ts
class DateRange {
  private constructor(
    readonly start: Date,
    readonly endExclusive: Date
  ) {}

  static create(start: Date, endExclusive: Date): DateRange {
    if (
      Number.isNaN(start.getTime()) ||
      Number.isNaN(endExclusive.getTime())
    ) {
      throw new Error("INVALID_DATE");
    }
    if (start.getTime() >= endExclusive.getTime()) {
      throw new Error("INVALID_DATE_RANGE");
    }
    return new DateRange(
      new Date(start.getTime()),
      new Date(endExclusive.getTime())
    );
  }

  contains(value: Date): boolean {
    const time = value.getTime();
    return time >= this.start.getTime() &&
      time < this.endExclusive.getTime();
  }
}
```

Using a half-open interval `[start, end)` prevents adjacent intervals from overlapping at boundaries. Yet that is a semantic choice requiring agreement; if a system uses end-inclusive intervals or local dates instead of instants, model the actual requirement.

### 8.3. Do Not Merge Data Without Shared Invariants

A function taking `page`, `pageSize`, and `sortDirection` can use `PaginationOptions` because they describe pagination together. Yet `customerId`, `pageSize`, and `locale` do not naturally form one object merely because an endpoint passes them together. Check whether they have a domain name or shared owner.

## 9. Choosing the Name and Boundaries of a Parameter Object

The object name should reflect **the concept callers operate on**, not merely state that it holds parameters.

| Weak Name | More Meaningful Name | When Appropriate |
| --- | --- | --- |
| `Params` | `DeliveryAddress` | Fields together describe a shipping address |
| `Data` | `DateRange` | Start/end share interval invariants |
| `Options` | `ReportFilters` | Fields represent query filters |
| `CommonInfo` | `Money` | Amount/currency form a monetary value |
| `Request` | `CreateOrderCommand` | Input expresses a business intent |

### 9.1. Do Not Create a "God Parameters" Object

An object with 25 fields from unrelated groups just to shrink parameter lists moves the problem from functions to objects. Signs:

- Many fields are used only by unrelated methods.
- Many fields are optional with confusing state combinations.
- The object has one group of fields for shipping, another for payment, and another for reporting.
- Callers must construct a huge object even when needing only two fields.

Split by meaningful concepts and use cases. A command object can hold many fields if they jointly form one business intent, yet it must not become a data bag shared across every API.

### 9.2. Choose Optional vs. Required Deliberately

If a field is always required for an invariant, make it required. If a field is optional because a workflow may omit it, mark it optional with clear semantics. Avoid making every field optional for "reusability," since that makes valid states hard to pin down.

For instance, `DateRange` should not allow `start` or `end` to be `undefined` when the concept requires both. `ReportFilters` can allow `fromDate` to be omitted because a query need not bound the start date.

## 10. Safe Step-by-Step Refactoring

When a parameter group already spans many call sites, changing every signature at once creates a huge diff. A small, verifiable workflow:

1. **Locate signatures:** find methods with repeated field groups; list callers and construction sites.
2. **Verify semantics:** determine whether the fields share a concept, invariants, and owner.
3. **Choose name and scope:** decide whether the parameter object is module-internal or part of a public contract.
4. **Create the new type/object:** declare required/optional fields and mutability explicitly.
5. **Write baseline tests:** capture outputs, errors, validation, and side effects of current functions.
6. **Migrate one function:** add a temporary overload/wrapper if compatibility is needed, then migrate the implementation to the new object.
7. **Migrate callers in batches:** prioritize internal callers first, then public APIs or external consumers.
8. **Remove old parameters:** delete wrappers only when no supported consumers or legacy versions remain.
9. **Add invariants/validation:** move shared rules into the object once semantics are confirmed.
10. **Review naming and ownership:** ensure the object has not become a multi-context data bag.
11. **Run tests and static checks:** verify call sites, serialization, contracts, and boundary cases.
12. **Document trade-offs:** update API migration notes, compatibility status, and reasons similar-looking groups were kept separate.

### 10.1. Find Call Sites Before Changing Signatures

Searching by method name and parameters uncovers callers outside the definition file. With dynamic dispatch, reflection, serialization, or plugins, text search alone is insufficient; inspect runtime registrations and integration tests.

### 10.2. Migrate One Method First

You do not need to migrate every method at once. Pick one method with clear boundaries and internal callers, switch it to the new object, run tests, and only then expand. If the data hypothesis turns out wrong, you can stop after a small change.

### 10.3. Keep Temporary Wrappers for Compatibility

If a public API cannot change immediately, keep a wrapper:

```ts
function quoteDeliveryWithAddress(
  address: DeliveryAddressInput
): DeliveryQuote {
  // New implementation.
  return {
    feeMinor: address.countryCode === "VN" ? 30_000 : 80_000,
    estimatedDays: address.countryCode === "VN" ? 2 : 7,
  };
}

/** @deprecated Use quoteDeliveryWithAddress. */
function quoteDeliveryLegacy(
  street: string,
  city: string,
  postalCode: string,
  countryCode: string
): DeliveryQuote {
  return quoteDeliveryWithAddress({
    street,
    city,
    postalCode,
    countryCode,
  });
}
```

Wrappers preserve legacy APIs during a transition window. Record an expiration timeline or removal condition; otherwise, wrappers become permanent compatibility branches. For public libraries, follow versioning and deprecation policies.

## 11. Validation, Normalization, and Serialization

Parameter objects are often convenient places for validation, yet three distinct tasks must be separated:

- **Validation:** does the data satisfy conditions?
- **Normalization:** is the representation standardized, such as trimming or uppercasing?
- **Serialization:** how is the object converted to JSON, database rows, or message contracts?

These three tasks can belong to different layers. Do not put all logic into constructors automatically.

### 11.1. Check Data at Boundaries

Data arriving over HTTP/JSON is untrusted runtime data. A TypeScript interface only helps at compile time; it does not guarantee actual requests carry fields of the right types.

Example:

```ts
type AddressDto = {
  street?: unknown;
  city?: unknown;
  postalCode?: unknown;
  countryCode?: unknown;
};

function parseAddressDto(dto: AddressDto): AddressInput {
  if (
    typeof dto.street !== "string" ||
    typeof dto.city !== "string" ||
    typeof dto.postalCode !== "string" ||
    typeof dto.countryCode !== "string"
  ) {
    throw new Error("INVALID_ADDRESS_PAYLOAD");
  }

  return {
    street: dto.street,
    city: dto.city,
    postalCode: dto.postalCode,
    countryCode: dto.countryCode,
  };
}
```

This is a minimal illustrative parser. Production systems may use schema validators to collect multiple errors at once, while keeping a clear boundary between external DTOs and internal domain value objects.

### 11.2. Do Not Normalize Silently When Semantics Are Unclear

Trimming whitespace or uppercasing country codes looks harmless, yet can alter data that needs preservation. For example, identifiers or addresses may need raw input stored for auditing. Determine:

- Does raw input need to be preserved?
- Is the normalized value the canonical form?
- Are comparisons case-sensitive?
- Does locale affect normalization?
- Does the API response return raw or normalized values?

### 11.3. DTOs and Domain Objects Are Not Necessarily the Same

An API DTO may have optional fields for patch requests. A domain object may require full invariants. Do not share one type across create, update, persistence, and domain solely because field names overlap.

Example:

```ts
type UpdateAddressRequest = {
  street?: string;
  city?: string;
  postalCode?: string;
};

type CompleteAddress = Readonly<{
  street: string;
  city: string;
  postalCode: string;
  countryCode: string;
}>;
```

A patch request describes **which fields to update**; `CompleteAddress` describes a complete address. Same business concept, different input data semantics.

### 11.4. Serialization and Versioning

When a parameter object becomes part of a public API or event payload:

- Renaming fields can break consumers.
- Adding required fields can break legacy clients.
- Changing primitives to nested objects alters JSON shapes.
- Value objects may need custom serializers/deserializers.
- Persistence mapping may need migrations or dual-reads.

Treat external shapes as contracts. You can retain old DTOs and map to new internal objects so domain refactoring does not change wire protocols simultaneously.

## 12. Testing Data Groups and the Refactoring Process

Tests should protect the object's semantics, methods using it, and boundary contracts.

### 12.1. Testing Value Object Invariants

```ts
import { describe, expect, it } from "vitest";

describe("DeliveryAddress", () => {
  it("creates a valid address after normalizing", () => {
    const result = DeliveryAddress.create({
      street: "  1 Main Road ",
      city: " Hanoi ",
      postalCode: "100000",
      countryCode: "VN",
    });

    expect(result.ok).toBe(true);
    if (result.ok) {
      expect(result.value.street).toBe("1 Main Road");
      expect(result.value.city).toBe("Hanoi");
    }
  });

  it("returns errors when required fields are missing", () => {
    const result = DeliveryAddress.create({
      street: " ",
      city: "",
      postalCode: "",
      countryCode: "Vietnam",
    });

    expect(result).toEqual({
      ok: false,
      errors: [
        "STREET_REQUIRED",
        "CITY_REQUIRED",
        "POSTAL_CODE_REQUIRED",
        "INVALID_COUNTRY_CODE",
      ],
    });
  });
});
```

These tests match the chosen validation example. If policies vary by country, add tests per policy; do not assert one universal rule without a contract.

### 12.2. Characterization Tests Before and After

For methods being refactored, preserve expected behavior:

```ts
it("preserves delivery quote result for a Vietnam address", () => {
  const address: DeliveryAddressInput = {
    street: "1 Main Road",
    city: "Hanoi",
    postalCode: "100000",
    countryCode: "VN",
  };

  expect(quoteDelivery(address)).toEqual({
    feeMinor: 30_000,
    estimatedDays: 2,
  });
});
```

If legacy logic emits warnings, errors, or side effects, record them separately. Do not test only the happy path if refactoring could alter validation order or output contracts.

### 12.3. Tests Preventing Argument Swaps

Branded types help the compiler prevent swapped IDs. For parameter objects, tests can verify DTO/form mapping does not transpose fields. For instance, a parser test should assert `city` is not mapped to `postalCode`.

### 12.4. Contract Tests for APIs/Events

If a new object changes request or event shapes:

- Test serialized payloads.
- Test legacy consumers against new payloads if compatibility is required.
- Test defaults for new fields.
- Test unknown fields or version handling per contract.
- Test round-trips where persistence serialization matters.

### 12.5. Do Not Lock Implementation Details

Do not test how many methods an object has, whether it is a class or interface, or which factory created it unless that is part of the contract. Test invariants and observable behavior so future refactorings stay flexible.

## 13. Evaluating Trade-Offs: Does the Abstraction Truly Help?

Parameter Objects reduce discrete parameters yet introduce new costs. Weigh both sides:

| Benefit | Potential Cost |
| --- | --- |
| Call sites show explicit field names | Callers must construct an object |
| Consolidates validation/invariants | More complex constructors/factories |
| Reduces multi-function signature edits | Public APIs/serialization may require versioning |
| Centralizes semantics | Object risks becoming a god object |
| Easier to test data groups | Tests may accidentally lock normalization or implementation |
| Expresses domain concepts | Premature abstraction before semantics stabilize |

### 13.1. When Should Parameters Stay Separate?

- The group appears only once and has no shared invariants.
- Values share primitive types yet differ in meaning or ownership.
- The function has few parameters, clear call sites, and no change coupling.
- A new object would only be a one-off wrapper without improving semantics.

### 13.2. When Should You Extract a Parameter Object?

- The same group appears across multiple signatures.
- Callers consistently construct/pass the group as a unit.
- Adding/removing a field regularly forces edits across many callers.
- A named concept helps readers understand the inputs better.

### 13.3. When Should You Create a Value Object?

- The data group has invariants or domain operations.
- Value-based equality is meaningful.
- You need to guarantee the object is always in a valid state.
- Multiple consumers require the same semantics.

### 13.4. When Should You Avoid a Shared Abstraction?

- Two bounded contexts have different semantics.
- One object would have to know too many policies.
- Changing a field in one context impacts the other context.
- The shared abstraction needs many optional fields or flags to distinguish workflows.

In those cases, two separate types may share a few field names while maintaining cleaner boundaries.

## 14. Common Mistakes When Handling Data Clumps

### 14.1. Grouping Parameters Just to Lower Counts

Creating an object without business meaning does not make call sites clearer. If an object merely holds two unrelated variables, the group is still poorly modeled.

### 14.2. Creating One Overly Broad Object for Every Use Case

An object with many optional fields and flags typically hides multiple distinct concepts. Splitting by workflow or domain concept is clearer than a giant `CommonParams`.

### 14.3. Merging Two Bounded Contexts Because Fields Match

Shipping addresses and billing addresses can differ in policies, privacy, lifecycle, and snapshot timing. Share types only when semantics truly align.

### 14.4. Putting All Validation Inside Constructors

Validation depending on external providers, authorization, or workflows does not belong in a value object. Keep intrinsic invariants in the object; keep I/O and application policies in appropriate layers.

### 14.5. Believing TypeScript Types Validate JSON

Types and interfaces do not verify runtime data. Parse and validate at boundaries before constructing domain objects.

### 14.6. Turning a Parameter Object into Mutable Shared State

If multiple services mutate the object, invariants can break and results become order-dependent. Prefer immutable objects or copy on modification.

### 14.7. Changing Public API Shapes Without Migration

Replacing four parameters with one object can break clients, event consumers, and SDKs. Keep wrappers or version contracts per compatibility policy.

### 14.8. Overusing Value Objects

You do not need a class for every group of fields. If a type is simple with no invariants or distinct behavior, an interface may suffice.

### 14.9. Choosing Generic Names

`Data`, `Params`, and `Info` do not help readers grasp meaning. Names should express concept and context, such as `DeliveryAddress`, `ReportFilters`, or `DateRange`.

### 14.10. Changing Signatures Without Auditing Call Sites

Dynamic dispatch, reflection, plugins, and serialized payloads may not be caught by the compiler. Audit both internal callers and external contracts.

### 14.11. Failing to Test Field Ordering or Mapping

Even with named fields, mappers can assign the wrong field. Test DTO-to-domain mapping and boundaries, especially when fields share primitive types.

### 14.12. Creating Shared Abstractions Too Early

Two data groups may look alike today yet evolve differently. Verify ownership and change history before placing them in a shared module.

## 15. Practice Scenarios: Choosing How to Model Parameter Groups

### Scenario A — Address Group Repeating Across Three Functions

`validateAddress`, `quoteDelivery`, and `printLabel` all accept `street`, `city`, `postalCode`, `countryCode`. The fields come from the same form and travel together.

**Question:** Is there enough evidence to Extract Parameter Object?

Hint: Strong signal of a shared concept. Confirm country-specific semantics and ownership; introduce `DeliveryAddressInput` first, then promote to a Value Object if shared invariants truly exist.

### Scenario B — Two IDs Both Typed as String

`loadCustomer(customerId)` and `loadOrder(orderId)` both take strings, yet the IDs have different formats and owners.

**Question:** Should they be combined into `Identifier`?

Hint: Not merely because they share a primitive. You can use branded types or distinct types so the compiler prevents swaps. Each ID keeps its own validation and owner.

### Scenario C — Time Interval with Timezone

Five functions accept `startDate`, `endDate`, `timezone`. Some handle local calendars; others handle UTC instants.

**Question:** Should a single shared `DateRange` be created?

Hint: Clarify semantics. A local calendar range and an instant interval are not necessarily the same type. You may need `LocalDateRange` and `InstantRange`, or an explicit timezone policy.

### Scenario D — Amount and Currency

Payment functions take numeric `amount` and string `currency`. Some places round by currency while others only display.

**Question:** When should `Money` be created?

Hint: If they jointly represent a monetary value with invariants/operations like addition, comparison, and rounding, `Money` fits. Define minor units, scale, and exchange-rate semantics. Do not merely wrap two fields without protecting rules.

### Scenario E — Report Filters

An API accepts `fromDate`, `toDate`, `status`, `ownerId`, and `includeArchived`. All fields are optional; each filter is independent.

**Question:** Parameter Object or Value Object?

Hint: `ReportFilters` is an appropriate parameter object for grouping query inputs. If `fromDate`/`toDate` have their own invariant, you can use `DateRange` for that pair without turning the entire filter set into a Value Object.

### Scenario F — Shipping and Billing Address

Both objects have `street`, `city`, `postalCode`, `countryCode`. Shipping checks delivery zones; billing preserves invoice data at checkout time.

**Question:** Should they share `Address`?

Hint: They may share small value types if semantics align, yet the two aggregates/contexts have different lifecycles and policies. Do not let shipping validation changes alter billing snapshots.

### Scenario G — One Object with 25 Fields

A team creates `RequestContext` containing user, tenant, locale, pagination, address, payment, report filters, and feature flags, passing it to nearly every service.

**Question:** Does this object solve Data Clumps?

Hint: It likely shifts coupling from functions into a god object. Split by concept and use case; pass only the dependencies each service actually needs instead of passing the entire context everywhere.

### Scenario H — Patch Request vs. Domain Object

An address update API lets callers send only `city` or `postalCode`. The domain address requires all of `street`, `city`, `postalCode`, and `countryCode`.

**Question:** Should both use the same type?

Hint: No. A patch DTO represents changed fields; the domain object represents a complete valid state. Apply the patch to current state, validate the result, and create a new object.

### Scenario I — Changing a Public SDK Signature

A public SDK has a function taking four parameters. The team wants to switch to an object, yet many clients run older versions.

**Question:** How do you migrate safely?

Hint: Add a new API accepting the object, retain the old wrapper marked deprecated. Track adoption, announce removal dates under your versioning policy, and test both paths during transition.

### Scenario J — Same Fields, Different Timing

`Order` stores the delivery address at placement time. `Customer` profile stores the current default address. Both share the same four fields.

**Question:** Should both reference the same mutable address object?

Hint: Usually no. `Order` needs an immutable snapshot to preserve history; `Customer` profile holds updatable state. They can share value semantics when creating snapshots, yet lifecycles and ownership differ.

### Scenario K — Data Clumps Caused by Long Method

A method takes `userId`, `tenantId`, `locale`, `startDate`, `endDate`, `status`, `page`, and `pageSize`. Closer inspection shows identity/context, date range, and pagination parameters.

**Question:** Is bundling all of them into `SearchParams` reasonable?

Hint: You can split into meaningful groups such as `TenantContext`, `DateRange`, `PaginationOptions`, and specific filters. Group only what travels together with clear semantics.

### Scenario L — Duplicate Code Across Two Contexts

Two modules have a phone-number normalization function. One serves login; the other serves directory display and supports internal extensions.

**Question:** Should you Extract Shared `PhoneNumber`?

Hint: Verify format, validation, normalization, and security semantics. If one context needs canonical E.164 while the other keeps raw extensions, separate types/adapters may be needed. Share only truly common semantics.

## 16. Review Checklist: Is the Parameter Group Modeled Properly?

### A. Data Clumps Evidence

- Do the fields appear together across multiple methods/callers?
- Are they created, validated, passed, or changed as a unit?
- Do they share a concept name in the business language?
- Do they share invariants or conversion rules?
- Have PR history and callers been inspected to verify change coupling?

### B. Boundaries and Semantics

- Does the object represent exactly one concept and one owner?
- Are contexts with similar fields but different semantics kept distinct?
- Is Parameter Object, Value Object, or Entity the right level?
- Do optional/required fields clearly express valid states?
- Does the object name clarify meaning rather than just saying `Params`/`Data`?

### C. Validation and Mutability

- Is runtime data parsed/validated at boundaries?
- Are intrinsic invariants kept close to the value object?
- Is validation requiring I/O or use-case context placed in the right application layer?
- Can the object be mutated after validation?
- Does normalization strip raw data needed for auditing?

### D. Migration and Testing

- Have all call sites, reflection, plugins, and public consumers been audited?
- Are there baseline/characterization tests for old behavior?
- Do tests protect field mapping, invariants, and boundary cases?
- Do API/event/database serializations have compatibility or migration plans?
- Do deprecated wrappers have an owner and removal condition?

### E. Trade-Offs

- Does the new object genuinely reduce duplication or change coupling?
- Did it create a god object or overly broad shared abstraction?
- Do all consumers actually need these fields together?
- Would keeping some parameters separate be clearer?
- Is the refactoring broken into small reviewable and rollback-safe steps?

**Key takeaway:** Data Clumps signal that a group of data may lack a name, invariant, or owner. Verify that the fields share semantics and evolve together before grouping them. A Parameter Object clarifies signatures; a Value Object protects a value's rules; an Entity manages identity and lifecycle. Choose a modeling level that is just enough, migrate step by step, and protect mappings and contracts with tests. The goal is helping callers understand data accurately and reducing ripple changes—not cutting parameter counts at any cost.
