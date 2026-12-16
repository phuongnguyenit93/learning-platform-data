# Avoiding Untyped Data That Hides Runtime Constraints

A component may accept a JSON object, dictionary, or map and process data without declaring specific types. This approach is flexible, yet easily hides conditions the program actually needs: which fields are required, what type values belong to, which units are used, which states are valid, and which relationships must hold across fields.

When those conditions exist only scattered across conditional statements, type casts, or author assumptions, they become **hidden runtime constraints**. One component sends the string "12", while another expects an integer; one place treats a missing field as a default value, while another treats it as a request to delete data. Source code may compile and the API may accept payloads, yet failures appear only along a specific execution branch or after data has already been saved.

Loose coupling design requires explicit data contracts. Senders and receivers must agree on structure, types, meanings, and validity conditions. This lesson explains how to recognize loosely typed data, surface constraints through data types and schemas, validate at boundaries, protect invariants inside the business domain, and test so invalid data does not spread deep into the system.

## 1. What Does Untyped Data Hide?

A flexible data structure like a dictionary can hold any key-value pair:

~~~python
def reserve_stock(payload):
    sku = payload["sku"]
    quantity = payload["quantity"]
    ...
~~~

The snippet does not reveal what shape payload must have. Readers must infer it from subsequent key accesses and operations. Commonly hidden assumptions include:

- **Structure:** which fields are required, which are optional, and whether extra fields are permitted?
- **Types:** is quantity an integer, decimal, or string? Is active a true boolean or the string "true"?
- **Valid values:** can quantity be zero or negative? Can strings be empty?
- **Semantics:** which currency is an amount denominated in? Is time UTC or local time? Is quantity counted by box or by individual item?
- **Cross-field relationships:** must end_at come after start_at? Does paid status require transaction_id?
- **State and lifecycle:** how do a missing field, null value, empty value, and default value differ?
- **Versioning:** which schema version does the data come from and does the receiver understand that version?
- **Ownership:** which component is permitted to create or modify this field?

Without a contract, each side can invent its own interpretation. That is a source of semantic coupling: components depend on assumptions not expressed in the API.

### 1.1. Example of One Value Having Multiple Interpretations

~~~json
{
  "quantity": "12",
  "active": "false",
  "discount": 15,
  "created_at": "11/12/26"
}
~~~

Looking at the data, we do not know:

- Is quantity a string because of transport formatting or because the business truly uses strings?
- Is active the string "false" or boolean false?
- Is discount 15 percent, 15 basis points, or 15 currency units?
- Is created_at December 11 or November 12? Does it carry a timezone or not?

If each side performs its own casts or interpretations, outcomes can diverge without syntax errors. The contract must clearly define representation and meaning for every field.

### 1.2. Constraints Hidden in Usage

Look at this example:

~~~python
def calculate_total(order):
    return order["unit_price"] * order["quantity"]
~~~

For this function to work properly, it assumes:

- order has the two keys unit_price and quantity;
- both are numbers that can be multiplied;
- they use compatible units;
- price is non-negative and quantity is valid;
- the result has rounding rules appropriate for the currency.

None of these conditions appear in the function signature. A caller passing strings, negative numbers, or a price in another currency can make the function crash or miscalculate.

Explicit data types bring part of the assumptions into the contract. Runtime validation ensures actual data conforms to the contract before entering processing.

## 2. Distinguishing Data Types, Schemas, and Business Constraints

These three concepts are related but do not replace one another.

| Concept | Question Answered | Example |
|---|---|---|
| Data type | What kind is the value? | quantity is an integer |
| Schema | What structure does the data have and which fields may appear? | sku and quantity required; note optional |
| Business constraint | Which values and value combinations have valid meaning? | quantity must be greater than 0; SKU must be sellable |

A schema can specify that quantity is an integer, yet may not know that quantity must be positive. An int type can prevent passing a string in some languages, yet cannot guarantee that the SKU exists or that quantity does not exceed inventory.

A complete data contract usually needs all three:

1. Types and structure so both sides agree on representation.
2. Data validation rules to catch invalid values right at the boundary.
3. Business rules to protect invariants when system state changes.

Do not push every check into the schema or every check onto callers. Shape and format checks usually belong at the data-receiving boundary; business rules and invariants belong to the component owning that concept.

## 3. Signs of Weakly Typed Data

When reviewing source code or APIs, look for these signs:

- Functions accept a generic parameter like dict, map, object, Any, or Record<string, any> even though the data structure is known.
- Multiple places access the same set of keys using handwritten strings.
- Callers must read external documentation outside code to know which fields are required.
- Many casts such as int(value), str(value), or bool(value) are scattered across layers.
- Code checks special values like 0, -1, empty strings, null, or "unknown" without a shared convention.
- The same field has different types or units across modules.
- Data crosses APIs, queues, or files without a schema or version.
- A bug surfaces only when execution reaches a specific field-access branch or operation.
- Related fields are validated separately or not validated at all.

Example:

~~~python
def process_payment(data):
    amount = float(data.get("amount", 0))
    currency = data.get("currency", "USD")
    if data.get("status") == "2":
        ...
~~~

The function independently decides default values, numeric type, currency, and status representation. If another module treats status as an integer or defaults to a different currency, the parties may process the same data differently.

Not every dictionary is bad. Dictionaries fit genuinely flexible data, such as user-defined extension attributes. Yet even when open payload sections are optional, the outer envelope should still have clear types, schemas, and rules.

## 4. Clarifying Data Types in Contracts

### 4.1. Use Specific Types Instead of Generic Types

If a function always needs a SKU code and a positive integer quantity, express them with a command type:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class ReserveStockCommand:
    sku: str
    quantity: int
    request_id: str

def reserve_stock(command: ReserveStockCommand):
    ...
~~~

The type name communicates the data's purpose. IDEs and static analysis tools can help catch passing the wrong structure or accessing nonexistent attributes.

However, type annotations in Python do not automatically validate data at runtime. Callers can still construct objects with invalid values if constructors do not validate. Data coming from JSON, databases, queues, or users must be validated when converting from untrusted form into internal types.

### 4.2. TypedDict and Limits of Static Types

In Python, TypedDict describes dictionary structure for static analysis tools to check:

~~~python
from typing import TypedDict

class ReserveStockPayload(TypedDict):
    sku: str
    quantity: int
    request_id: str
~~~

It helps readers know which keys the dictionary requires. However, TypedDict does not automatically validate JSON received from the network at runtime. A payload with quantity as the string "12" can still enter the program without a validation step.

Similarly, TypeScript interfaces are erased when compiled to JavaScript. They help check TypeScript code during development, yet do not automatically validate JSON received over HTTP or messages read from a queue. External data still needs a schema validator or parsing function at runtime.

Choose tools per language, while keeping the same principle: **static types assist authors; runtime validation protects data-receiving boundaries.**

### 4.3. Value Objects for Concepts with Dedicated Rules

Primitive types are often insufficient to express meaning. str could be an email, SKU, currency code, or identifier; int could be a quantity, age, milliseconds, or percentage.

For concepts with dedicated rules, create a value object:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class PositiveQuantity:
    value: int

    def __post_init__(self):
        if type(self.value) is not int:
            raise TypeError("quantity must be an integer")
        if self.value <= 0:
            raise ValueError("quantity must be greater than zero")
~~~

Once successfully constructed, PositiveQuantity guarantees the value is a positive integer. Functions accepting this type do not need to repeat the same basic check everywhere.

Do not create a dedicated class for every variable. Value objects are helpful when a concept has units, ranges, rules, or meaning that is easily confused and protecting them brings practical value.

### 4.4. Distinguishing Similar Types

Two values with the same primitive type cannot substitute for each other:

- CustomerId and OrderId;
- Money and Percentage;
- Seconds and Milliseconds;
- LocalDate and UtcTimestamp;
- OnHandQuantity and AvailableToSellQuantity.

Dedicated types or specific field names can prevent accidental mix-ups. In Python, NewType helps distinguish them during static analysis without adding runtime checks:

~~~python
from typing import NewType

CustomerId = NewType("CustomerId", str)
OrderId = NewType("OrderId", str)
~~~

If runtime protection is needed, use a value object with a validating constructor or a parsing function returning a domain type. Do not assume NewType automatically validates string format or validity.

## 5. Validating Data at Boundaries

External data should not yet be treated as valid domain data. It may come from:

- HTTP requests or RPC;
- message brokers and events;
- CSV, JSON, or config files;
- legacy databases or records imported from other systems;
- plugins, SDKs, or partner services;
- forms and user-entered input.

Each source may have wrong types, missing fields, different units, or carry an older schema version. Validate when data crosses the boundary into the application.

### 5.1. Converting Raw Data into Validated Types

Example of a Python parser:

~~~python
from dataclasses import dataclass

class InvalidPayloadError(ValueError):
    pass

@dataclass(frozen=True)
class ReserveStockCommand:
    sku: str
    quantity: int
    request_id: str

def parse_reserve_stock(payload: object) -> ReserveStockCommand:
    if not isinstance(payload, dict):
        raise InvalidPayloadError("payload must be an object")

    required = {"sku", "quantity", "request_id"}
    missing = required - payload.keys()
    if missing:
        raise InvalidPayloadError(
            f"missing required fields: {sorted(missing)}"
        )

    sku = payload["sku"]
    quantity = payload["quantity"]
    request_id = payload["request_id"]

    if not isinstance(sku, str) or not sku.strip():
        raise InvalidPayloadError("sku must be a non-empty string")
    if type(quantity) is not int or quantity <= 0:
        raise InvalidPayloadError(
            "quantity must be a positive integer"
        )
    if not isinstance(request_id, str) or not request_id.strip():
        raise InvalidPayloadError(
            "request_id must be a non-empty string"
        )

    return ReserveStockCommand(
        sku=sku.strip(),
        quantity=quantity,
        request_id=request_id.strip(),
    )
~~~

This parser clarifies structure and basic formatting constraints. Using type(quantity) is int is intentional because in Python, bool is a subclass of int; isinstance(True, int) returns True. If an API requires a JSON integer, a boolean should not be accepted as a quantity.

After parsing, the application layer can accept ReserveStockCommand instead of an arbitrary dictionary. The parser cannot verify on its own whether the SKU exists or has stock; that is a rule Inventory must check against current state.

### 5.2. Distinguishing Format Errors from Business Errors

These error kinds occur at different points:

| Error Type | Example | Appropriate Checking Location |
|---|---|---|
| Format / structure | Missing sku, quantity is a string, malformed timestamp | Parser or API boundary |
| Domain value | Negative quantity, unsupported currency | Value object or domain model |
| State-dependent rule | Nonexistent SKU, cancelled order, insufficient stock | Component owning data and rules |
| Concurrency conflict | Stale version, resource just modified | Owner on write, transaction, or concurrency control |
| Infrastructure | Database timeout, external service unavailable | Adapter and appropriate error handler |

Do not return a generic "invalid data" error for every situation. The caller may need to fix the payload, prompt the user to choose again, retry later, or query current state. Clear error categorization keeps callers from guessing.

### 5.3. Validate Once at the Boundary, Protect Invariants Inside the Domain

There is no need to re-validate every field in every function once data has been converted into a valid type and cannot be mutated arbitrarily. However, the domain must still protect its invariants when executing behavior.

For example:

- the parser checks that JSON has sku as a string and quantity as a positive integer;
- Inventory confirms the SKU exists and has sufficient available stock;
- the write operation ensures checking and updating execute atomically.

These are three distinct layers of protection. Parser validation does not replace business rules; pre-write business checks do not replace concurrency control.

## 6. Cross-Field Constraints

A field may have the right type and individual range, yet the whole object remains invalid.

### 6.1. Relational Constraints

Example of an appointment:

~~~json
{
  "start_at": "2026-12-11T10:00:00Z",
  "end_at": "2026-12-11T09:30:00Z"
}
~~~

Both fields may be valid timestamps, yet end_at precedes start_at. The contract must enforce:

\[
end\_at > start\_at
\]

Value object example:

~~~python
from dataclasses import dataclass
from datetime import datetime

@dataclass(frozen=True)
class TimeRange:
    start_at: datetime
    end_at: datetime

    def __post_init__(self):
        if self.start_at.tzinfo is None or self.end_at.tzinfo is None:
            raise ValueError("timestamps must include a timezone")
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
~~~

The condition between the two fields is placed close to the concept it protects, instead of leaving every caller to compare them manually.

### 6.2. State-Dependent Constraints

For example, a payment may have the following statuses:

- PENDING: awaiting processing;
- CAPTURED: funds captured and must have a transaction ID;
- DECLINED: rejected and may have a reason code;
- CANCELLED: cancelled and must not continue capturing funds.

A generic structure with many nullable fields can represent nonsensical combinations:

~~~json
{
  "status": "captured",
  "transaction_id": null,
  "decline_reason": "insufficient_funds"
}
~~~

The schema must constrain the relationship between status and related fields. A discriminated union can represent valid cases:

~~~typescript
type PaymentResult =
  | {
      status: "captured";
      transactionId: string;
    }
  | {
      status: "declined";
      reasonCode: string;
    }
  | {
      status: "pending";
      retryAfterSeconds?: number;
    }
  | {
      status: "cancelled";
    };
~~~

This type helps TypeScript tooling catch some invalid combinations while writing code. JSON data received over the network still needs runtime validation to confirm exactly one branch and its corresponding fields.

### 6.3. Null, Missing Fields, and Empty Values

The following three states can carry different meanings:

- **Missing field:** caller did not provide a value or did not request changing the field.
- **null:** caller explicitly indicates no value or wants to clear the value, depending on the contract.
- **Empty value:** caller sent a present but empty value, such as string "" or list [].

For PATCH, clearly document the differences:

| Payload | Example Interpretation |
|---|---|
| {} | Change no fields |
| {"nickname": null} | Clear nickname if permitted by contract |
| {"nickname": ""} | Assign empty string if empty string is valid; otherwise reject |
| {"nickname": "An"} | Set nickname to An |

If a parser uses payload.get("nickname"), it may fail to distinguish an absent field from a field set to null. Use key-presence checks or a dedicated representation type for update operations.

## 7. Using Schemas to Publish Data Contracts

When data crosses module or service boundaries, schemas help parties agree on structure and basic conditions.

### 7.1. JSON Schemas

An illustrative JSON Schema:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["sku", "quantity", "request_id"],
  "properties": {
    "sku": {
      "type": "string",
      "minLength": 1
    },
    "quantity": {
      "type": "integer",
      "minimum": 1
    },
    "request_id": {
      "type": "string",
      "minLength": 1
    }
  }
}
~~~

The schema above describes required fields, types, bounds, and a policy against extra fields. additionalProperties: false can be useful for rejecting misspelled payloads or unsupported fields. However, for APIs that need compatible evolution, unknown-field policies must be chosen intentionally; rejecting every new field can make it hard for older clients to interact with newer servers.

JSON Schema can validate structure and certain constraints. Rules requiring querying system state, authorization, or coordinating multiple records must still be checked in the owning component.

### 7.2. Schemas in OpenAPI and Messages

OpenAPI can describe HTTP API requests, responses, data types, required fields, and status codes. Message broker schemas can describe events, versions, and compatibility rules.

Schemas should be managed contracts verified in the development workflow. If documentation says quantity is an integer while code accepts arbitrary strings, the contract and implementation have drifted. Contract tests help catch this discrepancy.

### 7.3. Static Types Do Not Replace Runtime Validation

Tools can help check types during development:

- TypeScript compiler;
- Python type checkers such as mypy or pyright;
- compilers for Java, C#, or Kotlin;
- schema code generation.

Yet data from networks, files, or databases may not obey the types expected by source code. TypeScript interfaces are erased at runtime; Python annotations do not self-validate; code generated from schemas also needs to validate actual data at boundaries.

Treat type checkers and runtime validators as two complementary layers: one catches errors in source code, the other validates actual data entering the program.

## 8. Avoiding Casts and Defaults That Mask Errors

Certain coding styles make invalid data appear valid.

### 8.1. Silent Type Casting

~~~python
quantity = int(payload.get("quantity", 0))
~~~

This can hide:

- a missing field being turned into 0;
- the string "12" being accepted even though the contract requires a JSON integer;
- a float 12.8 having its fractional part truncated;
- a boolean being treated as an integer in certain checks;
- an invalid string raising an unclassified error.

Validate types before converting and convert only when permitted by the contract. If an API accepts numeric strings, documentation must clarify formatting and how whitespace, decimal points, negative signs, and bounds are handled.

### 8.2. Defaults Masking Required Fields

~~~python
currency = payload.get("currency", "USD")
~~~

If currency is a required field, a default value can cause missing data to be misinterpreted as USD. If a default is genuinely part of the contract, publish it clearly and apply it consistently. Otherwise, reject missing data.

### 8.3. Booleans from Strings

In Python:

~~~python
bool("false")  # True
~~~

Direct casting can invert the data's meaning. Require actual booleans or use a parser with strict, documented rules for the input format.

### 8.4. Special Values Instead of Explicit States

Do not use -1 to mean not found, 0 to mean undetermined, or empty strings to mean no data yet if those values are also valid in the domain.

Use a result type, enum, or dedicated status field to distinguish them:

~~~python
from dataclasses import dataclass
from enum import Enum

class LookupStatus(Enum):
    FOUND = "found"
    NOT_FOUND = "not_found"

@dataclass(frozen=True)
class StockLookup:
    status: LookupStatus
    quantity: int | None
~~~

The contract must define when quantity has a value and when it must be None. Representing state explicitly prevents callers from guessing via sentinel values.

## 9. Data Types Must Express Units and Meaning

An int type does not say whether a value is a quantity, seconds, or a status code. A float type does not say whether it is money, a percentage, or a ratio.

### 9.1. Currency

Do not pass only a bare monetary number:

~~~json
{
  "amount": 100
}
~~~

The contract must specify currency and precision rules:

~~~json
{
  "amount": "100.00",
  "currency": "USD"
}
~~~

Using decimal strings in JSON can avoid precision loss when runtimes represent binary floating-point numbers. The contract must define format, decimal places, rounding rules, and valid currency codes. Do not assume all currencies share the same number of decimal places.

### 9.2. Time

The string 11/12/26 is ambiguous between day/month and month/day formats. Time data should use an agreed format, including a timezone when representing a point in time:

~~~json
{
  "created_at": "2026-12-11T09:30:00Z"
}
~~~

The contract must also distinguish calendar dates, absolute instants, and local times. A birth date is not a timestamp; an appointment at 9 AM local time needs a timezone. Clear data types prevent inaccurate implicit conversions.

### 9.3. Units of Measurement

Include units in names or data types:

- timeout_ms;
- distance_km;
- weight_kg;
- discount_percent;
- quantity_in_items.

If multiple units can appear, pass the unit as part of the value type and validate conversions. Do not leave each side to guess.

## 10. Versioning and Data Compatibility

When schemas change, senders and receivers may be deployed at different times. Contracts must define how old and new data are handled.

### 10.1. Adding Fields and Unknown Fields

Adding an optional field is usually less risky than changing an existing field's meaning, yet you still need to know whether clients ignore unknown fields or reject the payload.

For inbound data:

- rejecting unknown fields helps catch typos and invalid payloads;
- ignoring unknown fields can help old clients stay compatible with new servers;
- preserving unknown fields may be necessary for gateways or data-forwarding tools.

There is no single policy for every system. Choose based on the receiver's role and state it clearly in the contract.

### 10.2. Changing Field Types or Meanings

Changing quantity from integer to string, changing units from item to box, or changing status from a small enum set to arbitrary values can all break callers.

Semantic changes are dangerous even when types do not change. If available_quantity previously meant quantity after subtracting reservations but now means total physical quantity, consumers can miscalculate without any type error.

When making incompatible changes:

1. Publish a new schema or version.
2. Identify consumers and how they use the old field.
3. Support conversion for a transition period if needed.
4. Migrate callers and test against the new contract.
5. Deprecate the old version according to the announced schedule.

### 10.3. Event Versioning

Messages in a queue can outlive a producer's deployed version. Consumers need to know how to handle old schemas, new schemas, and unknown fields. You can use a schema_version field, schema registry subject/version, or versioned event names according to system conventions.

Do not simply add a version without defining a compatibility policy. The contract must state which consumers support which versions, which fields are required, and how unrecognized data is handled.

## 11. Testing Data Constraints

Tests must verify both valid and invalid data. Testing only one valid payload does not prove the boundary is protected.

| Test Type | What to Verify | Example |
|---|---|---|
| Parser/schema test | Structure, types, and required fields | Reject missing SKU or string quantity |
| Value object test | Value constraints | PositiveQuantity rejects 0 and negative numbers |
| Domain test | State-dependent invariants | Do not reserve beyond available stock |
| Contract test | Producer and consumer agree on the same schema | Event has right types, version, and semantics |
| Compatibility test | Old-version data is handled per policy | Consumer reads v1 events during transition |
| Property-based test | Diverse values and boundary combinations | For all valid quantities, never create a negative reservation |
| Fuzz/robustness test | Abnormal data does not crash the system unexpectedly | Wrong-type payload, unknown fields, or oversized strings |

Example parser test:

~~~python
import pytest

def test_reserve_payload_rejects_string_quantity():
    payload = {
        "sku": "BOOK-01",
        "quantity": "12",
        "request_id": "req-1",
    }

    with pytest.raises(InvalidPayloadError):
        parse_reserve_stock(payload)

def test_reserve_payload_rejects_boolean_quantity():
    payload = {
        "sku": "BOOK-01",
        "quantity": True,
        "request_id": "req-1",
    }

    with pytest.raises(InvalidPayloadError):
        parse_reserve_stock(payload)
~~~

This example verifies that the parser does not silently accept numeric strings or booleans as quantities. In real projects, test missing fields, null, boundary values, unknown fields, and old-version data as well.

### 11.1. Testing Cross-Field Relationships

For a type like TimeRange, tests should cover:

- start time before end time;
- equal start and end times;
- end time earlier than start time;
- missing timezone;
- two values with different timezones representing the same instant.

Relational testing catches data combinations that per-field checks miss.

### 11.2. Contract Testing Between Parties

If Inventory publishes the ReserveStockCommand schema, Checkout should have tests confirming the payloads it sends conform to the schema. Inventory must also test that its parser and implementation adhere to the published schema.

Contract tests are especially useful when two components are developed or deployed independently. They detect drift between documentation, producers, and consumers before bugs appear at runtime.

## 12. Avoiding Overuse of Types and Schemas

Clarifying data types does not mean creating a class for every dictionary or re-checking every field at every layer.

### 12.1. When Dictionaries Remain Appropriate

Dictionaries or maps can be appropriate when:

- the key set is genuinely open and user-defined;
- data is metadata or extensions that do not affect core invariants;
- the program is manipulating a temporary internal structure;
- schemas vary flexibly under a defined plugin contract.

Even when content is flexible, keep the envelope strongly typed:

~~~python
from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class PluginEvent:
    event_type: str
    schema_version: int
    plugin_id: str
    attributes: dict[str, Any]
~~~

In this example, attributes can be extensible, while event_type, schema_version, and plugin_id still have concrete contracts. Each event type needs its own parser or schema if attributes has a known structure.

### 12.2. Avoid Redundant Repeated Checks

If a parser has created an immutable type and constructors protect basic constraints, there is no need to repeat the same checks in every function. Place checks near the boundary or state they protect.

However, data fetched from legacy databases or caches may have been written before new rules existed. When reading stored data, consider validation or migration rather than assuming every record is valid just because it sits in the database.

### 12.3. Do Not Use Static Types to Pretend Data Is Valid

Forcing a value to a type via cast or annotation does not validate it. For example, cast(ReserveStockCommand, payload) in Python only guides the type checker; it does not construct objects or check fields.

Use a real parser to convert raw data into domain types. Conversion must be able to fail clearly when data is invalid.

## 13. Process for Designing Explicitly Typed Data Contracts

When creating APIs or exchanging data between components, follow these steps:

1. **List data:** identify fields, types, units, meanings, and sending sources.
2. **Distinguish states:** required, optional, nullable, defaulted, and read-only fields.
3. **Identify constraints:** value bounds, formats, cross-field relationships, and state-dependent conditions.
4. **Choose representations:** concrete types, commands, DTOs, value objects, enums, or schemas.
5. **Validate at boundaries:** parse untrusted data before passing into domain logic.
6. **Protect invariants:** the owning component validates rules depending on state and current data.
7. **Define errors:** distinguish invalid data, business violations, conflicts, and infrastructure errors.
8. **Manage versions:** specify unknown fields, new fields, and incompatible changes.
9. **Test:** test valid payloads, invalid payloads, boundary values, and producer/consumer interactions.

Not every constraint belongs in a single schema. Schemas describe structure and format; the domain protects meaning and invariants; storage layers protect consistency on write. Place each rule where it has sufficient information and authority to enforce it.

## 14. Review Checklist

Before accepting an API or data flow, ask:

- [ ] Is data structure described by an explicit type or schema?
- [ ] Are required, optional, nullable, and default fields distinguished?
- [ ] Do data types reflect exact meanings and units?
- [ ] Are special values and states represented explicitly?
- [ ] Are cross-field constraints checked?
- [ ] Is external data validated at the runtime boundary?
- [ ] Are static types being confused with runtime validation?
- [ ] Are callers casting or interpreting payloads independently?
- [ ] Does the owning component protect state-dependent invariants?
- [ ] Do schemas and versions have clear compatibility policies?
- [ ] Do tests include wrong-type data, missing fields, and boundary values?
- [ ] Do producers and consumers share contract tests?

## 15. Remember

- Weakly typed data often hides structure, types, units, states, and cross-field relationships.
- Data types, schemas, and business constraints are different layers of a contract.
- Static type annotations and interfaces aid development but do not automatically validate data received at runtime.
- Boundary parsers convert raw data into validated types; owning components continue protecting business invariants.
- Value Objects, enums, commands, and discriminated state types help eliminate ambiguous data combinations.
- Distinguish missing fields, null, and empty values; do not use casts or defaults to hide invalid data.
- Schema versions and contract tests allow producers and consumers to evolve while still interpreting data under the same contract.

When data constraints are expressed clearly and checked at the right boundaries, components can collaborate on a reliable contract. Structural or implementation changes are then far less likely to produce bugs that surface only at runtime.
