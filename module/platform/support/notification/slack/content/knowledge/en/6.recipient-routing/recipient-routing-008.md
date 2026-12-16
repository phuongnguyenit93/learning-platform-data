# Caching Destination Mappings and Refresh Conditions

## 1. Why Cache Destination Mappings?

In a Slack notification system, an event is typically resolved to one or more destinations based on service, environment, event type, severity, tenant, or owning team. For example, a `billing-api` error in production might go to the billing team's channel, while a staging deployment event goes to a test channel.

If every event queries the database or configuration service to look up the channel, the system adds load and latency to the delivery path. During event bursts, repeatedly looking up the same mapping can become a bottleneck. **Caching destination mappings** keeps frequently used lookup results in memory or a shared cache store, allowing the notification service to resolve destinations faster.

A cache is only a time-bounded copy of routing data. The source of truth remains the configuration database or destination management service. When the cache misses or loses entries, the application must be able to reload from the source of truth. Never treat the cache as the sole store for channel IDs or notification distribution policies.

Caching reduces lookup frequency; it does not by itself guarantee that the channel still exists, that the bot still has send permissions, or that the recipient remains appropriate. Therefore, the design needs TTLs, invalidation mechanisms, error-handling rules, and ways to refresh mappings when configuration changes.

## 2. Distinguishing Business Mappings from Slack Metadata

A system typically has two categories of cacheable data:

1. **Business mappings:** decide which destination an event belongs to, e.g., `PAYMENT_FAILURE + production -> billing-ops`.
2. **Slack metadata:** information about the channel or workspace, such as channel ID, display name, archived status, and owning workspace.

The two categories have different lifecycles. Business mappings change when administrators update routing rules. Slack metadata changes when a channel is renamed, archived, deleted, shared, or when bot access permissions change. The two can be cached separately to refresh only the affected data.

Do not use channel names as stable identifiers in cache. Channel names can be renamed and can change with organizational conventions. Use the Slack-issued `channel_id` as the technical target; channel names should only be used for display or administrative support.

A mapping record can contain:

| Field | Meaning |
|---|---|
| `workspace_id` | Workspace containing the app installation and target channel |
| `tenant_id` | Organization or customer owning the event, in a multi-tenant system |
| `service` | Service emitting the event |
| `environment` | Environment such as `staging` or `production` |
| `event_type` | Event type, e.g., `PAYMENT_FAILURE` or `DEPLOYMENT_COMPLETED` |
| `severity` | Severity used in routing rules |
| `audience` | Recipient scope, e.g., internal or a partner-shared channel |
| `channel_id` | Target Slack channel identifier |
| `enabled` | Whether the mapping is currently active |
| `version` / `updated_at` | Version or update timestamp supporting invalidation and cache checks |

Never put bot tokens, user tokens, or Incoming Webhook URLs into mapping cache records. Secrets must be managed separately via a secret manager or installation security configuration.

## 3. Designing Cache Keys

A cache key must include every dimension that alters the routing outcome. Omitting a critical dimension can cause two distinct events to share a cache entry and route to the wrong channel.

Example logical key:

```text
slack-route:{workspaceId}:{tenantId}:{service}:{environment}:{eventType}:{severity}:{audience}
```

Not every system needs all fields. If a module has only one workspace and does not distinguish tenants, the key can be simplified. However, if an app is installed in multiple workspaces, `workspace_id` must be part of the key; the same service and event type may route to different channels in each workspace.

Guidelines for constructing keys:

- Normalize letter casing, whitespace, and default values before lookup.
- Use stable identifiers instead of mutable display names.
- Include `audience` or recipient classification if internal content and partner-facing content have different destinations.
- Never put message content, tokens, webhook URLs, or personal data in keys.
- Use a key type with stable `equals` and `hashCode` when caching in Java; for Redis, serialize into a clearly formatted string.

Example Java key:

```java
public record SlackRouteKey(
    String workspaceId,
    String tenantId,
    String service,
    String environment,
    String eventType,
    String severity,
    String audience
) {}
```

If a field does not apply, use a standard sentinel such as `DEFAULT` instead of mixing `null` and empty strings. Normalization rules must be applied consistently on both cache writes and cache reads.

## 4. Choosing Where to Store the Cache

There are two common options, depending on instance count and consistency needs:

| Cache type | Characteristics | When appropriate |
|---|---|---|
| Local in-JVM cache | Fast access, no network hop; each instance has its own cache copy | Small applications or when per-instance TTL refresh is acceptable |
| Distributed cache such as Redis | Multiple instances share cached data; supports centralized invalidation | Multiple replicas, shared cache state needed, or to offload source-of-truth lookups |

Local caches are easy to deploy, but evicting an entry on one instance does not automatically evict it on other instances. With three Spring Boot pods, there may be three different mapping copies briefly after a configuration change.

A distributed cache shares entries but adds a network and service dependency. Define behavior when Redis is unavailable: fall back to the source of truth with load limits, use a bounded local fallback, or defer delivery if a safe destination cannot be determined. Never let a Redis outage trigger unbounded query floods against the database.

A system can combine local cache and Redis. When doing so, clearly define read order, per-layer TTLs, how invalidation notifications are broadcast, and how to prevent the local cache from retaining stale data longer than the distributed cache.

## 5. TTL and Expiration Timing

**TTL (time to live)** is the duration a cache entry is considered valid. TTL bounds how long stale data persists when invalidation events are absent or missed.

TTL should reflect how often mappings change and the impact of misrouting:

- Production mappings or Slack Connect channels with strict controls should have shorter TTLs or require proactive invalidation.
- Stable mappings in test environments can use longer TTLs.
- Missing-mapping results (negative cache) should have short TTLs so newly added configurations are recognized quickly.
- Channel metadata caches should use TTLs matched to how often names, statuses, or memberships change.

There is no single right TTL for every system. You can start with a few minutes for routing mappings and tune based on configuration change frequency, lookup load, acceptable staleness window, and invalidation latency. TTL is a safety net, not a replacement for notifying on configuration changes.

Add slight jitter to expiration times or stagger refresh schedules so many entries do not expire simultaneously. If all keys expire at once, a large alert burst can trigger a wave of concurrent queries against the source of truth.

## 6. Local Cache Example with Spring Boot and Caffeine

For single-instance deployments or when per-instance caching is acceptable, Caffeine is a solid local cache choice. The configuration example below sets an entry count limit and write-based TTL:

```yaml
spring:
  cache:
    type: caffeine
    cache-names: slack-route
    caffeine:
      spec: maximumSize=10000,expireAfterWrite=5m
```

This snippet illustrates a 5-minute TTL; actual values should be tuned for load and freshness requirements. `maximumSize` caps entry count so the cache does not grow unbounded across many tenant or event combinations.

Example mapping lookup service:

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class SlackRouteService {
    private final SlackRouteRepository repository;

    public SlackRouteService(SlackRouteRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "slack-route", key = "#key")
    public SlackRouteResolution resolve(SlackRouteKey key) {
        return repository.findEnabledRoute(key)
            .map(SlackRouteResolution::found)
            .orElseGet(SlackRouteResolution::notFound);
    }
}
```

`SlackRouteResolution` is an application-defined data type. It can represent both found and not-found outcomes to cache negative results briefly. By default, returning `null` prevents Spring Cache from caching the result; avoid `null` when controlled negative caching is desired.

Example result type:

```java
public record SlackRouteResolution(
    boolean found,
    SlackDestination destination
) {
    public static SlackRouteResolution found(SlackDestination destination) {
        return new SlackRouteResolution(true, destination);
    }

    public static SlackRouteResolution notFound() {
        return new SlackRouteResolution(false, null);
    }
}
```

If using different TTLs for found versus not-found results, configure two separate caches or use the cache API directly to set per-entry expiration. Never apply a long TTL to `notFound` results, as a newly configured channel might still be treated as nonexistent for too long.

## 7. Cache Invalidation When Configuration Changes

**Invalidation** means deleting or marking a cache entry invalid. It is typically the fastest and cleanest way to propagate updates when administrators change mappings.

Events requiring invalidation can include:

- An administrator changes the destination channel for a service or event type.
- A tenant moves to a different channel.
- A mapping is disabled or deleted.
- Audience changes—for instance, an internal channel is replaced by an approved Slack Connect channel.
- A workspace installation is replaced or workspace routing configuration is updated.
- Metadata indicates a channel was archived or is no longer a valid target.

When the exact changed key is known, evict that entry. When an operation alters multiple keys, use a workspace or tenant version to invalidate the entire old cache namespace.

With Spring Cache, a specific entry can be evicted using `@CacheEvict`:

```java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;

@Service
public class SlackRouteAdminService {
    private final SlackRouteRepository repository;

    public SlackRouteAdminService(SlackRouteRepository repository) {
        this.repository = repository;
    }

    public void updateRoute(SlackRouteKey key, SlackDestination destination) {
        repository.updateRoute(key, destination);
        evictRoute(key);
    }

    @CacheEvict(cacheNames = "slack-route", key = "#key")
    public void evictRoute(SlackRouteKey key) {
        // Cache eviction is handled by Spring through a proxy.
    }
}
```

In this example, `evictRoute` must be invoked through a Spring proxy from another bean or via a dedicated cache-management bean. Calling a cache-annotated method from another method on the same instance (self-invocation) normally bypasses the proxy and fails to trigger the interceptor as expected. For critical updates, use `CacheManager` to evict entries directly after the transaction commits.

Invalidate only after the source-of-truth change has committed successfully. If you evict first and the transaction rolls back, the next read may reload the old configuration; while not necessarily incorrect, this adds extra load and complicates debugging. Across multiple instances, broadcast invalidation events to every instance or use a shared cache.

## 8. Proactive Refresh vs. TTL-Based Refresh

Two refresh mechanisms are commonly used:

| Mechanism | When it occurs | Pros | Cons |
|---|---|---|---|
| Lazy refresh / cache miss | Entry's TTL expires or does not exist; next request reads the source of truth | Simple, loads only actively used keys | First request after expiration incurs lookup latency |
| Proactive refresh | Scheduled job or config event reloads entries before expiration | Can warm the cache and cut send-time latency | Requires managing schedules, refresh errors, and concurrent load |

For critical mappings, a hybrid model often fits best: immediate invalidation when configuration changes, TTL as a safety net, and background refresh for high-traffic keys. There is no need to preload every theoretical key combination; refresh only active mappings or those with real demand.

When using background refresh, prevent multiple requests from detecting expiration and querying the database simultaneously. Use single-flight or per-key synchronization so only one reload runs per key at a time. With Redis, use a short-lived lock or appropriate coordination mechanism so multiple instances do not refresh the same entry concurrently.

## 9. When to Refresh Mappings Based on Slack Errors?

Error responses from Slack can signal that a destination or configuration is no longer valid. However, not every error warrants refreshing the cache. Classify errors before acting.

| Error or situation | Possible meaning | Appropriate action |
|---|---|---|
| `channel_not_found` | Wrong channel ID, channel inaccessible, or token belongs to another workspace | Verify workspace and mapping source; refresh metadata or route in a controlled way and flag error if still failing |
| `not_in_channel` | Bot has not joined the channel or lacks permission to post there | Ask admin to invite the bot or fix membership; cache refresh does not grant permissions |
| `is_archived` | Channel has been archived | Disable destination or fail over to an approved fallback route |
| `missing_scope` | Token lacks required scope | Check OAuth configuration and installation; requires granting scopes/reinstalling per workflow |
| `invalid_auth` or `token_revoked` | Token is invalid, revoked, or no longer accepted | Remediate secret and installation; do not just clear route cache |
| HTTP 429 / rate limited | Slack is throttling request rate | Honor `Retry-After` and reduce send rate; do not refresh mappings due to rate limits |
| Timeout or network error | Uncertain whether Slack received the message | Handle retries and deduplication; do not rush to change destination |

Exact error names and responses depend on the API method. Record `error`, HTTP status, request context, and `Retry-After` if present, without logging tokens or webhook URLs.

Upon receiving `channel_not_found`, you can perform a controlled re-lookup against the source of truth to verify the mapping and workspace. If the mapping still points to the old channel, switch to a newly approved route or move the event to an error state needing attention. Never pick a similarly named channel automatically, as that could expose information to the wrong recipients.

## 10. Preventing Cache Stampedes and Refresh Loops

When an entry expires, many concurrent requests may try to reload from the source of truth at once. This is called a **cache stampede**. During a major alert storm, it can overload the database right when the system is already degraded.

Mitigation measures:

- Use single-flight or per-key synchronization to coalesce concurrent loads of the same mapping.
- Add jitter to TTLs to prevent many entries from expiring simultaneously.
- Set timeouts and attempt limits when reading the source of truth.
- Bound concurrency for refresh jobs.
- Use backoff when the source of truth fails and avoid tight refresh loops.
- Monitor cache misses, refresh failures, and mapping load latency.

Do not handle Slack delivery errors by endlessly clearing the cache and retrying. If the root cause is `not_in_channel`, `missing_scope`, or `invalid_auth`, that loop fixes nothing and generates extra load. Only refresh data relevant to classified errors, cap attempts, and send unrecoverable cases to an action queue or admin alert.

## 11. Controlled Use of Stale Data

Some caches support serving a stale entry while loading fresh data in the background, often called stale-while-revalidate. This keeps the system responsive when the source of truth is temporarily slow. However, for notification routing, using a stale mapping can send data to the wrong channel.

Consider serving stale entries only when:

- The mapping is within a defined maximum stale window.
- No related invalidation event or audience change has occurred.
- The old destination is verified as still appropriate for the data type and workspace.
- The event is not sensitive or subject to strict routing controls.

If a channel transitions from internal to Slack Connect, or vice versa, never use a stale mapping once the audience change is recorded. When a safe destination cannot be confirmed, hold the event in a queue and report an error rather than sending via an old mapping.

For production alerts, stale policies must be explicitly defined by severity. Do not enable stale-while-revalidate as a blanket default for all notification types.

## 12. Negative Caching

Negative caching stores a "mapping not found" outcome for a short period. This helps when an unconfigured key receives repeated requests; without caching, every request hits the source of truth.

For example, `SERVICE_X + staging + DEPLOYMENT_COMPLETED` is not configured yet. You can cache `NOT_FOUND` for 15–30 seconds to curb repeated queries. When an administrator adds a new mapping, the invalidation event must immediately evict that negative entry.

Negative caching requires care:

- Use a shorter TTL than valid mappings.
- Never cache system failures like database timeouts or Redis unavailability as `NOT_FOUND`.
- Distinguish "no route exists" from "could not read source of truth."
- When configuration is created or re-enabled, invalidation must clear the negative result.
- Do not automatically send to a default channel just because no route was found, unless that fallback is explicitly declared and approved.

A resolution object should represent at least three states: `FOUND`, `NOT_FOUND`, and `LOOKUP_FAILED`. Only `FOUND` and `NOT_FOUND` are business outcomes eligible for caching; `LOOKUP_FAILED` should generally be treated as a dependency failure or retried per policy.

## 13. Local Cache and Distributed Cache Across Multiple Instances

In multi-replica deployments, design synchronized invalidation:

```mermaid
flowchart TD
    A[Admin updates route] --> B[Route database]
    B --> C[Emit invalidation event]
    C --> D[Spring Instance A]
    C --> E[Spring Instance B]
    C --> F[Spring Instance C]
    D --> G[Evict local entry]
    E --> H[Evict local entry]
    F --> I[Evict local entry]
```

With shared Redis, updates can write through or delete the central key; any local cache must still receive invalidation notifications or enforce short TTLs to bound staleness. Pub/Sub can broadcast invalidation events, but account for temporarily disconnected subscribers missing messages. Hence, TTLs, version checks, or periodic resynchronization remain necessary.

One approach is storing a `mapping_version` per workspace or tenant. When an instance receives an update event, it evicts stale entries. When uncertain whether all events were received, the application compares versions periodically against the source of truth. If the version changed, the old cache namespace is discarded and reloaded on demand.

Do not broadcast full mappings inside invalidation events if the payload carries unnecessary data. Usually only the normalized route key, workspace/tenant, version, and update timestamp are needed for instances to know what to evict.

## 14. Observing Cache Behavior in Operations

Caches need metrics so the team knows whether they reduce load or serve stale data too long. Useful metrics include:

| Metric | Meaning |
|---|---|
| Cache hit rate | Proportion of routing requests resolved from cache |
| Cache miss count | Number of reads falling through to the source of truth |
| Refresh duration | Time taken to reload mappings |
| Refresh failure count | Number of failed refreshes |
| Entry age | Age of cached data when used |
| Invalidation lag | Time from configuration change until instances evict the entry |
| Negative cache hit | Frequency of repeated lookups for unmapped keys |
| Slack route error count | Delivery errors broken down by channel/workspace or error category |

Do not include channel names, tenant IDs, or fine-grained recipient data in metric labels, as this creates high cardinality. Use bounded labels such as environment, outcome, error class, and cache name; when tracing a specific key, use controlled logs complying with data policies.

Logs should capture the normalized route key, mapping version, cache hit/miss, chosen channel ID as needed, and delivery outcome. Never log tokens, webhook URLs, or sensitive message content.

## 15. Example Cached Routing Flow

Suppose the application receives a `PAYMENT_FAILURE` event for `billing-api` in production. Processing flow:

1. The notification service normalizes the event and constructs a `SlackRouteKey` containing workspace, tenant, service, environment, event type, severity, and audience.
2. `SlackRouteService.resolve(key)` checks the cache.
3. On a cache hit with a valid entry, the service receives the `channel_id` and route metadata.
4. On a cache miss, the service queries the route repository, caches the result, and returns the destination.
5. The Slack adapter sends the message to the selected channel.
6. On success, the application persists `channel_id` and `ts` alongside the incident ID.
7. If Slack returns a channel-related error, the application classifies the error and refreshes the route/metadata only when appropriate.
8. When an administrator updates a route, the system emits an invalidation so instances clear related entries.

```mermaid
flowchart TD
    A[Notification event] --> B[Normalize route key]
    B --> C{Cache hit?}
    C -->|Yes| D[Get destination from cache]
    C -->|No| E[Query route repository]
    E --> F[Update cache]
    F --> D
    D --> G[Check audience and policy]
    G --> H[Slack adapter sends message]
    H --> I{Result?}
    I -->|Success| J[Save channel_id and ts]
    I -->|Channel error| K[Classify and perform bounded refresh]
```

Audience checks must run before sending, even on a cache hit. Caching only speeds up route retrieval; it does not replace policy checks or destination validity verification.

## 16. Common Design Pitfalls

- **Caching by channel name:** names can change; use channel ID as the destination identifier.
- **Omitting workspace or tenant from cache keys:** can return the wrong channel across workspaces or customers.
- **Caching tokens alongside mappings:** increases secret exposure risk and mixes two distinct data lifecycles.
- **Overly long TTLs without invalidation:** route changes can take far too long to take effect.
- **Falling back to a shared channel on cache miss:** can deliver data to unauthorized viewers.
- **Caching database errors as `NOT_FOUND`:** turns dependency failures into incorrect business states.
- **Refreshing on every Slack error:** token, scope, membership, or rate-limit errors are not fixed by reloading routes.
- **Evicting local cache on only one instance:** other replicas continue using stale mappings.
- **Lacking cache stampede protection:** concurrent requests reloading an expired key can overload the source of truth.
- **Using stale mappings after audience changes:** can leak information to inappropriate channels.
- **Not observing invalidation lag:** teams cannot tell which instances still hold old configuration.

## 17. Implementation Principles

When building a destination-mapping cache for a Java/Spring application, define the source of truth, design keys that distinguish workspace/tenant/service/environment/audience, store channel IDs rather than channel names, and set TTLs based on freshness requirements. Use proactive invalidation when configuration changes, TTL-based refresh as a safety net, and classify Slack errors before refreshing data.

For single-instance systems, a local cache like Caffeine works well. For multi-instance deployments, use Redis or synchronized invalidation to prevent replicas from running divergent mappings for too long. Always bound refreshes, negative caching, stale data usage, and fallbacks with explicit policies. When a safe destination cannot be determined, hold the event for handling rather than guessing a substitute channel.
