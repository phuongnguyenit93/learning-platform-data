# Designing Fallbacks with Explicit Data and Behavioral Bounds

A fallback is an alternative plan used when a dependency or capability cannot respond within its deadline or normal operating conditions. For example, when the product recommendation service is disrupted, the product page can display a precomputed list of popular items. When the profile service is slow, the application can serve a cached copy that is still within its permitted age limit.

Fallbacks help a system keep delivering partial value during an incident, but they also introduce risks: stale data may be mistaken for current data, an unexecuted operation may be reported as succeeded, or a fallback path may expose data beyond what the user is authorized to view.

Therefore, fallbacks require an explicit contract defining **which data may be used, how stale it may be, which behaviors may continue, resource bounds, and how degraded state is represented**. In loose coupling design, fallback policies should sit at the capability or application workflow boundary so clients understand the result and adapters do not silently alter business meaning.

## 1. What Is a Fallback and When Should It Be Used?

### 1.1. A Fallback Is a Conditional Replacement Policy

A fallback activates when defined conditions occur, such as:

- A dependency times out or fails to connect.
- A provider returns a transient error eligible for switching to an alternate source.
- The primary cache is unreachable while a backup copy remains valid.
- An optional capability is disabled in configuration.
- A data source fails to meet the request's deadline.

A fallback can use substitute data, another implementation, or degraded behavior. It must be designed upfront with specific activation triggers.

For example, a catalog page can prefer live data from the Catalog API and fall back to a recent cache if the API fails to respond. If the cache is too old, the page can show a temporarily unavailable state instead of serving stale data indefinitely.

### 1.2. Distinguishing Fallback from Retry

Retry re-attempts the same operation against the same dependency. Fallback switches to an alternative data source or alternative behavior.

| Mechanism | Purpose | Example |
|---|---|---|
| Retry | Overcome transient faults by re-attempting | Re-call Catalog API after a backoff wait |
| Fallback | Provide an alternative when the primary path cannot respond | Serve valid cache when API continues failing |
| Circuit breaker | Temporarily stop calling a persistently failing dependency | Skip Payment Provider while its circuit is open |
| Cache | Store data for reuse | Keep latest read of product details |
| Degraded mode | Restrict application functionality | Show products while temporarily hiding personalized picks |

Retries and fallbacks can work together, but total duration must stay bounded. Do not retry multiple times and only then call a fallback if the request deadline has already expired.

### 1.3. Not Every Error Should Trigger a Fallback

Fallbacks are appropriate only for errors where the alternative still preserves the meaning and authorization of the operation.

Do not use fallbacks to mask:

- Malformed requests or missing required fields.
- Users lacking access permissions.
- Business rules rejecting an operation.
- Data invariant violations.
- Ununderstood programming bugs or mapping errors.
- Invalid security configurations.

For instance, if a user lacks permission to read a profile, never use a shared cache or default profile to return another profile. If the Payment Provider declines a payment, never switch to a "paid" result merely because the provider is experiencing errors.

### 1.4. Fallbacks Must Preserve Business Commitments

A fallback is valid only when it does not violate promises made to users or other systems.

- Product catalog data may tolerate being a few minutes stale on a discovery page.
- Account balances or access permissions generally require much higher freshness.
- Recommendation lists can be omitted if the recommendation service is down.
- Inventory reservations or payment captures cannot be replaced with an assumed success result.

Evaluate fallbacks per capability and per use case rather than applying one uniform policy across the entire application.

## 2. Defining the Fallback Contract

### 2.1. Representing Data Source and Freshness State

Clients need to know which source produced the data and whether freshness is degraded. Do not return the exact same metadata-free shape for live data and fallback data when users or business logic need to distinguish them.

A result type can use a discriminated union:

~~~ts
type DataSource =
  | "PRIMARY"
  | "CACHE"
  | "REPLICA"
  | "STATIC_DEFAULT";

type DataFreshness = {
  source: DataSource;
  fetchedAt: string;
  asOf: string;
  stale: boolean;
};

type DataResult<T> =
  | {
      kind: "AVAILABLE";
      value: T;
      freshness: DataFreshness;
    }
  | {
      kind: "UNAVAILABLE";
      reason: "NO_VALID_FALLBACK" | "DEPENDENCY_UNAVAILABLE";
      retryAfterSeconds?: number;
    };
~~~

`fetchedAt` represents when the system retrieved or built the data copy; `asOf` represents the point in time the data reflects. Those two timestamps can differ, especially when caches refresh from a source with replication lag.

If data drives business decisions, freshness metadata may need to be persisted alongside the decision so callers can enforce appropriate policies.

### 2.2. Contracts Must Specify Explicit Bounds

A fallback policy should specify at minimum:

| Attribute | Question to answer |
|---|---|
| Trigger | Which errors or states activate the fallback? |
| Data source | Which alternative sources are permitted? |
| Maximum age | How stale can data be at most? |
| Scope | Which tenant, user, or region does the data belong to? |
| Completeness | Can partial data be returned? |
| Behavior | Which features continue and which are disabled? |
| Side effects | Are any writes deferred or skipped? |
| Deadline | What is the total budget for primary plus fallback? |
| Resource bounds | What are the limits on size, record count, and concurrency? |
| Recovery | When the dependency recovers, how are data and state reconciled? |

Never let adapters invent these bounds silently via undocumented defaults. Callers must know when results can be stale, partial, or temporarily unavailable.

### 2.3. Using Explicit Outcomes Instead of Fake Values

An error-prone approach is returning a default object that looks like real data:

~~~ts
async function getAccountBalance(accountId: string): Promise<number> {
  try {
    return await primary.getBalance(accountId);
  } catch {
    return 0;
  }
}
~~~

Zero can be mistaken for an actual account balance. Users or downstream workflows may make wrong decisions.

Instead, represent the absence of valid data explicitly:

~~~ts
type BalanceResult =
  | { kind: "AVAILABLE"; amountMinorUnits: number; asOf: string }
  | { kind: "UNAVAILABLE"; reason: "BALANCE_SOURCE_UNAVAILABLE" };

type DependencyErrorKind =
  | "TIMEOUT"
  | "UNAVAILABLE"
  | "RATE_LIMITED"
  | "UNAUTHORIZED"
  | "INVALID_REQUEST";

class DependencyError extends Error {
  constructor(
    readonly kind: DependencyErrorKind,
    message: string,
  ) {
    super(message);
  }
}

function isFallbackEligible(error: unknown): boolean {
  if (!(error instanceof DependencyError)) {
    return false;
  }

  return ["TIMEOUT", "UNAVAILABLE", "RATE_LIMITED"].includes(error.kind);
}

interface BalanceSource {
  getBalance(accountId: string): Promise<number>;
}

async function getAccountBalance(
  accountId: string,
  primary: BalanceSource,
): Promise<BalanceResult> {
  try {
    return {
      kind: "AVAILABLE",
      amountMinorUnits: await primary.getBalance(accountId),
      asOf: new Date().toISOString(),
    };
  } catch (error) {
    if (!isFallbackEligible(error)) {
      throw error;
    }

    return {
      kind: "UNAVAILABLE",
      reason: "BALANCE_SOURCE_UNAVAILABLE",
    };
  }
}
~~~

This example avoids falling back to a stale balance. If a product allows displaying cached balances in certain views, add a `STALE` state with timestamp and age limit; never disguise old data as a live balance.

## 3. Setting Data Age Bounds

### 3.1. Different Data Types Have Different Staleness Thresholds

No single TTL fits all data. Acceptable data age depends on the impact if the underlying information has changed.

Illustrative examples:

| Data type | Potentially appropriate policy | Risk if too stale |
|---|---|---|
| Images or static content | Longer cache acceptable | Outdated content shown |
| Product catalog | Minutes depending on business | Price or stock status may be wrong |
| Product recommendations | Recent snapshot usable | Less relevant suggestions |
| Account profile | Short threshold depending on field | Incorrect profile details displayed |
| Balances, limits, access permissions | Generally do not use stale for decisions | Wrong financial or security decisions |
| Payment status | Must verify from authoritative source | Incorrect payment recording |

Thresholds in this table are illustrative guidance only. Product owners and domain owners must establish freshness requirements based on real commitments.

### 3.2. Use `maxStaleAge` Rather Than Checking Only Cache Existence

Having data in cache does not mean the data is still valid. Compare the timestamp the data reflects against the current time:

~~~ts
type CachedValue<T> = {
  value: T;
  asOf: number;
  schemaVersion: number;
};

function isWithinStaleLimit<T>(
  cached: CachedValue<T>,
  now: number,
  maxStaleAgeMs: number,
): boolean {
  if (maxStaleAgeMs < 0) {
    return false;
  }

  const age = now - cached.asOf;

  return (
    age >= 0 &&
    age <= maxStaleAgeMs
  );
}
~~~

Checking `age >= 0` catches future timestamps caused by clock skew or corrupt data. In distributed systems, define time sources and clock-skew handling appropriately.

### 3.3. Bounding Data by Version and Schema

Old data may be incompatible not just in age, but also in structure.

Before using a cache or replica as a fallback, verify:

- Schema version is supported.
- Required fields are present.
- Data types and units match expectations.
- Data status is not marked invalid or incomplete.
- Mapping does not strip critical meaning.
- Data source and integrity have been verified.

Do not use snapshots from an older schema when new fields govern critical business rules.

### 3.4. Do Not Extend TTL on Every Fallback Read

If every stale read refreshes the cache timestamp as though fresh data were fetched, data can remain stale indefinitely.

Distinguish:

- `fetchedAt`: when data was retrieved from the source.
- `asOf`: the point in time the data reflects.
- `lastAccessedAt`: when the cache entry was last read.

Update `fetchedAt`/`asOf` only when new data arrives from an authoritative source or valid sync process. Never use `lastAccessedAt` as evidence of freshness.

## 4. Bounding Scope and Data Integrity

### 4.1. Never Serve Fallback Data Across Access Boundaries

Fallback caches must preserve all security boundaries:

- Tenant A must never receive Tenant B's cache.
- Users must never receive another person's private data.
- Regional or legal-entity data must remain strictly partitioned.
- Access permissions must be checked before returning data, even when the primary source fails.
- Revoked or deleted data must not resurface from stale caches.

Cache keys must include all relevant partitioning dimensions, such as tenant ID, resource ID, locale, or permission scope whenever they alter permissible output.

Do not use fallbacks as a shortcut to bypass authorization. If permissions cannot be verified, the safe behavior is typically to deny or return unavailable.

### 4.2. Bounding Data Completeness

A fallback can return partial data if the client clearly understands which parts are missing.

For example, a product page can display cached description and images while omitting price or stock when they cannot be verified. Never display stale price or stock as if currently valid.

~~~ts
type ProductPageData = {
  id: string;
  name: string;
  description?: string;
  imageUrl?: string;
};

type ProductAvailability =
  | { kind: "CURRENT"; priceMinorUnits: number; inStock: boolean }
  | { kind: "NOT_VERIFIED" };

type ProductPageResult = {
  product: ProductPageData;
  availability: ProductAvailability;
  source: "PRIMARY" | "CACHE";
  asOf: string;
};
~~~

The client can still render descriptive content while showing that price and stock are unverified. That preserves the boundary between information safe to serve stale and information that must be current.

### 4.3. Bounding Count and Size

Fallbacks should not dump an entire cache simply because the primary source failed. Bound:

- Maximum record count.
- Maximum payload size.
- Page count or query range.
- Results per tenant or user.
- Memory dedicated to caching.
- Time allowed to read and deserialize snapshots.

If the primary endpoint returns 20 items, the fallback should return at most 20 valid items, never expanding to thousands merely because they sit in cache.

### 4.4. Preserving Provenance and Timestamp

When fallback data is returned, include metadata so callers, logs, or UIs know its origin and freshness. Use `source`, `asOf`, `stale`, or an explicit freshness level.

Avoid exposing unnecessary technical metadata to end users, yet ensure the system preserves it for downstream decisions and incident investigation.

## 5. Bounding Behavior During Fallbacks

### 5.1. Define Which Capabilities Remain Active

A degraded mode should state clearly which actions remain permitted:

| Capability | When primary source fails | Fallback behavior |
|---|---|---|
| View product content | Can continue | Use cached description/images within bounds |
| View current price | Depends on freshness requirement | Show unverified or unavailable |
| Fetch personalized picks | Can skip | Show precomputed popular items list |
| Place order | Cannot assume success | Continue only if mandatory steps remain verified |
| Payment | Cannot simulate success | Await verification, safe retry, or report incomplete |
| Send support email | Can defer | Enqueue into durable queue if permitted |

Fallbacks must never silently shift behavior from "execute operation" to "skip operation." If a step was skipped, the outcome must show that explicitly.

### 5.2. Never Simulate Success for Side Effects

Write operations such as payment, inventory reservation, fund transfer, granting permissions, or transaction confirmation require an authoritative source.

Never use fallbacks that:

- Return `paymentStatus = PAID` when the provider timed out.
- Return a fake `reservationId` when inventory did not reserve items.
- Grant default permissions when the authorization service fails.
- Mark an email as sent when it was only placed in a queue.
- Return success for a write operation without evidence of commit or durable acceptance.

You may return `PENDING`, `ACCEPTED_FOR_PROCESSING`, or `UNKNOWN` if defined clearly in the contract. Those states are distinct from `COMPLETED`.

### 5.3. Queues as Fallbacks for Deferrable Work

A task can be queued instead of executed immediately when:

- The action is permitted to complete asynchronously.
- The queue stores messages durably.
- Idempotency keys or deduplication protect against duplicate processing.
- Callers have a status to query.
- Deadlines, retry policies, and dead-letter handling exist.

For example, confirmation emails can return `QUEUED` once the message is durably written to the queue. They should not report `SENT` until the provider confirms delivery per integration semantics.

### 5.4. Fail Open vs. Fail Closed

- **Fail open:** proceed with alternative behavior when a dependency is down.
- **Fail closed:** reject or halt behavior when required conditions cannot be verified.

For example, a recommendations widget can fail open with popular items. Access-control checks should fail closed if permissions cannot be verified. Risk-control systems may halt transactions when verification services are unavailable.

Do not choose fail open merely to boost availability numbers. Base the choice on security, financial, data integrity, and business commitments.

## 6. Designing Common Fallback Patterns

### 6.1. Stale Cache Fallback

Use the latest cached copy when the primary source fails, only if data remains within `maxStaleAge` and is still valid.

~~~ts
type Product = {
  id: string;
  name: string;
  description: string;
};

type ProductSnapshot = {
  value: Product;
  asOf: number;
  schemaVersion: number;
};

interface ProductSource {
  get(productId: string): Promise<ProductSnapshot>;
}

interface ProductCache {
  get(productId: string): Promise<ProductSnapshot | null>;
}

type ProductRead =
  | { kind: "CURRENT"; value: Product; asOf: number }
  | { kind: "STALE"; value: Product; asOf: number; ageMs: number }
  | { kind: "UNAVAILABLE" };

async function getProduct(
  productId: string,
  source: ProductSource,
  cache: ProductCache,
  now: number,
  maxStaleAgeMs: number,
): Promise<ProductRead> {
  if (!Number.isFinite(maxStaleAgeMs) || maxStaleAgeMs < 0) {
    throw new Error("maxStaleAgeMs must be a finite non-negative value");
  }

  try {
    const current = await source.get(productId);

    if (current.schemaVersion !== 1) {
      throw new Error("Unsupported primary product schema");
    }

    return {
      kind: "CURRENT",
      value: current.value,
      asOf: current.asOf,
    };
  } catch (error) {
    if (!isFallbackEligible(error)) {
      throw error;
    }

    let cached: ProductSnapshot | null;

    try {
      cached = await cache.get(productId);
    } catch (cacheError) {
      if (isFallbackEligible(cacheError)) {
        return { kind: "UNAVAILABLE" };
      }

      throw cacheError;
    }

    if (!cached || cached.schemaVersion !== 1) {
      return { kind: "UNAVAILABLE" };
    }

    const ageMs = now - cached.asOf;

    if (ageMs < 0 || ageMs > maxStaleAgeMs) {
      return { kind: "UNAVAILABLE" };
    }

    return {
      kind: "STALE",
      value: cached.value,
      asOf: cached.asOf,
      ageMs,
    };
  }
}
~~~

This example focuses on freshness and schema version. Production code also needs to classify cache-eligible errors, verify tenant/authorization scope, enforce timeouts, cap payload sizes, and ensure the cache does not share the exact same failure mode as the primary source.

### 6.2. Static Default Fallback

Rarely changing data may have version-managed defaults, such as help content or non-personalized option lists.

Static defaults must:

- Be reviewed and versioned.
- Contain no private or expired information.
- Have a clearly defined applicability scope.
- Have an expiration time or update workflow.
- Be indicated as defaults if users need to know.

Never use a generic static default for personal data, permissions, balances, or transaction status.

### 6.3. Alternate Provider Fallback

You can fail over to a secondary provider if both satisfy the same contract and policy permits substitution.

Before using one, verify:

- Does the backup provider have identical semantics?
- Are there differences in pricing, quotas, data, or SLAs?
- Are credentials and access permissions already configured?
- Can switching providers trigger duplicate side effects?
- Is shared idempotency or status lookup required before switching?

Never switch to a second provider after a write operation times out without knowing whether the first provider already executed it. Shared idempotency or reconciliation is required to prevent double execution.

### 6.4. Partial Response Fallback

An aggregation API can return the portion of data that remains valid while marking missing sections:

~~~ts
type DashboardResult = {
  profile: {
    name: string;
    source: "PRIMARY" | "CACHE";
    asOf: string;
  };
  recommendations:
    | { kind: "AVAILABLE"; items: string[] }
    | { kind: "UNAVAILABLE"; reason: "SERVICE_DOWN" };
};
~~~

Clients can render the profile and hide the recommendations panel. Contracts should not turn an unavailable recommendations section into an empty list if an empty list means "no matching recommendations"; those are two different states.

### 6.5. Deferred Execution Fallback

When work may be processed later, the system can write a command to a durable queue and return a pending status.

Distinguish:

- `QUEUED`: durably accepted by the queue.
- `PROCESSING`: currently handled by a worker.
- `COMPLETED`: work finished.
- `FAILED`: work failed per policy.
- `UNKNOWN`: outcome undetermined, requires reconciliation.

A queue is not a valid fallback if deferral violates deadlines or business invariants.

## 7. Combining Fallbacks with Timeouts, Retries, and Circuit Breakers

### 7.1. Total Deadline Must Cover Both Primary and Fallback Paths

If a request has a 2-second deadline, do not spend 2 seconds waiting on the primary source and then still wait on cache or backup providers. Partition the time budget across:

- Primary source timeout.
- Maximum retry attempts and backoff.
- Fallback read duration.
- Processing and response serialization time.
- Margin for network and runtime overhead.

Propagate the overall deadline down to dependencies so each layer does not wait out its own full timeout.

### 7.2. Circuit Breakers Avoid Calling Continuously Failing Primaries

Circuit breakers typically have these states:

- **Closed:** requests go to the dependency; failures are tracked.
- **Open:** requests to the dependency are temporarily blocked after failures exceed a threshold.
- **Half-open:** a limited number of probes are permitted to test recovery.

When the circuit is open, the system can route straight to fallback instead of adding load to the failing dependency. A circuit breaker does not create a fallback on its own; it only decides whether to call the primary path.

### 7.3. Bulkheads Limit Cascading Impact

Bulkheads cap concurrency or resources dedicated to each dependency. If the recommendations provider is slow, it should not exhaust workers or connection pools needed for reading user profiles.

Fallbacks need their own bounds too. A cache fallback must not unleash uncontrolled queries or overwhelm a backup database.

### 7.4. Avoid Unbounded Fallback Chains

A chain like `Primary A -> Provider B -> Cache C -> Static D` can stretch latency, raise cost, and obscure the final data source.

If multiple tiers are needed, specify:

- Fixed priority order.
- Conditions for moving to the next tier.
- Separate deadline per tier.
- Maximum tier count.
- Final source and freshness metadata.
- Which errors halt fallback instead of continuing down the chain.

Never allow each adapter to invoke the next fallback independently without an overall bound.

## 8. Controlling Behavior During Recovery

### 8.1. Transitioning Back from Fallback to Primary

When a dependency recovers, determine:

- Should the cache be refreshed immediately?
- Which decisions were made using fallback data?
- Are pending queued tasks waiting to replay?
- Do primary and alternate sources need state reconciliation?
- Can stale responses stop immediately or transition gradually?

Not every fallback requires writing data back to the primary source. For read-only cache fallbacks, refreshing the cache is usually enough. If commands were queued, workers must process them and update state.

### 8.2. Prevent Stale Data from Overwriting Newer Data

A request reading stale cache and then writing back can clobber newer changes unless version checks exist. When syncing or updating from fallback paths, use versions, ETags, authoritative timestamps, or optimistic concurrency.

For writes, define clearly which source is the source of truth. Never treat a cache or read replica as writable authority merely because the primary source is temporarily unreachable.

### 8.3. Define Exit Criteria for Degraded Mode

A system can stay stuck in fallback too long without explicit exit rules. Define:

- Conditions to close the circuit.
- When cached entries expire beyond max staleness.
- When to stop accepting queued commands.
- When to escalate to manual review.
- Who has authority to toggle fallback modes manually.
- How configuration changes are recorded and audited.

Fallback is a bounded operating mode, not a permanent normal state running indefinitely.

## 9. Testing Fallbacks

### 9.1. Testing Triggers and Data Age Bounds

Verify scenarios such as:

- When primary succeeds, fallback is not used.
- When primary times out, fallback triggers.
- Cache within `maxStaleAge` is returned per contract.
- Cache older than `maxStaleAge` returns unavailable.
- Future timestamps or unsupported schemas are rejected.
- Caches belonging to a different tenant or permission scope are never returned.

### 9.2. Testing Behavior and Side Effects

- Payment timeouts never become `PAID`.
- Queue acceptance is never displayed as email `SENT`.
- Unavailable recommendations are never indistinguishable from zero matching products.
- Partial responses mark missing sections explicitly.
- Fallbacks never repeat primary side effects when primary outcome is unknown.
- Authorization errors fail closed per policy.

### 9.3. Testing Deadlines and Load

- Total duration of primary + retries + fallback stays within deadline.
- Open circuits do not keep calling primary.
- Bulkheads cap concurrent requests.
- Fallbacks do not generate heavier load than the primary path.
- Concurrent requests do not trigger a cache stampede.
- Fallback chains terminate at the configured tier limit.

### 9.4. Testing Recovery

- When primary recovers, caches refresh properly.
- Stale data never overwrites newer versions.
- Queued commands execute idempotently.
- Retries create no duplicate side effects.
- Degraded mode exits once recovery criteria are met.
- `UNKNOWN` states are reconciled rather than auto-converted to success.

## 10. Observing and Operating Fallbacks

Every fallback activation should be traceable via appropriate metadata:

- Failed dependency or capability.
- Selected fallback source.
- Trigger/error code.
- Data age and schema version.
- Sanitized tenant or partition ID.
- Remaining deadline.
- Circuit state.
- Retry attempt count.
- Outcome status and correlation ID.

Useful metrics:

| Metric | Meaning |
|---|---|
| Fallback activation rate | Share of requests falling back |
| Stale data age | Age of fallback data returned |
| Fallback success rate | Share of fallbacks yielding a valid result |
| Fallback unavailable rate | Share with no valid fallback available |
| Circuit open duration | How long dependency stayed disconnected from primary path |
| Deferred work backlog | Queued work awaiting processing |
| Recovery time | Duration until returning to normal operation |

Never log sensitive payloads or secrets. Alert when fallbacks stay active too long, stale age climbs, backlogs breach SLAs, or unavailable rates threaten service commitments.

## 11. Fallback Design Process

When adding a fallback for a dependency, follow this sequence:

1. **Identify the capability:** what behavior or data does the client need?
2. **Determine criticality:** can the operation degrade, defer, or must it fail closed?
3. **Classify triggering errors:** timeouts, transient failures, open circuits, or disabled capabilities.
4. **Pick alternative source or behavior:** cache, replica, alternate provider, static default, partial response, queue, or unavailable.
5. **Define data bounds:** max age, schema version, tenant scope, completeness, and payload size.
6. **Define behavioral bounds:** permitted side effects, disabled capabilities, and returned statuses.
7. **Set deadline and resource budgets:** cap retries, fallback latency, concurrency, and tier count.
8. **Define recovery:** refresh, reconcile, replay, or exit degraded mode.
9. **Add observability:** source, freshness, trigger, status, and metrics.
10. **Test thoroughly:** primary errors, stale data, authorization, timeouts, duplicates, recovery, and concurrent load.

If no safe fallback can be defined, returning unavailable or a classified error is the right choice. Not every dependency must have a fallback.

## 12. Common Design Mistakes

### 12.1. Unbounded Stale Data

An existing cache entry is not automatically valid. Always enforce `maxStaleAge` and check schema, scope, and timestamps.

### 12.2. Fake Defaults for Business-Meaningful Data

Zero balances, zero stock, or fake `PAID` statuses drive wrong decisions. Use explicit `UNAVAILABLE` or `PENDING` states.

### 12.3. Skipping Authorization on Cache Hits

Caching never removes authorization checks. Preserve tenant, user, scope, and deletion/revocation rules.

### 12.4. Retries and Fallbacks Exceeding the Deadline

Total duration must stay inside the request budget. Never let individual layers wait out full independent timeouts.

### 12.5. Unbounded Nested Fallbacks

Multiple fallback layers complicate tracing and increase load. Cap tier count, ordering, and deadlines.

### 12.6. Treating Queued as Completed

A message written to a queue is only `QUEUED`. Transition to `COMPLETED` only when the consumer finishes per contract.

### 12.7. Failing to Reconcile Unknown Outcomes

Post-send timeouts can happen after side effects committed. Use idempotency or status lookups before retrying.

### 12.8. Lacking an Exit Plan from Degraded Mode

Fallbacks can silently become the permanent execution path as data grows staler. Monitor freshness, recovery conditions, and mode controls.

## 13. Fallback Review Checklist

- [ ] Are fallback activation triggers clearly defined?
- [ ] Are transient errors, business errors, permission errors, and config errors distinguished?
- [ ] Does fallback data carry source, `asOf` timestamp, and schema version?
- [ ] Is `maxStaleAge` defined per data type?
- [ ] Are tenant, user, permission scope, and deletion rules preserved?
- [ ] Are data count, size, and query range bounded?
- [ ] Does the client know whether data is `CURRENT`, `STALE`, `PARTIAL`, or `UNAVAILABLE`?
- [ ] Do fallbacks avoid simulating success for side effects?
- [ ] Do queues distinguish `QUEUED` from `SENT` or `COMPLETED`?
- [ ] Was fail open / fail closed chosen based on business and security risk?
- [ ] Do total retries plus fallback stay within the deadline?
- [ ] Do circuit breakers and bulkheads constrain cascading impact?
- [ ] Are recovery, refresh, reconciliation, and degraded-mode exit policies defined?
- [ ] Do tests cover staleness, scope, timeouts, duplicates, deadlines, and recovery?
- [ ] Are metrics and alerts present for fallback activation, stale age, and backlog?

**Conclusion:** Fallbacks are trustworthy only when substitute data and behaviors have explicit bounds. Specify which errors may trigger them, maximum permitted data age, scope boundaries, missing fields, and which side effects must never be faked. Combine deadlines, bounded retries, circuit breakers, idempotency, and recovery procedures so fallbacks do not create new incidents. When no safe alternative exists, returning an explicit unavailable or unknown state protects business integrity far better than a fake success.
