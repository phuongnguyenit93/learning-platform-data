# Preserving Compatibility at API, Storage, and Data-Conversion Boundaries

A development team finds a function accepting `amount: number` and `customerId: string` in many places. The number carries no currency unit, and the string does not say what kind of identifier it is; developers can accidentally add USD to VND or pass an invoice ID where a customer ID is expected. This may be **Primitive Obsession**: using primitives to represent domain concepts that have their own meaning, rules, or invariants.

The commonly considered fix is replacing `number` with `Money` and `string` with `CustomerId`. Yet the application also communicates with **JSON APIs, databases, message queues, and historical data**. Changing internal types and accidentally changing the JSON from `amount_vnd: 250000` to `amount: { value: 250000 }` can break legacy clients. Automatically altering storage columns can prevent old records and previously deployed application instances from reading data.

This lesson belongs to the **Primitive Obsession** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module focuses on recognizing code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery**, and related signals, verifying them with **context, tests, and metrics**, and then selecting suitable refactorings. This lesson focuses on **increasing internal type safety while preserving contracts at integration boundaries**, especially APIs, storage, and data conversion.

After this lesson, you will be able to:

1. Distinguish **domain types**, **API DTOs**, and **persistence rows**.
2. Design adapters that map from primitives to **value objects** and back.
3. Identify changes that preserve compatibility versus changes requiring **versioning/migration**.
4. Carefully handle **currency units, precision, null/missing fields, timestamps, enums, and legacy data**.
5. Write **contract tests**, round-trip conversion tests, and phased schema-change plans.

## 1. How Does Primitive Obsession at System Boundaries Differ from Inside the Domain?

Primitives such as `string`, `number`, and `boolean` are well-suited for transmitting data between systems that do not share a programming language. JSON has only a handful of basic data forms; SQL and queueing systems also have their own serialization conventions. The problem arises when **internal business logic** has to keep remembering the meaning of those values on its own.

For example, all three variables have type `string`, yet carry different meanings:

~~~typescript
type RawInvoice = {
  invoice_id: string;
  customer_id: string;
  due_at: string;
};
~~~

If `invoice_id` is passed by mistake into a customer lookup function, TypeScript sees only two strings and may report no error. Domain-meaningful `InvoiceId` and `CustomerId` reduce the chance of mix-ups. Similarly, `MoneyVnd` can enforce that an amount is a **safe integer** in VND units.

However, an HTTP client may still need to send:

~~~json
{
  "customer_id": "cus-42",
  "amount_vnd": 250000
}
~~~

Domain types do not have to be exposed as:

~~~json
{
  "customerId": { "value": "cus-42" },
  "amount": { "value": 250000 }
}
~~~

These two payloads have **different contracts** in both field names and data shapes. Changing the internal model without changing the API version requires mapping logic to keep the committed payload shape intact.

### 1.1. Three Representation Layers for the Same Concept

| Representation layer | Monetary example | Responsibility |
| --- | --- | --- |
| **API DTO** | `amount_vnd: 250000` in JSON V1 | Respects client field names, data types, error conventions, and version |
| **Domain model** | `MoneyVnd` holding valid integer VND | Preserves monetary meaning and invariants in business processing |
| **Persistence row** | `amount_vnd` column of the invoices table | Respects schema, column types, stored data, and running app versions |

Each layer has **different reasons to change**. Increasing expressiveness in the domain model usually does not require changing HTTP payloads or column names. Conversely, upgrading APIs or databases requires compatibility plans for existing consumers and data.

### 1.2. Conversion Boundaries Must Be Explicit

~~~mermaid
flowchart LR
  C["Client V1: primitive JSON"] --> A["API adapter: parse + validate"]
  A --> D["Domain: CustomerId / MoneyVnd / Invoice"]
  D --> S["Persistence mapper"]
  S --> DB["Database: existing rows/schema"]
  DB --> S
  D --> O["API serializer V1"]
  O --> C
~~~

The arrows mark where data changes representation. At these boundaries, validate **input values, units, precision, versions, errors, and missing-field conventions**. Never let the domain model depend directly on JSON names like `customer_id` or SQL details just to skip a mapping step.

## 2. Running Example: An Invoice with Live V1 API and Database

Suppose the system already runs a V1 invoice-creation API. Illustrative contract requirements:

- `POST /v1/invoices` accepts `customer_id` as a non-empty string and `amount_vnd` as a **non-negative VND integer** within JavaScript's safe integer range.
- The API returns invoice ID, customer ID, VND amount, and status `draft` or `issued`, using `snake_case` field names.
- The database stores columns `invoice_id`, `customer_id`, `amount_vnd`, and `status`.
- The current system already enforces the corresponding validation rules. If a real product does not yet enforce a rule, **adding validation can also be a behavior change** needing its own plan.

Example request and response currently used by clients:

~~~http
POST /v1/invoices
Content-Type: application/json

{"customer_id":"cus-42","amount_vnd":250000}
~~~

~~~json
{
  "invoice_id": "inv-17",
  "customer_id": "cus-42",
  "amount_vnd": 250000,
  "status": "issued"
}
~~~

A corresponding persisted row:

| invoice_id | customer_id | amount_vnd | status |
| --- | --- | ---: | --- |
| `inv-17` | `cus-42` | 250000 | `issued` |

Goal: introduce **`MoneyVnd`** and **`CustomerId`** in the domain while **keeping the V1 request/response and storage columns unchanged**. This is a narrow-scoped refactoring, easier to verify than simultaneously altering the REST contract, SQL table, and model.

## 3. Defining Value Objects with Clear Invariants

A value object should express **meaning**, carry validity rules, and disallow arbitrary mutation after construction. The name `MoneyVnd` expresses its unit, unlike a `NumberWrapper` that merely wraps a number with no added rules.

~~~typescript
class CustomerId {
  private constructor(readonly value: string) {}

  static parse(raw: unknown): CustomerId {
    if (typeof raw !== "string" || raw.length === 0) {
      throw new Error("Invalid customer id");
    }
    return new CustomerId(raw);
  }
}

class InvoiceId {
  private constructor(readonly value: string) {}

  static parse(raw: unknown): InvoiceId {
    if (typeof raw !== "string" || raw.length === 0) {
      throw new Error("Invalid invoice id");
    }
    return new InvoiceId(raw);
  }
}

class MoneyVnd {
  private constructor(readonly value: number) {}

  static parse(raw: unknown): MoneyVnd {
    if (
      typeof raw !== "number" ||
      !Number.isSafeInteger(raw) ||
      raw < 0
    ) {
      throw new Error("Invalid amount in VND");
    }
    return new MoneyVnd(raw);
  }
}

type InvoiceStatus = "draft" | "issued";

type Invoice = Readonly<{
  id: InvoiceId;
  customerId: CustomerId;
  amount: MoneyVnd;
  status: InvoiceStatus;
}>;

function parseInvoiceStatus(raw: unknown): InvoiceStatus {
  if (raw === "draft" || raw === "issued") {
    return raw;
  }
  throw new Error("Unknown invoice status");
}
~~~

**Boundary explanation:** `parse()` accepts `unknown` to require **runtime** validation rather than trusting a TypeScript cast. A `private constructor` reduces ways to construct invalid objects in normal TypeScript code. When values cross JSON, databases, or another language, the parser must still be invoked upon entering the domain; type annotations do not inspect runtime data.

Several assumptions must be confirmed before production use:

- In this example, **invoice amounts are non-negative**, yet refunds or credit adjustments may need different types and rules. Never force this example's invariant onto all money flows.
- VND in the illustrative contract uses **integer VND**. Do not multiply by 100 merely because other currencies commonly use two decimal places.
- For numbers above `Number.MAX_SAFE_INTEGER`, JavaScript `number` does not guarantee exact integer precision. Use decimal strings, `bigint` internally, and an appropriate transport schema; **JSON has no bigint type**.
- IDs may have formats stricter than non-empty strings. Tighten ID formats only after verifying **historical data and client contracts**, or the new parser may reject previously accepted IDs.

### 3.1. Why Not Just Use Type Aliases?

~~~typescript
type CustomerIdText = string;
type InvoiceIdText = string;

function findCustomer(id: CustomerIdText): void {
  // ...
}

const invoiceId: InvoiceIdText = "inv-17";
findCustomer(invoiceId); // Still accepted by TypeScript.
~~~

An alias over `string` only changes how the type name reads; it creates neither a validation boundary nor nominal distinction. A value object, controlled branded/opaque type, or suitable domain structure prevents confusing concepts. Pick the technique based on **invariants, safe construction, and internal API refactoring cost**—do not blindly replace every `string` with a class.

## 4. Mapping API V1 to the Domain Without Changing the Contract

API DTOs must mirror the **exact protocol used by clients**, including `snake_case` and JSON primitives. The domain does not need to know those field names.

~~~typescript
type CreateInvoiceRequestV1 = {
  customer_id: string;
  amount_vnd: number;
};

type InvoiceResponseV1 = {
  invoice_id: string;
  customer_id: string;
  amount_vnd: number;
  status: "draft" | "issued";
};

function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

type CreateInvoiceCommand = {
  customerId: CustomerId;
  amount: MoneyVnd;
};

function parseCreateInvoiceV1(
  body: unknown
): CreateInvoiceCommand {
  if (!isRecord(body)) {
    throw new Error("Invalid request body");
  }

  return {
    customerId: CustomerId.parse(body.customer_id),
    amount: MoneyVnd.parse(body.amount_vnd)
  };
}

function toInvoiceResponseV1(invoice: Invoice): InvoiceResponseV1 {
  return {
    invoice_id: invoice.id.value,
    customer_id: invoice.customerId.value,
    amount_vnd: invoice.amount.value,
    status: invoice.status
  };
}
~~~

`parseCreateInvoiceV1` is the **adapter at the API boundary**. It converts untrusted values into validated domain types. `toInvoiceResponseV1` performs the reverse, returning the **exact V1 shape** rather than returning the `Invoice` object directly.

Note that `CreateInvoiceRequestV1` documents the TypeScript contract for callers and docs; **actual HTTP input remains `unknown`** before validation. Writing `const body = req.body as CreateInvoiceRequestV1` provides zero runtime validation.

### 4.1. HTTP Handler Keeps Clear Responsibilities

Integration flow sketch:

~~~typescript
// Architectural illustration; req, res, and service are supplied by the framework.
const command = parseCreateInvoiceV1(req.body);
const invoice: Invoice = await service.createInvoice(command);
res.status(201).json(toInvoiceResponseV1(invoice));
~~~

In production code, input parsing failures must map to **HTTP status codes, response bodies, and error codes per the V1 contract**; do not blindly turn every domain `Error` into HTTP 400. Storage, dependency, and programming errors may require different responses. Changing parsers is no excuse to alter client error formats without intentional versioning.

### 4.2. What Does Compatibility Mean?

| API aspect | Must preserve if V1 is committed | Examples that easily break clients |
| --- | --- | --- |
| **Route / method** | `POST /v1/invoices` | Switching to a different route without keeping the old endpoint |
| **Field names** | `customer_id`, `amount_vnd` | Renaming to `customerId`, `amount` |
| **JSON types** | `amount_vnd` is a safe number per V1 | Changing number to string/object |
| **Units** | `amount_vnd` is integer VND | Silently interpreting the number as cents or multiplying by 100 |
| **Optional/default fields** | Preserve agreed handling of missing fields, `null`, and defaults | New parser turns a missing field into an empty string |
| **Statuses / error codes** | Committed enum values, HTTP statuses, and error schema | Changing `issued` to `sent`, or changing 422 errors to 500 |
| **Filters / pagination** | Sort order, pagination keys, and query parameter types if present | Changing default sorting so clients miss records |

Clients "still being able to parse JSON" **is not enough**: they also depend on the semantics of money, time, enums, ordering, and error states. A domain refactoring should include **contract tests for observable interfaces**.

## 5. Mapping Persistence Rows Without Immediate Schema Changes

A persistence row is a different contract from an API DTO. Database tables can live for years, accessed simultaneously by migrations, legacy jobs, reports, and multiple application versions. Domain value objects do not require storing entire objects as JSON.

~~~typescript
type InvoiceRow = {
  invoice_id: string;
  customer_id: string;
  amount_vnd: number;
  status: string;
};

function fromInvoiceRow(row: InvoiceRow): Invoice {
  return {
    id: InvoiceId.parse(row.invoice_id),
    customerId: CustomerId.parse(row.customer_id),
    amount: MoneyVnd.parse(row.amount_vnd),
    status: parseInvoiceStatus(row.status)
  };
}

function toInvoiceRow(invoice: Invoice): InvoiceRow {
  return {
    invoice_id: invoice.id.value,
    customer_id: invoice.customerId.value,
    amount_vnd: invoice.amount.value,
    status: invoice.status
  };
}
~~~

`fromInvoiceRow` shields the domain from invalid records; `toInvoiceRow` preserves existing storage layout. Both functions belong in the **persistence adapter/repository mapper layer**, not inside domain entities unless you want entities knowing SQL column names.

Example of a live SQL table:

~~~sql
CREATE TABLE invoices (
  invoice_id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL,
  amount_vnd BIGINT NOT NULL,
  status TEXT NOT NULL
);
~~~

This is an illustrative schema, **not a command to run** on a real project. Depending on the driver, a `BIGINT` column may return `string` or `bigint` instead of `number`; `InvoiceRow` above represents the shape **after the driver adapter performs validated conversion**. Never call `Number(raw)` recklessly on large values, as precision can be lost. If the database holds numbers exceeding `Number.MAX_SAFE_INTEGER`, intentionally update the representation and contract.

### 5.1. Conversion Rules When Reading Legacy Data

Treat stored data as a **source to verify**, not automatically clean merely because it lives in the database. Records written by older versions, manual scripts, or external imports may exist.

When `fromInvoiceRow` encounters a status other than `draft`/`issued` or a negative amount, never silently coerce it to `0` or `draft`. Appropriate options depend on the contract:

1. **Identify source and frequency:** how many records exist, which flow wrote them, and were they valid under legacy policy?
2. **Classify records:** valid legacy values, corrupted data, or driver conversion bugs?
3. **Establish a clear strategy:** migrate valid data, add a dedicated legacy compatibility mapper, quarantine corrupt records, or return observable errors.
4. **Add test fixtures** for meaningful historical records before tightening parser conditions.

A stricter new value object can **expose legacy data flaws**; that is valuable information, yet rollouts must not cause unexpected widespread outages. Never relax domain invariants to let dirty data pass just to "make errors stop."

## 6. Data Conversion: Subtle Differences That Cause Bugs

When extracting primitives into value objects, mistakes often stem from **representation conversions**, not class names.

### 6.1. Currencies and Precision

~~~typescript
// Two values with the same number type yet DIFFERENT meanings:
const priceVnd = 250_000;     // 250,000 VND
const priceUsd = 12.5;        // 12.5 USD (illustrative)
~~~

You cannot add them directly or assume `priceUsd * 100` is a universal rule for all currencies. In systems using **minor units**, decimal digits depend on the currency and contract; many currencies do not have two fractional digits. For VND in this example, `250000` is already **250,000 whole VND**.

**Items to verify:** currency, minor unit, rounding rules, bounds, whether negatives are allowed, tax and discount handling, and which unit legacy data encodes. When serializing large integers, a new API may need **decimal strings** to avoid precision loss in JavaScript clients; that is a contract change requiring versioning and consumer tests.

### 6.2. Time, Timezones, and String Formats

`due_at: "2027-02-28T10:00:00.000Z"` describes a **UTC instant**. `due_date: "2027-02-28"` may describe a **calendar date**, not a timestamp. Converting both into `Date` and emitting `toISOString()` automatically can break timezone or due-date expectations.

~~~typescript
type ApiPaymentDue = {
  // Illustrative contract: UTC timestamp as string.
  due_at: string;
};

// Convert only after confirming schema and timezone rules.
function parseUtcTimestamp(raw: unknown): Date {
  if (typeof raw !== "string") {
    throw new Error("Expected UTC timestamp");
  }
  const timestamp = new Date(raw);
  if (!Number.isFinite(timestamp.getTime())) {
    throw new Error("Invalid timestamp");
  }
  return timestamp;
}
~~~

This function illustrates only **checking parseability**; it **does not guarantee** the input string matches the exact UTC pattern required by the contract. To enforce a specific ISO format, also check syntax, offset, edge values, and canonicalization rules per contract. When V1 string representation must be preserved, serializers must stick to the committed format rather than switching `Z` to another offset just because it represents the same instant.

### 6.3. `null`, Missing Fields, and Default Values

In JSON, these payloads can carry **different meanings**:

~~~json
{}
~~~

~~~json
{ "discount_code": null }
~~~

~~~json
{ "discount_code": "" }
~~~

A contract may interpret "missing field" as keep/use default, `null` as intentionally clear, and empty string as an invalid code. Never merge them with `value || defaultValue`, which also collapses `0`, `false`, and `""`. Distinguish explicitly:

~~~typescript
function hasOwnField(
  obj: Record<string, unknown>,
  key: string
): boolean {
  return Object.prototype.hasOwnProperty.call(obj, key);
}

const body: Record<string, unknown> = { discount_code: null };
const supplied = hasOwnField(body, "discount_code"); // true
const explicitlyCleared = supplied && body.discount_code === null;
~~~

In PATCH APIs, the difference between missing and `null` is especially critical. Do not turn `null` into `undefined` in a mapper merely because a new domain type uses optional fields; define update behavior explicitly.

### 6.4. Enums and Unrecognized Statuses

If an older version stored `"paid"` while the new domain only has `"draft" | "issued"`, the parser cannot guess `"issued"` without business confirmation. An unknown status value may come from a newer version, corrupted data, or legacy policy. Pick a **contractual** strategy: support a vetted legacy mapping, use an `UNKNOWN` state if the domain permits it, or return an error and monitor. Each choice has different business consequences.

### 6.5. Encoding, Casing, and Identifier Normalization

One system may treat `cus-42` as distinct from `CUS-42`; another may not. Never arbitrarily apply `trim()`, `toLowerCase()`, or Unicode normalization inside an ID mapper without understanding matching contracts. A "cleanup" step can collapse two distinct identifiers into one, impacting lookups and authorization.

## 7. When Must Storage Schemas Change? The Expand–Migrate–Contract Process

Adding internal value objects **does not require** changing the database. Sometimes, however, a system wants to expand from `amount_vnd` to `currency` + `amount_minor` to support multiple currencies. That is a **data and storage contract change** requiring phased rollout.

~~~mermaid
flowchart TD
  A["Current: amount_vnd"] --> B["Expand: add nullable new columns"]
  B --> C["Compatible app release: read old/new with clear rules"]
  C --> D["Backfill historical data + reconcile"]
  D --> E["Switch writers/readers once consumers are ready"]
  E --> F["Contract: drop old column once no dependencies remain"]
~~~

### 7.1. Expand — Add Storage Capacity Without Deleting Old Data

**Illustrative** SQL statements:

~~~sql
ALTER TABLE invoices
  ADD COLUMN currency VARCHAR(3) NULL;

ALTER TABLE invoices
  ADD COLUMN amount_minor BIGINT NULL;
~~~

During the compatibility phase, keep `amount_vnd` so old app instances can read it. Check default policies, constraints, triggers, and how rolling deployments work in your real stack. Never add `NOT NULL` to new columns before historical data is backfilled.

### 7.2. Migrate — Backfill Data Using Verified Rules

For legacy records holding integer VND:

| Old column | New column | Meaning |
| --- | --- | --- |
| `amount_vnd = 250000` | `currency = "VND"` | Attach explicit currency |
| `amount_vnd = 250000` | `amount_minor = 250000` | In this VND example, integer value stays intact under the new minor-unit convention |

Never multiply by 100 without a minor-unit definition. If `amount_vnd` could previously hold non-VND data, identify sources and classify records before backfilling; do not assume all rows share one unit.

Backfills should be **safely idempotent/rerunnable**, batched for production load, track progress, reconcile row counts, and flag discrepancies. Establish a clear workflow for malformed rows or unknown units instead of filling in guesses.

### 7.3. Switching Readers and Writers Without Version Drift

When running old and new app versions side by side, build a compatibility matrix:

| Component | Reads old column? | Reads new columns? | Writes which? |
| --- | --- | --- | --- |
| V1 app (not yet upgraded) | Yes | Usually no | Old column |
| Intermediate app | Yes | Yes, with defined fallback | May need to write both during transition |
| New app post-migration | When needed | Yes | New columns once all consumers are ready |

**Dual write** is safe only if both representations stay consistent—ideally within the **same transaction** in one database; across two systems, design retries, idempotency, and reconciliation. For **dual read**, define precedence rules and alert when the two columns disagree. Never treat `0` in the new column as missing: `0` can be a valid monetary amount, distinct from an unpopulated column.

While V1 instances still write only `amount_vnd`, newer instances must avoid reading stale, out-of-sync `amount_minor` values. Use database triggers/sync mechanisms, upgrade all writers first, or adopt another suitable transition strategy. No single SQL statement fits every deployment topology.

### 7.4. Contract — Drop Old Columns Only After All Dependencies Are Gone

Drop `amount_vnd` only after confirming:

- No services, batch jobs, reports, exports, or running deployments still read or write the old column.
- Backfill, reconciliation, and data verification meet acceptance criteria.
- Rollback plans no longer require old readers, or an appropriate rollback path exists.
- Monitoring reports zero errors from records missing `currency`/`amount_minor`.

This is the **expand–migrate–contract** principle: build a transition bridge so old and new work concurrently as long as needed. It does not strictly require three releases, yet safety gates between phases must be verified.

## 8. If You Need API V2, Version the Contract Instead of Silently Changing V1

If clients need multi-currency details like:

~~~json
{
  "invoice_id": "inv-17",
  "amount": {
    "currency": "VND",
    "minor_units": 250000
  }
}
~~~

This is a **different shape** from `amount_vnd: number`; it cannot be treated as a purely internal refactor. Deploy a V2 endpoint or follow the system's agreed versioning strategy, while V1 continues serializing under the legacy contract.

| Approach | When appropriate | Risks to manage |
| --- | --- | --- |
| **Keep V1 + new mapper** | Only improving the domain with value objects | Missing serialization tests, accidentally altering JSON keys |
| **Add V2 in parallel** | Public shape/unit/semantics must change | Maintaining multiple mappers, deprecation policy, consumer migration |
| **Add optional field to V1** | V1 contract allows clients to ignore new fields, verified | Strict-parsing clients may still fail; needs consumer tests |
| **Silently change V1** | Rarely appropriate with existing clients | Breaks contracts; amounts or validation may shift silently |

Adding fields is usually easier to keep compatible than changing existing field types, yet **is not automatically safe**: clients with strict schemas or payload signatures can be affected. Define API V2 only for concrete contract changes; never create a new version merely because `MoneyVnd` was introduced in the backend.

Note: if the system publishes external events/messages, event payloads are also **versioned contracts**. You cannot swap `amount_vnd` in an event consumed by legacy listeners without a compatibility path.

## 9. Contract Tests and Round-Trip Conversion Tests

Unit tests for `MoneyVnd` alone are necessary but insufficient. Compatibility bugs usually surface in **mappers and consumers**. At minimum, test:

1. Valid V1 API inputs parse into the right domain types.
2. Domain data serializes into V1's **exact field names, types, units, and statuses**.
3. Legacy database rows read and write back without losing information.
4. Boundary/invalid values follow contract rules without precision loss or silent defaults.
5. During migrations, transitional readers and writers handle both old and new data.

### 9.1. Testing the API Boundary with Stable Fixtures

Vitest example, assuming classes and mappers from sections 3–5 are imported from application code:

~~~typescript
import { describe, expect, it } from "vitest";

describe("Invoice API V1 mapping", () => {
  it("parses primitive request into value objects", () => {
    const command = parseCreateInvoiceV1({
      customer_id: "cus-42",
      amount_vnd: 250_000
    });

    expect(command.customerId.value).toBe("cus-42");
    expect(command.amount.value).toBe(250_000);
  });

  it("preserves V1 response shape", () => {
    const invoice: Invoice = {
      id: InvoiceId.parse("inv-17"),
      customerId: CustomerId.parse("cus-42"),
      amount: MoneyVnd.parse(250_000),
      status: "issued"
    };

    expect(toInvoiceResponseV1(invoice)).toEqual({
      invoice_id: "inv-17",
      customer_id: "cus-42",
      amount_vnd: 250_000,
      status: "issued"
    });
  });

  it("rejects missing or wrong-typed amounts", () => {
    expect(() => parseCreateInvoiceV1({
      customer_id: "cus-42"
    })).toThrow();
    expect(() => parseCreateInvoiceV1({
      customer_id: "cus-42",
      amount_vnd: "250000"
    })).toThrow();
  });
});
~~~

Tests intentionally use **fixtures of the legacy contract**, rather than deriving expected JSON from the mapper under test. If a mapper changes and fixtures are generated from that same mapper, both can be wrong together and miss breaking changes.

### 9.2. Testing Persistence Round-Trips

~~~typescript
import { expect, it } from "vitest";

it("preserves row data when mapping through the domain", () => {
  const original: InvoiceRow = {
    invoice_id: "inv-17",
    customer_id: "cus-42",
    amount_vnd: 250_000,
    status: "issued"
  };

  const mapped = fromInvoiceRow(original);
  expect(toInvoiceRow(mapped)).toEqual(original);
});

it("rejects rows containing invalid monetary values", () => {
  expect(() => fromInvoiceRow({
    invoice_id: "inv-18",
    customer_id: "cus-42",
    amount_vnd: -1,
    status: "draft"
  })).toThrow();
});
~~~

Round-trip tests catch field-name or unit changes, yet **do not replace integration tests against real drivers/databases**, where `BIGINT`, `DECIMAL`, timestamps, or encodings can differ from DTO assumptions.

### 9.3. Verifying Contracts Against Consumers and Historical Data

| Test level | Contents | Purpose |
| --- | --- | --- |
| **Value object unit tests** | Valid values, negatives, NaN, Infinity, unsafe numbers, empty IDs | Preserve domain invariants |
| **Mapper unit tests** | API V1 fixtures, row fixtures, enums, `null`/missing, UTC formatting | Preserve mapping shape and semantics |
| **HTTP contract tests** | Routes, status codes, error responses, field names, data types | Protect the wire protocol clients actually see |
| **Persistence integration tests** | Drivers, migrations, transactions, column types, legacy data | Catch gaps between TypeScript assumptions and database behavior |
| **Consumer tests** | Legacy clients reading new responses; legacy jobs reading tables during rollout | Verify cross-version compatibility |
| **Migration verification** | Reconcile row counts, monetary totals, old/new column discrepancies | Prevent data loss or unit corruption |

You do not need every test tier for a small change. Select checks **matching the boundaries actually touched**, prioritizing contracts with live consumers.

## 10. Common Pitfalls When Fixing Primitive Obsession

### Pitfall A — Exposing Value Objects Directly in JSON

~~~typescript
const response = {
  amount: MoneyVnd.parse(250_000)
};

// JSON.stringify(response) reflects the runtime object shape,
// and does not automatically preserve V1's amount_vnd: number contract.
~~~

Do not expect `JSON.stringify(domainObject)` to reproduce the legacy API. Use an **explicit serializer** like `toInvoiceResponseV1`.

### Pitfall B — Letting API Primitives Leak Deep into the Domain

If payment services still take arbitrary `string` and `number` across every layer, creating `MoneyVnd` in a single controller fails to protect the rest of the logic. Convert data into domain types **at the appropriate entry boundary** and keep them consistent deeper inside. Still, transport/DB layers do not need to know internal constructors and rules of every value object.

### Pitfall C — Coercing Units or Types Just to "Parse Easily"

`Number("250000")` can let a wrong-typed client payload slip through, and `Number(veryLargeBigInt)` can lose precision. Only coerce types when **the public contract explicitly allows it**, backed by boundary and overflow tests.

### Pitfall D — Tightening Invariants Without Checking Legacy Data

A new `CustomerId` accepting only strings starting with `cus-` can render millions of unprefixed legacy IDs unreadable. If the new format is a business requirement, plan a vetted migration or transitional mapper—not just a new parser deployment.

### Pitfall E — Changing Schema, API, and Domain Together

Changing three boundaries simultaneously makes failures hard to isolate. Whenever possible, **build internal models and mappers first** while keeping external contracts; then roll out API V2 or database migrations under separate, tested plans.

### Pitfall F — Using "One Shared DTO" for Every Boundary

If `InvoiceDTO` serves as HTTP input, HTTP output, SQL row, and domain model at once, every API change hits the database and vice versa. Having a few mapper functions is an acceptable price for **allowing contracts to evolve independently**. Do not multiply objects endlessly; create boundaries only where meaning or lifecycle differs.

### Pitfall G — Judging Compatibility by Green Internal Tests

Passing type checks and green unit tests on new modules do not prove **legacy clients** can parse the JSON, **legacy jobs** can read the table, or event consumers can process messages. Use contract fixtures, consumer tests, data snapshots, and rollout monitoring at real boundaries.

## 11. Connections to Other Code Smells

Primitive Obsession can be a root cause or accompanying symptom of the module's core smells:

| Code smell | Possible relationship | Verification direction |
| --- | --- | --- |
| **Long Method** | Every place using `number` repeats money validation and rounding rules | Check whether switching to `MoneyVnd` clarifies behavior; split steps if needed |
| **Large Class** | `PaymentManager` parses JSON, checks money, writes SQL, and sends responses | Separate domain/transport/persistence responsibilities; consider boundary adapters |
| **Duplicate Code** | Multiple endpoints check `amount_vnd >= 0` and parse IDs | Verify they share the same contract; share parsers/types only when rules truly match |
| **Feature Envy** | A service manipulates multiple `Money` fields directly to implement monetary behavior | Consider moving invariants/operations into the value object or appropriate policy |
| **Shotgun Surgery** | Changing a monetary unit edits many controllers, repositories, and workers | Evaluate centralized boundary mapping, change history, and rule ownership |

A single mapper class is no silver bullet if it turns into a **God Class** containing every schema and version. Consider splitting mappers by **contract/version and domain boundary** so each change has a clear test scope. Never split into tiny modules solely to shrink line-count metrics.

## 12. Practice Scenarios

### Scenario A — Changing Domain Model While API Stays V1

API V1 returns `{ "amount_vnd": 125000 }`. You introduce `MoneyVnd` in the domain. A developer proposes changing the response to `{ "amount": { "value": 125000 } }` to "stay consistent with the new code."

**Hint:** This is a public contract change, not a required part of refactoring. Keep `toInvoiceResponseV1` returning `amount_vnd: number` and verify with V1 fixtures. If a new structure is needed, design V2 or an appropriate versioning strategy.

### Scenario B — Integer Data Exceeding Safe Limits

The database has a `BIGINT` column and one row exceeds `Number.MAX_SAFE_INTEGER`. The driver returns a decimal string, yet the mapper calls `Number(row.amount_vnd)`.

**Hint:** Casting can lose precision. Choose internal representation and API schema deliberately—for example, `bigint`/decimal library in the domain and decimal strings at the appropriate boundary—rather than forcing back to `number` out of habit. Treat it as a data/contract change and add large-value tests.

### Scenario C — Missing Fields vs. `null` in PATCH

The API allows PATCHing `discount_code`: missing field means "keep unchanged," `null` means "clear." The new mapper writes `discountCode = body.discount_code ?? undefined`.

**Hint:** That expression collapses `null` and `undefined`, losing the "clear" meaning. Check **whether the field is present**, then handle `null` and valid strings in distinct branches. Add contract tests for all three cases: missing, `null`, and string.

### Scenario D — Renaming a Column During Rolling Deployment

The team renames `amount_vnd` to `amount_minor` and drops the old column in one migration while older app instances still read the old column.

**Hint:** Older instances will crash. Follow expand–migrate–contract, a reader/writer matrix, backfill, and verify zero remaining legacy consumers before dropping. While both columns coexist, manage write consistency and reconcile discrepancies.

### Scenario E — Tightening ID Validation

The new `CustomerId.parse` accepts only `cus-[0-9]+`, yet historical data includes `legacy_AB12`, which was valid under the old contract.

**Hint:** Tightening the parser immediately breaks data reads. Investigate actual identifier rules and choose vetted legacy handling, migration, or versioned mappers. Never blindly rewrite legacy IDs into new ones via trim/replace at the risk of collisions.

### Scenario F — Already Using Value Objects; Must the Database Change?

The service now uses `MoneyVnd`, the API still exposes `amount_vnd`, the repository has `toInvoiceRow`/`fromInvoiceRow`, and all contract tests pass.

**Hint:** Do not alter the schema just because the domain adopted value objects. Change storage only for genuine new requirements (multi-currency, precision, performance, constraints, etc.) with a dedicated compatibility plan.

## 13. Checklist Before Completing a Data-Boundary Refactoring

- [ ] Identified **public contracts** of APIs, databases, events, and existing consumers?
- [ ] Which primitives truly represent **domain concepts with invariants** worth modeling?
- [ ] Do API DTOs, domain models, and persistence rows have **clear mapping boundaries**?
- [ ] Do parsers accept **untrusted runtime data** and validate against the committed contract?
- [ ] Do serializers still emit the **exact fields, types, units, statuses, formats, and error codes** of the current version?
- [ ] Handled **NaN, Infinity, overflow, precision**, currency units, and rounding rules?
- [ ] Distinguished **missing fields, `null`, empty values, false, and 0** per contract semantics?
- [ ] Verified timezones, calendar dates, and timestamps before switching to time types?
- [ ] Can legacy data still be read, or is there a verified migration/error-handling path?
- [ ] If changing schemas, prepared a **reader/writer matrix**, backfill, reconciliation, rollback, and column-drop criteria?
- [ ] If changing APIs, planned **versioning and consumer migration**, instead of silently altering V1 responses?
- [ ] Prepared or executed contract fixtures, round-trip mappings, and relevant integration/consumer tests?

**Key takeaway:** Primitive Obsession signals that primitives are obscuring domain meaning and invariants. Refactoring can bring that meaning into **value objects or domain types**, yet **APIs, storage, and published data remain independent contracts**. Verify conversions at each boundary, keep active versions stable whenever possible, and run migrations/versioning only when contracts genuinely need to change. Design quality improves when type mix-ups become harder **and** existing consumers continue working as promised.
