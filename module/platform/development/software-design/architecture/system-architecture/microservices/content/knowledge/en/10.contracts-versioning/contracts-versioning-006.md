# API Versioning and Deprecation Lifecycle

## 1. Why Do APIs Need Versioning and Deprecation Strategies?

In a microservices system, APIs and events are **contracts between independently deployable parties**. A producer may upgrade on Monday while a consumer still runs last month's release, external partners deploy quarterly, and mobile apps can live on user devices for years. Changing an API is therefore not merely editing a controller, DTO, or route; it impacts **expectations around data, behavior, error codes, security, performance, and business workflows** in dependent systems.

If an incompatible change is made without a plan, a service deployment can cause running consumers to fail data parsing, misinterpret statuses, miscalculate money, or fail to know whether to retry or stop. Conversely, keeping every version forever increases maintenance, testing, security, storage, and operational costs.

**API versioning** is the practice of defining, publishing, and governing contract evolution so producers and consumers can upgrade intentionally.

**Deprecation lifecycle** is the sequence of activities from announcing that a capability or version is no longer recommended, through a transition window, to shutting it down or ending support under an explicit policy.

Both serve one goal: **enabling technological and business-model changes without turning every release into an event forcing all consumers to update simultaneously**.

### 1.1. Questions to Answer

- Does the version apply to the **contract**, representation, route, or entire product?
- Which changes are compatible with old clients, and which break behavior?
- Who is responsible for approving and publishing versions?
- Through which channels are consumers notified, and how long is the transition window?
- How do we identify consumers still using old versions?
- When is something marked deprecated, when does support expire, and when is the endpoint actually turned off?
- During parallel operation, how are data and state preserved?
- What if a consumer cannot upgrade before the sunset date?
- Which criteria and evidence permit removing old code, routes, schemas, or topics?

### 1.2. Distinguishing Key Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| Implementation version | Internal build/deployment version | `order-service 3.18.2` |
| API contract version | Interface and behavior version used by consumers | Order API v1, v2 |
| Schema version | Payload/request/event structural version | `OrderCreated` schema v3 |
| Resource version | State version of a resource for concurrency control | `ETag "order-1001-v7"` |
| Consumer version | Application version calling the API | mobile app 6.4 |
| Deprecation | Feature/version no longer recommended for new integrations | API v1 deprecated |
| Sunset | Projected milestone when the API/capability may cease availability | v1 scheduled to stop serving |
| Retirement | Operational act of stopping service | v1 route removed |
| End of support | Expiration of maintenance/support commitments per policy | No more routine changes for v1 |

**API version does not equal deployed application version.** Order Service can release dozens of times while keeping the v1 API contract compatible. Conversely, a single deployment can serve both v1 and v2 concurrently.

**Deprecation does not mean immediate deletion.** An endpoint can be marked discouraged for new integrations while remaining operational during a transition period. **Sunset** signals when availability may end; **retirement** is the actual removal action.

## 2. What Does an API Contract Encompass?

An API contract is not just an OpenAPI schema or JSON file. It includes everything consumers are permitted to rely on:

1. **Access mechanics:** hostname, URI, HTTP method, headers, query parameters, media types, and authentication mechanisms.
2. **Data structure:** fields, data types, required/optional, nullability, enums, IDs, currency and timestamp formats.
3. **Business semantics:** status meanings, state transition conditions, quantity limits, concurrency behavior.
4. **HTTP responses:** status codes, response headers, error codes, pagination, cache validators, idempotency.
5. **Communication guarantees:** timeouts, rate limits, retry behavior, consistency, and availability where published.
6. **Access control:** scopes/permissions, tenant boundaries, how unauthorized resources are hidden.
7. **Operational policies:** supported versions, notice periods, deprecation schedules, and support contacts.

For example, keeping `GET /orders/{id}` and field `status: string` unchanged while shifting the meaning of `CONFIRMED` from "order accepted" to "funds captured" is a **semantic** contract-breaking change even though the JSON did not change at all.

Similarly, changing `amount` from VND to thousands of VND without updating the name/contract is dangerous despite keeping the `number` type.

### 2.1. Contracts Must Be Verified by Behavior

An OpenAPI document can state `status` is a string without sufficiently specifying valid statuses or state transitions. For critical APIs, supplement with:

- Business success/failure examples.
- State matrices and allowed transition conditions.
- Idempotency rules and timeout handling.
- Error codes clients can branch on programmatically.
- Contract/integration tests, especially cases risking data or money corruption.

In other words, **the schema is part of the contract, not the whole contract**.

## 3. Backward, Forward, and Semantic Compatibility

### 3.1. Backward Compatibility

A change is **backward compatible** when consumers operating against the old contract continue functioning as expected after the provider upgrades, within published commitments.

For example, a producer adds an optional `estimatedDeliveryAt` response field, and old clients ignoring unknown fields continue reading orders as before. That can be compatible with old clients.

However, if old clients use a strict deserializer rejecting any unfamiliar field, this change still causes failures. Compatibility must therefore be evaluated against **real consumers**, not just theoretical rules.

### 3.2. Forward Compatibility

A consumer is designed to be **forward compatible** when it reasonably handles data from a future producer across anticipated changes—for example, not crashing on unknown fields, handling `UNKNOWN` enum branches, and not assuming enums stay closed forever.

Not every future change can be made compatible. If monetary rules shift meaning, a flexible parser cannot protect business logic on its own.

### 3.3. Syntactic and Semantic Compatibility

| Change | Potential Impact | What to Verify |
| --- | --- | --- |
| Add optional response field | Usually easy to keep compatible | Do clients ignore unknown fields? |
| Remove an active response field | Usually breaking | Which consumers still use the field? |
| Rename field | Breaking unless old name is supported | Is there a temporary alias/translation? |
| Change string to number | Usually breaking | Parsers, IDs, and precision |
| Change currency unit | Semantically breaking | Currency, scale, arithmetic |
| Add enum value | Potentially breaking | Do exhaustive switches have an unknown branch? |
| Make input required | Usually breaking | Do old consumers supply enough data? |
| Add optional input | Usually easy to keep compatible | Does default preserve old behavior? |
| Change HTTP status code | Potentially breaking | Do clients branch on status codes? |
| Change error code | Potentially breaking | Do retries/UI/alerts depend on the code? |
| Change pagination default | Potentially behavior-breaking | Do clients assume order/count? |
| Switch synchronous to `202` | Potentially breaking | Do clients know to poll the operation? |
| Tighten permissions | Potentially breaking | Which new scopes do valid clients need? |
| Lower rate limit | Potentially operationally breaking | Do current bursts and retries still fit? |

**Compatibility is a property of the producer–consumer relationship over time**, not just a diff between two JSON files.

### 3.4. Contracts and Implementations Have Different Lifecycles

Refactoring from Spring MVC to WebFlux, swapping databases, or moving deployments to Kubernetes does not by itself require API v2 if the contract holds. Conversely, a tiny code change can break the contract if field semantics shift.

Do not use deployment version numbers to infer API compatibility. Clients should depend only on what is in the published contract.

## 4. What Constitutes a Breaking Change?

A **breaking change** is a change risking errors or wrong business outcomes for a valid consumer following the supported contract if that consumer is not modified.

### 4.1. Request Breaking Changes

- Removing or renaming an endpoint.
- Changing HTTP method, e.g., `GET` to `POST`, without maintaining the old method.
- Turning a previously optional query/body field into required.
- Changing field type, format, default value, or interpretation.
- Restricting previously valid values.
- Changing auth/authorization mechanisms that current consumers cannot satisfy.
- Changing idempotency key format or validity scope incompatibly.

### 4.2. Response Breaking Changes

- Removing or renaming a published field.
- Changing a required field into potentially absent without a migration path.
- Changing type, nullability, or units.
- Changing HTTP status codes or response bodies unexpectedly.
- Changing status or error code meanings.
- Changing default list ordering relied upon by clients.
- Adding business statuses that clients do not yet handle.
- Degrading consistency or latencies past committed SLAs.

### 4.3. Non-Schema Breaking Changes

Switching from `201 Created` with `Location` to `202 Accepted` with an operation resource can be a major contract change: old clients think creation is complete when work is still pending.

Similarly, a payment endpoint that previously returned final results within 3 seconds but now returns `PENDING` can force clients to rewrite UI and reconciliation flows.

**Never rely on "JSON parses so it isn't breaking."** Ask: *can an existing compliant consumer still make the right business decision after this change?*

## 5. When Should a New API Version Be Created?

Not every change needs v2. Creating a new version increases the surface requiring maintenance, docs, testing, and monitoring.

A decision guide:

~~~text
Proposed change
       |
       v
Breaks valid existing consumers?
       |
       +-- No --> Roll out compatibly on current contract
       |          + test key consumers
       |
       +-- Yes -> Can old and new meanings be temporarily co-supported?
                       |
                       +-- Yes -> Expand -> Migrate -> Contract
                       |
                       +-- No, or semantics diverge clearly
                                  |
                                  v
                          Propose new version
                          + parallel support window
                          + migration guide
                          + deprecation plan
~~~

**Creating a new version fits when** major semantic changes occur, domain models are re-split, request/response structures cannot simultaneously satisfy both consumer groups, or security/behavioral shifts require controlled migration.

**A new version is not strictly needed when** adding optional fields, adding new endpoints, improving performance without altering the contract, or fixing bugs so the API behaves as the contract already promised.

However, a bug fix can still affect consumers accidentally relying on the old buggy behavior. Assess operational risk and transition steps even when the fix matches the spec.

## 6. REST API Versioning Strategies

No single versioning syntax fits every product. Choose one and keep it consistent across an API family.

### 6.1. Versioning in the URL Path

~~~http
GET /v1/orders/ORD-1001 HTTP/1.1
~~~

~~~http
GET /v2/orders/ORD-1001 HTTP/1.1
~~~

**Pros:**

- Easy to recognize, route, and observe.
- Documentation, examples, and cache routing are relatively straightforward.
- Partners can configure v1/v2 URLs independently.

**Cons:**

- Multiplies routes/contracts to maintain.
- Can cause code duplication if teams copy entire services per version.
- Places version inside resource URIs, requiring careful linking and redirect policies.

Do not automatically duplicate databases or deployments per URL version. Two versions can be two representation adapters over the same domain model when safe.

### 6.2. Versioning via Media Type / `Accept`

Illustrative example:

~~~http
GET /orders/ORD-1001 HTTP/1.1
Accept: application/vnd.example.order-v2+json
~~~

API returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/vnd.example.order-v2+json
Vary: Accept
~~~

**Pros:** keeps a single URI identifying the resource while placing version in the requested representation.

**Trade-offs:** client config, caching, and observability must account for headers; docs must explain media types; not all tools/teams find this ergonomic.

### 6.3. Versioning via Custom Header

An internal contract might define:

~~~http
GET /orders/ORD-1001 HTTP/1.1
X-Api-Version: 2
~~~

This is a **provider-defined convention**, not a universal HTTP standard. When used, standardize cache variations, gateway routing, testing, fallback when omitted, and version validation.

### 6.4. Versioning via Query Parameter

~~~http
GET /orders/ORD-1001?api-version=2 HTTP/1.1
~~~

Easy to test, yet mixes version selection into query parameters, requiring tight control over URIs, caches, and docs. May fit some systems, but avoid adding it inconsistently per endpoint.

### 6.5. Date-Based Versioning

Some APIs publish versions by date or release milestone, e.g., `2026-11-11`, instead of v1/v2. This works well when each date anchors a behavior/schema snapshot, provided selection rules and supported dates are specified; do not imply every arbitrary date is valid.

### 6.6. Comparing Options

| Option | Visibility in Logs/URLs | Preserves Resource URI | Applicability Conditions |
| --- | --- | --- | --- |
| Path `/v1`, `/v2` | High | Not strictly | Public APIs, simple routing tools |
| Media type `Accept` | Medium | Yes | APIs emphasizing representations and content negotiation |
| Custom header | Medium | Yes | Clear gateway/client governance |
| Query parameter | High in URL | URI varies by query | Systems with established consistent conventions |
| Unversioned additive evolution | No new version token | Yes | Compatibly evolving contracts, tolerant consumers |

More important than syntax is **defining versions, support scope, compatibility, documentation, and migration paths**.

## 7. What Role Does Semantic Versioning Play?

Semantic Versioning (SemVer) uses `MAJOR.MINOR.PATCH`, where major indicates incompatible changes to a software component's defined public API. It is helpful for libraries, SDKs, or contracts governed under this convention by the organization.

However:

- **Do not assume REST APIs must use SemVer.** APIs may use v1/v2 or date-based versions.
- **Do not equate OpenAPI document version with runtime version.** `info.version` can mark doc/contract revisions per team convention.
- **Do not assume minor bumps are always safe for every consumer** if those consumers fail to handle new fields/enums per contract.
- **Do not create a new major version on every deploy** for internal implementation changes.

If using SemVer for contracts, specify which changes map to `PATCH`/`MINOR`/`MAJOR`, exceptions, and approvers. Business semantics still require separate review.

## 8. Compatibility Between Producer and Consumer Versions

Because microservices release independently, production can simultaneously host new producer/old consumer and old producer/new consumer pairs.

### 8.1. Compatibility Matrix

| Producer | Consumer | What to Verify |
| --- | --- | --- |
| v1 | v1 | Baseline contract |
| v2 | v1 | Do old consumers still read and interpret new results correctly? |
| v1 | v2 | Do new consumers still work when the producer has not upgraded? |
| v2 | v2 | Is new behavior applied properly? |

All four pairs are not always mandatory, yet **deployment order** must follow the published matrix.

A practical rule: **expand producer capabilities before consumers require new capabilities**, then gradually migrate consumers, and finally drop old compatibility. If consumers must upgrade first, ensure they still handle old data/contracts.

### 8.2. Consumer-Driven Contract Testing

Each critical consumer can publish the expectations it genuinely needs from a provider, e.g.:

- `GET Order` returns ID and status with defined semantics.
- `PaymentCreated` carries amount/currency in the right units.
- API returns `409` on forbidden state transitions.
- Retries with the same idempotency key do not create a second transaction.

The provider verifies those expectations in CI/CD before release. Contract testing tools help, yet **the test cases and data semantics are what deserve trust**.

### 8.3. Unknown Fields and Unknown Enum Values

A consumer can ignore unused response fields, yet must not ignore unknown enum values if doing so leads to dangerous decisions.

For example, a new payment status `REQUIRES_REVIEW` must never default to `PAID`. For critical business logic, use an `UNKNOWN / NEEDS_RECONCILIATION` strategy rather than treating unfamiliar values as success.

## 9. Resource, Data, and Business Behavior Versioning

Versioning makes sense only when its scope is clear.

### 9.1. URIs and Resource Identity

An Order resource with ID `ORD-1001` can be represented by both API v1 and v2:

~~~text
GET /v1/orders/ORD-1001
GET /v2/orders/ORD-1001
~~~

Both URIs can retrieve **the same business entity** with different representations. Never create two separate physical orders simply because users call two API versions.

### 9.2. API Version Differs from `ETag`/Resource Version

An `ETag` or an Order's `version` field controls concurrent updates. It increments when resource state changes, **not when the API moves from v1 to v2**.

Example:

~~~http
GET /v2/orders/ORD-1001
ETag: "order-1001-state-9"
~~~

A `PATCH` request with `If-Match` can fail because state version changed, even when both producer and consumer are on API v2.

### 9.3. Shared Stored Data Can Serve Multiple Contracts

A service can maintain one primary domain model and map it to `OrderV1Response` and `OrderV2Response`. These adapters should be clean and covered by translation tests.

Do not assume **v1 = database v1** and **v2 = database v2**. Physically versioning databases per API route creates dual sources of truth unless careful translation/coordination exists.

## 10. Designing a Clear API Lifecycle

A lifecycle policy should define distinct states:

| State | Meaning | Expected Action |
| --- | --- | --- |
| Proposed / Preview | Under evaluation, subject to change | Do not apply production commitments like stable releases |
| Active / Supported | Recommended for use and supported | Backed by docs, tests, appropriate SLOs |
| Deprecated | Still operational, discouraged for new integrations | Announce and publish replacement path |
| Sunset Scheduled | Projected date to cease availability | Migration guide, schedule, and alerts to consumers |
| End of Support | Support ended per policy definition | Clarify whether security/incident fixes continue |
| Retired / Removed | No longer served | Old route/handler removed per plan |

Organizations need not use these exact names; agree on meanings and transition criteria.

**Deprecation** is a policy/recommendation, **sunset** is the projected date, and **retirement** is the actual implementation outcome. You can announce deprecation before knowing the sunset date, yet while critical clients remain, a migration plan must be settled before removal.

### 10.1. Illustrative Timeline

Suppose Order API v2 introduces incompatible changes:

| Example Date | v1 State | Activity |
| --- | --- | --- |
| 2026-12-01 | Supported | Publish v2, documentation, and SDK |
| 2027-01-15 | Deprecated | Announce no new integrations accepted on v1 |
| 2027-03-01 | Sunset Scheduled | Publish projected v1 shutdown schedule; notify consumers directly |
| 2027-06-01 | Migration deadline | Consumers complete migration or hold approved exceptions |
| 2027-07-01 | Retired if eligible | Remove v1 routes per approved plan |

**These dates are examples only**, not universal timelines for every API. Notice periods depend on partner contracts, client release cadence, mobile apps, real usage data, and business risk.

### 10.2. Policies Must Be More Than a Calendar Date

An end-of-support date is insufficient without **consumer evidence** and migration support. Before retirement, verify:

- Which clients/partners still call v1.
- Usage across business cycles, including month-end/quarter-end jobs.
- Any open migration blockers.
- Whether business data exists that only v1 clients understand.
- Whether notifications and confirmations occurred per policy.
- Whether rollback or controlled extension plans exist if retirement causes major impact.

## 11. Publishing Deprecation and Sunset via Docs and HTTP

Deprecation must be **discoverable by both humans and tools**, not buried in an internal meeting.

### 11.1. Where to Announce

- Developer portal and API reference pages.
- Changelogs/release notes.
- Migration guides between versions.
- Direct emails/notices to integration owners, if applicable.
- Version usage and status dashboards.
- Appropriate response headers or metadata.
- SDK documentation, deprecation annotations, and tooling warnings where appropriate.

A good notice clearly states **what is deprecated, why, what replaces it, required actions, deadlines, impact of inaction, and support channels**.

### 11.2. `Deprecation` and `Sunset` Headers

The HTTP ecosystem has standardized signals for communicating deprecation/sunset. Follow the relevant specification formats and gateway/framework support.

Illustrative response for a v1 API:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1798761600
Sunset: Thu, 01 Jul 2027 00:00:00 GMT
Link: <https://api.example.com/docs/migrate-orders-v2>; rel="deprecation"
~~~

In the example, `Deprecation` uses structured date format, `Sunset` uses HTTP-date, and `Link` points to migration documentation. Values must reflect **actual published dates**; never copy illustrative timestamps into production. Headers do not replace direct outreach to key consumers.

When applying at an API Gateway, ensure headers appear only on actually deprecated routes/versions, not accidentally attached to v2 traffic. If CDNs/proxies cache responses, verify headers propagate and update on schedule.

### 11.3. Before and After the Sunset Milestone

Before sunset, v1 continues serving its contract for the committed window. After retirement, if a URI no longer has a resource or capability, the server may return `404 Not Found` or `410 Gone` (when known to be permanently removed), depending on API design and policy.

**Do not assume "on sunset day every request must return 410."** Actual behavior, redirects if any, docs, and support paths must be decided upfront to avoid broken redirects or masking important errors.

### 11.4. When Dates Change

If extensions are granted, update headers, docs, announcements, and operational plans consistently. Never let responses advertise one date, the developer portal another, and the ticketing system a third.

## 12. Choosing Support Policies and Transition Windows

Support durations should not be decided solely by the API team wanting lower maintenance costs.

### 12.1. Influencing Factors

1. **Consumer type:** continuously deployed internal microservices, quarterly B2B partners, unevenly updating mobile apps.
2. **Severity of break:** simple field rename vs. complete payment lifecycle overhaul.
3. **Business impact:** risk of lost orders, wrong charges, broken reconciliation vs. minor UI tweaks.
4. **Legal/contractual obligations:** notice periods, data retention, audits, partner SLAs.
5. **Parallel feasibility:** can adapters run v1/v2 together without creating dual sources of truth?
6. **Operational cost:** security patches, pipelines, logging, test matrices, observability, on-call.
7. **Data cycles:** month-end/year-end jobs or seasonal consumer processing.

### 12.2. Illustrative Internal Policy Tiers

An organization might define tiers:

- **Non-breaking update:** release through normal process with clear changelog.
- **Internal API breaking change:** publish v2, check consumer registry, coordinate across a few sprints.
- **Public API breaking change:** longer parallel support, migration guides, contractual notices, per-partner dashboards.
- **Emergency security retirement:** exception process with risk assessment and urgent notifications, potentially shortening windows when needed to protect the system.

This is a **policy model requiring internal approval**, not a default SLA for every organization.

### 12.3. Avoid Indefinite Maintenance by Default

A service may temporarily serve v1/v2 together, yet each version must have **an owner, security policy, removal criteria, and review date**. If v1 stays alive forever solely because nobody knows who uses it, the root problem is missing inventory and telemetry, not versioning policy.

## 13. Consumer Inventory: Knowing Who Still Uses Old Versions

You cannot retire safely by inspecting only provider code. You must know real consumers, including infrequent yet critical ones.

### 13.1. Consumer Registry

A record might contain:

| Field | Meaning |
| --- | --- |
| Consumer ID | Application or integration identifier |
| Owner | Responsible team/person and contact channel |
| API family/version | Actually consumed version |
| Environment | Production, staging, partner sandbox |
| Authentication identity | Anonymized/non-sensitive client ID or service identity |
| Endpoint usage | Which routes/methods are called |
| Last seen | Most recent successful call |
| Request volume | Traffic and activity cadence |
| Migration plan | Target version, blockers, accountable person |
| Deadline/status | Committed date and current status |
| Exception | Whether an approved extension exists |

Registries must combine **ownership declarations** with **gateway/service telemetry**, because self-reported docs quickly go stale.

### 13.2. Usage Data to Collect

- Requests by **version + client identity + route + method**.
- Which consumers still call deprecated endpoints.
- Last usage across different business cycles.
- `4xx`/`5xx` errors after version switches.
- Whether retries and timeouts spike when consumers try v2.
- Mobile app/SDK versions calling old contracts.
- Batch jobs or reconciliation flows running periodically.

Control security and privacy when logging; never store tokens, secrets, or sensitive payloads merely to track who calls v1.

### 13.3. Never Treat "Seven Days of Zero Traffic" as Zero Consumers

A reporting job may run at month-end, or a partner may call only during disputes. Before turning off, consider seasonality, batch schedules, low-frequency clients, and emergency functions.

If telemetry is insufficient, add controlled warning/test-block phases in appropriate environments or contact owners to confirm. Never shut down production just to see who complains as your consumer-discovery method.

## 14. Expand–Migrate–Contract Process for REST APIs

**Expand–Migrate–Contract** is a phased change process so producers and consumers are not forced to deploy together.

### 14.1. Example: Changing `amount` to a Money Object

Suppose Order API v1 returns:

~~~json
{
  "id": "ORD-1001",
  "status": "CONFIRMED",
  "totalAmount": 350000
}
~~~

`totalAmount` is implicitly VND, with no currency field.

API v2 wants multi-currency support:

~~~json
{
  "id": "ORD-1001",
  "status": "CONFIRMED",
  "total": {
    "amount": "350000",
    "currency": "VND"
  }
}
~~~

**This is breaking** if `totalAmount` is removed immediately, because v1 clients cannot read `total.amount`.

### 14.2. Expand Step

The producer extends the model to serve v1 and v2, or temporarily adds the new field in a policy-compatible representation:

~~~json
{
  "id": "ORD-1001",
  "status": "CONFIRMED",
  "totalAmount": 350000,
  "total": {
    "amount": "350000",
    "currency": "VND"
  }
}
~~~

If the v1 contract permits new fields, this response acts as a transition step. However, once orders support multiple currencies, `totalAmount` no longer implicitly means VND for every order. At that point, constrain scope or provide a conditionally compatible v1 representation rather than emitting business-wrong v1 values.

### 14.3. Migrate Step

- Update OpenAPI v2 and migration guide.
- New consumers read `total.amount + total.currency`.
- Old consumers keep reading `totalAmount` within valid contract scope.
- Run consumer-driven contract tests.
- Monitor usage by version/field where possible.
- Migrate SDKs, batch jobs, dashboards, and partner integrations.
- Block new integrations on v1 per deprecation policy.

If moving paths:

~~~text
GET /v1/orders/ORD-1001
GET /v2/orders/ORD-1001
~~~

Both can read the same source-of-truth data and map separate representations. No need to duplicate Orders in the DB.

### 14.4. Contract Step

Once old consumers have migrated, data is reconciled, and support windows expire:

1. Stop accepting new v1 contracts.
2. Mark deprecated/sunset clearly.
3. Remove v1 handlers and v1-only adapters in a monitored retirement rollout.
4. Remove old fields/schemas from domain or persistence **only if no other dependencies remain**.
5. Update documentation, SDKs, dashboards, consumer inventory, and ADRs.

**Do not drop database columns just because API v1 stopped running.** ETL pipelines, reports, or other data consumers may need separate migration.

## 15. Contract Changes Involving Writes: Avoid Dangerous Dual Writes

Moving request APIs from v1 to v2 is not just mapping if the new version alters ownership or transactions.

### 15.1. Two API Versions Updating the Same Entity

If `PUT /v1/orders/{id}` and `PATCH /v2/orders/{id}` both edit Order, both must pass through Order domain invariants. Never build two independent business-logic flows leading to divergent states.

A sound architecture:

~~~text
V1 HTTP Adapter ----\
                     \
                      --> Order Application Service
                     /         |
V2 HTTP Adapter ----/          v
                         Domain invariants
                                |
                                v
                          Order data store
~~~

Adapters handle differing contracts/representations. Business decision authority stays in the shared application/domain layer within the same bounded context.

### 15.2. New Data Unrepresentable in v1

If v2 adds a status or product type v1 completely cannot represent, do not fake a mapping onto an old status with a different meaning. Instead:

- Restrict API v1 to the compatible subset of business cases.
- Return a clearly contracted error when the resource cannot be safely represented in v1.
- Return an `UNKNOWN` case if v1 anticipated it.
- Require consumers to upgrade before using the new capability.

Whichever choice is made must be documented and tested with key consumers.

### 15.3. Versioning Does Not Replace Data Migration

When changing databases, follow an appropriate **expand → backfill → switch reads/writes → contract** sequence. API v1/v2 consumers need not see internal migration steps, yet cutover timing must avoid data loss and broken invariants.

If the change shifts source of truth to another service, add ownership handoff, idempotency, outbox/inbox, and reconciliation. API versioning is only one surface of the change.

## 16. Managing Subtle Semantic Changes

Some changes keep the "same shape" yet break consumers.

### 16.1. Statuses and Enums

**Example:** v1 has `PENDING`, `CONFIRMED`, `CANCELLED`. V2 adds `UNDER_REVIEW`.

If a consumer uses an exhaustive switch and hits the new value, it can crash. Worse, if it defaults everything other than `CANCELLED` to `CONFIRMED`, the app might ship goods prior to review.

Good rule: **declare whether enums are extensible**; clients maintain safe unknown branches, and critical business logic never infers success from unknown values.

### 16.2. Money and Precision

Changing `amount: 10000` from VND to cents or changing `number` to a decimal string can break clients. Always include `currency` and explicit scale/range conventions, testing totals, discounts, refunds, and rounding scenarios.

Avoid uncontrolled JSON floating-point numbers for financial values requiring precision; APIs can use integer minor units or decimal strings with published rules.

### 16.3. Dates, Timezones, and Calendars

Switching from local business dates to UTC timestamps can skew end-of-day reports even though JSON remains valid. Distinguish **instant**, **local date**, **business date**, and timezones in the contract.

### 16.4. Pagination and Sorting

If v1 returns 100 items by default while v2 returns 20, a consumer that does not handle `nextCursor` will miss data. Changes to pagination defaults, sort stability, or filter semantics must also be treated as potentially breaking.

### 16.5. Asynchronous Results

Changing `POST` from "return `201` on completion" to "return `202` when queued" changes when business outcomes can be asserted. Clients must know to poll an operation resource, handle callbacks, or wait for relevant events.

### 16.6. Permissions

Changing scopes or tenant policies can cause valid consumers to get `403`. A notice window and credential migration may be needed; never lower mandatory security controls just to keep compatibility indefinitely.

## 17. Versioning for Events and Message Contracts

In microservices, contracts are not solely REST. Events like `OrderPlaced`, `PaymentCaptured`, and `InventoryReserved` also have consumers and lifecycles.

### 17.1. Event Schema Versioning

Example event v1:

~~~json
{
  "eventId": "evt-100",
  "eventType": "PaymentCaptured",
  "schemaVersion": 1,
  "paymentId": "PAY-100",
  "amount": 150000
}
~~~

V2 adds currency and changes money representation:

~~~json
{
  "eventId": "evt-101",
  "eventType": "PaymentCaptured",
  "schemaVersion": 2,
  "paymentId": "PAY-101",
  "money": {
    "amount": "150000",
    "currency": "VND"
  }
}
~~~

Consumer v1 may fail to read v2 if `amount` disappears. The system needs schema evolution policies, a registry where appropriate, contract testing, and a parallel consumer window.

### 17.2. Strategies for Rolling Out New Event Versions

- **Same topic, versioned schemas:** consumers inspect `schemaVersion` and support multiple versions.
- **New topic:** producer and consumers migrate gradually, possibly with controlled parallel publishing.
- **Upcasters/adapters:** transform historical events or old representations into the current model on read.
- **Temporary dual publishing:** requires identity so two representations are not treated as two independent business events.

If dual-publishing v1/v2 of **the same `PaymentCaptured`**, consumers must not add the total twice. Keep a shared business event identity or clear mapping and control subscribers per topic/version.

### 17.3. Retention and Replay

A consumer may replay old events months later. Even after the producer stops emitting schema v1, logs/archives may still contain v1 records. Retiring an **event producer contract** does not permit deleting historical read support while replay requirements remain.

Determine:

- Which consumers need to read old events?
- Are upcasters or appropriate schema readers in place?
- If switching topics, how are starting points/offsets/checkpoints managed?
- Will replay repeat business side effects?
- Do retention and archives preserve enough data for recovery?

### 17.4. APIs and Events Have Separate Lifecycles

Shutting off REST v1 does not automatically allow deleting event schema v1. Conversely, a new event schema can roll out while public REST stays on v1, provided both contracts have independent scopes and are tested.

## 18. API Gateway, BFF, and Compatibility Adapters

Edge layers can bridge multiple versions, yet should not mask major semantic differences.

### 18.1. What Gateways Do Well

- Route by path, header, or selected API version.
- Enforce edge authentication/authorization per assigned responsibility.
- Apply rate limiting and logging per version/client.
- Inject appropriate `Deprecation`/`Sunset` headers.
- Observe usage, errors, and migration milestones.
- Perform simple format translations without distorting domain semantics.

### 18.2. What Gateways Should Not Decide

Gateways must not turn `PENDING_REVIEW` into `PAID` so v1 clients keep running; that is a dangerous business decision. If a representation cannot be translated safely, return a meaningful error, restrict the feature, or require an upgrade.

### 18.3. BFFs and Mobile Clients

A Backend-for-Frontend can absorb differences between public mobile APIs and internal microservices, reducing forced app updates. Still, a BFF is itself a producer with a contract requiring lifecycles, telemetry, and sunset plans for old mobile versions.

An unsupported mobile client may remain installed on devices. Before retirement, decide the user experience: prompt to upgrade, allow read-only access, or reject with a notice, depending on policy and risk.

## 19. What Should a Migration Guide Contain?

A notice saying "v1 is shutting down, use v2" is not enough. A migration guide should show consumers **before – after – how to verify**.

### 19.1. Recommended Structure

1. **Scope:** affected endpoints/events, old and new versions.
2. **Reason for change:** business context and old contract limitations.
3. **Breaking differences:** fields, enums, units, status codes, authentication, and behavior.
4. **Mapping:** old fields to new fields, noting whether mappings are one-to-one.
5. **Request/response examples:** before/after with common errors.
6. **Upgrade order:** producer/client, SDKs, and test environments.
7. **Code changes:** reading, validating, retrying, caching, pagination, and idempotency.
8. **Test cases:** scenarios to verify before production.
9. **Timeline:** deprecation, target migration date, sunset, and support options.
10. **Contacts:** owner, Q&A channels, where to report bugs/migration blockers.

### 19.2. Illustrative Mapping Table

| v1 | v2 | Migration Approach |
| --- | --- | --- |
| `totalAmount`: number, implicit VND | `total.amount`: decimal string | Parse per monetary rules; never convert units implicitly |
| No `currency` | `total.currency`: string | Do not default all transactions to VND |
| `status=PROCESSING` | `status=PAYMENT_PENDING` or `REVIEW_REQUIRED` | May not map one-to-one; update state machine |
| Offset pagination | Cursor pagination | Read `nextCursor` instead of incrementing offset |
| Free-form error message | Problem Details/code | Update client to branch on stable codes |

If a mapping cannot be semantically exact, the migration guide must state that clearly. Never provide "simplified" examples that cause clients to miscalculate money or treat pending requests as completed.

## 20. CI/CD and Testing to Prevent Unintended Breaking Changes

API changes need automated checks across multiple layers.

### 20.1. OpenAPI/Schema Diffs

Compare before and after contracts to catch:

- Removed or altered endpoints/methods.
- Required/optional field changes.
- Data type, schema, enum, and nullability changes.
- Response status, media type, header, and security scheme changes.
- New schemas failing key client expectations.

Diff tools are **signal detectors**, not substitutes for semantic review.

### 20.2. Consumer Contract Tests

Producers run tests covering consumer expectations. For example, Order API continues returning `201 Created` when order creation is persisted per contract, and retrying with the old idempotency key does not create two Orders.

### 20.3. Provider Integration Tests

Test real use cases with databases, authorization, and key downstreams. Especially test:

- Unknown enums and new fields.
- Error codes and Problem Details.
- Pagination boundaries and cursors.
- Concurrency with `ETag`/`If-Match`.
- Side-effecting retries and timeouts.
- Historical records using old schemas.
- Tenant and service identity permissions.

### 20.4. Compatibility Matrix in Releases

If producer v2 is expected to coexist with consumer v1, the pipeline needs proof that the pair works. Depending on the system, use test environments running v1 client + v2 producer, schema fixtures, consumer contracts, or traffic replay stripped of sensitive data.

**Do not test only v2 against v2**, because failures typically strike during version transition windows.

### 20.5. Release Control Gates

- **Build-time gate:** block undeclared breaking schema changes.
- **Review-time gate:** owner evaluates semantics and consumer impact.
- **Deployment-time gate:** canary/feature flags, rollback plan, and monitoring.
- **Retirement-time gate:** usage evidence, migration confirmation, and retirement plan.

Avoid creating heavy bureaucracy for every new field. Scale controls according to change impact.

## 21. Controlled Migration Rollout

### 21.1. Preparation

- Publish the new contract and testable documentation.
- Ensure the producer serves both versions with accurate permissions and semantics.
- Maintain a consumer registry and owner per integration.
- Define metrics, SLOs, and cutover criteria.
- Prepare route, SDK, and data rollback/roll-forward paths.
- Set realistic deprecation/sunset dates.

### 21.2. Migrating Consumer Cohorts

A reasonable sequence can be:

1. Controllable internal consumers with thorough tests.
2. Partner staging/sandbox clients.
3. An observable slice of production traffic.
4. High-volume or business-critical partners.
5. Batch jobs, reporting systems, and low-frequency consumers.
6. Slow-updating mobile versions or devices per policy.

Follow **risk, rollback capability, impact, and dependencies** rather than adhering rigidly to one fixed order.

### 21.3. Canary and Shadow

**Canary:** a fraction of live requests flows through v2 and is monitored for errors, latency, and business outcomes before expanding.

**Shadow:** send copies of read-only traffic or side-computations to compare representations without causing extra side effects. **Never shadow payment/order write commands that execute real transactions twice.** For write operations, compare logic only in safe environments or on records with side effects disabled.

### 21.4. Rollback Is Not Automatic Data Restoration

If v2 wrote a new state unknown to v1, rolling routes back to v1 can break old clients. Release plans must specify **what can roll back, what must roll forward, and which states need reconciliation**.

For read-only APIs, rollback is usually straightforward. For APIs creating payments/orders/refunds, you need idempotency, a source of truth, and handling for already-executed commands.

## 22. Measuring and Setting Criteria for Old-Version Retirement

Retirement decisions should combine **usage levels, business outcomes, and operational risk**.

### 22.1. Per-Version Dashboards

| Metric | Meaning |
| --- | --- |
| Request count by version/client | Are any consumers still using v1? |
| Unique active consumers | Breadth of migration progress |
| Last seen by endpoint | Has a specific endpoint gone idle? |
| Error rate `4xx`/`5xx` by version | Are clients failing after switching? |
| p95/p99 latency | Did v2 degrade latency? |
| Retry/idempotency conflicts | Are requests duplicating or shifting semantics? |
| Business completion/failure rate | Is the new version producing right outcomes? |
| Deprecated usage trend | Pace of v1 dependency decline |
| Contract test pass rate | Are known consumers still compatible? |
| Exception backlog | How many consumers need extensions and why? |

### 22.2. Example Retirement Criteria

- Target version is stable and meets required SLOs.
- Owned consumers have migrated or hold approved exceptions.
- v1 usage has been observed over a window covering full business cycles.
- Key partners received notice per contractual terms.
- No hidden jobs/consumers still depend on v1.
- Data and state from v1 requests remain accessible/reconcilable in the new system.
- Runbooks exist for errors surfacing during shutdown.
- Docs, SDKs, gateways, and monitoring reflect actual state.

Do not impose a blanket threshold like "0 requests in 24 hours" across every API. Criteria must fit organizational risk and consumer profiles.

## 23. Operating Sunset Day

Shutting down a version must be managed as a **risky production change**, not deleting a code branch during repo cleanup.

### 23.1. Before Cutover

1. Confirm the list of affected endpoints, schemas, SDKs, and routes.
2. Reconcile consumer inventory against gateway telemetry.
3. Verify legal/contractual notices and open exceptions.
4. Confirm decision maker, timing, and observation window.
5. Snapshot current state, route configs, and recovery options.
6. Verify v2 handles records originally created via v1.
7. Ensure security/observability on new routes is active.

### 23.2. During Cutover

- Disable or redirect v1 routes per announced plan.
- Watch anomalous requests, `4xx`/`5xx` errors, unmigrated consumers, and business outcomes.
- Never auto-redirect `POST` to v2 if method/payload/semantic differences could amplify or repeat side effects.
- If a critical consumer breaks, execute pre-approved mitigations: brief extension, compatibility adapter, routing rollback, or urgent roll-forward.
- Log all actions and accountable operators.

### 23.3. After Cutover

- Monitor across a full operational cycle, not just a few minutes.
- Remove old code and contracts once real dependencies are gone.
- Update developer portal, changelog, SDKs, OpenAPI, and ADRs.
- Audit unused permissions/secrets, routes, WAF/rate limits, and stale dashboards.
- Archive retirement evidence and incident learnings if any.

Do not delete historical or audit data merely because an old public endpoint is gone.

## 24. Security Issues in Deprecated APIs

An active old version remains an attack surface. Even without new feature work, organizations must assign responsibility for patching vulnerabilities, updating dependencies, and monitoring abuse throughout the support window.

### 24.1. Common Risks

- API v1 uses an older authorization model lacking complete tenant checks.
- Old endpoints stop getting tested against new dependencies.
- Legacy clients use weaker authentication.
- A compatibility adapter bypasses new validation.
- Gateway version routing accidentally exposes internal routes.
- Monitoring focuses on v2, missing v1 abuse/vulnerabilities.

A major reason to maintain a sunset policy is **shrinking the lifespan of legacy attack surfaces**, though never shut down abruptly while critical data/transactions still depend on it.

### 24.2. Emergency Deprecation

If a severe vulnerability surfaces, support windows may need shortening under incident response procedures. Coordinate security, API owners, and affected consumers, considering mitigations like rate limits, tighter permissions, disabling dangerous functionality, or shutting down a specific endpoint rather than all routes.

Emergencies are justified exceptions; never invoke vague "security" to shirk notification duties.

## 25. Ownership and Decision Documentation

API versioning requires an accountable person/team, not just automated pipelines.

### 25.1. API Catalog

Each API family can record:

~~~yaml
apiId: order-public-api
ownerTeam: order-platform
currentRecommendedVersion: v2
supportedVersions:
  - version: v1
    state: Deprecated
    docs: /docs/orders/v1
    migrationGuide: /docs/orders/v1-to-v2
    sunsetDate: 2027-07-01
  - version: v2
    state: Active
    docs: /docs/orders/v2
contact: api-support
~~~

This YAML is an **illustrative governance model**, not a mandatory deployment config. Dates, owners, and URLs must reflect real system data.

### 25.2. ADR for Breaking Versions

An ADR-worthy decision covers:

- Business context and problem.
- Which contracts break and why compatible evolution is impossible.
- Options considered.
- Versioning strategy.
- Whether data/ownership and service boundaries shift.
- Consumer migration timeline.
- Security, operations, and trade-offs.
- Deprecation/sunset policy.
- Completion criteria and review date.

### 25.3. Consumer-Helpful Changelogs

Changelogs should state **what changed, impact level, and required action**, not just "fix Order API." Example:

~~~markdown
## Order API v2

### Breaking changes
- totalAmount is replaced by total.amount and total.currency.
- status PAYMENT_PENDING differs from CONFIRMED.

### Migration
- Upgrade to SDK v2.
- Read price/currency per the new contract.
- Handle unknown enums with a safe fallback state.
- Check pagination and Problem Details errors.

### Deprecation
- v1 deprecated: [published date]
- projected sunset: [published date]
- Migration guide: [link]
~~~

This is a structural example, not a live version schedule for an active API.

## 26. Special Cases: External Partners and Mobile Apps

### 26.1. B2B Partners

Partners face testing cycles, security approvals, and release dates outside the API provider's control. Migration plans must account for:

- Sandbox and test data lead times.
- Credential and IP allowlist changes.
- Contractual support and formal notifications.
- Staging environments matching production on critical behaviors.
- Agreements on handling in-flight transactions during cutover.
- Verification contacts and incident channels.

Never send an email notice and assume partners have migrated.

### 26.2. Mobile Apps and SDKs

An old mobile app build may continue calling APIs for months. When retiring v1, track client version shares, define minimum access requirements, and provide understandable upgrade prompts.

Where possible, use a BFF or capability negotiation to reduce forced app updates when internal services change. Never build a translation layer that guesses wrong status meanings or bypasses security.

### 26.3. Batch Jobs, Schedulers, and Infrequent Consumers

A month-end reconciliation job or year-end processor may produce zero traffic in the past week. Consumer registries must record scheduled flows and pre-retirement dry-run methods.

## 27. Common Anti-Patterns

### 27.1. Bumping API Version on Every Release

Proliferating version numbers explodes the number of contracts to support. When behavior stays compatible, release without creating a new API major version.

### 27.2. Never Versioning, Editing v1 Directly

Silent breaking changes corrupt old clients. Assess compatibility, transition contracts, and communicate.

### 27.3. Treating Enum Additions as Always Non-Breaking

Consumers with exhaustive switches can crash; default branches can make wrong decisions. Declare enum extensibility and safe unknown behavior.

### 27.4. Maintaining Two Versions Against Two Separate Data Sources

Having v1 write to database A and v2 write to database B for the same order without reconciliation creates conflicting truths. Prefer a single source of truth with representation adapters where appropriate.

### 27.5. Shutting Off v1 Just Because Dashboards Show Zero Traffic for Days

Periodic jobs, infrequent partners, and old mobile versions may still depend on it. Inspect full business cycles.

### 27.6. API Gateway Translating Incompatible Semantics

Translating `REVIEW_REQUIRED` into `PAID` to "preserve compatibility" destroys business correctness. Integrity beats the illusion of working.

### 27.7. Testing Only New Clients

Producer v2 might work seamlessly with consumer v2 while breaking consumer v1. Test the real compatibility matrix.

### 27.8. Deprecating Without a Replacement Path

Consumers cannot migrate without migration guides, SDKs, sandboxes, ownership, and error policies. Deprecation is a workflow, not a label.

### 27.9. Failing to Govern Extension Exceptions

If every partner gets indefinite extensions, deprecation never leads to retirement. Require owners, justification, scope, review dates, and exception maintenance cost tracking.

### 27.10. Confusing Schema Versioning with HTTP Resource Versioning

A response `ETag` may change on every order update; it is not an API major version. Separate state version, contract version, and deployment version.

### 27.11. Deleting Historical Data Alongside the Endpoint

Stopping route service does not end retention, reconciliation, or audit obligations. Data retention is a separate decision.

### 27.12. Setting Deadlines Without Measurement

A sunset date lacking usage metrics and consumer owners turns shutdown into guesswork. Back decisions with evidence.

## 28. Checklist Before Publishing API v2

**Contract Design**

- Clear rationale for why a breaking version is needed instead of compatible evolution?
- Listed changes to requests/responses, statuses, errors, auth, pagination, and behavior?
- Distinguished API version from implementation version and resource state version?
- Chosen path/header/media/query strategy consistently across the system?
- OpenAPI spec and key case examples ready?
- Protected business invariants and a single source of truth while v1/v2 coexist?

**Testing and Operations**

- Contract tests exist for critical consumers?
- Tested new producer against old consumers per compatibility matrix?
- Version/client metrics and tracing in place?
- Canary/rollback/roll-forward plan ready for side-effecting requests?
- Security, tenant isolation, and rate limiting verified for both v1 and v2?

**Migration**

- Migration guide, SDK/sample code, and test environment available?
- Consumer registry and owners identified?
- Approved notification/deprecation/sunset schedule?
- Support contact, exception process, and review dates established?
- Accounted for mobile, batch, partners, and long-cycle consumers?

## 29. Checklist Before Retiring API v1

- Notice milestones passed and contractual obligations fulfilled?
- New version stable and functionally complete as replacement?
- Critical consumers migrated and business outcomes verified?
- Telemetry confirms no remaining v1 dependencies across an appropriate observation cycle?
- Open exceptions resolved or explicitly decided?
- Old data, in-flight transactions, and historical events remain valid and reconcilable in the new system?
- Runbook, owner, cutover window, and recovery plan ready?
- Detection in place for unexpected v1 requests post-retirement?
- Documentation, dashboards, and SDKs updated?
- Removing old code/schemas does not break non-API data pipelines?

**Retirement is complete only when real dependencies are gone and operational impact is verified**, not the moment a route is deleted from a repository.

## 30. Practice Exercise: Migrating Checkout API from v1 to v2

An e-commerce platform exposes:

~~~text
POST /v1/checkouts
GET  /v1/checkouts/{id}
~~~

Response v1:

~~~json
{
  "checkoutId": "CHK-1001",
  "amount": 200000,
  "status": "DONE"
}
~~~

Expanding into multiple markets, the business needs:

- Money with `currency` and well-defined precision.
- Statuses distinguishing `ORDER_CREATED`, `PAYMENT_PENDING`, `PAYMENT_CONFIRMED`, and `MANUAL_REVIEW`.
- A checkout may finish placing the order while payment remains pending.
- Clients must supply an idempotency key on `POST`.
- Legacy mobile apps, B2B partners, and batch jobs currently use v1.

### Part A — Classify Breaking Changes

Analyze changes to `amount`, `status`, `POST` response timing, and idempotency requirements. Which are syntactic changes, and which are semantic changes?

### Part B — Choose Versioning Strategy

Choose path `/v2/checkouts` or another strategy; state pros, costs, and fallback rules when clients omit a version.

### Part C — Design Contract v2

Write request and response shapes with `money.amount`, `money.currency`, `checkoutId`, `orderId`, and clear statuses. Specify when `201`, `202`, `409`, and structured errors return. Describe how double checkouts or double charges are prevented.

### Part D — Migration Guide

Create a v1 → v2 mapping table and explain why `DONE` cannot always map one-to-one to "paid." List consumer test cases to execute.

### Part E — Lifecycle

Propose an `Active → Deprecated → Sunset Scheduled → Retired` schedule with assumed dates; justify durations for mobile/partners/batch.

### Part F — Cutover

Describe how to serve v1/v2 together without creating dual data sources, how to measure usage, and criteria confirming no critical consumers remain on v1. Explain how to handle a job running only at quarter-end.

The exercise is complete when you can prove **old clients are protected for the committed window, new clients get accurate semantics, and v1 is retired only once migration is evidenced**.

## 31. Summary

API versioning is managing **contracts between services and clients evolving at different speeds**. Versions have value only when they reflect genuine contract differences backed by compatibility rules, documentation, tests, and ownership.

The deprecation lifecycle should be a controlled workflow:

~~~text
Business / technical change
          |
          v
Assess compatibility and impact
          |
          +-- Compatible --> release on current contract
          |
          +-- Breaking ----> design new contract
                                |
                                v
                          Publish v2 + tests
                                |
                                v
                          Expand capabilities
                                |
                                v
                          Migrate consumers
                                |
                                v
                          Deprecate v1
                                |
                                v
                          Announce sunset
                                |
                                v
                          Monitor usage + handle exceptions
                                |
                                v
                          Controlled retirement
                                |
                                v
                          Remove old adapters, update catalog
~~~

**Three core principles:**

1. **Version the contract, not every deployment.** Judge changes by real consumers and business meaning, not just JSON schemas.
2. **Deprecation is a migration commitment, not instant deletion.** It requires migration guides, notice periods, consumer inventories, owners, and usage evidence.
3. **Retirement is a high-risk production operation.** Shut down old APIs only after verifying consumers, data, security, recovery paths, and accurate business outcomes.

Done right, microservices can **evolve independently while keeping consumer trust**: systems change over time without forcing every application to deploy together or suffer unannounced breaks.
