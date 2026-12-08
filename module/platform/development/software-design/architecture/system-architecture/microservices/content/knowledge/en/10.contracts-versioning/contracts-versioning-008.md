# Deploying When Multiple Sender and Receiver Versions Coexist

> **Core Principle:** In a microservices system, at deployment time you cannot assume all services, workers, clients, and data copies will switch to one version together. Contract design must allow **old and new versions to coexist during the transition window**. Roll out compatible changes first, migrate consumers and producers step by step, observe reality, and remove old artifacts only with evidence that no users remain.

This lesson belongs to the **Contracts and Versioning** area of microservices architecture. It focuses on **multi-version coexistence behavior** during rolling deployments, canary releases, blue/green rollouts, API changes, event schema upgrades, data migrations, and un-upgraded mobile clients. A `/v2` label on an API does not make migration safe by itself; what matters is properly handling every version pair that can meet in production.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a release can always involve old producers, new producers, old consumers, and new consumers simultaneously.
2. Distinguish **backward compatibility**, **forward compatibility**, **deployment compatibility**, and **semantic compatibility**.
3. Construct a matrix of coexisting sender and receiver version pairs and define the required support scope.
4. Design REST/JSON API, gRPC/Protobuf contract, and event schema changes using add-first, migrate-second, remove-last.
5. Build an **expand → migrate → contract** rollout workflow without updating all services simultaneously.
6. Handle queued backlogs, replays, slow consumers, unknown versions, rollbacks, and data written by new versions.
7. Run contract tests and monitor production to know when old-version support can be retired.
8. Distinguish seemingly compatible field edits from semantic shifts that genuinely break contracts.

## 2. Why Is Multi-Version Coexistence the Normal State?

Suppose Ordering calls Pricing for a quote. Pricing runs three replicas of version `1.8` and is rolling out to `1.9`.

~~~text
               +--------------------------+
               |        Ordering          |
               |         v3.4             |
               +-------------+------------+
                             |
                          API call
                             |
                       Load Balancer
                      /      |      \
                     v       v       v
                 Pricing  Pricing  Pricing
                   1.8      1.9      1.8
~~~

During the rollout, Ordering can receive responses from both `v1.8` and `v1.9`. If Pricing `1.9` returns a different data type or alters field semantics, requests can fail intermittently depending on which replica responds.

This happens far beyond a few minutes of rollout:

- Some pods may remain un-updated due to cluster conditions.
- Old workers may still be draining in-flight messages.
- Mobile clients update only when users install new releases; old versions can persist for months.
- Partner systems follow independent release schedules and often cannot be forced to upgrade.
- Queues hold messages emitted by older producers that newer consumers process later.
- Event topics with days/months of retention can be replayed by new consumers.
- Long-running workflows (orders, contracts, payments) can span multiple deployments.
- Rollbacks revert one service while other services or stored data already reflect newer states.

**Therefore, multi-version deployment is not an edge case; it is the default design condition of distributed systems.**

### 2.1. Producer and Consumer Are Contract Roles

The **producer** is the party creating data/messages or responses. The **consumer** is the party reading and interpreting that data.

In a REST request, the client is the request producer and the server is the request consumer. When the server returns a response, roles flip: the server produces the response and the client consumes it.

In event-driven systems, the emitting service is the producer and subscribers are consumers. One service can simultaneously produce one message type and consume another.

Always specify **message type and data direction** before declaring a change "backward compatible." The exact same change can be safe for responses yet unsafe for requests.

## 3. Compatibility Has Multiple Dimensions

### 3.1. Backward Compatibility

A **new consumer** can process data created by an older version within the agreed scope.

For instance, consumer v2 must read v1 events still sitting in queues or logs. If v2 expects only a new field that v1 never emitted, v2 can fail during replay.

### 3.2. Forward Compatibility

An **old consumer** can still process data created by a new producer within the agreed scope.

For instance, producer v2 adds an optional field to a JSON response, and client v1 ignores unknown properties. If client v1 is configured to fail on unknown properties, an apparently safe change breaks the client.

Backward/forward terms are used slightly differently across tools and teams. In practical designs, write down **which version pair reads which message** rather than labeling something "backward" or "forward" without direction.

### 3.3. Schema Compatibility vs. Semantic Compatibility

**Schema compatibility**: parsers can read data according to expected types, fields, names, and structure.

**Semantic compatibility**: even when parsed, does the consumer still understand the **right business meaning**?

Example:

~~~json
// Old contract
{"orderStatus":"COMPLETED"}
~~~

In v1, `COMPLETED` meant "customer received goods." If v2 changes it to "handed over to shipping carrier" while keeping the field and `"COMPLETED"` string, every parser succeeds—yet consumers may send wrong notifications, recognize revenue early, or permit improper refunds.

**Meaning changes can break contracts more dangerously than parse errors**, because they slip past technical tests. When semantics change, use versioning or new fields/events with explicit definitions.

### 3.4. Deployment Compatibility

A release is deployment-compatible when **all versions that can realistically meet during rollout and rollback** behave properly under published contracts.

This differs from "new code compiles" or "v2 calling v2 works." Account for both v1 calling v2 and v2 calling v1 whenever both pairs can occur in live environments.

## 4. Version Matrix: The Simplest Verification Model

Suppose the system moves from Producer `P1` to `P2` and Consumer `C1` to `C2`. Build a matrix around concrete data flows:

| Producer \ Consumer | `C1` (old) | `C2` (new) |
| --- | --- | --- |
| **`P1` (old)** | Current behavior, usually must remain intact | `C2` must read `P1` if consumers deploy first or old messages exist |
| **`P2` (new)** | `C1` must tolerate `P2` if producers deploy first or old clients remain | New behavior to verify |

Depending on rollout sequence and storage traits, you may **not need** to support every cell forever. However, you must prove which pairs cannot meet. For instance, if a Kafka topic retains `P1` events for seven days, `C2`—even if deployed last—can still encounter old messages during replays.

### 4.1. Three-Service Example

~~~text
Ordering v1 -> Pricing v1 -> Promotion v1
              Pricing v2 -> Promotion v1
Ordering v1 -> Pricing v2 -> Promotion v2
Ordering v2 -> Pricing v1 -> Promotion v2
Ordering v2 -> Pricing v2 -> Promotion v2
~~~

If all combinations above can occur during a rolling update, testing only the all-v2 scenario is inadequate. Every request/response edge needs a compatibility contract along its data direction. When a new feature forces Pricing v2 to rely on Promotion v2, gate feature activation so new requests never hit Promotion v1.

### 4.2. Support Scope Does Not Mean Infinite Versions

An organization may mandate rolling compatibility across two adjacent versions, or for clients active within `N` months. Base that policy on actual rollout durations, retention, replays, partner terms, and user journeys. Never proclaim "we only support `N-1`" while ignoring mobile clients, queued backlogs, or rollbacks needing `N-2`.

The goal is a **bounded, measurable compatibility window**, not maintaining every historical field forever.

## 5. Rules for Changing REST/JSON Contracts

### 5.1. Adding Optional Fields Is Usually Safer Than Altering Old Fields

Contract v1:

~~~json
{
  "orderId": "O-1001",
  "status": "CONFIRMED",
  "totalMinorUnits": 390000
}
~~~

Contract v2 adds a field:

~~~json
{
  "orderId": "O-1001",
  "status": "CONFIRMED",
  "totalMinorUnits": 390000,
  "currency": "VND"
}
~~~

Conditions for safety:

1. Consumer v1 **tolerates unknown fields** or an appropriate versioning scheme is used.
2. Old fields keep identical meaning, type, and presence conditions.
3. Consumer v2 handles responses from producer v1 where `currency` is absent.
4. If `currency` is mandatory for a decision, v2 **must not guess** "missing means definitely VND" unless business rules unconditionally guarantee it.
5. Real tests cover v1/v2 pairs per the deployment matrix.

Adding fields is not "automatically compatible." Strict parsers, validation, JSON schemas with `additionalProperties=false`, payload hashes/signatures, or contract caches can still break old clients.

### 5.2. Easily Breaking Changes

- Removing or renaming old fields before consumers migrate.
- Changing `number` to `string` or `object` to `array`.
- Changing currency units from major to minor while keeping the same field name.
- Changing timezones, timestamp interpretation, or rounding rules.
- Changing an optional request field into required.
- Adding an enum value that old consumers handle via switches lacking an unknown branch.
- Changing error or status codes so clients misinterpret outcomes.
- Turning an idempotent `POST` into duplicate-creating behavior on retry.
- Changing ordering, pagination, or sort keys consumers rely on.
- Changing meaning: `PAYMENT_DONE` from "authorized" to "captured."

**Compatibility must be verified on both schema and behavior.**

### 5.3. Responses and Requests Have Opposite Safe Directions

When **the server adds a field to a response**, you can deploy the new producer first provided old consumers ignore extra fields. New consumers need fallbacks when hitting old servers.

When **the client adds a field to a request**, the server must understand that field before clients start sending it, especially if the field drives business rules. Sending a new field to an old server that ignores it can produce **false success**: HTTP `200` returned without applying the new rule.

For example, a client checks out with `requestedDeliveryWindow`. If server v1 ignores it, the client must not assume the buyer's window is guaranteed. Use capability/version checks or a new endpoint version with clear validation.

### 5.4. Expand Instead of Redefining a Field

To move from `fullName` to `givenName` and `familyName`, do not drop `fullName` right away.

Transition phase:

~~~json
{
  "customerId": "C-01",
  "fullName": "Nguyen Van An",
  "givenName": "An",
  "familyName": "Nguyen Van"
}
~~~

Keep `fullName` for old consumers, add the new fields with clear semantics, and migrate consumers on schedule. Note that splitting names across cultures is not always exact; `givenName`/`familyName` must be collected or converted under verifiable policies rather than applying naive string splitting to every name.

## 6. Java/Spring Boot Example of a Compatible DTO

Consumer v2 may need to read older responses lacking `currency`. Depending on policy, make the field optional at the integration boundary and validate before entering the domain.

~~~java
package example.ordering.infrastructure.pricing;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.math.BigDecimal;

// DTO at the integration boundary, not an Ordering domain entity.
@JsonIgnoreProperties(ignoreUnknown = true)
public record PriceResponseDto(
        String quoteId,
        BigDecimal amount,
        String currency
) {}
~~~

This annotation lets clients ignore new unknown fields, yet does not make every future change safe. Inside the application layer, validate explicitly:

~~~java
package example.ordering.application;

import example.ordering.infrastructure.pricing.PriceResponseDto;

public class PriceResponseMapper {
    public ValidatedQuote toDomain(PriceResponseDto dto) {
        if (dto.quoteId() == null || dto.amount() == null) {
            throw new IllegalArgumentException("Invalid pricing response");
        }

        // Currency is required for ordering decisions:
        // never guess a value not guaranteed by the contract.
        if (dto.currency() == null || dto.currency().isBlank()) {
            throw new UnsupportedOperationException(
                    "Pricing contract lacks required currency");
        }

        return new ValidatedQuote(
                dto.quoteId(), dto.amount(), dto.currency());
    }
}

record ValidatedQuote(
        String quoteId,
        java.math.BigDecimal amount,
        String currency) {}
~~~

This snippet demonstrates **not silently guessing critical data**, rather than a complete Spring Boot app. When producer v1 omits `currency`, another safe adaptation uses contract v1 with verified context-determined currency, or activates the new currency feature only once upstream guarantees providing it.

### 6.1. Strict Inputs, Controlled Tolerant Readers

"Ignore unknown fields" suits responses or events when new fields are genuinely optional. However, for a **state-mutating command**, ignoring a new field can cause severe logic bugs.

For instance, `CreatePaymentRequest` v2 sends `requires3DS=true`. Server v1 ignoring `requires3DS` and processing like v1 is dangerous. Use version/capability gates or reject unsupported commands.

A sound strategy: **read data extensibly, yet strictly enforce invariants and business requirements**.

## 7. Expand – Migrate – Contract: Safe Change Workflow

This is the transition pattern when all services and schemas cannot update simultaneously. It applies to APIs, events, database schemas, and data consumption.

### Phase A — Expand

Add the new form **without removing the old form**:

- Add new fields as optional or with business-valid defaults.
- Let servers accept both old and new requests if needed.
- Let new consumers read old data.
- Add new API endpoints / event schemas while still serving old clients.
- Add nullable DB columns or new structures that do not break old queries.
- Write contract tests covering coexisting version pairs.

### Phase B — Migrate

Move consumers/producers incrementally to the new contract:

- Deploy readers capable of both formats before emitting the new format.
- Shift read/write paths using feature flags, canaries, and monitoring.
- Run controlled data backfills if needed.
- Switch consumers to the new field while retaining policy-defined fallbacks.
- Verify live traffic flows through the new path cleanly without errors.

### Phase C — Contract

Only with sufficient evidence:

- No clients/consumers still require the old field within the support window.
- No old messages can surface from queues, retries, or replays.
- Rollbacks no longer require old code to read removed structures.
- Deprecation schedules and notices have been communicated to integrators.
- Delete old fields, endpoints, event aliases, DB columns, or translation adapters.

**Never remove in the same release that starts emitting the new field.** Premature deletion is a leading cause of rolling deployment failures.

## 8. End-to-End Example: Changing Order Total Amounts

Order API v1 returns:

~~~json
{
  "orderId": "O-42",
  "total": 390000
}
~~~

In the legacy system, `total` always meant VND. The expanded product supports multiple currencies and needs `totalMinorUnits` plus `currency`.

### 8.1. Error-Prone Change

Producer v2 immediately returns only:

~~~json
{
  "orderId": "O-42",
  "totalMinorUnits": 390000,
  "currency": "VND"
}
~~~

Consumer v1 still reads `total` and crashes or defaults to `0`. While some Ordering replicas remain on v1, users hit intermittent errors during rolling deploys. Even returning both fields while silently redefining `total` to multi-currency minor units causes old consumers to miscalculate.

### 8.2. Safe Expansion

- Retain `total` with its old definition **only for cases where that definition remains accurate**.
- Add `totalMinorUnits` and `currency`, specifying exact units and rounding.
- For multi-currency orders unrepresentable under v1, use a new contract or capability and **never** pretend v1 `total` retains the same meaning.
- Serve old-style responses to v1 consumers within support bounds, and new responses to v2 consumers.
- Write contract tests covering v1/v2, VND payloads, and non-VND payloads.

If the product moves to multi-currency while contract v1 can only represent VND, one option is keeping `/v1` scoped to VND and launching `/v2` for multi-currency—never forcing v1 to carry semantics it was never built for.

### 8.3. Migrate and Contract

- Transition eligible clients to v2 via rollouts/capabilities.
- Monitor endpoint usage and serialization/validation errors.
- Announce and set a v1 end-of-support date, accounting for uncontrollable mobile/partner clients.
- Stop returning legacy `total` only once infrastructure, business, retention, and rollback criteria are all satisfied.

## 9. Changing Database Schemas While Old and New App Versions Run Together

Rolling deployments also create friction between **two application versions sharing one database**. For example, renaming `users.display_name` to `users.preferred_name`.

Dangerous approach:

~~~sql
ALTER TABLE users RENAME COLUMN display_name TO preferred_name;
~~~

If v1 is still running and querying `SELECT display_name`, v1 immediately fails. Running a schema migration before rollout does not mean all running code has switched.

### 9.1. Expand Process

~~~sql
-- PostgreSQL illustration; real DDL constraints must suit the environment.
ALTER TABLE users ADD COLUMN preferred_name TEXT;
~~~

After adding the column, v1 keeps reading `display_name`. v2 can be written to read `preferred_name` if populated, falling back to `display_name` per defined logic. Choosing the canonical column and update rules must follow **one data owner**.

### 9.2. Data Backfill

~~~sql
UPDATE users
SET preferred_name = display_name
WHERE preferred_name IS NULL;
~~~

This illustrates syntax, not an operational command for large tables. In production, batch updates to avoid long locks, throttle rates, and verify rows. If display names follow new rules, backfill is not a simple column copy.

### 9.3. Transitioning Writes and Reads

During transition you may need:
- One owner for translation logic between old and new names.
- Writing per the agreed contract so old versions still read properly.
- Avoiding two app versions writing conflicting values to both columns.
- Switching readers to `preferred_name` once backfill is complete.
- Testing how rolling back old code handles rows created by new code.

**Temporary dual writes carry risk**, especially if columns drift. When required, execute them within the same local transaction where appropriate, with a canonical source, verification checks, and a clear end date.

### 9.4. Contract Schema

Drop `display_name` only when no running code—including rollback targets and background jobs—can touch that column. Rely on version inventory, telemetry, and backfill confirmation, not on having "deployed v2 once."

## 10. REST API Versioning: `/v1`, `/v2`, and Coexistence

Endpoint versioning helps when changes **cannot stay compatible within a single contract**.

~~~text
GET /api/v1/orders/O-42
GET /api/v2/orders/O-42
~~~

Both endpoints can coexist and read from the same business data source. However:

- v1's contract must preserve its committed semantics.
- v2 can introduce new models and new rules where business permits.
- Versioning does not remove the need for DB migrations and clear ownership.
- Maintain deprecation policies, per-version analytics, error docs, and tests.
- Avoid creating v3 for every optional field addition if the current contract can evolve compatibly.

You can version via URL, headers, media types, or other mechanisms. What matters is **clarity, ecosystem consistency, and verifying the legacy serving path**.

### 10.1. Choosing When a New Version Is Required

Create a new version when a change cannot be expressed with optional/new fields while preserving old meaning, such as:

- Altering resource nature or command behavior.
- Changing units and processing rules incompatibly.
- Changing errors/success conditions so old consumers act wrongly.
- Changing required structures so old clients fail parsing.

When merely adding optional metadata and old clients tolerate unknown fields, keep the existing version under agreed evolution rules.

## 11. Event Contracts When Multiple Producers and Consumers Coexist

In event streaming, old versions persist not only due to staggered deploys, but also because **messages remain stored in the broker**.

Example event v1:

~~~json
{
  "eventId": "e-1001",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "orderId": "O-42",
  "amount": 390000
}
~~~

Event v2:

~~~json
{
  "eventId": "e-1001",
  "eventType": "OrderConfirmed",
  "schemaVersion": 2,
  "orderId": "O-42",
  "amount": 390000,
  "currency": "VND",
  "occurredAt": "2026-11-11T10:00:00Z"
}
~~~

If `amount` keeps **the exact same unit and meaning** in both versions, v2 adding fields can remain compatible with v1 depending on schemas and consumers. If v2 switches `amount` from VND to multi-currency minor units, you need a new contract or strict adaptation strategy—never just bump `schemaVersion` and ignore the meaning shift.

### 11.1. New Consumers Must Tolerate Old Events

If consumer v2 only recognizes `schemaVersion=2` while a batch of v1 sits in the queue, v2 fails on deploy. Therefore, deploy consumers handling both v1 and v2 **before** producers start emitting the new shape.

~~~text
Time T0: producer v1 -> broker -> consumer v1
Time T1: producer v1 -> broker -> consumer v2 (reads v1)
Time T2: producer v2 -> broker -> consumer v2 (reads v1 + v2)
Time T3: old data expired / migrated / replay policy satisfied
Time T4: optionally remove v1 parsing
~~~

This is a common sequence, not mandatory for every topology. Test old-consumer paths at T2 and un-updated producer replicas emitting v1.

### 11.2. Event Envelopes and Content

An event typically includes metadata:

~~~json
{
  "eventId": "e-1001",
  "eventType": "OrderConfirmed",
  "schemaVersion": 2,
  "producer": "ordering",
  "occurredAt": "2026-11-11T10:00:00Z",
  "correlationId": "trace-abc",
  "payload": {
    "orderId": "O-42",
    "totalMinorUnits": 390000,
    "currency": "VND"
  }
}
~~~

Envelopes aid routing, tracing, and parser selection; they do not automatically ensure compatibility. Consumers still need clear semantics, version mappings, ordering, idempotency, and error handling.

### 11.3. Never Change the Meaning of an Old Event

If `OrderConfirmed` v1 meant "order placed with stock reserved," and v2 means "request received only," do not keep the event name while silently shifting meaning. Use `OrderAccepted` or `OrderPlaced` for `PENDING` states and emit `OrderConfirmed` only when the original conditions hold.

**A business event is an assertion of a fact that occurred**, not a DTO whose meaning can shift arbitrarily.

### 11.4. Schema Registries and Compatibility Modes

Platforms may offer schema registries and compatibility checks. Common modes are backward, forward, and full, with or without cross-version (transitive) checks. Exact names and guarantees depend on tooling, serializers, schema formats, and configuration.

Never interpret "schema registry says compatible" as total safety: tools typically check structure per configured rules, oblivious to shifted enum values, business conditions, rounding, or payment logic. Run contract tests and test real payloads across versions.

### 11.5. Replay and Retention Extend Support Windows

A new consumer may replay events from six months ago. If only v2 parsing code remains while logs hold v1, replays fail. Use one of these controlled strategies:

- Maintain v1 parsers/adapters across the replay window.
- Normalize records via verified migration/reprocessing.
- Version topics/event types on breaking changes.
- Design snapshots/bootstrapping and matching retention rules.

Never delete old schema support merely because live dashboards say "100% of producers are on v2."

## 12. Protobuf/gRPC: Adding Fields Without Breaking the Wire Contract

In gRPC/Protocol Buffers, field numbers (tags) and wire types are core parts of the contract. Example:

~~~proto
syntax = "proto3";

package pricing.v1;

message PriceQuote {
  string quote_id = 1;
  int64 total_minor_units = 2;
}
~~~

Adding `currency`:

~~~proto
syntax = "proto3";

package pricing.v1;

message PriceQuote {
  string quote_id = 1;
  int64 total_minor_units = 2;
  string currency = 3;
}
~~~

Adding tag `3` normally lets old consumers skip the unknown field under Protobuf mechanics, while new consumers read old messages with a default `currency`. However, **an empty-string default is not a valid currency**. New consumers must recognize when old messages lack it and handle business logic accurately.

### 12.1. What Not to Do

- Never repurpose tag `2` from `total_minor_units` to a field with a different meaning.
- Never reuse old tags after removing a field.
- Never assume every type change is wire-safe just because the compiler accepts it.
- Never change enum meanings while preserving numbers/labels.
- Never treat proto3 defaults as proof data was actually sent when presence matters.

Example reserving removed tags:

~~~proto
syntax = "proto3";

message PriceQuote {
  string quote_id = 1;
  reserved 2;
  reserved "legacy_amount";
  string currency = 3;
}
~~~

`reserved` blocks reusing deleted identifiers in newer schemas. When needing to distinguish presence, use `optional` or wrapper/`oneof` types matching Protobuf version and semantics. Contracts must document conversion paths from old data.

### 12.2. Streaming and Rolling Updates

In long-lived gRPC streaming connections, clients may stay connected to v1 instances while deployments spin up v2 instances for new requests. Define drain policies, deadlines, reconnects, protocol negotiation, and resume/cursor handling if streams hold state. Never assume open streams flip instantaneously to v2.

## 13. Which Deployment Order Is Safe?

No single order fits every change, yet there is a guiding rule:

**Deploy the new reading/understanding capability to receivers before senders start emitting data old receivers cannot understand.** Simultaneously ensure that when new consumers deploy first, they still handle old data cleanly.

### 13.1. Adding an Optional Response Field

Viable rollout path:

1. Ensure old clients accept unknown fields or the server can serve the old schema per contract.
2. Deploy the new server returning both old and new fields.
3. Deploy new clients with fallbacks when the new field is missing.
4. Enable the new feature once compatible servers are confirmed ready.
5. Monitor clients and remove the old field on the agreed schedule.

### 13.2. Adding a Required Request Field for a New Feature

Viable rollout path:

1. New server understands the new field while still accepting old requests from old clients.
2. Deploy servers supporting the new field across all relevant instances.
3. Only then enable clients to send the field and use the new semantics.
4. For uncontrollable old servers, use capability negotiation or explicit versioned endpoints.
5. Never let an old server silently ignore a client's mandatory requirement.

### 13.3. Changing an Event Schema

Viable rollout path:

1. Deploy new consumers capable of reading both old and new events.
2. Ensure old producers can keep emitting v1 during the rolling window.
3. Deploy new producers emitting the new version per contract.
4. Monitor lag, parse errors, DLQs, and business outcomes.
5. Wait for retention/replay windows and rollout status before removing the v1 parser.

### 13.4. Changing a Database Schema

Viable rollout path:

1. Expand schema without breaking v1.
2. Deploy code reading/writing under transition policy.
3. Backfill/verify data as needed.
4. Switch reads/writes cleanly under control.
5. Drop old schema artifacts in a later release once rollbacks and legacy background jobs no longer need them.

## 14. Rolling, Canary, Blue/Green: Versions Can Still Meet

### 14.1. Rolling Updates

Instances swap one by one. For a window, load balancers route requests to either old or new servers. Contracts must be safe across respective upstream/downstream pairs; passing health checks does not prove semantic compatibility.

### 14.2. Canary Releases

A small slice of traffic hits the new build to measure errors and results. Canaries are safe only when:

- New requests do not write data unreadable by the old build.
- New events do not crash running old consumers.
- Rollbacks do not leave new-build data meaningless to the old build.
- Metrics separate canary from baseline, including business errors.

Canaries limit blast radius; **they do not cure broken contracts**. Data written by v2 can affect users or consumers outside the canary if they share databases or topics.

### 14.3. Blue/Green Deployments

Two environments stand ready. Shifting traffic from blue to green is fast, yet shared databases, queues, and old clients still exist. If green writes schemas blue cannot read, rolling back to blue still breaks.

### 14.4. Feature Flags and Capabilities

Feature flags decouple deploying new code from **activating new behavior**. You can deploy a producer capable of emitting v2 events while keeping v1 emission on until consumers are ready.

However, flags do not replace migrations, can multiply hard-to-manage code branches, and are not security controls. Toggling requires policies preserving data state and recoverability. For partner integrations, capability negotiation lets consumers/clients explicitly verify server feature support instead of guessing from version numbers.

## 15. Rollback Must Account for Data Compatibility

A successful code rollback does not guarantee a system rollback.

Example:
- Pricing v2 writes quotes with `currency="USD"`.
- Pricing v1 supports only VND and does not recognize USD data.
- Code reverts to v1, yet the database now holds USD quotes.

Even if the service boots, reading/processing newer quotes can produce wrong outcomes. Therefore:

1. Determine whether **new data written by v2** can be read by v1.
2. Maintain bidirectional compatibility or restrict new behaviors until rollback is no longer needed.
3. Prepare roll-forward options when migrations cannot safely reverse.
4. For irreversible migrations, prepare backups/restores or explicit business compensating workflows.
5. Never trigger automatic rollbacks for changes producing side effects unknown to old code.

### 15.1. Rollbacks and New Events

If producer v2 already emitted `OrderConfirmed` schema v2, reverting consumers to v1 can leave them stuck on backlog events they cannot parse. When planning rollbacks, keep schemas/events compatible across the window or disable emitting new shapes on downgrade while handling already-emitted messages.

### 15.2. Rollbacks Must Not Duplicate Actions

Commands like `PaymentCaptured`, `ReserveStock`, or `RefundInitiated` may already have been processed by the new version. Rollbacks must not resend commands under new IDs and execute them twice. Idempotency, event IDs, and transaction histories must survive across versions.

## 16. Contract Testing When Multiple Versions Exist

Unit testing v2 against v2 is insufficient. Test the version pairs that can actually meet in practice.

### 16.1. Contract Test Matrix

| Scenario | Producer | Consumer | What to Confirm |
| --- | --- | --- | --- |
| Legacy | `P1` | `C1` | Existing functionality unchanged |
| Old data, new reader | `P1` | `C2` | Fallbacks/defaults preserve right semantics |
| New data, old reader | `P2` | `C1` | Unknown fields or dual-format do not break |
| New data, new reader | `P2` | `C2` | New features work correctly |
| Rollback | `P2` data | `C1` after rollback | Reads or safely avoids misprocessing new data |
| Event replay | `P1` event history | `C2` | New consumer reconstructs historical state |
| Delayed messages | `P1` and `P2` interleaved | `C2` | Versioning/ordering/idempotency handled |

Not all combinations arise in every topology. Explicitly document **assumptions preventing excluded pairs from meeting**, rather than skipping tests assuming rollouts happen "instantly."

### 16.2. Consumer-Driven Contract Testing

A consumer declares the exact fields/statuses/errors it relies on; the provider verifies it still satisfies those expectations. Tools like Pact or Spring Cloud Contract can support this workflow depending on ecosystem.

What matters is the process, not a specific tool name:

- Consumers publish expectations per contract version.
- Providers run anti-breaking checks before deploy.
- Pipelines track which consumers actually run in live environments.
- Block provider releases that break un-migrated consumers.
- For events, verify both producer schemas and real consumer message decoding.

### 16.3. Golden Payloads and Business-Meaningful Cases

Store sample payloads of old/new versions and test decoding, behavior, and business validation:

- JSON missing new fields.
- JSON with unknown optional fields.
- JSON with unknown enum values.
- Timestamps with differing timezones/precision.
- Large amounts, zero values, different currencies.
- Duplicate IDs, late arrivals, out-of-order events.
- Replayed messages carrying old `schemaVersion`.
- Contract errors `404`/`409`/`422`/`503`.
- v2 data encountered by v1 after rollback.

Schema validators can report pass even when an enum's meaning shifted wrongly. Testing business semantics is therefore mandatory for critical changes.

## 17. Versioning and Idempotency Across Deployments

In command flows, retries coinciding with deploys can send one logical command through multiple code versions.

For instance, a client calls Payment v1, hits a timeout, and retries when the load balancer routes to Payment v2. If both share a stable idempotency key and a unified result store, the system returns the same outcome or recorded state.

If v2 changes how idempotency keys are formed, the two versions fail to recognize the same transaction intent. A change that "never broke the JSON schema" still breaks **business-level exactly-once execution**.

### 17.1. Define Stable IDs

- `eventId` must remain stable when re-emitting the same event.
- `commandId`/`requestId` must stay identical when retrying the same intent.
- `paymentId`/`reservationId` must map consistently across versions.
- Deduplication stores need clear ownership and retention TTLs.
- Versioning must never assign a new meaning to the same identifier without migration.

### 17.2. Business Exactly-Once Does Not Come from the Broker

Some brokers offer features termed "exactly-once" within bounded scopes. Yet emails, payment gateways, external databases outside the broker's transaction, or downstream services are not automatically covered. Consumers still need idempotency and reconciliation.

During an event transition from v1 to v2, **two representations of the same event** may appear. If dual-publishing, include mechanisms preventing consumers from counting revenue or sending emails twice—such as a shared business event ID and deduplication logic designed into the contract.

## 18. Dual Publish and Dual Read: When Needed and When Not

Sometimes, to transition consumers unable to upgrade together, producers emit two event types or two topics.

~~~text
Order Service
   |-- OrderConfirmedV1 --> old consumers
   +-- OrderConfirmedV2 --> new consumers
~~~

This helps during migration yet raises complexity:

- Are the two messages two forms of one business fact or two separate events?
- Could a consumer subscribe to both and double-count?
- If v1 publishes successfully but v2 fails, what is the reconciliation process?
- How long can both schemas be maintained?
- When can the old stream be removed, and based on what evidence?

Prefer **compatible additive changes** within the same event type whenever semantics allow. Reserve dual publishing for genuinely incompatible contracts or consumers unable to follow a single shared path.

**Dual reads** also need strict rules when old and new sources exist: which source is authoritative, how discrepancies are prioritized and alerted, and when fallback ends? Never maintain two equal sources of truth long term.

## 19. Business-Semantic Compatibility Levels

Some tiny code edits have massive behavioral consequences.

### 19.1. New Enums

~~~json
{"paymentStatus":"PENDING_REVIEW"}
~~~

Old consumers know only `PAID`/`FAILED` and default `else` to `FAILED`. When the new producer emits `PENDING_REVIEW`, old consumers may cancel orders or issue wrong refunds.

Solution: define `UNKNOWN`/`UNRECOGNIZED` where appropriate alongside **safe policies**. For payment status, unknown does not mean failed. Require consumers to pause decisions, query the authoritative source, or enter a waiting state.

### 19.2. New Condition-Bearing Fields

Adding `requiresApproval=true` to a response looks additive. Yet if an old consumer ignores it and completes the task anyway, policy violations occur. When a new field changes decision rules, use proper versioning or capability gates rather than trusting unknown-field tolerance.

### 19.3. Validation Changes

Server v2 makes `postalCode` required on every order while client v1 omits it. That breaks requests. You may need to keep a v1 path with old rules for valid legacy cases, or supply semantically accurate defaults/migrations. Never weaken validation if doing so breaks compliance or correctness.

### 19.4. Default Changes

v1 treats an omitted field as `false`; v2 treats it as `true`. Parsers don't fail, yet behavior flips. State defaults explicitly, test old requests, and shift semantics via new contracts/versions when needed.

### 19.5. Bug Fixes Can Also Break Contracts

Sometimes consumers inadvertently depend on a provider bug. Fixing the bug is right yet can still disrupt production. Catch this via contract tests and negotiate transitions rather than sacrificing core business integrity to preserve bugs forever.

## 20. Controlling Migrations with Production Data

Monitor metrics answering "who still uses the old version?":

| Metric | Meaning | Limitation to Understand |
| --- | --- | --- |
| Requests by API version | Who calls `/v1`, `/v2` | Some clients may be inactive during the window |
| User agent / client version | Share of old mobile/SDK builds | Can be inaccurate or omitted |
| Consumer group lag | Queued backlog and processing delay | Zero lag does not prove past replays won't happen |
| Event schema version | Versions currently emitted and consumed | Old messages remain in retention or backups |
| Parse/validation errors | Whether new versions understand contracts | Misses subtle semantic business bugs |
| Contract test matrix | Whether planned pairs are compatible | Covers only tested scenarios |
| Rollback compatibility | Whether old code reads new data | May require separate testing against prod snapshots |
| Deprecated field usage | Whether consumers still read old fields | Not always observable server-side |
| Feature flag state | Who has new behavior enabled | Flags can drift across instances/regions |

Never delete old contracts solely because a chart shows "0 v1 requests today." A partner may run monthly batches; mobile users reopen apps weeks later; consumers may replay old messages anytime within retention.

### 20.1. Locking Down Retirement Criteria

A retirement plan can specify:

- Notice periods and support commitments for customers/partners.
- Observation duration long enough to span real usage frequencies.
- Confirmation from all critical consumers that migration is complete.
- Broker retention, replays, DLQs, and backups addressed.
- No remaining rollback target requiring the old schema.
- Final data and contract tests passing.
- Ability to roll back the **field deletion** or a safe roll-forward plan.

## 21. Safe Rollout Playbook for a Contract Change

### Pre-Release

1. Document old contract, new contract, and semantic changes.
2. Identify producers/consumers, API callers, message subscribers, batch jobs, and external clients.
3. Build a **version matrix** of pairs that can meet.
4. Create contract tests and sample payloads for those pairs.
5. Decide whether schema/API expansion, capability negotiation, or major versioning is needed.
6. Design feature shutoff/rollback accounting for written data.
7. Align on SLOs, error budgets, monitoring metrics, and owners.

### During Release

1. Deploy compatible reading capability where appropriate.
2. Expand data/contracts without dropping old fields.
3. Roll out new producers/servers via canary or rolling updates.
4. Activate new behavior once all required dependencies are ready.
5. Monitor errors, schema versions, latency, consumer lag, and business outcomes.
6. Pause rollout immediately if any version pair misbehaves.

### Post-Release

1. Verify all consumers migrated and queue/event retention windows elapsed appropriately.
2. Backfill and reconcile missing data.
3. Send deprecation notices when external clients/partners exist.
4. Wait out the support window; test removing old fields.
5. Remove old contracts in a separate release and keep monitoring.

Never bundle schema changes, API changes, event changes, and old-field deletion into one big deploy unless you have verified proof that every intermediate state is safe.

## 22. Common Architectural Mistakes

**"Both services will deploy at the same time."**  
In microservices, deploys are rarely atomic. Load balancers, retries, long-lived connections, and rollbacks create mixed-version windows. Design for compatibility, not synchronized clocks.

**"Just add `/v2` and we're done."**  
A versioned route is just a name. You still need data migration, adapters, tests, rollbacks, and deprecation.

**"Adding JSON fields is always safe."**  
Strict clients, shifted semantics, or business-required fields can break systems.

**"Schema registry says compatible, so zero bugs are possible."**  
Registries do not understand payment rules, shifted enum meanings, or business defaults.

**"Deploying the producer first is always right."**  
If old consumers cannot understand new payloads, producer-first breaks them. Order depends on **data direction** and real version pairs.

**"Producers upgraded, so delete the old event parser."**  
Consumers can still encounter old events in queues, replays, DLQs, or backups.

**"Rolling back code reverts the entire system."**  
Databases and events already written by the new version may break the rolled-back code.

**"Just treat unknown statuses as `FAILED`."**  
For payments, orders, or fulfillment, unknown states require safe policies; assuming failure can trigger duplicate actions.

**"Dual publishing boosts reliability for free."**  
Two payloads for one business event create duplication, drift, and reconciliation overhead.

**"Every change must bump the major version."**  
Creating a new version for every optional field multiplies contract maintenance; distinguish compatible from incompatible changes.

## 23. Practice Scenarios

### Exercise 1 — REST Rolling Update

Order Service v1 calls Pricing. Pricing v2 adds `currency` to its JSON response. Consumer v1 uses a parser ignoring unknown fields; consumer v2 requires `currency`. While Pricing v1 and v2 run together, what happens?

**Solution Hint:** Consumer v1 can read v2 responses if old fields keep their semantics; consumer v2 will hit v1 responses lacking `currency`. Provide valid business fallbacks, capability checks, or finish deploying Pricing v2 across all replicas before enabling features requiring `currency`. Never guess currency without basis.

### Exercise 2 — New Request Validation

Client v2 sends `requiresManualReview=true`; server v1 ignores the field and returns `200`. Is this safe?

**Solution Hint:** No, if review is mandatory. Deploy servers understanding the semantics first, or use a new endpoint/capability so old servers cannot silently ignore critical requirements.

### Exercise 3 — Messages in Queue

`OrderConfirmed` v1 lacks `occurredAt`. Consumer v2 parses only v2, while 5,000 v1 messages remain in the queue. Can consumer v2 deploy immediately?

**Solution Hint:** No, unless it can decode v1. Add adapters/fallbacks, controlled event backfill/migration, or separate versioned streams to drain the backlog. Never delete v1 parsing while v1 data remains.

### Exercise 4 — Payment Enum Change

Producer adds `PENDING_REVIEW`; old consumers map unknowns to `FAILED`. Is bumping `schemaVersion` to 2 enough for safety?

**Solution Hint:** No. Contract semantics break; protect old consumers via versioned/capability paths, upgrade consumers to safe handling first, and only then emit the new status.

### Exercise 5 — Database Column Rename

A team runs a `RENAME COLUMN` migration while half the pods still read the old name. Symptoms and fix?

**Solution Hint:** Old pods fail queries. Use expand to add the new column, write/sync safely, deploy dual-reading code, backfill, switch readers, and drop the old column only when no pods, jobs, or rollback paths need it.

### Exercise 6 — Rollback After Canary

Pricing v2 writes USD quotes into the shared database. Reverting to v1 supports only VND. Can you roll back automatically?

**Solution Hint:** Not necessarily. Verify whether v1 can safely read or ignore USD quotes, whether compatibility adapters exist, or whether feature flags gated new writes first. If migrations cannot reverse, use roll-forward or dedicated recovery plans.

### Exercise 7 — Protobuf Field Reuse

Protobuf tag `4` was deleted; a developer reuses tag `4` for `currency`. What risk does the contract face?

**Solution Hint:** Historical payloads holding tag `4` with the old meaning will be misdecoded or cause wire/semantic errors. Never reuse tags; mark old numbers/names `reserved` and assign a new tag.

### Exercise 8 — Old Mobile Builds

Web clients are on v2, yet legacy mobile apps stay active for months. Can `/v1` be deleted after one week of zero web requests?

**Solution Hint:** You cannot conclude from web traffic alone. Audit mobile version inventory, support windows, traffic across all channels, notice schedules, and handling for un-updated apps.

### Exercise 9 — Same Event Emitted Twice in Two Schemas

During dual publishing, Analytics receives both `OrderConfirmedV1` and `OrderConfirmedV2` for the same order and doubles revenue. How to prevent?

**Solution Hint:** Use a shared business event ID, subscription governance, and deduplication/schema migration logic; under dual publish, consumers must not treat both as independent transactions. Reconcile projections already double-counted.

### Exercise 10 — Defining "Compatible"

An engineer says "adding an enum value is backward compatible because JSON parses." What should you ask?

**Solution Hint:** How do old consumers handle unknown enums? Could they make wrong decisions? Will the new value appear before consumers upgrade? Are contract tests and rollout gates in place? Compatibility must include semantics and behavior.

## 24. Contract Change Record Template

~~~text
Contract name: OrderConfirmed
Current schema/version: v1
Proposed schema/version: v2
Producer: Ordering
Consumers: Notification, Analytics, Fulfillment, Support
Change: add occurredAt and currency
Semantic change: no / yes; explain clearly if yes
Data direction: Ordering -> event consumers
Compatibility window: [per real retention and rollout schedule]
Version matrix: P1/C1, P1/C2, P2/C1, P2/C2
Old message handling: C2 reads v1 with explicit fallback
Rollout order: C2 capable readers -> P2 -> observe -> deprecate v1
Feature flags: [v2 emission path, if needed]
Rollback condition: [P2 data readable by C1?]
Tests: schema compatibility, contract tests, replay, canary
Metrics: event versions, parse errors, lag, DLQ, business outcomes
Deprecation owner: [contract-owning team]
Removal criteria: no active consumers + retention/replay/rollback addressed
~~~

This template forces teams to name **version pairs** and **retirement evidence**, rather than hand-waving "we already have versions."

## 25. Checklist Before Deploying Multiple Versions

- [ ] Identified producer/consumer and data direction for every request, response, command, and event.
- [ ] Listed versions that can coexist across pods, workers, mobile apps, and partners.
- [ ] Built a version-pair matrix with matching tests.
- [ ] Confirmed additive changes preserve old field, status, and error meanings.
- [ ] Verified new consumers can read data from old producers.
- [ ] Verified old consumers can handle data from new producers within the rollout window.
- [ ] Checked whether new fields are merely schema-optional or business-mandatory.
- [ ] Checked that ignoring unknown fields cannot let commands succeed with wrong semantics.
- [ ] Applied expand–migrate–contract across APIs/databases/events where needed.
- [ ] Ensured safe data backfills/migrations and one clear source of truth.
- [ ] Accounted for broker retention, queue backlogs, DLQs, and replays.
- [ ] Prepared rollback plans covering newly written data and newly emitted messages.
- [ ] Verified idempotency keys, `eventId`, and contract identities remain stable across versions.
- [ ] Added per-version contract and business-outcome metrics for canaries/rolling updates.
- [ ] Scheduled deprecation, client/partner notices, and retirement evidence criteria.
- [ ] Planned deleting old fields/endpoints/columns in a separate release once proven safe.

## 26. Key Takeaways

1. **Coexisting versions are normal.** Rolling updates, canaries, retries, mobile apps, old workers, and replays make "simultaneous deploys" unreliable.
2. **Compatibility must be defined by direction and version pairs.** New producer/old consumer and old producer/new consumer carry distinct risks.
3. **Schema-compatible does not guarantee semantically compatible.** Keeping field names while shifting meaning causes severe business errors.
4. **Expand → Migrate → Contract** enables incremental rollouts, supports rollbacks, and defers deleting old contracts safely.
5. **Inspect both requests and responses.** Old servers silently ignoring required command fields can be worse than parse failures.
6. **Event versioning must consider backlogs, retention, and replays.** Finishing a producer rollout does not erase old events.
7. **Rollbacks must preserve data compatibility.** Old code must still read new data, or have a matching recovery plan.
8. **Contract tests, canary metrics, and live consumer tracking** provide the evidence required to retire old versions.
9. **Introduce new versions when changes truly break.** For additive changes with stable semantics, keeping contracts compatible reduces cost.
10. **Business and data ownership do not change across version upgrades.** Deployment compatibility exists so contexts can release independently without breaking one another's behavior.
