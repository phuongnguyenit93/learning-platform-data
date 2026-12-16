# Comparing Naming, Parameters, Results, and Behavioral Contracts

## Lesson Objectives

In the **Inconsistent Interfaces** chapter, the problem is not only that two methods doing the same thing have different names. One class may return `null` when a record is missing while another throws an error; one API takes an ID along with a tenant while another takes only an ID; one implementation reads live current data while another returns a cached snapshot. Even when signatures look nearly identical, **callers cannot substitute them for one another without knowing each one's exceptions and special rules**.

The lesson **"Comparing Naming, Parameters, Results, and Behavioral Contracts"** teaches how to inspect consistency across four layers: **vocabulary**, **inputs**, **outputs**, and **execution semantics**. Its scope belongs to recognizing code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery: we must prove harm with context, tests, change history, and metrics, then choose a suitable refactoring rather than renaming or forcing every API into the same interface mechanically.

After this lesson, you can:

- Detect APIs that appear to share a responsibility yet **differ in naming, parameter order, units, nullability, or error outcomes**.
- Distinguish **inconsistent interfaces** from **operations that inherently have different business rules or boundaries**.
- Build a **comparison matrix** covering naming, parameters, results, and behavioral contracts.
- Design unified contracts for genuinely substitutable implementations, including **tenant scope, not-found states, infrastructure errors, and side effects**.
- Use adapters, mappings, parameter objects, result types, contract tests, and compatibility plans to reduce differences callers must handle.
- Recognize when "unifying" creates a fake abstraction, loses information, or alters public behavior unintentionally.
- Propose an evidence-backed refactoring workflow instead of relying solely on method names or parameter counts.

## 1. What Is Inconsistent Interfaces?

**Inconsistent Interfaces** is a design signal when components providing **the same capability under a supposedly shared contract** force callers to understand differing conventions to use them safely.

For example, suppose an application looks up enrollments in three places:

```ts
// API A: returns undefined when not found.
findEnrollment(id: string): Enrollment | undefined;

// API B: throws an error when not found.
getEnrollment(options: {
  enrollmentId: string;
  tenantId: string;
}): Promise<Enrollment>;

// API C: returns an HTTP response with its own status code.
requestEnrollment(
  tenantId: string,
  id: string
): Promise<{ status: number; body?: unknown }>;
```

These three signatures **do not yet prove they must be merged**. A could be an internal in-memory repository, B an authorization-enforcing application service, and C a vendor REST adapter. However, if the application service expects to **swap storage backends** without rewriting a cascade of handling branches, these differences may have leaked across an inappropriate boundary.

### Inconsistency Is Not Automatically a Bug

A **POST creating an enrollment** and a **GET viewing an enrollment** do not need identical signatures. A query `findById` and a command/helper `requireById` may differ intentionally: the former returns `null`, while the latter throws because the entity must exist.

What needs to be verified is:

> **Do both APIs promise the same thing to the same kind of caller, under the same scope and conditions?**

If the answer is no, forcing them into one interface can make the design worse.

## 2. Four Core Comparison Dimensions

| Dimension | Question | Suspicious Signal |
| --- | --- | --- |
| **Naming** | Do two operations with the same meaning share consistent names and vocabulary? | `findById`, `getOne`, `readItem` with no convention for "not found" |
| **Parameters** | Does the same concept have the same required info, units, defaults, and order? | One API requires tenant, another ignores tenant; one takes seconds, another milliseconds |
| **Results** | Do they return the same data, type, nullability, and error structure? | `null`, `undefined`, exceptions, and HTTP 404 handled by four caller branches |
| **Behavioral contract** | Do they share preconditions, permissions, side effects, ordering, consistency, and guarantees? | One read is pure, another updates `lastViewedAt`; one source returns stale cache |

The four dimensions are **related but not interchangeable**. Two methods can share the name `findById` and return type `Promise<Enrollment | null>` while one filters by tenant and the other does not. In that case, the interfaces **match in signature yet differ in contract**—which is more dangerous than an obvious naming mismatch.

## 3. Start with Responsibility, Not Renaming

Before comparing, define **the capability being provided**:

- **Look up one enrollment within the current tenant scope.**
- **Find a paginated list of enrollments matching filters.**
- **Confirm an enrollment after payment is verified.**
- **Create a new enrollment with an idempotency key.**
- **Retrieve a historical snapshot of an enrollment at a point in time.**

These are **five distinct operations**. Even though all operate on `Enrollment` data, combining them into `processEnrollment(data, options)` produces an overly vague interface.

### Examples of Easily Confused Pairs

| Operation Pair | Can They Share a Contract? | What Must Be Distinguished |
| --- | --- | --- |
| `lookupById` in SQL vs. REST adapter | Yes, if both look up the same concept | Tenant scope, data freshness, null, and errors |
| `getById` vs. `requireById` | Not necessarily | Whether "not found" is a valid result or an error |
| `save` vs. `upsert` | Not necessarily | Insert, overwrite, conflict, and idempotency |
| `previewFee` vs. `chargeFee` | No | Pure calculation vs. executing a side effect |
| `list` vs. `streamAll` | Not necessarily | Pagination, backpressure, ordering, and error timing |
| `getCurrentPolicy` vs. `getPolicyAt(time)` | No | Current active version vs. historical policy |
| `readEnrollment` vs. `recordEnrollmentView` | No | Read vs. side effect updating view counts |

**A good criterion:** if a caller treats two components as implementations of **the same port** yet needs backend-specific branches, investigate inconsistency.

## 4. Running Example: Looking Up Enrollments Across Multiple Sources

Suppose an online learning system has a use case: a learner views details of their enrollment. Two infrastructure backends can supply the data:

- **SQL repository** for the primary environment.
- **HTTP service** for an integrated environment.

For illustration, we first lock down a **domain-level query contract**:

1. The caller supplies `enrollmentId` and `tenantId` from a trusted source.
2. If a record **belongs to that tenant**, return a normalized `Enrollment`.
3. If no record exists within that tenant scope, return `null`.
4. DB errors, HTTP timeouts, or invalid responses **must never be turned into `null`**.
5. The query **does not mutate enrollment state** in any business sense.
6. `status` must belong to `PENDING`, `CONFIRMED`, or `CANCELLED`.
7. Never return data from another tenant, even if the ID exists there.
8. The result is a consistent snapshot within the source's capability. **Do not falsely promise distributed transactions or zero-lag real-time data**.

This contract is **illustrative for this lesson**, not a specification of a real platform API. Authentication, authorization, and data lifecycle requirements must be verified against the real system.

### Domain Data Types

```ts
type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

type Enrollment = Readonly<{
  id: string;
  tenantId: string;
  courseId: string;
  status: EnrollmentStatus;
}>;

type EnrollmentLookup = Readonly<{
  enrollmentId: string;
  tenantId: string;
}>;
```

From here, we can compare existing APIs against **the same meaning**, rather than merely making them "look alike."

## 5. Three Initial Interfaces Without Shared Conventions

### 5.1. SQL Repository: Returns `undefined` and Takes Only ID

```ts
interface LegacySqlEnrollmentRepository {
  find(id: string): Promise<{
    enrollment_id: string;
    tenant_id: string;
    course_id: string;
    status_code: "P" | "C" | "X";
  } | undefined>;
}
```

Questions to investigate:

- Does `find(id)` filter by the user's tenant?
- Does `undefined` represent non-existence, missing permission, query failure, or unloaded data?
- Callers have to know database codes `P/C/X`.
- If two tenants ever have colliding IDs or ID policies later change, omitting tenant from parameters increases risk.

### 5.2. REST Client: Takes an Object but Throws on 404

```ts
interface LegacyEnrollmentHttpClient {
  getEnrollment(input: {
    id: string;
    tenant: string;
  }): Promise<{
    enrollmentId: string;
    organizationId: string;
    course: { id: string };
    state: "waiting" | "active" | "cancelled";
  }>;
}
```

This client may throw `HttpNotFoundError` on HTTP 404, `HttpUnauthorizedError` on 403, and connection errors on timeout. Those errors **differ from `undefined`** returned by SQL.

### 5.3. In-Memory Store: Returns a Mutable Object

```ts
class InMemoryEnrollmentStore {
  private readonly rows = new Map<string, Enrollment>();

  find(id: string): Enrollment | null {
    return this.rows.get(id) ?? null;
  }
}
```

In this simplified version, the key is only ID without tenant; the object in the Map may be returned via a shared runtime reference. `Readonly` in TypeScript **does not freeze objects** stored inside a Map.

**Preliminary conclusion:** the three APIs differ in names, parameters, results, and even data-scope protection. They only become a clear design code smell if **an upper layer has to handle all three conventions manually for the same use case**.

## 6. Comparison Matrix Before Refactoring

| Criterion | Initial SQL | Initial REST | Initial In-Memory | Desired Contract |
| --- | --- | --- | --- | --- |
| Method name | `find` | `getEnrollment` | `find` | `findById` |
| Input | `id` | `{id, tenant}` | `id` | `{enrollmentId, tenantId}` |
| Tenant scope | Unclear | Has param but must verify server | Not in key | Mandatory |
| Result type | DB row | API payload | Domain object | `Enrollment` |
| When absent | `undefined` | May throw 404 | `null` | `null` |
| Infrastructure failure | DB exception | HTTP exception | Not applicable like network | Dedicated read error, **not null** |
| Status | `P/C/X` | `waiting/active/cancelled` | `PENDING/CONFIRMED/CANCELLED` | Domain enum |
| Mutable reference | Row/map may be mutable | Payload may be mutable | Object in Map | No exposed mutable shared state |
| Data timing | Per DB transaction | Per HTTP service/cache | Per current store | Must document freshness/snapshot |
| Side effects | Unverified | Unverified | Unclear | Business read-only |

The table **exposes unknowns**. Never conclude "REST already filters by tenant" merely because the client passes `tenant`; verify the API contract and data source actually enforce that scope.

## 7. Designing a Meaningful Shared Contract

A **lookup port** should express the exact capability:

```ts
interface EnrollmentReader {
  findById(
    query: EnrollmentLookup
  ): Promise<Enrollment | null>;
}
```

The contract is small, yet to support substituting implementations, we must define **semantics beyond the signature**.

### Preconditions

- `enrollmentId` and `tenantId` are valid, non-empty, and well-formed if domain rules require it.
- `tenantId` comes from an authenticated/authorized context at an authoritative layer.
- Every implementation must enforce tenant scope when querying data.
- Callers understand this is a **lookup of one current record within the granted scope**, not a historical query.

### Postconditions

- Returned `Enrollment` satisfies `id === query.enrollmentId` and `tenantId === query.tenantId`.
- `status` is normalized to the domain type.
- If not found within that scope, the exact result is `null`.
- Communication errors, malformed schemas, or mapping failures **must never be silently converted to `null`**.
- The query does not confirm, cancel, or modify the enrollment.

### Contract Aspects to State Outside Types

- Is authorization checked before or after lookup? Which errors are exposed to users?
- Where are timeouts and cancellation handled?
- How stale can results be? Is there caching?
- At what point in time is the data snapshot taken?
- How are errors classified so callers can retry safely?
- Are there ordering or atomicity guarantees? For a single-record lookup, **pagination** normally does not apply, yet concurrent state changes must still be considered.

**An interface only describes shape. A contract defines what callers are entitled to trust.**

## 8. Naming: Vocabulary That Communicates Expectations

Method names should reflect **the action and not-found policy**, though conventions are organization-internal rather than universal standards.

| Common Name | Inferable Expectation | What Needs Explicit Specification |
| --- | --- | --- |
| `findById` | Absence is a normal case | Returns `null`, `undefined`, or Result? |
| `getById` | Often expected to exist | Nullable return or throws NotFound? |
| `requireById` | Missing data is a contract error | Which exception? Under what conditions? |
| `loadById` | Loads from an external or slow source | Async, I/O errors, caching? |
| `listByCourse` | Multiple results | Pagination, sorting, filtering, permissions |
| `search` | Query by criteria | Ranking, indexing, eventual consistency |
| `resolve` | May synthesize multiple sources | Fallbacks, conflicts, source of truth |
| `create` | Creates a new record | Idempotency, duplicates, side effects |

**Pick one consistent convention per module, document it, and apply it intentionally.** Do not rename `find` to `get` if it still returns `null` when every caller expects `get` to guarantee presence.

### Different Names Can Be Intentional

`findById` on a repository and `requireEnrollment` on an application service may rightly differ: the service enforces a business policy that a command cannot proceed if the enrollment does not exist. **Do not merge them just to share a verb.**

## 9. Parameters: More Than Names and Order

An inconsistent example:

```ts
find(id: string, tenantId: string);
findForTenant(tenantId: string, id: string);
find(options: { tenant?: string; id: string });
```

All three accept `string` values, yet in different orders. This is a subtle bug source, especially at call sites like:

```ts
find("TENANT-A", "ENROLLMENT-7");
```

TypeScript cannot tell which value is the tenant and which is the enrollment when both are `string`.

### Parameter Object for a Meaningful Contract

```ts
type EnrollmentLookup = Readonly<{
  enrollmentId: string;
  tenantId: string;
}>;

reader.findById({
  enrollmentId: "ENROLLMENT-7",
  tenantId: trustedTenantId
});
```

Benefits:

- Field names are visible right at the call site.
- Harder to accidentally swap two strings.
- Schema validation can run consistently at one boundary.
- Eliminates each adapter taking parameters in a different order.

**However, a parameter object does not protect access control by itself.** If `trustedTenantId` comes from arbitrary client input, a nicer object is still unsafe.

### Other Parameter Factors to Compare

- **Required vs. optional:** Is `tenantId?` allowed? What happens if omitted?
- **Defaults:** Does `status = "ACTIVE"` match another API defaulting to all statuses?
- **Units:** `expiresAtSeconds` vs. `expiresAtUtcMs`.
- **Format:** UUID, slug, numeric ID, or composite key.
- **Mutability:** Does the call mutate the input object?
- **Identity:** `userId` of the target user vs. `viewerId` of the requester.
- **Time:** Which clock provides `now`, and which snapshot?
- **Pagination:** `pageNumber` and `offset` cannot be swapped just by renaming.

An API taking multiple parameters does not automatically need a parameter object. Group fields only when they form **a meaningful shared concept** and prevent order/unit mistakes—avoid creating "God Options" bags holding every imaginable future flag.

## 10. Results: Returning the Same Type Does Not Mean the Same Semantics

A group of APIs might return:

```ts
Enrollment | undefined;
Promise<Enrollment | null>;
Promise<Result<Enrollment, EnrollmentError>>;
Promise<HttpResponse<EnrollmentPayload>>;
```

These are **different result contracts**. A standardization decision must answer:

- When not found, is that a **valid result** or an **error**?
- When access is denied, does it reveal whether the record exists?
- Can network errors be mistaken for "no data"?
- Which optional fields may legitimately be absent across versions?
- Is the result a snapshot or a mutable object owned by the repository?
- Does the client need to distinguish "not found" from "not yet synced to cache"?

### One Concrete Contract Choice

For `EnrollmentReader.findById` in this lesson:

- **Found:** return a valid `Enrollment`.
- **Not found in the granted tenant:** return `null`.
- **Unauthorized to query tenant:** the application blocks upfront or returns an access error per contract; **never trust client parameters to bypass authorization**.
- **Infrastructure error:** throw `EnrollmentReadError` or an explicit domain read error; **never return `null`**.
- **Malformed payload:** data/contract error, never synthesize an empty `Enrollment`.

This is **one design option**, not a universal rule that "every find returns null". Systems may use `Result` instead of exceptions if applied consistently and understood by callers.

## 11. Errors Must Be Part of the Contract

Two implementations both returning `Promise<Enrollment | null>` are still not substitutable if:

- SQL throws an unclassified raw exception on connection loss.
- REST turns every non-200 response into `null`.
- Cache silently returns stale data when the origin fails.
- In-memory throws `Error("Not found")` instead of returning `null`.

The greatest danger is **masking differences that affect business behavior**.

### Illustrative Error Classification

```ts
class EnrollmentReadError extends Error {
  constructor(
    readonly code:
      | "DATA_SOURCE_UNAVAILABLE"
      | "INVALID_DATA"
      | "UNEXPECTED_RESPONSE",
    message: string
  ) {
    super(message);
    this.name = "EnrollmentReadError";
  }
}
```

An adapter can normalize errors **within permitted bounds**:

- Timeout/connection lost → `DATA_SOURCE_UNAVAILABLE`.
- Response missing required fields → `INVALID_DATA` or `UNEXPECTED_RESPONSE`.
- Record absent → `null`, **not** a connection error.
- Forbidden tenant access → handled by the application boundary's authorization policy.

**Caution:** HTTP 404 from an API could mean a missing endpoint, a resource hidden for permission reasons, or a nonexistent ID. Never automatically map **every 404** to `null` without verifying the endpoint's contract.

## 12. Standardizing a SQL Adapter at the Boundary

TypeScript example using a SQL repository that queries by **both ID and tenant**.

```ts
type DbEnrollmentRow = Readonly<{
  enrollment_id: string;
  tenant_id: string;
  course_id: string;
  status_code: "P" | "C" | "X";
}>;

interface SqlEnrollmentQueries {
  selectByIdAndTenant(
    enrollmentId: string,
    tenantId: string
  ): Promise<DbEnrollmentRow | null>;
}

function mapSqlStatus(
  status: DbEnrollmentRow["status_code"]
): EnrollmentStatus {
  switch (status) {
    case "P": return "PENDING";
    case "C": return "CONFIRMED";
    case "X": return "CANCELLED";
  }
}

class SqlEnrollmentReader implements EnrollmentReader {
  constructor(private readonly queries: SqlEnrollmentQueries) {}

  async findById(
    query: EnrollmentLookup
  ): Promise<Enrollment | null> {
    let row: DbEnrollmentRow | null;

    try {
      row = await this.queries.selectByIdAndTenant(
        query.enrollmentId,
        query.tenantId
      );
    } catch {
      throw new EnrollmentReadError(
        "DATA_SOURCE_UNAVAILABLE",
        "Enrollment lookup failed"
      );
    }

    if (row === null) {
      return null;
    }

    if (
      row.enrollment_id !== query.enrollmentId
      || row.tenant_id !== query.tenantId
    ) {
      throw new EnrollmentReadError(
        "INVALID_DATA",
        "Row does not match lookup scope"
      );
    }

    return {
      id: row.enrollment_id,
      tenantId: row.tenant_id,
      courseId: row.course_id,
      status: mapSqlStatus(row.status_code)
    };
  }
}
```

Key points:

- Callers only call `findById(query)` and never see DB status codes.
- The tenant filter is part of the infrastructure query, not just UI filtering.
- The adapter constructs a fresh domain object instead of exposing a mutable row.
- DB errors are never turned into "not found".

**Limitations of illustrative code:** `SqlEnrollmentQueries` is a hypothetical contract with no real SQL implementation. A real system needs schema constraints, runtime data validation, transaction/isolation handling, and finer DB error classification rather than collapsing every exception into source unavailability. If the DB contains status codes outside `P/C/X`, validate DB data before accepting it.

## 13. Standardizing a REST Adapter Without Hiding HTTP Semantics

The REST client should **keep HTTP details at the adapter layer** when the domain only needs lookup capability.

```ts
type HttpEnrollmentPayload = Readonly<{
  enrollmentId: string;
  organizationId: string;
  courseId: string;
  state: "waiting" | "active" | "cancelled";
}>;

type EnrollmentHttpResponse = Readonly<{
  status: number;
  body?: unknown;
}>;

interface EnrollmentHttpGateway {
  requestEnrollment(
    query: EnrollmentLookup
  ): Promise<EnrollmentHttpResponse>;
}

// Pseudocode contract: must parse and validate JSON data at runtime.
declare function parseEnrollmentPayload(
  body: unknown
): HttpEnrollmentPayload;

function mapHttpStatus(
  status: HttpEnrollmentPayload["state"]
): EnrollmentStatus {
  switch (status) {
    case "waiting": return "PENDING";
    case "active": return "CONFIRMED";
    case "cancelled": return "CANCELLED";
  }
}

class HttpEnrollmentReader implements EnrollmentReader {
  constructor(private readonly gateway: EnrollmentHttpGateway) {}

  async findById(
    query: EnrollmentLookup
  ): Promise<Enrollment | null> {
    let response: EnrollmentHttpResponse;

    try {
      response = await this.gateway.requestEnrollment(query);
    } catch {
      throw new EnrollmentReadError(
        "DATA_SOURCE_UNAVAILABLE",
        "Remote enrollment service unavailable"
      );
    }

    // Only translate 404 when the endpoint contract confirms this meaning.
    if (response.status === 404) {
      return null;
    }

    if (response.status !== 200) {
      throw new EnrollmentReadError(
        "UNEXPECTED_RESPONSE",
        "Remote enrollment lookup failed"
      );
    }

    let payload: HttpEnrollmentPayload;
    try {
      payload = parseEnrollmentPayload(response.body);
    } catch {
      throw new EnrollmentReadError(
        "INVALID_DATA",
        "Malformed enrollment payload"
      );
    }

    if (
      payload.enrollmentId !== query.enrollmentId
      || payload.organizationId !== query.tenantId
    ) {
      throw new EnrollmentReadError(
        "INVALID_DATA",
        "Remote payload does not match tenant and ID"
      );
    }

    return {
      id: payload.enrollmentId,
      tenantId: payload.organizationId,
      courseId: payload.courseId,
      status: mapHttpStatus(payload.state)
    };
  }
}
```

**Important note:** this example assumes **the endpoint contract has been verified**. If 403 means permission error, if 404 hides cross-tenant IDs, or if 204 has a valid meaning, the adapter must obey that contract. There is no single universal HTTP-to-domain mapping across all services.

Runtime parsing in `parseEnrollmentPayload` is a **design requirement**, left unimplemented in this snippet. It cannot be skipped simply because TypeScript declares `HttpEnrollmentPayload`.

## 14. Shared Invariants Without Creating a "God Adapter"

An adapter boundary is valuable when it translates:

- Infrastructure field names to domain field names.
- External types/statuses to validated domain enums.
- Source-specific absence to a consistent domain result.
- Infrastructure failures to error categories callers can act on.
- Mutable snapshots to return values matching ownership rules.

However, an adapter **should not replace the application service in deciding business authorization**. For example:

```ts
type AuthorizedViewer = Readonly<{
  learnerId: string;
  tenantId: string;
}>;

interface EnrollmentAuthorization {
  canReadTenant(
    viewer: AuthorizedViewer,
    tenantId: string
  ): Promise<boolean>;
}
```

This is **a separate authorization boundary**, not something every SQL/REST adapter should implement on its own.

An application service can do:

```ts
async function findVisibleEnrollment(
  viewer: AuthorizedViewer,
  enrollmentId: string,
  reader: EnrollmentReader,
  authorization: EnrollmentAuthorization
): Promise<Enrollment | null> {
  const allowed = await authorization.canReadTenant(
    viewer,
    viewer.tenantId
  );

  if (!allowed) {
    throw new Error("ENROLLMENT_ACCESS_DENIED");
  }

  return reader.findById({
    enrollmentId,
    tenantId: viewer.tenantId
  });
}
```

In this example, tenant comes from **the trusted viewer context**, not directly from a user-submitted field. Real permission models may need to check enrollment ownership and course access, not just tenant. **Do not use this simplified snippet as a production authorization system.**

Key point: **standardizing backend interfaces** and **enforcing use-case authorization** are two separate responsibilities. Merging them just so "every method looks identical" creates coupling and blurs security boundaries.

## 15. Behavioral Contracts Matter More Than TypeScript Signatures

Two adapters sharing the same interface:

```ts
findById(query: EnrollmentLookup): Promise<Enrollment | null>;
```

can still differ substantially:

| Behavior | Adapter A | Adapter B | Truly Substitutable? |
| --- | --- | --- | --- |
| Not found | `null` | `null` | Yes, provided scope matches |
| Cross-tenant record | `null` | Returns the record | **No**, violates scope |
| Connection lost | Throws read error | `null` | **No**, masks infrastructure error |
| Unknown new status | Reports invalid data | Defaults to `PENDING` | **No**, alters data meaning |
| Cache result | Current data | Data up to 10 minutes stale | Requires freshness contract decision |
| Side effects | No business write | Updates `lastViewedAt` | Requires read-only contract decision |
| Returned object | Fresh copy | Internal mutable reference | May differ if caller mutates |
| Timeout behavior | Bounded | Hangs indefinitely | Different operational requirements |

This is the essence of **substitutability**: callers must be able to swap implementations **without changing any assumptions guaranteed by the contract**. Having the compiler accept the same interface is not enough.

## 16. Contract Map: Preconditions, Postconditions, Invariants, and Side Effects

To review an API, you can document:

| Item | Example Content |
| --- | --- |
| **Capability name** | Look up one enrollment by ID and tenant |
| **Precondition** | Valid ID/tenant; tenant is authenticated |
| **Found postcondition** | Matching ID/tenant, valid status, returns domain snapshot |
| **Not-found postcondition** | `null` when no record exists within allowed scope |
| **Invariant** | Never returns records belonging to another tenant |
| **Side effects** | Does not modify enrollment state; controlled metrics/logs allowed |
| **Error semantics** | Infrastructure failures kept distinct from non-existence |
| **Time semantics** | Defines freshness, caching, retries, and timeouts per requirements |
| **Ordering** | N/A for single record; must specify if switching to list |
| **Version** | Supported schemas/statuses and behavior on extension |
| **Idempotency** | Repeated reads cause no business changes |
| **Security** | Authentication, authorization, and avoiding cross-scope existence leaks |

### Never Mix Technical Failures with Business States

For instance, if a learner's enrollment does not exist, an API may return `404`. Yet if the **database times out**, the API must not silently return `404` as if no enrollment existed: doing so can cause clients to retry creation, produce duplicate data, or misinterpret permissions.

**A clear contract keeps callers from guessing about errors.**

## 17. When Comparing Results, Check "Same Meaning," Not Just "Same Type"

Some changes that look like standardization actually alter meaning:

### 17.1. `null` vs. Empty Array

One API returns `null` for "list not yet loaded," while another returns `[]` for "loaded, zero items." Merging both into `[]` **deprives callers of distinguishing unloaded state** from empty data.

### 17.2. `false` vs. Permission Error

`canAccess()` returning `false` may mean **enough data was checked and conditions failed**. If the authorization source fails, returning `false` can be safe as fail-closed at some boundaries, yet requires its own logging/error contract. Do not distort operational visibility merely for a uniform boolean return type.

### 17.3. Single Result vs. List Result

`getLatestEnrollment()` and `listEnrollments()` cannot be aligned just by renaming: ordering, pagination, temporal instability, and duplicates belong to separate contracts.

### 17.4. Successful Result That Is Stale

A cache returns `CONFIRMED` from an older snapshot while the origin currently holds `CANCELLED`. If a use case enforces permissions, staleness **can be a business bug**. Do not treat cache and DB as equivalent merely because both return `Enrollment`.

### 17.5. Value Snapshot vs. Mutable Reference

A new implementation returns an object that callers can mutate, affecting subsequent reads. Results that are "equal" in value upon receipt do not guarantee **identical ownership**. Specify snapshots, copies, lifecycle, and mutation rules.

## 18. Unifying Sync/Async and Streams Purposefully

An in-memory backend can execute queries synchronously, while SQL/REST is async. A shared port can choose:

```ts
interface EnrollmentReader {
  findById(query: EnrollmentLookup): Promise<Enrollment | null>;
}
```

This **brings calls under a unified async contract** at the use-case level; an in-memory implementation can return `Promise.resolve(result)` or use an `async` method. Callers do not need to know whether the source is DB or memory.

However, **putting `async` on the interface does not exempt you** from defining timeouts, cancellation, retries, and errors.

### Do Not Force Streaming into a List Contract Mechanically

```ts
listByCourse(
  courseId: string
): Promise<readonly Enrollment[]>;

streamByCourse(
  courseId: string
): AsyncIterable<Enrollment>;
```

These two APIs differ in:

- Memory footprint and consumption model.
- When errors surface.
- Whether iteration can be repeated.
- Backpressure and cleanup.
- Ordering and data snapshots.
- Early-termination capability.

If callers need all results to render a small page, a list may fit. If a job processes millions of rows, streaming is a different capability **deserving a distinct name**, not an "inconsistent interface."

## 19. Side Effects: Queries and Commands Must Not Be Merged Just for Sharing Data

Consider two methods:

```ts
previewEnrollmentFee(input): Promise<FeePreview>;
chargeEnrollment(input): Promise<ChargeReceipt>;
```

Even though both take course ID and learner tier, they have **very different contracts**:

- `preview` computes a price and can be called repeatedly.
- `charge` has side effects and needs idempotency, permissions, transactions, and gateway verification.

If "standardizing the interface" turns them into:

```ts
processEnrollment(input, mode): Promise<unknown>;
```

we obscure the difference between calculation and charging money, raising risks of accidental calls or dropped error handling.

**Good consistency does not mean methods must share the same parameter count or return type.** It means methods that **make the same promise** follow the same conventions, while methods with different contracts show their differences clearly.

### Naming That Prevents Confusion

- `calculateFee`: returns calculated result without recording transactions.
- `reserveSeat`: reserves capacity with side effects.
- `confirmEnrollment`: transitions state under conditions.
- `findEnrollment`: queries without modifying business state.
- `getEnrollmentAtVersion`: queries a historical version, distinct from "current".

## 20. Contract Tests: Running the Same Cases Across Implementations

After unifying a port, **per-class unit tests are insufficient** if each team tests against its own assumptions. A useful approach is building **shared contract tests**.

### 20.1. Illustrative Fixture

```ts
type EnrollmentReaderFixture = {
  reader: EnrollmentReader;
  seed(items: readonly Enrollment[]): Promise<void>;
  close(): Promise<void>;
};

// Each adapter can supply its own factory using a test DB,
// mock HTTP server, or in-memory store.
type MakeFixture = () => Promise<EnrollmentReaderFixture>;
```

### 20.2. Running the Shared Contract Suite

```ts
// Jest/Vitest-style pseudocode.
function enrollmentReaderContract(makeFixture: MakeFixture) {
  describe("EnrollmentReader contract", () => {
    let fixture: EnrollmentReaderFixture;

    beforeEach(async () => {
      fixture = await makeFixture();
      await fixture.seed([
        {
          id: "E-1",
          tenantId: "T-A",
          courseId: "C-1",
          status: "CONFIRMED"
        },
        {
          id: "E-2",
          tenantId: "T-B",
          courseId: "C-2",
          status: "PENDING"
        }
      ]);
    });

    afterEach(async () => {
      await fixture.close();
    });

    test("reads the matching record within the same tenant", async () => {
      const result = await fixture.reader.findById({
        enrollmentId: "E-1",
        tenantId: "T-A"
      });

      expect(result).toEqual({
        id: "E-1",
        tenantId: "T-A",
        courseId: "C-1",
        status: "CONFIRMED"
      });
    });

    test("does not expose records belonging to another tenant", async () => {
      const result = await fixture.reader.findById({
        enrollmentId: "E-1",
        tenantId: "T-B"
      });

      expect(result).toBeNull();
    });

    test("returns null when not found", async () => {
      const result = await fixture.reader.findById({
        enrollmentId: "E-NOT-FOUND",
        tenantId: "T-A"
      });

      expect(result).toBeNull();
    });
  });
}
```

Each adapter runs the same suite with its own `makeFixture`. **This test assumes an agreed contract**; it does not decide on its own which data should be valid.

### 20.3. Cases to Add Beyond the Example

- External system returns a mismatched `tenantId` or `enrollmentId`.
- Out-of-contract status or missing required fields.
- SQL/HTTP timeouts, connection lost.
- HTTP 404 genuinely meaning not found vs. 403 meaning forbidden.
- Result cannot be unintentionally mutated via shared references.
- Data source updated between two reads, if freshness requirements apply.
- Misconfigured adapter or service returning 500 must not turn into `null`.
- Concurrency and retries while data can change state.
- Authorization contract at **the authoritative layer** and non-leakage across tenants.

**Never use fake tests to prove production behavior.** An in-memory fake can pass while a real SQL query omits the tenant filter; integration tests against real sources are required.

## 21. Characterization Tests Before "Standardizing"

If a legacy API already has external callers, changing `undefined` to `null` or changing exceptions is a **public behavior change**, not merely renaming a method.

Before refactoring:

1. Record call sites handling `undefined`, `null`, `404`, or exceptions.
2. Identify clients outside the repository and API/SDK versions.
3. Document parameter order, defaults, and validation.
4. Note existing side effects, including audit/logging and caching.
5. Write characterization tests for **current behavior**.
6. Write **new contract tests** for the approved target behavior.
7. Separate **bug fixes**, **breaking changes**, and **pure structural changes** clearly.

### Example of a Change That Must Not Be Called "Just Refactoring"

```ts
// Legacy API: throws Error when ID is missing.
await requireEnrollment("E-404");

// New API: returns null when ID is missing.
await reader.findById({
  enrollmentId: "E-404",
  tenantId: "T-A"
});
```

Both APIs can be reasonable, yet **legacy callers relying on exceptions** can break if swapped without a compatibility layer.

One migration option is keeping `requireEnrollment`:

```ts
async function requireEnrollment(
  reader: EnrollmentReader,
  query: EnrollmentLookup
): Promise<Enrollment> {
  const enrollment = await reader.findById(query);

  if (enrollment === null) {
    throw new Error("ENROLLMENT_NOT_FOUND");
  }
  return enrollment;
}
```

This function is **not a pointless Middle Man**: it enforces a **different meaningful contract**—the enrollment must exist. However, verify whether the thrown error matches the legacy contract rather than always throwing a fresh `Error` as in the simplified snippet.

## 22. Choosing Refactoring Techniques by Root Cause

| Verified Signal | Potentially Suitable Technique | Risk |
| --- | --- | --- |
| Same lookup with arbitrarily different method names | **Rename Method**, vocabulary alignment | Public clients, versioning |
| Hard-to-remember parameter order; shared concept | **Introduce Parameter Object** | God Options, altered defaults |
| SQL/HTTP return different shapes for the same domain port | **Adapter/Mapper** | Information loss during mapping |
| `undefined`/`null`/404 differ for the same capability | **Normalize Result/Failure Semantics** | Masking infrastructure errors, breaking changes |
| One class adds side effects outside a read contract | **Separate Query from Modifier** | Workflow, logging, and observability shifts |
| Two variants genuinely serve the same capability | **Extract Interface/Port** | Premature generalization if unneeded |
| Classes share similar method names but differ in behavior | **Keep separate interfaces** or use clearer distinct names | Forced merging distorting semantics |
| Widely used yet inconsistent API | **Compatibility Facade** with owner and deprecation | Permanent Middle Man |
| One method takes multiple flags altering behavior | **Replace Flag Argument / Split Method** | Must verify currently supported combinations |
| One call site repeatedly branches on adapter type | **Dependency Injection/Polymorphism** when a real contract exists | Unnecessary complex factories/registries |

**You do not need to apply everything.** Choose the smallest step that clarifies boundaries and is backed by tests.

## 23. Risks of "Uniform Interfaces at All Costs"

### 23.1. Overly Broad Interfaces

```ts
interface UniversalEnrollmentGateway {
  findById(...args: unknown[]): Promise<unknown>;
  create(...args: unknown[]): Promise<unknown>;
  charge(...args: unknown[]): Promise<unknown>;
  export(...args: unknown[]): Promise<unknown>;
}
```

If an implementation does not support `charge` yet must throw `UNSUPPORTED`, the interface loses substitutability. It can violate the **Interface Segregation Principle** and multiply error states.

### 23.2. Optional Parameters Hiding Different Capabilities

```ts
getEnrollment({
  id,
  tenantId,
  includeHistory: true,
  useCache: false,
  createIfMissing: true,
  throwIfMissing: false
});
```

A lookup operation can now create data too. Flag combinations require a complex contract and invite misuse. Evaluate splitting `find`, `require`, `create`, and `findHistory` by distinct responsibilities.

### 23.3. Lossy Mapping

If a source API returns `SUSPENDED` while the domain enum lacks that state, do not map it to `PENDING` just to satisfy the union. You may need to **extend the versioned domain contract** or report an incompatible data error per policy.

### 23.4. Fake Default Results

If the backend times out and the adapter returns an empty object, callers might treat it as a valid enrollment. A prettier interface that loses the distinction between **no data** and **unable to read data** is a regression.

### 23.5. Sharing Names Without Sharing Meaning

A `cancel` API in booking might release an unpaid hold, whereas in payments it might trigger a refund. Giving both `cancel(id)` misleads callers about side effects and validity conditions.

### 23.6. Forcing Every API into a Promise

Wrapping a pure arithmetic helper in a `Promise` does not resolve inconsistency if it **does not share a capability** with I/O queries. Standardize async only when serving a real boundary.

### 23.7. Hiding Security Differences

Two backends with different authorization models cannot be treated as safely interchangeable merely by mapping fields. Authorization checks and data scoping must be enforced at **the right boundary**.

### 23.8. Ignoring Legacy Public Contracts

An "ugly" method name used by multiple SDKs may require keeping an alias during a compatibility period. Renaming is easy in code, hard across a consumer ecosystem.

## 24. Metrics That Help Spot Inconsistent Interfaces

| Signal | What It May Indicate | Limitation |
| --- | --- | --- |
| Number of distinct names for the same operation | Scattered vocabulary | They may legitimately be different operations |
| Number of overloads/flags on one method | Mixed use cases | Sometimes flags represent genuine capabilities |
| Number of `if (backendType)` branches in callers | Callers know adapter specifics | May be intentional business routing |
| Number of error types callers catch separately | Unnormalized results/errors | Sometimes callers genuinely need distinctions |
| Number of repeated mapping helpers | External schema knowledge scattered | Separate mappers are sometimes needed per boundary |
| Bugs from swapped parameter order | Unclear input contract | Root cause must be confirmed |
| API changes editing many modules | Shotgun Surgery across interfaces | Breaking changes may be inherently widespread |
| Test cases rewritten per adapter | Missing shared contract tests | Backends legitimately need specific tests |
| Tenant isolation or stale-data bugs | Critical behavioral mismatch | Cause cannot be inferred from signatures alone |
| Long-lived compatibility shims | API debt | A shim may be an intentionally maintained contract |

**There is no universal threshold** like "two methods with the same name and different parameters is a smell" or "three similar APIs require an interface." Each metric only points to where to investigate.

### Strongest Evidence

A real bug like "SQL returns `undefined` while the HTTP adapter returns `null`, causing the controller to skip missing-record handling" carries far more weight than a harmless naming style difference.

A product change adding a new status that forces edits across mappers scattered in five modules is evidence of **propagating change**. If each mapper sits at a distinct trust boundary with a different contract, those edits may still be justified; read the context instead of merely counting files.

## 25. Relationship to Other Code Smells

| Code Smell | How Inconsistent Interfaces Contributes |
| --- | --- |
| **Shotgun Surgery** | Changing one field name, status, or error forces edits in many callers/adapters |
| **Duplicate Code** | Every controller duplicates handling for `null`, 404, error mapping, and statuses |
| **Long Method** | A use case holds branches for each backend and its conventions |
| **Large Class** | A "manager" holds every overload, flag, and mapping across systems |
| **Feature Envy** | Callers inspect deep payload structures or internal statuses of adapters |
| **Inappropriate Intimacy** | Two classes know each other's field names, states, and error conventions |
| **Middle Man** | Adding wrappers that only rename methods without adding contract value |
| **Premature Generalization** | Building a universal interface before knowing whether operations are equivalent |
| **Repeated Conditionals** | Callers repeatedly branch on backend type to patch contract mismatches |
| **Data Clumps / Long Parameter List** | IDs, tenant, time range, and options travel together in inconsistent orders |

**A good interface does not merely shorten code.** It moves technical differences into proper adapters and lets business logic reason against one clear contract.

## 26. Evidence-Based Four-Dimension Review Workflow

```mermaid
flowchart TD
    A["Spot APIs that appear to share a capability"] --> B["Document real use cases and consumers"]
    B --> C["Compare names, parameters, results, and behavioral contracts"]
    C --> D{"Truly same meaning and responsibility?"}
    D -- "No" --> E["Keep separate; clarify differences with naming"]
    D -- "Unclear" --> F["Inspect callers, history, contracts, owners, runtime"]
    F --> C
    D -- "Yes" --> G["Define substitutable shared contract"]
    G --> H["Introduce adapters or parameter/result types"]
    H --> I["Add contract tests and characterization tests"]
    I --> J["Migrate callers safely while preserving compatibility"]
    J --> K["Evaluate APIs, errors, permissions, and maintenance cost"]
```

Concrete steps:

1. **Name the capability:** "look up an enrollment within a tenant," not "standardize all repository methods."
2. **Inventory implementations and callers:** locate ports, adapters, endpoints, jobs, and external clients.
3. **Compare naming:** do identical verbs carry identical meanings? Do differing verbs share a responsibility?
4. **Compare parameters:** tenant source, ID formats, time units, defaults, optionals, pagination.
5. **Compare results:** domain objects, DTOs, `null`, `undefined`, exceptions, `Result`, HTTP status codes.
6. **Compare behavior:** authorization, side effects, freshness, retries, timeouts, idempotency, ordering, and versioning.
7. **Lock down what can be unified:** a shared contract for the same capability; preserve real business differences.
8. **Choose the smallest technique:** planned rename, parameter object, adapter, mapper, or splitting query/command.
9. **Lock in behavior and compatibility:** characterization tests, shared contract tests, integration tests on real sources.
10. **Migrate and re-measure:** do callers have fewer backend-specific branches? Are errors clearer? Did you avoid fake abstractions or lingering shims?

### Decision Record Template

```text
Capability: [...]
Providers: [...]
Consumers: [...]

Naming:
  A: [...]
  B: [...]
Parameters:
  required / optional / units / defaults / tenant [...]
Results:
  type / not-found / errors / nullability [...]
Behavioral contract:
  authorization / side effects / freshness / retries / version [...]

Substitutable under the same capability?
  [Yes / No / Insufficient evidence]

Resolution:
  [keep separate / rename / adapter / parameter object /
   result type / shared contract]

Compatibility risks:
  [public API, SDK, schema, persistence, external clients]

Testing:
  [characterization, shared contract, integration, security]

Unverified items:
  [...]
```

## 27. Practice Exercise: Two Certificate-Issuance Gateways

A course certification system has two APIs:

```ts
type Certificate = Readonly<{
  certificateId: string;
  enrollmentId: string;
  issuedAtUtcMs: number;
}>;

interface CertificateGatewayA {
  issue(
    enrollmentId: string,
    studentId: string
  ): Promise<Certificate>;
}

interface CertificateGatewayB {
  generate(input: {
    learnerId: string;
    enrollmentId: string;
    allowDuplicate?: boolean;
  }): Promise<{
    id: string;
    timeSeconds: number;
    alreadyIssued: boolean;
  }>;
}
```

Assumed additional context:

- Both gateways issue a certificate once an enrollment meets completion requirements.
- Gateway A returns the existing certificate if called repeatedly for the same enrollment.
- Gateway B with `allowDuplicate = true` can create a new certificate for an already-certified enrollment.
- Gateway B returns timestamps in **seconds**, whereas `Certificate` uses **milliseconds**.
- Gateway A throws `ENROLLMENT_NOT_ELIGIBLE` when requirements are not met.
- Gateway B currently returns a generic `GENERATION_FAILED` error for multiple causes.

### Questions

1. Do both APIs genuinely provide **the same capability** in every case? What needs verification?
2. Compare **naming**: what do `issue` and `generate` promise? Should both adopt `issueForEnrollment`?
3. Compare **parameters**: do `studentId` and `learnerId` mean the same thing? How does `allowDuplicate` alter the contract?
4. Compare **results**: how should `issuedAtUtcMs` vs. `timeSeconds` be converted, and are there rounding/overflow risks?
5. Compare **errors**: can all `GENERATION_FAILED` errors be mapped to `ENROLLMENT_NOT_ELIGIBLE`? Why or why not?
6. Design `CertificateIssuer` if the product confirms a shared **no-duplicate issuance** contract.
7. If the product needs a "reissue new copy" capability with separate authorization, should it be an option on `issue` or a separate operation? Explain.
8. Propose at least **six contract tests** for genuinely equivalent implementations.
9. State when **idempotency keys**, transactions, auditing, and retries might be needed.
10. If API A is already a public SDK, what process is required before changing its signature?
11. Identify a scenario where **keeping two separate interfaces** is the right choice.
12. Write a brief decision citing evidence, risks, and tests rather than merely saying "the two methods look different."

### Comparison Hints

- `issue` and `generate` represent the same capability **only if** single-issuance/reissuance rules, eligibility conditions, and errors align.
- `allowDuplicate` is not just syntactic: it can **alter side effects and idempotency**. Do not force it to `false` by default without checking existing callers.
- `studentId` and `learnerId` must be confirmed to share meaning; do not rename automatically if one system means recipient and the other means current account.
- Converting `timeSeconds * 1000` must validate types, numeric precision, and time source—not just rename the field.
- Never collapse all errors into "not eligible", because infrastructure or invalid-input failures need different handling.
- Contract tests should cover: eligible, ineligible, repeated call, two concurrent calls, matching enrollment/learner IDs, timestamp units, errors, and documented side effects.
- You can define an idempotent `issueForEnrollment` operation and a **separate `reissueCertificate` operation** when reissuance has distinct permissions/business rules.
- If the two gateways intentionally differ in capabilities, do not use one interface that forces a lacking implementation; consider separate ports or capability-based adapters.

## 28. Takeaways

**Inconsistent Interfaces is not merely a naming problem.** It is the risk that components expected to substitute for one another differ in **vocabulary, parameters, result structure, or behavioral contracts**, forcing callers to remember and handle exceptions outside their responsibility.

When two APIs look similar, ask:

1. **Do they promise the same capability to the same kind of consumer?**
2. **Are method names, parameter order/meaning, and data units clear and consistent?**
3. **On success, absence, rejection, or infrastructure failure, do results carry the same meaning?**
4. **Are side effects, idempotency, permissions, freshness, and versions compatible?**
5. **Does standardizing truly reduce caller edits and improve testability, or merely add another forwarding layer?**

The destination is not **every interface looking identical**. The destination is **equivalent capabilities with clear contracts, distinct capabilities named accurately, and technical differences isolated at the proper boundaries**. Refactor only when evidence shows the change improves correctness, substitutability, and maintainability.
