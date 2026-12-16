# Identifying Empty String Return Values That Force Callers to Repeat Defensive Checks

A profile lookup API returns an **empty string** when a customer's name is not found. Every caller has to write:

~~~typescript
const name = profileService.getDisplayName(id);

if (name === "") {
  // No name to display.
} else {
  render(name);
}
~~~

Another screen forgets to check and renders blank space; an email template concatenates the empty string into a greeting; a report replaces it with `"N/A"`. The same situation is handled differently across places because **the API does not clarify what an empty string means**.

This is a sign of a problem in **API and control flow**: the API returns a sentinel value that is not expressive enough for the state, forcing callers to guess or repeat defensive checks. An empty string could mean valid data, a default value, a not-found result, or a masked error. If the contract does not distinguish these meanings, callers build inconsistent conditional branches on their own.

This lesson belongs to the **API and Control Flow** chapter of the Code Smell module. Its focus is **identifying empty string return values that cause callers to repeat defensive checks**. We will distinguish empty strings from null, absence, and errors; decide where data validation should live; choose Option/Result, domain types, or meaningful sentinels; and refactor while maintaining API compatibility.

**Not every empty string is a smell.** An optional notes field may validly be empty when a user clears its content. The issue arises when an empty value is overloaded to represent multiple states, or when every caller must know an implicit convention to use the API safely.

## Learning objectives

After this lesson, you will be able to:

1. Identify APIs returning empty strings that force defensive checks across multiple callers.
2. Distinguish valid empty strings, missing data, not-found results, and processing errors.
3. Evaluate return contracts based on caller semantics rather than just the `string` type.
4. Choose Option, Result, discriminated unions, value objects, or intentional sentinels.
5. Place validation at the appropriate boundary and avoid repeating checks across every layer.
6. Write tests for empty, whitespace, missing, malformed, and integration failure cases.
7. Migrate legacy APIs to clearer contracts without silently breaking consumers.

## 1. Why are empty strings misleading?

In many languages, an empty string is a valid string of length 0. It is still a string value, not `null`, not `undefined`, and does not inherently mean "no result."

| State | Example | Possible meaning |
| --- | --- | --- |
| Empty string | `""` | A string value with zero characters |
| Whitespace-only string | `"   "` | Contains whitespace characters; may need trimming or preserving |
| No value | `null` / `undefined` | No data per type/contract |
| Not found | `Option.none()` or `null` per contract | Valid query but no matching record |
| Error | `Result.err(...)` or exception | Operation could not complete per contract |
| Default value | `"Unnamed"` | Display text chosen intentionally |
| Not applicable | `NotApplicable` | Distinct domain state, not missing data |

If an API returns an empty string for "not found," "not permitted to view," "service error," and "truly empty name," callers cannot distinguish these situations from the result alone.

### 1.1. Data type is not semantics

~~~typescript
function getDisplayName(id: string): string;
~~~

This signature only states that the function returns a `string`. It does not answer:

- Can it return an empty string?
- Does an empty string mean not found or no name?
- If the ID is invalid, does it throw, return empty, or return a default value?
- If the data store is unreachable, what does the caller receive?
- Is the result guaranteed to be trimmed or not?

If these rules exist only in the API author's head, every consumer has to infer them.

### 1.2. Signs in callers

~~~typescript
const title = catalog.getTitle(productId);
if (title !== "") {
  showTitle(title);
}
~~~

~~~typescript
const email = customer.getEmail(customerId);
if (email === "") {
  return;
}
sendEmail(email);
~~~

~~~typescript
const label = settings.getLabel(key) || "Default";
~~~

These snippets may all reflect an unclear contract. However, read the context: one caller might be intentionally handling an optional field; another might be masking an error. **Repeating the same check** is a signal to investigate, not automatic proof that an abstraction must be created.

## 2. Distinguishing empty, blank, missing, and error

### 2.1. Empty string

An empty string has length 0:

~~~typescript
"".length === 0; // true
~~~

It can be valid for fields like **user notes**, **optional descriptions**, or **cleared content**. If the business rules allow it, do not automatically convert it to `null` or reject it.

### 2.2. Blank string

A string that has characters, all of which are whitespace:

~~~typescript
"   ".length > 0;          // true
"   ".trim().length === 0; // true
~~~

If a user's name must contain visible characters, whitespace-only strings are usually invalid. If a field stores verbatim content, trimming can lose meaning or alter data.

You must decide **at which boundary to trim** and whether to store the raw input or canonical form. Do not scatter trim checks across every caller.

### 2.3. Missing value

A field omitted from a request differs from a field explicitly sent as an empty string:

~~~json
{
  "displayName": ""
}
~~~

~~~json
{}
~~~

In an update API, these two payloads can mean:

- Empty `displayName`: the user wants to clear the name if allowed.
- Omitted `displayName`: the user did not request a change to the field.
- `null` `displayName`: the user wants to clear or reset it to absent, depending on the contract.

If the server collapses all three into an empty string, it may unintentionally erase data.

### 2.4. Not found

A valid query may find no record. That is not necessarily a system error. The API should express this outcome clearly, for example:

~~~typescript
type LookupResult<T> =
  | { kind: "found"; value: T }
  | { kind: "not-found" };
~~~

### 2.5. Error

Timeouts, database unavailability, permission denied, and corrupted data have different meanings. Do not return an empty string for every failure because callers will mistake it for "no content."

An API can use `Result`:

~~~typescript
type Result<T, E> =
  | { ok: true; value: T }
  | { ok: false; error: E };
~~~

When both not-found and operational errors exist, you can nest or extend the union to express both. Choose the shape based on how callers must handle them.

## 3. Legacy API example: empty string as a sentinel

Suppose a system has a service for reading display names:

- Valid IDs are non-blank strings.
- Display names can contain Unicode and internal spaces.
- Profile names must have at least one non-whitespace character.
- If there is no profile, the result is not-found.
- If the database fails, callers need to observe the operational error.
- The service does not choose UI labels like `"Customer"`; that is a presentation decision.

### 3.1. Old API hiding states

~~~typescript
interface CustomerRow {
  id: string;
  displayName: string | null;
}

interface CustomerStore {
  findById(id: string): Promise<CustomerRow | null>;
}

class CustomerDirectoryBefore {
  constructor(private readonly store: CustomerStore) {}

  async getDisplayName(id: string): Promise<string> {
    const row = await this.store.findById(id);

    if (row === null || row.displayName === null) {
      return "";
    }

    return row.displayName;
  }
}
~~~

The function returns an empty string when:

1. No customer row exists.
2. The row exists, but `displayName` is `null`.

If the store throws, the error propagates; yet the `Promise<string>` signature does not state this clearly. Consumers typically must learn the empty-string convention separately.

### 3.2. Callers interpreting on their own

~~~typescript
async function renderCustomerHeader(
  directory: CustomerDirectoryBefore,
  id: string
): Promise<void> {
  const name = await directory.getDisplayName(id);

  if (name === "") {
    render("Khách hàng");
    return;
  }

  render(name);
}

async function sendGreeting(
  directory: CustomerDirectoryBefore,
  id: string
): Promise<void> {
  const name = await directory.getDisplayName(id);

  if (name === "") {
    return;
  }

  await sendEmail("Xin chào " + name);
}
~~~

Two callers choose different handling: one renders a fallback, the other skips sending. These may both be valid policies, yet callers have to **guess what the empty string means**. If the API later returns an empty string due to a parser error or access control, both may silently misbehave.

### 3.3. Old flow diagram

~~~mermaid
flowchart TD
  STORE["CustomerStore"] --> API["getDisplayName(): string"]
  API --> EMPTY["Returns empty string for multiple states"]
  EMPTY --> A["Caller A: fallback"]
  EMPTY --> B["Caller B: return"]
  EMPTY --> C["Caller C: check length"]
~~~

Each caller interprets the same sentinel independently. This is where inconsistency and repeated defensive checks arise.
## 11. Contract testing to prevent ambiguous sentinels from returning

Tests should verify the meaning of each state, not just compare string outputs.

### 11.1. Lookup test matrix

| Scenario | Store data | Expected result |
| --- | --- | --- |
| Valid name found | Row with `displayName` | `found` with name |
| No row | `null` | `not-found` |
| Row with `null` name | `null` field | Per contract: `not-found` or data error |
| Row with empty name | `""` | Reject if name invariant requires non-empty |
| Row with whitespace | `"   "` | Reject/normalize per contract |
| Empty ID | Invalid input | `invalid-id` |
| Database timeout | Store rejects | `unavailable`/error, not `not-found` |

### 11.2. Testing that the API does not use empty for not-found

~~~typescript
describe("CustomerDirectoryAfter", () => {
  it("returns found for a valid name", async () => {
    const store: CustomerStore = {
      findById: async () => ({
        id: "C-1",
        displayName: "Lan"
      })
    };

    const directory = new CustomerDirectoryAfter(store);

    await expect(directory.findDisplayName("C-1"))
      .resolves.toEqual({
        kind: "some",
        value: "Lan"
      });
  });

  it("returns none when the row is missing", async () => {
    const store: CustomerStore = {
      findById: async () => null
    };

    const directory = new CustomerDirectoryAfter(store);

    await expect(directory.findDisplayName("C-404"))
      .resolves.toEqual({ kind: "none" });
  });

  it("does not convert store failures into none", async () => {
    const store: CustomerStore = {
      findById: async () => {
        throw new Error("DATABASE_UNAVAILABLE");
      }
    };

    const directory = new CustomerDirectoryAfter(store);

    await expect(directory.findDisplayName("C-1"))
      .rejects.toThrow("DATABASE_UNAVAILABLE");
  });
});
~~~

The third test protects a key point: infrastructure failures must never masquerade as `not-found`.

### 11.3. Testing whitespace against the invariant

~~~typescript
describe("NonBlankName", () => {
  it("trims surrounding whitespace", () => {
    expect(NonBlankName.create("  Lan  ").value)
      .toBe("Lan");
  });

  it("rejects an empty value", () => {
    expect(() => NonBlankName.create(""))
      .toThrow("INVALID_DISPLAY_NAME");
  });

  it("rejects whitespace only", () => {
    expect(() => NonBlankName.create("   "))
      .toThrow("INVALID_DISPLAY_NAME");
  });
});
~~~

If the system needs to preserve original whitespace, tests must reflect that choice. Do not apply global trimming just because of a user-name example.

### 11.4. Testing optional fields allowed to be empty

~~~typescript
it("allows an explicitly empty note", () => {
  const update: FieldUpdate<string> = {
    kind: "set",
    value: ""
  };

  expect(update).toEqual({
    kind: "set",
    value: ""
  });
});
~~~

This test prevents accidentally treating empty as invalid for every string field. Invariants depend on field semantics, not merely the primitive type.

## 12. Common design mistakes

### 12.1. Using falsy checks for everything

~~~typescript
if (!value) {
  // ...
}
~~~

In JavaScript/TypeScript, this condition lumps together empty strings, `0`, `false`, `null`, and `undefined`. If `0` or `false` is a valid value, the logic breaks. Use explicit checks per contract.

### 12.2. Using `||` instead of nullish coalescing

~~~typescript
const label = suppliedLabel || "Mặc định";
~~~

This substitutes the fallback when `suppliedLabel` is an empty string, `0`, or `false`. If you only want to fall back on `null`/`undefined`, you can use:

~~~typescript
const label = suppliedLabel ?? "Mặc định";
~~~

The nullish operator does not fix an ambiguous contract; it only distinguishes nullish from other values.

### 12.3. Trimming everywhere

If the controller, use case, repository, and presenter all trim the same string, multiple versions of the data can arise and it becomes hard to tell where the canonical form lives. Choose a domain normalization boundary and keep raw input if needed for auditing.

### 12.4. Returning `"N/A"` or `"-"` from the domain

That is usually a presentation choice. The domain should represent not-found/absent clearly; the UI or report decides whether to show `"N/A"`, a dash, or another message.

### 12.5. Catching all exceptions and returning empty

~~~typescript
try {
  return await store.readName(id);
} catch {
  return "";
}
~~~

This hides timeouts, permission denied, serialization bugs, and programming errors. Only convert exceptions into results after classifying them under a clear contract; do not turn every error into a string value.

### 12.6. Creating `Option` while still allowing arbitrary empty `some`

`Option` distinguishes presence/absence; it does not guarantee a valid value. If the domain forbids empty names, use `NonBlankName` or validate before creating `some`.

### 12.7. Putting fallbacks inside repositories

A repository returning `"Customer"` when not found couples persistence to UI language. Callers need to know `not-found` to choose their own policy.

### 12.8. Repeating defensive checks even when types guarantee invariants

If every caller receives a `NonBlankName` constructed via a factory, repeating trim/empty checks in every method can just add noise. However, data from the network/database must be parsed at the boundary; do not trust type assertions.

### 12.9. Overloading `null` for too many states

`null` can represent absent, but if you also need not-found, forbidden, invalid, and unavailable, an explicit union is usually clearer. Do not force one `null` value to carry multiple meanings.

### 12.10. Changing return types without migration

Changing `Promise<string>` to `Promise<Option<string>>` can break consumers. Use a new API, compatibility wrappers, deprecation, and check external consumers before removing the old API.

## 13. Metrics and diagnostic evidence

| Evidence | What to observe | Limitation |
| --- | --- | --- |
| Same empty check repeated across callers | Do callers share the same assumption about empty? | Some callers validly have different display policies. |
| API returns `""` for not-found and `null` | Are multiple states collapsed? | May be a legacy contract kept for compatibility. |
| Different fallbacks per caller | Are callers guessing the meaning? | May be intentional presentation decisions. |
| Bugs caused by missed empty checks | Does the API fail to guard/declare its contract? | Could be an isolated caller mistake. |
| Catching exceptions and returning `""` | Are operational errors masked? | Must inspect exception types and retry policies. |
| Multiple trim/checks on the same field | Is validation scattered? | Independent boundaries still need input validation. |
| API docs do not describe empty | Must consumers guess? | Missing docs alone do not prove broken implementation. |
| Consumers casting or using `||` | Does contract mismatch caller needs? | Must verify semantics of `0`/`false`/empty. |

There is no caller-count threshold to declare a smell. Read the API, callers, and tests to prove what the empty value represents.

## 14. Refactoring process

### Step 1 — Find sources returning empty

Identify methods, branches, and reasons returning empty strings. Separate not-found, nullable fields, invalid inputs, and errors.

### Step 2 — Find all callers

Record how each caller handles empty: fallback, return, log, overwrite, or string concatenation. Do not edit callers before understanding the shared contract.

### Step 3 — Confirm semantics with business owners

Is an empty name valid? Should whitespace be trimmed? Does a missing field in PATCH mean unchanged or clear? Is not-found a normal outcome? Who owns fallbacks?

### Step 4 — Choose an expressive return type

- Found/not-found only: `Option`/nullable.
- Multiple meaningful outcomes: discriminated union.
- Errors callers must handle: `Result` or errors per clear convention.
- Values with required invariants: value object.
- Empty is valid data: keep string and express update/absence separately.

### Step 5 — Place validation at boundaries

Parse external data, construct value objects where invariants are owned, and avoid duplicating the same check across every layer.

### Step 6 — Write contract tests

Test found, not-found, empty, whitespace, invalid IDs, missing fields, errors, and side effects. Test caller-specific fallbacks separately in presentation/use cases.

### Step 7 — Add the new API and compatibility adapter

Keep the legacy API temporarily, migrate consumers in batches, track deprecations, and avoid altering the meaning of existing payloads.

### Step 8 — Remove the old sentinel convention

Only after no supported consumers rely on the legacy empty string. Check SDKs, plugins, and external clients.

### Step 9 — Observe after deployment

Monitor parse errors, not-found rates, exceptions, fallbacks, and update requests that accidentally clear fields. Metrics must protect privacy and avoid logging sensitive content.

## 15. Practice scenarios

### Scenario A — Customer name not found

The API returns an empty string if there is no row. Three screens use three different fallbacks.

**Analysis direction:** Use `Option`/nullable to represent not-found; each presentation chooses its own fallback. Store errors must remain separate.

### Scenario B — Notes allowed to be empty

A user clears a note and the server saves an empty string. A refactor turns every empty string into `null`.

**Analysis direction:** This may be a wrong semantic change. Keep empty if it is valid content; represent unchanged/clear/set explicitly in the update API.

### Scenario C — Whitespace-only name

The API returns a whitespace string and callers only check exact empty, so a blank name still renders.

**Analysis direction:** Define the non-blank invariant and canonicalization. Validate at the boundary/factory instead of requiring every caller to trim.

### Scenario D — Database timeout turned into empty

A service catches every exception and returns an empty string. The UI displays "No name yet."

**Analysis direction:** An operational error is masked as not-found. Classify unavailable and preserve retry/error reporting paths.

### Scenario E — PATCH missing a field

A PATCH request omits `displayName`, yet the server assigns empty, erasing the name.

**Analysis direction:** Distinguish unchanged from clear and set empty. Document semantics per schema/media type and test each payload.

### Scenario F — Zero replaced by fallback

A caller uses `suppliedValue || default`, causing quantity `0` to be replaced with the default.

**Analysis direction:** Use conditions matching the contract, such as a nullish check if only `null`/`undefined` should fall back. Avoid generic falsy checks.

### Scenario G — Option containing an empty string

The API returns `some` with an empty string for a required name.

**Analysis direction:** `Option` only represents presence. Use `NonBlankName` or validate before creating `some`.

### Scenario H — Two consumers with different policies

One caller wants to display a fallback on not-found; another wants to skip sending an email.

**Analysis direction:** Both can be valid. The API returns an explicit state, and consumers choose their own action; do not put a shared fallback in the repository.

### Scenario I — Public API using empty sentinel

An external SDK depends on `getName(): string` and treats empty as not-found.

**Analysis direction:** Keep a compatibility wrapper, add a new API with clear semantics, and deprecate by version. Do not change return types silently.

### Scenario J — Legacy data containing empty strings

The database has stored empty strings for years. The new domain uses `NonBlankName`.

**Analysis direction:** Audit existing data and decide on a migration: convert to `null`, an unknown value, or a data fix. Do not map automatically if doing so loses meaning or audit history.

## 16. API review checklist

- Does the API document whether an empty string is valid data or a sentinel?
- Is not-found distinguished from an empty value?
- Do missing fields, `null`, and empty have clear update semantics?
- Are operational errors converted into empty?
- Do callers have to repeat the same defensive check?
- Is whitespace handled consistently at the right boundary?
- Do fallbacks live in presentation/application rather than repository/domain?
- Can `Option` accidentally hold a value that violates invariants?
- Does `Result`/union sufficiently distinguish states callers must handle?
- Are there tests for found, not-found, empty, blank, malformed, and failure cases?
- Does API migration preserve legacy consumers and versioning?
- Does the refactor avoid unnecessary abstractions or skipping boundary validation?

A review comment might read:

> **Signal:** `getDisplayName` returns an empty string for both missing rows and `null` `displayName`; multiple callers compare against `""`.  
> **Risk:** Callers handle not-found inconsistently and may treat data errors as missing names.  
> **Suggestion:** New API returns `Option<NonBlankName>`; repository expresses not-found explicitly; presentation decides fallbacks. Keep legacy wrapper during deprecation.  
> **Verification:** Test found, not-found, blank, store failure, and caller-specific fallbacks; verify PATCH does not confuse empty with missing.  
> **Criteria:** Callers do not guess sentinels, errors are not hidden, and valid empty values in optional fields are preserved.

## Conclusion

An empty string is a valid string value, yet **it does not explain why it is empty**. When an API uses it to conflate not-found, missing, invalid, or errors, callers must repeat checks and interpret it themselves, creating inconsistent control flow. That is a sign to review the API contract.

Distinguish **empty, blank, absent, not-found, and error**. Use `Option` when only presence is needed, `Result`/unions when callers must distinguish multiple outcomes, value objects when invariants exist, and named sentinels when a special state genuinely belongs to the contract. Place validation at owned boundaries, keep fallbacks in the layer owning user experience, and migrate public APIs on a clear roadmap.

**The goal is not to ban empty strings, but to ensure every value and state has clear meaning, callers never have to guess, and defensive checks appear only where validation is genuinely needed.**
## 4. Asking questions about the contract before refactoring

Before changing the return type, determine what the API promises and which decisions callers need to make.

| Question | What to clarify |
| --- | --- |
| Is an empty string valid data? | Does the field allow users to clear or leave it blank? |
| Is not-found a normal outcome? | Can callers show a fallback or create a new resource? |
| What does `null` mean? | No data, not yet loaded, or missing value in storage? |
| How are errors represented? | Exceptions, `Result` errors, or retryable states? |
| Should whitespace be normalized? | Trim, preserve, or reject? |
| Who owns fallbacks? | Domain, application, or presentation? |
| Which callers need which states? | Can a shared contract work without losing information? |

### 4.1. Do not use empty to hide not-found

If a query finds no record, returning an empty string erases the distinction between **no record** and **a record with an empty value**. A lookup function should usually return `Option`/nullable or a union. Callers decide how to display it, while the repository/API is responsible for reporting the true result.

### 4.2. Do not use empty to hide errors

A database connection failure is not an empty customer name. If an API turns errors into empty, callers may show a fallback as if there were no data, skip sending a required email, overwrite existing data with empty, or treat a failed request as successful. Errors must preserve enough information for the right layer to decide on retries, user notifications, or logging.

### 4.3. Do not automatically turn empty into an exception

If an optional field is allowed to be blank, throwing an exception whenever empty is received also violates the contract. Validation must reflect business rules.

## 5. Designing an explicit contract with Option or nullable

If the operation only has two outcomes—a value is found or not found—`Option`/nullable can suffice.

~~~typescript
type Option<T> =
  | { kind: "some"; value: T }
  | { kind: "none" };

interface CustomerDirectory {
  findDisplayName(id: string): Promise<Option<string>>;
}

class CustomerDirectoryAfter implements CustomerDirectory {
  constructor(private readonly store: CustomerStore) {}

  async findDisplayName(id: string): Promise<Option<string>> {
    const row = await this.store.findById(id);

    if (row === null || row.displayName === null) {
      return { kind: "none" };
    }

    return { kind: "some", value: row.displayName };
  }
}
~~~

Callers handle the state explicitly:

~~~typescript
async function renderCustomerHeader(
  directory: CustomerDirectory,
  id: string
): Promise<void> {
  const result = await directory.findDisplayName(id);

  if (result.kind === "none") {
    render("Khách hàng");
    return;
  }

  render(result.value);
}
~~~

The API no longer uses an empty string to represent not-found. If permitted, an empty string can still be a value inside `some`; if names cannot be empty, validation must enforce the invariant before constructing the value.

### 5.1. When nullable is enough

~~~typescript
function findLabel(key: string): string | null;
~~~

This can be a concise option when `null` is reserved exclusively for not-found and errors are thrown/rejected. Strict null checks must be enabled consistently and the contract documented. Do not invent a custom `Option` if the project already uses a standard abstraction.

### 5.2. Option does not replace validation

`Option` only indicates whether a value is present or absent. It does not guarantee the string inside is valid. If `some` with an empty string is invalid for a display name, validate at the boundary or use a domain type like `NonBlankName`.

## 6. When there are multiple outcomes, use Result or a discriminated union

~~~typescript
type CustomerLookup =
  | { kind: "found"; displayName: string }
  | { kind: "not-found" }
  | { kind: "invalid-id" };

type LookupError =
  | { kind: "invalid-id" }
  | { kind: "unavailable"; retryable: boolean };

type LookupResult =
  | { ok: true; value: { displayName: string } }
  | { ok: false; error: LookupError };
~~~

Do not return `not-found` for an unavailable database. Callers may display a fallback when no profile exists, yet retry or report an error when the service is unavailable.

### 6.1. Explicit union handling

~~~typescript
function displayLookup(result: CustomerLookup): string {
  switch (result.kind) {
    case "found":
      return result.displayName;
    case "not-found":
      return "Khách hàng";
    case "invalid-id":
      return "Mã khách hàng không hợp lệ";
  }
}
~~~

The compiler can help detect unhandled `switch` branches when the union changes, depending on configuration. For critical switches, use `assertNever` to enforce exhaustive checking.

### 6.2. Do not turn every error into a giant union

If an API has dozens of provider errors, you do not necessarily expose all of them to the UI. Adapters can translate technical errors into a stable set of application errors. Expose only the distinctions callers need to act on.

## 7. When an empty string is valid data

A notes field may allow empty strings. When a user clears a note, empty can represent the new content. If the API turns empty into `None`, it may turn a clear action into "no update."

~~~typescript
type FieldUpdate<T> =
  | { kind: "unchanged" }
  | { kind: "set"; value: T }
  | { kind: "clear" };
~~~

- `unchanged`: keep existing content;
- `set`: set new content, which may be an empty string if the domain allows it;
- `clear`: clear according to domain semantics.

In PATCH, an omitted field usually means unchanged; a field present with empty is the submitted value; a `null` field may mean clear per schema. Semantics depend on the media type/API contract. Test payloads with missing fields, `null`, empty, whitespace, and normal values.

## 8. Intentional sentinels differ from implicit empty

~~~typescript
type SearchLabel =
  | { kind: "available"; text: string }
  | { kind: "not-configured" };
~~~

A good sentinel has a single named meaning, does not collide with valid data, is tested, and does not mask exceptions. A special string like `"N/A"` still risks colliding with real data.

If a function returns `"Customer"` when not found, it has chosen a presentation policy. That may suit a UI-specific API, but not a domain lookup that needs to distinguish found/not-found. Place fallbacks in the layer owning that decision.

## 9. Centralizing validation at meaningful boundaries

~~~mermaid
flowchart TD
  RAW["HTTP / JSON / Database / User Input"] --> PARSE["Parse and validate at boundary"]
  PARSE --> DOMAIN["Valid domain value"]
  DOMAIN --> USE["Use case"]
  USE --> VIEW["Presentation chooses fallback"]
  USE --> PORT["Port / adapter handles I/O"]
~~~

- Input boundary: check types, formats, bounds, and required fields.
- Domain boundary: protect invariants of value objects/entities.
- Use case: coordinate and handle results per contract.
- Presentation: choose fallbacks/labels for user experience.
- Adapter: translate errors and data types from external systems.

### 9.1. Value object for non-empty names

~~~typescript
class NonBlankName {
  private constructor(readonly value: string) {}

  static create(input: unknown): NonBlankName {
    if (
      typeof input !== "string" ||
      input.trim().length === 0
    ) {
      throw new Error("INVALID_DISPLAY_NAME");
    }

    return new NonBlankName(input.trim());
  }
}
~~~

Once created successfully, callers can trust that `NonBlankName` is non-empty per this invariant. If original whitespace must be preserved, the factory needs to keep the raw value and validate the canonical form separately.

### 9.2. Do not re-check already guaranteed invariants without reason

If a function only accepts `NonBlankName`, repeating trim checks in every method can be redundant defensive programming. When data is deserialized or cast from outside, reconstruct the value object through the factory; static types do not validate runtime data.

## 10. Refactoring legacy APIs while maintaining compatibility

Directly changing `getDisplayName` from `Promise<string>` to `Promise<Option<string>>` can break compilation for consumers. Plan a phased migration.

~~~typescript
interface CustomerDirectoryV2 {
  findDisplayName(id: string): Promise<Option<NonBlankName>>;
}

class CustomerDirectoryCompat {
  constructor(private readonly v2: CustomerDirectoryV2) {}

  async getDisplayName(id: string): Promise<string> {
    const result = await this.v2.findDisplayName(id);
    if (result.kind === "none") return "";
    return result.value.value;
  }
}
~~~

The wrapper preserves legacy behavior for legacy consumers. It is a time-bounded compatibility adapter; it needs a deprecation notice and an explicit removal date. New consumers should use the API with clear semantics.

Callers needing a fallback can display a label; callers sending emails can skip not-found or return a business error; audit callers can record not-found. One lookup result drives different consumer policies, so the API should communicate state clearly instead of choosing an action for all callers.

Remove the old API only after checking internal consumers, SDKs, plugins, and external integrations. For public APIs, use versioning/deprecation according to release policy.

## 4. Asking questions about the contract before refactoring

Before changing the return type, determine what the API promises and which decisions callers need to make.

| Question | What to clarify |
| --- | --- |
| Is an empty string valid data? | Does the field allow users to clear or leave it blank? |
| Is not-found a normal outcome? | Can callers show a fallback or create a new resource? |
| What does `null` mean? | No data, not yet loaded, or missing value in storage? |
| How are errors represented? | Exceptions, `Result` errors, or retryable states? |
| Should whitespace be normalized? | Trim, preserve, or reject? |
| Who owns fallbacks? | Domain, application, or presentation? |
| Which callers need which states? | Can a shared contract work without losing information? |

### 4.1. Do not use empty to hide not-found

If a query finds no record, returning an empty string erases the distinction between **no record** and **a record with an empty value**.

A lookup function should usually return `Option`/nullable or a union. Callers decide how to display it, while the repository/API is responsible for reporting the true result.

### 4.2. Do not use empty to hide errors

A database connection failure is not an empty customer name. If an API turns errors into empty, callers may:

- display a fallback as if there were no data;
- skip sending a required email;
- overwrite existing data with empty;
- miss operational alerts;
- treat a failed request as successful.

Errors must preserve enough information for the right layer to decide on retries, user notifications, or logging.

### 4.3. Do not automatically turn empty into an exception

If an optional field is allowed to be blank, throwing an exception whenever empty is received also violates the contract. Validation must reflect business rules, not the API designer's personal preference.

## 5. Designing an explicit contract with Option or nullable

If an operation only has two meaningful outcomes—**value found** or **not found**—`Option`/nullable can suffice.

~~~typescript
type Option<T> =
  | { kind: "some"; value: T }
  | { kind: "none" };

interface CustomerDirectory {
  findDisplayName(id: string): Promise<Option<string>>;
}
~~~

Implementation:

~~~typescript
class CustomerDirectoryAfter implements CustomerDirectory {
  constructor(private readonly store: CustomerStore) {}

  async findDisplayName(id: string): Promise<Option<string>> {
    const row = await this.store.findById(id);

    if (row === null || row.displayName === null) {
      return { kind: "none" };
    }

    return {
      kind: "some",
      value: row.displayName
    };
  }
}
~~~

Callers must handle the state explicitly:

~~~typescript
async function renderCustomerHeader(
  directory: CustomerDirectory,
  id: string
): Promise<void> {
  const result = await directory.findDisplayName(id);

  if (result.kind === "none") {
    render("Khách hàng");
    return;
  }

  render(result.value);
}
~~~

The API no longer uses an empty string to represent not-found. If permitted, an empty string can still be a value inside `some`; if names cannot be empty, validation must enforce the invariant before constructing the value.

### 5.1. When nullable is enough

In TypeScript, the following signature can express two states:

~~~typescript
function findLabel(key: string): string | null;
~~~

This can be a concise option when `null` is reserved exclusively for not-found and errors are thrown/rejected. However, strict null checks must be enabled and used consistently, alongside contract documentation.

An `Option` union can be easier to extend and clarify meaning in codebases with that convention. Do not invent a custom `Option` if the project already uses a standard abstraction.

### 5.2. Option does not replace validation

`Option` only says **whether a value is present or absent**. It does not guarantee the string inside is valid. If `some("")` is invalid for a display name, validate at the boundary or use a domain type like `NonBlankName`.

## 6. When there are multiple outcomes, use Result or a discriminated union

If callers need to distinguish not-found, invalid input, and operational errors, an explicit union can fit:

~~~typescript
type CustomerLookup =
  | { kind: "found"; displayName: string }
  | { kind: "not-found" }
  | { kind: "invalid-id" };
~~~

If the database can time out, you can add an error state or represent failures via Promise rejection per application convention:

~~~typescript
type LookupError =
  | { kind: "invalid-id" }
  | { kind: "unavailable"; retryable: boolean };

type LookupResult =
  | { ok: true; value: { displayName: string } }
  | { ok: false; error: LookupError };
~~~

Do not return `not-found` for an unavailable database. Callers can handle the two states differently: show a fallback when no profile exists, or retry/report an error when the service is unavailable.

### 6.1. Exhaustive caller example

~~~typescript
function displayLookup(result: CustomerLookup): string {
  switch (result.kind) {
    case "found":
      return result.displayName;
    case "not-found":
      return "Khách hàng";
    case "invalid-id":
      return "Mã khách hàng không hợp lệ";
  }
}
~~~

If a new state is added to the union, the compiler can help flag unhandled switches, depending on configuration and style. For important switches, `assertNever` can enforce exhaustive handling.

### 6.2. Do not turn every error into a giant union

If an API has dozens of provider error types, you do not necessarily expose all those details to the UI. Adapters can translate technical errors into a stable set of application errors. Expose only the distinctions callers genuinely need to act upon.

## 7. When an empty string is valid data

A **notes** field may allow empty strings. When a user deletes a note, empty can represent the new content after editing. If the API converts empty to `None`, it may turn a deletion into "no update."

Update contract example:

~~~typescript
type FieldUpdate<T> =
  | { kind: "unchanged" }
  | { kind: "set"; value: T }
  | { kind: "clear" };
~~~

For the note field:

~~~typescript
type NoteUpdate = FieldUpdate<string>;
~~~

Three states are expressed explicitly:

- `unchanged`: keep existing content;
- `set`: set new content, which may be an empty string if the domain allows it;
- `clear`: clear per domain semantics, such as setting `null` or removing the link.

Empty string and `clear` may share the meaning of clearing in a specific API, but that must be explicitly defined. Callers should never have to guess from the payload.

### 7.1. HTTP PATCH and partial updates

In a PATCH request, an omitted field usually means unchanged; a field present with an empty string is the submitted value; a `null` field may mean clear per schema. Exact semantics depend on the media type/API contract.

Do not assume every JSON PATCH follows the same rule. Document and test payloads with: missing field, `null`, empty, whitespace, and normal values.

## 8. Intentional sentinels differ from implicit empty strings

A sentinel can be valid if clearly defined and safely handled by callers. For example, an enum/union:

~~~typescript
type SearchLabel =
  | { kind: "available"; text: string }
  | { kind: "not-configured" };
~~~

This is clearer than using `" "` or `""` as an implicit signal. If a sentinel is a special string value like `"N/A"`, it risks colliding with real data and still needs documentation.

A **good sentinel** has these properties:

- a single, named meaning;
- cannot be confused with valid data, or collisions are handled;
- callers are guided on how to handle it;
- tests cover every branch;
- does not mask exceptions or operational states.

### 8.1. A default value is not always a sentinel

If a function returns `"Customer"` when not found, it has chosen a presentation policy. That may fit an API designed specifically to return display labels; however, it does not fit a domain lookup that needs to distinguish found/not-found.

Place fallbacks in the layer that actually owns that decision. Do not put UI labels into a repository just to spare callers from checking.

## 9. Centralizing validation at meaningful boundaries

A good API does not force every caller to re-validate the same invariant. Yet it must not skip checks at boundaries receiving untrusted data.

~~~mermaid
flowchart TD
  RAW["HTTP / JSON / Database / User Input"] --> PARSE["Parse and validate at boundary"]
  PARSE --> DOMAIN["Valid domain value"]
  DOMAIN --> USE["Use case"]
  USE --> VIEW["Presentation chooses fallback"]
  USE --> PORT["Port / adapter handles I/O"]
~~~

- **Input boundary:** check types, formats, bounds, and required fields.
- **Domain boundary:** protect invariants of value objects/entities.
- **Use case:** coordinate and handle results per contract.
- **Presentation:** choose fallbacks/labels for user experience.
- **Adapter:** translate errors and data types from external systems.

### 9.1. Value object for non-empty names

~~~typescript
class NonBlankName {
  private constructor(readonly value: string) {}

  static create(input: unknown): NonBlankName {
    if (
      typeof input !== "string" ||
      input.trim().length === 0
    ) {
      throw new Error("INVALID_DISPLAY_NAME");
    }

    return new NonBlankName(input.trim());
  }
}
~~~

Once created successfully, callers can trust that `NonBlankName` is non-empty under this invariant. It is not an arbitrary string. If user-entered whitespace must be preserved, the factory needs to keep the raw value and validate the canonical form separately.

### 9.2. Do not re-check already guaranteed invariants without reason

If a function only takes `NonBlankName`, repeating trim checks in every method can be redundant defensive programming. However, when data is deserialized or cast from outside, reconstruct the value object via the factory; static types do not validate runtime data.

### 9.3. Validate by boundary, not by layer count

You do not need to re-check the string in the controller, service, domain, repository, and presenter if each layer receives the same validated type. Yet every independent boundary accepting untrusted data must enforce its own contract.

The goal is **an invariant with a clear owner and validation point**, not eliminating all validation.

## 10. Refactoring legacy APIs while maintaining compatibility

If `getDisplayName(id): Promise<string>` is already used by consumers, changing it directly to `Promise<Option<string>>` can break compilation across all callers. Plan a phased migration.

### 10.1. Add a new API with clear semantics

~~~typescript
interface CustomerDirectoryV2 {
  findDisplayName(id: string): Promise<Option<NonBlankName>>;
}
~~~

The method name indicates a lookup; the return type distinguishes not-found. `NonBlankName` expresses the validated name invariant.

### 10.2. Keep the old wrapper during transition

~~~typescript
class CustomerDirectoryCompat {
  constructor(private readonly v2: CustomerDirectoryV2) {}

  async getDisplayName(id: string): Promise<string> {
    const result = await this.v2.findDisplayName(id);

    if (result.kind === "none") {
      return "";
    }

    return result.value.value;
  }
}
~~~

This wrapper preserves old behavior for legacy consumers. It is a time-bounded compatibility adapter; it requires a deprecation notice and a clear removal date. Do not let new consumers keep depending on the old sentinel.

### 10.3. Migrate callers according to their needs

Callers needing a fallback can handle `none` to render a label. Callers sending emails can skip not-found or return a business error per contract. Audit callers can log not-found. It is the same lookup result, yet consumer policies differ; that is why the API should pass explicit state rather than choosing an action for every caller.

### 10.4. Remove the wrapper when no consumers remain

Only remove the legacy API after verifying internal consumers, SDKs, plugins, and external integrations. Searching inside the repository does not prove there are no external consumers. For public APIs, use versioning/deprecation per release policy.
