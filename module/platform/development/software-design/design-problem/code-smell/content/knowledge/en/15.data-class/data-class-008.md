# Verifying Impact on Mapping, Serialization, and Persistence After Changes

An invoicing system has an `InvoiceData` class containing `id`, `customerId`, `amountVnd`, `status`, and `issuedAt`, along with getters and setters. The check “only draft invoices may be issued” lives in `BillingService`, certain screens mutate `status` directly, and the repository turns the class into SQL rows. A reviewer spots signs of **Data Class**: data and the rules protecting it are not placed close together.

One refactoring option is having `Invoice` own the `issue()` state transition so callers cannot alter `status` arbitrarily. Yet if `InvoiceData` is replaced by a domain object and returned straight over HTTP or serialized directly by an ORM, the API may switch from `invoice_id` to `id`, a `Date` field may change format, and an `issued_at` column may fail to read back properly. **Domain design may improve while external contracts break.**

This lesson belongs to the **Data Class** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module trains identifying code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, verifying them with **context, tests, and metrics**, and refactoring with evidence. The focus here is **verifying the impact of adding behavior, encapsulating data, or changing models on mapping, serialization, and persistence**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **suspicious Data Class** from **DTOs, database records, schema models, and immutable data structures** serving valid roles.
2. Identify contracts affected when moving data and behavior into a domain object.
3. Write bidirectional mappers across **API V1 ↔ domain ↔ persistence row** without leaking layer details.
4. Check differences in `Date`, `null`, missing fields, enums, currency units, and numeric types during conversion.
5. Use unit tests, round-trip tests, contract tests, and historical data to evaluate refactorings.
6. Plan incremental transitions, performing database migrations or API versioning only when **contracts truly need to change**.

## 1. Data Class: Does the Data Lack a Behavior Owner?

**Data Class** usually refers to a class composed mostly of fields and accessors while behavior tightly coupled to that data is scattered elsewhere. The primary danger is not “a class with few methods,” but **rules and invariants managed outside the object owning the state**.

For example, an invoice has status `DRAFT` or `ISSUED`. If any service can assign `status = "ISSUED"` while forgetting to attach an issue timestamp, the system can persist an inconsistent record. An `invoice.issue(at)` operation encapsulating **the precondition and the fields that must update together** is a candidate improvement.

However, not every data-holding class/object has a smell:

| Structure | Its rightful role | When to inspect further? |
| --- | --- | --- |
| **API DTO** | Holds JSON transfer data with public field names and schema | If it holds complex business rules instead of contract mapping |
| **Database row / ORM mapping** | Represents columns, relations, and storage metadata | If the entire domain depends tightly on ORM setters and lifecycle |
| **Domain entity** | Owns identity, state, transitions, and invariants of a business object | If it is just a data wrapper while external services mutate state freely |
| **Value object** | Holds a value and validity rules, typically without standalone identity | If it merely wraps a primitive without adding meaning or protection |
| **Read model / projection** | Returns data optimized for screens, search, reporting | If used as a write object bypassing update rules |
| **Event / message schema** | Carries past events per versioned contract | If mutated like a live entity or schema changes ignore consumers |

A field-only immutable record can be a **sound data-oriented design**, especially in pure functional systems or data pipelines. Do not force every record into a method-bearing class. Ask **which invariants need protection, who owns them, and the consequences of allowing direct external manipulation**.

### 1.1. Concrete Signs to Investigate

- Multiple services contain `if (invoice.status === "DRAFT")` before mutating the same status.
- Callers are permitted to write multiple fields with an **invariant relationship**: `status = "ISSUED"` must accompany `issuedAt`.
- Data exposes public getters/setters while all decisions live in `InvoiceUtils`, `BillingManager`, or standalone scripts.
- A single rule change requires editing controllers, background jobs, CSV importers, and batch processors because each builds/edits the object itself.
- Domain tests always have to spin up a database or HTTP layer because there is no standalone place handling domain behavior.

Signs must be cross-checked against **business requirements and change history**. A duplicated condition can also serve two distinct policies; do not merge everything into an entity without knowing who owns each rule.

## 2. Three Contracts to Keep Separate When Refactoring a Data Class

Changing an internal model often touches **three representations**:

| Boundary | Example shape | Who depends on it? |
| --- | --- | --- |
| **API V1** | `invoice_id`, `amount_vnd`, `issued_at` in JSON | Web/mobile clients, partner apps, OpenAPI schema |
| **Domain** | `Invoice.issue(at)`, `status`, `snapshot()` | Use cases and invoicing policies |
| **Persistence** | Columns `invoice_id`, `amount_vnd`, `issued_at` in table | ORMs, reports, batch jobs, migrations, older app versions |

They may represent the same information, yet **differ in ownership and change cadence**. Renaming a getter in an entity does not grant permission to rename API V1 JSON fields; adding a domain method does not necessarily require an ALTER TABLE.

~~~mermaid
flowchart LR
  CLIENT["Client/API V1"] --> PARSE["API parser + validator"]
  PARSE --> USE["Application use case"]
  USE --> DOMAIN["Invoice: behavior + invariants"]
  DOMAIN --> MAPPER["Persistence mapper"]
  MAPPER --> DB["Database: existing schema"]
  DB --> MAPPER
  DOMAIN --> SERIAL["API serializer V1"]
  SERIAL --> CLIENT
~~~

The mapper layer does not have to be a class for every arrow. In small systems, a few pure functions suffice. The value of boundaries lies in **keeping the domain free of HTTP snake_case or SQL driver quirks**, while shielding external clients from domain implementation details.

### 2.1. Three Questions Before Changing the Model

1. **What do external consumers observe?** Field names, JSON types, units, error codes, ordering, and optional/null rules.
2. **What shape does stored data have?** Column names, `NULL`, enums, datetimes, encoding, precision, and legacy rows.
3. **Do new invariants accept every previously valid state?** If not, are we refactoring or **changing policy/data**?

Only after answering all three should we decide how to organize the domain and where conversions happen.

## 3. Before Refactoring Example: `InvoiceData` Mutated Directly

Suppose the system has this illustrative contract:

- An invoice has an ID, customer, **non-negative integer VND** amount, and status `DRAFT` or `ISSUED`.
- If `DRAFT`, `issuedAt` is `null`; if `ISSUED`, `issuedAt` is a UTC timestamp.
- Only `DRAFT` invoices may be issued; issuing attaches the timestamp supplied by the use case.
- API V1 uses `snake_case` field names, and the database keeps matching columns.

These rules are **lesson assumptions**, not universal claims for all invoicing systems. Refactoring a real system must match the rules currently enforced; if other states were previously allowed, tightening validation is a **behavioral change** to separate out.

### 3.1. Object Holding Data, Behavior Sitting Outside

~~~typescript
type InvoiceStatus = "DRAFT" | "ISSUED";

class InvoiceData {
  constructor(
    public id: string,
    public customerId: string,
    public amountVnd: number,
    public status: InvoiceStatus,
    public issuedAt: Date | null
  ) {}
}

function issueInvoice(invoice: InvoiceData, at: Date): void {
  if (invoice.status !== "DRAFT") {
    throw new Error("Invoice is not draft");
  }
  invoice.status = "ISSUED";
  invoice.issuedAt = at;
}
~~~

Another call site can bypass `issueInvoice`:

~~~typescript
// Suspicious snippet in an import/batch flow:
invoice.status = "ISSUED";
// issuedAt was forgotten.
~~~

`InvoiceData` cannot enforce state because callers can assign to public fields. This is a **well-grounded Data Class concern** when multiple write paths must follow the same rules. Yet that data class may also be relied upon by serializers/ORMs; **do not convert all fields to private and delete the constructor before auditing boundary consumers**.

### 3.2. Seemingly Minor Dependencies to Locate

~~~typescript
const body = JSON.stringify(invoice);

// Another place reads data directly:
const invoiceId = invoice.id;
const timestamp = invoice.issuedAt?.toISOString() ?? null;

// An ORM may assign individual fields when hydrating:
// invoice.status = row.status
// invoice.issuedAt = parseDate(row.issued_at)
~~~

`JSON.stringify(invoice)` on a runtime object depends on enumerable properties, while `Date` properties have their own serialization rules. If refactoring changes fields to private, serialized output can change even though getters still return the same values. ORMs using reflection, decorators, or default constructors may also fail to hydrate an entity with a private constructor.

**Impacts must be verified in actual consuming code**; examples highlight common dependency paths without claiming every ORM or serializer behaves identically.

## 4. Choosing Boundaries: Domain Holds Behavior, DTO/Row Hold Data

One option is moving rules that **must always hold together** into `Invoice`, while API and persistence use separate data types. To avoid inverted dependencies, the domain never accepts raw `InvoiceRow` objects with SQL column names.

### 4.1. Domain Snapshot as an Internal Contract

~~~typescript
type InvoiceStatus = "DRAFT" | "ISSUED";

type InvoiceSnapshot = Readonly<{
  id: string;
  customerId: string;
  amountVnd: number;
  status: InvoiceStatus;
  issuedAt: Date | null;
}>;
~~~

`InvoiceSnapshot` describes the data needed to **rehydrate or read entity state** inside the application. It is neither API JSON nor a database row. `Date` may fit millisecond-resolution instants, though if the system needs nanosecond precision or timezone-free business calendar dates, a different type is needed.

### 4.2. Entity Controlling Issuance

~~~typescript
class Invoice {
  private constructor(
    readonly id: string,
    readonly customerId: string,
    readonly amountVnd: number,
    private _status: InvoiceStatus,
    private _issuedAt: Date | null
  ) {}

  static restore(snapshot: InvoiceSnapshot): Invoice {
    if (!snapshot.id || !snapshot.customerId) {
      throw new Error("Invoice identity is required");
    }
    if (
      !Number.isSafeInteger(snapshot.amountVnd) ||
      snapshot.amountVnd < 0
    ) {
      throw new Error("Invalid invoice amount");
    }
    if (
      snapshot.status === "DRAFT" &&
      snapshot.issuedAt !== null
    ) {
      throw new Error("Draft cannot have issue time");
    }
    if (
      snapshot.status === "ISSUED" &&
      snapshot.issuedAt === null
    ) {
      throw new Error("Issued invoice needs issue time");
    }
    if (
      snapshot.issuedAt !== null &&
      !Number.isFinite(snapshot.issuedAt.getTime())
    ) {
      throw new Error("Invalid issue time");
    }

    return new Invoice(
      snapshot.id,
      snapshot.customerId,
      snapshot.amountVnd,
      snapshot.status,
      snapshot.issuedAt === null
        ? null
        : new Date(snapshot.issuedAt.getTime())
    );
  }

  static createDraft(
    id: string,
    customerId: string,
    amountVnd: number
  ): Invoice {
    return Invoice.restore({
      id, customerId, amountVnd,
      status: "DRAFT", issuedAt: null
    });
  }

  get status(): InvoiceStatus {
    return this._status;
  }

  get issuedAt(): Date | null {
    return this._issuedAt === null
      ? null
      : new Date(this._issuedAt.getTime());
  }

  issue(at: Date): void {
    if (this._status !== "DRAFT") {
      throw new Error("Invoice is not draft");
    }
    if (!Number.isFinite(at.getTime())) {
      throw new Error("Invalid issue time");
    }
    this._status = "ISSUED";
    this._issuedAt = new Date(at.getTime());
  }

  snapshot(): InvoiceSnapshot {
    return {
      id: this.id,
      customerId: this.customerId,
      amountVnd: this.amountVnd,
      status: this._status,
      issuedAt: this.issuedAt
    };
  }
}
~~~

Here `issue()` keeps **`status` and `issuedAt`** consistent; callers cannot mutate them through TypeScript's public API. `snapshot()` and the `issuedAt` getter return copied `Date` instances so callers cannot accidentally mutate a `Date` belonging to the entity.

**Limitations to understand:** TypeScript `readonly` and `private` are mainly type-check constraints; JSON payloads, unsafe casts, and reflection are not blocked by the compiler. Continue validating at runtime boundaries, controlling construction points, and avoiding unvalidated domain objects entering invalid states.

### 4.3. Why Not Cram Every Rule into the Entity?

`Invoice` should own invariants of **the invoice itself**. Independent policies such as country-specific taxes, discount campaigns, user permissions, or email schedules can belong to other **policies/application services**. Moving every `InvoiceUtils` method into one class can create a **Large Class**; putting another subsystem's rules into `Invoice` can increase coupling.

Move behaviors when evidence shows they need **this object's state and invariants**. Do not mix I/O steps into `issue()` just to have one method; database writes and event publishing can be orchestrated outside the entity per use case.

## 5. Mapping Persistence Rows to Domain Without Leaking SQL

Suppose the `invoices` table has four business columns and one timestamp column:

~~~sql
CREATE TABLE invoices (
  invoice_id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL,
  amount_vnd BIGINT NOT NULL,
  status TEXT NOT NULL,
  issued_at TEXT NULL
);
~~~

This is an **illustrative schema** for the lesson, not a command to run on a real system. The convention in the example is that `issued_at`, when non-`NULL`, uses canonical UTC format like `2026-12-08T03:20:00.000Z`.

### 5.1. Row Reflecting Storage Structure

~~~typescript
type InvoiceRow = {
  invoice_id: string;
  customer_id: string;
  amount_vnd: number;
  status: string;
  issued_at: string | null;
};

function parseInvoiceStatus(raw: string): InvoiceStatus {
  if (raw === "DRAFT" || raw === "ISSUED") {
    return raw;
  }
  throw new Error("Unsupported invoice status");
}

function parseCanonicalUtc(raw: string): Date {
  const date = new Date(raw);
  if (
    !Number.isFinite(date.getTime()) ||
    date.toISOString() !== raw
  ) {
    throw new Error("Invalid canonical UTC timestamp");
  }
  return date;
}
~~~

`InvoiceRow` is the shape **after the driver has converted values to matching types**. On some drivers, SQL `BIGINT` may come back as `string` or `bigint`; do not blindly cast `Number(bigValue)` without precision checks. Choosing `number` in the example assumes values fall within **safe integer** bounds and an adapter enforces that.

`parseCanonicalUtc` validates both parseability and canonical representation. If legacy data stored `2026-12-08T10:20:00+07:00` or omitted milliseconds, this parser **will reject it even though it represents the same valid instant**. In that case, verify legacy contracts and design a legacy mapper/migration rather than deploying a stricter parser without investigating data first.

### 5.2. Bidirectional Mapper

~~~typescript
function fromInvoiceRow(row: InvoiceRow): Invoice {
  return Invoice.restore({
    id: row.invoice_id,
    customerId: row.customer_id,
    amountVnd: row.amount_vnd,
    status: parseInvoiceStatus(row.status),
    issuedAt:
      row.issued_at === null
        ? null
        : parseCanonicalUtc(row.issued_at)
  });
}

function toInvoiceRow(invoice: Invoice): InvoiceRow {
  const snapshot = invoice.snapshot();
  return {
    invoice_id: snapshot.id,
    customer_id: snapshot.customerId,
    amount_vnd: snapshot.amountVnd,
    status: snapshot.status,
    issued_at:
      snapshot.issuedAt === null
        ? null
        : snapshot.issuedAt.toISOString()
  };
}
~~~

The domain contains no `invoice_id`, `issued_at`, or ORM metadata. The repository can use this mapper on read/write. Refactoring `Invoice.issue()` does not require altering the schema; the mapper still outputs **the exact committed column names and types**.

**Must verify:** if the database has triggers updating `issued_at`, default timestamps, computed columns, or separate transactions, the mapper above does not describe the full behavior. Inspect those boundaries before changing persistence paths.

### 5.3. Do Not Let Persistence “Hydrate” by Breaking Invariants

An ORM may previously have done:

~~~typescript
// Illustrating direct field assignment in the legacy model:
const data = new InvoiceData("", "", 0, "DRAFT", null);
data.id = row.invoice_id;
data.status = row.status as InvoiceStatus;
data.issuedAt = row.issued_at ? new Date(row.issued_at) : null;
~~~

When switching to `Invoice`, this assignment pattern is no longer a valid creation path. **Do not open public setters just so the ORM can continue assigning arbitrarily** if the goal is maintaining invariants. Instead, map from row to validated snapshot and call `Invoice.restore()`, or use an appropriate ORM domain mapper/transformer.

Depending on the ORM, private constructors, proxies, entity decorators, or lazy loading carry specific constraints. Do not assume one mapping technique works across every library; run integration tests against **the project's actual ORM, driver, and database**.

## 6. Preserving the API V1 Serialization Contract

Suppose clients already consume this V1 response:

~~~json
{
  "invoice_id": "inv-17",
  "customer_id": "cus-42",
  "amount_vnd": 250000,
  "status": "ISSUED",
  "issued_at": "2026-12-08T03:20:00.000Z"
}
~~~

Do not return `Invoice` directly via `JSON.stringify(invoice)` merely because the new class has getters. Output depends on enumerable runtime properties; it **does not guarantee** V1 field names and conventions.

### 6.1. Separate DTO and Explicit Serializer

~~~typescript
type InvoiceResponseV1 = {
  invoice_id: string;
  customer_id: string;
  amount_vnd: number;
  status: InvoiceStatus;
  issued_at: string | null;
};

function toInvoiceResponseV1(
  invoice: Invoice
): InvoiceResponseV1 {
  const snapshot = invoice.snapshot();
  return {
    invoice_id: snapshot.id,
    customer_id: snapshot.customerId,
    amount_vnd: snapshot.amountVnd,
    status: snapshot.status,
    issued_at:
      snapshot.issuedAt === null
        ? null
        : snapshot.issuedAt.toISOString()
  };
}
~~~

The serializer preserves `snake_case`, `status`, VND units, and UTC formatting per the V1 contract. If the domain later switches to `Money` or a richer status structure, this mapper can still preserve the public payload for existing clients.

**Do not rely on getter names:** an object having `get issuedAt()` does not mean `JSON.stringify()` produces `issued_at`. Also avoid decorators or `toJSON()` on the domain without assessing consumers: they can pull transport formatting decisions into the domain and affect multiple serializers.

### 6.2. Requests Also Need Adapters and Runtime Validation

~~~typescript
type CreateInvoiceCommand = {
  customerId: string;
  amountVnd: number;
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

function parseCreateInvoiceV1(body: unknown): CreateInvoiceCommand {
  if (!isRecord(body)) {
    throw new Error("Invalid request body");
  }
  if (
    typeof body.customer_id !== "string" ||
    body.customer_id.length === 0
  ) {
    throw new Error("Invalid customer id");
  }
  if (
    typeof body.amount_vnd !== "number" ||
    !Number.isSafeInteger(body.amount_vnd) ||
    body.amount_vnd < 0
  ) {
    throw new Error("Invalid amount in VND");
  }

  return {
    customerId: body.customer_id,
    amountVnd: body.amount_vnd
  };
}
~~~

In TypeScript, `as CreateInvoiceCommand` **does not** validate JSON arriving from the network. Parsers must accept untrusted input. However, if API V1 previously accepted numbers formatted as strings, the new check **changes behavior**. In real products, validation must follow the active contract or come with a versioning/compatibility plan.

### 6.3. Separating Use Cases from Transport

~~~typescript
// Application sketch, decoupled from any specific HTTP framework.
const command = parseCreateInvoiceV1(requestBody);
const invoice = Invoice.createDraft(
  generatedInvoiceId,
  command.customerId,
  command.amountVnd
);
await invoiceRepository.save(toInvoiceRow(invoice));
const responseBody = toInvoiceResponseV1(invoice);
~~~

The example uses `requestBody`, `generatedInvoiceId`, and `invoiceRepository` supplied by the real system. It illustrates **data flow**, omitting authorization, ID generation, transactions, events, and error handling. The domain layer owns invariants; HTTP and repository adapters own each boundary's contract.

## 7. Serialization Differences That Are Easily Overlooked

### 7.1. `null`, Missing Fields, and `undefined`

These payloads **do not always mean the same thing**:

~~~json
{ "issued_at": null }
~~~

~~~json
{}
~~~

In the illustrative V1 API, draft invoices return `"issued_at": null`. If switched to `issuedAt?: Date`, a serializer dropping `undefined` fields may produce `{}`, breaking clients that check for the presence of `issued_at`.

In PATCH APIs, a missing field may mean **leave unchanged**, whereas `null` means **clear**. Do not use `value ?? default` when the contract distinguishes the two. When replacing a class with value objects or adding getters, test missing fields, `null` fields, and valid values.

### 7.2. Date and Timezones

`new Date("2026-12-08T03:20:00.000Z")` is a UTC instant. It is not semantically equivalent to `"2026-12-08"` if the latter represents a **calendar date**. Converting through `Date` can lose original representation, timezone offsets, or column precision.

If the contract returns canonical UTC timestamps at millisecond precision, `toISOString()` can fit. If the system stores the issuer's offset or uses microseconds in the database, appropriate mappers and domain types are needed to preserve that information. **Never change timezone/precision solely because `Date` is convenient.**

### 7.3. Numeric Types and Currency Units

In the example, `amount_vnd: 250000` is **250,000 whole VND**. Do not automatically multiply by 100 just because some other currencies have two minor decimal places. For values exceeding `Number.MAX_SAFE_INTEGER`, JavaScript `number` loses precision; SQL `BIGINT` or `DECIMAL` requires appropriate adapters and contracts, possibly using decimal strings/bigint where fitting.

~~~typescript
// Avoid when DB values can exceed the safe integer range:
const unsafeAmountVnd = Number(rawAmountFromBigIntColumn);

// Under the current contract, validate type, value bounds, and
// units before creating Invoice or serializing to JSON.
~~~

The snippet above is a **warning**, not a recommended conversion. JSON does not natively support `bigint`; switching an API number to a decimal string is a **contract change** requiring consumer checks and versioning.

### 7.4. Enums and Previously Issued Data

The new `InvoiceStatus` has `DRAFT/ISSUED`, yet historical data may contain `"PAID"`, `"CANCELLED"`, or lowercase status codes. Do not silently map them to `ISSUED` just to keep parsers from throwing. Verify which values were valid under prior versions and choose **migrations, legacy mappings, or extended domain states** with justification.

Unrecognized values can indicate **corrupt data, records from a newer version, or unmodeled policies**. Each case demands a different response.

### 7.5. Field Order, Encoding, and Special Consumers

Most JSON clients read by key name rather than key order, yet systems signing payloads, comparing bytes, or importing fixed-column files can break on **minor serialization differences**. API contract tests should reflect real consumer expectations rather than assuming cosmetic changes are harmless.

## 8. Persistence and ORMs: Refactoring Can Impact Entity Lifecycle

Adding methods and encapsulating fields is a domain design change, yet ORMs may depend on technical details:

| Aspect | What the ORM/driver may rely on | Risk when changing the class |
| --- | --- | --- |
| **Instantiation** | Zero-arg constructor, reflection, or entity factory | Private constructor causes hydration failure |
| **Field mapping** | Property names, decorators, getters/setters | Renaming `issuedAt` to `_issuedAt` breaks mapper data |
| **Change tracking** | Proxies, snapshot/dirty checking, or setter interception | Changing `status` goes undetected for persistence |
| **Lazy relations** | Proxy returning relations on property read | Calling domain methods triggers unexpected I/O |
| **Transactions** | Session/Unit of Work, flush, save/merge | Changes when saves or events occur relative to commit |
| **Optimistic locking** | Version column or compare-and-swap | Changing models drops version checks, causing lost updates |
| **Serialization** | JSON transforms, date parsers, database converters | Wrong schema, precision, null/enum, or timezone |
| **Data migration** | Old rows missing columns or holding legacy values | New `restore()` rejects the entire legacy table |

Therefore, with ORMs, verify **in integration tests**: create a record, reload it, mutate state via domain methods, flush/update, and reload in a separate session to inspect what values and version were actually persisted.

One way to reduce ORM coupling is using a **separate persistence entity/row** and mapping to domain objects. Yet not every project requires two layers: small systems where the ORM entity doubles as the domain entity can work if invariants and contracts stay protected. The choice trades mapping cost against coupling risk.

## 9. Verifying Contract Preservation with Tests

Tests do more than confirm `Invoice.issue()` works. They must prove **the same data crossing boundaries preserves expected values and shapes**.

### 9.1. Unit Tests for Domain Invariants

Vitest example; assumes the types and functions above are imported from application modules:

~~~typescript
import { describe, expect, it } from "vitest";

describe("Invoice", () => {
  it("issues a draft invoice and records the timestamp", () => {
    const invoice = Invoice.createDraft(
      "inv-17", "cus-42", 250_000
    );
    const at = new Date("2026-12-08T03:20:00.000Z");

    invoice.issue(at);

    expect(invoice.status).toBe("ISSUED");
    expect(invoice.issuedAt?.toISOString())
      .toBe("2026-12-08T03:20:00.000Z");
  });

  it("forbids issuing a second time", () => {
    const invoice = Invoice.createDraft(
      "inv-17", "cus-42", 250_000
    );
    invoice.issue(new Date("2026-12-08T03:20:00.000Z"));

    expect(() => invoice.issue(
      new Date("2026-12-08T04:00:00.000Z")
    )).toThrow("Invoice is not draft");
  });

  it("does not expose the entity's mutable Date", () => {
    const invoice = Invoice.createDraft(
      "inv-17", "cus-42", 250_000
    );
    invoice.issue(new Date("2026-12-08T03:20:00.000Z"));

    const outside = invoice.issuedAt!;
    outside.setUTCFullYear(2030);

    expect(invoice.issuedAt?.toISOString())
      .toBe("2026-12-08T03:20:00.000Z");
  });
});
~~~

If the real system supports `CANCELLED` or other transitions, tests must match that specification rather than treating this illustrative rule set as universal.

### 9.2. Round-Trip Tests for Persistence Rows

~~~typescript
import { expect, it } from "vitest";

it("reading then writing a row preserves information", () => {
  const row: InvoiceRow = {
    invoice_id: "inv-17",
    customer_id: "cus-42",
    amount_vnd: 250_000,
    status: "ISSUED",
    issued_at: "2026-12-08T03:20:00.000Z"
  };

  const invoice = fromInvoiceRow(row);
  expect(toInvoiceRow(invoice)).toEqual(row);
});

it("preserves null issued_at on draft invoices", () => {
  const row: InvoiceRow = {
    invoice_id: "inv-18",
    customer_id: "cus-42",
    amount_vnd: 0,
    status: "DRAFT",
    issued_at: null
  };

  expect(toInvoiceRow(fromInvoiceRow(row))).toEqual(row);
});
~~~

For contract-valid rows, **round-trip** tests catch renamed columns, enum mismatches, type changes, and timestamp formatting bugs. Yet they **do not replace integration tests** with the actual database/driver: TypeScript types may describe driver-normalized rows, whereas real queries might return `bigint`, decimal strings, or different timezones.

### 9.3. Contract Tests for V1 Responses

~~~typescript
import { expect, it } from "vitest";

it("preserves the V1 payload after changing the domain model", () => {
  const invoice = Invoice.restore({
    id: "inv-17",
    customerId: "cus-42",
    amountVnd: 250_000,
    status: "ISSUED",
    issuedAt: new Date("2026-12-08T03:20:00.000Z")
  });

  expect(toInvoiceResponseV1(invoice)).toEqual({
    invoice_id: "inv-17",
    customer_id: "cus-42",
    amount_vnd: 250_000,
    status: "ISSUED",
    issued_at: "2026-12-08T03:20:00.000Z"
  });
});
~~~

Expected payloads should come from **agreed contracts/fixtures**, not by serializing the new object itself. If two mappers share the same bug, comparing them against each other will miss it. Real API contract tests must also verify routes, HTTP status codes, error bodies, unknown/missing inputs, and all key consumers.

### 9.4. Testing State Transitions Through the Database

A valuable integration test:

1. Inserts a `DRAFT` row with `issued_at = NULL`.
2. Loads via repository and `fromInvoiceRow()`.
3. Calls `invoice.issue(at)`.
4. Saves via `toInvoiceRow()` inside the application-defined transaction.
5. Reads back using **a separate session or connection**.
6. Verifies `status = ISSUED`, accurate `issued_at`, intact `amount_vnd`, and intact version/metadata columns.

If using optimistic locking, add tests for two competing update sessions. If emitting events after save, verify events publish at the time matching transaction guarantees. Moving methods into the domain **does not automatically** solve concurrency or multi-system consistency.

## 10. When Historical Data Violates New Invariants

Data Class refactoring often uncovers historical records written through unguarded setters. For example:

| Historical row | Newly discovered issue | May the mapper fix it silently? |
| --- | --- | --- |
| `DRAFT`, `issued_at` non-`NULL` | Violates example invariant | Do not silently drop timestamp without verifying origin |
| `ISSUED`, `issued_at = NULL` | Missing issuance timestamp | Never fabricate an issuance date |
| `amount_vnd = -1000` | Violates non-negative rule in example | Might be valid legacy adjustment; classify first |
| `status = "PAID"` | Domain does not recognize legacy status | Verify policy and legacy mapping |
| `issued_at` uses `+07:00` offset | Canonical UTC parser rejects it | May need exact conversion per contract |
| Very large SQL `BIGINT` | `number` adapter risks precision loss | Use an appropriate representation, never cast silently |

Sound options include:

- **If valid under legacy policy:** maintain a **legacy mapper** or approved migration; do not reinterpret the past arbitrarily.
- **If data is corrupt:** measure volume, trace source, run verified repair steps, and keep recovery/audit trails.
- **If the domain needs additional states:** extend the model and tests per business rules rather than collapsing values into `UNKNOWN` when downstream processing needs real status.
- **If multiple application versions run concurrently:** build a reader/writer compatibility matrix before tightening constraints.

**Do not let all dirty data into the domain by deleting all validation.** That hides data issues and brings back the original Data Class problem. Conversely, do not deploy stricter validation that unexpectedly breaks legacy reports and jobs. Refactoring and data migration/cleanup must be **managed as verifiable changes**.

## 11. If Schema Changes Are Needed, Apply Expand–Migrate–Contract

Adding `Invoice.issue()`, renaming internal variables, or introducing mappers **does not require** SQL migrations. Only when a genuinely different storage representation is needed—such as moving text `issued_at` to a UTC timestamp column with new precision and conventions—design a dedicated migration.

~~~mermaid
flowchart TD
  A["Current schema: issued_at TEXT"] --> B["Expand: add nullable issued_at_new"]
  B --> C["Compatible readers/writers during transition"]
  C --> D["Backfill + reconcile legacy data"]
  D --> E["Switch reads/writes once consumers are ready"]
  E --> F["Contract: drop old column only when safe"]
~~~

### 11.1. Expand — Add New Capability Without Breaking Old Consumers

An illustrative migration might add a column, depending on the database:

~~~sql
-- Illustrative only, do not run directly without checking dialect/schema.
ALTER TABLE invoices
  ADD COLUMN issued_at_new TIMESTAMP NULL;
~~~

Note that `TIMESTAMP` across database engines may or may not include timezones, and conversions can drop offsets or precision. Never choose a type from the `TIMESTAMP` name alone; verify how your actual driver and database behave.

### 11.2. Migrate — Accurate Backfill

Backfills require explicit source rules:

1. Was old data canonical UTC or did it contain offsets/local date strings?
2. Should `DRAFT` null timestamps remain null?
3. Are there DST edge cases, excess precision, or unparseable strings?
4. Can it re-run safely without overwriting rows already updated by the new version?
5. Can **record counts, equivalent timestamps, error rates, and invariant fields** be reconciled?

For rows lacking sufficient evidence to determine the true timestamp, do not insert `NOW()`; that falsifies issuance history. Establish an owner-approved anomaly handling policy.

### 11.3. Running Multiple Readers/Writers Concurrently

| Component | Reads old column | Reads new column | Write behavior during transition |
| --- | --- | --- | --- |
| Old version | Yes | No | Writes old column |
| Intermediate version | Yes | Yes, with defined fallback | May need to write both consistently |
| New version | Yes if fallback needed | Yes | Switches to new column once old writers are gone |

If dual-writing, both columns must update consistently; within one database, a **shared transaction** may be needed. If legacy writers update only the old column, new readers must not blindly trust **stale** values in the new column. Verify distribution, synchronization, or rollout ordering.

### 11.4. Contract — Drop Old Column Only When Dependencies Are Gone

Drop the old column only after confirming:

- No applications, batch jobs, reports, or external consumers depend on it.
- Backfill and reconciliation are complete, with invalid data handled transparently.
- Rollback plans no longer require the old schema or have a dedicated path.
- Monitoring shows new readers/writers are stable across critical flows.

If no storage representation change is needed, **do not create migrations merely because the entity now has methods and private fields**.

## 12. Choosing Refactoring Techniques by Responsibility Ownership

When facing a Data Class, there are better options than “move all methods into the class”:

| Confirmed situation | Potentially suitable technique | Mandatory verification |
| --- | --- | --- |
| Multiple places directly edit `status/issuedAt` together | **Encapsulate Field**, put `issue()` on entity | Valid states, exceptions, timestamps, active write callers |
| Service computes an invariant tightly bound to entity data | **Move Method** or appropriate Extract Function/Method | Rule is genuinely owned by the entity, not an external policy |
| A group of fields forms a domain concept | **Extract Class / Value Object** | Clear invariants, units, lifecycle, and type bounds |
| Data is an API DTO or pure SQL row | **Keep as record + mapper**, do not force entity behavior | API/schema contracts and legacy data |
| A service handles behaviors outside entity scope | Keep **application service / domain service** with clear boundaries | Avoid Large Class or pushing I/O improperly into entity |
| Public API must remain stable while model changes | **Versioned adapter/serializer** | Contract tests and caller migration |
| Historical data fails new invariants | Verified **data cleanup/migration**, if needed | Never guess or silently alter semantics |

Techniques must address **root causes**, not chase appearances. A class with many fields used as a pure read model does not need “fixing” with artificial methods. Conversely, keeping state-transition invariants scattered across five services just because you have a plain DTO raises risk.

### 12.1. Connections to Other Code Smells

| Smell | Data Class-related impact | How to separate during diagnosis |
| --- | --- | --- |
| **Feature Envy** | External service repeatedly reads an entity's fields to apply the same rule | Check whether the rule truly belongs to the entity or another policy |
| **Duplicate Code** | Multiple callers repeat status checks and field updates | Verify identical invariants rather than coincidental rule similarity |
| **Shotgun Surgery** | Changing a transition forces editing controllers, batches, and API handlers | Use change history to confirm scattered edit points |
| **Long Method** | Service method mixes ORM read/write, rule evaluation, and JSON serialization | Separate by intent while preserving side-effect ordering |
| **Large Class** | Putting all pricing, reporting, and notifications into `Invoice` | Avoid bundling independent reasons to change |
| **Primitive Obsession** | `amount: number`, `status: string` lack units and invariants | Use appropriate value objects without breaking API/DB contracts when changing types |

One area of code may exhibit multiple smells, yet they **do not automatically prove each other**. Pinpoint specific risks: who owns the data, where rules are duplicated, and which changes spill across many files.

## 13. Step-by-Step Verification Workflow in Real Projects

To keep a Data Class refactoring from turning into unintended API changes and migrations:

1. **Map inputs and outputs:** every place creating, mutating, serializing, deserializing, and persisting the object. Note APIs, events, caches, ORMs, and file imports/exports if any.
2. **Verify invariants:** with domain experts and tests, determine valid state transitions; distinguish existing bugs from supported behavior.
3. **Capture existing contracts:** V1 JSON fixtures, representative DB rows, error codes, types/nulls/precision, timestamps, enums, versions, and dependent consumers.
4. **Inspect historical data:** check `status` distributions, null timestamps, boundary amounts, date formats, and legacy records; never assume clean data.
5. **Write characterization/contract tests:** guard observable behavior before changes, especially exceptions and each boundary.
6. **Build domain model with factory/restore:** encapsulate only verified invariants; copy mutable state and name behaviors in domain terms.
7. **Write explicit mappers:** API V1 ↔ command/domain; database row ↔ domain; avoid returning entities directly.
8. **Migrate one processing path first:** route writes through methods like `issue()` and check whether event, batch, or admin/import paths still mutate fields directly.
9. **Run tests matching impact scope:** unit, mapper, HTTP contract, persistence integration, and migration/consumer tests when touching public boundaries.
10. **Compare and roll out observably:** compare errors, persisted data, transitions, and payloads; change schemas/versions only with clear requirements and rollout plans.
11. **Re-evaluate the design:** are invariants better protected? Did edit sites decrease? Did mapping introduce needless coupling or bloated DTOs?

If refactoring can impact customers, define **rollback plans** and signals indicating when to roll back before deploying. If the new domain rejects historical data, do not wait for production failures to figure out conversion.

## 14. Post-Change Impact Analysis Exercises

For each scenario, identify **affected boundaries**, **what to verify**, and **appropriate tests/actions**.

### Scenario A — Getters Replacing Public Fields

`InvoiceData` previously had `public status`; refactoring changed it to `private _status` and `get status()`. The frontend previously received JSON from `JSON.stringify(invoice)`.

**Hint:** Risk of breaking the **serialization contract** because enumerable properties differ. Never rely on getters serializing via `JSON.stringify` as public fields. Route responses through `toInvoiceResponseV1()`, test the V1 shape, and audit any remaining direct domain serialization.

### Scenario B — ORM Cannot Load Old Records

`Invoice.restore()` requires `ISSUED` to have a timestamp, yet 3% of historical rows have `issued_at = NULL`.

**Hint:** This is a **legacy persistence and invariant** risk. Investigate why those rows exist; never fill in `NOW()`. Plan migrations, quarantine, or approved legacy-state handling with tests and reconciliation. Tightening invariants may be a new requirement rather than pure refactoring.

### Scenario C — Changing Money Representation

The team replaces `amount_vnd: number` with `MoneyVnd` in the domain, and also changes the V1 response to `{ amount: { value: 250000 } }`.

**Hint:** This is a **breaking API change** if V1 clients expect `amount_vnd`. Keep the V1 mapper emitting whole VND numbers, or design API V2 with a migration path. Test field names/types/units on payloads; never return domain value objects directly.

### Scenario D — ORM Misses State Changes

The domain method `issue()` updates private fields, yet the ORM tracks only public/decorated properties. Unit tests pass, yet the database still saves `DRAFT`.

**Hint:** Run **ORM/driver integration tests** covering flush, reload in a new session, transactions, and dirty tracking. You can use a separate persistence row or configure an appropriate mapper; never open public setters bypassing invariants just to make the ORM work.

### Scenario E — Two Services Transition State Differently

`BillingService` and `ImportService` both update invoices. One forbids `DRAFT → ISSUED` without line items; the other does not check. The team wants to merge both into `Invoice.issue()`.

**Hint:** First ask **the true issuance rule**: are line items required, does import have valid exceptions, and how was legacy data created? Do not pick one implementation arbitrarily and call it refactoring. If they share one invariant, add tests and move that rule to the entity; if they are distinct use cases, consider separate policies/transitions with clear contracts.

### Scenario F — `null` Vanishes in JSON

API V1 always outputs `"issued_at": null` for draft invoices. The new domain uses `undefined` for unissued state and serializes directly to JSON.

**Hint:** `undefined` causes properties to be omitted during JSON stringification, unlike `null`. The V1 serializer must emit fields per contract, with tests for both draft and issued invoices.

### Scenario G — Pure Reporting Read DTO

`RevenueReportRow` has `day` and `totalVnd`, used solely to return summary tables with no mutation behavior or transition invariants.

**Hint:** Insufficient evidence of a Data Class needing fixes. This can be a **valid read model/DTO**. Do not add artificial methods or merge reporting into the invoice entity. Verify report formatting and where revenue calculations live.

### Scenario H — Historical Timestamps with Offsets and Precision

The database stores `2026-12-08T10:20:00+07:00` and some rows have microseconds. The new mapper uses `Date` and `toISOString()`.

**Hint:** Evaluate whether **normalizing to UTC milliseconds** is allowed. `Date` drops sub-millisecond precision and changes offset formatting; if contracts only need the same instant at millisecond precision, the change can be valid once verified. If raw offsets or precision must be preserved, use a different representation or retain raw values; write round-trip tests on real data.

## 15. End-of-Lesson Checklist

- [ ] Confirmed whether the Data Class truly **lacks an invariant owner**, or is a valid DTO/read model/row?
- [ ] Does every state transition/validation moved into the domain have **specifications or tests proving it**?
- [ ] Separated **domain snapshots, API DTOs, and persistence rows** with distinct reasons to change?
- [ ] Do explicit mappers preserve **field names, JSON types, units, enums, and timestamp formats** of active APIs?
- [ ] Distinguished **`null`, missing fields, and `undefined`** per contract?
- [ ] Checked **`number`/SQL BIGINT/DECIMAL**, precision, overflow, and invalid monetary values?
- [ ] Accounted for historical data: legacy enums, missing fields, legacy timestamps, and invariant-violating rows?
- [ ] Does the ORM/driver create, read, flush, and reload domain state properly with the new **constructor, mapping, and change tracking**?
- [ ] Do appropriate unit, persistence round-trip, HTTP contract, and integration tests protect behavior?
- [ ] If changing schemas, is there an **expand–migrate–contract** plan, reader/writer matrix, and data reconciliation?
- [ ] If changing APIs, is there **versioning, consumer migration, and a compatibility plan** instead of silently breaking V1?
- [ ] Did moving methods reduce **Feature Envy/Duplicate Code/Shotgun Surgery** without creating a new **Large Class**?
- [ ] Were **I/O order, errors, transactions, permissions, and side effects** preserved when changing call paths?
- [ ] Verified outcomes by **observable contracts**, rather than merely checking that the new class has more methods?

**Takeaway:** Refactoring a Data Class has value when it places **behavior and invariants back with the data owner**, preventing invalid states and reducing scattered logic. Yet DTOs, SQL rows, and JSON APIs often need to stay pure data structures because they serve **exchange and storage contracts**. Evolve domain designs independently of external contracts, verify with mappers and tests, and perform migrations or versioning only when public data truly needs to change. A good refactoring not only makes domain objects more expressive, but keeps **consumers and historical data working as committed**.
