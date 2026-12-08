# Testing Service Version Compatibility Matrices in Microservices

In a Microservices architecture, each service can be deployed independently. At any given moment, **Order Service** may already be running a new version while **Payment Service**, **Inventory Service**, a Kafka consumer, or a mobile application is still running an older version. Therefore, "build succeeded" or "all services work when all are on the latest version" is insufficient to claim a release is safe.

A **version compatibility matrix** is a systematic way to describe and verify combinations of versions that can communicate properly with each other. The matrix helps teams answer: does the new service version still work with active consumers, does an old service understand events from a new service, can the producer be deployed before the consumer, and does a rollback break already-published data or contracts?

This article belongs to the **Integration and Releases** topic in Microservices system architecture.

## 1. Learning Objectives

After this lesson, you will be able to:

- Understand why independent deployment leads to multiple versions coexisting simultaneously.
- Identify compatibility directions: backward, forward, full compatibility, and breaking change scenarios.
- Construct version combination matrices for HTTP/REST, gRPC, asynchronous events, schemas, and related configurations.
- Distinguish **tested**, **supported**, **not tested**, and **incompatible**.
- Use appropriate contract tests, integration tests, and end-to-end tests to verify each cell of the matrix.
- Select high-leverage test combinations rather than exhaustively testing the Cartesian product of every version in the system.
- Connect test results to deployment rules, canaries, rollbacks, and legacy version retirement.
- Track actual live running versions so the matrix never goes stale.

## 2. The Coexisting Versions Problem

Suppose an e-commerce system has four components:

~~~text
Web / Mobile Client
        |
        v
   Order Service ------HTTP------> Payment Service
        |
        +-------------HTTP------> Inventory Service
        |
        +-------------EVENT-----> Notification Service
~~~

The Payment team releases version 2.5, adding a `"fraudDecision"` response field, while Order 2.3 still expects responses from Payment 2.4. Simultaneously, the Order team prepares version 2.4 and alters the request format. Kafka carries `"OrderPlaced"` events consumed by consumers on differing release cadences.

Common scenarios:

1. **Rolling deployment:** v2.4 and v2.5 pods both receive live traffic briefly.
2. **Canary:** 5% of traffic goes to v2.5 while the rest goes to v2.4.
3. **Independent team releases:** Order v2.3 continues calling Payment v2.5 because the two teams follow separate deployment schedules.
4. **Slow-updating consumer:** Notification v1.8 still reads new events emitted by Order v2.4.
5. **Older mobile/web clients:** applications on user devices cannot be upgraded simultaneously.
6. **Rollback:** one service reverts to an older binary while database rows or events have already been updated.

Every scenario can produce new version combinations. Testing only the "all latest" bundle misses compatibility failures that occur right in the middle of deployment.

## 3. "Compatibility" Must Be Defined by Contracts and Behavior

Two versions are compatible when interactions the system **commits to supporting** continue working properly in that combination, including data structures, business rules, and error handling. A request returning HTTP 200 is not enough to conclude compatibility.

A combination must be evaluated across layers:

| Layer | What to Verify | Failure Example |
|---|---|---|
| API interface | Method, path, query, headers, status, request/response body | Renaming `"amount"` to `"totalAmount"` |
| Data contract | Required/optional, types, enums, nullability, bounds, and validation | A new enum value crashes an older consumer |
| Semantics | Field meaning, units, business rules, idempotency | `"amount"` changes from VND to minor units |
| Protocol | HTTP, gRPC, TLS, authentication, serialization | New service requires a header older callers omit |
| Events | Topic, event name, schema, keys, ordering, retention | Old consumer fails to decode new payload |
| Persistence | Migrations, column changes, indexes, data shapes | Old binary cannot read newly written rows |
| Operations | Timeouts, retries, rate limits, configuration, and feature flags | Updated retries duplicate side effects |
| Deployment | Rolling, canary, rollback, mixed versions | Two pods on different versions write incompatible data |

**Syntactic compatibility** means the payload parses. **Semantic compatibility** means the payload is still understood and processed accurately. Verify both.

### 3.1. Who Is Producer, Who Is Consumer?

In an API call, the **provider** exposes the endpoint and the **consumer** calls the endpoint. For events, the **producer** publishes events and the **consumer** receives them. One Microservice can hold both roles simultaneously across different relationships.

Example:

~~~text
Order Service (HTTP consumer) ---> Payment Service (HTTP provider)
Order Service (event producer) --> Kafka --> Notification Service (event consumer)
~~~

The matrix must specify interaction direction. A result stating "Payment v2.5 is compatible with Order v2.3" specifically means Order v2.3 can call Payment v2.5 under the active contract; it **does not automatically** prove Payment v2.3 can call Order v2.5, nor that the two services are compatible across every interface.

## 4. Backward, Forward, and Full Compatibility

These terms only carry meaning when specifying whose data is read by whom:

- **Backward compatibility (for a new schema):** a new reader can process data produced by an older version.
- **Forward compatibility (for an old schema):** an old reader can process data produced by a newer version.
- **Full compatibility:** satisfies both directions under declared schema rules and scope.
- **Breaking change:** breaks a behavior depended upon by a supported consumer; this can happen even when payloads still parse.

In REST APIs, the practical phrasing is: **can the new provider still serve old consumers?** and **can the new consumer use old providers?** These are two distinct questions requiring two distinct test directions.

Example adding an optional field:

~~~json
// Old response
{
  "paymentId": "p-100",
  "status": "PAID"
}
~~~

~~~json
// New response
{
  "paymentId": "p-100",
  "status": "PAID",
  "fraudDecision": "APPROVED"
}
~~~

If Order v2.3 ignores unknown response fields, Payment v2.5 can remain compatible with Order v2.3. However, if Order's parser rejects any unrecognized field, that combination fails. **Never deduce compatibility purely from change type while ignoring actual parser, validation, and contract behavior.**

Breaking change example:

~~~json
// Old consumer expects
{"amount": 150000, "currency": "VND"}
~~~

~~~json
// New producer returns only
{"minorUnits": 150000, "currency": "VND"}
~~~

If the producer drops `"amount"` while older consumers still require it, deploying the producer first breaks the service. Even keeping the field name while changing its meaning from "dong" to "xu" constitutes a semantic breaking change.

### 4.1. Semantic Versioning Is a Signal, Not Proof

Version tags like MAJOR.MINOR.PATCH communicate change intent yet do not prove compatibility by themselves. A minor release might accidentally alter a schema; a major release might still serve older consumers via versioned endpoints. Release decisions must rest on contracts, test evidence, and published support policies.

## 5. Defining the Matrix Scope

Never start with every combination of every version across the whole system. First, identify:

1. **Dependency graph:** which service calls which service, and via which endpoints/events.
2. **Running versions:** current versions/digests in production, staging, canary, and supported client cohorts.
3. **Candidate versions:** new binaries slated for release, plus rollback target versions.
4. **Support policy:** current, previous active, LTS, or legacy consumer versions still in circulation.
5. **Change types:** expected breaking/non-breaking shifts, schema migrations, new events, auth, configs, or timeouts.
6. **Evidence level:** contract tests, integration tests, or E2E workflows needed per cell.
7. **Timelines:** sunset dates for dropping legacy version support after real consumers upgrade.

A matrix can assign labels:

| Status | Meaning |
|---|---|
| **PASS** | Combination ran the defined test suite and succeeded |
| **FAIL** | Combination was tested and exhibited failures requiring analysis |
| **NOT_TESTED** | No test evidence exists; never infer as PASS |
| **UNSUPPORTED** | Outside the published support policy |
| **BLOCKED** | Cannot be tested due to missing dependencies, environment, or prerequisites |
| **DEPRECATED** | Still runnable, but scheduled for end-of-support |

Technical status and support status should be independent attributes: a combination can be PASS yet UNSUPPORTED because its support window has expired.

## 6. Example Matrix Between Order and Payment

Suppose the system currently has Order 2.3, Order 2.4, and Payment 2.4, Payment 2.5. The values below are **illustrative data only**, not measurements from a real system.

<escape><table></escape>

| Order (consumer) \ Payment (provider) | Payment 2.4 | Payment 2.5 |
|---|---|---|
| Order 2.3 | PASS | PASS |
| Order 2.4 | FAIL | PASS |

Explanation under specific assumptions:

- Order 2.3 uses legacy fields and Payment 2.5 retains them, so both combinations pass tests.
- Order 2.4 requires sending/receiving a new capability Payment 2.4 lacks, so Order 2.4 + Payment 2.4 fails.
- Order 2.4 + Payment 2.5 is the new target state.

From this matrix, to deploy Order 2.4, **Payment 2.5 must be live first**, or Order 2.4 must implement backward-compatible fallback against Payment 2.4. During rolling deployments, evaluate whether requests can hit both Payment versions.

Record structure better suited for CI storage:

~~~yaml
compatibility:
  consumer:
    service: order-service
    version: "2.4"
  provider:
    service: payment-service
    version: "2.5"
  interface: "POST /payments"
  contract_revision: "payments-v3"
  test_suite: "payment-consumer-contract"
  support_policy: "active"
  result: "PASS"
  checked_commit: "example-commit-sha"
  checked_at: "example-timestamp"
~~~

This illustrates an internal compatibility catalog record. Attributes like `"checked_commit"` and `"checked_at"` must be populated by the CI system from real runs, never entered as fake values in release reports.

### 6.1. When a Two-Dimensional Table Is Insufficient

If behavior also depends on a broker, database schema, feature flag, or third service's version, a single `"Order 2.4 × Payment 2.5"` cell omits key conditions. Treat the 2D matrix as **one slice of the version space**, accompanied by metadata:

~~~text
Order:       2.4
Payment:     2.5
Inventory:   1.9
DB schema:   31
Event schema: OrderPlaced v2
Flag:        new-payment-flow = OFF
Environment: staging
~~~

Avoid adding infinite dimensions to a table until it becomes unreadable. Instead, track checks per **dependency edge**, and supplement with workflow scenarios covering select high-value multi-service combinations.

## 7. REST/HTTP Contracts: Testing Exactly What Consumers Use

Effective contract tests focus on interactions consumers actually invoke, for example:

~~~http
POST /payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-100

{
  "orderId": "order-100",
  "amount": 150000,
  "currency": "VND"
}
~~~

Expectation:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "paymentId": "payment-100",
  "status": "PAID"
}
~~~

Checks should cover:

- Request/response schemas, required fields, optional fields, and nullability.
- Fields consumers actually read; whether new producer fields are rejected.
- HTTP status codes, validation errors, auth, rate limits, and application error codes.
- Required headers, version headers, content types, and idempotency keys.
- Rules on currency units, timestamps, enums, and numeric precision.
- Timeouts, retries, duplicate requests, and repeated side effects.
- Published or committed supported API versions.

**Consumer-driven contract testing** (e.g., with Pact) lets consumers publish their interaction contracts and providers verify candidate versions satisfy them. This shines when producers and consumers release independently.

However, a provider verifier reporting PASS confirms only the interactions declared in the contract; it does not prove multi-service workflows succeed, replace operational security, or guarantee compatibility with undeclared consumer expectations.

### 7.1. Consumer Tolerance and Boundaries

Parsers may tolerate additional response fields they do not use. Conversely, silently ignoring all unknown request fields can hide typos or misconfigurations. Policies should align with data direction: permissive extension on responses/events where appropriate, while request validation still protects business rules and input integrity.

### 7.2. Don't Test Only HTTP 2xx

Suppose Payment 2.5 changes HTTP 409 to HTTP 422 for duplicate payments. JSON stays identical, yet Order 2.3 may retry only on 409. Behavioral shifts corrupt business flows. Test success paths, error paths, timeouts, retries, and error code mappings alike.

## 8. gRPC and Protocol Buffers Contracts

With gRPC, compatibility extends beyond whether messages still parse; evaluate service/method names, field numbers, types, `oneof`s, enums, streaming semantics, and error statuses.

Protobuf example:

~~~proto
syntax = "proto3";

message PaymentRequest {
  string order_id = 1;
  int64 amount_minor_units = 2;
  string currency = 3;
}
~~~

When adding a field:

~~~proto
message PaymentRequest {
  string order_id = 1;
  int64 amount_minor_units = 2;
  string currency = 3;
  string idempotency_key = 4;
}
~~~

New fields must be designed so older consumers/providers are never forced to supply previously unknown values. Specifically:

- Never reuse deleted field numbers; mark removed numbers as `"reserved"`.
- Avoid altering meanings or wire types in ways old parsers misinterpret.
- Account for proto3 default values: "absent" vs. "default value" cannot be distinguished without explicit presence tracking.
- When adding enum values, older clients must handle unknown values gracefully.
- Changing RPC methods or switching unary to streaming requires a new contract and migration plan.

Successful code generation is necessary, yet services must still be invoked across versions to verify live behavior.

## 9. Asynchronous Event Schema Compatibility

Unlike HTTP request/response, emitted events persist in topics/queues or get replayed long after producers upgrade. A new consumer may read old events; an old consumer may receive new events during rolling deployments.

Event example:

~~~json
{
  "eventId": "evt-100",
  "eventType": "OrderPlaced",
  "eventVersion": 1,
  "orderId": "order-100",
  "totalAmount": 150000
}
~~~

The producer wants to add `"currency"` and `"discountAmount"`. Clarify whether older consumers safely ignore new fields, whether new consumers handle older events missing those fields, and whether both sides agree on currency units.

### 9.1. Key Verification Directions

| Pair | Question |
|---|---|
| Old consumer + New event | Can the old consumer deserialize and process the new payload? |
| New consumer + Old event | During replay, does the new consumer understand historical schemas? |
| New producer + Schema Registry | Does the new schema pass configured compatibility modes? |
| Old producer + New consumer | Does the new consumer still accept events from un-upgraded producers? |
| Duplicate / out-of-order events | Do business outcomes remain idempotent and valid? |

Avro, JSON Schema, and Protobuf each enforce distinct compatibility rules. Schema Registries catch policy-violating structural changes, yet cannot automatically catch semantic shifts like changing currency units or enum meanings.

### 9.2. Schema Evolution and Event Versioning

For events shared across multiple parties:

1. Define explicit schemas with version/revision tracking and clear ownership.
2. Add fields with defaults or rules handling missing fields when required.
3. Maintain reader support for historical events still eligible for replay.
4. For major semantic shifts, consider a new event type/version or time-bounded dual publishing.
5. Avoid directly renaming fields used by older consumers.
6. Monitor which consumers still read old formats before removing compatibility paths.

A new topic alone does not guarantee compatibility; check routing, permissions, offsets, retention, replay, and business semantics. Bumping event version numbers also fails if consumers lack logic to handle the corresponding versions.

## 10. Databases and the Expand–Migrate–Contract Strategy

Each service typically owns its data, yet during rolling deployments, **two versions of the same service** temporarily share one database schema. Database migrations thus form another dimension of the compatibility matrix.

Example: renaming `"customer_name"` to `"display_name"`:

**Phase 1 — Expand:** add `"display_name"` while preserving `"customer_name"`, and deploy code capable of reading existing data. Do not drop the old column.

~~~sql
ALTER TABLE customers
ADD COLUMN display_name text;
~~~

**Phase 2 — Migrate:** backfill historical data; application instances gradually switch to reading the new field with fallback logic while backfill finishes. During overlap, maintain controlled write synchronization and test both binaries as needed.

~~~sql
UPDATE customers
SET display_name = customer_name
WHERE display_name IS NULL;
~~~

**Phase 3 — Contract:** only after confirming no supported instance, job, report, or consumer depends on the legacy column, drop `"customer_name"` in a subsequent release.

~~~sql
ALTER TABLE customers
DROP COLUMN customer_name;
~~~

The SQL statements above illustrate progression; real operations require versioned migrations, rerunnable backfill strategies, and lock/performance limits tuned to data scale.

Example matrix:

| Application Version | Schema 30 | Schema 31 (old + new) | Schema 32 (old dropped) |
|---|---|---|---|
| App 2.3 reads `"customer_name"` | PASS | PASS | FAIL |
| App 2.4 reads `"display_name"`, with fallback | Depends on code/migration | PASS | PASS |
| App 2.5 reads `"display_name"` only | FAIL | PASS | PASS |

These too are hypothetical results for illustration. **Binary rollbacks** must be checked against schema state: rolling back to App 2.3 after dropping the old column fails even though the old image previously ran fine.

## 11. Building Matrices via the Dependency Graph

A system of 20 services with three versions each yields $3^{20}$ global combinations if tested exhaustively—impractical and usually unnecessary.

Instead:

1. Model each service as a vertex and each API/event dependency as a directed edge.
2. For each edge, list **candidate provider/producer versions** and **consumer versions actually still requiring support**.
3. Run contract tests across meaningful pairs on each edge.
4. Construct multi-edge scenarios only for critical business journeys or high-risk changes.
5. Include boundary combinations: oldest supported version, latest version, canary, and rollback cases.
6. Record environmental conditions (feature flags, schemas, broker configs) whenever they affect outcomes.

~~~text
           +--------------------+
           | Order v2.3 / v2.4  |
           +----------+---------+
                      |
        +-------------+-------------+
        |                           |
        v                           v
 Payment v2.4 / v2.5      Inventory v1.8 / v1.9
        |
        v
 Event consumers v1.7 / v1.8
~~~

Testing direct pairs along each dependency edge validates the vast majority of declared contracts. Then pick a small workflow-focused E2E suite (order placement, cancellation, refund) to catch multi-edge coordination bugs.

### 11.1. Risk Factors for Prioritizing Combinations

Assign higher priority if a combination involves one or more of:

- Payments, balances, user data, or hard-to-reverse actions.
- Changes to required fields, enums, auth, idempotency, retries, or semantics.
- Event schema changes with many consumers, or mobile consumers unable to upgrade simultaneously.
- Risky database migrations, backfills, or rollbacks.
- Production versions handling substantial live traffic.
- Extended canary rollouts or prolonged mixed-version deployments.

If scope remains large, apply weighted **pairwise/combinatorial testing**, while keeping mandatory checks on critical dependency paths and workflows. Pairwise testing does not guarantee catching defects that trigger only when three or more versions interact simultaneously.

## 12. Designing a Test Suite for a Matrix Cell

Suppose we need to verify `"Order 2.3 as consumer of Payment 2.5"`:

**Test inputs:**
- Exact Order v2.3 artifact and Payment v2.5 artifact.
- Matching API/event contracts and versioned fixtures.
- Recorded database schema, feature flags, auth, and required dependencies.
- Isolated environment or isolated test data free from cross-test interference.

**Execution:**
1. Deploy images by selected version/digest.
2. Wait for readiness, apply authorized migrations, and seed data.
3. Exercise interactions Order 2.3 actually invokes against Payment 2.5.
4. Run success paths, validation errors, timeouts/retries, and duplicate requests where covered by the contract.
5. Assert business outcomes and side effects, not merely response shapes.
6. Collect logs/traces, verifier outputs, and artifact metadata.
7. Clean up data/environment and emit PASS, FAIL, or BLOCKED status.

**PASS criterion:** all mandatory suite assertions executed and passed against the exact declared combination. If the environment failed to boot or the full suite did not run, report BLOCKED/NOT_TESTED—never report PASS.

### 12.1. Example Test Case Declaration

~~~yaml
case_id: order-2_3__payment-2_5
edge: "order-service -> payment-service"
consumer:
  service: order-service
  version: "2.3"
provider:
  service: payment-service
  version: "2.5"
interfaces:
  - "POST /payments"
  - "GET /payments/{paymentId}"
checks:
  - consumer-contract
  - http-negative-cases
  - payment-idempotency
environment:
  database_schema: "payment-31"
  new_payment_flag: false
required_for_release: true
~~~

This is an illustrative manifest. Real pipelines must map `"checks"` to actual test suites and log deployed image digests/commits.

## 13. Automating Verification in CI/CD

A compatibility matrix is most valuable when continuously generated and verified from live running versions and Pull Request changes.

A pipeline can follow this sequence:

~~~text
Service Pull Request
        |
        v
Analyze affected endpoints/events/schemas
        |
        v
Look up supported consumer/provider versions
        |
        v
Generate cells to verify for related dependencies
        |
        +--> Static/OpenAPI/Protobuf/Schema diff
        |
        +--> Consumer-driven contract verification
        |
        +--> Integration tests with real artifacts/versions
        |
        +--> Critical E2E workflows when needed
        |
        v
Record matrix PASS / FAIL / NOT_TESTED / BLOCKED
        |
        v
Evaluate release policy and approve release
        |
        v
Canary / rolling deploy + telemetry + rollback guard
~~~

### 13.1. PR Gate

When a service modifies a contract, CI should:

1. Check for breaking changes in OpenAPI/Protobuf/schemas per rules.
2. Fetch contracts for still-supported consumers.
3. Run provider verification against the candidate artifact.
4. Test high-risk combinations with real versions and isolated data.
5. Block merge/release if any **required** cell turns FAIL or BLOCKED per policy.

Never treat NOT_TESTED as PASS, nor blindly block every change over an UNSUPPORTED combination. Release policies must spell out support boundaries and blocking criteria.

### 13.2. Pre-Production Gate

In staging or ephemeral PR environments, stand up realistic mixed-version combinations:

- New producer + legacy consumer currently in production.
- Legacy producer + new consumer if the consumer deploys first.
- Old and new application binaries sharing an expanded database.
- Feature flags ON/OFF when they alter communication contracts.
- Rollback cases after schemas or events have been written by the new version.

Use image digests rather than mutable tags to reproduce the exact tested artifacts.

### 13.3. Release Gate and Runtime

Before production rollout, verify the target service holds compatible paths with active versions. During canary, watch **live interaction metrics**: 4xx/5xx by endpoint, gRPC statuses, deserialization failures, consumer lag, business rejections, retry volumes, event dead-letters, and latency. High call counts alone prove nothing if business side effects are wrong.

Canaries can traverse multiple provider versions; unless traffic routing guarantees pinning to a specific version, tests and rollouts must account for every provider version capable of receiving requests.

## 14. Example Matrix-Driven Deployment Strategy

Returning to the illustrative matrix:

| | Payment 2.4 | Payment 2.5 |
|---|---|---|
| Order 2.3 | PASS | PASS |
| Order 2.4 | FAIL | PASS |

**Permitted sequence under these assumptions:**

1. Payment 2.4 + Order 2.3 are running.
2. Canary deploy Payment 2.5; Order 2.3 is compatible with both Payment versions.
3. Complete Payment 2.5 rollout and confirm Payment 2.4 receives zero traffic.
4. Canary deploy then roll out Order 2.4.
5. Retain rollback capability Order 2.4 → 2.3 because Order 2.3 remains compatible with Payment 2.5.

**Hazardous sequence:** deploying Order 2.4 while Payment 2.4 still serves requests hits the FAIL cell. If Order must deploy first, update Order 2.4 with fallback compatibility and re-verify the pair.

### 14.1. Rollback Is a Row in the Matrix

Rollback is more than booting an older image. Ask:

- Can the old binary read the migrated schema?
- Can the old binary decode event payloads emitted by the new version?
- Did an enabled feature flag write data in a new format?
- Do contracts between the rolled-back service and other services still PASS?
- Were irreversible side effects (payments, emails, warehouse commands) triggered?

Once a migration destroys data or drops old schemas, binary rollback may be impossible. Switch to a roll-forward strategy or a tested data recovery procedure.

## 15. Managing Breaking Changes via Transition Versions

If an API must rename `"amount"` to `"minorUnits"`, apply a transition strategy:

**Phase A — Expand contract:** provider accepts and/or emits both legacy and new formats under clear conversion rules. New consumers can read both formats when needed. Never silently pick between two conflicting fields; specify precedence and validation.

**Phase B — Migrate consumers:** consumers adopt the new contract one by one, re-verifying matrix cells after each migration. Measure legacy contract usage via telemetry.

**Phase C — Contract old path:** retire the legacy field/endpoint only once supported consumers no longer depend on it, the deprecation date has passed, and tests confirm the new path works.

Multi-team transition example:

~~~text
Provider v2.5: accept old + new formats
       |
       +--> Consumer A v1.8: uses old, PASS
       +--> Consumer B v2.0: uses new, PASS
       +--> Consumer C v1.2: still on old, needs migration
       |
Provider v3.0: remove old only after policy allows
~~~

This phase often spans multiple releases. Time the removal of compatibility code using live consumer telemetry and support commitments—never merely because "a new version exists."

## 16. Storing Results and Evidence

A matrix is only trustworthy when every cell is traceable:

| Field | Meaning |
|---|---|
| Consumer / provider ID | Service names, interface, and call direction |
| Consumer version/digest | Tested artifact |
| Provider version/digest | Tested artifact |
| Contract/schema revision | OpenAPI, event schema, or proto revision |
| Test suite and revision | Suite executed and test commit |
| Environment fingerprint | Relevant DB schema, flags, and dependency versions |
| Result | PASS / FAIL / BLOCKED / NOT_TESTED |
| Support status | SUPPORTED / DEPRECATED / UNSUPPORTED |
| Evidence | Links to CI run, logs, traces, contract verification |
| Checked at | Execution timestamp; indicates freshness |
| Owner | Team owning the contract and triage |

Store live deployment metadata (deployment manifests, image digests, service discovery versions) to compare **running versions** against **tested versions**. A PASS result for one digest never transfers automatically to a different digest even under the same tag.

The matrix can live in a contract repository, CI reports, or an internal registry. To prevent drift, maintain a single source of truth for active versions and strict permissions on who can change support statuses.

## 17. Evaluating Matrix Coverage

Rather than merely counting PASS cells, measure the exact guarantees needed:

- **Active-edge coverage:** how many dependencies between active/candidate versions are verified.
- **Required-combination coverage:** how many policy-mandated combinations have PASS status.
- **Contract coverage:** which endpoints, message types, and error paths have consumer tests.
- **Rollout coverage:** which rolling, canary, mixed-version, and rollback phases have evidence.
- **Schema transition coverage:** which app/schema pairs still require support.
- **Evidence freshness:** whether tests ran on the latest artifact/contract or have gone stale.
- **Production compatibility escapes:** live incidents fed back into pipeline test cases.

For example, if 8 required combinations exist with 7 PASS and 1 NOT_TESTED, report 7/8 required combinations verified; never label it "100% compatible" simply because all executed tests passed.

## 18. Common Mistakes

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Testing only latest + latest | Misses legacy consumers, rolling deploys, and rollbacks | Test active versions + candidate |
| Relying solely on SemVer | Version labels do not verify behavior | Use contract tests with concrete evidence |
| Treating schema diff PASS as sufficient | Misses semantics, retries, and side effects | Add behavioral integration tests |
| Treating NOT_TESTED as PASS | Releases made with blind spots | Track distinct states and explicit policies |
| Testing all global combinations | CI slows down; tests impossible combinations | Dependency graph + risk-based selection |
| Testing only success responses | Status mappings, auth, and idempotency bugs escape | Test errors, timeouts, and duplicates |
| Dropping legacy fields immediately | Un-upgraded consumers break | Expand–Migrate–Contract |
| Omitting image digests | Cannot reproduce exact tested artifacts | Store versions/digests, schemas, and test revisions |
| Ignoring old events in brokers | New consumers fail on replay | Test new readers + historical events |
| Forgetting database versions | Binary rollback does not restore storage contracts | Track app × schema matrix |
| Failing to update version inventory | Matrix diverges from production | Sync from deployment telemetry |
| Sharing unisolated E2E data | Flaky results and ambiguous root causes | RUN_IDs, isolated fixtures, cleanup |

## 19. Practical Exercise: Building a Matrix for an API Change

**Hypothetical scenario:** Shipping Service v1.4 returns:

~~~json
{
  "shipmentId": "s-100",
  "status": "DELIVERED"
}
~~~

The team prepares Shipping v1.5 adding enum status `"RETURNED"` and optional field `"deliveredAt"`. Three consumers exist: Order v2.1, Order v2.2, and Customer Portal v1.0.

Tasks:

1. List which consumers read `"status"` and which strictly parse enums.
2. Record actual supported versions and define each consumer's contract.
3. Build a consumer version × Shipping v1.4/v1.5 matrix.
4. Create test payloads for legacy statuses, `"RETURNED"`, and responses missing `"deliveredAt"`.
5. Run consumer contract verification against Shipping v1.5.
6. If older consumers fail on `"RETURNED"`, define the rollout strategy: upgrade consumers, intentional compatibility mapping, or versioned APIs.
7. Run mixed-version tests covering rolling/canary windows and evaluate rollback.
8. Record PASS/FAIL/NOT_TESTED with commits, digests, schema revisions, and evidence links.

**Thought question:** Adding an enum value is structurally "additive," so why can it still break consumers? Because consumer code may use exhaustive switch statements or strict enum deserializers; even if JSON parses, business behavior can still fail.

## 20. Pre-Release Checklist for Cross-Service Changes

- [ ] Dependency edges and interaction directions are listed.
- [ ] Inventory of production/canary/rollback versions still within support policy is up to date.
- [ ] Contract/schema revisions, owners, and change descriptions are documented.
- [ ] Impacted fields, enums, routes, status codes, semantics, auth, timeouts, and retries are classified.
- [ ] Provider verification ran against all supported consumer contracts.
- [ ] New events tested with old consumers and historical events tested with new consumers where messaging exists.
- [ ] Old/new app binaries tested against database schemas across all rollout phases.
- [ ] All required cells verified; no FAIL/BLOCKED bypassed arbitrarily.
- [ ] Deployment sequence selected based on matrix outcomes.
- [ ] Rollback capability verified, with contingency plans where rollback is impossible.
- [ ] Artifact digests, test evidence, timestamps, and environment conditions saved.
- [ ] Canary error monitoring and stop/recovery thresholds configured.
- [ ] Legacy retirement dates agreed upon based on deprecation policy and actual consumer adoption.

## 21. Conclusion

In Microservices, version compatibility is a property of **a specific interaction between specific artifacts under specific operational conditions**, not an absolute trait of a single service. Compatibility matrices turn release assumptions into testable combinations: which consumer, which provider, which contract, which database/event schema, and where the PASS evidence lives.

Sustainable practice means testing along the dependency graph, keeping edge contract tests fast, adding integration/E2E checks for vital workflows, linking the matrix to Expand–Migrate–Contract and rollout ordering, and syncing results with live deployed versions. This gives teams the technical foundation to release independently while controlling mixed-version risk.
