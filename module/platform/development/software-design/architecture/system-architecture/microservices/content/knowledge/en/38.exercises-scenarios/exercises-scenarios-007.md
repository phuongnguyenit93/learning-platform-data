# Evolving Contracts When Consumers Cannot Upgrade Simultaneously

> **Topic:** Software Design Architecture → System Architecture → Microservices → Exercises and Scenarios.  
> **Objective:** Design how to evolve APIs, events, schemas, and shared contracts when producers and consumers deploy on independent schedules; allow old and new versions to coexist over a transition period; apply backward/forward compatibility, expand–migrate–contract, contract testing, deprecation, controlled rollouts, and rollbacks.

## 1. Scenario: Producer Releases, Consumers Cannot Upgrade Immediately

A platform has an Order Service exposing APIs to Payment, Shipping, Reporting, and mobile apps. The Order team wants to update responses by adding a new status, renaming a field, and removing a legacy field.

Order Service can deploy in minutes, whereas consumers operate on different lifecycles:

- Payment Service is in the middle of a major release and cannot upgrade this week.
- Mobile apps have users staying on older versions for months.
- Shipping partners release integrations only on a quarterly schedule.
- Reporting runs batch jobs updated only during maintenance windows.
- An internal consumer relies on an older generated SDK.
- Broker messages may sit in backlogs and be processed after the producer has already deployed the new version.

If Order simply changes the contract and deploys, some consumers will fail to parse payloads, misinterpret statuses, or drop transactions. Forcing all consumers to upgrade simultaneously ties release velocity to the slowest team.

**This is the distributed version-compatibility problem:** because producers and consumers upgrade at different times, the system must support multiple versions running concurrently for a transition window.

The guiding principle is to expand additively first, migrate consumers gradually, and remove the old contract only after proving nobody still uses it.

## 2. What Is a Contract?

A contract is a verifiable agreement between the provider and consumer of a capability. It is more than JSON structure.

An API contract can include:

- HTTP methods, paths, and headers.
- Request/response schemas.
- Status codes and error models.
- Authentication, authorization, and tenant context.
- Nullability, default values, and enum semantics.
- Ordering, pagination, and filtering.
- Idempotency and concurrency behavior.
- Timeouts, rate limits, and retry guidance.
- Version support and deprecation policies.

An event contract additionally includes:

- Event name/type and schema.
- Event ID, aggregate ID, and sequence.
- Occurrence and publication timestamps.
- Ordering guarantees and partition keys.
- Duplicate delivery semantics.
- Schema compatibility rules.
- Retention, replay, and consumer expectations.

A database contract between applications may include schemas, constraints, views, stored procedures, and compatible migrations. However, direct database access across service boundaries usually signals unclear ownership.

**Contracts cover both syntax and semantics.** Two parties can parse the exact same JSON yet disagree on what a status, currency unit, or effective timestamp means.

## 3. Producers, Consumers, and Compatibility Directions

- **Producer/provider:** the party generating API responses, events, or data.
- **Consumer/client:** the party calling APIs or consuming events.
- **Backward compatibility:** a newer provider version continues supporting older consumers under the committed contract.
- **Forward compatibility:** an older consumer can safely handle data produced by a newer producer within designed bounds.
- **Source compatibility:** consumer source code compiles against a new API library.
- **Binary compatibility:** compiled bytecode links and runs with a new library.
- **Behavioral compatibility:** observable behavior still satisfies prior expectations.
- **Operational compatibility:** timeouts, throughput, resource usage, and deployment behavior remain within what consumers tolerate.

A change can be backward-compatible in JSON yet break source compatibility in a Java SDK, or preserve schema while altering semantics. Always specify which contract layer is under discussion.

## 4. Why Simultaneous Deployment Is Impossible

In microservices, release cadences differ because:

- Teams follow separate schedules and approval processes.
- Some services require lengthy regression testing or certification.
- Mobile clients cannot be force-updated instantaneously.
- Partner systems lie outside organizational control.
- Batch consumers run on fixed schedules.
- Queues retain older events across multiple versions.
- Multiple regions and deployment waves exist.
- Rollbacks can reintroduce older consumers after newer producers have deployed.

Therefore, the system requires a **compatibility window**: the duration during which both old and new contracts remain supported.

The compatibility window must last long enough for consumers to upgrade, deploy, drain backlogs, verify, and potentially roll back. Never measure it merely from merge time to deploy time.

## 5. Classifying Changes: Additive vs. Breaking

Changes carry varying risk levels:

| Change | Typically Safer When | Risks |
| --- | --- | --- |
| Add optional field | Consumers ignore unknown fields | Strict parsers may fail |
| Add new endpoint | Old endpoint keeps working | Auth/routing/config mismatches |
| Add enum value | Consumers handle unknown values | Switches/parsers may fail |
| Rename field | Only after a transition period | Old consumers cannot find field |
| Remove field | After deprecation and adoption evidence | Old consumers lose data |
| Change type | New field introduced with migration path | Parse or semantic mismatches |
| Change units | Old semantics left untouched | Calculation or business errors |
| Change defaults | Covered by policy and consumer review | Silent behavior shifts |
| Tighten validation | Old data stays valid or is migrated | Previously valid requests rejected |
| Change error codes | Old consumers still handle them | Broken retries/alerts/business flows |
| Change ordering | Contract allows and consumers adapt | Races, out-of-order processing |
| Change authentication | Overlapping credentials/protocols supported | Widespread outages |

"Simply adding a field" is not automatically safe if consumers enforce strict schema validation or generated models disallow unknown fields.

## 6. Backward Compatibility in APIs

Suppose the old version returns:

~~~json
{
  "orderId": "ORD-100",
  "status": "CONFIRMED",
  "total": 150000
}
~~~

The new version adds fields:

~~~json
{
  "orderId": "ORD-100",
  "status": "CONFIRMED",
  "total": 150000,
  "currency": "VND",
  "version": 7
}
~~~

If old consumers ignore unknown fields, the new response remains compatible. However, if a consumer uses JSON Schema with `additionalProperties=false` or strict DTO parsing, adding fields still breaks it.

Before adding fields, verify:

- Consumer JSON parser settings.
- OpenAPI/JSON Schema validation rules.
- Generated SDK behavior.
- API gateway transformations.
- Cache serialization.
- Payload signing/canonicalization if payloads are signed.
- Contract tests against currently running consumer versions.

Never assume every JSON client is a tolerant reader.

## 7. Forward Compatibility in Consumers

A forward-compatible consumer accepts newer data and handles it safely.

For instance, when reading a `status` enum, do not assume every value belongs to the currently known set if the producer can add values:

~~~java
public enum OrderStatus {
    CREATED,
    PENDING,
    CONFIRMED,
    CANCELLED,
    UNKNOWN
}

public static OrderStatus parseStatus(String value) {
    try {
        return OrderStatus.valueOf(value);
    } catch (IllegalArgumentException | NullPointerException ex) {
        return OrderStatus.UNKNOWN;
    }
}
~~~

Simple example. Mapping unknown values to `UNKNOWN` is safe only if the consumer preserves the raw value, emits telemetry, and avoids dangerous business decisions.

If a consumer receives an unfamiliar payment status whose semantics it does not understand, it must never map it to `PAID` or `FAILED`. Retain the unknown status, pause the workflow, or escalate per policy.

**Being a tolerant reader does not mean ignoring data you do not understand.** It means accepting structural extensions while preserving business rule safety.

## 8. Expand–Migrate–Contract

This is the standard strategy when contracts must evolve without simultaneous consumer upgrades.

~~~text
EXPAND
  Provider supports new field/endpoint/schema.
  Old contract remains intact.

MIGRATE
  Consumers upgrade incrementally.
  Telemetry confirms new consumers use the new contract.

CONTRACT
  Retire old consumers after support window.
  Remove legacy field/endpoint in a subsequent release.
~~~

### 8.1. Expand

- Add new fields or endpoints.
- Keep legacy fields/endpoints operational.
- Write dual representations where needed.
- Legacy consumers continue functioning.
- New consumers adopt the new representation.
- Update documentation and contract tests.

### 8.2. Migrate

- Upgrade consumers in priority order.
- Publish new SDKs while allowing consumers to schedule upgrades.
- Track traffic/requests by client version.
- Inspect event backlogs and batch jobs.
- Coordinate with consumers outside direct control.
- Maintain rollback paths if upgraded consumers hit issues.

### 8.3. Contract

Remove the old contract only when:

- Consumer inventory has been verified.
- Zero traffic uses the old field/endpoint for a sufficient window.
- Batch/queue retention windows have elapsed.
- Partners have confirmed migration.
- Logs/metrics or sign-offs provide proof.
- Rollback windows no longer depend on the old representation.
- Recovery procedures are verified.

Never delete a field merely because "teams were notified."

## 9. Example: Renaming a Field Without Downtime

Suppose legacy field `customerName` must move to `displayName`.

**Step 1 — Expand provider**

~~~json
{
  "customerName": "Nguyen An",
  "displayName": "Nguyen An"
}
~~~

Provider emits both fields with documented identical semantics.

**Step 2 — Migrate consumer**

New consumers prefer `displayName` and fall back to `customerName` when older responses omit it:

~~~java
String displayName = response.displayName() != null
    ? response.displayName()
    : response.customerName();
~~~

Define explicit behavior if both exist with differing values. Never silently pick one if divergence could corrupt business logic.

**Step 3 — Observe**

Track client versions, field usage, and parse errors. Confirm all critical consumers have upgraded.

**Step 4 — Contract**

Stop emitting `customerName` after the deprecation window. Field removal must align with appropriate API/schema versioning and migration notes.

## 10. Changing Types: Add a New Field Instead of Mutating In-Place

Suppose the old API returns `total` as a number, and the team wants a `Money` object with currency:

~~~json
{
  "total": 150000
}
~~~

Never replace `total` directly with an object, as old consumers will fail to parse it.

Expand instead:

~~~json
{
  "total": 150000,
  "money": {
    "amountMinor": 150000,
    "currency": "VND"
  }
}
~~~

Once consumers migrate, the provider can deprecate `total` and remove it in an announced major version or contract revision.

Verify whether legacy `total` represented major or minor units. If prior semantics were ambiguous, inspect actual consumers before migrating; adding a new field does not automatically resolve old ambiguities.

## 11. Adding Enum Values and Handling Unknown Values

Enums frequently break compatibility.

Old provider has:

~~~text
CREATED
PENDING
CONFIRMED
CANCELLED
~~~

New provider adds:

~~~text
PARTIALLY_FULFILLED
~~~

Old consumers might:

- Throw exceptions during deserialization.
- Fall into a wrong `default` branch.
- Drop the event.
- Render blank statuses.
- Drive workflows into invalid states.

Before emitting a new enum value:

1. Inventory all consumers.
2. Upgrade parsers to tolerate unknown values.
3. Preserve raw strings if needed for auditing.
4. Define safe behavior for unknown states.
5. Deploy consumers first if the provider may emit the new value afterward.
6. Enable new producer values only after consumers are ready.

For states affecting payments, inventory, or authorization, consumers may need to fail closed or hold operations pending rather than guessing.

## 12. Null, Missing, and Default Are Three Distinct Cases

JSON distinguishes:

~~~json
{}
~~~

Field omitted.

~~~json
{"middleName": null}
~~~

Field present with `null` value.

~~~json
{"middleName": ""}
~~~

Field present with empty string.

These can carry different semantics:

- Missing: producer did not send it or consumer did not request it.
- Null: producer knows the value is absent.
- Empty: a value was supplied, and it is empty.
- Default: consumer/provider applies a fallback when absent.

When evolving contracts, specify nullability and default behavior explicitly. Changing a field from optional to required breaks older requests; converting `null` to empty string can alter validation or business rules.

## 13. Semantic Changes Are More Dangerous Than Schema Changes

A field keeping the same name and type while changing meaning is still a breaking change.

Examples:

- `total` previously included tax; now it excludes tax.
- `availableStock` previously meant sellable stock; now it means physical stock.
- `createdAt` previously used UTC; now it returns local time.
- Status `CONFIRMED` previously meant authorized; now it means captured.
- `retryable=true` previously covered only timeouts; now it covers all 5xx errors.
- `discountAmount` previously meant total discount; now it means pre-tax discount.

Consumers parse successfully yet compute wrong outcomes. Semantic changes require:

- A new field name when semantics change materially.
- Documentation and examples.
- Contract tests with business assertions.
- Metrics to detect behavioral divergence.
- A compatibility period.
- Consumer migration guides.

Never reuse the same field name for two meanings during a transition if consumers cannot tell them apart.

## 14. API Versioning: When Is a New Version Needed?

Options for managing API evolution:

- **Additive evolution:** compatible field/endpoint additions without bumping major versions when policy permits.
- **URI versioning:** `/v1/orders` and `/v2/orders`.
- **Header/media-type versioning:** version specified via header or content negotiation.
- **Separate operation:** a new endpoint serving a new use case.
- **Parallel schemas:** maintaining old and new schemas concurrently.

Versioning is a contract management tool, not a substitute for compatible design.

For minor additions, additive evolution is usually simpler than creating `/v2`. For major structural or semantic overhauls, a new version makes migration clearer.

An API version alone does not indicate how long old versions stay supported. Publish explicit lifecycles: `active`, `deprecated`, `sunset`, `unsupported`.

## 15. URI Versioning vs. Header Versioning

URI example:

~~~text
GET /v1/orders/ORD-100
GET /v2/orders/ORD-100
~~~

Pros: highly visible in logs, routing, and documentation. Cons: can create parallel endpoint sets to maintain.

Header example:

~~~http
GET /orders/ORD-100
Accept: application/vnd.example.order-v2+json
~~~

Header versioning preserves resource URIs, but demands proper tooling, cache keys, and observability. CDNs/caches must vary responses by header when representations differ.

Avoid mixing versioning strategies inconsistently; consumers must know unambiguously which contract they use and how to select versions.

## 16. OpenAPI and Generated Clients

OpenAPI describes HTTP APIs and generates client/server code. Yet generated clients have specific runtime behaviors:

- Unknown fields may be ignored or rejected depending on generator/runtime.
- Enums can generate strict Java enums.
- Nullability/optionality may differ across generator versions.
- New required fields break request construction in older clients.
- Generator upgrades can alter method signatures or package names.

Process:

1. Version OpenAPI specifications.
2. Run breaking-change diffs.
3. Generate clients for supported versions.
4. Compile consumer fixtures against generated code.
5. Run contract tests against real requests/responses.
6. Publish new SDK versions.
7. Maintain server compatibility with older SDKs throughout the support window.
8. Monitor consumer adoption.

Never treat "valid OpenAPI file" as proof that all clients work at runtime.

## 17. Consumer-Driven Contract Testing

Consumer-driven contract tests capture the exact interactions consumers rely on. Providers verify their implementations continue satisfying those expectations.

Typical workflow:

1. Order consumer defines the request and response fields it uses.
2. Contracts are published to a broker/repository.
3. Payment provider runs provider verification.
4. CI flags which consumers break when the provider changes.
5. Release pipelines allow deployment only once required contracts pass verification.

Benefits:

- Reveals which parts of an API consumers actually use.
- Catches breaking changes before deployment.
- Avoids spinning up full production topologies for every test.
- Supports multiple coexisting consumer versions.

Limitations:

- Contract tests do not replace integration, load, security, or E2E tests.
- Tests reflect only declared interactions.
- Consumers may rely on undocumented implicit behaviors.
- Providers must verify against realistic environments/configurations.
- Contract brokers require version and ownership management.

Pact is a common choice; any tooling works provided semantics and pipelines are clear.

## 18. Provider Verification and Deployment Matrix

Do not test the provider only against `latest` consumers. Test against all consumer versions still inside the support window.

Example:

| Provider | Consumer | Test Status |
| --- | --- | --- |
| Order API v3 | Payment adapter 2.4 | Supported |
| Order API v3 | Shipping client 1.8 | Supported |
| Order API v3 | Mobile app 5.x | Supported |
| Order API v3 | Reporting job 1.2 | Pending verification |
| Order API v2 | Consumer legacy 1.5 | Deprecated window |

Illustrative table. Real matrices should be populated automatically from consumer inventories and deployment manifests.

When changing a provider response, verify against every supported consumer. You do not need to test every historical version ever shipped; enforce a clear policy on minimum supported versions and sunset dates.

## 19. Event Contract Evolution

In event-driven architectures, consumers may process events hours or days late. Deploying a new producer schema does not mean all consumers have upgraded.

Legacy event:

~~~json
{
  "eventType": "OrderPlaced",
  "eventId": "evt-100",
  "orderId": "ORD-100",
  "total": 150000
}
~~~

New event adding `currency`:

~~~json
{
  "eventType": "OrderPlaced",
  "eventId": "evt-100",
  "orderId": "ORD-100",
  "total": 150000,
  "currency": "VND"
}
~~~

If `currency` is optional and old consumers ignore unknown fields, structure stays compatible. However, new consumers must handle old events lacking `currency`. Never default to `VND` if the producer previously served multiple currencies.

### 19.1. Schema Compatibility Modes

Schema registries typically offer policies such as:

- **Backward:** newer schemas can read data written under older schemas per registry rules.
- **Forward:** older consumers/schemas can read data written under newer schemas per policy.
- **Full:** satisfies both backward and forward.
- **Transitive:** checks across multiple prior versions, not just the immediately preceding version.

Exact names and rules depend on registry and format. Avro, Protobuf, and JSON Schema follow different rules; verify tool documentation.

Schema compatibility alone does not prove business semantics are right or consumer side effects are idempotent.

## 20. Protobuf and Safe Field Evolution

In Protobuf, field numbers are part of the wire contract. Never reuse deleted field numbers.

Example:

~~~proto
message Order {
  string order_id = 1;
  int64 total_minor = 2;
  string currency = 3;

  reserved 4;
  reserved "legacy_note";
}
~~~

When removing field 4, reserve both its number and name so future versions never accidentally reuse them and misinterpret legacy bytes.

Guidelines:

- Never change field numbers.
- Account for wire types when changing field types.
- Add new fields with new numbers.
- Handle unknown fields per library/runtime behavior.
- Never alter semantics while keeping the same field number.
- Test old/new producer and consumer combinations.
- Verify generated code behavior.

Protobuf has its own compatibility rules; never assume changing a type is safe just because the field number stays the same.

## 21. Avro and JSON Schema

Avro uses writer and reader schemas to resolve differences. Default values play a central role in Avro evolution, though defaults cannot fabricate missing business meaning.

JSON Schema defines `required` fields, `additionalProperties`, enums, and nullability. Adding a `required` field to a schema can cause older producers to emit invalid documents.

Test according to the actual format:

- Old writer schema with new reader schema.
- New writer schema with old reader schema.
- Historical data replays.
- Default/null behavior.
- Unknown fields/enums.
- Schema registry compatibility policies.
- Generated model/runtime versions.

Never copy compatibility assumptions from Avro to JSON Schema or Protobuf.

## 22. Event Naming and Semantic Versioning

Event types represent facts that occurred, such as `OrderPlaced` or `PaymentCaptured`. Do not change the meaning of an existing event while keeping the same event name.

When semantics shift significantly:

- Introduce a new event type.
- Have the producer emit the old event during a migration window.
- New consumers support both.
- Provide mapping adapters or upcasters.
- Monitor consumer lag and adoption.
- Retire the old event only after retention/replay windows pass.

Event versions can reside in schema registry subjects/versions, envelope fields, or event type names. Pick one convention and document it.

Do not create a new event version merely for adding an optional field; conversely, never keep the same version when semantics break compatibility.

## 23. Database Schema Evolution With Coexisting App Versions

During rolling deployments, older application instances remain running while new database schemas apply.

Expand–migrate–contract for databases:

1. **Expand:** add nullable columns/tables/indexes while preserving old structures.
2. Deploy code capable of reading both old and new structures.
3. Backfill data.
4. Deploy code writing/reading the new field.
5. Verify all instances and batch jobs have switched.
6. Stop writing to the old field.
7. After the support/rollback window, drop the old field.

Never rename or drop a column in the same release where old app versions still run. Never add `NOT NULL` constraints until old data is backfilled and every active writer supplies values.

### 23.1. Migrations Must Support Rolling Deploys

Suppose app version A reads column `old_name` and app version B reads `new_name`. Dropping `old_name` before A drains breaks A.

A safe deployment sequence:

- Expand DB migration.
- App version supporting both fields.
- Backfill.
- Switch writes to `new_name`.
- Verify.
- App version stopping reads of `old_name`.
- Contract DB migration in a later release.

## 24. Evolving Write Contracts vs. Read Contracts

Read and write contracts carry different risks.

**Read responses:** adding fields is generally easier than removing them, though strict parsers and semantic shifts can still break consumers.

**Write requests:** adding required fields breaks old consumers immediately. Providers need optional fields/valid defaults or a new endpoint/version.

Legacy request example:

~~~json
{
  "orderId": "ORD-100",
  "total": 150000
}
~~~

If the provider now needs `currency`, it cannot guess `currency` in a multi-currency system. Options:

- Make `currency` optional initially and derive it from a trusted order context.
- Create a new endpoint requiring `currency`.
- Enforce validation only after consumers migrate.
- Track requests missing `currency` and identify their owners.

Never use fake defaults to turn incomplete requests into incorrect transactions.

## 25. Idempotency and Concurrency During Contract Transitions

When a producer supports two request formats, both must map to the same logical operation when the business intent matches.

For example, old consumers send `total` while new consumers send a `Money` object. If retries create the same order/payment, idempotency keys must recognize them as the same operation.

Requirements:

- Stable idempotency keys.
- Canonical request semantics.
- Explicit mapping between old and new fields.
- Duplicate detection.
- Optimistic concurrency/versioning where needed.
- Never execute side effects twice merely because requests entered via different adapters.
- Audit the request representation/version.

If old and new contracts produce different raw payload hashes for the same logical operation, compute idempotency hashes over the canonicalized logical command or store explicit mappings.

## 26. Compatibility Adapters and Anti-Corruption Layers

When consumers upgrade on staggered schedules, providers or gateways can offer adapters:

~~~text
Consumer v1 --> V1 adapter --\
                              -> Canonical domain command
Consumer v2 --> V2 adapter --/            |
                                          v
                                     Domain service
~~~

Adapter responsibilities:

- Parse version-specific requests.
- Validate fields per respective contract.
- Translate into canonical commands.
- Map responses/errors back to old/new representations.
- Emit telemetry tracking version usage.

Domain logic must maintain a single authoritative semantics. Never duplicate business rules across adapters.

Adapters are transitional structures with lifecycles. Keeping `v1` indefinitely accumulates code paths, test matrices, and security burdens.

## 27. Mobile and External Partner Clients

Mobile apps lie outside backend deployment control. Partners have independent certification and release schedules.

Controls:

- Published support windows per client type.
- Version/identity headers or client metadata.
- Compatibility tests against minimum supported clients.
- Cohort-based feature flags.
- Sunset policies and advance notices.
- Telemetry sufficient to identify legacy traffic.
- Graceful errors when clients fall out of support.
- Never rely on IP addresses alone to identify versions.

Partners may need sandboxes, test credentials, migration guides, changelogs, and certification time. Never retire a contract before its committed sunset date.

## 28. Version Negotiation and Capability Detection

A new major API version is not always required. Capabilities can be negotiated via:

- API versions/headers.
- Explicit feature capabilities.
- Client versions.
- `Accept` media types.
- Event schema versions.
- Server capability endpoints.

Capability flags should describe concrete features rather than sprawling vague booleans.

For example, a client can advertise support for partial fulfillment. The provider emits that representation only when confirmed by the consumer, falling back safely for clients that do not advertise it.

Never trust untrusted `User-Agent` strings to grant business or security privileges.

## 29. Feature Flags Support Migration, Not Contract Replacement

Feature flags can enable new behaviors per tenant/cohort:

1. Deploy code supporting both old and new behaviors.
2. Keep the flag off.
3. Enable for internal/canary consumers.
4. Monitor metrics and contract outcomes.
5. Expand cohorts.
6. Enable by default once evidenced.
7. Remove legacy code/flags after the support window.

Avoid immortal flags creating untestable combinatorial matrices. Assign owners, review dates, kill switches, and removal criteria.

Feature flags cannot help an old consumer parse an abruptly broken schema. Providers must maintain compatible representations.

## 30. Deprecation and Sunset

**Deprecation** announces that a contract will lose support; **sunset** is the date support officially ends per policy.

A deprecation plan should publish:

- Which contract/field/endpoint/event is deprecated.
- Rationale and risks.
- Replacement and migration guide.
- Replacement version.
- Deprecation start date.
- Planned sunset date.
- Affected consumers.
- Process for requesting extensions/exceptions.
- Contact and support channels.

Response headers like `Deprecation` and `Sunset` can be used per standards/infrastructure, provided gateways/clients forward them.

Never declare sunset solely on the basis of sending an email. Gather traffic evidence, consumer inventories, and owner confirmations.

## 31. Observability by Contract Version

To know whether legacy consumers remain, measure:

- Request counts by API version/client version.
- Usage count of legacy request fields.
- Confirmed consumer reads of legacy response fields where measurable.
- Event schema versions currently produced/consumed.
- Consumer lag and oldest unconsumed event age.
- Parse/error rates by version.
- Contract verification status.
- SDK versions across deployment inventories.
- Partner/client adoption rates.
- Traffic to deprecated endpoints.

Never log full payloads just to audit field usage; use sanitized metadata, schema versions, and counters. Keep customer IDs, tokens, and PII out of metric labels.

For response fields, providers cannot always see whether consumers actually read a field. Combine consumer attestations, SDK telemetry, and contract inventories rather than guessing from request logs.

## 32. Testing Strategy for Coexisting Versions

A test matrix should cover:

| Provider | Consumer | Goal |
| --- | --- | --- |
| Old | Old | Baseline |
| New | Old | Backward compatibility |
| Old | New | Forward compatibility where promised |
| New | New | Target behavior |
| New | Minimum supported | Support boundary |
| Rolled-back provider | Current consumer | Recovery path |
| Historical event | New consumer | Replay compatibility |

Not every cell applies to every protocol. Event streams need historical payload tests; HTTP APIs need request/response tests; databases need rolling-deploy tests of old/new apps against expanded schemas.

Combine contract tests with integration, security, load, and failure tests scaled to risk.

### 32.1. Consumer Fixtures

Retain representative payload fixtures from released versions:

- API v1 responses.
- API v2 responses.
- Event schema v1.
- Event schema v2.
- Legacy requests omitting new fields.
- Unknown enum values.
- Null/missing/default cases.
- Error payloads.

New consumers run tests against legacy fixtures to verify they handle queued historical data or legacy clients.

## 33. Release Order: Deploy Consumer First or Provider First?

No single sequence fits every change; apply expand–migrate–contract.

When **adding an optional field**:

1. Deploy provider emitting the new field while keeping the old field.
2. Deploy consumers reading the new field with fallback to the old field.
3. Switch consumers to the new field.
4. Monitor adoption.
5. Remove the old field after the support window.

When **a producer begins emitting a new enum value**:

1. Deploy consumers able to handle unknown/new enum values.
2. Verify all critical consumers.
3. Enable the producer to emit the new value.
4. Monitor errors and workflow outcomes.

When **adding a required request field**:

1. Provider first accepts the field optionally/supports the legacy path.
2. Consumers upgrade and start sending the new field.
3. Measure requests still missing the field.
4. Enforce `required` only after full adoption.
5. Remove legacy fallbacks per policy.

Prerequisite: providers must be able to deploy compatibility code before toggling live behavior.

## 34. Rolling Back Once a New Contract Is in Use

A rollback can expose an older provider to newer data. For instance, a new consumer sends `currency`, the new provider persists it, and then a rollback restores an old provider that cannot understand it.

Before releasing, ask:

- Can the old version read new data/schemas?
- Can new consumers fall back to the old contract?
- Have new events been published, and can old consumers read them?
- Can new behavior be disabled without losing data?
- Can API gateway routes revert cleanly?
- Do queues retain newer messages across the rollback window?
- Is there a roll-forward path if rollback is unsafe?

Retain compatibility adapters and schemas during the rollback window. If new data cannot be represented in the legacy format, rolling back application binaries while keeping the new database/schema may be safer than rolling back data formats.

**Rollback does not always mean reverting to the prior state.** Sometimes rolling forward and fixing the implementation while preserving new contracts/data is safer.

## 35. Governance: Who Approves Contract Changes?

Every contract requires an owner. Change governance should define:

- Producer owner.
- Consumer inventory/owners.
- API/event/schema reviewers.
- Compatibility policies.
- Support windows.
- Deprecation/sunset authority.
- Security/privacy review when payloads change.
- Changelogs and migration guides.
- Exception workflows.
- Adoption verification metrics.

Do not allow a platform team to drop fields without knowing who uses them. Conversely, do not let one lagging consumer block all evolution indefinitely; establish support policies, sunset procedures, and escalation paths.

## 36. Safe Contract Change Runbook

### Phase A — Discover

1. Identify current contracts and versions.
2. Discover all consumers, including batch jobs, mobile apps, partners, and replays.
3. Inspect live traffic/versions.
4. Classify changes as additive or breaking across syntax and semantics.
5. Define the compatibility window and rollback requirements.

### Phase B — Design

1. Prefer adding new fields/endpoints.
2. Document mappings between old and new representations.
3. Define null/default/enum behaviors.
4. Update OpenAPI/schema/event specifications.
5. Add consumer/provider contract tests.
6. Prepare telemetry and deprecation communications.

### Phase C — Expand

1. Deploy provider supporting both old and new.
2. Keep new breaking behaviors disabled until consumers are ready.
3. Verify old clients continue working.
4. Enable shadow/canary runs if applicable.
5. Validate rollback paths.

### Phase D — Migrate

1. Upgrade consumers per owner and schedule.
2. Run contract/integration tests.
3. Monitor request/event versions.
4. Follow up with lagging consumers.
5. Enable new behaviors by cohort.
6. Monitor business correctness.

### Phase E — Contract

1. Verify zero active consumers on the old contract.
2. Wait out queue/backlog and replay retention windows.
3. Execute deprecation/sunset per commitments.
4. Remove legacy adapters/fields.
5. Run remaining compatibility suites.
6. Update inventories, docs, and support matrices.

## 37. Common Anti-Patterns

1. Renaming or deleting fields in a single deployment.
2. Adding required request fields before old consumers upgrade.
3. Adding enum values when consumers deserialize strictly.
4. Assuming adding fields is always backward-compatible.
5. Changing semantics while keeping field names/types unchanged.
6. Using fabricated defaults for uninferable data.
7. Publishing new events that older consumers cannot parse.
8. Reusing deleted Protobuf field numbers.
9. Deleting old schemas while event backlogs still hold legacy payloads.
10. Testing only the latest consumer while ignoring minimum supported versions.
11. Treating OpenAPI validation as proof of runtime compatibility.
12. Breaking generated SDK method signatures without a migration guide.
13. Doing big-bang simultaneous producer/consumer deployments.
14. Skipping rollback windows.
15. Failing to measure consumer adoption.
16. Sending one deprecation email and immediately deleting the endpoint.
17. Keeping `v1` alive forever with no sunset owner.
18. Creating `/v2` for every trivial additive change.
19. Versioning APIs while leaving shared domain semantics ambiguous.
20. Enabling feature flags before consumers support them.
21. Retrying parse/validation errors as though they were transient.
22. Logging full payloads to measure field usage, leaking PII.
23. Failing to test historical event replays.
24. Overlooking batch jobs, partner integrations, and mobile apps.
25. Not knowing which services run which SDK versions.
26. Assuming rolling back a container image rolls back databases and event streams.

## 38. Pre-Release Checklist for Contract Changes

### Contract and Compatibility

- [ ] Producer/provider and all consumers identified.
- [ ] Changes classified across syntax, binary, and semantics.
- [ ] Null, missing, default, enum, and unknown fields checked.
- [ ] Backward/forward compatibility requirements explicit.
- [ ] Old/new representation mappings documented.
- [ ] Support window and deprecation/sunset policies defined.

### Testing

- [ ] Breaking-change/schema diff checks run in CI.
- [ ] Consumer-driven contract tests in place.
- [ ] Provider verification covers supported consumers.
- [ ] Old consumer tested against new provider.
- [ ] New consumer tested against historical payloads.
- [ ] Generated SDKs and runtime parsers tested.
- [ ] Event replay/queue backlogs tested.
- [ ] Integration/security/load tests aligned with risk.

### Rollout and Operations

- [ ] Expand–migrate–contract has owners and timelines.
- [ ] Feature flags/canaries configured where needed.
- [ ] Version and consumer telemetry active.
- [ ] Batch/partner/mobile clients accounted for.
- [ ] Rollback/roll-forward plans verify data compatibility.
- [ ] Contraction occurs only after adoption evidence.
- [ ] Docs, changelogs, and migration guides published.

## 39. Self-Check Questions

**1. Why can microservices not assume all consumers upgrade simultaneously?**  
Services, teams, and clients have differing release cadences, deployment windows, ownership, and lifespans; event backlogs also retain legacy payloads.

**2. What is backward compatibility?**  
A newer provider continues satisfying the contract older consumers rely on throughout the support window.

**3. What is forward compatibility in consumers?**  
Consumers handle newer data within designed bounds—such as ignoring unknown optional fields while safeguarding business rules.

**4. Is adding a JSON field always safe?**  
No. Strict parsers/schemas, generated clients, or signature checks can fail.

**5. Why is adding an enum value risky?**  
Consumers may fail strict deserialization or fall into incorrect `default` branches.

**6. What are the phases of expand–migrate–contract?**  
Expand providers/schemas, migrate consumers gradually, and contract legacy interfaces only after verifying adoption.

**7. Why can semantic changes break consumers even when the schema stays identical?**  
Consumers parse the payload successfully yet misinterpret values, units, states, or business rules.

**8. Should `/v2` be created for every change?**  
No. Additive changes evolve within the current version; major shifts warrant new versions/contracts per policy.

**9. What do consumer-driven contract tests prove?**  
That the provider meets declared consumer interactions; they do not replace integration, load, or security tests.

**10. Why retain historical event fixtures?**  
New consumers may receive older events from backlogs, replays, or retention archives.

**11. When is it safe to emit a new enum value?**  
After critical consumers can tolerate unknown/new values with safe fallback behaviors.

**12. Why must deleted Protobuf field numbers never be reused?**  
Old bytes can be decoded into the new field, causing compatibility errors and data corruption.

**13. Can a field be deleted immediately after sending a deprecation notice?**  
No. You need traffic/adoption evidence, consumer inventories, retention clearance, and adherence to sunset policy.

**14. Is rolling back an application always safe once a new contract is used?**  
No. Newer data/events may not be understood by older code; ensure rollback compatibility or roll forward.

**15. How do you know it is safe to contract?**  
No supported consumers remain on the old contract, backlog/replay windows have passed, and telemetry plus owner sign-off confirm it.

## 40. References

- Martin Fowler — Evolutionary Database Design: https://martinfowler.com/articles/evodb.html
- Martin Fowler — Parallel Change: https://martinfowler.com/bliki/ParallelChange.html
- Martin Fowler — Consumer-Driven Contracts: https://martinfowler.com/articles/consumerDrivenContracts.html
- Google Cloud — API design and evolution: https://cloud.google.com/apis/design
- Microsoft — API design best practices: https://learn.microsoft.com/en-us/azure/architecture/best-practices/api-design
- Microsoft — API implementation: https://learn.microsoft.com/en-us/azure/architecture/best-practices/api-implementation
- OpenAPI Specification: https://spec.openapis.org/oas/latest.html
- Pact — Consumer-driven contract testing: https://docs.pact.io/
- Protocol Buffers — Updating a Message Type: https://protobuf.dev/programming-guides/proto3/#updating
- Apache Avro — Specification: https://avro.apache.org/docs/current/specification/
- JSON Schema — Understanding JSON Schema: https://json-schema.org/understanding-json-schema/
- Confluent Schema Registry — Schema Evolution: https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html
- RFC 9745 — Deprecation HTTP Header: https://www.rfc-editor.org/rfc/rfc9745
- RFC 8594 — The Sunset HTTP Header: https://www.rfc-editor.org/rfc/rfc8594

**Key Takeaway:** When consumers cannot upgrade simultaneously, **expand contracts first, maintain older versions throughout the compatibility window, migrate consumers individually with telemetry and contract tests, and contract only afterward**. Compatibility must be evaluated across syntax, binaries, semantics, event backlogs, and rollbacks. Versioning succeeds only when ownership, support windows, and adoption evidence are rigorously managed.