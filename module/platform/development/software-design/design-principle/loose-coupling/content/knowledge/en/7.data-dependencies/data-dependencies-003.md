# Evaluating Primitive Parameters, Value Objects, and DTOs by Contract Semantics

## Learning Objectives

After this lesson, you will be able to:

- Distinguish primitive parameters, value objects, and DTOs by their roles in collaboration contracts.
- Recognize primitive obsession and bugs caused by data types that do not fully express meaning.
- Design value objects to represent business values along with their validation rules.
- Use DTOs as interchange structures at API or message boundaries without exposing internal models.
- Choose appropriate data types and mapping strategies to reduce coupling between components.

## 1. Data Types Are Also Part of the Contract

When one component calls another, the contract does not consist solely of method names. The data types of parameters and results also express the operation's meaning, value bounds, and how both sides understand the data.

Consider a money transfer function:

```ts
function transfer(
  from: string,
  to: string,
  amount: number,
  currency: string,
): Promise<void>;
```

This signature states that the function accepts four values, but does not clearly express:

- Are `from` and `to` account IDs, customer names, or some other addresses?
- Are the two accounts allowed to be the same?
- Can `amount` be negative or zero?
- Which currency unit does `number` represent and how many decimal places can it have?
- Is `currency` an ISO 4217 code or an arbitrary string?
- Can the operation fail because an account does not exist, lacks funds, or violates a limit?

If components only exchange primitive types such as `string`, `number`, and `boolean`, many important assumptions may reside in scattered documentation or be duplicated in code. When an assumption changes, every caller must know and update accordingly.

Three common representations are:

- **Primitive parameter:** uses basic types like strings, numbers, booleans, or timestamps to pass data.
- **Value object:** represents a concept by its value, typically immutable and self-protecting its validity conditions.
- **DTO (Data Transfer Object):** a data structure dedicated to transferring information across a boundary, such as an API, message, process, or application layer.

There is no single right choice for every case. What matters is whether the data type accurately conveys the meaning agreed upon by both sides, and whether it introduces unnecessary dependencies on the other side's details.

## 2. Primitive Parameters: Simple but Limited

Primitive types are well-suited for simple, local data with few rules. A function that adds two numbers or checks a boolean flag does not need a dedicated value object. Primitives are also often a natural choice at communication boundaries where data is encoded as strings, numbers, or booleans.

Problems arise when a primitive value represents a business concept with its own rules that are not expressed in the type.

### 2.1. Primitive Obsession

Primitive obsession is the tendency to overuse primitive types to represent concepts that have distinct meaning. For example, `customerId`, `orderId`, and `invoiceId` are all `string`; `amount`, `taxRate`, and `quantity` are all `number`.

This can cause:

1. **Confusion between values of the same type:** passing `orderId` where `customerId` is expected still compiles.
2. **Repeated validation:** every caller independently checks for empty strings, negative numbers, formats, or limits.
3. **Ambiguous meaning:** a `number` could be dollars, cents, percentages, quantities, or milliseconds.
4. **Invariants without an owner:** many places can construct invalid values and hope downstream components validate them.
5. **Weak contracts:** the signature does not tell readers what conditions a value must satisfy.

For instance, if a system stores money as a floating-point `number`, calculations can produce binary rounding errors. `0.1 + 0.2` does not necessarily equal exact `0.3` in floating-point representation. For currency, you must define the exact unit and representation, typically an integer in the smallest unit or an appropriate decimal type.

### 2.2. Naming Parameters Does Not Solve Everything

A `number` named `amountInVnd` is clearer than `amount`, yet it still does not prevent negative numbers, excessively large values, or wrong units from being passed in. Good names help human readers, while types and validation rules help the system enforce the contract.

In TypeScript, branded types can be used to distinguish certain identifiers:

```ts
type CustomerId = string & { readonly __brand: "CustomerId" };
type OrderId = string & { readonly __brand: "OrderId" };

declare function loadOrder(id: OrderId): Promise<Order>;
```

Both types are still represented as strings at runtime, but the compiler can prevent accidentally passing `CustomerId` where `OrderId` is expected if values are created via controlled constructors or validation functions.

Branded types do not replace runtime validation. Data arriving from HTTP, files, or messages must still be checked before being trusted. Casting directly with `as OrderId` does not prove the input string is valid.

## 3. Value Objects: Packaging Meaning and Rules into Values

A value object represents a concept defined by its value rather than by a separate identity. Two value objects with the same value according to their comparison rules are considered equivalent.

Examples:

- `Money` consists of an amount and a currency unit.
- `EmailAddress` is an email address validated against system policy.
- `DateRange` is a time interval with valid start and end dates.
- `Percentage` is a ratio within an allowed range.
- `PostalAddress` is an address with its own structure and normalization rules.

A good value object typically has these traits:

- **Clear meaning:** the type name reflects the business concept.
- **Immutability:** once created, the value cannot be silently altered.
- **Self-protection:** constructors or factories validate its invariants.
- **Value-based equality:** comparison is defined by meaning, not by object reference in memory.
- **Related behavior:** can contain valid operations on that value itself.

### 3.1. Money Value Object Example

```ts
type CurrencyCode = "USD" | "EUR";

class Money {
  private constructor(
    readonly minorUnits: bigint,
    readonly currency: CurrencyCode,
  ) {}

  static create(minorUnits: bigint, currency: CurrencyCode): Money {
    if (minorUnits < 0n) {
      throw new Error("Money cannot be negative");
    }
    return new Money(minorUnits, currency);
  }

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new Error("Cannot add different currencies");
    }
    return Money.create(this.minorUnits + other.minorUnits, this.currency);
  }

  equals(other: Money): boolean {
    return this.minorUnits === other.minorUnits &&
      this.currency === other.currency;
  }
}
```

This example uses integers in the smallest unit to avoid floating-point errors. Selecting the smallest unit must follow the rules of each currency; not every currency has the same number of decimal places. The example also assumes `Money` does not allow negative amounts. An accounting system might need negative numbers for adjustments or reversing entries, in which case rules must be designed to fit the business domain.

When a caller receives `Money`, it does not have to guess whether `125500` is VND, cents, or USD. Units and valid addition are expressed in the contract.

### 3.2. Value Objects Reduce Parameter Mix-Up Bugs

Instead of:

```ts
declare function transfer(from: string, to: string, amount: number): Promise<void>;
```

You can define:

```ts
type AccountId = string & { readonly __brand: "AccountId" };

type TransferRequest = {
  from: AccountId;
  to: AccountId;
  amount: Money;
};

declare function transfer(request: TransferRequest): Promise<void>;
```

Now the contract clearly shows two account identifiers and a monetary value. Conditions such as whether the two accounts must differ, whether the source account can transfer funds, or whether balance is sufficient still belong to the money transfer business rules; do not cram all those rules into `Money` or identifier types.

### 3.3. Do Not Turn Every String into a Value Object

Creating a dedicated type for every value increases the number of concepts and conversion overhead. A string used only internally, with no distinct rules or meaning, can stay a `string`. Favor value objects when a concept has significant formatting, invariants, behavior, or confusion risk.

Value objects should also not become holders of external services or state with its own lifecycle. If an object needs a stable identity, changes over time, or is managed through a repository, it may be an entity or aggregate rather than a pure value object.

## 4. DTOs: Structures Dedicated to Transferring Data Across Boundaries

A DTO is a data object used to transfer information between two sides. DTOs typically have simple structures, serialize easily, and do not own complex business rules.

DTOs commonly appear at:

- HTTP API requests and responses.
- Messages sent via queues or event buses.
- Data exchanged between processes or systems.
- Query results optimized for a screen or task.
- Boundaries between layers when separating the communication model from the domain model.

Example of an API request:

```ts
type CreateTransferRequestDto = {
  sourceAccountId: string;
  destinationAccountId: string;
  amount: string;
  currency: string;
  reference?: string;
};
```

A DTO using a string for `amount` can be convenient for transferring exact decimal numbers over JSON. However, the string `"12.50"` still needs to be parsed and validated before becoming `Money`. A DTO describes the shape of data on the wire; it does not automatically guarantee that the value is valid in business terms.

### 4.1. A DTO Is Not a Domain Model

DTOs and domain models serve different purposes:

| Aspect | DTO | Value Object / Domain Model |
| --- | --- | --- |
| Purpose | Exchange data across a boundary. | Represent business concepts and rules. |
| Structure | Usually flat, easy to serialize, and schema-compatible. | Can contain rich types, invariants, and behavior. |
| Validation | Checks shape, types, and protocol constraints. | Protects domain invariants and semantics. |
| Lifecycle | Tied to a request, response, or message. | Follows the business lifecycle of the object. |
| Change drivers | Can change with API versions or consumers. | Changes with internal models and rules. |

If DTOs are used as domain objects everywhere, wire structures can leak deep into business logic. When the API renames a field or adds metadata, the domain is affected even though the business concept has not changed.

Conversely, exposing internal value objects directly in responses can couple public APIs to how the domain is organized. There should be a mapping step at the boundary so both models can evolve independently according to their own needs.

### 4.2. DTOs Can Be Designed Around Consumer Needs

It is not necessary to use the same DTO for every operation. `CreateTransferRequestDto`, `TransferDetailsResponseDto`, and `TransferListItemDto` can differ because they serve different jobs.

A response DTO for a list might contain only the data needed for display:

```ts
type TransferListItemDto = {
  id: string;
  createdAt: string;
  amount: string;
  currency: string;
  status: "pending" | "completed" | "rejected";
};
```

A details DTO might additionally include sender, recipient, and reference code. Creating separate DTOs makes sense when it clarifies the contract or avoids sending unnecessary data. However, do not create a separate type for every screen if the structures and semantics are genuinely identical; consider reusing them without losing meaning.

## 5. Mapping Between DTOs and Value Objects at Boundaries

When data crosses an API, it needs to be converted from transport form to domain types. Mapping is where validation, normalization, and semantic conversion take place.

Example:

```ts
type CreateTransferRequestDto = {
  sourceAccountId: string;
  destinationAccountId: string;
  amount: string;
  currency: string;
};

function parseAccountId(raw: string): AccountId {
  if (!/^acct_[a-zA-Z0-9]+$/.test(raw)) {
    throw new Error("Invalid account id");
  }
  return raw as AccountId;
}

function parseMoney(amountText: string, currencyText: string): Money {
  if (!/^\d+(\.\d{1,2})?$/.test(amountText)) {
    throw new Error("Invalid amount format");
  }

  const currency = currencyText as CurrencyCode;
  if (!["USD", "EUR"].includes(currency)) {
    throw new Error("Unsupported currency");
  }

  const [whole, fraction = ""] = amountText.split(".");
  const minorUnits = BigInt(whole) * 100n + BigInt(fraction.padEnd(2, "0"));
  return Money.create(minorUnits, currency);
}

function toTransferCommand(dto: CreateTransferRequestDto): TransferRequest {
  return {
    from: parseAccountId(dto.sourceAccountId),
    to: parseAccountId(dto.destinationAccountId),
    amount: parseMoney(dto.amount, dto.currency),
  };
}
```

This is an illustrative example only for USD and EUR, with two decimal places. A real system must look up unit rules by currency, handle exact decimals, and define a rounding policy; two decimal places cannot be assumed by default for all currencies. Do not use type casts to bypass validation; data from the network is always untrusted until verified.

General processing flow:

```mermaid
flowchart LR
    C[Consumer] -->|JSON request| D[Request DTO]
    D --> V[Validate and map]
    V --> M[Value objects / domain command]
    M --> U[Transfer money use case]
    U --> R[Domain result]
    R --> O[Response DTO]
    O --> C
```

This boundary keeps the domain working with meaningful concepts while the API continues using structures suited to the protocol and consumers.

## 6. How Do Primitive Parameters, Parameter Objects, and Value Objects Differ?

These options can appear in the same API, yet solve different problems.

| Option | When to Use | What It Solves | Limitations |
| --- | --- | --- | --- |
| Primitive parameter | Simple values with no distinct rules or used only locally. | Easy to understand, fewer layers, and low overhead. | Cannot fully express meaning, units, or invariants. |
| Parameter object | An operation has multiple related parameters or needs to group inputs. | Reduces long signatures, avoids ordering mistakes, and helps extend calls. | If it merely bundles primitives into an object, meaning and validation can still be weak. |
| Value object | A value has domain meaning, validity rules, or dedicated behavior. | Encapsulates meaning, invariants, and valid operations. | Carries type creation, mapping, and management overhead if overused. |
| DTO | Data crossing a boundary or needing a dedicated communication schema. | Stabilizes interchange shape and separates wire contracts from internals. | Should not become a place for executing business rules. |

For example, `TransferRequest` is a parameter object that groups the inputs of a transfer command. Its `from` and `to` fields can use `AccountId`, and `amount` uses `Money`. If the request comes from HTTP, `CreateTransferRequestDto` is a separate DTO with strings and fields matching the public schema.

## 7. Evaluating by Contract Semantics

When reviewing a parameter or data type, evaluate what both sides are committing to each other.

### 7.1. Does the Type Name Express the Right Concept?

`string` only describes representation. `CustomerId` communicates meaning. `EmailAddress` indicates a value with its own format and rules. `Money` indicates that an amount is always bound to a currency unit.

Type names should reflect the business language shared between caller and provider. Avoid overly technical names like `StringWrapper1` or overly generic names like `DataObject`.

### 7.2. Does the Type Protect Invariants?

If `Percentage` must always be between 0 and 100, its factory should enforce that condition. If callers can construct `Percentage` with any number, the new type merely renames `number`.

Do not put every rule inside a value object. `Money` can protect currency and same-unit addition; whether an account has sufficient balance to transfer belongs to the use case or aggregate managing accounts.

### 7.3. Does the Type Expose Internal Models?

If an API directly returns domain entities or internal value objects, consumers may become coupled to how the domain organizes data. If the domain accepts web framework DTOs, business logic becomes coupled to protocol details.

Use DTOs at boundaries and map to internal models. Only share types between modules when it is an intentional, stable, and clearly owned contract.

### 7.4. Do Both Sides Share the Same Understanding of Null and Missing Values?

In JSON, a field can be:

- Absent.
- Present with value `null`.
- Present with an empty string or number 0.
- Present with a valid value.

These states do not necessarily mean the same thing. For instance, an absent `middleName` field might mean the consumer did not send the information; `null` might mean clearing the current value in an update command. The contract must define this clearly so the provider does not make arbitrary assumptions.

### 7.5. Is the Type Stable When Implementations Change?

If the provider changes its database or framework, must consumers change their data types? If a DTO depends on ORM column names or an internal value object is exported directly to the API, the boundary may not be separated enough.

## 8. Common Mistakes

**Using primitives for concepts with their own rules.** Multiple classes validate `email`, `money`, or `accountId` independently, causing duplicated and inconsistent rules. Consider a value object when rules belong to the value itself.

**Creating value objects for every primitive.** A new type without meaning, invariants, or behavior only increases concept count. Use primitive types when they are clear enough and have no rules to protect.

**Using DTOs throughout the domain.** The domain becomes bound to API or message schemas. Map DTOs at boundaries when the two models have different purposes and lifecycles.

**Returning domain entities directly via APIs.** Consumers become coupled to internal structures and lifecycles; they may inadvertently receive fields that should not be public. Use response DTOs tailored to consumer needs.

**Confusing parameter objects with value objects.** Grouping multiple fields into an object makes signatures easier to read, but does not automatically provide invariants or domain semantics. A `TransferRequest` can hold value objects and have its own rules at the use-case level.

**Trusting DTO data because TypeScript types are declared.** Static types do not validate JSON at runtime. Input data must be parsed and validated before creating value objects or domain commands.

**Sharing one DTO for every consumer.** Different consumers may have different data needs, access permissions, and lifecycles. Reuse only when semantics are genuinely identical, not merely because field names happen to match.

## 9. Testing Contracts and Mapping

Data types should be tested where they establish commitments.

| Test | What Is Verified | Example |
| --- | --- | --- |
| Value object test | Constructor/factory enforces rules and operations have correct semantics. | `Money` rejects unsupported currencies and refuses to add two different currencies. |
| DTO validation test | Valid payloads are accepted; malformed payloads are clearly rejected. | Negative `amount`, missing currency, or malformed account ID. |
| Mapping test | Conversions between DTO and domain preserve exact meaning. | Money string `"12.50"` becomes the right minor units and currency. |
| Contract test | Requests/responses adhere to published schemas and semantics. | Consumers receive expected status codes, required fields, and nullability rules. |
| Use case test | Business rules use value objects properly. | Transfer rejects identical source and destination accounts or insufficient balance. |

Do not merely check that the mapper throws no errors. Verify mapped output values, edge cases, and rejected inputs. For APIs used by multiple consumers, contract tests help detect schema or semantic changes before release.

## 10. Process for Choosing Data Types for a Contract

When designing a new API, function, or message, you can follow this sequence:

1. **Identify concepts:** what does each parameter represent in business language?
2. **Identify boundaries:** is the data used only internally or does it cross an API, message, or another module?
3. **List invariants:** does the value have a format, unit, valid range, or dedicated operations?
4. **Choose types:** use primitives for simple values, value objects for domain concepts with rules, DTOs for transport structures, and parameter objects to group related inputs.
5. **Define nullability:** distinguish required fields, optional fields, `null`, and default values.
6. **Map at boundaries:** validate external data before converting to domain types; create response DTOs when returning data externally.
7. **Test commitments:** verify invariants, mappings, schemas, and behavior relied upon by callers.
8. **Simulate a change:** change an API schema or domain structure and see which components must be edited. If the change spreads widely, revisit data types and contract ownership.

## 11. Review Checklist

- Do parameter names and types express the exact concepts callers pass?
- Are multiple primitives representing different concepts easily confused with one another?
- Do value objects protect invariants and have behavior appropriate to the value?
- Do DTOs serve the right protocol and consumer with only the needed fields?
- Are DTOs used deep inside the domain or are domain entities exposed directly in APIs?
- Is external data validated at runtime before creating domain types?
- Are nullability rules, missing fields, units, and formats clear in the contract?
- Is mapping centralized at boundaries and covered by tests?
- Do data types expose implementation details that consumers do not need to know?
- Can a schema or domain change be contained within the owning module?

Primitive parameters, value objects, and DTOs serve different purposes in collaboration contracts. Primitives keep simple data simple; value objects clarify meaning and protect value rules; DTOs describe the shape of data exchanged across boundaries. By choosing the right types and mapping clearly between models, components understand each other's commitments without having to depend on each other's internal structures.
