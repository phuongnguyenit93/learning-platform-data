# Coordinating Cross-Team Contract Changes in Microservices

## Learning Objectives

After this lesson, learners will understand integration contracts across microservice-owning teams; distinguish backward-compatible changes from behavior-breaking changes; divide responsibilities among producers, consumers, platform, SRE, and product owners; plan changes across expand–migrate–contract phases; use OpenAPI, AsyncAPI, Protobuf, and contract testing to catch bugs; and execute deprecations, adoption tracking, legacy-version handling, replays, and rollbacks through an evidence-based process.

In microservices, each team can deploy independently, yet that does not mean teams develop in isolation. APIs, events, published data, and behavioral commitments are the seams across organizational boundaries. **Good contract change management is the prerequisite for deploying independently while preserving cross-service business workflows.**

## 1. What Is an Inter-Team Contract?

Suppose an ordering platform has the architecture:

~~~text
Client / Mobile
      |
      v
  API Gateway
      |
      v
Order Service (Team Order)
      |
      +---- HTTP/gRPC ----> Payment Service (Team Payment)
      |
      +---- Events ------> Inventory Service (Team Inventory)
      |
      +---- Events ------> Notification (Team Communication)
      |
      +---- CDC/Events --> Data Platform (Team Analytics)
~~~

Team Order plans to rename the `deliveryNote` field in the Order API to `shippingInstruction`. Team Mobile cannot upgrade immediately, Team Support has a legacy dashboard, Team Billing enforces a strict schema, and Team Data still runs jobs replaying historical events. Changing one small field in Team Order's repository can break multiple teams if the old contract is dropped immediately.

A contract encompasses both **structure and behavior**, for example:
- HTTP endpoints, methods, paths, status codes, headers, and request/response bodies.
- gRPC services/methods, Protobuf messages, and field numbers.
- Event types, topics/channels, partition keys, schemas, metadata, and emission timing.
- Business meaning of fields, currency units, time zones, state ordering, and invariants.
- Security scopes, tenant permissions, mTLS, rate limits, and expected latency.
- Delivery mechanisms, retries, idempotency, ordering, replay, and retention.
- Policies for versioning, deprecation, support windows, and incident handling.

A contract containing only a JSON Schema is insufficient if two teams interpret `totalAmount` semantics or the `CONFIRMED` status differently.

## 2. Producers, Consumers, and Ownership Responsibilities

A **producer/provider** is the service publishing a contract, emitting events, or exposing an API. A **consumer/client** is a service, app, or pipeline depending on that contract. One microservice can act as a producer to one team and a consumer to another.

| Role | Core responsibilities |
| --- | --- |
| Producer owner | Maintains specs, changelogs, compatibility, test environments, and deprecation plans |
| Consumer owner | Declares what it consumes, maintains contract tests, migrates versions on schedule |
| Domain/Product owner | Confirms data semantics, risk level, and business priorities |
| Platform/API enablement | Supplies registries, linters, contract brokers, observability, and conventions |
| SRE/Operations | Evaluates rollouts, SLOs, runtime errors, rollbacks, and runbooks |
| Security/Privacy | Reviews auth, scopes, data classification, and retention obligations |
| Architecture lead (when needed) | Helps resolve changes spanning multiple domains or creating conflicts |

Producers hold authority over the structures they expose within their ownership scope, yet cannot assume every consumer is ready. Consumers cannot demand producers keep legacy code forever simply because they lack an upgrade plan. Both sides need a **working agreement** with clear decision authority, deadlines, and evidence.

### Unmanaged Dependency Paths

If Team Payment queries Team Order's internal DB tables directly, the DB schema becomes an implicit contract. When Order alters a column, Payment breaks even though the public API did not change. Inventory all direct database queries, scheduled exports, and shared read models, then migrate them incrementally onto APIs, events, or formally contracted data products.

## 3. Which Changes Can Break a Contract?

| Change | Risk |
| --- | --- |
| Add optional response field | Usually compatible if clients ignore unknown fields; strict decoders may fail |
| Remove or rename response field | Old consumers may fail parsing or lose required data |
| Add required request field | Old clients omit it and receive 400/422 |
| Change optional to required | Legacy data and old clients may lack values |
| Change string to object, integer to string | Usually type-incompatible |
| Add enum value | Exhaustive switches break on unknown values |
| Change field meaning while keeping type | Causes business bugs even if schema checks pass |
| Change status/error codes | Clients misclassify retries, fallbacks, or alerts |
| Change scopes/permissions | Consumers receive 401/403 |
| Lower quota or relax latency SLO | Clients hit timeouts/429 or must tune concurrency |
| Rename event name/topic | Old subscribers stop receiving messages |
| Change partition key/ordering | Consumers may process events out of order |
| Shift event emission timing | Same event name carries a different business meaning |
| Remove old version | Unupgraded clients break |

Compatibility depends on format, serializer, validator settings, and consumer code. There is no universal rule that “adding a field is always safe” in every environment.

### Semantic Breaking Changes

An event still carries a numeric `total` field, yet previously `total` meant **minor currency units** and the new version switches to major currency units. The schema stays identical while Team Billing miscalculates money dramatically. Hence, contract reviews must explicitly capture **units, precision, rounding, currency, time zones, source of truth, effective timing, invariants, and error behavior**.

## 4. Compatibility Across Time Dimensions

Examine four scenarios:

1. Old consumer reads responses/events from new producer.
2. New consumer reads responses/events from old producer.
3. New consumer processes historical data/events written by old producer.
4. Producer rolls back after new consumer has already deployed.

Example with one field:
- P1 returns only `oldField`.
- P2 returns both `oldField` and `newField`.
- P3 returns only `newField`.
- C1 reads only `oldField`.
- C2 prefers `newField` with a valid fallback to `oldField`.
- C3 requires `newField`.

| Combination | Compatible? |
| --- | --- |
| P1 + C1 | Yes |
| P2 + C1 | Yes if `oldField` preserves semantics |
| P1 + C2 | Yes if fallback works properly |
| P2 + C2 | Yes |
| P1 + C3 | No |
| P2 + C3 | Yes |
| P3 + C1 | No |
| P3 + C2 | Yes if C2 handles `newField` |
| P3 + C3 | Yes |

The safe rollout order is typically: **producer bridge P2 → dual-read consumer C2 → new-only consumer C3 → contracted producer P3**. If mobile clients or slow-moving partners exist, P2 support may last longer than expected.

## 5. Maintaining a Contract and Consumer Catalog

You cannot safely delete a contract when you do not know who uses it. A minimal contract catalog should track:

~~~text
contract_id: order-api.order-detail
owner_team: Team Order
protocol: HTTPS/JSON
spec_location: repo/contract/openapi.yaml
active_versions: v1, v2
lifecycle_state: v1=DEPRECATED, v2=ACTIVE
known_consumers:
  - Web checkout
  - Mobile app
  - Customer Support dashboard
  - Billing integration
criticality: checkout path
support_channel: Team Order
last_reviewed_at: ...
migration_tracking: ...
~~~

For events, add topic, schema registry subject, retention, replay, partition semantics, and consumer groups. Broker consumer groups alone are not a complete list: batch jobs, event exports, mobile clients, partners, fraud vendors, or legacy workflows may also consume them.

Combine three sources to discover dependencies:
- **Ownership declarations** by teams in the service catalog.
- **Production telemetry** by API version, token/client identity, or consumer group.
- **Interviews/cross-checks** with product, data, support, and partner teams.

When a new consumer integrates, require registering an owner, contact, environment, and contract tests to avoid unknown hidden consumers.

## 6. Contract Changes Must Start with a Clear Proposal

A change proposal should answer:
- Which business problem needs solving?
- Which contract IDs and versions are affected?
- How do old/new schemas, examples, and semantics differ?
- Is the change additive, breaking, security-sensitive, or operational?
- Which consumers are supported and impacted?
- Can adapters, field aliases, feature flags, or a new version be used?
- What is the cross-team release order?
- Who writes producer/consumer contract tests?
- When does the old version sunset and based on what evidence?
- What is the rollback/forward-fix plan?
- What are the risks for historical data, replay, and third parties?

A short RFC for major changes beats repeated undocumented meetings. For truly optional additive fields passing all tests, a streamlined flow works. **Governance should scale with risk**, not burden every PR with heavy approvals.

## 7. Contract Change Lifecycle: Expand → Migrate → Contract

~~~text
Change proposal
      |
      v
Discover consumers / risk assessment
      |
      v
Expand producer contract
(old + new supported)
      |
      v
Migrate consumers independently
(dual-read / adapter / version switch)
      |
      v
Observe adoption, tests and production metrics
      |
      v
Check deprecation / sunset criteria
      |
      v
Contract old field or old endpoint
      |
      v
Changelog / catalog update / close change record
~~~

**Expand:** add the new form without breaking the old one—e.g., new fields, v2 endpoints, new schemas, idempotency-protected dual-publishing, or servers accepting both request formats.

**Migrate:** consumer teams switch at their own release cadence. During this phase, maintain a compatibility matrix, dual-read/feature flags, and telemetry.

**Contract:** remove the old path once all valid consumers have migrated or policy sunset conditions are met. Account for replay and DLQs, not just live traffic.

Each phase requires gates, rollback paths, and an accountable owner. Making a breaking change in a single deploy is only viable when you genuinely control all producers, consumers, and lifecycles—never assume that in microservices.

## 8. OpenAPI for REST/HTTP Contracts

OpenAPI lets teams describe endpoints, requests/responses, schemas, and partial behavior in a machine-readable spec.

Abbreviated example:

~~~yaml
openapi: 3.0.3
info:
  title: Order API
  version: 2.1.0
paths:
  /orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order details
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderView'
        '404':
          description: Order not found
components:
  schemas:
    OrderView:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [CREATED, CONFIRMED, CANCELED]
        shippingInstruction:
          type: string
          nullable: true
~~~

This is an illustrative contract omitting full auth, error responses, pagination, rate limits, and domain rules. OpenAPI can be linted, used to generate docs/code, or diffed in CI.

**Automated diffs** typically catch deleted endpoints, type changes, required/nullable shifts, or security scheme alterations. They usually miss semantic shifts in a field or events emitted earlier than before; domain owners and consumer tests must verify those.

Do not confuse deployed app versions with API versions: an API v1 can live across hundreds of releases while preserving the v1 contract.

## 9. Example: Renaming a Field in a REST API

Team Order wants to replace `deliveryNote` with `shippingInstruction`. Old response:

~~~json
{
  "id": "ord-42",
  "status": "CONFIRMED",
  "deliveryNote": "Leave at reception"
}
~~~

Changing directly can break mobile/legacy clients looking for the old field. The expand phase should return both:

~~~json
{
  "id": "ord-42",
  "status": "CONFIRMED",
  "deliveryNote": "Leave at reception",
  "shippingInstruction": "Leave at reception"
}
~~~

Both fields must come from the same authoritative data and carry identical semantics during the bridge phase. If definitions differ, simply adding an alias does not work.

Java/Spring Boot DTO example:

~~~java
public record OrderView(
    String id,
    String status,
    String deliveryNote,
    String shippingInstruction
) {
    public static OrderView from(Order order) {
        String instruction = order.getShippingInstruction();
        return new OrderView(
            order.getId(),
            order.getStatus().name(),
            instruction,
            instruction
        );
    }
}
~~~

The snippet above illustrates mapping only; production layers, validation, and authorization require separate implementation.

### The Hard Part: Knowing When Clients Stopped Reading the Old Field

When the backend returns both `oldField` and `newField` in one response, backend logs typically **cannot tell** which property clients read. Supplemental evidence is needed:
- Consumer teams confirm deployment of updated code.
- Consumer-driven contract tests no longer require `oldField`.
- Client/app version telemetry where available.
- API version or feature capability stats when the contract supports them.
- Inventories of offline partners and clients handled per support policy.

Never conclude “nobody uses the old field anymore” solely because the server logs do not mention `oldField`.

## 10. How Do Event Contracts Differ from HTTP Contracts?

Events are stored and delivered asynchronously; producers may change schemas while older messages still reside in brokers, dead-letter queues, replay logs, or data warehouses.

An event contract should specify:
- Event name/type, schema version, and payload structure.
- Business meaning and emission timing, e.g., post-transaction commit.
- Event ID, entity/business key, correlation ID, and causation ID.
- Partition key and per-key ordering guarantees.
- Delivery semantics, duplicate handling, and idempotency.
- Retention, replay, DLQ, retries, and schema history.
- PII classification and payload minimization rules.

If `OrderConfirmed` previously meant payment succeeded and later merely means order accepted, that is a **breaking semantic change** even though name and schema stay identical.

### Example: Adding Currency to `OrderConfirmed`

Old event:

~~~json
{
  "eventType": "OrderConfirmed",
  "eventVersion": 1,
  "eventId": "evt-123",
  "orderId": "ord-42",
  "totalAmountMinor": 125000
}
~~~

New event:

~~~json
{
  "eventType": "OrderConfirmed",
  "eventVersion": 2,
  "eventId": "evt-124",
  "orderId": "ord-43",
  "totalAmountMinor": 125000,
  "currencyCode": "VND"
}
~~~

The updated Team Billing consumer must handle v1 events lacking `currencyCode`. If history truly used only one currency, a domain-owner-verified mapping can apply. If currency cannot be determined safely, **never guess a default currency**; backfill, reconcile against authoritative sources, or route messages to controlled manual/exception handling.

Old consumers with strict JSON decoders may fail even on adding `currencyCode`. Schema registries and tests must verify this scenario.

## 11. AsyncAPI, Schema Registries, and Compatibility Modes

AsyncAPI describes channels/topics, operations, messages, headers, and security. Avro/JSON Schema/Protobuf are formats used to serialize or validate messages; registries manage schema versions and compatibility checks.

Modes like `BACKWARD`, `FORWARD`, `FULL`, or `TRANSITIVE` carry **specific meanings tied to the registry/schema format**. They do not guarantee every consumer runtime is automatically safe.

Verify:
1. Can new consumers read messages written under old schemas?
2. Can old consumers read new messages?
3. Is compatibility checked against the immediate prior version or all historical versions?
4. Do new fields have valid defaults/nullability?
5. How does the schema handle enums, unions, optionals, and type promotions?
6. Have consumers changed semantics or unknown-field handling?

Schema compatibility is necessary in many streams, yet **insufficient** for business compatibility. A consumer may parse `amount` cleanly while misinterpreting units or time zones.

## 12. Protobuf/gRPC: Never Reuse Field Numbers

In Protobuf, field numbers in the wire format are critical:

~~~proto
syntax = "proto3";
package order.v1;

message OrderSummary {
  string order_id = 1;
  string status = 2;
  string delivery_note = 3;
}
~~~

When replacing a field, assign a new tag, and if the old field is removed within the same message lineage, reserve its tag and name per Protobuf rules:

~~~proto
syntax = "proto3";
package order.v2;

message OrderSummary {
  string order_id = 1;
  string status = 2;
  reserved 3;
  reserved "delivery_note";
  string shipping_instruction = 4;
}
~~~

This example illustrates avoiding tag reuse; it does not automatically make v1 clients compatible with v2 packages/services. Verify RPC routes, codegen, presence/default behavior, enum handling, and live clients.

Reassigning an old field number to a new meaning can let old clients decode the wire type cleanly yet misinterpret data—a subtle bug parse errors will not catch.

## 13. Consumer-Driven Contract Testing

In **consumer-driven contract testing**, consumers define the exact interactions they rely on; providers run verification proving a candidate release meets those expectations.

~~~text
Consumer team:
  define interaction tests
       |
       v
  publish contract
       |
       v
Contract broker / registry
       |
       v
Provider team:
  verify implementation against supported contracts
       |
       v
  release gate + deployment result
~~~

For instance, Team Notification only needs `orderId` and `status`. Notification's contract test should check just those two fields and required semantics, rather than snapshotting price, tax, and address fields it never reads. Overly tight full-response snapshots stop producers from adding harmless fields.

Tools like Pact help share contracts by consumer version and provider verification, provided you track **deployed and supported consumer versions**, not merely the latest main branch.

### What Can Contract Tests Do?

- Detect when a producer deletes or alters a field a consumer uses.
- Verify request paths, bodies, headers, statuses, and sample payloads.
- Tell producers which client versions a change would break.
- Reduce reliance on large, slow, flaky E2E suites just to check integration structure.

### What Cannot Contract Tests Do Alone?

- Prove an entire multi-step business workflow works end-to-end.
- Measure performance, quotas, and security under every condition.
- Guarantee event ordering, exactly-once side effects, or replay.
- Discover unregistered consumers.
- Replace integration tests against real databases/brokers.
- Replace domain invariants or semantic reviews.

Best practice combines **schema linting + compatibility diffs + consumer/provider contract tests + integration tests + selective E2E**.

## 14. Enforcing Compatibility Through CI/CD

| Gate | Purpose | Accountable owner |
| --- | --- | --- |
| Spec lint | OpenAPI/AsyncAPI/schemas valid and follow conventions | Producer, platform |
| Breaking-change diff | Catch risky structural changes | Producer |
| Consumer contract verification | Supported consumer versions remain unbroken | Producer |
| Consumer unit/component tests | Clients handle old/new responses/events properly | Consumer |
| Registry compatibility check | Format evolution obeys policy | Event owner |
| Integration tests | Serialization, broker, auth, DB, and retries | Relevant teams |
| Rollout matrix | Old/new versions coexist safely | Producer, consumer, SRE |
| Canary monitoring | Runtime errors, 4xx/5xx, DLQs, lag, business mismatches | Deploying team |
| Sunset gate | Criteria met to retire old contract | Producer and consumers |

A pipeline reporting “OpenAPI valid” does not prove contract compatibility. Gates must evaluate **versions actually deployed in target environments**, especially when production still has legacy mobile clients, partners, or lagging regions.

Contract tests do not need a shared staging environment. Most provider/consumer checks run standalone, reserving E2E for critical multi-service flows.

## 15. A Safe Multi-Team Release Schedule

Suppose Producer P1 knows only `oldField`, P2 supports old+new, P3 drops old; Consumer C1 reads only old, C2 dual-reads, C3 is new-only.

Roadmap:
1. Producer team releases **P2** after verifying P1 consumers still work.
2. Wait until P2 rolls out fully across regions/clusters serving impacted consumers.
3. Consumer teams release **C2** reading old and new with matching semantics.
4. Monitor canaries, errors, metrics, and fallback usage.
5. Shift gradually to **C3** once P2 is ubiquitous and data is sufficiently fresh.
6. Track straggling consumers, partners, or older mobile builds.
7. Run deprecation review and release **P3** only when all gates pass.

During rolling deployments, old pods may linger, long-running jobs may execute, or new consumers may process messages emitted by old producers. **Never treat a green deploy button as proof every running process switched versions.**

## 16. Purposeful Versioning

Common versioning mechanisms:
- HTTP URI: `/api/v1/orders`, `/api/v2/orders`.
- Headers / media types: client declares version/capability in requests.
- gRPC package/service: `order.v1`, `order.v2`.
- Event type/channel: `OrderConfirmedV1`, `OrderConfirmedV2`.
- Event envelope or schema registry versions.
- Versioned data products or warehouse schemas.

Not every change warrants a major version bump. Truly optional fields can evolve within the same version; breaking schemas or semantics may call for a new endpoint/event.

**Versioning does not replace deprecation.** Launching `/v2` does not automatically stop `/v1` mobile apps from calling. You still need support windows, migration guides, owners, and sunset conditions for `/v1`.

### Dual-Publishing Events Carries Distinct Risks

If a producer emits both `OrderConfirmedV1` and `OrderConfirmedV2` for one business action, a consumer subscribed to both could record two transactions. Maintain stable business IDs, idempotency keys, and processing rules so two representations of one fact never trigger two independent actions. Protect side effects at write boundaries for payments and inventory.

## 17. Historical Data, Replay, and Dead-Letter Queues

HTTP mostly handles live requests; events can sit in brokers or DLQs and replay days or months later.

For example, Team Data wants to rebuild a read model from 180 days of events. If the new consumer only understands v2 events, legacy v1 events can crash or corrupt state. Ensure:
- Keep legacy parsers/adapters for the required retention window.
- Apply schema evolution with meaningful, valid defaults.
- Backfill/reconcile historical records if fields are missing.
- Test replay against a representative sample of historical data.
- Account for retention, backups, DLQs, and offset resets.
- Prevent duplicate side effects during replay.
- Monitor lag, errors, dead letters, and audits.

Never sunset event format v1 simply because live producers stopped emitting v1. If consumers or data pipelines can still read historical events under committed policies, legacy support is not over yet.

### Event Ordering and Semantic Versions

Changing a partition key can alter ordering per business key. Adding a new `eventType` without aligning ordering can cause consumers to apply updates out of sequence. Contracts must specify versions, producer timestamps, event IDs, entity generations, partition keys, and idempotency; whenever ordered consistency matters, assess out-of-order handling.

## 18. Feature Flags and Capability Negotiation

Feature flags help roll out behavior to subsets of consumers/tenants and roll back functionally. Capability negotiation lets clients advertise supported formats or features so servers respond accordingly.

These techniques help with multi-version clients, at a cost:
- Maintaining multiple code branches concurrently.
- Larger testing matrices.
- Tracking which flags map to which server/client versions.
- Telemetry sufficient to see who still hits legacy paths.
- Keeping legacy contracts working along rollback paths.

Never turn on a new-only flag in consumers while some producer instances only emit `oldField`. Flags do not fix parse errors or missing fields by themselves.

## 19. Deprecation, Migration Notices, and Sunsets

A contract deprecation notice must give consumers enough detail to act:

~~~text
Subject: Deprecating Order API deliveryNote

Producer: Team Order
Affected contract: GET /orders/{id}, deliveryNote
Replacement: shippingInstruction (same meaning)
Bridge release: P2 returns both fields
Consumer action: read new field; fallback old if required
Target migration date: YYYY-MM-DD
Sunset review date: YYYY-MM-DD
Evidence: deployed consumer version + contract verification
Owner/contact: Team Order
Rollback: keep P2 during migration window
~~~

Dates in the template are placeholders, not real project commitments.

**Deprecation** announces a contract is no longer preferred and scheduled for removal. **Sunset** marks the end of support once conditions and obligations are satisfied. Avoid rigid cut-off dates that ignore valid clients unable to migrate yet.

Maintain a tracking table:
- Consumer owner and contact.
- Impact severity and active version.
- Target version and migration ETA.
- Contract tests, deployed environments, and usage evidence.
- Blockers, exceptions, and support plans.
- Sign-off status prior to sunset.

An unacknowledged email **is not evidence** that an old contract is safe to delete.

## 20. Different Release Cadences: Backend, Mobile, Partners, Data

Teams do not all release at the same speed:
- Internal backends may deploy multiple times daily.
- Mobile apps go through app stores with long-lived user versions.
- B2B partners follow monthly/quarterly maintenance windows.
- Data pipelines run batches with replay schedules.
- Workers hold long-lived messages in queues.
- Multi-region rollouts proceed in waves, leaving some regions on older versions.

Negotiate compatibility windows around real constraints. Public/mobile APIs may justify retaining multiple versions longer. Tightly controlled internal services may need only short bridges paired with contract tests.

Never apply a single blanket deprecation deadline across every consumer class. Each group has distinct release constraints, priorities, and support obligations; producers should coordinate by risk profile.

## 21. Security and SLOs Are Contracts Too

Changing an API from OAuth scope `order.read` to `order.read.v2` can trigger 403s for existing clients. Altering token audiences or mTLS settings can break integrations even when JSON stays unchanged.

Notable changes to evaluate:
- Credential rotation and safe overlap windows.
- Tenant/role authorization and new access conditions.
- Error codes and retry behaviors.
- Rate limits/quotas and concurrency.
- Timeouts, p95 latency, and dependency stability.
- Data classification, personal data, and retention.

If a service slows from 100 ms to 1 second, consumers timing out at 500 ms will fail en masse even with identical contract schemas. When operational contracts shift, coordinate timeout budgets, retries, backpressure, rate limiting, and rollbacks.

Never prolong skipping auth to preserve “compatibility” outside security policy. Urgent security changes need dedicated notification and mitigation paths with authorized decision-makers.

## 22. RACI and Decision-Making Mechanisms

A simple matrix:

| Task | Producer | Consumer | Platform | SRE/Security |
| --- | --- | --- | --- | --- |
| Propose new contract | R/A | C | C | C if risky |
| Document schema/semantics | R/A | C | C | I |
| Inventory consumers | R | R | C | I |
| Write consumer contracts | C | R/A | C | I |
| Provider verification | R/A | C | C | I |
| Consumer migration | I | R/A per team | C | I |
| Canary/rollout | R | R on consumer | C | C |
| Sunset decision | A | C | C | C |
| Incident response | R | R | C | R when involved |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Illustrative matrix; organizations should adjust by ownership and system criticality.

**Every change needs one clear final owner**, yet that owner cannot ignore consumer objections when evidence shows active dependencies or business risks.

## 23. How to Resolve Cross-Team Disagreements

For instance, Team Order wants to drop v1 to cut maintenance, Team Data needs a one-year replay, and Team Mobile cannot force every user to upgrade immediately.

Replace subjective opinions with measurable constraints:
- Which consumers still use v1? How many requests/messages?
- What is the business value vs. maintenance cost of keeping v1?
- Can dedicated adapters, projections, or replay pipelines isolate it?
- Are there security/compliance mandates forcing v1 removal?
- Which path carries the lowest combined risk and cost?
- Who approves exceptions and when is it revisited?

Record decisions in an ADR/RFC: problem, options, rationale, consequences, owner, deadline, and review triggers. Silence is not consent; never turn one team's backlog cleanup into another team's silent outage.

## 24. Short Illustrative ADR

~~~text
Title: Rename Order API deliveryNote to shippingInstruction

Context:
  deliveryNote causes confusion around business scope.
  Mobile and Support still depend on the legacy field.

Decision:
  Producer adds shippingInstruction while keeping deliveryNote as an alias.
  Preserve semantics unchanged during the transition phase.
  Consumers migrate following expand-migrate-contract.

Alternatives:
  Rename directly (rejected as breaking).
  Create /v2 (considered if semantics change).
  Keep old name forever (ongoing maintenance cost and poor clarity).

Consequences:
  Temporarily maintain both fields and tests.
  Producer must monitor version adoption.
  Sunset requires consumer evidence.
~~~

An ADR does not replace changelogs or contract tests. It aligns teams across multiple release cycles and future handovers.

## 25. Monitoring When Releasing Changes

Signals to watch:
- Request volume by API/contract version.
- 4xx/5xx, 401/403, timeouts, and rate limits by consumer class.
- Deserialization errors, schema mismatches, DLQs, and consumer lag.
- Retry storms and duplicate side effects.
- Counts of old vs. new running client versions.
- Fallback/compatibility adapter usage rates.
- Business reconciliation mismatches (amounts, states, quantities).
- Provider/consumer contract verification failures.
- End-to-end business workflow SLOs/latency.

Never use user IDs, emails, or tokens as metric labels; high-cardinality or sensitive attributes belong in access-controlled logs/traces with proper retention.

### Pre-Contracting Conditions

A producer should only remove the legacy path when:
1. All in-scope consumers have migrated or hold approved exceptions.
2. All tests/verifications for supported versions pass.
3. Historical replay, DLQs, and data backfills have been accounted for.
4. Deprecation windows and notices have been honored.
5. Metrics prove the legacy path is unused within supported scope, or valid compensating verification explains why direct metrics cannot exist.
6. Rollback/forward-fix plans are ready.
7. SRE/security and business owners were consulted proportional to risk.

Never mark a contract safe solely because consumer code merged or a ticket board shows Done.

## 26. Cross-Version Rollbacks

Suppose producer P2 supports `oldField + newField`, and consumer C3 is already new-only. Producer wants to roll P2 back to P1 (old-only) due to an unrelated bug—causing C3 to fail.

Strategies:
- Consumer C2 retains dual-read to tolerate P1/P2 across the rollback window.
- Maintain a rollback producer build compatible with C3.
- Use feature flags to turn off new behavior while preserving the new field.
- Choose forward-fix on P2 when rollback breaks contracts.
- Permit C3 release only after P2 stabilizes and rollback paths are verified.

For events, rolling back producer code does not erase v2 events already in the broker. Consumers may still encounter v2 during replay. Evaluate rollbacks across **producer + consumer + persisted data**, not merely redeploying an old container image.

## 27. Combining Contract Evolution with Data Migrations

A contract change may require changing the producer's database schema. Coordinate both processes while keeping their gates distinct:

~~~text
Internal DB evolution:
  Add new column/table
       |
  Backfill / dual-write
       |
  Read new internal model
       |
  Drop old column only when safe

External contract evolution:
  Add new response/event field
       |
  Consumers migrate
       |
  Deprecate old representation
       |
  Remove old field/version when safe
~~~

Never drop internal columns while old producer instances still reference them. Never delete old contracts before consumers migrate. If historical backfill is needed, never purge source/replay data before jobs complete and reconcile.

## 28. Illustrative Timeline

~~~text
Week 0:
  Change proposal, consumer inventory, contract matrix, owners

Week 1:
  Producer bridge P2 deploys and verifies old consumers

Weeks 2-3:
  Web, Support, internal service consumers migrate
  Contract tests / canary / telemetry

Weeks 3-5:
  Mobile/partner/data jobs migrate on their own cadences
  Track blockers and fallbacks

Week 6:
  Review sunset gate; do not auto-delete if unmet

After sunset:
  Producer contracts to P3, monitors, and updates catalog
~~~

Schedules are examples, not default SLAs/deadlines. Clients outside your release control may require longer support. Contract decisions depend on **gate evidence**, not elapsed calendar days.

## 29. Producer Checklist Template

- [ ] Contract has an owner, version, spec, and contact.
- [ ] Both schema and semantics are documented, including success and error examples.
- [ ] Consumer inventory exists, covering mobile, partners, data platform, and workers.
- [ ] Breaking risks classified and additive options evaluated.
- [ ] RFC/ADR or PR states migration plan and release order.
- [ ] Producer bridge preserves legacy contract across the support window.
- [ ] CI runs spec linting, schema diffs, and provider verification.
- [ ] Active consumer contracts are verified.
- [ ] Staging/canary monitors errors, auth, latency, and data mismatches.
- [ ] Replay/DLQ, retention, event versions, and ordering are addressed.
- [ ] Deprecation notice and migration guide published.
- [ ] Clear method to verify consumer adoption without guessing.
- [ ] Rollback/forward-fix path compatible with upgraded consumers.
- [ ] Legacy fields/versions removed only after sunset gate passes.
- [ ] Catalog/changelog/runbooks updated.

## 30. Consumer Checklist Template

- [ ] Consumer owner/contact and consumed contracts registered.
- [ ] Contract tests lock only necessary semantics and fields.
- [ ] Client handles unknown fields, enums, and missing data safely.
- [ ] Distinguishes retryable vs. non-retryable errors.
- [ ] Handles reading old/new messages and historical replay.
- [ ] Upgrades per release plan and confirms production deployed version.
- [ ] Monitors 4xx/5xx, serialization errors, lag, and fallbacks.
- [ ] Reconciles data when business keys or semantics change.
- [ ] Async side effects are idempotent.
- [ ] Accountable owner designated if deprecation deadlines cannot be met.
- [ ] Never declares migration done solely because a PR merged.

## 31. Cross-Team Test Scenario

A system includes Teams Order, Billing, Notification, Data, and Mobile. Team Order wants to:
- Rename `deliveryNote` to `shippingInstruction` in the Order API.
- Add `currencyCode` to the `OrderConfirmed` event.
- Later require `currencyCode` unconditionally.
- Data Platform needs 180-day event replay.
- Mobile has many older app versions in production.
- Billing uses strict JSON deserialization.
- Services perform independent rolling deployments.

Design and explain:
1. Producer/consumer list and risk level of each integration.
2. Old/new contracts and semantics that must not change.
3. Compatibility matrix for P1/P2/P3 and C1/C2/C3.
4. Expand–migrate–contract roadmap for both REST and events.
5. Needed consumer/provider tests, schema registry checks, and integration tests.
6. How to handle legacy events missing `currencyCode` without guessing wrong.
7. Release order for producer and each consumer.
8. Support policy for legacy mobile apps and partners.
9. Monitoring proving migration actually took place.
10. Deprecation/sunset conditions and rollback plan.
11. Handling DLQs and 180-day historical replay data.
12. Resolution process if Team Data misses the migration deadline.

A solid answer proves intermediate states run accurately, avoids forcing teams to deploy in the same second, and never treats an email announcement as proof every consumer is ready.

## Conclusion

Coordinating contract changes across teams is a problem of managing **technical boundaries and organizational accountability** in microservices. Producers own publishing and evolving contracts; consumers specify what they rely on and verify via tests; breaking changes need multi-version compatibility plans, migrations, deprecations, and sunset gates.

Effective coordination does not mean maintaining heavy approval bureaucracy; it means clear ownership, machine-readable specs, an accurate consumer catalog, CI contract tests, observable rollouts, and evidence-backed decisions. Done well, teams deploy independently without turning every API or event update into a system-wide outage.
