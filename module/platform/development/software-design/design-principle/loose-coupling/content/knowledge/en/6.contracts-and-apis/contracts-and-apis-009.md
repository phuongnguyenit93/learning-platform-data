# Explicitly Specifying Null Rules, Default Values, and Invalid Data

This lesson belongs to the `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING` module, in the **Contracts and APIs** chapter. The module teaches how to design loosely coupled components to reduce ripple effects when implementations change while keeping collaboration contracts explicit. Learners identify tight coupling and apply encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson focuses on three data rules that must be explicitly published in every collaboration contract: how `null` values are interpreted, how default values are applied, and how invalid data is handled.

## 1. Why Must Contracts Explicitly Specify Edge Cases?

An API can describe field names and data types yet still leave room for multiple interpretations. For a `phone` field, one client might omit the field when the phone number is unknown; another client might send `null` to indicate the user deleted the number; the server might fill in a default number itself. All three parties may send and receive syntactically valid JSON while disagreeing on business meaning.

Ambiguity often leads to subtle defects:

- A value is lost because the server treats `null` as "do not update," while the client intended to delete the data.
- A default value is applied differently on client and server, causing the two sides to display or compute different results.
- Invalid data is silently replaced with a default value, turning an input error into a silent business discrepancy.
- A consumer rejects a new field even though the field was added for compatibility.
- An API returns a generic error, leaving the client unsure whether to fix data, re-authenticate, or retry.

An explicit contract must define not only valid data types, but also how omitted fields, `null`, default values, unknown fields, and rule-violating data are interpreted. These rules allow producers and consumers to evolve independently while sharing the same behavioral understanding.

## 2. Distinguishing Omitted Fields, `null`, and Concrete Values

In JSON, the following three states are distinct:

```json
{}
```

```json
{ "middleName": null }
```

```json
{ "middleName": "Minh" }
```

- **Absent (omitted):** the message does not contain the `middleName` property. The contract may interpret this as information not provided, using a default value, keeping the existing value, or not applying the field.
- **`null`:** the property is present and explicitly carries an empty/null value. It can mean there is no value, the value was cleared, or it is not applicable; the contract must choose and publish the meaning.
- **Concrete value:** the sender supplies a value that the consumer must validate against type, value domain, and business rules.

Do not automatically assume `null` and absent mean the same thing. In some APIs, the two states are intentionally treated identically; in others, they carry distinct meanings. What matters is that all sides follow the same rule.

### 2.1. Representing the Three States in Data Types

In TypeScript, the following declaration allows the property to be absent or hold a string, but does not allow `null`:

```ts
type ProfileInput = {
  middleName?: string;
};
```

If the contract needs to accept all three states, the type can be written as:

```ts
type ProfileInput = {
  middleName?: string | null;
};
```

The meaning of this type is:

- `{}`: `middleName` is not supplied.
- `{ middleName: null }`: `null` is explicitly supplied.
- `{ middleName: "Minh" }`: a string is supplied.

Data types only help represent the states. They do not decide what the application will do with each state. The contract must describe the corresponding behavior.

### 2.2. `null` Is Not an Empty String or a Default Value

`null`, `""`, `0`, `false`, and an omitted property cannot be substituted for one another arbitrarily:

| Value | Common Meaning | Question That Must Be Clarified |
| --- | --- | --- |
| Omitted property | Not supplied | Use default, keep unchanged, or reject? |
| `null` | Explicitly no value | Does it mean delete, unknown, or not applicable? |
| `""` | Zero-length string | Is an empty string valid? Is it normalized to absent? |
| `0` | Zero | Is zero a valid business value? |
| `false` | Boolean false | Did the user explicitly choose to turn it off? |

For example, `discountRate: 0` usually means no discount. If code uses a truthy check like `if (!input.discountRate)`, zero can be mistaken for missing and replaced with a default rate. Check property presence or compare against `undefined` according to the data model.

## 3. Defining the Meaning of `null` by Context

`null` does not have a universal business meaning across all fields. The contract needs to state the meaning per property and per operation.

Common interpretations include:

1. **No value:** the field may be unknown or have no data yet, e.g., `middleName: null`.
2. **Not applicable:** the field is irrelevant to this kind of entity, e.g., `companyRegistrationNumber: null` for an individual customer.
3. **Clear the current value:** in an update operation, `null` requests deleting a phone number or secondary address.
4. **Value not yet determined:** the data will be computed or received later, e.g., `deliveryDate: null` when no delivery schedule exists yet.
5. **Not allowed:** a required field does not accept `null`; sending `null` must return a validation error.

Do not apply the same interpretation across every endpoint merely because fields share the same type. For instance, `null` in a response may indicate data is not yet available, whereas `null` in an update request may indicate a deletion request.

### 3.1. Customer Profile Contract Example

Suppose a customer profile has `middleName` and `phoneNumber`:

| Case | Example Contract Rule |
| --- | --- |
| `middleName` omitted on profile creation | Save as having no middle name |
| `middleName: null` on profile creation | Accept and save as having no middle name |
| `middleName: ""` | Reject because middle name cannot be an empty string |
| `phoneNumber` omitted on partial update | Keep current phone number unchanged |
| `phoneNumber: null` on partial update | Delete phone number if business rules allow |
| `phoneNumber: "abc"` | Reject due to invalid format |

This rule must be reflected consistently across API docs, validators, update logic, and tests. If clients cannot tell whether `null` deletes data, they cannot use the API safely.

## 4. Rules for Absent and `null` in Update Operations

One of the places where clear distinction matters most is update APIs. For a partial update request, a common convention is:

- Omitted property: do not change the current value.
- Property with a value: update to the new value.
- Property set to `null`: clear the value if the field allows clearing.

For example:

```json
{
  "displayName": "Lan"
}
```

Updates only the display name; other fields stay unchanged.

```json
{
  "displayName": null
}
```

Requests clearing the display name, if the contract allows that operation. If `displayName` is required, the server must reject it rather than silently setting it to an empty string.

This is a common convention for `PATCH`, yet you cannot assume every `PATCH` endpoint uses the same semantics. JSON Merge Patch (RFC 7396), for instance, uses `null` to indicate removing a member from the target object. APIs using JSON Patch (RFC 6902) express deletion with a `remove` operation, separate from setting a value to `null`. Publish the exact media type and semantics the API supports.

### 4.1. Example Handling Updates in Code

```ts
type UpdateProfileInput = {
  displayName?: string | null;
};

function applyProfileUpdate(
  profile: Profile,
  input: UpdateProfileInput,
): Profile {
  if (Object.hasOwn(input, "displayName")) {
    if (input.displayName === null) {
      return profile.withDisplayName(null);
    }

    if (typeof input.displayName === "string") {
      return profile.withDisplayName(input.displayName);
    }
  }

  return profile;
}
```

In this example, `Object.hasOwn` checks whether the property was actually sent. Checking only `input.displayName !== undefined` may not suffice if a model or decoder has erased the difference between absent and an explicit `undefined` value. JSON has no `undefined` type, though JavaScript objects can have properties with value `undefined`; define how serializers and parsers handle that case.

For full resource replacement (typically via `PUT`), the contract may require all mandatory fields to be present and interpret missing values differently from `PATCH`. Do not reuse the exact same validator for both operation styles if their semantics differ.

## 5. Explicitly Specifying Default Values

A default value is a value used when the sender does not supply a field per published rules. Defaults can live in the API contract, application layer, domain layer, or database. These layers must agree on intent and when defaults are applied.

For example, an order creation API has an optional `currency` field. If omitted, the system may use the store's default currency. The contract must document:

- What the default value is or from which source it is determined.
- Whether the default applies when the field is absent or also when the field is `null`.
- Whether invalid values get replaced with the default (normally they should be rejected).
- When the default is resolved and whether it depends on user or store configuration.
- Whether the actual resolved value after applying defaults is returned in the response.
- Whether the default is stable across versions and environments or can change.

Example rules:

| `currency` Input | Behavior |
| --- | --- |
| Omitted | Use the store's default currency at order creation time |
| `null` | Reject because the field is present without a value |
| `"VND"` | Accept if the store supports VND |
| `"XYZ"` | Reject if not a supported currency code |

Distinguishing absent from `null` gives clients finer control. If `null` is also meant to mean "use default," state and test that rule explicitly.

### 5.1. Defaults Must Be Applied in One Authoritative Place

If the client applies a default `currency = "VND"` on its own while the server pulls currency from store configuration, the two sides can disagree on the actual value. Establish one authoritative place to apply defaults. For business rules, that place is usually the server or domain service owning the business logic.

The response should return the accepted and applied value:

```json
{
  "orderId": "ord-2048",
  "currency": "VND",
  "currencySource": "store-default"
}
```

The `currencySource` field is optional depending on product needs; the key point is that the client can see the actual value in use. Do not require clients to guess defaults from configuration they do not own.

### 5.2. Distinguishing Defaults from Error Fallbacks

A default is applied when data is not supplied per contract. A fallback is substitute behavior when an operation or data source fails. The two concepts are different.

For instance, if the client omits `locale`, the server may use the account's default locale. That is a default. If the translation service fails and the system falls back to English, that is a fallback. Fallbacks can hide incidents if not observed or reported.

Do not silently turn invalid data into a default. If `quantity` is `-5`, replacing it with `1` creates an order different from what the user requested and erases the input error. Reject it with an actionable error unless business rules explicitly define a correction rule.

## 6. A Default in a Schema Does Not Automatically Mean the Server Applied It

Some schema formats allow describing default values. For example, JSON Schema has a `default` keyword as an annotation to inform tools or readers. By itself, that keyword does not require every validator to mutate payloads and fill in that value.

Example:

```json
{
  "type": "object",
  "properties": {
    "pageSize": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100,
      "default": 20
    }
  }
}
```

This schema describes `pageSize` as an integer within the allowed range and documents a suggested default of `20`. The system still must explicitly define which application component populates the default and when. A validator may only check the value when present without transforming `{}` into `{ "pageSize": 20 }`.

When using OpenAPI or JSON Schema, distinguish:

- Whether the field must appear (`required`).
- Whether the field accepts `null` (nullable / type union depending on schema version).
- What value domain the field has (`minimum`, `maximum`, `enum`, `pattern`, `length`, etc.).
- Whether `default` is published for reference only or actually applied by the application.
- Whether the validator only checks or also normalizes/mutates data.

Do not rely on a `default` property in docs to assume every client, gateway, and server will behave identically.

## 7. What Is Invalid Data?

Invalid data is data that fails the syntactic, type, value-domain, or business-rule contract. Several validation layers can be distinguished:

1. **Syntax / parse errors:** malformed JSON, invalid encoding, or undecodable payload.
2. **Structural / schema errors:** missing required fields, wrong type, wrong format, disallowed fields, or improper nesting.
3. **Domain range errors:** negative quantities, overly long strings, out-of-range dates, codes outside supported sets.
4. **Business rule errors:** end date before start date, account cannot transition state, or totals fail rule checks.
5. **Context / permission errors:** data may be structurally valid but disallowed for the user, resource, or current state.

Classification helps pick the right response. Parse or schema errors are typically caught at the communication boundary. Business rules should be verified in the module owning the invariants, because only that module has full context to evaluate correctness.

## 8. Validation at the Boundary and in the Domain

Validation should occur where data enters the system, before untrusted data is used to mutate state. However, do not put every rule into one generic validator and let the domain assume data is always valid.

A typical processing flow includes these steps:

```mermaid
flowchart TD
    A[Request / message arrives] --> B[Parse and decode]
    B --> C[Validate schema and field constraints]
    C --> D[Normalize permitted representations]
    D --> E[Apply documented defaults]
    E --> F[Check domain invariants]
    F --> G[Execute use case]
    C -->|invalid| H[Return structured validation error]
    F -->|rule violation| I[Return domain error]
```

At the boundary, the adapter can check whether the payload has valid types, required fields, lengths, formats, and size limits. Data is then converted into the application's input types. The domain continues enforcing invariants such as positive quantities, allowed state transitions, or totals derived from valid components.

A rule may need to be checked at multiple layers because layers serve different goals. For example, an adapter verifies `quantity` is a positive integer to give clear request feedback; the domain entity must still enforce that invariant so it cannot be violated when invoked from a job, message consumer, or another internal use case.

### 8.1. Input Validation Example

The example below assumes a prior parse/schema step confirmed the payload is an object and `name` is a string. In a real system, never cast raw network data to a TypeScript type and assume runtime validation happened.

```ts
type CreateItemInput = {
  name: string;
  quantity?: number | null;
  note?: string | null;
};

type ValidationIssue = {
  field: string;
  code: string;
  message: string;
};

type ValidatedCreateItem = {
  name: string;
  quantity: number;
  note: string | null;
};

function validateCreateItem(
  input: CreateItemInput,
): { value?: ValidatedCreateItem; issues: ValidationIssue[] } {
  const issues: ValidationIssue[] = [];

  const name = input.name.trim();
  if (name.length === 0 || name.length > 120) {
    issues.push({
      field: "name",
      code: "INVALID_LENGTH",
      message: "Name must be between 1 and 120 characters.",
    });
  }

  let quantity = 1;
  if (input.quantity === null) {
    issues.push({
      field: "quantity",
      code: "NULL_NOT_ALLOWED",
      message: "Quantity cannot be null.",
    });
  } else if (input.quantity !== undefined) {
    if (!Number.isInteger(input.quantity) || input.quantity < 1 || input.quantity > 1000) {
      issues.push({
        field: "quantity",
        code: "OUT_OF_RANGE",
        message: "Quantity must be an integer between 1 and 1000.",
      });
    } else {
      quantity = input.quantity;
    }
  }

  if (input.note !== undefined && input.note !== null && input.note.length > 500) {
    issues.push({
      field: "note",
      code: "INVALID_LENGTH",
      message: "Note must not exceed 500 characters.",
    });
  }

  if (issues.length > 0) {
    return { issues };
  }

  return {
    value: {
      name,
      quantity,
      note: input.note ?? null,
    },
    issues: [],
  };
}
```

In this example, an absent `quantity` receives default `1`, while `null` is rejected. Checking `undefined` and `null` separately preserves the contract. If the product wants `null` to also mean "use default," the nullish coalescing operator (`??`) can be used, provided those semantics are published and tested.

Similarly, an absent `note` is normalized to `null` in the internal type. That is an application choice made after distinguishing the two states. If the use case needs to keep absent and explicit `null` distinct, do not collapse them into the same value too early.

## 9. Error Contracts for Invalid Data

When rejecting data, the API should return consistent errors with enough detail for the client to fix the request. An error response can follow Problem Details per RFC 9457 or a published equivalent format.

Example:

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 400,
  "detail": "One or more fields are invalid.",
  "errors": [
    {
      "field": "quantity",
      "code": "OUT_OF_RANGE",
      "message": "Quantity must be an integer between 1 and 1000."
    },
    {
      "field": "currency",
      "code": "UNSUPPORTED_VALUE",
      "message": "Currency code is not supported."
    }
  ]
}
```

The error contract should specify:

- The HTTP status or corresponding error category.
- Stable error codes for programmatic client handling.
- The field name or data path that failed.
- A readable message aimed at developers or users, depending on the API.
- Which errors can be resolved by resending the request and which require state or permission changes.
- Whether multiple errors can be returned in one response or only the first error.
- Request/correlation ID to aid investigation.

Do not require clients to parse free-form `message` strings to identify errors. Wording can change by language or phrasing; `code` must remain stable. Also avoid returning stack traces, table names, SQL, tokens, secrets, or internal details that could leak information.

### 9.1. Distinguishing Data Errors from Retryable Errors

Invalid data is generally an error that cannot be fixed by resending the exact same request. The client must fix the input. Transient network errors, overload, or certain service failures can be retried according to policy. If the API returns the same generic error code for both types, clients may retry pointlessly or fail to recover from transient errors.

The contract should state retryability, `Retry-After` if applicable, and idempotency requirements when retries can duplicate side effects. Validation errors should not be retried automatically with an unchanged payload.

## 10. Unknown Fields and Extensible Data

As contracts evolve, consumers may receive a new field that their current version does not recognize. Behavior must be defined:

- For extensible JSON payloads, consumers can ignore unrecognized fields if the schema and security policy allow it.
- For sensitive data or security-critical commands, rejecting unknown fields may be safer to avoid misinterpreting intent.
- For enums, consumers should handle unknown values if the contract allows open/extensible enums.
- For new required fields, you cannot assume old consumers will understand or supply them.

Do not default to "ignore everything unknown" for every kind of contract. If an unrecognized field could alter permissions, monetary amounts, or critical behavior, controlled rejection may be safer. Define policies by endpoint, message type, and risk level.

## 11. Null and Default Rules in the Database

API rules do not have to mirror storage rules identically. For example, an API may treat absent as keep-unchanged and `null` as delete; the persistence layer may store both resulting states as SQL `NULL` after applying the update.

SQL `NULL` represents an unknown or missing value under SQL semantics and is not the same as an empty string or zero. Standard comparisons against `NULL` do not evaluate to true/false like normal values, instead using three-valued logic; `IS NULL` or `IS NOT NULL` must be used. `DEFAULT` in a database typically applies when a column is omitted from an `INSERT` or the `DEFAULT` keyword is used; passing an explicit `NULL` does not automatically trigger the default and will be rejected if the column is `NOT NULL`.

Example:

```sql
CREATE TABLE inventory_item (
  id BIGINT PRIMARY KEY,
  quantity INTEGER NOT NULL DEFAULT 0,
  description TEXT NULL
);
```

- `INSERT` omitting `quantity`: the database may populate `0` per default.
- `INSERT` passing `quantity = NULL`: violates `NOT NULL`.
- `description = NULL`: allowed because the column is nullable.
- `description = ''`: an empty string, distinct from SQL `NULL`.

The application should actively translate between API semantics and database semantics. Do not let a table's `DEFAULT` or `NULL` behavior automatically become the public contract for all consumers.

## 12. Versioning When Changing Null or Default Rules

Changing null and default rules can be a breaking change even when the schema stays unchanged.

For example:

- Previously `nickname: null` was accepted and stored as no nickname; the new version rejects `null`.
- Previously an omitted `currency` used the store default; the new version uses the account's currency.
- Previously `null` in `PATCH` cleared a field; the new version treats it as keep-unchanged.
- Previously an omitted `quantity` defaulted to `1`; the new version requires the client to send a value explicitly.

These changes alter consumer behavior. Before rolling out, determine which clients send `null`, which rely on defaults, and whether existing data satisfies the new rules.

A transition plan can include:

1. Measure and record how existing clients send absent, `null`, and default values.
2. Publish new rules, new error codes, or new fields if needed.
3. Deploy consumers/servers capable of handling both old and new forms during the transition period.
4. Update clients to send data per the new contract.
5. Monitor controlled telemetry and logs to confirm no clients still rely on old behavior.
6. Remove support for old semantics after the announced deprecation window.

Do not change defaults affecting stored data without evaluating migration. If a default only applies on creation, older records may retain different values. Clarify whether a default is an initialization rule or a dynamic rule recomputed on every read.

## 13. Testing Edge Cases

Contract testing should cover key data states, not just one happy-path example.

### 13.1. Test Matrix for a Single Field

For a `quantity` field with the rule "absent defaults to 1, null is rejected, integers from 1 to 1000 are accepted," you can build a table:

| Input | Expected Outcome |
| --- | --- |
| Property omitted | Accepted, applies `1` |
| `null` | Rejected `NULL_NOT_ALLOWED` |
| `0` | Rejected `OUT_OF_RANGE` |
| `1` | Accepted |
| `1000` | Accepted |
| `1001` | Rejected `OUT_OF_RANGE` |
| `1.5` | Rejected `INTEGER_REQUIRED` |
| `"2"` | Rejected `TYPE_MISMATCH` unless coercion is in the contract |
| `true` | Rejected `TYPE_MISMATCH` |

A matrix aligns producers, consumers, and testers on how boundary values are handled.

### 13.2. Testing Layers

- **Parser/normalizer unit tests:** verify absent, `null`, defaults, and coercion are handled properly.
- **Schema tests:** verify required, nullable, type, range, enum, and format against the published schema.
- **Contract tests:** verify error responses, error codes, and actual defaults match documentation.
- **Domain tests:** verify business invariants cannot be broken when called from any adapter.
- **Integration tests:** verify serializers, database mappings, and API gateways do not erase the distinction between absent and `null`.
- **Compatibility tests:** verify old clients/consumers receiving new responses and new servers receiving requests from old clients.

Test creation, partial update, full replacement, and message consumer paths if those paths carry different semantics.

## 14. Checklist for Writing Clear Data Contracts

For every data field, document:

- [ ] Is the field required to appear?
- [ ] Does the field accept `null`?
- [ ] If `null` is accepted, what is its exact meaning?
- [ ] If the field is absent, does the server keep unchanged, ignore, apply a default, or reject?
- [ ] What is the default value, who is authoritative for applying it, and when is it applied?
- [ ] Are `""`, `0`, and `false` valid values?
- [ ] How are type, format, value domain, unit, and length specified?
- [ ] With what error code is invalid data rejected, and what should the client do next?
- [ ] How are unknown fields or unknown enum values handled?
- [ ] Do rules differ across create, replace, partial update, and events?
- [ ] Are there tests for absent, `null`, defaults, boundary values, and invalid data?
- [ ] Are rule changes compatible with old clients and old data?

## 15. Common Mistakes

**Treating absent and `null` as identical without documenting it:** clients cannot tell whether to omit a field or send `null` to achieve the desired outcome. Describe each state and behavior.

**Using falsy checks to detect missing fields:** `0`, `false`, and empty strings can be valid data or have distinct rules. Check presence and type explicitly.

**Applying defaults to invalid data:** defaults are not a tool to hide validation errors. Apply them only when a field is absent per contract; invalid values must follow published rejection rules.

**Letting client and server pick defaults independently:** this can produce mismatched outcomes between UI and business logic. Designate one authoritative place and return the actual value when needed.

**Relying on JSON Schema `default` to auto-populate:** this keyword does not guarantee validators will mutate payloads. Implement and test the default-application step.

**Overloading `null` with multiple meanings in one operation:** having the same field mean delete, unknown, or keep-unchanged depending on context makes APIs hard to use. If multiple actions are needed, express them via clear operations or types.

**Leaking internal errors:** returning stack traces or database messages can expose internal structure. Return stable error codes and just enough info to fix requests.

**Testing only valid data:** many compatibility bugs appear on absent fields, `null`, boundary values, new enums, or serializers. Build an edge-case test matrix.

## 16. Conclusion

Collaboration contracts must precisely describe the difference between omitted fields, `null`, and concrete values; state when defaults apply and where authority resides; and define how invalid data is rejected. These rules must remain consistent across schemas, APIs, domain models, databases, messages, and tests.

When edge cases are explicitly published, producers and consumers do not have to guess each other's data semantics. Each component can validate inputs at its boundary, protect internal invariants, and change its implementation without causing collaborators to misinterpret the contract.
