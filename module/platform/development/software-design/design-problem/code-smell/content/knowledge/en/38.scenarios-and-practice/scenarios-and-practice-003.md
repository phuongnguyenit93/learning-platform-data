# Designing Value Types for Data with Domain Validation Rules

> **Chapter:** Scenarios and Practice  
> **Focus:** Emails, course codes, percentages, currencies, and date intervals are often represented as `string`, `number`, or discrete parameters. This representation lets invalid values travel deep into the system and forces every caller to validate them in its own way. This lesson guides creating **value objects** to bundle data with the invariants and behavior belonging to that concept; distinguishing boundary validation from domain invariants; designing factories, equality, and immutability; and refactoring safely from primitives.

## Learning Objectives

After this lesson, you will be able to:

1. Recognize primitive obsession when a primitive represents a domain concept with its own rules.
2. Identify invariants and valid bounds before creating a new type.
3. Design immutable value objects with validating constructors/factories.
4. Distinguish value-based equality from entity identity.
5. Place parsing/normalization at the right boundary and prevent untrusted data from creating invalid objects.
6. Refactor callers from primitives to value objects while preserving required API, persistence, and serialization contracts.
7. Write tests for valid/invalid values, equality, boundary conditions, and business behavior.

## 1. When Primitives No Longer Express Enough Meaning

`string` only says the data is text. It does not say whether the string is an email, course code, currency code, or specially formatted token. `number` does not tell you whether it is a percentage, monetary amount, minutes, or retry count.

~~~typescript
function enrollLearner(
  learnerId: string,
  courseId: string,
  email: string
): Promise<void> {
  // ...
}
~~~

The compiler cannot prevent accidentally passing `courseId` into `learnerId`. Nor can the function assume `email` has already been validated. Each caller might trim, lowercase, or check formatting differently.

One way to distinguish types at compile time:

~~~typescript
type LearnerId = string & { readonly __brand: "LearnerId" };
type CourseId = string & { readonly __brand: "CourseId" };
~~~

Branded types help the compiler distinguish primitives produced through a valid constructor, yet type aliases perform no runtime checks. A full value object typically includes protected data, validated creation, equality, and meaningful behavior.

A **value object** is defined by its value and attributes, with no independent identity persisting over time. Two `Percentage` instances with the same valid value are considered equal.

## 2. When Should You Create a Value Object?

Not every string or number needs its own class. Create a value object when a concept has one or more of these characteristics:

- It has invariants that must hold everywhere it is used.
- It has consistent normalization, such as trimming or canonical formatting.
- It has specific comparisons, calculations, or behavior.
- It is easily confused with other primitives of the same type.
- Multiple callers repeat validation or handling for the same concept.
- Representation errors can cause significant business consequences.

| Current Primitive | Concept | Rules That Can Belong to the Value Object |
| --- | --- | --- |
| `number` | `Percentage` | Between 0 and 100, clear rounding rules. |
| `string` | `CourseCode` | Format, casing, length, allowed characters. |
| `string` | `EmailAddress` | Trimming, format, and canonicalization per policy. |
| `number` | `PositiveDuration` | Units and positive bounds. |
| `number + string` | `Money` | Amount and currency, same-currency addition. |
| `Date + Date` | `DateRange` | Start not after end, inclusive/exclusive semantics. |
| `string` | `LearnerId` | Non-empty, proper format/namespace. |

Do not create objects for every local counter or one-off value that lacks invariants and poses no confusion risk. Abstractions without rules or behavior can just add indirection.

## 3. Start with Invariants, Not with a Class

Before writing `EmailAddress`, answer:

1. What are the valid values?
2. Is any normalization allowed?
3. Are there special values like unknown or empty?
4. Is equality based on raw representation or canonical value?
5. Which operations must preserve invariants?
6. Who owns the policy, and does it vary by tenant or locale?

For example, with `Percentage`:

- Values are stored as percentage numbers, not ratios from 0 to 1.
- The valid domain is 0–100.
- Do not automatically round on creation; rounding belongs to calculation or display policies.
- Two values are equal when their numeric values match within the chosen precision.

If units or rounding are not agreed upon, creating a class only encapsulates ambiguity.

## 4. Immutable Value Objects

Immutability prevents validated invariants from being broken after the object is constructed.

~~~typescript
export class Percentage {
  private constructor(private readonly amount: number) {}

  static create(amount: number): Percentage {
    if (!Number.isFinite(amount) || amount < 0 || amount > 100) {
      throw new RangeError("Percentage must be between 0 and 100");
    }
    return new Percentage(amount);
  }

  value(): number {
    return this.amount;
  }

  equals(other: Percentage): boolean {
    return this.amount === other.amount;
  }
}
~~~

A private constructor forces callers to go through the factory. `readonly` prevents mutating the field after creation. `Number.isFinite` rejects `NaN` and infinities; checking only `< 0` or `> 100` is insufficient because `NaN` fails both comparisons.

### 4.1. Why No Public Setters?

If callers can call `setValue(150)`, the object leaves a valid state after construction. With value objects, changing a value typically creates a new instance:

~~~typescript
const current = Percentage.create(72);
const next = Percentage.create(75);
~~~

The two objects have independent lifecycles and share no mutable state.

## 5. Factories and Representing Creation Failures

There are two common options:

- Throw an exception on invalid input.
- Return a `Result`/discriminated union if validation failure is an expected outcome callers must handle explicitly.

### 5.1. Exception-Throwing Factory

~~~typescript
class CourseCode {
  private constructor(readonly value: string) {}

  static create(raw: string): CourseCode {
    const normalized = raw.trim().toUpperCase();
    if (!/^[A-Z]{2,5}-[0-9]{3,6}$/.test(normalized)) {
      throw new Error("Invalid course code");
    }
    return new CourseCode(normalized);
  }
}
~~~

The factory normalizes once and the object holds only the canonical representation. This suits codebases that already use an exception contract or map errors at boundaries.

### 5.2. Result-Returning Factory

~~~typescript
type Result<T, E> =
  | { ok: true; value: T }
  | { ok: false; error: E };

type CourseCodeError = {
  kind: "INVALID_COURSE_CODE";
  input: string;
};

class CourseCode {
  private constructor(readonly value: string) {}

  static create(raw: string): Result<CourseCode, CourseCodeError> {
    const normalized = raw.trim().toUpperCase();
    if (!/^[A-Z]{2,5}-[0-9]{3,6}$/.test(normalized)) {
      return {
        ok: false,
        error: { kind: "INVALID_COURSE_CODE", input: raw }
      };
    }
    return { ok: true, value: new CourseCode(normalized) };
  }
}
~~~

`Result` is useful when forms or use cases need to display field errors without using exceptions for normal control flow. Do not log sensitive raw inputs into telemetry merely because the error object carries them.

## 6. Boundary Validation vs. Domain Invariants

Inputs from HTTP, message queues, file imports, legacy databases, or CLIs are untrusted until parsed.

Common workflow:

1. Parse transport structure (JSON shape, field presence, primitive types).
2. Convert primitives into value objects via factories.
3. Map creation failures into appropriate responses or validation results.
4. Pass validated value objects into domain operations.

~~~typescript
type EnrollRequestDto = {
  courseCode: string;
};

async function handleEnroll(dto: EnrollRequestDto) {
  const result = CourseCode.create(dto.courseCode);
  if (!result.ok) {
    return {
      status: 400,
      body: { code: "INVALID_COURSE_CODE" }
    };
  }
  return enrollmentService.enroll(result.value);
}
~~~

Do not validate only at the controller while letting the domain accept arbitrary strings. Internal callers, jobs, and tests can bypass controllers. Domain APIs should require valid types or construct values via factories.

### 6.1. Not All Validation Belongs to Value Objects

- **Value invariant:** `Percentage` does not exceed 100.
- **Entity/business invariant:** a learner can enroll only when the course is open and has capacity.
- **Contextual rule:** whether an email is permitted for this tenant.
- **Transport validation:** whether a JSON field has type `string`.

An `EmailAddress` may be syntactically valid yet disallowed for a tenant or unverified for ownership. Do not cram every business rule into value objects.

## 7. Value-Based Equality

Value objects need no identity. Equality should be based on the attributes that constitute the value's meaning.

~~~typescript
class DateRange {
  private constructor(
    private readonly startMs: number,
    private readonly endExclusiveMs: number
  ) {}

  static create(start: Date, endExclusive: Date): DateRange {
    const startMs = start.getTime();
    const endMs = endExclusive.getTime();
    if (
      !Number.isFinite(startMs) ||
      !Number.isFinite(endMs) ||
      startMs >= endMs
    ) {
      throw new RangeError("Invalid date range");
    }
    return new DateRange(startMs, endMs);
  }

  contains(value: Date): boolean {
    const time = value.getTime();
    return time >= this.startMs && time < this.endExclusiveMs;
  }

  equals(other: DateRange): boolean {
    return this.startMs === other.startMs &&
      this.endExclusiveMs === other.endExclusiveMs;
  }
}
~~~

The example uses a half-open interval `[start, endExclusive)`, which is convenient for adjacent non-overlapping ranges. This is a domain choice; other systems may require inclusive ends or date-only semantics. Storing primitive timestamps avoids exposing mutable `Date` references.

## 8. Multi-Attribute Value Objects: `Money`

Never represent money as a bare number without currency. `100` could be 100 VND or 100 USD; adding two numbers while ignoring currency yields wrong results.

~~~typescript
type CurrencyCode = "VND" | "USD" | "EUR";

class Money {
  private constructor(
    readonly minorUnits: bigint,
    readonly currency: CurrencyCode
  ) {}

  static create(minorUnits: bigint, currency: CurrencyCode): Money {
    return new Money(minorUnits, currency);
  }

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new Error("Cannot add different currencies");
    }
    return Money.create(
      this.minorUnits + other.minorUnits,
      this.currency
    );
  }

  equals(other: Money): boolean {
    return this.minorUnits === other.minorUnits &&
      this.currency === other.currency;
  }
}
~~~

The example uses minor units to avoid floating-point rounding in monetary math. Representation depends on currency exponents and the domain; VND typically does not use the same decimal places as USD. If exchange rates are needed, that is a separate domain operation with an explicit rate source, timestamp, and rounding policy.

Do not assume every currency has two decimal places. Define currency metadata according to standards and policies supported by the system.

## 9. Value Objects for Intervals and Units

Primitive numbers often lack units. Duration `30` might mean seconds, minutes, or days.

~~~typescript
class DurationMinutes {
  private constructor(readonly value: number) {}

  static create(value: number): DurationMinutes {
    if (!Number.isInteger(value) || value < 0) {
      throw new RangeError("Duration must be a non-negative integer");
    }
    return new DurationMinutes(value);
  }

  toSeconds(): number {
    return this.value * 60;
  }
}
~~~

The type name surfaces the unit directly in the API. When a system uses multiple units, avoid implicit conversions and provide explicit conversion operations.

## 10. How Do Value Objects Differ from Entities?

| Criterion | Value Object | Entity |
| --- | --- | --- |
| Identity | No separate identity. | Has stable identity. |
| Equality | Compares values/attributes. | Usually compares identity. |
| Mutation | Replaced by a new instance. | Has a lifecycle and mutable state. |
| Examples | `Money`, `Percentage`, `DateRange`, `EmailAddress`. | `Learner`, `Course`, `Enrollment`. |
| Role | Represents a value with invariants. | Has identity and behavior over time. |

`CourseCode` can be a value object, whereas `Course` is an entity. A course can change its title while remaining the same course; two identical `CourseCode` instances represent the same code value without being separate entities.

## 11. Primitive Obsession and Safe Refactoring

Suppose several functions accept `startDate` and `endDate` as `Date`; some callers swap the order, some allow empty ranges, and others do not.

Do not change every signature at once when there are many consumers.

### 11.1. Step-by-Step Refactoring

1. Record existing formats, timezones, and inclusive/exclusive semantics.
2. Add characterization tests for callers and boundary cases.
3. Create a `DateRange` factory with the agreed invariants.
4. Migrate one use case/caller to the value object.
5. Keep an adapter converting old primitives to the new value object during compatibility transition.
6. Find remaining callers passing primitives and migrate them in groups.
7. Remove old APIs once no consumers remain and contract migration is complete.

### 11.2. Do Not Unintentionally Change Semantics

If legacy code treated end dates as inclusive and the new value object uses end-exclusive, result counts will shift. Refactoring must preserve behavior first, or have business changes approved separately.

## 12. Serialization and Persistence Boundaries

Value objects are usually serialized to primitives or DTOs. Do not serialize implementation details like prototype/class names unless required by a contract.

~~~typescript
type MoneyDto = {
  minorUnits: string;
  currency: CurrencyCode;
};

function toDto(money: Money): MoneyDto {
  return {
    minorUnits: money.minorUnits.toString(),
    currency: money.currency
  };
}

function fromDto(dto: MoneyDto): Money {
  if (!/^-?\d+$/.test(dto.minorUnits)) {
    throw new Error("Invalid minorUnits");
  }
  return Money.create(BigInt(dto.minorUnits), dto.currency);
}
~~~

`BigInt` does not serialize directly with `JSON.stringify`; use strings or representations specified by the API contract. When reading from a database, reconstruct value objects through factories to verify invariants, especially since legacy data may be invalid.

### 12.1. Do Not Trust Data Just Because It Came from the Database

Legacy schemas, manual SQL, migration bugs, or data imports can produce bad values. Persistence adapters should handle parse failures with context, log safely, and decide on quarantine/repair per policy; never silently coerce values to defaults.

## 13. Testing Value Objects

Tests should verify invariants and semantics, not just that the constructor runs.

~~~typescript
describe("Percentage", () => {
  it.each([0, 25, 72.5, 100])("accepts %s", value => {
    expect(Percentage.create(value).value()).toBe(value);
  });

  it.each([-1, 100.01, NaN, Infinity, -Infinity])(
    "rejects %s",
    value => {
      expect(() => Percentage.create(value)).toThrow(RangeError);
    }
  );

  it("compares by value", () => {
    const first = Percentage.create(75);
    const second = Percentage.create(75);
    expect(first).not.toBe(second);
    expect(first.equals(second)).toBe(true);
  });
});
~~~

### 13.1. Boundary and Normalization Tests

For `CourseCode`, test that lowercase/whitespace inputs are canonicalized per policy, malformed formats are rejected, and serialization round-trips preserve the same value.

### 13.2. Operation Tests

For `Money`, test same-currency addition, rejecting mixed currencies, negative values if disallowed by policy, overflow/range limits if representation is bounded, and rounding/exchange policies in their respective domain services.

### 13.3. Property-Based Tests When Helpful

For ranges/percentages, property-based tests can generate many inputs to verify invariants such as `0 <= value <= 100`, or that a range contains `start` and excludes `endExclusive`. Use them when input spaces are large or edge cases are easy to miss; they are not mandatory for every small type.

## 14. Mistakes When Designing Value Objects

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating a class merely wrapping a string with no rules. | Adds indirection without safety. | Create only when semantics/invariants exist. |
| Public constructors/setters. | Callers create or mutate objects into invalid states. | Private constructors, factories, immutable state. |
| Validating only in the UI. | Jobs or other APIs can bypass validation. | Parse at boundaries and enforce safe domain types. |
| Putting business context inside value objects. | Value object depends on services/repositories. | Keep intrinsic invariants inside; place contextual policies in domain services/entities. |
| Object-reference equality. | Two equal values are treated as different. | Implement equality by semantic fields. |
| Using floats for money without a policy. | Incorrect rounding. | Use minor units/decimal types and currency rules. |
| Omitting units from numbers. | Confusing minutes, seconds, and percentages. | Clear type names and explicit conversions. |
| Deserializing straight into classes. | Bypasses constructor invariants. | Parse DTOs and call factories. |
| Arbitrary canonicalization. | Changes identity or semantics. | Normalize only per domain policy. |
| Changing end-inclusive to end-exclusive during refactor. | Shifts boundary behavior. | Characterization tests and migration decisions. |

## 15. Practice Scenarios

### A — Course Code

Multiple callers independently uppercase and regex-check course codes. Create `CourseCode` if format is a shared invariant; the factory normalizes and domain operations accept this type.

### B — Email Address

One form trims emails while a background job does not. Define the canonicalization policy first. Do not automatically lowercase the local-part unless the system's domain/email policy specifies it.

### C — Percentage

A dashboard receives `130` because a consumer miscalculated. `Percentage` can block out-of-range values at the construction boundary; rounding and legacy data must still be decided clearly.

### D — Money

Two services add amounts, yet one uses USD and the other uses VND. A `Money` value object binds currency to amount and rejects incompatible additions.

### E — Date Range

One report uses end-exclusive while an export uses end-inclusive. Do not force one type before aligning semantics; either create two explicit operations or convert at the boundary.

### F — Duration

An API receives `timeout = 30` without specifying seconds or milliseconds. Create an explicit type/unit and have adapters convert to primitives required by SDKs.

### G — Learner ID and Course ID

Both IDs are strings, making swaps easy. Branded/value types let the compiler catch mismatches; factories verify format at boundaries.

### H — Empty String

An empty `CourseCode` is used to represent "unassigned". Check whether that is a valid domain state; you may need `Option<CourseCode>` instead of an invalid value.

### I — Locale

Some email/name formatting depends on locale or tenant. Do not embed context-dependent policies inside global value objects; pass policies/context into domain services.

### J — Currency Precision

A team assumes every currency has two decimal places. Define currency metadata and rounding policies per supported currency; do not default to floats.

### K — Legacy Database

The database holds `percentage = 105` from legacy records. Factory hydration fails. You need quarantine, repair, migration, and telemetry; do not silently clamp to 100 without a domain decision.

### L — API Backward Compatibility

Legacy SDKs send string course codes. Adapters parse into `CourseCode`; responses can continue returning strings to preserve the contract during migration.

### M — Equality

Two `Money` instances share the same minor units and currency but are different references. Value equality returns `true`; object identity is irrelevant.

### N — Mutable `Date`

A caller mutates a `Date` after creating a `DateRange`, breaking invariants. Store primitive timestamps or defensive copies and do not expose mutable references.

### O — Identifier Normalization

Trimming/lowercasing identifiers can merge two distinct IDs into one. Only canonicalize when the domain contract confirms such normalization is safe.

### P — Value Object Without Behavior

A team creates a `LearnerName` class wrapping a string with no invariants, operations, or needed type safety. Consider keeping a primitive until real semantics emerge.

### Q — Contextual Domain Rule

An email has valid format yet is banned for a specific tenant. Format belongs to `EmailAddress`; tenant permission belongs to a domain policy/service.

### R — Migrating Caller by Caller

An API has 12 callers. Move one group to the value object and provide an adapter for the legacy group; track usage before deleting the primitive API.

## 16. Self-Check Exercises

### Exercise 1 — Primitive or Value Object?

A `retryCount` is just a local counter incremented in a loop. **Hint:** Without shared invariants or domain semantics, a primitive is likely sufficient.

### Exercise 2 — Same-Type IDs

A function accepts `learnerId` and `courseId`, both strings. **Hint:** Branded/value types prevent accidental swaps; runtime factories still validate inputs.

### Exercise 3 — Percentage

An API accepts `NaN` because it only checks `< 0` and `> 100`. **Hint:** Check `Number.isFinite` along with the valid range.

### Exercise 4 — Equality

Two `Money` instances have the same amount and currency, yet `===` returns `false`. **Hint:** Identity differs from equality; implement `equals` over semantic fields.

### Exercise 5 — Money Addition

Adding 100 USD and 100 VND. **Hint:** Reject unless an explicit conversion operation with rate, timestamp, and policy is provided.

### Exercise 6 — DateRange

Legacy system end date is inclusive; the new type is end-exclusive. **Hint:** That is a behavior change; write characterization tests and establish a migration contract before changing.

### Exercise 7 — Email Normalization

A team wants to lowercase entire emails. **Hint:** Do not assume local-part normalization; confirm policy and canonical identity rules.

### Exercise 8 — Empty Value

An empty string means no `CourseCode` is assigned. **Hint:** Use optional/`Option` or an explicit state instead of an invalid `CourseCode`.

### Exercise 9 — Database Hydration

A legacy row contains `percentage = 140`. **Hint:** Parse failure needs quarantine/repair or policy migration; do not silently clamp.

### Exercise 10 — Controller-Only Validation

A background job calls the domain service directly, bypassing controller validation. **Hint:** Domain APIs must require valid value types or construct via factories at job boundaries.

### Exercise 11 — Mutable `Date`

Callers mutate a `Date` object after passing it into `DateRange`. **Hint:** Make defensive copies and never expose mutable references.

### Exercise 12 — Class Wrapping a Primitive

`UserLabel` holds only a string with no rules or behavior. **Hint:** It may not need a value object; assess real type safety and semantics.

### Exercise 13 — Currency Precision

The system multiplies `amount * 100` for every currency. **Hint:** Currency exponents differ; use explicit metadata and monetary policies.

### Exercise 14 — `Result` vs. Exception

A form needs to display course-code errors per field. **Hint:** A `Result`/discriminated union clarifies expected validation branches; map to field errors at the boundary.

### Exercise 15 — Contextual Email Rule

An email is validly formatted yet disallowed by a tenant. **Hint:** That is not an intrinsic invariant of `EmailAddress`; enforce it in a domain policy.

### Exercise 16 — Serialization

`JSON.stringify` is called directly on an object containing `bigint`. **Hint:** `BigInt` does not serialize directly; use strings/DTOs per contract and re-parse through factories.

### Exercise 17 — Branded Types

A developer casts `raw as CourseId` without calling a factory. **Hint:** Compile-time brands offer no runtime protection when bypassed; restrict constructors/casts and enforce parsing boundaries.

### Exercise 18 — Multi-Caller Migration

12 consumers call a primitive API. **Hint:** Migrate in batches, keep a compatibility adapter, monitor usage, and delete the old API once verified unused.

## 17. Value Object Review Template

~~~text
Domain concept:
Primitive representation today:
Invariant / valid range:
Normalization policy:
Unit / currency / timezone:
Equality semantics:
Operations owned by the value:
Contextual rules kept outside:
Construction boundary:
Invalid-input representation:
Serialization / persistence mapping:
Existing callers:
Compatibility / migration plan:
Tests for valid, invalid and boundary values:
~~~

### 17.1. Pre-Approval Checklist

- [ ] Is this a domain concept with real invariants or semantics?
- [ ] Are validity rules and units clearly defined?
- [ ] Do constructors/factories prevent creating invalid states?
- [ ] Is state immutable and free of exposed mutable references?
- [ ] Is equality based on semantic fields?
- [ ] Are contextual business rules placed in the right layer?
- [ ] Do parsing, serialization, and persistence all go through validated boundaries?
- [ ] Does error mapping preserve caller contracts?
- [ ] Do tests cover valid, invalid, boundary, equality, and operations?
- [ ] Does migration avoid inadvertently altering format, rounding, or timezone semantics?

## 18. Key Takeaways

- **Value objects bind data to meaning and invariants.** They save callers from remembering the same validation rules in many places.
- **Do not create classes for every primitive.** Create them only when there are valuable domain semantics, type safety, normalization, or behavior.
- **Factories are the gates to valid values.** Public constructors or setters can allow invalid states.
- **Immutability protects invariants after creation.** Watch out for mutable objects like `Date` and collections.
- **Value objects compare by value; entities compare by identity.** Two value objects with the same semantic fields can be equal even as separate instances.
- **Validation belongs at the right layer.** Parse transport at boundaries, keep intrinsic invariants in value objects, and put contextual policies in domain services/entities.
- **Units and currency are part of semantics.** Never add amounts in different currencies or mix minutes and seconds without explicit conversions.
- **Serialization must not bypass factories.** Data from APIs or databases can still be malformed or stale.
- **Refactor incrementally and preserve contracts.** Adapters let consumers migrate gradually; tests protect rounding, timezones, normalization, and error behavior.

Before replacing a string or number with a value object, ask: **"Which invariants must always hold for this concept?", "Who owns the rules and equality?", "Which boundaries accept input, and how will legacy callers migrate?"**. A well-designed value object makes valid states easy to represent and invalid states hard to construct, while keeping semantics consistent across the module.
