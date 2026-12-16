# Distinguishing Legitimate Absent Data from Errors Masked by Default Values

An order-creation API lets customers submit a discount code. If a customer **omits the code**, the system can treat that as no promotion applied and continue with zero discount. However, if the customer submits a non-existent code, an expired code, or the code-verification service is disconnected, the system should not silently treat all three cases as "no code." Those are different outcomes and may require different handling.

Another example is retry configuration. If the configuration omits the retry count, the application can use a default value of 3. If an operator explicitly sets 0 to disable retries, the application must preserve 0. If the configuration contains the string `abc` or a negative number, substituting a default masks a configuration error and makes the system behave differently from what the operator intended.

This is an issue of **absent data, default values, and error-handling flow**. Non-existent data can be a legitimate outcome; an error is the system's inability to perform an operation or verify a condition. When default operators, optional chaining, or overly broad catch blocks are used, code can turn a failure into an apparently valid value. As a result, the application proceeds with bad data, misses alerts, or makes wrong business decisions.

This lesson belongs to the **API and Control Flow** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** course. The course teaches identifying Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks in responsibility and maintainability; learners verify with context, tests, and metrics, then choose appropriate refactoring techniques. The focus of this lesson is **explicitly modeling absent, invalid, and failed states; choosing defaults per contract; and keeping control flow from masking errors**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish an omitted value, a `null` value, an empty string, `0`, `false`, invalid data, and a read failure.
2. Choose appropriate default operators, understanding the difference between OR, nullish coalescing, and property presence checks.
3. Determine when absent data is a normal business outcome and when it violates the contract.
4. Represent outcomes using `Option`/`Maybe`, `Result`, or discriminated unions to distinguish not-found from failure.
5. Avoid catching errors and returning `null`, an empty array, `0`, or a default value without an explicit policy.
6. Design API requests/responses, PATCH semantics, configuration, and repository contracts with clear absent/null/invalid semantics.
7. Write unit tests, contract tests, and integration tests for missing data, bad data, and dependency failures.
8. Evaluate the impact on logging, metrics, retries, HTTP statuses, and operability when an error is turned into fake valid data.

## 2. Four states often conflated by mistake

When a field or result has no value, distinguish at least four situations:

| State | Meaning | Example |
| --- | --- | --- |
| **Absent** | Caller did not provide the field or request a value | `couponCode` omitted |
| **Present but empty/null** | Caller provided the field, with an empty or `null` value per contract | `couponCode` is `""`; `displayName` is `null` |
| **Not found** | Query executed successfully, but no matching record exists | Order not found by ID |
| **Failure** | Unable to complete the operation or verify the result | Database timeout, malformed JSON, access denied |

Not every API needs all four states. A field may specify that `null` and absent are equivalent. However, **equivalence must be a contract decision**, not an accidental assumption from using a convenient operator.

### 2.1. Absent is not always an error

An optional field may be absent because:

- The user did not select an option.
- Configuration has a documented default.
- A query did not request that filter.
- A result may not exist per business rules.
- A PATCH request only intends to update a subset of fields.

In these cases, absence has a clear meaning and code should represent it as a normal state.

### 2.2. Absent can also violate the contract

If an endpoint requires `orderId`, missing `orderId` is an input error. If a service needs `currency` to compute prices and the request lacks `currency`, it cannot guess `VND` merely because most past orders used `VND`. Required fields must be validated at the ingestion boundary.

### 2.3. Not found does not equal infrastructure failure

A repository can query successfully and find no order. That is an outcome that can map to `404` or another business outcome. If the database loses connection, the system does not know whether the order exists; returning `null` loses vital information.

## 3. What can default operators hide?

### 3.1. OR matches any falsy value

~~~ts
const retryLimit = config.retryLimit || 3;
~~~

The OR operator picks the right-hand side whenever the left-hand side is falsy. Values such as `0`, `false`, `""`, `NaN`, `null`, and `undefined` can all trigger the default.

If `retryLimit` equal to `0` means **disable retries**, this snippet turns that intent into 3 retries. This is not a syntax error; it is a semantic bug caused by applying a default under the wrong condition.

### 3.2. Nullish coalescing only defaults on `null` or `undefined`

~~~ts
const retryLimit = config.retryLimit ?? 3;
~~~

This preserves `0`, `false`, and empty strings. It fits better if the contract states that only **no value** or **`null`** falls back to the default. However, if `null` means "the user asked to clear the setting" or "invalid value," nullish coalescing can still hide that distinction.

### 3.3. Defaults do not replace validation

~~~ts
const timeoutMs = config.timeoutMs ?? 3_000;
~~~

If `timeoutMs` is the string `"fast"`, the operator still returns that string. When runtime types are untrusted, parse and validate before using. A valid default does not turn mistyped data into valid data.

### 3.4. Comparing handling approaches

| Expression | Uses default when | What can it hide? |
| --- | --- | --- |
| `value` OR `fallback` | Any falsy value | `0`, `false`, empty string, `NaN` |
| `value` nullish-coalesce `fallback` | `null` or `undefined` | Fails to distinguish `null` from absent |
| `value` optional-chain | Preceding object is `null`/`undefined` | May hide a required object being missing |
| `value` truthy check | Value is not truthy | May treat `0` or `false` as absent |
| explicit property check | Whether the field was supplied | Preserves distinction between absent and present |
| schema/parser validation | Whether the value satisfies the contract | Does not hide errors if parser returns clear errors |

## 4. Retry configuration scenario: conditional defaults

Suppose an application has the following configuration rules:

- `retryLimit` omitted: default to 3.
- `retryLimit = 0`: no retries.
- `retryLimit` from 1 to 5: allowed number of retries.
- `null`, string, negative number, or number greater than 5: invalid configuration.

### 4.1. Buggy version: falsy treated as absent

~~~ts
type RawRetryConfig = {
  retryLimit?: number | null;
};

function retryCountBefore(config: RawRetryConfig): number {
  return config.retryLimit || 3;
}

console.log(retryCountBefore({}));                 // 3
console.log(retryCountBefore({ retryLimit: 0 }));  // 3: wrong intent
console.log(retryCountBefore({ retryLimit: 2 }));  // 2
~~~

When `retryLimit` is `0`, the code overrides the operator's explicit intent. If the system is sending payment requests, extra retries can cause unintended side effects or extra load.

### 4.2. Nullish coalescing alone is still insufficient

~~~ts
function retryCountStillAmbiguous(config: RawRetryConfig): number {
  return config.retryLimit ?? 3;
}

console.log(retryCountStillAmbiguous({}));                  // 3
console.log(retryCountStillAmbiguous({ retryLimit: 0 }));   // 0
console.log(retryCountStillAmbiguous({ retryLimit: null }));// 3
~~~

This snippet preserves `0` but conflates **`null`** with **absent**. If the contract says `null` means "clear override and use default," that is valid. If `null` is a configuration error, it still hides the error. Define semantics before choosing an operator.

## 5. Parsing configuration from `unknown` and returning explicit errors

TypeScript declarations do not validate JSON files, environment variables, or secret stores. Treat external data as **`unknown`** and parse it into validated configuration.

### 5.1. Result model

~~~ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type RetryConfigError =
  | "INVALID_CONFIG_OBJECT"
  | "INVALID_RETRY_LIMIT";

type RetryConfig = Readonly<{
  retryLimit: number;
}>;

const DEFAULT_RETRY_LIMIT = 3;

function parseRetryConfig(raw: unknown): Result<RetryConfig, RetryConfigError> {
  if (
    typeof raw !== "object" ||
    raw === null ||
    Array.isArray(raw)
  ) {
    return { ok: false, error: "INVALID_CONFIG_OBJECT" };
  }

  const config = raw as Record<string, unknown>;
  const hasRetryLimit = Object.prototype.hasOwnProperty.call(
    config,
    "retryLimit"
  );

  if (!hasRetryLimit) {
    return {
      ok: true,
      value: { retryLimit: DEFAULT_RETRY_LIMIT }
    };
  }

  const value = config.retryLimit;
  if (
    typeof value !== "number" ||
    !Number.isInteger(value) ||
    value < 0 ||
    value > 5
  ) {
    return { ok: false, error: "INVALID_RETRY_LIMIT" };
  }

  return { ok: true, value: { retryLimit: value } };
}
~~~

The parser applies the default only when the property is genuinely not provided. If the field is present with `null`, a string, a negative number, or an out-of-range number, the parser returns an error. `0` is preserved intact.

### 5.2. Why use `hasOwnProperty`?

Checking property presence differs from reading its value:

- Property does not exist: configuration did not specify `retryLimit`.
- Property exists with `undefined`: may come from internal caller code, though JSON cannot represent `undefined`.
- Property exists with `null`: caller explicitly supplied `null`.
- Property exists with `0`: caller explicitly disabled retries.

With standard JSON, absent and `undefined` are generally indistinguishable on the wire; in JavaScript objects, however, they can differ. The parser must explicitly decide what is accepted.

### 5.3. Using the parser at the composition root

~~~ts
const parsed = parseRetryConfig(JSON.parse('{"retryLimit":0}'));

if (!parsed.ok) {
  throw new Error("APPLICATION_CONFIGURATION_INVALID: " + parsed.error);
}

const retryLimit = parsed.value.retryLimit;
~~~

In a real application, `JSON.parse` can also throw `SyntaxError`. Catch syntax errors at the configuration loading boundary and report the offending file/setting instead of turning malformed configuration into an empty object. The snippet illustrates validation after JSON has been parsed successfully.

## 6. Missing data and query errors: `Result<Option<T>, E>`

A repository looking up an `Order` by ID has at least three outcomes:

1. **Found:** query succeeded and an `Order` exists.
2. **Not found:** query succeeded and no `Order` exists.
3. **Failed:** query could not complete, e.g., timeout or database unavailable.

If the repository only returns `Order | null` and catches all errors to return `null`, consumers cannot distinguish not-found from failed.

### 6.1. Clear contract

~~~ts
type Order = Readonly<{
  id: string;
  totalCents: number;
}>;

type RepositoryError =
  | "DATABASE_UNAVAILABLE"
  | "QUERY_FAILED";

interface OrderRepository {
  findById(id: string): Promise<Result<Order | null, RepositoryError>>;
}
~~~

Here:

- A `Result` error represents a failed query.
- A `Result` success with `null` represents a successful query with nothing found.
- A `Result` success with `Order` represents found.

This is the form **`Result<Option<Order>, RepositoryError>`**. In TypeScript, `null` is a lightweight `Option` representation; larger systems can use a discriminated union for greater clarity.

### 6.2. Do not catch and return `null`

~~~ts
async function findOrderBad(
  repository: OrderRepository,
  id: string
): Promise<Order | null> {
  try {
    const result = await repository.findById(id);
    if (!result.ok) return null;
    return result.value;
  } catch {
    return null;
  }
}
~~~

This snippet collapses database unavailability, query failure, and not-found into a single `null` result. The controller might return `404` even though the database is actually down. Monitoring also loses error signals.

### 6.3. Control flow preserving the distinction

~~~ts
async function getOrder(
  repository: OrderRepository,
  id: string
): Promise<Order> {
  const result = await repository.findById(id);

  if (!result.ok) {
    throw new Error("ORDER_LOOKUP_FAILED: " + result.error);
  }

  if (result.value === null) {
    throw new Error("ORDER_NOT_FOUND");
  }

  return result.value;
}
~~~

In a codebase using `Result` throughout, the function can return `Result` instead of throwing. What matters is not conflating failure with not-found. The HTTP layer maps both cases according to the API contract.

## 7. Representing three states with a discriminated union

When `null` is not expressive enough, use a named result type:

~~~ts
type LookupResult<T> =
  | Readonly<{ kind: "found"; value: T }>
  | Readonly<{ kind: "not_found" }>
  | Readonly<{ kind: "failed"; reason: "unavailable" | "query_error" }>;

async function lookupOrder(
  repository: OrderRepository,
  id: string
): Promise<LookupResult<Order>> {
  const result = await repository.findById(id);
  if (!result.ok) {
    return {
      kind: "failed",
      reason: result.error === "DATABASE_UNAVAILABLE"
        ? "unavailable"
        : "query_error"
    };
  }
  if (result.value === null) return { kind: "not_found" };
  return { kind: "found", value: result.value };
}
~~~

Consumers are forced to inspect each branch:

~~~ts
function describeLookup(result: LookupResult<Order>): string {
  switch (result.kind) {
    case "found":
      return "Found order " + result.value.id;
    case "not_found":
      return "No matching order";
    case "failed":
      return "Lookup failed: " + result.reason;
    default:
      return assertNever(result);
  }
}

function assertNever(value: never): never {
  throw new Error("UNHANDLED_LOOKUP_RESULT");
}
~~~

An exhaustive `switch` lets the compiler warn when a new state is added. It also makes control flow easier to read: missing value is just one branch; errors are handled separately.

## 8. Discount codes: no code submitted vs. invalid code

In the order example:

- `couponCode` omitted: customer did not request a discount; a discount of `0` is valid.
- Empty string submitted: may be an input error if the field was sent.
- Non-existent code submitted: return a clear business error.
- Expired code submitted: return an error per policy.
- Coupon verification service down: this is a dependency failure, not a discount of `0`.

### 8.1. Lookup result contract

~~~ts
type Coupon = Readonly<{
  code: string;
  discountCents: number;
  active: boolean;
}>;

type CouponError =
  | "COUPON_SERVICE_UNAVAILABLE"
  | "COUPON_QUERY_FAILED";

interface CouponRepository {
  findByCode(code: string): Promise<Result<Coupon | null, CouponError>>;
}

type DiscountResult =
  | Readonly<{ kind: "no_coupon"; discountCents: 0 }>
  | Readonly<{ kind: "applied"; discountCents: number }>
  | Readonly<{ kind: "rejected"; reason: "empty_code" | "unknown" | "expired" }>
  | Readonly<{ kind: "failed"; reason: CouponError }>;
~~~

### 8.2. Calculating discount without swallowing errors

~~~ts
async function resolveDiscount(
  code: string | undefined,
  coupons: CouponRepository
): Promise<DiscountResult> {
  if (code === undefined) {
    return { kind: "no_coupon", discountCents: 0 };
  }

  const normalized = code.trim();
  if (normalized.length === 0) {
    return { kind: "rejected", reason: "empty_code" };
  }

  const lookup = await coupons.findByCode(normalized);
  if (!lookup.ok) {
    return { kind: "failed", reason: lookup.error };
  }
  if (lookup.value === null) {
    return { kind: "rejected", reason: "unknown" };
  }
  if (!lookup.value.active) {
    return { kind: "rejected", reason: "expired" };
  }

  return {
    kind: "applied",
    discountCents: lookup.value.discountCents
  };
}
~~~

If a product wants to treat an empty string identically to absent, that can be explicitly specified in the API parser. This example intentionally distinguishes them because the field was supplied without a valid code. There is no single rule for every product; **correctness means following the contract and preserving necessary information**.

### 8.3. Callers must handle `failed` separately

~~~ts
function discountAmount(result: DiscountResult): number {
  switch (result.kind) {
    case "no_coupon":
      return 0;
    case "applied":
      return result.discountCents;
    case "rejected":
      throw new Error("COUPON_REJECTED: " + result.reason);
    case "failed":
      throw new Error("COUPON_LOOKUP_FAILED: " + result.reason);
    default:
      return assertNever(result);
  }
}
~~~

Do not turn the `failed` branch into `0` merely so checkout can keep going. If the business wants a mode allowing orders without coupons when the promotion service fails, that is a **degradation policy** that must be documented, measured, and tested separately.

## 9. PATCH API: absent, `null`, and value can carry three meanings

A profile update endpoint has a `displayName` field. The contract may define:

- Field absent: keep current name.
- Field `null`: clear display name.
- Field non-empty string: update name.
- Field empty string or wrong type: reject.

### 9.1. Using a partial object while checking property presence

~~~ts
type Profile = {
  displayName: string | null;
};

type PatchProfileInput = {
  displayName?: string | null;
};

function applyProfilePatch(
  current: Profile,
  patch: PatchProfileInput
): Profile {
  if (!Object.prototype.hasOwnProperty.call(patch, "displayName")) {
    return current;
  }

  if (patch.displayName === null) {
    return { ...current, displayName: null };
  }

  if (
    typeof patch.displayName !== "string" ||
    patch.displayName.trim().length === 0
  ) {
    throw new Error("INVALID_DISPLAY_NAME");
  }

  return { ...current, displayName: patch.displayName.trim() };
}
~~~

Writing `displayName = patch.displayName ?? current.displayName` would interpret a request to clear the name with `null` as keeping the existing name. This is a common semantic bug in PATCH endpoints.

### 9.2. JSON has no `undefined`

In JSON, omitted fields simply do not appear; JSON has no `undefined` literal. However, JavaScript code can build objects with an existing property whose value is `undefined`. The API parser should decide whether to accept that case rather than accidentally treating it as absent.

### 9.3. PATCH does not always mean `null` clears

Some APIs treat `null` and absent as equivalent, some use `null` to clear, and some disallow `null`. Document it in OpenAPI/JSON Schema and contract tests. Do not infer PATCH semantics solely from the HTTP method name or TypeScript optional property syntax.

## 10. Default values in APIs: when are they valid?

Defaults can be part of the contract rather than a way to hide errors. For example, a search endpoint with an optional `pageSize`:

- Absent: use `20`.
- `0`: invalid because `pageSize` must be from `1` to `100`.
- `101`: invalid.
- `"many"`: wrong type.
- `null`: per contract, may be rejected.

### 10.1. Query parameter parser

~~~ts
type PageSizeError = "INVALID_PAGE_SIZE";

function parsePageSize(raw: string | null): Result<number, PageSizeError> {
  if (raw === null) {
    return { ok: true, value: 20 };
  }

  if (!/^\d+$/.test(raw)) {
    return { ok: false, error: "INVALID_PAGE_SIZE" };
  }

  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value < 1 || value > 100) {
    return { ok: false, error: "INVALID_PAGE_SIZE" };
  }

  return { ok: true, value };
}
~~~

In this example, `null` represents an omitted query parameter. If the framework distinguishes an absent parameter from an empty-string parameter, preserve that distinction before calling the parser. Valid defaults should be documented in API docs and covered by tests.

### 10.2. Defaults should have a clear rationale

A default value should have:

- Clear business or technical meaning.
- Scope of applicability.
- Rationale for choosing that value.
- Versioning or migration strategy if applicable.
- Observability when the default is applied, if it matters.

For instance, a default `pageSize` of `20` makes sense to bound load. In contrast, defaulting `currency`, `tenant`, `permission`, or payment status can easily produce wrong decisions if guessed.

## 11. Optional chaining: convenient, yet can hide missing dependencies

### 11.1. Valid case

~~~ts
const middleName = customer.profile?.middleName ?? null;
~~~

If `profile` is domain-optional information, optional chaining can express the absence of a middle name. Reading `null` is normal.

### 11.2. Suspicious case

~~~ts
const taxRate = configuration?.tax?.rate ?? 0;
~~~

If tax configuration is required to calculate invoices, missing configuration should not silently turn into 0% tax. That snippet can hide configuration-loading or dependency-injection failures. Users receive wrong invoices while the system reports no error.

### 11.3. Checking required dependencies at the boundary

~~~ts
type TaxConfiguration = Readonly<{
  rateBasisPoints: number;
}>;

function requireTaxConfiguration(
  config: TaxConfiguration | null | undefined
): TaxConfiguration {
  if (!config) {
    throw new Error("TAX_CONFIGURATION_MISSING");
  }
  if (
    !Number.isInteger(config.rateBasisPoints) ||
    config.rateBasisPoints < 0
  ) {
    throw new Error("TAX_CONFIGURATION_INVALID");
  }
  return config;
}
~~~

If tax can genuinely be `0`, a truthiness check on `rateBasisPoints` is wrong. Validate type and range, not truthiness.

## 12. Catch and fallback: handle errors by kind, not convenience

### 12.1. Catching all errors and returning an empty array

~~~ts
async function loadProductsBad(): Promise<Product[]> {
  try {
    return await productRepository.list();
  } catch {
    return [];
  }
}
~~~

If the database times out, users see "no products." Dashboards may report zero revenue, or ordering workflows may conclude inventory is empty. An empty array is a valid result; using it to mask errors corrupts operational data.

### 12.2. Distinguishing empty results from dependency failures

~~~ts
type Product = Readonly<{ id: string; name: string }>;
type ProductListError = "DATABASE_UNAVAILABLE" | "QUERY_FAILED";

interface ProductRepository {
  list(): Promise<Result<Product[], ProductListError>>;
}

async function loadProducts(
  repository: ProductRepository
): Promise<Result<Product[], ProductListError>> {
  return repository.list();
}
~~~

An empty list with `ok=true` means the query succeeded with no products. A `Result` error indicates the query could not run. The controller can return `200` with `[]` in the first case and `503`/`500` per policy in the second.

### 12.3. Fall back only under defined conditions

A product recommendation service may use a cache if the recommendation service temporarily fails. This fallback can be reasonable if:

- The cache is allowed to be stale up to a bounded duration.
- Fallback data does not determine pricing, permissions, or transaction state.
- Metrics track fallback count and data age.
- Failures are still logged for operational investigation.
- If the cache also fails, the flow produces a clear error outcome.

A good fallback is **a bounded resilience policy**, not catching every error and returning fake data as if nothing happened.

## 13. HTTP statuses and business errors

An API should map states according to its contract:

| Situation | Potentially appropriate response | Note |
| --- | --- | --- |
| Required field absent | `400 Bad Request` or `422` | Choose per API standard |
| Field wrong type/range | `400` or `422` | Return stable error code without leaking internals |
| Resource does not exist | `404` | Only when query succeeded and nothing was found |
| Conflict with current state | `409` | E.g., stale version or invalid state transition |
| Dependency unavailable | `503` | Can include `Retry-After` if appropriate |
| Unexpected error | `500` | Log correlation ID, do not return stack trace |
| Optional field absent | Usually continue per contract | Apply default only when documented |

HTTP status codes depend on API design and security policy. For example, a system may return `404` to avoid revealing a resource exists when a user lacks access. Still, **internally the system should distinguish authorization failures from database failures**, even if external responses intentionally unify certain cases.

### 13.1. Do not turn every error into HTTP 200 with an empty payload

Responses like `{ data: null, error: null }` or `{ items: [], success: true }` for every scenario prevent clients from knowing whether a request succeeded. If the API uses an envelope, clearly define status fields, error codes, retryability, and data.

### 13.2. Stable error codes beat free-form messages

Consumers should rely on contracted error codes such as `ORDER_NOT_FOUND` or `INVALID_PAGE_SIZE`, not parse descriptive strings. Messages can change language or wording without breaking client logic.

## 14. Retry and fallback are not the same

When a dependency fails, the system can retry, fall back, or return an error. These three choices mean different things:

- **Retry:** re-attempt the same operation under a bounded policy.
- **Fallback:** use an approved alternative source or result.
- **Fail:** report that the operation could not complete.

### 14.1. Retries only fit retryable errors

Timeouts or transient errors may be retried. Invalid input, permission denied, or resource not found should generally not be retried automatically. Retrying a write command requires idempotency or a request key to avoid repeating side effects.

### 14.2. Default retry limit must not mask bad config

If `retryLimit` is absent, defaulting to `3` can be reasonable. If an operator sets `0`, retries must be disabled. If `-1` or `"unlimited"` is set, the parser must reject it unless the contract explicitly supports it. Do not replace invalid values with `3` and let the system run unexpectedly.

### 14.3. Fallbacks should carry provenance

If a response uses cached data instead of the primary source, metadata may be needed such as:

~~~ts
type DataSource<T> =
  | Readonly<{ kind: "primary"; value: T }>
  | Readonly<{ kind: "cache"; value: T; ageSeconds: number }>;
~~~

Consumers or telemetry can see where the data came from and how old it is. Not every public response needs to expose this metadata, but operations should have visibility.

## 15. Testing distinctions between absent, invalid, and failed

### 15.1. Testing the retry parser

~~~ts
import assert from "node:assert/strict";

assert.deepEqual(parseRetryConfig({}), {
  ok: true,
  value: { retryLimit: 3 }
});
assert.deepEqual(parseRetryConfig({ retryLimit: 0 }), {
  ok: true,
  value: { retryLimit: 0 }
});
assert.deepEqual(parseRetryConfig({ retryLimit: 2 }), {
  ok: true,
  value: { retryLimit: 2 }
});
assert.deepEqual(parseRetryConfig({ retryLimit: null }), {
  ok: false,
  error: "INVALID_RETRY_LIMIT"
});
assert.deepEqual(parseRetryConfig({ retryLimit: "3" }), {
  ok: false,
  error: "INVALID_RETRY_LIMIT"
});
assert.deepEqual(parseRetryConfig({ retryLimit: -1 }), {
  ok: false,
  error: "INVALID_RETRY_LIMIT"
});
~~~

The tests prove the default applies only when the field is absent; `0` remains a supplied value, and `null`/wrong types are rejected.

### 15.2. Testing repository not-found vs. unavailable

~~~ts
const missingOrderRepository: OrderRepository = {
  async findById() {
    return { ok: true, value: null };
  }
};

const unavailableOrderRepository: OrderRepository = {
  async findById() {
    return { ok: false, error: "DATABASE_UNAVAILABLE" };
  }
};

const notFound = await lookupOrder(missingOrderRepository, "ORD-X");
const failed = await lookupOrder(unavailableOrderRepository, "ORD-X");

assert.deepEqual(notFound, { kind: "not_found" });
assert.deepEqual(failed, {
  kind: "failed",
  reason: "unavailable"
});
~~~

Both cases have the surface appearance of "no Order to return," yet stem from different causes. Tests must preserve this distinction so controllers, metrics, and retry policies act properly.

### 15.3. Testing PATCH semantics

~~~ts
const profile: Profile = { displayName: "Minh" };

assert.deepEqual(applyProfilePatch(profile, {}), {
  displayName: "Minh"
});
assert.deepEqual(applyProfilePatch(profile, { displayName: null }), {
  displayName: null
});
assert.deepEqual(
  applyProfilePatch(profile, { displayName: "  Lan  " }),
  { displayName: "Lan" }
);
assert.throws(
  () => applyProfilePatch(profile, { displayName: "" }),
  /INVALID_DISPLAY_NAME/
);
~~~

This test clarifies that absent means unchanged, `null` means clear, valid string means update, and empty string is rejected.

### 15.4. Testing bounded fallbacks

If a recommendation service is allowed to fall back to cache, tests should cover:

- Primary succeeds: cache is not used.
- Primary unavailable and cache within TTL: cache is used, fallback metric emitted.
- Cache too stale: not used.
- Primary returns invalid input or permission denied: not treated as an outage for fallback.
- Primary and cache both fail: returns an observable error.

### 15.5. Property-based tests for value ranges

For numeric or money parsers, you can generate varied inputs to verify:

- Valid values always stay within bounds.
- Negatives, `NaN`, `Infinity`, and wrong types are always rejected.
- `0` is not turned into a default when `0` has valid meaning.
- The parser does not unintentionally mutate original inputs.

Property-based testing is not needed for every field; use it when input domains are wide and invariants can be stated clearly.

## 16. Error observability and operations

When fallbacks mask errors, systems typically show distorted operational symptoms:

- Order-not-found counts spike right during database timeouts.
- Revenue reports drop to 0 without any query errors.
- Retry rates climb even though configuration was set to 0.
- Cache fallbacks trigger frequently while dashboards only show successful requests.
- A dependency fails yet the API keeps returning `200` with empty data.

### 16.1. Log causes, not sensitive data

Logs should include:

- Stable error code.
- Module and operation.
- Correlation/request ID.
- Dependency name or category.
- Whether a default/fallback was used and which policy/version applied.
- Retry count and outcome.

Do not log tokens, secrets, full payment payloads, or unnecessary personal data. Error context should support investigation while obeying data classification rules.

### 16.2. Useful metrics

| Metric | What it detects |
| --- | --- |
| `config_default_applied_total` | Whether defaults are applied routinely or spiking suddenly |
| `config_validation_failed_total` | Invalid configuration detected |
| `repository_not_found_total` | Resource genuinely does not exist |
| `repository_failure_total` | Query/dependency failed |
| `fallback_used_total` | System is running degraded |
| `fallback_age_seconds` | How old fallback data is |
| `retry_attempts_total` | Retry frequency by dependency/error |
| `api_invalid_input_total` | Clients sending invalid data |

Do not lump `not_found` and `repository_failure` into one aggregate metric and treat them as the same state. Keeping them separate helps distinguish data issues, user behavior, and infrastructure reliability.

## 17. Step-by-step refactoring

1. **Locate state-conflating points:** audit OR, nullish coalescing, optional chaining, catch blocks returning `null`/`0`/`[]`, and default fallbacks.
2. **Read the contract:** define what absent, `null`, empty, invalid, and not-found mean.
3. **Write characterization tests:** lock down current valid behavior and add tests for masked errors.
4. **Define result types:** use `Option`/`Result`/discriminated unions when multiple states must be distinguished.
5. **Move validation to boundaries:** parse `unknown` into validated internal types; do not type-cast external data.
6. **Isolate fallback policies:** fall back only for permitted errors and within documented freshness/consistency bounds.
7. **Update callers:** handle every branch explicitly; never let consumers treat `failed` as `not found`.
8. **Add telemetry:** emit separate logs/metrics for default, invalid, not-found, failure, and fallback.
9. **Remove legacy catch/fallbacks:** once all callers use the new contract and tests pass.
10. **Check compatibility:** verify API responses, schemas, clients, and retry behavior did not change unexpectedly.

## 18. Common design mistakes

**Using OR for every default.** This erases `0`, `false`, or empty strings with valid meanings. Choose operators per contract.

**Assuming `null` and absent are always identical.** They are equivalent only if the API specifies it. PATCH usually needs a clear distinction.

**Catching all exceptions and returning `null`.** Consumers cannot distinguish not-found from dependency failure. Return `Result` or let errors propagate to an error boundary.

**Returning an empty array when a query fails.** Users may think no data exists while the system never succeeded in reading it.

**Using defaults to mask misconfiguration.** Defaults belong only to omitted optional fields, unless the contract explicitly specifies otherwise.

**Using optional chaining for required dependencies.** If tax configuration or authorization context is missing, fail explicitly instead of silently skipping.

**Retrying every error.** Invalid input and permission failures cannot be cured by retries. Writes require idempotency when retried.

**Falling back to stale data without limits.** Cached data can become business-incorrect beyond a freshness window. Set limits and monitor them.

**Turning every outcome into HTTP 200.** Clients lose the ability to distinguish success, not-found, and failure.

**Adding many states without an owner.** Overly complex `Result` types also hurt API usability. Model only distinctions meaningful to callers.

## 19. Relationship to the course's code smells

| Code smell | Connection to defaults and control flow | What to inspect |
| --- | --- | --- |
| **Long Method** | One method parses, defaults, catches, retries, and returns responses | Separate parsing, domain decisions, and error mapping by responsibility |
| **Large Class** | One service manages config, queries, fallbacks, and HTTP responses | Identify owners for validation, repository, resilience, and presentation |
| **Duplicate Code** | Multiple callers write different default/catch logic | Is there a shared parser or policy with clear semantics? |
| **Feature Envy** | Consumers read many fields to infer the owner's internal state | Can the owner expose a more meaningful result? |
| **Shotgun Surgery** | Changing null/default semantics requires editing many callers | Are contracts centralized and versioned? |

These smells often co-occur. For example, a Long Method full of catch-fallbacks, a Large Class mixing different default policies, or Duplicate Code causing modules to handle `null` inconsistently. Refactoring must preserve clear semantics rather than just extracting methods to shorten code.

## 20. Practice scenarios and solution hints

### Case 1. Retry limit set to 0

A config has optional `retryLimit` defaulting to 3. An operator sets 0 to disable retries, yet the code uses `retryLimit OR 3`.

**Hint:** This is a truthiness bug. Use a parser distinguishing absent from 0; clarify whether `null` is allowed; test absent, 0, 1, `null`, strings, and out-of-range numbers.

### Case 2. Not found or database failure?

A repository catches timeouts and returns `null`. The API returns 404.

**Hint:** You cannot conclude a resource does not exist when the query failed. Represent `Result<Option<Order>, RepositoryError>`; map not-found and dependency unavailable separately, typically 404 and 503 per contract.

### Case 3. PATCH clearing a name

A profile API uses optional `displayName`. A client sends `null`, yet the server uses nullish coalescing with the old name.

**Hint:** If `null` means clear, check property presence first and handle `null` explicitly. Document semantics in the schema and test it.

### Case 4. Coupon service timeout

A customer submits a syntactically valid coupon, yet the coupon service times out. Checkout applies a 0 discount and creates the order anyway.

**Hint:** Timeout is a failure, not an unknown coupon or omitted coupon. Deciding whether to proceed is a business-approved degradation policy requiring logs/metrics, bounds, and tests.

### Case 5. Empty array after failure

A dashboard shows no products because the repository catches every error and returns `[]`.

**Hint:** An empty list is a valid success; database unavailable is a failure. Use `Result<Product[], Error>`, display an error state, and do not record zero data.

### Case 6. Missing tax rate

Invoicing uses optional chaining on `tax.rate` and defaults to 0. Tax config is missing due to a bad deploy, yet invoices still issue.

**Hint:** If tax config is mandatory, fail fast at startup or boundary; distinguish valid configuration with a 0 rate. Never use optional chaining to mask required dependencies.

### Case 7. Cache fallback

The recommendation service temporarily fails. The cache holds 30-second-old data, and policy allows up to 5 minutes.

**Hint:** Fallback can be valid if data is within TTL, does not decide transactions/pricing/permissions, and emits metrics and provenance. If the cache is too stale or also fails, return an explicit error state.

### Case 8. Two error types sharing an external response

An API does not want to reveal whether an `orderId` exists when an actor lacks access. Database unavailable should also not be returned as 404.

**Hint:** You can intentionally unify not-found and forbidden in public responses to prevent enumeration while keeping them distinct internally. Database unavailable is a separate error needing responses/telemetry per contract.

## 21. API and control-flow review checklist

Before using defaults or fallbacks, ask:

1. Can the field validly be absent?
2. Do `null`, empty, `0`, and `false` have distinct meanings?
3. Does the default apply on absent, `null`, or both? Does the contract state it clearly?
4. Where are out-of-range or mistyped values rejected?
5. Is resource not-found distinguished from query failure?
6. Is a catch block swallowing exceptions and returning fake valid data?
7. Are fallbacks bounded in duration, scope, and error types?
8. Do retries have idempotency and attempt limits?
9. Do HTTP statuses/error codes accurately reflect internal outcomes?
10. Do metrics distinguish default, invalid, not-found, failed, and fallback?
11. Must consumers infer state from internal fields?
12. Do tests cover absent, `null`, empty, invalid, and dependency failure states?

## 22. Summary

Absent data can be a legitimate outcome, not a synonym for bad data or failed operations. An omitted optional field can use a documented default; `0` or `false` can still represent valid intent; `null` can mean clear or not applicable; not-found differs from database unavailable.

Model meaningful distinctions with **`Option`/`Maybe`, `Result`, or discriminated unions**, parse external data from `unknown`, and let error boundaries map errors per contract. Use OR, nullish coalescing, optional chaining, retries, and fallbacks only when semantics are explicit. Above all, never catch errors and return `null`, `0`, or an empty array if those values mislead callers into believing the operation succeeded.

A maintainable control flow lets readers see **what was not provided, what does not exist, what is invalid, and what failed**. When these states are represented explicitly, tests and telemetry can protect them; the system does not keep running on a default value that hides the true cause.
