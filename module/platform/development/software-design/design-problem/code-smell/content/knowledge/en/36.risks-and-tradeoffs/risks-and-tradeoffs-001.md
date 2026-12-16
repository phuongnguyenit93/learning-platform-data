# Preserving Compatibility for Public APIs and External Consumers

A team renames a JSON field from customerId to customer_id to unify naming conventions. All unit tests and applications in the monorepo are updated, and CI is green. After release, an external integration partner starts receiving errors because their client still reads customerId. The team cannot find that caller in the repository, so they do not know how many systems are affected.

This is a common risk when changing a **public API**: consumers may reside outside the repository, outside the organization, or in an older application version that cannot be updated immediately. A small change to a field name, data type, status, default, processing order, or event emission timing can break the contract that consumers rely on.

This lesson belongs to the **Risks and Trade-offs** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to detect responsibility and maintainability risks; verify them with context, tests, and metrics; and select appropriate refactorings. When refactoring a public boundary, good design goals must go hand in hand with a safe transition path for existing consumers.

Core takeaway of this lesson:

> **A public API is a contract with consumers the team may not be able to see. Before changing the contract, determine which parts are observable, who may depend on it, whether the change is compatible in both data types and behavior, and what migration path consumers will have.**

We will distinguish types of compatibility, identify non-obvious breaking changes, design deprecation and migration, apply the expand–migrate–contract strategy, and protect the contract with schemas, contract tests, documentation, and release planning.

## 1. A Public API Is a Contract with External Consumers

An API is not just an HTTP endpoint. A boundary can be considered public whenever an independent consumer can rely on it for integration or data exchange.

Examples:

- REST/GraphQL APIs;
- Published SDKs/packages;
- CLIs and command-line flags;
- Webhooks and event/message schemas;
- Import/export files or report formats;
- Plugin interfaces;
- Extension points;
- Public database views or stored procedures that partners are permitted to access;
- Configuration formats deployed in customer environments.

Common characteristic: **the producer does not simultaneously control all consumers or when they upgrade**.

### 1.1. Public Does Not Mean Internet-Facing

An API used only by partners over a VPN can still be a public API to the team that owns it. An internal package used across multiple independent repositories can also carry compatibility obligations. Conversely, a private method within the same module generally does not require the same versioning policy as a public endpoint.

Define boundaries based on **ownership and the ability to update consumers**, not solely on whether a URL is public.

### 1.2. Consumers Outside the Repository Are Hard to Observe

In a monorepo, callers can be found via code search. For external consumers, the producer may only know:

- Registered API keys/client IDs;
- Request counts by endpoint/version;
- SDK versions sent in the User-Agent if provided by the client;
- Webhook subscriptions;
- Support tickets or integration owners;
- Contract tests shared by partners;
- Timestamp of the last request.

These signals do not prove that all consumers have been found. Some clients do not send a version, and some consumers operate only seasonally or run in systems with limited observability.

### 1.3. Compatibility Is a Promise Over Time

When releasing an API, the team promises that consumers can continue using the published capabilities and semantics for a specified period or set of supported versions.

That promise needs to clarify:

- Which contract is protected;
- Which versions remain supported;
- Which changes are considered breaking;
- How notices and deprecations are communicated;
- The migration window;
- Conditions for ending support;
- How to roll back if migration causes errors.

Without a clear policy, every refactoring of a public boundary can turn into an arbitrary decision.

## 2. Types of Compatibility to Distinguish

A change can be compatible in one aspect while breaking another. Do not only ask "does the code compile?".

| Compatibility Type | Question | Example |
| --- | --- | --- |
| **Source compatibility** | Must consumers edit their source code to rebuild? | Renaming a method in an SDK |
| **Binary compatibility** | Can already-built binaries continue to link/run? | Removing a symbol or changing the ABI in a native library |
| **Wire/protocol compatibility** | Are old requests/responses/messages still understood? | Changing a JSON field or HTTP status |
| **Behavioral compatibility** | Does the same request still produce the behavior consumers rely on? | Changing default sort order or billing timing |
| **Data compatibility** | Can old and new data be safely read/converted? | Changing the timestamp format in an export file |
| **Operational compatibility** | Do operational limits remain suitable? | Lowering rate limits or timeouts |
| **Security compatibility** | Do access permissions and authentication methods change? | Requiring a new scope |

A change may keep the exact same JSON schema while changing the meaning of status "paid" from "authorized" to "captured". That is a **behavioral breaking change** even though data types remain unchanged.

### 2.1. Source Compatibility

With a TypeScript SDK:

~~~ts
// Old API
client.getCustomer(customerId);
~~~

If the method is renamed to:

~~~ts
client.fetchCustomer(customerId);
~~~

consumers must modify their source code. This is a breaking change to the source-level API, even if the underlying HTTP endpoint remains unchanged.

### 2.2. Wire Compatibility

A consumer sends:

~~~json
{
  "customerId": "cus-42"
}
~~~

If the server only accepts customer_id, the old request is no longer accepted. This is a breaking change on the wire contract.

### 2.3. Behavioral Compatibility

Suppose an endpoint still returns:

~~~json
{
  "status": "pending"
}
~~~

Previously, pending meant "awaiting authorization"; after the change, it means "authorized, awaiting capture". The schema has not changed, but consumers may send emails or ship goods at the wrong time.

### 2.4. Compatibility Is Not Just Keeping Names

Keeping the same method/field while changing:

- Currency units;
- Timezone or precision;
- Rounding rules;
- Default sorting;
- Pagination;
- Retry behavior;
- Error mapping;
- Authorization;
- Idempotency;
- Event emission timing;

can also break consumers. **Semantics are part of the API contract.**

## 3. Identifying Breaking Changes

A breaking change is a change that causes a consumer complying with the old contract to stop working properly without modification or reconfiguration.

### 3.1. Changes That Are Usually Breaking

| Change | Why It Can Break Consumers |
| --- | --- |
| Removing or renaming a field/method/endpoint | Old consumers cannot find the element |
| Changing a data type | Parser, compiler, or validation fails |
| Adding a required field in a request | Old clients do not send the field |
| Narrowing an enum/accepted values | Previously valid inputs are rejected |
| Changing the meaning of an enum/status | Consumers misinterpret the state |
| Changing units or precision | Consumers calculate incorrect values |
| Changing default behavior | Requests omitting the option produce different results |
| Changing ordering or pagination semantics | Consumers miss or duplicate data |
| Changing HTTP status/error shape | Client error handlers fail to parse |
| Increasing required auth scopes | Existing tokens lose permissions |
| Lowering rate limits/timeouts | Consumers hit limits or time out |
| Changing event timing/order | Consumers process before/after expectations |
| Removing a webhook event or changing its schema | Consumers cannot parse messages |
| Changing export format | Downstream pipelines fail |

### 3.2. "Additive-Only" Changes Can Still Be Breaking

Many assume adding an optional field is always safe. That is not true for all consumers:

- Strict JSON decoders may reject unknown fields;
- Schema validation may use additionalProperties: false;
- Consumers using exhaustive switches may fail when a new enum appears;
- Schema/type generation may force updates when adding a variant;
- Snapshot tests may fail because the response contains an extra field;
- Consumers computing a signature/hash over the entire payload may get different results.

Example of adding an enum value:

~~~ts
type PaymentStatus =
  | "pending"
  | "authorized"
  | "captured";
~~~

If a consumer writes an exhaustive switch:

~~~ts
function label(status: PaymentStatus): string {
  switch (status) {
    case "pending": return "Pending";
    case "authorized": return "Authorized";
    case "captured": return "Captured";
    default: {
      const exhaustive: never = status;
      return exhaustive;
    }
  }
}
~~~

Adding "refunded" may force the consumer to update code just to recompile. For public APIs, extensible enums can be safer if the contract instructs consumers to handle unknown values; however, that must be designed from the start.

### 3.3. Requests and Responses Carry Different Risks

- Adding an optional field to a **request** is often compatible if the server ignores it when absent and does not misinterpret values.
- Adding a field to a **response** can break strict decoders or consumers using closed schemas.
- Adding an enum value to a request may cause older servers to reject it.
- Adding an enum value to a response may cause older clients to fail to handle it.

Do not label something "additive = safe" without checking the consumer contract.

## 4. Example: Changing a Customer API

Suppose API v1 returns:

~~~json
{
  "id": "cus-42",
  "customerId": "cus-42",
  "displayName": "An",
  "status": "active"
}
~~~

Some consumers use id, while others use customerId; the team wants to standardize and keep only id. In addition, the team wants to change status from a string to an object containing additional metadata.

### 4.1. Direct Change Is Risky

~~~json
{
  "id": "cus-42",
  "displayName": "An",
  "status": {
    "value": "active",
    "changedAt": "2030-01-01T00:00:00Z"
  }
}
~~~

Two simultaneous changes:

1. Removing customerId;
2. Changing the type of status from string to object.

If there are external consumers, the producer cannot know that all callers have updated. Green internal tests do not prove safety.

### 4.2. Transition Design

Keep the old response and add a new field:

~~~json
{
  "id": "cus-42",
  "customerId": "cus-42",
  "displayName": "An",
  "status": "active",
  "statusDetails": {
    "value": "active",
    "changedAt": "2030-01-01T00:00:00Z"
  }
}
~~~

During the transition period:

- customerId continues to be returned with the old semantics;
- id is announced as the new canonical field;
- status retains its string type;
- statusDetails is an additional field;
- Documentation states which field is recommended and when the old field will be deprecated.

Only after obtaining evidence that consumers have migrated does the team consider removing the old field in a release/API version with a clear breaking roadmap.

### 4.3. Do Not Keep Two Fields That Diverge

If the response contains both id and customerId, the contract must state that they represent the same identifier. If one field can differ from the other, consumers will not know which field is authoritative.

It is best to maintain a single source of truth and serialize both aliases during the transition period. Tests must assert that both fields are identical.

## 5. Versioning: When Is a New Version Needed?

Versioning lets consumers select a compatible contract, but adding versions also creates maintenance costs.

### 5.1. Semantic Versioning

For packages/libraries applying SemVer:

- **PATCH:** compatible bug fixes, without changing the public API in a way that breaks consumers;
- **MINOR:** adding backward-compatible functionality according to the package's policy;
- **MAJOR:** incompatible changes.

SemVer alone does not solve compatibility. You must define:

- Which public surface counts as the API;
- Whether behavior is guaranteed;
- Whether pre-1.0 packages follow a different policy;
- Whether transitive dependencies have an impact;
- Whether there are separate generated types/SDKs.

A change can be minor by type signature yet breaking in runtime behavior. SemVer is only useful when the team classifies changes honestly.

### 5.2. HTTP API Versioning

Common approaches:

| Approach | Example | Characteristics |
| --- | --- | --- |
| URI version | /v1/customers, /v2/customers | Easy to observe and route |
| Header version | Accept: application/vnd.example.v2+json | Stable URLs; client must send header |
| Media type/schema version | Content negotiation | Suitable for differing representations |
| Query version | ?api-version=2 | Easy to use, but requires caching and URL management |

Choose one consistent mechanism. Do not create a new version merely because the implementation was refactored internally; versions reflect contract changes observable by consumers.

### 5.3. Event Versioning

Events can live for a long time in queues, logs, or data lakes. A new consumer may read events emitted months earlier. You must define:

- Event type and schema version;
- Whether consumers can ignore unknown fields;
- Which fields are required;
- Whether old payloads are kept for replay;
- Whether migrations or upcasters exist;
- Event ordering and idempotency semantics.

Renaming a field in an event can affect consumers that run infrequently, even after the HTTP API migration is complete.

### 5.4. Avoid Maintaining Too Many Major Versions

Each major version may require:

- Separate routing and deployment;
- Separate schemas/models;
- Separate tests;
- Documentation;
- Security patches;
- Support and telemetry;
- Migration guides;
- Monitoring and a deprecation process.

If v1 and v2 run side by side for a long time, the producer must handle two contracts. Prefer compatible changes when possible, and create a major version only when the change truly requires it.

## 6. Deprecation: Announcing Before Removal

**Deprecation** means an API/field/behavior still functions, is not recommended for new integrations, and is scheduled for end-of-support. Deprecation does not mean immediate removal.

A useful deprecation notice must state:

- What element is deprecated;
- Why;
- What replaces it;
- Any semantic differences;
- Which version/date it takes effect;
- The support window;
- A link to the migration guide;
- Support channels or owners.

### 6.1. Deprecation Documentation Example

~~~text
Deprecated: response field customerId

Replacement: id

Meaning: both fields identify the same customer resource.

Compatibility: customerId remains available during the
v1 migration window. New integrations should use id.

Removal: only in a separately announced breaking release.

Migration: read id; if supporting older deployments,
fall back to customerId when id is absent.
~~~

Notices must align with reality. Do not announce a removal date if the team does not yet have a plan and capacity to support it.

### 6.2. HTTP Deprecation Headers

Some APIs use response headers such as Deprecation, Sunset, or Link to communicate status and documentation. They are useful when consumers/monitoring read headers, but **they do not replace changelogs, email notices, migration guides, or direct communication with owners**.

Illustrative example:

~~~http
Deprecation: @2030-06-01T00:00:00Z
Sunset: Tue, 01 Dec 2030 00:00:00 GMT
Link: <https://api.example.test/docs/migrations/customer-id>; rel="deprecation"
~~~

Formatting and implementation must follow the system's standards/API gateway. Do not emit headers with fake dates or non-existent URLs.

### 6.3. Deprecation Cannot Rely Solely on Request Counts

A consumer may only call an API quarterly or run only during peak seasons. Seeing zero traffic for 30 days does not prove an API is no longer in use.

Combine:

- Registry/API keys;
- Integration owners;
- Consumer versions;
- Support/partner confirmation;
- Known operational schedules;
- Request telemetry over a sufficiently long window;
- Multi-channel announcements.

If all consumers cannot be identified, a safer policy or a longer support window is required.

## 7. The Expand–Migrate–Contract Strategy

A safe way to transition a public contract is to split it into three phases:

1. **Expand:** add the new capability while the old contract continues working;
2. **Migrate:** move consumers to the new contract;
3. **Contract:** remove the old contract once there is sufficient evidence and in accordance with policy.

### 7.1. Transition Diagram

~~~mermaid
flowchart TD
    A["Contract v1 active"] --> B["EXPAND: add new field/API"]
    B --> C["Keep v1 and v2/new alias running together"]
    C --> D["MIGRATE: update consumers by group"]
    D --> E["Monitor traffic, errors, and owner confirmations"]
    E --> F{"Old consumers migrated and window elapsed?"}
    F -- "Not yet" --> D
    F -- "Sufficient evidence" --> G["CONTRACT: deprecate then remove per policy"]
    G --> H["Keep only the newly supported contract"]
~~~

### 7.2. Expand

Examples:

- Add id while keeping customerId;
- Add a new endpoint while keeping the old endpoint;
- Add event schema v2 and continue emitting/reading v1 as planned;
- Add an optional request field with a compatible default;
- Have a new SDK support the new method while the old method remains functional.

Do not change the semantics of the old field during the expand phase. Both fields must have a clear mapping.

### 7.3. Migrate

Migrate consumers in a controllable order:

- Internal consumers;
- Official SDKs;
- Partners with integration owners;
- Low-traffic or scheduled consumers;
- Consumers without clear owners.

Adapters or compatibility layers may be provided. However, adapters must have an expiration date and an owner to avoid becoming permanent legacy code.

### 7.4. Contract

Remove the old part only when:

- The announced support window has expired;
- Key consumers have migrated or have a clear disposition decision;
- Telemetry shows no legacy traffic over an appropriate observation period;
- There are no remaining old events to replay or archived payloads to read;
- A migration/rollback plan is in place;
- Security/legal/contractual obligations permit removal.

If evidence is insufficient, continue supporting it or record an explicit risk decision with an accountable owner. Never silently delete an API.

## 8. Consumer-Driven Contract Tests

Unit tests in the producer only verify the implementation against the producer's assumptions. They do not prove that every consumer interprets the payload the same way.

**Consumer-driven contract tests (CDC)** describe the parts of the provider contract that a consumer actually uses, and then verify that the provider still satisfies those expectations.

### 8.1. Consumer Contract Example

Consumer A only needs:

- id as a string;
- displayName as a string;
- status as a value within the set the consumer handles;
- Response with an appropriate status code.

Consumer B also needs:

- the customerId alias;
- status string;
- createdAt in ISO 8601 format.

Two consumers can have different contracts. The provider needs to know which parts are real dependencies.

### 8.2. Contract Tests Are Not Full-Response Snapshots

A large snapshot can fail when an unrelated field is added. Consumer-driven contracts should focus on:

- Fields read by the consumer;
- Data types and constraints;
- Error/status behavior;
- Required semantics;
- Headers/auth if affected;
- Side effects or timing the consumer relies on.

Do not ignore new fields if a consumer's strict parser requires a closed schema; that must be modeled as an explicit contract.

### 8.3. Provider Response Test Example

~~~ts
// customer-api.contract.test.ts
import { describe, expect, it } from "vitest";

type CustomerResponse = {
  id: string;
  customerId: string;
  displayName: string;
  status: "active" | "suspended";
};

async function getCustomerResponse(
  customerId: string
): Promise<CustomerResponse> {
  // In a real project, call the handler/provider test fixture.
  return {
    id: customerId,
    customerId,
    displayName: "An",
    status: "active",
  };
}

describe("consumer contract: customer summary", () => {
  it("keeps the legacy alias and canonical field consistent", async () => {
    const response = await getCustomerResponse("cus-42");

    expect(typeof response.id).toBe("string");
    expect(response.customerId).toBe(response.id);
    expect(typeof response.displayName).toBe("string");
    expect(["active", "suspended"]).toContain(response.status);
  });
});
~~~

This is an **illustrative test** on a response fixture, not a full CDC and not run against a real provider. In a real system, tests must invoke the provider handler or inspect published artifacts/schemas; testing only a hand-crafted object literal does not protect serialization or routing.

### 8.4. Provider Verification

Provider verification verifies that the provider's implementation satisfies the contracts published by consumers. With multiple consumers:

- Store contracts by consumer/version;
- Run verification in CI or the release pipeline;
- Report which contract failed;
- Manage stale contracts/retired consumers;
- Avoid letting unmaintained consumer contracts become an indefinite blocker.

CDC helps reduce surprises, but it cannot discover unregistered consumers on its own.

## 9. Schema Evolution for JSON and Events

### 9.1. Adding an Optional Field

A response may add:

~~~json
{
  "id": "cus-42",
  "displayName": "An",
  "locale": "vi-VN"
}
~~~

Compatibility conditions depend on the consumer:

- Consumers ignore unknown fields;
- Schemas do not forbid additional fields;
- Defaults/semantics of old fields do not change;
- Sensitive data outside the contract is not exposed;
- SDK/type generation does not break consumers.

### 9.2. Adding a Required Field in a Request

If the server starts requiring:

~~~json
{
  "customerId": "cus-42",
  "region": "VN"
}
~~~

older clients sending only customerId will be rejected. You can expand by letting the server allow a missing field with a compatible default, collecting consumer usage, and only making it required in a major version if truly necessary.

### 9.3. Enums and Unknown Values

For response enums, consumers should consider:

~~~ts
type KnownStatus =
  | "pending"
  | "authorized"
  | "captured";

function displayStatus(value: string): string {
  switch (value as KnownStatus) {
    case "pending": return "Pending";
    case "authorized": return "Authorized";
    case "captured": return "Captured";
    default: return "Unsupported status";
  }
}
~~~

In production code, validate/parse unknown values rather than casting without verification. A string type or a Known | Unknown wrapper may be more appropriate than a closed union if the server is allowed to expand statuses without bumping the version.

### 9.4. Events Must Support Replay

Events may be read after the producer has deployed multiple versions. Required:

- Stable Event ID;
- Event type and schema version;
- Timestamp/correlation ID;
- Event semantics;
- Consumer idempotency;
- Unknown fields/enum policy;
- Upcaster or adapter if old payloads need to be read.

Do not change the meaning of an already-emitted event type. If the meaning changes, create a new event type/version and a clear migration.

## 10. SDK and Package Compatibility

A public SDK has both a source API and runtime behavior.

### 10.1. Safer Method Renaming via Alias

~~~ts
export class CustomerClient {
  async fetchCustomer(id: string): Promise<Customer> {
    return this.transport.get("/customers/" + id);
  }

  /** @deprecated Use fetchCustomer. */
  async getCustomer(id: string): Promise<Customer> {
    return this.fetchCustomer(id);
  }
}
~~~

An alias preserves source compatibility during the transition period. Documentation and release notes must clearly specify the deprecated method, its replacement, and the planned removal version. Do not create mutual recursion between the two methods.

### 10.2. Changing Types

Changing:

~~~ts
type CreateCustomerInput = {
  name: string;
};
~~~

to:

~~~ts
type CreateCustomerInput = {
  name: string;
  region: string;
};
~~~

can be breaking because older consumers do not pass region. If a compatible default exists, add it as optional first:

~~~ts
type CreateCustomerInput = {
  name: string;
  region?: string;
};
~~~

Only consider making the field required in a major release after a migration window. If a safe default cannot be inferred, you must ask the consumer or provide a new endpoint/version.

### 10.3. Export Surface

A package can accidentally turn a helper into public API if exported from the root:

~~~ts
export { CustomerClient } from "./customer-client";
export { normalizeInternalStatus } from "./internal/normalize-status";
~~~

If consumers start importing the helper, the team may have to maintain it long-term. Deliberately manage the public export surface and mark internal APIs.

### 10.4. SDK Runtime Behavior

A method that keeps its signature while changing:

- Default retries;
- Timeouts;
- Default headers;
- How undefined/null are serialized;
- Throw/reject behavior;
- Logging/redaction;
- Token refresh behavior;

can also break consumers. Compatibility tests need to check runtime behavior, not just type declarations.

## 11. Database and File Format Compatibility

A public contract might not be HTTP. Some systems provide CSV files, JSONL, database views, or schemas downloaded by consumers.

### 11.1. File Exports

Changing a CSV header from customer_id to id can break downstream pipelines. You can add the new column first, keep the old column during the transition period, publish the schema/version, and retire the old column on schedule.

Do not change column order if consumers read by position instead of name. A change that looks like mere formatting can still be a wire break.

### 11.2. Database Schema Expand–Contract

A safe migration typically:

1. Adds a new column that is nullable or has a compatible default;
2. Deploys code that can read/write both old and new schemas;
3. Backfills data;
4. Switches consumers to the new column;
5. Monitors data/traffic;
6. Stops writing the old column;
7. Drops the old column only when no consumers depend on it.

If external consumers access database views, stored procedures, or replicas, schema migrations must account for those consumers too. Do not inspect only the ORM inside the repository.

### 11.3. File Formats Need Versioning

An export may include:

~~~json
{
  "schemaVersion": 1,
  "generatedAt": "2030-01-01T00:00:00Z",
  "customers": []
}
~~~

Versioning helps importers choose the right parser. However, versioning does not replace schema documentation, backward readers, and test fixtures of legacy data.

## 12. Migration Planning for Out-of-Repo Consumers

External consumers cannot be updated in a single shared commit. A migration process with owners and observability is required.

### 12.1. Inventory Consumers

Gather from:

- API key/client registrations;
- Partner integration registries;
- SDK download/version telemetry if available;
- Webhook subscriptions;
- Per-client request logs;
- Support tickets and account owners;
- Deployment documentation;
- Consumers running on batch/seasonal schedules.

Record the confidence level. "No observed traffic" is different from "confirmed that the consumer has stopped using it".

### 12.2. Classify Risk Levels

| Consumer Group | Risk | Handling Approach |
| --- | --- | --- |
| Internal, same release train | Can coordinate updates | Migrate synchronously if pipelines allow |
| Partners with clear owners | Can notify and support | Pilot, deadline, and confirmation |
| Widely distributed SDK | Multiple versions running | Keep aliases/compatibility layer; release major when needed |
| Low-traffic consumers | Easy to miss | Monitor longer, contact owner |
| Unidentified consumers | Cannot verify migration | Keep compatibility longer or establish explicit risk sunset plan |
| Asynchronous event consumers | May read old messages long-term | Keep schema readers/upcasters and test replay |

### 12.3. Migration Guides Need Actionable Steps

A good migration guide includes:

- Before/after code;
- Sample requests/responses;
- Old fields/methods and replacements;
- Behavioral changes;
- Error mapping;
- Support timeline;
- How to test integration;
- How to roll back or use compatibility mode;
- Issue reporting channels.

Avoid merely writing "please upgrade to v2". Consumers need to know exactly what to change and how to verify.

### 12.4. Pilot Before Broad Rollout

For risky changes, choose a consumer with an owner and a test environment:

1. Run contract tests;
2. Deploy canary;
3. Monitor errors and semantics;
4. Verify data/results;
5. Expand to other consumers.

A pilot does not prove all consumers are safe, but it helps catch migration issues before broad impact.

## 13. Rollout, Rollback, and Compatibility Window

### 13.1. Rollout Based on Observability

Options include:

- Feature flags for new behavior;
- Dual-read or dual-write during transition;
- Per-client/tenant canary;
- Shadow traffic if it causes no side effects;
- Version routing;
- Dashboards by client/version/error;
- Kill switches or fallbacks.

Do not use shadow traffic for commands with side effects such as capturing payments without appropriate sandboxing/idempotency.

### 13.2. Rollback Must Be Designed Upfront

A migration may deploy new code and then backfill data. Rolling back code does not automatically reverse modified data. Determine:

- Can old code read the new schema?
- Can dual-write cause divergence?
- Are backups/snapshots available?
- Is there a safe reverse migration?
- Have consumers already sent requests under the new schema?
- Have new events already been emitted and processed by consumers?

Sometimes the safe rollback is to **roll forward with an adapter** rather than downgrading immediately.

### 13.3. Compatibility Window

The support window should be based on:

- SLAs/contracts with partners;
- Consumer release cycles;
- API usage frequency;
- Data criticality;
- Traffic observability;
- Cost of maintaining multiple versions;
- Security/legal obligations.

There is no single number of days right for every API. Announce a deadline that gives consumers time to plan and keep a buffer for scheduled consumers.

## 14. Security and Privacy Are Also Compatibility

Security changes sometimes force breaking compatibility, but risk must be managed deliberately.

Examples:

- Revoking weak auth schemes;
- Requiring new scopes/permissions;
- Shortening token lifetimes;
- Removing sensitive fields from responses;
- Changing webhook signing methods;
- Requiring newer TLS versions;
- Restricting IPs or tenants.

You should not keep unsafe behavior solely for compatibility. However, you must:

- Assess threats and affected data;
- Identify impacted consumers;
- Provide a safe transition mechanism;
- Notify and support to the extent possible;
- Document why an urgent change is necessary;
- Test both permitted and denied access.

If an old field exposes sensitive data, keeping an alias may be inappropriate. In that case, prioritize data protection, reduce exposure, and execute an appropriate incident/communication plan.

## 15. Anti-Patterns When Maintaining Compatibility

### 15.1. Keeping Aliases Indefinitely

Old fields/methods remain forever, and no one knows whether consumers still use them. The API surface bloats and every change must support multiple call paths.

**How to handle:** attach an owner, deprecation date, usage telemetry, and removal criteria. If consumers cannot be identified, any long-term support decision must be explicitly documented.

### 15.2. Dual-Writing Without Consistency Checks

The producer writes id and customerId through two separate paths, allowing them to diverge.

**How to handle:** establish a canonical data source, serialize aliases from the same value; test the invariant and monitor mismatches.

### 15.3. Creating v2 for Every Change

Even a new optional field spawns /v2, doubling routing, docs, and support.

**How to handle:** prefer additive compatible changes when consumer contracts allow. Create a major version when semantics or shape genuinely require a break.

### 15.4. Changing Behavior While Keeping the Schema

Status "paid" changes meaning from authorized to captured while the schema stays the same.

**How to handle:** treat semantics as part of the contract; introduce a clear new status/event or version and document migration.

### 15.5. Deprecating Without a Replacement

Consumers receive warnings but do not know what to migrate to.

**How to handle:** publish the replacement, examples, migration guide, and timeline.

### 15.6. Relying on Short-Term Telemetry

Seeing no requests for a few weeks and deleting an endpoint, even though a partner runs only at quarter-end.

**How to handle:** check operational schedules, registries, and owner confirmation; choose an adequate observation window.

### 15.7. Contract Tests Only Testing Hand-Crafted Fixtures

Testing a literal response object without calling the provider or serializer passes even when the actual endpoint returns different fields.

**How to handle:** test actual handlers/providers, schema artifacts, and consumer verification.

### 15.8. Keeping the Old API Without Keeping Semantics

The old alias still exists, but defaults/errors/side effects have changed.

**How to handle:** compatibility must preserve required behavior, not just names and types.

### 15.9. Compatibility Layer Becoming the Home for New Business Logic

The old adapter starts calculating prices, mutating state, or deciding access permissions.

**How to handle:** keep adapters focused on mapping; business rules belong to domain/application owners. Set an expiration and dedicated tests for the compatibility layer.

## 16. Review Workflow for a Public API Change

~~~mermaid
flowchart TD
    A["Propose API change"] --> B["Identify public surface and consumers"]
    B --> C["Compare old/new contracts"]
    C --> D["Assess source, wire, behavior, data, operational impact"]
    D --> E{"Breaking change?"}
    E -- "No" --> F["Check strict parsers, enums, and behavior"]
    E -- "Yes" --> G["Design versioning/deprecation/migration"]
    F --> H["Contract tests and schema validation"]
    G --> H
    H --> I["Pilot/canary and telemetry"]
    I --> J{"Consumers migrated safely?"}
    J -- "Not yet" --> K["Keep compatibility, fix migration"]
    K --> I
    J -- "Yes" --> L["Release and monitor"]
    L --> M["Retire legacy per policy"]
~~~

### Step 1 — Identify the Public Surface

List endpoints, methods, fields, events, schemas, auth, defaults, errors, and operational limits observable by consumers.

### Step 2 — Identify Consumers

Locate internal callers, partners, SDKs, webhook subscribers, scheduled importers, and low-activity consumers. Flag unknowns.

### Step 3 — Compare Old and New Contracts

Do not merely diff OpenAPI/TypeScript types. Examine behavior, defaults, ordering, errors, time, currency, idempotency, and security.

### Step 4 — Classify Compatibility

Document source, wire, behavioral, data, and operational compatibility. If inconclusive, treat it as a risk requiring verification.

### Step 5 — Choose a Strategy

- Preserve contract and add capability;
- Alias/deprecation;
- Expand–migrate–contract;
- New version;
- Compatibility adapter;
- Emergency breaking change with mitigation.

### Step 6 — Write Tests and Migration Guide

Run provider tests, consumer contract tests, schema validation, and integration tests. Document before/after clearly.

### Step 7 — Pilot and Rollout

Select representative consumers, monitor errors, run canary, and prepare a rollback/roll-forward plan.

### Step 8 — Controlled Legacy Contraction

Remove legacy elements only when support conditions are satisfied and an accountable owner confirms.

## 17. Metrics for Tracking Compatibility

| Evidence/Metric | Question | Limitation |
| --- | --- | --- |
| **Request count by client/version** | Which consumers still use the old contract? | Absence of traffic does not prove disuse |
| **Error rate by version** | Is the new version increasing consumer errors? | Need to distinguish client vs. server errors |
| **Unknown enum/field frequency** | Are consumers hitting unsupported values? | Logging may be missing or sampled |
| **Deprecated endpoint usage** | Have consumers migrated? | Seasonal consumers need long observation windows |
| **SDK adoption** | Have clients upgraded versions? | User-Agent/version may be unreliable |
| **Contract verification status** | Does the provider still meet consumer contracts? | Covers only registered consumers |
| **Webhook delivery/retry** | Are consumers processing the new event schema? | Successful delivery does not guarantee business processing succeeded |
| **Migration completion** | Have consumer owners confirmed? | Must also verify ownerless consumers |
| **Compatibility adapter usage** | Is the legacy path still being called? | Adapters may be invoked through multiple layers |
| **Support incidents** | Did the change cause integration failures? | Incident reporting has latency |
| **Data mismatch across aliases** | Is dual-field mapping consistent? | Must verify against source of truth |
| **Version maintenance cost** | How much effort to maintain parallel versions? | Must weigh against business value and obligations |

Never rely on a single metric to decide on API removal. Combine telemetry, registries, consumer confirmation, and support obligations.

## 18. Practice Scenarios

### Scenario A — Renaming a JSON Field

An API changes customerId to id; all internal tests pass.

**Hint:** treat this as a breaking wire change if the old field is removed. Expand with an alias, identify consumers, run contract tests, and provide a deprecation window before removal.

### Scenario B — Adding a Status Enum Value

The server adds "refunded" to a response enum. A TypeScript client uses an exhaustive switch.

**Hint:** add unknown-value handling or an appropriate version/contract; check actual consumers. Additive enums are not always safe.

### Scenario C — Changing Default Sort Order

The API returns the same fields, but the default changes from createdAt desc to createdAt asc.

**Hint:** behavioral breaking change. Keep the old default and add a sort option, or version the contract if the default must change.

### Scenario D — Adding a Required Request Field

The server starts requiring region; older clients do not send it.

**Hint:** expand with an optional field/compatible default if business logic allows, collect data, migrate clients, and only consider making it required in a major release.

### Scenario E — Changing Payment Status Semantics

paid previously meant authorized and now means captured.

**Hint:** do not reuse the same status name with a new meaning. Introduce a clear status/event, migration, and consumer verification.

### Scenario F — Renaming an SDK Method

The SDK removes getCustomer and leaves only fetchCustomer.

**Hint:** keep a deprecated alias during the compatibility window; update docs/changelog and release a major version upon removal.

### Scenario G — No Traffic on an Old Endpoint

An endpoint has had no requests for 45 days, but one partner runs a quarterly batch job.

**Hint:** telemetry is insufficient. Check operational schedules, integration owners, and observation periods before sunsetting.

### Scenario H — Adding a Response Field with a Strict Partner Parser

A partner uses a schema with additionalProperties: false and rejects the new response.

**Hint:** check consumer contracts before assuming additive fields are safe. Consider a version/opt-in representation or coordinate with the partner to upgrade their schema.

### Scenario I — Webhook Events Are Replayed

A consumer replays old events after the producer changed the schema.

**Hint:** keep readers/upcasters for old payloads, event versions, and idempotency. Do not test only new events.

### Scenario J — Removing a Sensitive Field

An old response field exposes information that is no longer permitted to be shared.

**Hint:** security/privacy may require a rapid breaking change. Prioritize reducing exposure, assess threats, notify, and support appropriate migration; never retain sensitive data merely for compatibility.

### Scenario K — Renaming a Database Column

A migration renames customer_id to id while a partner reads a database view.

**Hint:** DB schemas/views are public contracts for that partner. Use expand–migrate–contract, compatible views/aliases, and verify consumers before dropping the column.

### Scenario L — Adding an Optional Field That Changes the Default

The server adds includeArchived with default true, whereas previously the endpoint returned only active records.

**Hint:** changing the default causes a behavioral break. Keep the old default or introduce a new option with a compatible default; document semantics.

## 19. Public API Compatibility Checklist

- [ ] Identified the public boundary and consumers that may reside outside the repository.
- [ ] Listed endpoints, fields, methods, events, file formats, auth, errors, and defaults.
- [ ] Distinguished source, binary, wire, behavioral, data, and operational compatibility.
- [ ] Checked for breaking changes in data types, enums, units, timing, ordering, and retries.
- [ ] Checked strict parsers, exhaustive switches, and closed consumer schemas.
- [ ] Did not assume "adding a field/enum" is always compatible.
- [ ] Compared old/new contracts and documented semantics clearly.
- [ ] Chose additive change, alias, deprecation, or a new version with clear rationale.
- [ ] Prepared a migration guide with before/after, deadlines, and verification steps.
- [ ] Added consumer-driven contract tests or equivalent consumer verification.
- [ ] Tested actual provider serialization/handlers, not just hand-crafted fixtures.
- [ ] Used expand–migrate–contract if multi-phase transition is required.
- [ ] Accounted for low-traffic, scheduled, or ownerless consumers.
- [ ] Prepared rollout, canary, rollback/roll-forward, and observability.
- [ ] Defined the compatibility window based on SLAs, release cycles, and risk.
- [ ] Preserved old event semantics for replay or provided upcasters.
- [ ] Checked security/privacy and avoided keeping dangerous data just for compatibility.
- [ ] Assigned an owner and removal criteria for legacy aliases/versions.

### Key Takeaways

**A public API is a contract with consumers the producer may not be able to see.** Renaming fields, adding enums, changing defaults, units, status semantics, auth, or event timing can break integrations even when internal code compiles and tests pass. Identify the public surface, classify source/wire/behavioral/data compatibility, discover consumers via registries and telemetry, and choose additive changes, aliases, deprecation, or a new version. When transition is needed, apply **expand–migrate–contract**, contract tests, migration guides, pilots, and an owner-backed support window. Retire the old contract only with sufficient evidence after accounting for low-activity consumers, event replay, security, and rollback. **Maintaining compatibility does not mean never changing; it means changing with a clear roadmap so consumers can transition safely.**
