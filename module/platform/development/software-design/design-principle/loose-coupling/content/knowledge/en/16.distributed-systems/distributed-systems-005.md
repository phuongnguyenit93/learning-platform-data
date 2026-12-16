# Release Coupling When Changes Force Multiple Services to Deploy Together

## Objectives

In a distributed system, services can be deployed as separate units. However, having multiple processes, containers, or repositories does not automatically create independent releasability. If a change in service A only works when service B is updated simultaneously, the two services still have **release coupling**.

Release coupling occurs when a component cannot be safely deployed or put into use without coordinating versions, schemas, configurations, or release timing with another component. For example, the Order service renames a field in its API, while the Reporting service only understands the old name. Without a compatibility phase, the two services must be deployed simultaneously or require a coordinated release.

Loose coupling design aims to maintain clear collaboration contracts and reduce ripple effects when implementations change. Therefore, it is necessary to recognize when multiple services are locked into the same release cadence, find the root cause of the dependency, and choose ways to introduce compatibility step by step.

This lesson focuses on **release coupling**, distinguishing it from runtime coupling, identifying common causes, and applying techniques such as backward-compatible changes, expand-contract, versioning, contract testing, and decoupling deployment time from feature activation time.

After this lesson, you will be able to:

- Explain release coupling and distinguish it from runtime coupling.
- Recognize signs that multiple services must deploy simultaneously.
- Locate root causes in APIs, data schemas, shared libraries, configurations, and event contracts.
- Design compatible changes so producers and consumers can upgrade at different times.
- Use expand-contract, versioning, and contract testing to reduce release coordination.
- Identify when a coordinated release should be kept due to business invariants or genuine technical constraints.
- Measure release independence using operational evidence.

## 1. What Is Release Coupling?

A service may have its own build, test, and deployment pipelines yet still be unable to release independently. If its pipeline must wait for another service to finish deploying before running in production, or both must go to production within a narrow window, they have release coupling.

For example:

1. The Order service renames `customerName` to `buyerName` in its response.
2. The Reporting service still reads `customerName`.
3. Deploying only the new Order service breaks Reporting.
4. Teams must deploy both services in the same release or delay the change.

The issue is not whether the two services communicate. Communication is normal. The issue is that **an internal change on the provider side forces consumers to change and deploy at the same time**.

~~~mermaid
flowchart LR
    A[Order service v2] -->|buyerName only| B[Reporting service v1]
    B --> X[Runtime failure]
    A -. must coordinate release .-> B
~~~

If the provider can maintain the old contract during a transition period, Reporting can keep working while being upgraded later. Deploying the two services is then no longer locked to the same point in time.

## 2. Distinguishing Deployment, Release, and Feature Activation

These terms are often used interchangeably, yet they describe different steps:

- **Build:** produce an artifact from source code and dependencies.
- **Deploy:** deliver an artifact or configuration to an environment.
- **Release:** allow the new version or behavior to serve users or consumers.
- **Activate:** turn on a specific feature or processing path, possibly via a feature flag or configuration.

A service can be deployed first without activating the new feature yet. This enables phased rollouts and readiness verification before expanding usage.

For example, the Order service can be deployed capable of returning both `customerName` and `buyerName`. Reading `buyerName` in consumers is turned on after consumers support it. Once all consumers have migrated, the old field is removed.

Separating these steps reduces simultaneous-release requirements. However, feature flags do not fix an incompatible contract if the new code already breaks old consumers as soon as it is deployed. Artifacts must be able to coexist before the feature is activated.

## 3. How Does Release Coupling Differ from Runtime Coupling?

**Runtime coupling** describes dependencies during system execution: one service calls another's API, waits for a response, or needs that service available to complete an operation.

**Release coupling** describes dependencies during change and deployment: one service can only be released safely when another service is updated or coordinated at the same time.

The two can occur independently:

| Scenario | Runtime Coupling | Release Coupling |
|---|---|---|
| A calls B's stable API; B keeps multi-version compatibility | Yes | Low |
| A and B do not call each other at runtime, but share an internal library requiring synchronized upgrades | Not necessarily | Yes |
| A emits events via broker; B handles events under compatible schemas | Asynchronous data relationship | Low if schemas are well governed |
| A and B both modify a shared table; schema changes break the other's code | Possibly | High |
| A calls B synchronously and every API change forces deploying both | Yes | High |

The goal is not to eliminate all runtime interaction. A service can depend on another service's capability while still deploying independently if contracts maintain compatibility and have clear error-handling policies.

Conversely, two services that never call each other directly can still be release-coupled through shared schemas, shared libraries, or synchronously managed configurations.

## 4. Signs That Multiple Services Are Locked into One Release

Look for signs in change history, pipelines, and deployment procedures:

- One PR changing an API must modify code across multiple repositories.
- Service A's pipeline waits for Service B to finish deploying to production before proceeding.
- Teams maintain a fixed release train because services are incompatible across skewed versions.
- A schema change forces all consumers to stop or deploy together.
- A shared library changes a data type, forcing multiple services to rebuild immediately.
- Rolling back one service prevents another service from functioning.
- Teams must schedule coordination meetings for every API or event field change.
- One service frequently delays releases because consumers are not ready to upgrade.
- CI only tests the latest pair of versions without verifying coexistence with currently running versions.

Not every coordinated deployment is a flaw. A major change may require synchronization due to business invariants or data migration constraints. What warrants investigation is whether coordination has become the default requirement for routine changes.

Several metrics can be tracked:

- Percentage of releases requiring coordination across two or more services.
- Number of deployments blocked by incompatible consumers.
- Time from when a producer is ready until consumers can upgrade.
- Number of simultaneous multi-service rollbacks.
- Number of API/schema changes containing breaking changes.
- Duration for maintaining parallel compatible versions.

These metrics help identify trends. Do not use microservice count or deployment count alone as a measure of release independence.

## 5. Common Cause: Breaking API Contract Changes

An API can become a source of release coupling when a producer changes structure or semantics without preserving compatibility.

Initial API example:

~~~json
{
  "orderId": "O-1042",
  "customerName": "An",
  "total": 250000
}
~~~

Consumer reads `customerName`. Producer wants to rename it to `buyerName`:

~~~json
{
  "orderId": "O-1042",
  "buyerName": "An",
  "total": 250000
}
~~~

If the producer removes the old field in the same release, old consumers fail. Release coupling can be reduced with a transition process:

1. Producer adds `buyerName` while keeping `customerName`.
2. Deploy the producer version compatible with both old and new consumers.
3. Consumers switch to reading `buyerName`.
4. Confirm no consumers still use the old field.
5. Producer removes `customerName` in a separately managed breaking change.

During the transition, the producer needs a single authoritative data source for both fields to avoid conflicting values. If the new field has different semantics, do not simply copy the old value without defining rules.

### 5.1. Backward Compatibility and Forward Compatibility

- **Backward compatibility:** a new version of the producer still serves old consumers.
- **Forward compatibility:** a consumer can handle a contract with permitted additions or changes without failing.
- **Compatibility across coexisting versions:** producers and consumers at different versions collaborate safely during a rollout.

Not every format or protocol provides these guarantees automatically. For example, JSON consumers often ignore unknown fields when designed to do so, yet can fail if a required field is missing or a data type changes.

Clearly specify who the producer is, who the consumers are, which versions are running, and what kinds of changes are allowed. Do not merely write "API is backward compatible" without stating the scope.

## 6. Using Expand-Contract for Schema Changes

Expand-contract is a way to change a contract or schema across multiple phases so old and new versions can coexist.

~~~mermaid
flowchart TD
    A[1. Expand: add new structure] --> B[2. Migrate: consumers switch to new structure]
    B --> C[3. Observe: confirm old structure is unused]
    C --> D[4. Contract: remove old structure]
~~~

Example of renaming `customer_name` to `buyer_name` in a database:

**Phase 1 — Expand**

- Add column `buyer_name`.
- New code writes both old and new columns during the transition, or uses a controlled sync mechanism.
- Read code supports reading from the new column with a fallback following defined rules.

**Phase 2 — Migrate**

- Backfill historical data into `buyer_name`.
- Deploy consumers reading the new column.
- Monitor queries and errors to detect which consumers still read the old column.

**Phase 3 — Observe**

- Confirm all consumers have migrated.
- Check reports, batch jobs, dashboards, scripts, and operational tasks.
- Stop writing the old column once no consumers depend on it.

**Phase 4 — Contract**

- Drop the old column and compatibility code.
- Remove transitional sync mechanisms.
- Update schema documentation and contract tests.

Do not drop the old column immediately after deploying the new code. Batch jobs or older consumer versions may still be running. The observe phase should rely on telemetry and a consumer inventory, not merely assumptions from a repository list.

### 6.1. Avoiding Inconsistent Dual-Writes

Writing in two places or two columns can create skewed state if one operation succeeds while the other fails. Choose one of the following approaches:

- Write both in the same transaction when in the same database.
- Use a single authoritative source and sync copies via a retryable mechanism.
- Use time-bounded triggers or migrations if the organization clearly understands side effects.
- Have reconciliation checks and alerts when the two values differ.

Expand-contract is a rollout strategy, not a reason to maintain two data models forever.

## 7. Avoiding Shared Databases as Inter-Service Contracts

If multiple services directly read and write the same schema, one table change can force all services to deploy together. This creates data coupling and release coupling even when each service has its own repository.

~~~mermaid
flowchart TD
    O[Order service] --> DB[(Shared orders schema)]
    R[Reporting service] --> DB
    F[Fulfillment service] --> DB
~~~

When the Order service renames a column, it must find and update every consumer query. Services may also inadvertently rely on indexes, triggers, constraints, or internal relationships unknown to the owner.

Directions to reduce coupling:

- Each service owns its own data and schema.
- Consumers read through published APIs or read models.
- Use events to distribute necessary changes to consumers.
- Create dedicated projections tailored to read needs.
- Manage migrations and contracts at data ownership boundaries.
- If data must be shared, clearly define read rights, versions, and compatibility policies.

Separating databases does not necessarily require a dedicated database server per service. What matters is clear schema ownership and change authority; other services should not arbitrarily depend on internal tables.

If reporting needs to query data across multiple sources, a read model or analytical store may fit better than querying write tables of multiple services directly.

## 8. Shared Libraries Can Create Release Coupling

Shared libraries help reuse data types, clients, or logic. However, if multiple services depend on the same package and package changes force everyone to upgrade simultaneously, the library has become a point of release coupling.

For example, a `company-domain-model` package containing `Order`, `Customer`, and `Payment` is imported directly by many services. A change in `Order` can force every consumer to rebuild, even when each service only needs a small slice of the model.

Distinguish between:

- **Stable foundational libraries:** logging APIs, tracing APIs, or primitives with stable contracts can be widely shared.
- **Integration contract libraries:** published DTOs or schemas can be useful if versioned and managed compatibly.
- **Shared implementation libraries:** business code or ORM entities shared across services often leak details and create strong release coupling.

Mitigation measures:

- Keep shared libraries small and owned.
- Do not share entities or internal persistence structures.
- Apply semantic versioning and publish breaking changes clearly.
- Support multiple versions during transitions when needed.
- Let consumers choose when to upgrade while contracts remain compatible.
- Use schemas/protocols as contracts where appropriate instead of importing full implementation code.

You do not need to eliminate every shared library. Assess whether a library shares a stable abstraction or forces multiple services into a single deployment model.

## 9. Versioning APIs and Events

Versioning lets consumers and producers transition on a planned schedule. However, bumping version numbers does not solve coupling if every consumer must upgrade at once or the producer does not maintain the old version long enough.

For APIs, you can use:

- Endpoint versions such as `/v1` and `/v2` for incompatible changes.
- Header or media-type versioning if the system already has clear conventions.
- Deprecation rules with support windows.
- Migration guides and request/response examples.
- Telemetry to identify which consumers still use old versions.

For events, govern schemas and semantics:

- Add optional fields with clear defaults when compatible.
- Do not alter the meaning of existing fields.
- Consumers ignore unknown fields when the contract permits.
- Use new versions or new event types for breaking changes.
- Test producers and consumers against schema versions.

Old event example:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "orderId": "O-1042",
  "total": 250000
}
~~~

Extended data version:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "orderId": "O-1042",
  "total": 250000,
  "currency": "VND"
}
~~~

If old consumers can ignore `currency` and `total`'s semantics stay unchanged, a compatibility window is possible. If consumers must know the currency to compute accurately, the producer needs a plan to upgrade consumers before relying on the new field.

Versioning is a transition-management tool, not a license to change schemas arbitrarily.

## 10. Contract Testing Verifies Coexistence

Producer unit tests verify internal code correctness, but do not prove real consumers understand the contract. Contract testing verifies expectations at boundaries between services.

A common workflow:

1. Consumer describes the requests, responses, or events it needs.
2. The contract is stored and versioned.
3. Provider runs verification tests to confirm it can satisfy the contract.
4. CI verifies the new provider against supported consumer contracts.
5. Deployment is permitted when all versions that must coexist are compatible.

Consumer expectation example:

~~~json
{
  "consumer": "reporting-service",
  "provider": "order-service",
  "request": {
    "method": "GET",
    "path": "/orders/O-1042"
  },
  "response": {
    "status": 200,
    "body": {
      "orderId": "O-1042",
      "customerName": "An"
    }
  }
}
~~~

When the producer adds `buyerName`, the old contract must still pass during transition. Once consumers have migrated and the old contract is retired in a controlled manner, the provider can remove the old field.

Contract tests do not replace integration tests, business testing, or performance testing. They focus on what consumers actually rely on, catching breaking changes before deployment.

### 10.1. Avoid Over-Constraining Contract Tests

If a contract records every unrelated field, field order, or internal detail, the provider will struggle to change even when consumers do not depend on them. Contracts should reflect what consumers actually need rather than copying entire responses.

Consumer-driven contracts also require governance. An obsolete consumer no longer in use should not keep the provider in compatibility mode indefinitely. Maintain an inventory, owners, and expiration criteria for inactive contracts.

## 11. Decoupling Deployment from Activation Using Feature Flags

Feature flags allow deploying new code while turning on new behavior only when prerequisites are ready. This is useful when rolling out across multiple services step by step.

For example:

1. Deploy the Order service capable of returning both old and new fields.
2. Deploy the Reporting service capable of reading the new field with the feature flag off.
3. Verify both services run stably.
4. Enable the flag for Reporting to read the new field.
5. Monitor errors and usage.
6. When safe, stop using the old field and remove compatibility code.

Notes:

- Flags need an owner, purpose, and expiration date.
- Do not let temporary flags live forever.
- Test both enabled and disabled branches.
- Flags do not substitute for compatible contracts when two versions run concurrently.
- If enabling a flag initiates a new data flow, ensure a rollback or kill switch exists.
- Do not let flag state turn into an opaque global dependency.

Feature flags reduce release-timing coupling when code can coexist. They do not turn a breaking change into a compatible one.

## 12. Canary, Rolling Deployments, and Rollback Capability

Rolling deployments bring up new version instances gradually while old versions continue serving traffic. This requires both versions to operate safely with data, requests, and events during transition.

Canary deployments route a small percentage of traffic to the new version for observation before expanding. This catches bugs early, provided clear metrics and rollback criteria exist.

To support safe rollouts:

- Schemas and APIs must be compatible across old and new versions.
- Migrations must allow coexistence during deployment.
- Consumers must handle events from both previous and subsequent producer versions.
- Sessions, caches, and serialization must not assume a single version.
- Rollbacks must account for data written by the new version.
- Mechanisms must exist to halt rollouts or disable features if errors cross thresholds.

Rolling back code does not automatically reverse data. For example, if the new version writes a status that the old version does not understand, rolling back can break the system. Therefore, data compatibility must be considered alongside binary/API compatibility.

## 13. When Should a Coordinated Release Be Kept?

Not all release coupling can or should be eliminated immediately. Some changes may require coordination because:

- A business invariant must hold across multiple components in the same transition step.
- A legacy protocol or format does not support coexistence.
- Encryption, authentication, or security key changes require a controlled synchronized cutover.
- Data must be transformed within an indivisible consistency window.
- An external system supports only one version at a time.
- A major change is executed as a planned migration with rollback and risk controls.

In such cases, clarify the scope and duration of coordination. A synchronized release can be an intentional decision, provided the team understands the cost, has a rollback plan, and does not let it become the default way to ship every change.

If two services always have to change together because they share a single policy and the same data, review service boundaries. They may not be two meaningful independent deployment units. Splitting services solely to have multiple deployment units increases coordination costs.

## 14. Process for Diagnosing and Reducing Release Coupling

When discovering two services frequently need simultaneous deployments, proceed in order:

1. **Pick a concrete change:** identify the most recent blocked or coordinated release.
2. **Map consumers:** list APIs, events, database tables, libraries, and configurations used by other services.
3. **Locate breaking points:** which change prevents old and new versions from coexisting?
4. **Classify coupling:** API, schema, library, event, config, runtime, or business workflow.
5. **Find contract owner:** who holds authority to change and announce deprecation?
6. **Design compatibility phase:** add first, migrate second, remove last.
7. **Verify coexistence:** run contract tests against supported consumer versions.
8. **Separate deploy and activate:** use feature flags or phased rollouts when suitable.
9. **Observe legacy usage:** measure which consumers still use old fields, endpoints, or event versions.
10. **Contract in a controlled manner:** remove legacy only with evidence that no supported consumers remain.
11. **Re-evaluate boundaries:** if services always release together, examine ownership and service boundaries.

Example investigation table:

| Service | Active Contract | Planned Change | Can Old Consumer Coexist? | Action |
|---|---|---|---|---|
| Order | REST response | Rename `customerName` | Not yet | Add `buyerName`, keep old field |
| Reporting | REST consumer | Read `buyerName` | Yes after producer expands | Deploy new consumer |
| Order DB | `orders` schema | Rename name column | Not yet | Expand-contract and backfill |
| Analytics | `OrderPlaced` event | Add `currency` | Yes if field is optional | Version/schema contract tests |

## 15. Common Mistakes

**Assuming separate pipelines equal release independence.** If changes still force simultaneous deployments, release coupling remains.

**Making big-bang API or schema changes.** Producers and consumers must upgrade together, creating outage windows and painful coordination. Use compatibility phases whenever possible.

**Versioning for every minor change.** Too many versions raise support overhead. Prefer compatible changes; reserve new versions for genuinely breaking or semantically distinct changes.

**Keeping compatibility indefinitely.** Legacy fields, endpoints, and adapters complicate the system. Establish telemetry, owners, and deprecation deadlines.

**Using feature flags to mask incompatible contracts.** Flags do not help if deploying the new version breaks old consumers before the flag is turned on.

**Sharing database schemas across services.** One migration can force multiple services to coordinate. Govern data ownership and publish clear read/write contracts.

**Sharing entities and business code via shared libraries.** Consumers get locked into the same deployment model. Share stable abstractions or versioned schemas only when genuinely needed.

**Testing only the latest version.** Production routinely runs skewed versions during rollouts. Test supported coexisting combinations.

**Trying to eliminate all coordination.** Some migrations or invariants require planned releases. What matters is bounding, explaining, and managing risk.

## Conclusion

Release coupling occurs when one service cannot safely deploy a change unless another service upgrades or coordinates at the same time. Causes usually lie in incompatible API contracts, shared schemas, libraries, events, or configurations. Design contracts so old and new versions can coexist, execute changes with expand-contract, verify with contract testing, and separate deployment from activation when appropriate. If a pair of services always has to release together, re-evaluate their ownership and boundaries. The goal is to let each component change within clear contract limits while coordinating deliberately when business invariants genuinely require it.
