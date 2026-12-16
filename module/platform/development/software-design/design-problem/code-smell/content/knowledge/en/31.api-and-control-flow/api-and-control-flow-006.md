# Identifying Functions Returning Multiple Hard-to-Distinguish Result Types Under a Contract

## Lesson objectives

A function can return multiple kinds of values: an object on success, `null` when there is no data, `false` when denied, a string code on error, or throw an exception in certain branches. This can look convenient because callers only invoke one function. However, if each result type lacks clear meaning, API consumers must guess what the data represents and write complex control-flow branches to infer state.

For example, an enrollment lookup function might return:

```ts
Enrollment | null | false | "NOT_FOUND" | "DENIED"
```

Looking at this signature alone, callers do not know when they will receive `null`, when they will receive `false`, or which strings are valid outcomes. If a change introduces a new state that callers fail to handle, bugs may appear only on rare paths.

The lesson **"Identifying Functions Returning Multiple Hard-to-Distinguish Result Types Under a Contract"** helps you read and evaluate API return contracts, recognize sentinel values or ambiguous union types, and design results that can be distinguished clearly by type and semantics. The content belongs to the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module: learn to identify Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks in responsibility and maintainability; verify with context, tests, and metrics before refactoring.

After this lesson, you will be able to:

- Spot functions returning multiple types without clearly specifying the meaning of each branch.
- Distinguish successful data, not found, ineligible, access denied, and technical failures.
- Evaluate the use of `null`, `undefined`, `false`, string codes, empty arrays, and exceptions in API contracts.
- Design discriminated unions or `Result` types with explicit states so TypeScript and callers check all branches completely.
- Decide when to return a business outcome and when to throw an exception.
- Clarify HTTP, async, side-effect, nullability, versioning, and backward-compatibility contracts.
- Refactor multi-branch callers without masking errors or unintentionally changing product behavior.
- Write tests for each outcome, verify exhaustive handling, and track metrics on errors/unhandled branches.

## 1. The return contract is the function's promise

A function does not promise only a return data type. It also promises **the meaning of each outcome**, the conditions under which that outcome is returned, and how callers are allowed to react.

Example:

```ts
function findEnrollment(id: string): Enrollment | null;
```

The contract can be understood as:

- Return `Enrollment` if a matching record is found.
- Return `null` if no record exists.
- Database or infrastructure failures are reported through a separate mechanism.

However, if the implementation also returns `false` when the user lacks permission, the string `WAITING` when the enrollment is unconfirmed, or `undefined` on a database timeout, the real contract is wider than the declared type. Callers are forced to know hidden conventions.

A good contract answers:

1. **What is success?** What data is returned and what invariants are guaranteed?
2. **What is no result?** Is this a normal case or an error?
3. **What is rejection?** Is it due to business rules, access permissions, or invalid input?
4. **What is a technical error?** How are timeouts, connection issues, schema mismatches, or programming bugs handled?
5. **What must the caller do?** Can it retry, display a message, prompt login, or halt the workflow?
6. **Are branches distinguishable?** Do the type system and tests help detect forgotten branches?

If these answers are unclear, the function likely has an **ambiguous result contract**.

## 2. Multiple return types are not automatically a code smell

A function returning a union type can be completely reasonable if variants are named and have clear semantics.

Example:

```ts
type ParseResult =
  | { ok: true; value: Config }
  | { ok: false; reason: "INVALID_JSON" | "MISSING_FIELD" };
```

Both branches are expected outcomes of parsing. Callers can distinguish them using `ok` and `reason`.

Conversely:

```ts
function parseConfig(input: string): Config | null | false | string;
```

Callers cannot tell whether a `string` is valid content, an error message, or a status code. The union has multiple members without providing a clear contract.

| Return shape | When it can be clear | When it becomes ambiguous |
| --- | --- | --- |
| Object or `null` | `null` means only not found | `null` is used for unauthorized, timeout, and corrupt data |
| Boolean | Function answers a single yes/no question | `false` represents multiple distinct causes |
| Union with discriminator | Each branch has its own name and payload | Callers must guess branches from field types or special values |
| `Result` type | Success and expected errors are distinguished | Error is only a free-form string without stable codes |
| Exception | Abnormal failures or inability to continue | Exceptions are used for every normal business outcome |
| Empty array | Zero items is a valid outcome | Empty array also means unloaded, failed, or unauthorized |

**Do not judge solely by the number of types.** Check whether callers can understand and handle each outcome under a stable contract.

## 3. Sentinel values that frequently cause confusion

A sentinel is a special value used to signal a state instead of normal data. Sentinels can be useful, yet easily create implicit contracts.

### 3.1. `null` and `undefined`

- `null` is commonly used to indicate absence under an explicit contract.
- `undefined` can indicate an unassigned field, an omitted value, or a non-existent result.
- Using both for different meanings forces callers to check two branches.
- If one branch returns `null` and another returns `undefined` depending on the data source, callers may accidentally miss a case.

Example:

```ts
function findById(id: string): Enrollment | null | undefined {
  if (id.length === 0) {
    return undefined;
  }

  const item = cache.get(id);
  return item ?? null;
}
```

Here `undefined` means empty input, whereas `null` means cache miss. The two states carry different meanings, yet the signature does not explain why they differ. If empty input is invalid, represent it as a validation error or a named outcome.

### 3.2. `false` and `null`

```ts
function getEnrollment(id: string): Enrollment | null | false;
```

If `null` means does not exist and `false` means insufficient permission, callers still must know the difference. Yet the return type does not explain why `false` appears and can easily be confused with another valid boolean value.

### 3.3. Empty strings and string codes

```ts
function loadDisplayName(id: string): string;
```

If a function returns `""` when not found, `"ACCESS_DENIED"` when unauthorized, and the display name on success, callers have to compare string contents to infer state. A real user name could also collide with a special code if conventions are uncontrolled.

### 3.4. Empty arrays

An empty array is typically a valid outcome for a list query with zero matching items. Do not automatically use it to mean:

- Data not yet loaded.
- Insufficient permissions.
- Data source error.
- Invalid filter.
- Service offline.

If these states matter to callers, a separate contract is needed.

### 3.5. Special numbers

Values such as `-1`, `0`, or `NaN` are sometimes used as sentinels. However, they can be valid data in another domain, or cause bugs when callers forget to check. Use typed outcome values instead of relying on magic numbers.

## 4. Running example: looking up a learner's enrollment

Suppose a use case lets a learner look up an enrollment by ID in the current tenant. Business outcomes:

- Enrollment found belonging to the current tenant and learner.
- Enrollment not found.
- Record exists, yet outside the scope the learner is allowed to view.
- Record exists, yet ineligible to proceed with an operation.
- Data source unavailable or returns malformed data.

These outcomes are not equivalent:

| Outcome | Meaning | Action caller may choose |
| --- | --- | --- |
| Found | Valid data exists | Display or continue use case |
| Not found | No record within query scope | Display not-found message |
| Forbidden | Access not permitted | Deny or request appropriate permission |
| Ineligible | Record exists but does not meet conditions | Explain business condition |
| Technical failure | Cannot determine result due to source failure | Controlled retry or report system error |

In the following examples, `Enrollment`, `EnrollmentStatus`, `EnrollmentLookup`, and `ViewModel` are domain/application types defined in their respective layers. Dependencies such as `database` and `currentLearnerId` are placeholders to keep focus on the return contract; persistence and authentication implementations are outside the scope of the snippets.

The initial implementation might be written as:

```ts
function findEnrollment(id: string): Enrollment | null | false | string {
  const row = database.find(id);

  if (!row) {
    return null;
  }

  if (row.learnerId !== currentLearnerId()) {
    return false;
  }

  if (row.status !== "CONFIRMED") {
    return "NOT_ELIGIBLE";
  }

  return row;
}
```

Callers must know:

- `null` means not found.
- `false` means unauthorized.
- `NOT_ELIGIBLE` means ineligible.
- `Enrollment` means success.

If `database.find` throws, there is also an exception branch not shown in the return type. The actual contract is therefore under-described.

**The problem is not having multiple outcomes. The problem is that outcomes are unnamed and poorly modeled.**

## 5. Designing a discriminated union for business outcomes

A clearer approach is creating a union with a discriminator field:

```ts
type EnrollmentLookupResult =
  | {
      kind: "FOUND";
      enrollment: Enrollment;
    }
  | {
      kind: "NOT_FOUND";
    }
  | {
      kind: "FORBIDDEN";
    }
  | {
      kind: "NOT_ELIGIBLE";
      currentStatus: EnrollmentStatus;
    };
```

The function can return:

```ts
function findEnrollment(
  query: EnrollmentLookup
): Promise<EnrollmentLookupResult>;
```

Each branch's meaning is expressed directly in the type:

- `FOUND` carries enrollment data.
- `NOT_FOUND` carries no record data.
- `FORBIDDEN` indicates the caller is not permitted to access it.
- `NOT_ELIGIBLE` carries the current status so the caller can explain the condition.

Technical errors can be represented via exceptions per application policy, or included in the union if callers must handle them as expected outcomes. What matters is **choosing one consistent approach and documenting the contract**.

### Why is a discriminator helpful?

- Callers do not guess types via `typeof` or string comparisons.
- Every outcome has a stable name.
- TypeScript narrows the type after checking `kind`.
- When a new outcome is added, exhaustive checks can catch unhandled callers.
- Tests can verify each branch explicitly.

## 6. Writing callers with explicit branches

```ts
async function showEnrollment(
  query: EnrollmentLookup
): Promise<ViewModel> {
  const result = await findEnrollment(query);

  switch (result.kind) {
    case "FOUND":
      return {
        state: "ready",
        title: result.enrollment.courseTitle
      };

    case "NOT_FOUND":
      return { state: "empty" };

    case "FORBIDDEN":
      return { state: "access-denied" };

    case "NOT_ELIGIBLE":
      return {
        state: "blocked",
        status: result.currentStatus
      };
  }
}
```

Each branch reflects a meaningful state. There is no need to check whether the result is a string, boolean, or object.

To enforce exhaustive handling, you can use a helper taking `never`:

```ts
function assertNever(value: never): never {
  throw new Error("UNHANDLED_RESULT_VARIANT");
}

function toViewModel(result: EnrollmentLookupResult): ViewModel {
  switch (result.kind) {
    case "FOUND":
      return { state: "ready", title: result.enrollment.courseTitle };
    case "NOT_FOUND":
      return { state: "empty" };
    case "FORBIDDEN":
      return { state: "access-denied" };
    case "NOT_ELIGIBLE":
      return { state: "blocked", status: result.currentStatus };
    default:
      return assertNever(result);
  }
}
```

If a new branch is added without updating the `switch`, TypeScript can report a compile error at the exhaustive check. This works best when the compiler is strictly configured and types are not cast to `any`.

**Note:** compile-time exhaustive checks do not replace runtime data validation. JSON from APIs or message brokers still needs parsing/validation.

## 7. When to use a `Result` type?

If a function has several expected errors that callers must handle, a general `Result` type can be used:

```ts
type Result<T, E> =
  | { ok: true; value: T }
  | { ok: false; error: E };
```

Example:

```ts
type EnrollmentError =
  | { code: "NOT_FOUND" }
  | { code: "FORBIDDEN" }
  | { code: "NOT_ELIGIBLE"; status: EnrollmentStatus };

type FindEnrollmentResult = Result<Enrollment, EnrollmentError>;
```

Usage:

```ts
const result = await reader.findById(query);

if (result.ok) {
  return renderEnrollment(result.value);
}

switch (result.error.code) {
  case "NOT_FOUND":
    return showNotFound();

  case "FORBIDDEN":
    return showAccessDenied();

  case "NOT_ELIGIBLE":
    return showIneligible(result.error.status);
}
```

`Result` fits when errors are part of the contract and callers can react by error code. However, do not turn every runtime failure into a giant enum. Programming bugs, invariant violations, or unrecoverable infrastructure failures may require exceptions and appropriate logging.

### How do discriminated unions and `Result` differ?

- Discriminated unions model both success and business states as peer variants.
- `Result` separates a success value from an error value.
- If "not found" is a normal query outcome, a union with `FOUND`/`NOT_FOUND` works well.
- If every non-success outcome is treated by callers as an operation error, `Result` can be clearer.
- There is no mandatory rule; choose based on use-case semantics and how callers process results.

## 8. Distinguishing business outcomes from technical failures

Do not collapse fundamentally different situations into a generic `ERROR` branch.

| Situation | Common classification | Why |
| --- | --- | --- |
| Record not found | Business outcome | Can be a normal query result |
| Not yet eligible | Business outcome | Caller can explain and guide next steps |
| Unauthorized | Security/authorization outcome | Must avoid data leakage and apply policy |
| Database timeout | Technical failure | Cannot conclude the record does not exist |
| Malformed JSON schema | Data/contract failure | Source did not uphold its promise |
| Null dereference bug | Programming defect | Should not be turned into a normal business outcome |
| Request cancelled | Control outcome | Caller may not need to show a standard error |

Dangerous example:

```ts
async function findEnrollment(id: string): Promise<Enrollment | null> {
  try {
    return await repository.findById(id);
  } catch {
    return null;
  }
}
```

If the repository times out, the function returns `null` and the caller displays "Not found." Users may try re-enrolling or support may investigate in the wrong direction.

If the contract states `null` means only not found, **do not use `null` to mask technical failures**.

## 9. When should you throw exceptions?

Exceptions usually fit failures preventing the operation from continuing under contract, or situations the caller cannot handle as a normal result at the call site.

Consider exceptions when:

- The database is unavailable and the use case cannot complete.
- Data from a source violates a critical invariant.
- A programming bug puts state into an invalid condition.
- An infrastructure dependency throws an error that an application boundary must classify/log.

Consider `Result` or a union when:

- Not found is a normal outcome.
- A business condition may not be met and the UI needs dedicated feedback.
- Callers must distinguish rejection codes to choose actions.
- The API is designed not to use exceptions for ordinary control flow.

Do not use exceptions as a substitute for every business condition, yet do not catch every exception and turn it into a generic `Result`.

### A pragmatic rule

**Expected outcomes that callers can handle** should normally be modeled in the contract. **Abnormal or locally unrecoverable failures** can be thrown and handled at an appropriate boundary.

Adjust this rule to the language, framework, and conventions of your system.

## 10. Do not lose semantics when standardizing return types

Suppose an old API returned:

```ts
Enrollment | null | false | "NOT_ELIGIBLE"
```

When refactoring, do not convert every unsuccessful branch into:

```ts
{ ok: false }
```

Callers lose the ability to distinguish:

- Not found.
- Unauthorized.
- Ineligible.
- Technical failure.

If the UI previously displayed different messages, collapsing outcomes can alter product behavior. Build a mapping table first:

| Old result | Verified meaning | New result |
| --- | --- | --- |
| `Enrollment` object | Found and permitted to view | `FOUND` |
| `null` | No record | `NOT_FOUND` |
| `false` | Not permitted to view | `FORBIDDEN` |
| `NOT_ELIGIBLE` | Status not eligible | `NOT_ELIGIBLE` + status |
| Repository exception | Data source failure | Exception/read error |

If you do not yet know what `false` represents, do not assign a meaning by guessing. Inspect callers, tests, logs, and change history to verify.

## 11. Not every query needs a multi-branch union

A simple function:

```ts
function findById(id: EnrollmentId): Promise<Enrollment | null>;
```

can be a good contract if:

- Not found is the only non-success outcome.
- Authorization is handled at another boundary and not masked.
- Infrastructure failures remain separate.
- Callers do not need to distinguish additional states.
- Nullability is checked at every call site.

Do not add a `Result` wrapper just to make an API look "enterprise." Every new abstraction carries cost: extra types, mappings, branches, and tests. Expand the contract only when genuinely distinct outcomes exist and callers need to know them.

| Need | Potentially suitable contract |
| --- | --- |
| Find or not found | `T` or `null` |
| Check a single yes/no condition | `boolean` |
| Success or a set of expected errors | `Result<T, E>` |
| Multiple distinct business outcomes | Discriminated union |
| Multiple ordered results | `Promise<readonly T[]>` |
| Streaming | `AsyncIterable<T>` |
| Abnormal failures | Exceptions per boundary |

These are guidelines, not rigid rules. The contract must match the operation's semantics.

## 12. Does a boolean return carry enough information?

A function named `canEnroll` can reasonably return a boolean if the caller only needs to know whether it can proceed.

However, if the UI must explain why enrollment is not allowed, a boolean can be too impoverished.

```ts
function canEnroll(course: Course, learner: Learner): boolean;
```

The caller knows only `true`/`false`. If `false` could mean the course is full, the learner lacks prerequisites, registration is closed, or the tenant forbids it, the caller has to invoke additional APIs to guess.

A richer outcome:

```ts
type EnrollmentEligibility =
  | { eligible: true }
  | { eligible: false; reason: "COURSE_FULL" }
  | { eligible: false; reason: "PREREQUISITE_MISSING" }
  | { eligible: false; reason: "REGISTRATION_CLOSED" };
```

The payload can be expanded if callers need explanatory data. Do not return excessive sensitive information; public reason codes must align with security contracts.

### Booleans remain right when a question truly has two states

For example, `isExpired` can return a boolean if multiple reasons do not need to be distinguished. If callers need to know which policy expired it, or if state is unknown due to source failure, a boolean is no longer sufficient.

## 13. Empty values and collection contracts

For list APIs:

```ts
function listEnrollments(filter: Filter): Promise<Enrollment[]>;
```

An empty array normally expresses a successful query with zero matching items. Do not return `null` for the same situation in another implementation if the contract specifies an array.

Document clearly:

- Is an empty list a valid outcome?
- Does the API distinguish unloaded from loaded?
- Are results paginated?
- Is ordering guaranteed?
- Can partial results be returned when a source fails?
- Is data a point-in-time snapshot?

If a loading state is needed, that belongs to UI/application workflow state rather than sneaking into a repository return type.

## 14. Async outcomes and cancellation

An async function may return:

```ts
Promise<Enrollment | null>
```

The contract should also clarify:

- Under what conditions does the Promise reject?
- Does a cancelled request reject, resolve a distinct outcome, or return `null`?
- Is timeout distinguished from cancellation?
- Can the caller retry?
- Are retries safe when the operation has side effects?
- Can results be stale due to caching?

Cancellation is not the same as not found. If a request is cancelled and the function returns `null`, callers may mistakenly assume the data does not exist.

An outcome type might be:

```ts
type LoadResult<T> =
  | { kind: "LOADED"; value: T }
  | { kind: "NOT_FOUND" }
  | { kind: "CANCELLED" };
```

Infrastructure failures can still reject per contract. Include `CANCELLED` in the union only if callers need to handle cancellation as an observable result at this layer.

## 15. HTTP contract: status codes and response bodies

It is normal for an HTTP API to use multiple status codes, provided those codes carry stable meanings.

For example, an enrollment lookup endpoint might use:

| HTTP status | Potential meaning | Note |
| --- | --- | --- |
| `200` | Found and data returned | Body matches published schema |
| `404` | Not found within permitted scope | May be used to avoid leaking resource existence |
| `403` | Caller identified but lacks permission | Policy may choose `404` over `403` |
| `400` | Invalid request | Do not use for infrastructure errors |
| `401` | Unauthenticated | Distinct from lacking permission on a resource |
| `409` | Business state conflict | Body needs clear error code |
| `429` | Rate limited | Can include `Retry-After` |
| `5xx` | Server/dependency error | Never turn into `404` |

This table is an illustrative option; real APIs must obey product contracts and security policies. In particular, returning `403` vs. `404` can be an intentional choice to prevent resource enumeration.

### Bodies also need a discriminator or error code

```json
{
  "error": {
    "code": "ENROLLMENT_NOT_ELIGIBLE",
    "message": "Enrollment cannot be confirmed in its current state"
  }
}
```

Callers should rely on stable codes rather than parsing message text to drive control flow. Messages can be localized or reworded; codes belong to a versioned contract.

## 16. Do not use exception messages as discriminators

Fragile example:

```ts
try {
  await confirmEnrollment(id);
} catch (error) {
  if (error instanceof Error && error.message.includes("not found")) {
    return showNotFound();
  }
}
```

Messages are for log readers and diagnostics, not protocols. They can change language, wording, or add context and unintentionally break callers.

Use error classes or error codes:

```ts
class EnrollmentNotFoundError extends Error {
  readonly code = "ENROLLMENT_NOT_FOUND";
}

class EnrollmentConflictError extends Error {
  readonly code = "ENROLLMENT_CONFLICT";
}
```

Or use a `Result` type if those errors are expected outcomes. What matters is **a stable, typed discriminator**, not one specific technique.

## 17. Avoid overly broad, uncontrollable union types

A contract like:

```ts
type ApiResult =
  | Enrollment
  | Course
  | Payment
  | string
  | number
  | boolean
  | null
  | undefined;
```

gives callers no idea what data the operation returns. It can signal a multi-responsibility function, an under-constrained generic API, or an abstraction merging unrelated use cases.

Ask:

- Should methods be split by responsibility?
- Do these results belong to the same domain concept?
- Must callers constantly use `typeof`, `in`, `instanceof`, and sentinel checks?
- Can a discriminated result object be introduced?
- Are `unknown`/`any` being used to dodge the contract?
- Can generic types be retained while constraining error/result shapes?

Do not force every operation into a single `execute` returning `unknown` just to have one interface.

## 18. Long Method and branching on result handling

An ambiguous return value often forces callers into long conditional chains:

```ts
const result = await findEnrollment(id);

if (result === null) {
  // ...
} else if (result === false) {
  // ...
} else if (result === "NOT_ELIGIBLE") {
  // ...
} else if (typeof result === "string") {
  // ...
} else {
  // ...
}
```

When a new outcome is added, many callers must be updated. Nested branches make methods long, hard to read, and error-prone.

This can lead to **Long Method** or **Repeated Conditionals**. However, do not merely Extract Method to hide ambiguity. Clarify the contract first, then extract outcome handlers if each branch has distinct responsibilities.

A `switch` on a discriminator is usually easier to review than a chain of type checks and special values.

## 19. Duplicate Code and inconsistent outcome handling

If multiple controllers independently interpret `null`, `false`, string codes, and exceptions, they may duplicate mapping logic.

Example:

- Controller A treats `false` as forbidden.
- Controller B treats `false` as not found.
- Controller C treats any string as a message.
- A background job ignores `null` yet retries exceptions.

This creates Duplicate Code and **behavioral inconsistency**. When standardizing, place mapping at the right application/API boundary. You do not necessarily need a global utility that knows every screen; each use case can have its own presentation while sharing the same input semantics.

## 20. Result ownership and sensitive data

An outcome might carry internal data the caller is not permitted to see. Example:

```ts
type LookupResult =
  | { kind: "FOUND"; enrollment: Enrollment }
  | { kind: "FORBIDDEN"; actualOwnerId: string };
```

Returning `actualOwnerId` in the `FORBIDDEN` branch may accidentally leak information. An explicit `Result` type is not automatically secure.

Check:

- Is the caller allowed to know the record exists?
- Do error codes leak tenant or user IDs?
- Do logs record sensitive payloads?
- Is authorization failure distinguished from not-found per policy?
- Do DTOs contain internal fields unnecessary for callers?
- Is the adapter returning full domain entities over a public API?

Contracts must be both explicit and compliant with security boundaries.

## 21. Step-by-step refactoring from sentinels to Result

A safe roadmap:

1. **Find all callers** of the function and document how each interprets every value.
2. **Read the implementation and tests** to determine the actual meanings of `null`, `false`, strings, exceptions, and special values.
3. **Create an outcome matrix** covering success, not found, forbidden, ineligible, cancellation, and technical failures if applicable.
4. **Confirm semantics with domain/API owners**; do not infer meanings from string names.
5. **Design the new type** with a discriminator and minimal required payload.
6. **Write contract tests** for every outcome and infrastructure failures.
7. **Add an adapter or new method** if the legacy API is publicly consumed.
8. **Migrate callers in batches**, verifying display behavior and retries.
9. **Monitor remaining legacy branch usage** before deprecating or removing.
10. **Remove old sentinels** once consumers and compatible versions are confirmed.

Never alter public return types without checking SDKs, plugins, serialization, and consumers outside the repository.

### Compatibility adapter

If you need to keep the legacy API during transition, create an adapter converting the new `Result` to the old contract:

```ts
async function findEnrollmentLegacy(
  query: EnrollmentLookup
): Promise<Enrollment | null | false> {
  const result = await findEnrollmentResult(query);

  switch (result.kind) {
    case "FOUND":
      return result.enrollment;
    case "NOT_FOUND":
      return null;
    case "FORBIDDEN":
      return false;
  }
}
```

This applies only when the old contract genuinely defined `null` and `false` with those two meanings. The adapter needs an owner, tests, and a compatibility deadline; kept forever, it becomes a Middle Man maintaining two parallel contracts.

## 22. Testing every outcome

A test suite should cover each published variant.

| Case | Expected outcome | What caller must prove |
| --- | --- | --- |
| Record found | `FOUND` | Uses data properly |
| Record missing | `NOT_FOUND` | Shows empty/not-found state |
| Unauthorized | `FORBIDDEN` or equivalent policy | Leaks no data |
| Ineligible | `NOT_ELIGIBLE` | Shows appropriate reason |
| Timeout | Technical failure | Does not falsely show not found |
| Malformed schema response | Invalid data error | Does not construct fake objects |
| Cancelled request | `CANCELLED` if in contract | Does not show fake business errors |

Example:

```ts
test("not found is distinct from a source failure", async () => {
  const missing = await findEnrollmentResult({
    enrollmentId: "E-MISSING",
    tenantId: "T-1"
  });

  expect(missing).toEqual({ kind: "NOT_FOUND" });

  repository.findById = async () => {
    throw new Error("database unavailable");
  };

  await expect(
    findEnrollmentResult({
      enrollmentId: "E-1",
      tenantId: "T-1"
    })
  ).rejects.toThrow();
});
```

This is pseudocode; real tests should use dependency injection or isolated fakes instead of mutating methods directly on a singleton. The main point is preventing technical failures from turning into `NOT_FOUND`.

## 23. Testing exhaustive handling and contract evolution

When a new outcome is added, every critical caller must be evaluated. TypeScript can help with `never`:

```ts
function assertNever(value: never): never {
  throw new Error("UNHANDLED_VARIANT");
}
```

If the union type expands, switches with exhaustive checks fail to compile until the new branch is handled.

However, with versioned APIs or runtime JSON, a consumer might run an older version and receive a new code. Clarify:

- How are unknown outcomes handled?
- Is there a version in the response?
- Can forward compatibility use an `UNKNOWN` branch?
- Should stable error codes and safe fallbacks be used?
- Are unknown outcomes logged/metered for monitoring?

**Compile-time exhaustive handling applies only to the types known to the compiler.** It does not automatically protect consumers running a different version.

## 24. Signals for measuring ambiguous result contracts

| Signal | What it may suggest | Limitation |
| --- | --- | --- |
| Number of union types lacking a discriminator | Callers must infer by type/value | Small unions can still be clear in context |
| Number of distinct sentinels | Multiple hidden states | Some sentinels have valid contracts |
| Callers checking both `null` and `false` | Overlapping semantics | Must inspect implementation and callers |
| Magic strings being compared | Unstandardized error/result codes | Stable code strings can be valid |
| Exceptions caught and turned into `null` | Technical errors may be masked | Must inspect specific exceptions |
| Repeated branches across callers | Scattered outcome mapping | Each UI may present differently |
| Outcomes lacking tests | Contract unprotected | Tests might live at the integration layer |
| Adding an outcome edits many callers | API may trigger Shotgun Surgery | Public contract changes sometimes require updates |
| Runtime errors from unhandled branches | Missing exhaustive handling | Needs trace and root cause |
| Rate of `UNKNOWN` responses | Version mismatch or stale clients | Not automatically a server bug |

There is no universal threshold like "more than three union members is a smell." Measure **how much callers must guess meanings and the blast radius when contracts change**.

## 25. Common mistakes

### 25.1. Turning everything into `Result`

If a function only looks up one record and `null` is the sole non-success outcome, adding a `Result` wrapper may just add verbosity. Use abstractions when real distinctions are needed.

### 25.2. Using a single generic `ERROR` code

A single `ERROR` branch hides the difference between not found, forbidden, validation, and source unavailable. Callers cannot pick the right action.

### 25.3. Returning an empty object when not found

A fake object can pass `null` checks and trick callers into treating it as valid data. Use explicit outcomes.

### 25.4. Catching every exception and returning `false`

This lumps timeouts, bugs, and permission errors together. It can also cause systems to fail open or fail closed contrary to policy.

### 25.5. Branching control flow on messages

Messages are not stable discriminators. Use error classes/codes or `Result` types.

### 25.6. Using booleans when callers need reasons

If callers must invoke extra APIs to infer why `false` was returned, consider an eligibility result with reason codes.

### 25.7. Creating unions with unrelated data

Overly broad unions often signal a function doing multiple responsibilities. Split operations or define results per use case.

### 25.8. Forgetting compatibility

Replacing `null` with an exception or changing response bodies can break consumers. Use versioning/deprecation and contract tests.

## 26. Diagnostic and selection workflow

```mermaid
flowchart TD
    A["Function has multiple types or sentinels"] --> B["List outcomes from implementation and callers"]
    B --> C["Determine meaning of each outcome"]
    C --> D{"Are outcomes distinct and contracted?"}
    D -- "Yes" --> E["Keep current type; add missing tests"]
    D -- "No" --> F["Separate business outcomes from technical failures"]
    F --> G{"Must callers handle each outcome separately?"}
    G -- "No" --> H["Use minimal meaningful type"]
    G -- "Yes" --> I["Design discriminated union or Result"]
    I --> J["Write exhaustive/contract tests"]
    H --> J
    J --> K["Migrate callers and protect compatibility"]
```

Review steps:

1. List the static return type and every runtime value the implementation can produce.
2. Find callers, including callbacks, jobs, API adapters, and external module consumers when present.
3. Write an outcome matrix with meaning, conditions, payload, and caller action.
4. Separate business outcomes from technical errors and cancellation.
5. Choose the minimal contract with clear discriminators or nullability.
6. Check whether callers can handle branches exhaustively.
7. Write tests for each branch and technical failures.
8. Evaluate side effects, permissions, retries, versioning, and compatibility.
9. Migrate callers incrementally and monitor legacy branches.
10. Re-examine Long Method, Duplicate Code, and Shotgun Surgery once the contract is clear.

### Review note template

```text
Function/API:
  [...]

Current return type:
  [...]

Actual outcomes:
  - Value:
    Meaning:
    Condition:
    Callers:
  - Value:
    Meaning:
    Condition:
    Callers:

Business outcomes:
  [...]

Technical errors:
  [...]

Proposed contract:
  [...]

Compatibility:
  [callers, SDK, versioning, serialization]

Tests:
  [each outcome, technical failure, unknown variant]

Unverified items:
  [...]
```

## 27. Practice exercise: checking enrollment eligibility

A legacy function is used in controllers and background jobs:

```ts
type LegacyCheck =
  | Enrollment
  | null
  | false
  | "WAITING"
  | "CLOSED";

function checkEnrollment(
  enrollmentId: string
): Promise<LegacyCheck> {
  // Implementation omitted.
  throw new Error("not implemented");
}
```

Details from legacy documentation (exercise assumptions):

- `Enrollment` object: found and confirmed.
- `null`: not found.
- `false`: current learner lacks permission to view.
- `WAITING`: enrollment is awaiting payment.
- `CLOSED`: enrollment period is closed.
- Database timeout: Promise rejects.
- Some callers currently only perform falsy checks and treat every falsy case as not found.

### Questions

1. List all business outcomes and technical failures.
2. Why do falsy checks erase the difference between `null` and `false`?
3. If callers must display `WAITING` and `CLOSED` differently, is a boolean sufficient?
4. Design a discriminated union with `FOUND`, `NOT_FOUND`, `FORBIDDEN`, `WAITING`, and `CLOSED`.
5. Should database timeout be represented as an outcome or an exception in this contract? Explain why.
6. Write an exhaustive `switch` converting the result into a `ViewModel`.
7. Write tests for each outcome and a test proving timeout does not become `NOT_FOUND`.
8. If a public API currently returns `LegacyCheck`, how would you migrate via versioning/deprecation?
9. If a background job only needs to know whether enrollment can proceed, should it use the full result or a dedicated policy function?
10. Give an example where `null` is a sufficiently clear contract without a `Result` wrapper.

### Reference hints

- Falsy checks conflate `null` and `false`, even though they carry distinct meanings per exercise assumptions.
- `WAITING` and `CLOSED` are business outcomes with distinct reasons; callers may need different actions.
- A union with a discriminator lets callers inspect each branch cleanly.
- Database timeout is a technical error; it must never be turned into `NOT_FOUND`.
- The background job can call a policy function returning eligibility if it only needs a decision, though policy should retain reasons if operations need visibility.
- Public APIs require compatibility adapters or a new version; never change return types silently.
- `T | null` fits when not found is the sole non-success outcome and other errors stay separate.

## 28. Key takeaways

A function returning multiple result types is not automatically a code smell. Problems arise when **callers cannot distinguish the meaning of each result under a stable contract**, must infer from sentinels, special strings, or exception messages, or miss branches as the API evolves.

Before refactoring, ask:

1. **What does each return value actually mean, and under what conditions is it produced?**
2. **Which outcomes are normal business outcomes, and which are technical errors?**
3. **Do callers need to handle each outcome differently?**
4. **Can clear nullability, a narrowly scoped boolean, a `Result` type, or a discriminated union be used?**
5. **Do the type system and tests catch newly added unhandled branches?**
6. **Does changing the contract preserve permissions, side effects, retries, versioning, and compatibility?**

The goal is not making every function return a single type. The goal is ensuring **every outcome has a clear meaning, callers know how to react, technical errors are never masked, and contract changes can be verified by types, tests, and usage evidence**.
