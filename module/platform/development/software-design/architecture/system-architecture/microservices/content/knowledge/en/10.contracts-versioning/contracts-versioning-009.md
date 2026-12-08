# Automated Contract Testing in the Release Pipeline

In a microservices architecture, a tiny change in an API, event, message, or schema can break running production consumers—or worse, let them keep running while misinterpreting data. **Automated contract testing** embeds integration commitments between components into test suites and CI/CD pipelines to catch incompatible changes **before deploying or enabling new behavior**.

The goal is not forcing every service to upgrade together. The goal is letting producers/providers and consumers deploy at their own pace while versions that can meet in production remain compatible in **structure, meaning, and behavior**.

This lesson covers building a workflow from identifying contract owners, authoring tests, verifying consumer–provider pairs, tracking deployed versions, gating releases, and verifying post-deploy. Running examples span Ordering, Pricing, Inventory, Payments, and Notifications. Tools like Pact, Spring Cloud Contract, OpenAPI/AsyncAPI, and schema registries are introduced by role; exact commands depend on installed project versions.

## 1. What Is an Integration Contract?

A contract specifies what two components can rely on when communicating. It is neither just a schema file nor merely an HTTP mock.

A useful contract can contain:

- **Endpoints, methods, status codes**, and REST or RPC request/response formats.
- **Fields and data types:** required/optional, nullable, enums, date formats, currency units, numeric bounds.
- **Business semantics:** does `PAID` mean authorized or captured? Is amount pre- or post-discount?
- **Error contracts:** what semantics govern validation, conflict, quota, not-found, and timeout errors?
- **Authentication/authorization:** who may call the endpoint or publish/consume destinations?
- **Processing characteristics:** idempotency, pagination, ordering, correlation IDs, expiration times.
- **Message/event contracts:** event names, `schemaVersion`, topics, keys, fields, and emission timing.
- **Version compatibility:** which old producer/consumer versions remain supported and for how long?
- **Relevant non-functional bounds:** timeouts, message sizes, rate limits, and retention if consumers rely on them.

Example Pricing quote response:

~~~json
{
  "sku": "A100",
  "price": {
    "amountMinor": 159900,
    "currency": "VND"
  },
  "quoteVersion": "pv-32",
  "validUntil": "2026-11-12T10:00:00Z"
}
~~~

Ordering might commit to needing only `sku`, `price.amountMinor`, and `price.currency`. If Pricing changes `amountMinor` from an integer to a string with a currency symbol, old consumers break. If Pricing keeps the type yet shifts meaning to pre-discount price, the contract still breaks **semantically** even though schema diff tools detect nothing.

## 2. Distinguishing Test Types

| Test Type | Primary Question | Coverage / Limitation |
| --- | --- | --- |
| Unit test | Is logic inside one module correct? | Does not prove provider and consumer share contract understanding |
| Schema validation | Do payloads conform to JSON Schema, OpenAPI, Avro/Protobuf? | Catches types/fields; does not prove semantics |
| Consumer contract test | Which requests/responses or messages does the consumer expect? | Produces shareable expectations; does not prove the real provider satisfies them |
| Provider verification | Does the current provider implementation satisfy supported consumer expectations? | Proven against test configs, not every production condition |
| Compatibility/diff check | Does the new contract break the previous version? | Analyzes structural diffs; needs supplemental behavioral checks |
| Integration test | Do real components, serialization, auth, DBs, and brokers work together? | Heavier on resources; requires environments and test data |
| End-to-end test | Do cross-service business flows work properly? | Vital for core journeys, yet slower and harder to diagnose |
| Post-deploy synthetic/smoke | Does the deployed build actually serve properly in the target environment? | Catches config/ops issues; does not replace contract tests |

An effective pipeline combines these layers. **Mocked consumer tests prove only that the consumer runs against a mock; provider verification connects those expectations to the real implementation.** Conversely, running E2E tests solely across all-newest versions misses bugs affecting legacy consumers still live in production.

## 3. Who Owns Contracts and Who Verifies Them?

In REST:

- **Provider** is the service exposing the API, e.g., Pricing.
- **Consumer** is the service calling the API, e.g., Ordering.
- **Contract ownership** must be organizationally clear: the provider owns publishing public APIs and change policies; consumers own describing what they actually use.
- **Contract Registry/Broker** stores contract versions, verification results, and deployed environment states, if using a supporting platform.
- **CI/CD** evaluates results and decides whether artifacts advance to the next environment.

In event-driven systems:

- **Producer** owns the event facts and schema, e.g., Inventory emitting `StockReserved`.
- **Consumer** is the service reading events, e.g., the Ordering workflow.
- **Schema registry** can enforce structural schema compatibility per subject and policy, though it does not replace producer/consumer integration tests.
- **Message broker** transports messages; do not confuse it with a Pact Broker used for storing contracts and verification results.

One service can simultaneously consume API A and produce event B. It must run tests for both sides matching its responsibilities.

## 4. Which Version Combinations Must Be Protected?

Suppose production currently runs:

- Pricing v1 in production.
- Ordering v1 in production.

Teams build Pricing v2 and Ordering v2. During rolling deployments, canaries, multi-region rollouts, or rollbacks, these pairs can occur:

| Consumer / Provider | Pricing v1 | Pricing v2 |
| --- | --- | --- |
| Ordering v1 | Currently running | **Must be compatible** when deploying Pricing v2 first |
| Ordering v2 | **Must be compatible** if Ordering v2 deploys first / Pricing rolls back | Target state |

A test proving "Ordering v2 works with Pricing v2" tests only the bottom-right cell. Independent releasability requires every cell that can coexist under the rollout strategy to operate safely. You do not have to support all versions forever; specify **compatibility windows** and deprecation schedules.

Breaking change example:

~~~json
// Pricing v1
{
  "sku": "A100",
  "amountMinor": 159900,
  "currency": "VND"
}
~~~

~~~json
// Pricing v2 if swapped immediately
{
  "sku": "A100",
  "price": { "amountMinor": 159900, "currency": "VND" }
}
~~~

Ordering v1 may read only top-level `amountMinor` and fail if Pricing v2 drops that field. A safer transition follows **expand → migrate → contract**:

1. Pricing adds `price` while **retaining the old field** during transition.
2. Ordering v2 learns to read `price`, falling back to old fields if hitting older Pricing builds.
3. CI confirms Ordering v1 and v2 are compatible with all reachable Pricing builds.
4. Monitor remaining old-contract consumers; announce deprecation.
5. Remove legacy `amountMinor` only after the support window expires and no consumers depend on it.

Automated contract testing supplies evidence for gating each phase rather than guessing all services upgraded.

## 5. Designing a Contract Inventory

Before authoring tests, inventory **the communication paths that actually exist**.

| Contract | Provider/Producer | Consumer | Transport | Core Data | Version Policy |
| --- | --- | --- | --- | --- | --- |
| `GetPriceQuote` | Pricing | Ordering, Checkout | REST | `sku`, `amountMinor`, `currency` | Support v1 until consumers migrate |
| `ReserveStock` | Inventory | Ordering workflow | Async command | `commandId`, `sku`, `quantity` | Schema version + idempotency |
| `StockReserved` | Inventory | Ordering, Analytics | Event | `eventId`, `orderId`, `reservationId` | Additive fields, retention |
| `AuthorizePayment` | Payments | Ordering workflow | REST/async command | `paymentId`, `amount`, `currency` | Backward-compatible |
| `PaymentAuthorized` | Payments | Ordering, Ledger | Event | `paymentId`, `status`, `occurredAt` | Immutable financial semantics |
| `CustomerUpdated` | Customer | Marketing, Reporting | Event | `customerId`, `version`, `fields` | Sensitive data rules |

Each contract should record:

- Canonical name, semantic description, and owner.
- Link to OpenAPI, Proto, AsyncAPI, or schema source of truth.
- Active consumers and relevant environments/versions.
- Breaking change, deprecation, and compatibility window rules.
- Automated tests and verification artifacts.
- Contact points for contract breaks.
- Rollout, rollback, and recovery plans while legacy consumers exist.

Do not discover consumers solely by searching current source code. Account for batch jobs, mobile clients, partners, cron tasks, temporarily offline consumers, and old records still in queues/brokers.

## 6. Consumer-Driven Contract Testing (CDC)

In CDC, **consumers express the interactions they actually need**, and providers verify their implementations against supported expectations. Pact is a representative tool; some teams use Spring Cloud Contract or custom contract publishing workflows.

Example of Ordering consuming Pricing:

~~~text
Consumer: Ordering
Provider: Pricing
Interaction: Get quote for known SKU

Given: SKU A100 has a valid price quote
When:
  GET /v1/prices/A100?currency=VND
Then:
  status = 200
  body.sku = "A100"
  body.amountMinor is non-negative integer
  body.currency = "VND"
~~~

The consumer test runs against a mock provider matching the contract, verifying the Ordering client constructs the right request and handles the response properly.

Next, provider Pricing pulls the contract artifact, sets up matching provider states, and runs verification:

~~~text
Ordering contract test
  -> generates contract artifact
  -> publishes contract version to registry

Pricing verification
  -> fetches supported consumer contracts
  -> sets up provider state
  -> sends request to real Pricing implementation
  -> compares response/status/headers/body against contract
  -> publishes verification result
~~~

Key points:

1. **A consumer contract is not the full API schema.** It captures interactions the consumer cares about.
2. **Provider verification must not run against a mock of the provider itself.** Tests must hit the real implementation with deterministic fixtures/test data.
3. **Provider states** must be isolated and deterministic—never live secrets or shared mutable production databases.
4. **Results must tie to artifact versions** of provider and consumer. A passing run on an old branch does not prove a new commit is safe.
5. **Consumers absent from the registry are not automatically protected.** Maintain onboarding, inventory, and orphan-contract cleanup policies.
6. Good contract tests do not force services to deploy together; they provide evidence for independent deploys.

## 7. Provider-Driven / OpenAPI-First

Another model has the provider publish standardized OpenAPI/Proto specs while consumers generate clients or test against them. CI diffs new contracts against released versions to catch breaking changes.

Example OpenAPI snippet:

~~~yaml
openapi: 3.0.3
info:
  title: Pricing API
  version: 1.0.0
paths:
  /v1/prices/{sku}:
    get:
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Price quote
          content:
            application/json:
              schema:
                type: object
                required: [sku, amountMinor, currency]
                properties:
                  sku:
                    type: string
                  amountMinor:
                    type: integer
                    format: int64
                    minimum: 0
                  currency:
                    type: string
                    enum: [VND, USD]
~~~

Changes requiring vigilance:

| Change | Risk to Old Consumers |
| --- | --- |
| Remove endpoint or change HTTP method | Clients get `404`/`405` |
| Rename path or required query parameter | Old requests fail validation |
| Add required request field | Old clients rejected |
| Remove used response field | Old consumers fail parsing / lose data |
| Change integer to string/object | Serializers/logic break |
| Tighten input enum/format/range | Previously valid requests rejected |
| Add new response enum value | Consumers may crash on exhaustive switches |
| Change error code or error response semantics | Retries and UI handling break |
| Change currency unit or status semantics | Risk of wrong processing despite valid schema |
| Abruptly lower timeouts/limits | Runtime failures even though OpenAPI stays valid |

A schema diff tool can miss shifts in **meaning** or compatibility breaks where consumers handle enums unexpectedly. Supplement with behavioral/contract tests asserting real values and invariants—especially for money, stock, permissions, and state transitions.

## 8. Contract Testing Asynchronous Events and Messages

Request–response APIs are not the only contracts. In event-driven flows, producers emit schemas while consumers process messages after producer commits.

Example `StockReserved` v1 event:

~~~json
{
  "eventId": "evt-9001",
  "eventType": "StockReserved",
  "schemaVersion": 1,
  "orderId": "ord-1001",
  "sku": "A100",
  "quantity": 2,
  "occurredAt": "2026-11-11T09:00:00Z"
}
~~~

An event contract test should verify:

- Event type, version, and required fields match?
- `quantity` is positive integer with documented units and semantics?
- Producer emits `StockReserved` **only after reservation commit**?
- Old consumers decode events from the new producer within the support window?
- New consumers decode legacy messages still in brokers/queues/DLQs?
- `eventId` or business keys exist for deduplication and `aggregateVersion` where ordering matters?
- Field meaning changes could misdirect consumers even without parser errors?
- Duplicate, delayed, missing, or out-of-order events are handled safely?

Schema registries for Avro/Protobuf/JSON Schema enforce compatibility policies. AsyncAPI documents channels/messages and producer/consumer relationships for docs and check setup. However, **a valid schema does not prove a business fact is true**. Tests must cover both producer and consumer behavior.

### 8.1. Backward, Forward, and Full Compatibility

Concepts depend on schema format and tool reader/writer mechanics:

- **Backward compatibility** emphasizes *new consumers/readers* reading data written under old schemas.
- **Forward compatibility** emphasizes *old consumers/readers* reading data written under new schemas.
- **Full compatibility** combines both directions per platform definition.
- **Transitive** variants check against multiple prior schema versions rather than only the immediate predecessor.

When rolling out a new producer alongside old consumers, test **old consumer reading new producer**. When new consumers may replay old events, test **new consumer reading old schemas**.

Policy names do not substitute for verifying with real serializers. Across Protobuf/Avro/JSON Schema and tools, rules for required additions, defaults, enums, nulls, and field names vary. Test with real sample payloads across all supported versions.

### 8.2. Additive Changes Can Still Break Semantics

If Inventory adds an optional `warehouseId`, old parsers can ignore it. Yet if Ordering needs the specific warehouse to decide Shipping, ignoring `warehouseId` can ship from the wrong warehouse. Contracts must document **field meanings and obligation conditions**, not merely whether JSON parses.

For major shifts, consider new versions or new events with dual-read/dual-publish phases. When emitting the same fact in both v1 and v2, use shared identity or deduplication rules so consumers do not double-execute side effects.

## 9. Version Matrices and Deployment Environments

Verification results must attach to **identifiable versions**, typically a commit SHA or artifact digest—never just a `latest` tag.

Track:

- Consumer versions running in dev/staging/production.
- Provider versions running in each environment.
- Which consumer version published which contract artifact.
- Which provider version verified which contract, with what outcome.
- Deployment and release history per environment.
- Legacy versions still supported for mobile/partners, queue retention, or rollback windows.

Before deploying Pricing commit `P-42` to production, the release gate must ask: **is `P-42` compatible with Ordering and all other consumers currently running or deploying to production?**

Before deploying Ordering commit `O-21`, it must ask: **can `O-21` interact safely with the currently running Pricing version?**

CDC platforms can provide capabilities like "can-I-deploy" built on verification matrices and environment records. Without such a tool, teams can implement equivalent policy gates using artifact registries and CI metadata, avoiding gates tied solely to a `latest` branch.

### 9.1. Matrix Example

| Consumer Version | Provider Version | Verification | Meaning |
| --- | --- | --- | --- |
| Ordering `O-20` | Pricing `P-40` | `PASS` | Currently running pair |
| Ordering `O-20` | Pricing `P-42` | `PASS` | Safe to roll out new Pricing |
| Ordering `O-21` | Pricing `P-40` | `PASS` | Safe to roll out Ordering first |
| Ordering `O-21` | Pricing `P-42` | `PASS` | Target pair |
| Checkout `C-10` | Pricing `P-42` | `FAIL` | Cannot deploy `P-42` while `C-10` remains supported |
| Unrecognized partner API client | Pricing `P-42` | `UNKNOWN` | Needs scope review / additional verification path |

**`UNKNOWN` must never default to `PASS`.** On critical paths, missing verification should block or require time-bound risk acceptance signed off by an approver. Equally, avoid configuring gates that demand unrelated repositories test a provider they do not even use.

## 10. Proposed CI/CD Flow

Separate checks by authoring time vs. deployment time.

~~~text
CHANGE / PULL REQUEST
   |
   +-- lint OpenAPI/AsyncAPI/schemas
   +-- unit tests and compile
   +-- consumer contract tests -> publish contract artifact
   +-- provider verifies relevant consumer contracts
   +-- schema compatibility diff against supported versions
   +-- static security checks / dependency checks
   |
   v
BUILD VERSIONED ARTIFACT
   |
   +-- publish immutable image/package
   +-- record contract hash and verification metadata
   |
   v
PRE-DEPLOYMENT RELEASE GATE
   |
   +-- identify active consumers/providers in target env
   +-- evaluate compatibility matrix against candidate version
   +-- verify migrations, feature flags, rollback window
   |
   v
DEPLOY CANARY / ROLLING UPDATE
   |
   +-- smoke test API/broker/auth/config
   +-- measure runtime contract errors and consumer lag
   +-- decide to advance, toggle flag off, or roll back
   |
   v
RECORD DEPLOYMENT
   |
   +-- record artifact digest/version in registry
   +-- preserve version history for accurate future gates
~~~

**Note:** a system running only PR unit tests and staging smoke tests lacks true automated contract testing if it omits provider verification and compatibility decisions against live supported versions.

## 11. Testing on Consumer Pull Requests

When Ordering changes code calling Pricing:

1. Run unit tests to verify internal behavior.
2. Run consumer contract tests covering Pricing interactions Ordering actually uses.
3. Generate contract artifacts tied to Ordering's commit/version.
4. Publish contracts to the registry with proper branch/tag/environment metadata.
5. Run provider verification against supported provider versions or trigger Pricing's verification workflow to see if the new contract is satisfied.
6. If Ordering needs a new field not yet in production Pricing, build fallbacks, feature flags, or phased rollouts—never treat mocked consumer `PASS` as proof of safe deployment.
7. Report verification status back to the PR so reviewers see required breaking changes.

A consumer test must validate **both the generated request and the response-parsing logic**, not just snapshot JSON responses.

Example description:

~~~text
Ordering calls GET /v1/prices/A100?currency=VND
Pricing is expected to return:
  200 OK
  sku: A100
  amountMinor: integer >= 0
  currency: VND

Ordering must:
  - interpret amountMinor strictly as minor units
  - not treat a timeout as price = 0
  - handle 404/409/5xx per contract
~~~

The provider verifies interactions published by the consumer. If a contract allows `price: null` when business rules forbid it, fix the contract first rather than making consumers "flexible" enough to accept unsafe data.

## 12. Testing on Provider Pull Requests

When Pricing modifies its implementation:

1. Run static schema diffs against published contracts.
2. Fetch supported consumer contracts, including older versions still live in production.
3. Set up deterministic, isolated provider states using non-production test data.
4. Verify the real provider implementation against each interaction.
5. Publish verification results linked to the exact candidate commit/image.
6. Check behavioral expectations absent from OpenAPI: meanings of `amount`, `currency`, `status`, and exceptions.
7. If failing, block merge/release per policy or establish an intentional compatibility phase.
8. For external consumers lacking CDC contracts, apply public API compatibility policies and representative client smoke tests.

Provider verification must not check only the consumer's latest `main` branch. Live running consumers may be older and are what dictate rollout safety.

## 13. Java Provider Test Example

To illustrate the mindset, an HTTP test using JUnit and REST Assured can check provider constraints. The snippet assumes the test environment runs Pricing API on port `8080`; project dependencies and setup must be configured accordingly.

~~~java
import static io.restassured.RestAssured.given;
import static org.hamcrest.Matchers.*;

import org.junit.jupiter.api.Test;

class PricingContractSmokeTest {

    @Test
    void knownSkuProvidesRequiredFields() {
        given()
            .port(8080)
            .queryParam("currency", "VND")
        .when()
            .get("/v1/prices/{sku}", "A100")
        .then()
            .statusCode(200)
            .body("sku", equalTo("A100"))
            .body("amountMinor", anInstanceOf(Number.class))
            .body("amountMinor", greaterThanOrEqualTo(0))
            .body("currency", equalTo("VND"));
    }
}
~~~

This test checks one provider behavior in a test environment, yet **does not constitute full CDC** without consumer expectation artifacts and version matrices. In real systems, `A100` fixtures/provider state must be seeded deterministically.

For security contracts, include missing tokens, under-privileged tokens, and expired tokens—not just the happy path of an all-powerful user.

## 14. Event Contract Sample and Consumer Testing

Example `OrderPlaced` message:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "aggregateId": "ord-1001",
  "aggregateVersion": 1,
  "occurredAt": "2026-11-11T09:21:15Z",
  "payload": {
    "orderId": "ord-1001",
    "totalMinor": 159900,
    "currency": "VND"
  }
}
~~~

Consumer Notifications may need only `orderId` and `eventId` to enqueue an email, whereas Analytics needs `totalMinor` and `currency` for reporting. Never force Notifications to depend on every internal Order field.

Test groups:

- **Schema:** `eventId`, `eventType`, `schemaVersion`, `payload.orderId` match expected types.
- **Consumer decoding:** adding optional fields does not crash old parsers if the contract promises ignoring unknown fields.
- **Semantic:** `totalMinor` keeps its published meaning; negatives are invalid if business rules require non-negative.
- **Delivery:** receiving the same `eventId` twice does not enqueue two emails.
- **Ordering:** older event versions do not overwrite newer state.
- **Retention/replay:** new consumers decode supported legacy events.
- **Producer timing:** `OrderPlaced` is emitted only after the Order-creation transaction commits.

When old and new consumer versions run together during rolling updates, test against payloads from both old and new producers. Never assume a schema registry verifies idempotency or business fact commit timing.

## 15. Release Gate: Conditions Permitting Deployment

A solid gate has **explicit inputs, clear statuses, and deterministic actions**.

Inputs:

- Candidate artifact with digest/commit SHA.
- List of contracts provided or consumed by the candidate.
- Target environment: staging, production, or specific region.
- Active version inventory of related consumers/providers.
- Latest verification results and schema compatibility statuses per version.
- Support window policy and exception/risk acceptances.

Possible outputs:

| Gate Status | Meaning | Action |
| --- | --- | --- |
| `PASS` | All required version pairs have compatibility evidence | Proceed to next step |
| `FAIL` | Breaking change or test violates contract | Block release; fix or switch to multi-phase migration |
| `UNKNOWN` | Missing required mapping/version/verification | Block critical flows; triage missing data |
| `WAIVED` | Time-bound exception approved with mitigation plan | Allow per policy; record audit |
| `NOT_APPLICABLE` | Artifact participates in no contracts within gate scope | Do not create false blocks |

Never let `FAIL` become `PASS` just because a suite was skipped, timed out, or the registry was unreachable. **A skipped test is not a passed test.** Transient infrastructure issues like temporary registry errors can be retried within budget and then reported as `UNKNOWN` with reasons.

### 15.1. Risk-Based Prioritization Policy

For Payments or inventory workflows, missing contract verification can be a hard block. For low-impact internal analytics, the organization might allow canary rollout with an assigned owner and rollback plan. Write policies down beforehand rather than improvising under deadline pressure.

Transparency is key: who granted the waiver, why, for which environment, until when, and who owns restoring coverage.

## 16. Skeleton Pipeline Example

The syntax below is an **illustrative workflow skeleton**, not a drop-in runnable pipeline file. Exact commands vary by build tool, Pact CLI/provider plugin, registry, broker, and CI system.

~~~yaml
stages:
  - validate
  - contract
  - build
  - release-gate
  - deploy
  - verify

validate:
  script:
    - ./gradlew test
    - ./scripts/lint-api-schema.sh
    - ./scripts/check-api-compatibility.sh

contract:
  script:
    - ./gradlew contractTest
    - ./scripts/publish-contract-artifacts.sh
    - ./scripts/verify-provider-contracts.sh
    - ./scripts/publish-verification-results.sh

build:
  script:
    - ./scripts/build-versioned-artifact.sh

release-gate:
  script:
    - ./scripts/can-deploy-to-target-environment.sh

deploy:
  script:
    - ./scripts/deploy-canary.sh

verify:
  script:
    - ./scripts/smoke-and-observe.sh
    - ./scripts/record-successful-deployment.sh
~~~

Separating stages simplifies diagnosis:

- `validate` fails: structural bugs, lint, unit tests.
- `contract` fails: provider no longer satisfies an interaction, event break, or incompatible migration.
- `release-gate` fails: candidate lacks compatibility proof against versions in target environment.
- `deploy` fails: config, secret, networking, artifact, or resource errors.
- `verify` fails: live runtime contract violations or bad metrics despite earlier tests passing.

Never bind release gates to `latest main` instead of the built artifact. Avoid verifying commit A in PRs while deploying artifact B.

## 17. Using Pact Broker or an Equivalent Registry

A CDC workflow typically stores:

1. Consumer contracts published by version/branch.
2. Provider verification results per provider version.
3. Deployment/release records for versions in each environment.
4. `can-deploy` decisions for a candidate and target environment.

**Illustrative commands** (flags may vary by Pact CLI version):

~~~bash
# Consumer publishes contract tied to build version
pact-broker publish ./pacts --consumer-app-version "$GIT_SHA"

# Before deployment, verify candidate compatibility
# against applications running in target environment.
pact-broker can-i-deploy \
  --pacticipant pricing \
  --version "$GIT_SHA" \
  --to-environment production

# After successful deployment, record the actual deployed version.
pact-broker record-deployment \
  --pacticipant pricing \
  --version "$GIT_SHA" \
  --environment production
~~~

These commands **do not replace** configuring provider verification and publishing results. A registry unaware of running consumer versions cannot compute the target matrix. Configure authentication/permissions, stable version naming, and deployment recording on success.

If not using Pact Broker, apply the same pattern with contract artifacts in an artifact registry, environment manifests, and matrix-checking jobs—ensuring verification results retain provenance.

### 17.1. Check by Environment, Not Just by Branch

Production may still run a consumer from a release three weeks ago even though `main` moved on. Contracts needing protection are those of **live running and supported consumers**. Staging and production may also hold different versions during rollouts.

CI can check candidates against versions "currently active or pending deploy" rather than every historical commit. Proper scope must include rollback windows and deployment regions if they interact.

## 18. Database/Schema Compatibility Checks Are Part of Release Safety

Cross-service contract tests do not protect database migrations automatically. If two services touch the `Orders` table or old and new app builds share one schema, releases can break even while OpenAPI stays compatible.

Example adding `shippingCountryCode`:

~~~sql
-- Expand: add new column without dropping old column yet
ALTER TABLE orders
ADD COLUMN shipping_country_code VARCHAR(2) NULL;

-- Migrate/backfill: run in checkpointed batches
-- Contract: drop old column only once no old consumers/code remain
~~~

Recommended checks:

- Migrations run cleanly on representative target-environment schemas.
- Old applications still work after expand migrations.
- New applications read old data or have fallbacks/backfills.
- Dual-writes (if used) do not diverge or have reconciliation mechanisms.
- Never drop/rename columns still used by running code.
- Does rolled-back code handle rows written by the new version?
- Long migrations avoid table locks causing downtime past SLA.

Test across **old app/new schema**, **new app/old schema (when rollout requires)**, and **new app/new schema**. Risky migrations still need dedicated plans and approved operational steps.

## 19. Distinguishing Syntactic vs. Business-Semantic Breaking Changes

Diff tools catch changed field types, removed endpoints, required properties, Protobuf field numbers, etc. Yet many damaging bugs preserve data shape:

- Pricing keeps `amountMinor` yet shifts meaning from final price to pre-discount price.
- Payments keeps status `PAID` yet means authorized only, not captured.
- Inventory still emits `StockReserved` without preserving prior reservation expiration guarantees.
- API still returns `200` with `total` yet alters rounding mode, changing totals.
- Error responses remain `409` while clients are told to retry infinitely.
- Event remains `CustomerDeleted` yet only marks inactive.
- Timestamp timezone leaves UTC while schema `string date-time` stays unchanged.

Guard against these with **behavioral examples**, property tests, and invariant tests in contracts. Use meaningful fixtures (discounted orders, rounding, expirations, permissions, concurrent conflicts), not empty happy-path stubs.

Example business contract:

~~~text
Given:
  an order with two items and a valid coupon
When:
  Ordering asks Pricing to calculate total
Then:
  totalMinor = sum(lineSubtotal) - allowedDiscountMinor + taxMinor
  currency = VND
  totalMinor >= 0
  all monetary values use minor units and published rounding rules
~~~

This formula exemplifies one specific policy; real business rules must be defined by owners in the active contract rather than assumed universal.

## 20. Testing Rollback and Rolling Deployment Readiness

Release gates protect not only forward upgrades; rollbacks must remain compatible too:

1. Does the new producer emit data/events old consumers can still read?
2. Can the new consumer read old events still in the broker?
3. Can the old application run on expanded/backfilled schemas?
4. Can feature flags turn off new behavior without data loss?
5. Do events emitted during a canary crash running old consumers?
6. If rolling back a candidate, does the registry record the deployed version accurately?
7. Do multi-region setups keep old versions alive longer than single-region deploys?
8. Could mobile/third-party clients stay on v1 for months?

Safe rollout example shifting a response from `amountMinor` to a `price` object:

~~~text
T0: Pricing v1 (returns amountMinor)
T1: Pricing v1.1 (returns both amountMinor and price)
T2: Ordering v2 (reads price, falls back to amountMinor)
T3: Pricing v2 (retires old field after support window)
~~~

Each step has corresponding contract tests and gates. Teams do not have to deploy every service on the same night when **compatible intermediate states** exist.

## 21. Contracts with Third-Party and Mobile Clients

In internal microservices, most consumer versions are knowable. Public APIs, mobile apps, and partners may not publish CDC artifacts:

- Maintain public backward-compatibility policies.
- Version endpoints/protocols for incompatible changes.
- Monitor usage by client version, API key, or capability where appropriate and privacy-respecting.
- Publish deprecation, sunset, migration guides, and support windows.
- Run synthetic tests representing legacy clients.
- Never drop v1 solely because internal services have upgraded.
- If clients have uncontrollable versions, maintain adapters/translation layers longer.

**Lack of a partner contract does not mean partners do not exist.** Release inventories must document protection scope and coverage gaps.

## 22. Security Contracts in CI/CD

Compatibility covers permissions as well as data:

- Dropping auth requirements exposes APIs.
- Adding new scope requirements gives old consumers `403`.
- Changing audience/token claims or mTLS identities blocks connections.
- Changing event topic ACLs blocks consumer reads.
- Adding unnecessary PII to messages causes compliance violations even with valid schemas.

Security contract tests need positive and negative cases: missing tokens, insufficient scopes, cross-tenant data, expired credentials, destination access limits. Verify secrets, TLS, and network policies in staging/canary per infrastructure design.

Never place real secrets in Pact files, sample payloads, or CI logs; contract artifacts may be shared more broadly than service source code.

## 23. Post-Deployment Verification

Even when pre-deployment gates pass, live environments can fail due to configuration drift, security rules, routing, service discovery, broker ACLs, schema registries, or deploying the wrong version.

After deployment:

1. Verify the deployed artifact digest/commit matches the verified candidate.
2. Run smoke tests for key endpoints/destinations in the target environment.
3. Verify representative status codes, response schemas, and semantics.
4. Watch deserialization errors, unknown enums, missing fields, and contract violations.
5. Watch consumer lag, DLQs, retry rates, outbox backlogs, and per-version API `4xx`/`5xx`.
6. Watch anomalous business rejection rates—e.g., `PaymentDeclined` spiking due to contract mismatch.
7. Canary by cohort/traffic with explicit stop thresholds.
8. On failure, disable features or roll back/forward per policy and update the deployment registry.
9. Record outcomes alongside incident/verification evidence to improve test coverage.

**Pre-deploy PASS is bounded evidence, not a guarantee of zero incidents.** Smoke/canary checks catch config and operational issues mocks cannot simulate.

## 24. Organizing Contracts in Repositories

Illustrative layout:

~~~text
pricing-service/
  src/
    main/
    test/
      contract/
      integration/
  api/
    openapi.yaml
    examples/
      quote-success.json
      quote-not-found.json
  scripts/
    check-api-compatibility.sh
    publish-verification.sh
  .ci/
    contract-check.yml

ordering-service/
  src/
    main/
    test/
      consumer-contract/
      integration/
  contracts/
    pricing-consumer/
  .ci/
    contract-check.yml

contracts-registry/
  immutable artifacts, versions, environment metadata
~~~

Monorepos and multi-repos both work. What matters is **clear ownership paths, versioning, automation, and never hand-editing artifacts used for verification**. OpenAPI, schemas, and generated clients must stay synchronized with implementations, avoiding polished docs mismatched from runtime.

Contract fixtures should be independent and deterministic, never pointing at production data. API examples must avoid real customer details.

## 25. Metrics Measuring Release Gate Effectiveness

Measure at a minimum:

| Metric | Purpose |
| --- | --- |
| Contract coverage | Share of critical integrations with contracts + provider verification |
| Breaking changes caught pre-prod | Whether violations are caught before release |
| Verification freshness | Whether results reflect the latest artifact/commit or are stale |
| Unknown gate rate | Share of releases missing version mappings or contracts |
| Compatibility incidents | Production incidents caused by API/event/schema mismatches |
| Deploy independence | Changes released without forcing other services to deploy together |
| Mean time to diagnose | Time to pinpoint provider/consumer/contract on failure |
| Deprecated contract debt | Legacy v1 contracts/adapters lingering past deadlines |
| Waiver count/age | Exceptions still unresolved |
| Post-deploy consumer lag / DLQ | Whether event consumers fail when new producers appear |

Do not optimize solely for "100% test PASS" if tests are detached from real artifact versions or miss critical contract coverage.

## 26. Common Automation Mistakes

### 26.1. Consumer Uses Mocks and Declares System-Wide Compatibility

Mocks can return whatever test assertions specify. Unless the real provider verifies those interactions, there is no integration proof. Publish consumer contracts and run provider verification against the real implementation.

### 26.2. Testing Only `main` Against `main`

Production can run consumers from older commits. Gates must evaluate candidates against actual live target-environment versions and rollback windows.

### 26.3. Running Only Schema Diffs

Schemas miss shifts in rounding, currency semantics, state transitions, or authorization. Add behavioral cases and integration tests.

### 26.4. Letting `UNKNOWN` Default to Pass

Registry outages, missing artifacts, or unrun provider verification are not `PASS`. Define explicit `UNKNOWN` policies; on critical integrations, fail-closed with error categorization and remediation paths.

### 26.5. Over-Specified Contracts Coupled to Provider Internals

Consumer assertions locking down entire responses including unused fields turn minor additions into breaking changes. CDC should assert fields/semantics consumers actually need without relaxing core safety rules.

### 26.6. Failing to Version Contract Artifacts

Overwriting a Pact or OpenAPI file under `latest` means test results cannot prove anything about the deploying artifact. Store immutable versions/commits and verification matrices.

### 26.7. Skipping Asynchronous Tests

APIs pass while event schema changes or new events crash old consumers into DLQs. Test producer messages, consumer decoding, redelivery, and compatibility.

### 26.8. Treating Schema Registry as Full Business Validation

Registries check schema changes per policy; they do not know whether events emit pre-commit or whether business amounts changed meaning. Add ownership, outbox, and semantic tests.

### 26.9. Failing to Record Actual Deployments

If the registry thinks production runs `P-40` when `P-42` is live, the next gate decides wrongly. Record successful deployments and rollbacks from reliable version sources.

### 26.10. Skipping Contract Checks During Cleanup

After flipping a feature flag, teams delete legacy fields too early while mobile apps or queue backlogs still rely on them. Respect deprecation windows, traffic monitoring, and replay needs.

### 26.11. Turning Contract Testing into a Release Train

Gates block because an unrelated repo hasn't deployed, so teams deploy everything together. That defeats independence. Require compatibility only across interacting pairs that can coexist.

### 26.12. Missing Ownership on Verification Failures

Pipelines report `FAIL` without naming which contract, consumer, interaction, or migration path broke. Output must show developers the diff, request/response case, source artifact, and fix location.

## 27. Practice Exercise: Evolving Pricing API Without Lockstep Releases

Current state:

- Pricing v1 returns `amountMinor` and `currency`.
- Ordering v1 reads both fields.
- Checkout v1 displays `amountMinor`.
- Payments reads finalized amounts from Order; it does not call Pricing directly.

New requirement: Pricing must return a `price` object containing `amountMinor`, `currency`, `taxIncluded`, plus `discountBreakdown`. The team wants to delete top-level `amountMinor` immediately.

### Tasks

1. List owners, consumers, and actual contracts.
2. Draw the old/new matrix for Ordering and Checkout against Pricing.
3. Write one consumer interaction for Ordering reading a quote.
4. Write one provider verification case for Pricing keeping `amountMinor` compatible.
5. Propose how to check OpenAPI diffs and behavior when `taxIncluded` semantics change.
6. Define release gate conditions while Ordering v1 and Checkout v1 remain in production.
7. Write an expand/migrate/contract plan without forcing services to deploy in the same hour.
8. Propose sample fixtures covering discounts, tax, currency, rounding, and pricing-unavailable errors.
9. Define who decides when old fields can be dropped, and on what evidence.
10. List three metrics to monitor after canarying Pricing v2.

### A Safe Plan

~~~text
Phase 1: Pricing v1.1
  - keep top-level amountMinor + currency
  - add price and discountBreakdown
  - verify consumer contracts for Ordering v1, Checkout v1
  - deploy Pricing v1.1

Phase 2: Ordering v2, Checkout v2
  - read price if present, fall back to old fields during support window
  - publish new consumer contracts
  - provider verification PASS for both old/new
  - roll out independently on their own schedules

Phase 3: Retire v1
  - confirm no consumers still read old fields
  - confirm traffic/version/rollback windows
  - verify schema diffs and verification across remaining supported scope
  - only then drop old fields or switch to a new endpoint/version
~~~

Required evidence: test results linked to artifacts, live environments, consumer versions, and runtime telemetry. A verbal claim that "the Checkout team merged the PR" is insufficient because merged code may not yet be deployed.

## 28. Definition of Done Checklist

Before approving a change at a service boundary:

1. **Owner:** Provider/producer owner and affected consumer list exist.
2. **Contract source:** OpenAPI/Proto/AsyncAPI/schemas are versioned.
3. **Change classification:** Additive/breaking status and semantic impact stated.
4. **Consumer expectations:** Tests cover interactions/fields consumers actually use.
5. **Provider verification:** New implementation verifies supported contracts.
6. **Async compatibility:** Old/new events, old/new consumers, and queue retention checked.
7. **Behavior:** Cases cover currency, errors, state transitions, permissions, idempotency.
8. **Version identity:** Results link unambiguously to commit/image digests.
9. **Deployment inventory:** Active versions in target environments are known.
10. **Release gate:** Explicit `PASS`/`FAIL`/`UNKNOWN`/`WAIVED` with clear reasons.
11. **Rollout:** Mixed-version, canary, and feature-flag plans exist where needed.
12. **Database:** Migrations are phased compatibly with old/new code.
13. **Rollback:** Safe rollback targets identified.
14. **Post-deploy:** Smoke tests and contract violation metrics in place.
15. **Deprecation:** Owner, deadline, and retirement evidence criteria defined.
16. **Observability:** Logs/traces include correlation IDs without leaking sensitive data.
17. **Documentation:** Changelogs, migration guides, and failure playbooks updated.
18. **Recovery:** If the registry is unreachable or consumer lag spikes, who decides proceed/halt?

---

**Guiding Principle:** Effective automated contract testing does not stop at "OpenAPI validates" or "Pact tests are green." It connects **consumer expectations → provider verification → real artifact versions → release decisions → production observability**. Only when this pipeline covers coexisting version pairs do microservices gain a sound basis for independent deployment without sacrificing business correctness.
