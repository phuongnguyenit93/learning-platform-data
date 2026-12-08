# Deploying When Old and New Contracts Coexist in Microservices

A microservices system rarely upgrades every component at once. While one service deploys a new version, its callers may still run an older SDK; during a rolling deployment, Pods of the same service may run two versions simultaneously; and mobile clients or event consumers may continue using an older contract for weeks. In these situations, **supporting old and new contracts concurrently** is essential for independent releases and minimal downtime.

This lesson explains how to design, implement, test, and retire contract transition phases in Microservices. Here, a contract spans API requests/responses, event schemas, error-handling rules, data semantics, and storage assumptions required by active application versions. The goal is a controlled upgrade path: **expand compatibility → deploy safely → migrate consumers → remove the old contract**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why old and new versions must coexist during rolling deployments, canaries, and independent releases.
- Distinguish API, event, and storage contracts, and identify providers and consumers for each.
- Design changes using the Expand–Migrate–Contract pattern so services never have to deploy in lockstep.
- Implement two REST API versions sharing a single business core instead of duplicating logic.
- Plan compatibility across event producers/consumers, database migrations, and retries.
- Select deployment ordering, canary criteria, rollback thresholds, and contract deprecation timing.
- Build mixed-version tests and monitor runtime behavior throughout transitions.
- Recognize risks around dual-writes, dual-format data, feature flags, and irreversible semantic changes.

## 2. Why Do Old and New Contracts Frequently Coexist?

Suppose Order Service calls Payment Service over HTTP:

~~~text
Order Service v1 ----------+
                           |--> Payment Service v2
Order Service v2 ----------+
~~~

The Payment team wants to change `amount` (an integer representing VND) into `amountMinorUnits` (smallest currency unit) and add `currency`. If Payment accepts only the new request, Order v1 breaks the moment Payment deploys. If Order v2 deploys before Payment v1 understands the new format, requests fail as well.

Similar situations occur with:

1. **Rolling deployments:** load balancers still distribute requests across old and new instances.
2. **Canary releases:** only a slice of traffic exercises the new version.
3. **Blue–green deployments:** two environments coexist before full cutover.
4. **Non-simultaneous client upgrades:** mobile apps, partners, or other services continue calling old endpoints.
5. **Async messaging:** events retained in brokers may be replayed by new consumers, while old consumers receive events from new producers.
6. **Rollbacks:** an older binary resumes running after schemas and data already evolved.
7. **Multi-region deployments:** regions upgrade at staggered times, or caches/CDNs hold old payloads.

The common thread is **heterogeneous transition timing**. Designs must define a transition window in which every supported version combination works properly.

## 3. What Does a "Contract" Encompass?

Do not equate a contract solely with endpoint URLs or JSON structure. A real contract spans multiple layers:

| Contract Type | Surface of Change | Example |
|---|---|---|
| HTTP/REST | URL, method, headers, status codes, request/response | `POST /v1/payments` and `POST /v2/payments` |
| gRPC/Protobuf | RPC method, message field numbers/types, enums, streaming | Adding an optional field to `PaymentRequest` |
| Events | Topic, event type/version, schema, routing key, ordering | `OrderPlaced` v1 and v2 coexisting |
| Database | Schema, columns, constraints, historical rows | Adding new column before dropping old column |
| Business semantics | Units, calculation rules, status meanings, idempotency | `amount` shifting from VND to minor units |
| Operational | Auth, deadlines, timeouts, retries, feature flags | New required header or permission scope |

A change can be syntactically compatible yet semantically breaking. For example, keeping the field name `amount` while changing `100000 VND` to `100000 cents` causes consumers to miscalculate money even though JSON parses cleanly.

When planning, always specify **the provider, the consumer, each side's version, and the exact contract**. "Service v2 is compatible with v1" is too vague if a service exposes multiple endpoints and events with distinct policies.

### 3.1. Backward Compatibility vs. Forward Compatibility

Two practical questions:

- **Can a new provider serve an old consumer?** Required when deploying providers first while old clients haven't changed.
- **Can a new consumer work with an old provider?** Required when consumers deploy early or traffic still hits old provider instances.

For events/schemas, also ask:

- **Can a new consumer read old events?** Critical for replays, backlogs, or reprocessing.
- **Can an old consumer read new events?** Critical when new producers ship before consumers.

Neither direction implies the other. Marking a new field optional on the producer fails if old parsers are strict or mishandle new enum values.

## 4. Designing an Expand–Migrate–Contract Strategy

This is the core model for multi-version deployments:

~~~text
Phase 0: Old contract only
      |
      v
EXPAND: Provider understands/serves both old and new contracts
      |
      v
MIGRATE: Shift consumers in cohorts; monitor old contract usage
      |
      v
CONTRACT: Remove old contract only after support window expires
      |
      v
Target state: New contract is standard
~~~

**Expand** does not mean immediately switching every call to the new format. Its goal is enabling components to accept both formats safely. **Migrate** can span apps, data, events, client SDKs, and operational workflows. **Contract** removes legacy compatibility code only once telemetry proves consumers no longer depend on it.

### 4.1. Prerequisites to Identify Upfront

- Versions currently running in production, canary, regions, and clients that cannot be force-upgraded.
- Which contracts consumers actively use: fields, endpoints, enums, error handling, events.
- Expected lifespan of the old version and deprecation policy.
- Whether v1 and v2 binaries must share the same database concurrently.
- On rollback, whether old binaries can read data written by new binaries.
- How to confirm legacy traffic drops below acceptable thresholds before removing compatibility paths.

Without inventory and telemetry, "we sent an upgrade notice" is not evidence that all consumers migrated.

## 5. End-to-End Example: Evolving a Payment Contract

Initially, Order Service v1 sends:

~~~http
POST /v1/payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-42

{
  "orderId": "order-42",
  "amount": 150000
}
~~~

In this example, v1 `amount` is implicitly VND. The team wants multi-currency support and defines v2:

~~~http
POST /v2/payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-42

{
  "orderId": "order-42",
  "amountMinorUnits": 150000,
  "currency": "VND"
}
~~~

For VND, this illustrative value happens to match the old integer per internal convention, whereas fractional currencies differ in `amountMinorUnits`. Therefore, adapters must **convert using explicit unit rules** rather than assuming identical values across all currencies.

During transition:

- Payment v2 serves both `/v1/payments` and `/v2/payments`.
- Order v1 keeps calling `/v1/payments`.
- Order v2 calls `/v2/payments` after Payment v2 is live and verified.
- Both endpoints invoke the same internal payment logic using a canonical currency model.
- Once Order v1 and legacy consumers pass their support window, `/v1/payments` is removed.

### 5.1. Illustrative Compatibility Matrix

| Consumer \ Provider | Payment v1 (API v1 only) | Payment v2 (API v1 + API v2) |
|---|---|---|
| Order v1 (calls API v1) | PASS | PASS |
| Order v2 (calls API v2 only) | FAIL | PASS |
| Order v2 with API v1 fallback | May PASS after testing | PASS |

These outcomes are **illustrative assumptions for the example**, not empirical measurements. The matrix shows Payment v2 should deploy before enabling API v2 calls in Order v2. During Payment v2 rolling rollout, if v1 instances still serve traffic, gateways or service discovery must ensure API v2 calls hit instances that support it.

## 6. Structuring Code to Serve Two Contracts

A safe pattern keeps **two thin interface adapters** sharing one business service. Each adapter translates payloads into a unified internal model:

~~~text
HTTP /v1/payments ---> V1 Controller ---> V1 Mapper ---+
                                                        |
                                                        v
                                                 PaymentUseCase
                                                        |
                                                        v
                                                Domain / Persistence
                                                        ^
                                                        |
HTTP /v2/payments ---> V2 Controller ---> V2 Mapper ---+
~~~

This keeps business logic in one place. When the old contract retires, removing the v1 controller/mapper carries minimal risk to core domain logic.

### 6.1. Condensed Spring Boot Example

~~~java
record PaymentV1Request(String orderId, long amount) {}

record PaymentV2Request(
    String orderId,
    long amountMinorUnits,
    String currency
) {}

record PaymentCommand(
    String orderId,
    long amountMinorUnits,
    String currency
) {}

interface PaymentUseCase {
    String pay(PaymentCommand command, String idempotencyKey);
}
~~~

The v1 adapter preserves VND semantics per the legacy contract:

~~~java
@RestController
@RequestMapping("/v1/payments")
class PaymentV1Controller {
    private final PaymentUseCase useCase;

    PaymentV1Controller(PaymentUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping
    ResponseEntity<Map<String, String>> create(
            @RequestBody PaymentV1Request request,
            @RequestHeader("Idempotency-Key") String key) {

        // v1 convention in this example: amount is an integer in VND.
        PaymentCommand command = new PaymentCommand(
            request.orderId(), request.amount(), "VND"
        );

        String id = useCase.pay(command, key);
        return ResponseEntity.status(201).body(Map.of("paymentId", id));
    }
}
~~~

The v2 adapter accepts explicit currency and minor units:

~~~java
@RestController
@RequestMapping("/v2/payments")
class PaymentV2Controller {
    private final PaymentUseCase useCase;

    PaymentV2Controller(PaymentUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping
    ResponseEntity<Map<String, String>> create(
            @RequestBody PaymentV2Request request,
            @RequestHeader("Idempotency-Key") String key) {

        PaymentCommand command = new PaymentCommand(
            request.orderId(),
            request.amountMinorUnits(),
            request.currency()
        );

        String id = useCase.pay(command, key);
        return ResponseEntity.status(201).body(Map.of("paymentId", id));
    }
}
~~~

This illustrative snippet focuses intentionally on the two endpoints and translation layer. Real applications need bean wiring, validation, per-currency minor-unit conversion rules, authorization, exception mapping, persistence, event publication, and separate idempotency verification. If v1 had distinct response shapes or error codes, the adapter must preserve the exact v1 contract rather than accidentally changing it through the shared use case.

### 6.2. One Versionless Endpoint vs. Versioned Endpoints?

Common ways to distinguish contracts:

| Approach | Example | Strengths | Considerations |
|---|---|---|---|
| Version in URL | `/v1/orders`, `/v2/orders` | Clear in logs, routing, and visibility | Manage parallel endpoints and deprecation schedules |
| Version in header | `API-Version: 2` | Stable URLs | Gateways, caches, and observability must inspect headers |
| Media-type versioning | `Accept: application/vnd.example.order-v2+json` | Explicit representation | Operations and tooling can be heavier |
| Single compatible contract | Add optional fields, keep old semantics | Fewer endpoints | Fits only when no breaking behavior occurs |

Endpoint versions do not have to match service deployment versions. Payment Service v2.7 can serve both API v1 and API v2 contracts. Service versions identify artifacts; API versions manage public contracts.

## 7. Place Translation Boundaries at the Adapter

When accepting two payloads, translate as close to the boundary as possible into a single internal model. Avoid littering business layers with "if request came from v1 else v2" branches.

Example adapter rules:

1. Validate payloads against their respective version schemas.
2. Convert fields, units, enums, and defaults into the internal model.
3. Reject ambiguous inputs rather than guessing—e.g., if both `amount` and `amountMinorUnits` appear with conflicting values.
4. Execute the shared use case and enforce idempotency in one place.
5. Map results back to the response shape/status codes expected by that version.

Purely structural changes need only simple mappers. Business-rule changes require semantic tests; if two APIs genuinely carry different business guarantees, express explicit policies at the application layer instead of leaking version checks into the domain.

## 8. Database Schemas When Old and New Binaries Run Concurrently

Rolling deployments create windows where App v1 and App v2 access the same database. Dropping an old column before all old Pods exit breaks v1 mid-rollout.

### 8.1. Column Rename Example

Suppose table `customers` has column `full_name`, and App v2 wants `display_name`.

**Expand phase:** add the new column safely without breaking old binaries:

~~~sql
ALTER TABLE customers
ADD COLUMN display_name text;
~~~

App v1 keeps reading/writing `full_name`. App v2 reads `display_name` and falls back to `full_name` before backfill completes. While both v1 and v2 write, value synchronization must be explicitly designed.

**Migrate phase:** backfill historical data:

~~~sql
UPDATE customers
SET display_name = full_name
WHERE display_name IS NULL;
~~~

On large tables, run backfills in bounded batches with lock/transaction limits, progress tracking, and re-run safety. While v1 writers remain active, a one-shot backfill will not keep `display_name` fresh; use controlled synchronization.

**Contract phase:** drop the old column only after all supported binaries, background jobs, and reports stop relying on it:

~~~sql
ALTER TABLE customers
DROP COLUMN full_name;
~~~

These SQL statements are illustrative. Real projects must version migrations (Flyway/Liquibase or equivalent), test on realistic data scales, and maintain rollback/roll-forward plans.

### 8.2. Questions to Answer Before Migrating

- Does App v1 run cleanly on the Expanded schema?
- Does App v2 read rows correctly both before and after backfill?
- If App v1 keeps writing, is data read by App v2 consistent?
- If App v2 writes in the new format, can App v1 read it or roll back safely?
- Does the migration take long locks, spike latency, or clash with current connection pools?
- Are reporting/ETL pipelines reading the old column outside the service list?

Many systems keep a long gap between Expand and Contract. Never equate "schema migration applied" with "safe to drop old columns."

### 8.3. Dual-Write: Use Only When Truly Necessary

If two versions must write both `full_name` and `display_name`, adapters or data-sync mechanisms can write both during transition. Yet dual-writes create anomalies: one write succeeds while the other fails; write ordering diverges; backfills overwrite newer edits; retries produce inconsistent state.

Design safeguards:

- Define a single **source of truth** and precedence rules on conflict.
- For two columns in one database, use a single transaction and handle updates from legacy binaries.
- Monitor mismatch metrics between old/new fields; never drop old fields before data converges.
- Across separate datastores, use outbox/CDC or idempotent retry mechanisms with error tracking; never assume two network calls behave as an atomic transaction.
- Design fallback reads and an explicit end date for dual-writing.

Never leave dual-writes running indefinitely as a substitute for finishing migration.

## 9. Old and New Events on Message Brokers

Events often outlive individual HTTP requests. Messages written to Kafka may remain under retention or replay later; un-upgraded consumers may receive events emitted by new producers.

Old contract example:

~~~json
{
  "eventId": "evt-100",
  "eventType": "OrderPlaced",
  "eventVersion": 1,
  "orderId": "o-100",
  "amount": 150000
}
~~~

New contract adding `currency` and `amountMinorUnits`:

~~~json
{
  "eventId": "evt-100",
  "eventType": "OrderPlaced",
  "eventVersion": 2,
  "orderId": "o-100",
  "amountMinorUnits": 150000,
  "currency": "VND"
}
~~~

If consumer v1 requires `amount`, it fails on v2 events. If consumer v2 reads only `amountMinorUnits`, replaying v1 events breaks.

### 9.1. Event Evolution Strategies

**Option A — Backward-compatible extension on the same event:** retain old fields, add new fields with sensible defaults/validation. Fits when semantics don't conflict and old consumers ignore unknown fields.

**Option B — Time-bounded dual publishing:** producer emits both v1 and v2 events to clearly separated channels or event types. Fits breaking changes where consumers migrate on different schedules. Requires `eventId`/`correlationId` and deduplication against double business processing.

**Option C — Event translator:** an adapter reads old events and translates them into new events for a subset of consumers (or vice versa if lossless). Track provenance, versions, and traceability.

**Option D — Multi-version consumer:** new consumers accept both v1 and v2 via versioned parsers normalized into a unified domain event. Ideal when long-term historical replay is needed.

No single option fits every system. Decide based on consumer count, upgrade lag, retention/replay needs, schema policies, semantic convertibility, and operational cost.

### 9.2. Preventing Duplicate Side Effects During Dual Publishing

When one business occurrence emits both v1 and v2 events, a consumer subscribed to both channels could process the same order twice. Specify:

- Do v1 and v2 events represent the **same business occurrence** or independent events?
- Do they share a business key, aggregate ID, or correlation ID?
- Does consumer idempotency key off the business occurrence rather than merely the message ID?
- Do routing/subscriptions block a consumer from receiving both formats before deduplication is ready?
- If partial publishing fails and retries, is recovery consistent?

A common pattern uses a transactional outbox inside the owning service, letting publishers/adapters emit contracted events. Transactional outboxes alone do not guarantee exactly-once consumer side effects; consumer idempotency still must be verified.

### 9.3. Schema Registry and Compatibility Rules

Avro, Protobuf, and JSON Schema enforce different compatibility rules. A Schema Registry can reject changes violating `BACKWARD`, `FORWARD`, or `FULL` policies depending on configuration and reader/writer interpretation. Still, schema checks miss semantic breaking changes—such as changing `amount` from dollars to cents or altering business priority order.

## 10. Producer and Consumer Deployment Ordering

Rollout ordering depends on the **compatibility direction** of the new contract. Example when evolving a REST API:

**When the new provider accepts both API v1 and v2:**

~~~text
Initial:  Consumer v1 ----> Provider v1
Step 1:   Consumer v1 ----> Provider v2 (v1 + v2)
Step 2:   Consumer v2 ----> Provider v2 (v1 + v2)
Step 3:   Drop API v1 only once zero v1 consumers remain
~~~

"Provider first" works here because the new provider is built to serve legacy consumers.

**When the new consumer includes fallback for the old provider:**

~~~text
Initial:  Consumer v1 ----> Provider v1
Step 1:   Consumer v2 (fallback) ----> Provider v1
Step 2:   Consumer v2 (fallback) ----> Provider v2
Step 3:   Disable fallback once stable if no longer needed
~~~

Never deduce a universal deployment order from labels like "producer" or "consumer" alone. For events, evaluate both old consumers reading new events and new consumers reading old events. Safe ordering follows directly from the **compatibility matrix** and actual broker characteristics.

## 11. Mixed-Version Matrix as a Release Gate

Example with provider `P` (v1/v2) and consumer `C` (v1/v2):

| | P v1 | P v2 |
|---|---|---|
| C v1 | Currently running: mandatory PASS | Mandatory PASS when deploying P first |
| C v2 | Needs PASS if C may roll out first or P may roll back | Target state: mandatory PASS |

Extend this matrix to cover shared database schemas, feature flags, and event versions. Test records should capture at least: service version or image digest, contract revision, test suite, environment, status, and CI evidence.

Distinguish statuses clearly:

- **PASS:** combination ran all required tests and succeeded.
- **FAIL:** ran and failed.
- **NOT_TESTED:** no verification evidence yet.
- **BLOCKED:** test could not finish due to environment/dependency issues.
- **UNSUPPORTED:** outside support policy, even if it happens to run.

Never infer from a PASS on "latest + latest" that mixed old-and-new combinations are safe.

## 12. Canary, Rolling, and Blue–Green with Coexisting Contracts

### 12.1. Rolling Deployment

During a rolling deployment, a single hostname/service-discovery entry can point to both v1 and v2 Pods. If API v2 requests hit v1 Pods that don't understand v2, requests fail even though some new Pods are up.

Mitigations:

1. Keep new binaries backward-compatible with old requests, and enable consumer v2 only after **every provider Pod able to receive requests** has upgraded.
2. Use an API gateway or service mesh for version/contract-aware routing.
3. Run a separate pool/vhost for API v2 during transition, merging once fully compatible.

Evaluate retries, connection reuse, sticky sessions, background jobs, and calls bypassing gateways. Ingress routing rules alone may not cover internal service-to-service traffic.

### 12.2. Canary

Canarying sends a bounded ratio or cohort of live traffic to the new binary. Monitor by contract version:

- Request volume on API v1/v2 and calling consumer sources.
- HTTP/gRPC error rates, validation errors, auth failures, and serialization errors.
- p95/p99 latency, timeouts, and retries.
- Divergent business outcomes between old and new paths.
- Event deserialization failures, dead-letter counts, and consumer lag.
- Rejected requests/transactions or duplicate side effects.

When canarying a new producer, check whether old consumers handle the new events—do not watch only the producer's Pod metrics.

### 12.3. Blue–Green

Blue–green shifts traffic between two environments, yet Blue and Green often still share databases, brokers, caches, or third parties. Traffic isolation does not automatically solve schema or event compatibility. Plan for data written by Green and how Blue continues running after a rollback.

## 13. Feature Flags During Transition

Feature flags decouple **deploying code** from **activating new behavior**. You can deploy a producer supporting both formats with the new path OFF, then enable it progressively for ready consumers.

~~~text
T0: Deploy Payment v2 with /v1 and /v2, flag new-contract OFF
T1: Confirm Payment v2 is stable on /v1 path
T2: Enable flag for tested Order v2 cohort
T3: Ramp traffic share based on observed metrics
T4: Once legacy consumers finish migrating, schedule /v1 removal
~~~

Practical requirements:

- Every flag needs an owner, purpose, and review/removal date.
- Key flags by a stable consumer/tenant/correlation ID if an entire workflow must stick to one contract.
- Emit telemetry showing which path each request/event took.
- If a flag can flip mid-flight, logic must tolerate in-progress workflows safely.
- Flags neither replace contract tests nor guarantee safe database rollbacks.

Never let compatibility flags accumulate indefinitely release after release. The Contract phase must clean up expired code and configuration.

## 14. Retries, Idempotency, and Failure Scenarios

While two contracts coexist, retries can shift targets from v1 to v2 instances or across adapters. If each adapter derives idempotency keys differently, the system can execute the same business action twice.

For instance, a payment succeeds before timing out on response. The client retries using API v2 after initially calling API v1. Without unified idempotency handling across endpoints, the charge risks doubling.

Requirements:

1. Derive idempotency keys from the same business operation, never the endpoint version.
2. Route both API v1 and v2 into the same use case and idempotency store.
3. Test failures occurring after DB commit but before sending the response.
4. Keep error mapping and retryable/non-retryable semantics compatible with old consumers.
5. Test timeouts, disconnects, duplicate requests, reordering, and cross-version retries.

If a new version expands an error enum, old consumers need safe defaults—e.g., treating unknown errors as controlled failures rather than ignoring them as successes.

## 15. Authentication and Authorization Compatibility

Contract evolution can coincide with auth changes:

- Adding new OAuth scopes or changing audiences.
- Requiring a new `X-Correlation-ID` header or new mTLS certificates.
- Changing token formats, key rotations, or consumed claims.
- Introducing new endpoints with broader permissions.

While both contracts coexist, document policies per version. The v1 path must never accidentally bypass permission checks simply because it is legacy; conversely, v2 must not assume claims old consumers never send while v1 remains supported.

Every versioned path needs equal protection for sensitive data, rate limits, and auditing. Token shapes or scopes may differ, yet differences must be intentionally designed and tested.

## 16. Observing Legacy Contract Usage

You cannot safely retire an old contract without knowing who still calls it. Telemetry should track:

| Metric/Log | Purpose |
|---|---|
| `request_count` by `api_version` | Count v1 vs. v2 traffic |
| Unique consumer/service ID | Identify callers still hitting v1 |
| Response status/error mapping | Spot consumers broken during canary |
| `event_count` by `event_version` | Track v1/v2 event emission |
| Consumer lag / dead-letter counts | Catch consumers unable to parse events |
| `fallback_count` | Measure how often new paths fall back to old ones |
| Data `mismatch_count` | Track backfill and dual-schema convergence |
| Deployment version / image digest | Tie errors to exact artifacts |
| Correlation ID / trace ID | Trace requests across mixed service versions |

Never put high-cardinality fields like `userId` or `orderId` into Prometheus metric labels; keep those in access-controlled logs/traces. Metric labels should remain bounded values like `api_version`, normalized `consumer_name`, or grouped `service_version`.

### 16.1. Criteria for Retiring the Old Contract

Confirm all of the following together:

- Inventory and telemetry show zero supported consumers still relying on v1.
- Announced deprecation/sunset timelines have elapsed per policy.
- Rollback plans no longer require old binaries or schemas.
- Data backfill and consistency verification are complete.
- Backlog/replayed v1 events still have a handler or passed retention windows.
- Tests for the new contract and the endpoint-removal plan are ready.
- Owner sign-off and handling plans for unexpected straggler callers exist.

Never conclude all clients upgraded from a single day of zero traffic; weekly batch jobs, offline clients, or rarely exercised disaster-recovery paths may still depend on it.

## 17. Contract Testing in CI/CD

Test suites must cover the **expected combinations** occurring during rollout, not just new code against new code.

### 17.1. API Testing

- Provider v2 against published consumer v1 contracts.
- Provider v2 against consumer v2 contracts.
- Consumer v2 against provider v1 if rollout ordering or rollback can create that pairing.
- Success, validation error, auth error, timeout, retry, and idempotency paths.
- Responses with added fields, missing optional fields, new enums, and malformed payloads.

Consumer-driven contract tests (e.g., Pact) and OpenAPI diffs catch structural breaks. For semantic or side-effect changes, add integration and workflow tests.

### 17.2. Event Testing

- Consumer v1 reading v2 payloads if transition allows it to see new events.
- Consumer v2 reading historical v1 payloads from backlogs or replays.
- Emitting both event versions without triggering double processing.
- Controlled handling of malformed, duplicate, out-of-order, timed-out, and dead-lettered messages.
- Recording exact schema revisions alongside producer/consumer versions.

### 17.3. Persistence Testing

- Old binary running on Expanded schema.
- New binary reading both unbackfilled and backfilled rows.
- Alternating writes from both writer versions without data loss.
- Binary rollback after new-format rows exist.
- Re-running and resuming interrupted migrations without corrupting data.

Use ephemeral or dedicated test databases; never reset production tables or shared data for testing.

### 17.4. Deployment Testing

A canary/rolling test scenario might follow:

~~~text
1. Stand up Provider v1 + Consumer v1.
2. Verify baseline business flows.
3. Add Provider v2 alongside Provider v1.
4. Verify Consumer v1 across both routing targets.
5. Finish shifting provider to v2.
6. Roll out Consumer v2 in cohorts.
7. Verify success/error/retry paths under contract v2.
8. Test consumer rollback if committed to supporting it.
9. Collect reports, logs, traces, and tear down environment.
~~~

When tests rely on versioned routing, verify traffic actually reached the declared versions. A "Test PASS" against a standalone v2 Pod proves nothing about mixed-Pod safety.

## 18. Rollback During the Coexistence Window

Rollback means returning to a verified working state, not merely redeploying an old image.

| What Changed | Rollback Risk | Mitigation |
|---|---|---|
| Provider added API v2 | New consumers lose endpoint if provider reverts to v1 | Roll back consumers first, or keep route/provider compatible |
| Database holds new-format rows | Old binary cannot read new data | Expand schema and test old readers |
| Event v2 entered broker | Consumer v1 fails on persisted events | Support reading v2, translator, or isolation path |
| Feature flag ON | New data/side effects already written | Define flag-off conditions and in-flight workflow handling |
| New auth scope | Old/new tokens fail validation | Keep transitional policies and overlapping key rotation |
| Dual-write not converged | Two datastores disagree | Precedence rules, reconciliation, and repair plan |

If a destructive migration already ran and old binaries cannot read current data, you may need to **roll forward** with a fix instead of rolling back. Document this decision upfront in the release runbook.

## 19. Safe Deployment Runbook: Payment API v1 → v2 Example

Concrete workflow for the payment contract change. Adapt steps to real infrastructure and compatibility-matrix evidence.

### Phase A — Preparation

1. Identify consumers still calling `/v1/payments` and their owners.
2. Publish API v2 specification covering currency units, validation, error codes, and idempotency.
3. Implement v1/v2 mappers → shared `PaymentCommand`.
4. If storage changes are needed, run Expand migrations first and verify old binaries still work.
5. Write contract tests for v1 and v2 consumers.
6. Add telemetry by endpoint version/consumer without exposing sensitive data.

### Phase B — Provider Deployment

1. Deploy Payment v2 to staging/ephemeral environment with both endpoints active.
2. Run compatibility matrix: Payment v2 + Order v1, and Payment v2 + Order v2.
3. Canary Payment v2 while most live traffic still uses `/v1`.
4. Monitor errors, latency, idempotency, and side effects; halt rollout per runbook if thresholds fail.
5. Complete Payment v2 rollout; confirm zero v1 providers receive API v2 requests.
6. Keep `/v1` stable as long as legacy consumers remain.

### Phase C — Consumer Migration

1. Upgrade Order/consumers in small cohorts.
2. Enable `/v2` calls for verified cohorts.
3. Watch `request_count` for v1 and v2 per consumer, error rates, and fallbacks.
4. Test critical business paths and consumer rollback capability.
5. Update inventory as each consumer finishes migrating.

### Phase D — Ending the Transition

1. Wait out the deprecation period and check infrequent clients.
2. Confirm zero supported consumers still require `/v1`.
3. Finish data backfills/reconciliation and verify event backlogs if applicable.
4. Remove flags, v1 adapters, and compatibility code in a dedicated release.
5. Re-run contract tests and roll out with monitoring focused on v1 removal.
6. Update documentation, SDKs, and support matrices.

Never bundle old-contract removal into the very first release introducing the new path unless proof shows the entire ecosystem already switched.

## 20. Cross-Team Responsibility Allocation

In multi-team organizations, compatibility does not happen automatically through service ownership alone. Establish clear responsibilities:

| Role | Primary Responsibility |
|---|---|
| Provider owner | Publish contracts, provide transition paths, run provider verification |
| Consumer owner | Supply consumer contracts, upgrade clients, confirm dropping old dependencies |
| Platform/SRE | Support routing, rollouts, telemetry, rollbacks, and test environments |
| Data owner | Design migrations, backfills, consistency checks, and retention policies |
| Release owner | Verify compatibility matrix, release gates, and deprecation milestones |

Capture decisions directly alongside technical changes: contract revisions, support windows, migration order, release gates, rollback limits, metrics/alerts, and removal schedules. Never leave plans purely in verbal discussions.

## 21. Common Design Patterns

### 21.1. Boundary Adapters

Retain both request/response versions and translate into a shared domain model. Usually the right starting point for interface changes.

### 21.2. Anti-Corruption Layer

A service/adapter isolating legacy system semantics when communicating with a newer domain. Useful when two models differ semantically beyond simple field renames.

### 21.3. Strangler Migration

Incrementally shift endpoints/flows from an old implementation to a new one behind a gateway or dispatcher. Keep business ownership unambiguous so both implementations never execute the same side-effecting command.

### 21.4. Dual-Read

During schema transitions, read the new field and fall back to the old field when needed. Measure fallback rates and distinguish genuinely empty values from unmigrated rows.

### 21.5. Shadow Traffic

Mirror copies of requests to a new implementation to compare outputs without returning the new response. Use only when side effects are strictly isolated; never double-charge payments, send duplicate emails, or mutate real data twice.

### 21.6. Versioned Topic/Event Translators

When event semantics shift substantially, introduce separate event versions and translate via controlled adapters. Monitor event IDs, replays, retention, and duplicate processing closely.

These patterns can combine, though each compatibility layer adds testing and operational overhead. Always define exit conditions so legacy paths do not live forever.

## 22. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Prevention |
|---|---|---|
| Changing required fields while old consumers remain | Consumer parse/validation failures | Expand contract, keep legacy path |
| Calling v2 when only part of provider Pods run v2 | Requests randomly hit v1 Pods | Finish provider rollout or use version-aware routing |
| Changing field meaning while keeping its name | Silent business corruption | Version semantics, test boundary values |
| Dropping DB columns before old Pods shut down | Old binaries crash at runtime | Expand–Migrate–Contract |
| New consumers failing on historical events | Replay/backlog failures | Test new readers against historical payloads |
| Dual-publishing events without deduplication | Duplicate side effects | Business-level idempotency, clear routing |
| Dual-writing two stores without reconciliation | Divergent data | Outbox/CDC, mismatch metrics, repair plan |
| Testing only latest–latest | Mixed-version outages missed | Test active/candidate matrix |
| Conflating API version with service version | Broken routing and reporting | Track both contract revision and image digest |
| Enabling flags without telemetry | Blind to who uses the new path | Record version, consumer ID, and rollout cohort |
| Sunsetting by guesswork | Batch jobs/old mobile clients break | Inventory + telemetry + support policy |
| Rolling back by image tag alone | Old binary fails on new data/events | Test real rollbacks, prepare roll-forward plans |

## 23. Practice Exercise

**Scenario:** Inventory Service v1 returns `stockCount` in `GET /inventory/{sku}`. The team wants to split this into `availableQuantity` and `reservedQuantity` in v2. Order v1, Order v2, and a batch reporting system remain active.

Tasks:

1. Write v1 and v2 contracts; clarify whether `stockCount` in v1 equals `availableQuantity` in v2 or follows a different formula.
2. Build a consumer inventory and the compatibility matrix of Order/Inventory pairs requiring support.
3. Design an adapter returning v1 responses from a consistent internal inventory model with explicit calculation rules.
4. Assess impacts on the `StockChanged` event and database schema, if any.
5. Sequence Expand → Inventory v2 rollout → Order/reporting upgrades → Contract.
6. Write tests covering v1/v2 responses, reservations, timeouts, rollbacks, and historical data.
7. Choose metrics for v1 traffic volume, parse errors, fallback counts, and reconciliation mismatches.
8. Define concrete exit criteria to remove v1 and how remaining batch callers will be handled.

**Reasoning Question:** Why can renaming `stockCount` still break callers even though Inventory keeps returning an integer? Because field names and semantics relied upon by consumers are part of the contract; renaming breaks old parsers/mappers with missing-field errors, while altering calculation rules corrupts business logic even if parsing succeeds.

## 24. Release Checklist When Two Contracts Coexist

- [ ] Defined old and new API/event/storage contracts, including data semantics.
- [ ] Inventoried active consumers and their support windows.
- [ ] Built compatibility matrix covering all version pairs across rollout and rollback.
- [ ] New provider serves old consumers cleanly during transition.
- [ ] New consumer handles old providers/events gracefully when needed.
- [ ] Shared database Expand schemas work for both old and new binaries.
- [ ] Migrations, backfills, dual-reads/dual-writes, and reconciliation have clear exit criteria.
- [ ] Old/new events and replays tested; duplicate side effects prevented.
- [ ] Gateways/meshes/service discovery route requests to compatible versions.
- [ ] Feature flags have owners, telemetry, and safe disable paths.
- [ ] Auth, retries, timeouts, idempotency, and error mapping verified for both contracts.
- [ ] CI tests mandatory combinations and records image digests and contract revisions.
- [ ] Canaries track both technical errors and business outcomes.
- [ ] Rollback rehearsed, or limits and roll-forward plans documented.
- [ ] Deprecation schedule, zero-v1-consumer verification, and legacy removal plan exist.
- [ ] Documentation, SDKs, and release notes cover the two-contract overlap window.

## 25. Conclusion

Deploying while old and new contracts coexist requires coordination across API design, data, messaging, testing, and operations. Safe releases establish an **intentional compatibility window**: expand capabilities first, migrate consumers incrementally with evidence, observe mixed-version pairings, and only then retire the legacy path.

In Microservices, release independence comes from **contracts managed over time**, not merely splitting code into separate services. Keeping adapters thin, business models unified, verification evidence-based, and sunset plans explicit lets teams deploy continuously while preserving stability for every active version.
