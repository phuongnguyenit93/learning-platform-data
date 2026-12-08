# Managing Shared Data and Reference Data in Microservices

> **Context:** Software Design Architecture → System Architecture → Microservices → Data Ownership.  
> **Objective:** Distinguish reference data, master data, transactional data, and configuration; identify authoritative sources, owners, and write privileges; select distribution patterns via APIs, snapshots, caches, and events; and manage versioning, effective dating, consistency, security, synchronization, and migrating away from shared databases.

## 1. "Shared" data does not mean "jointly writable"

An e-commerce system relies on datasets used by multiple teams: country codes, currencies, shipping methods, product categories, delivery zones, tax types, customer segments, or rejection reason codes.

In a monolith, modules access a shared table and `JOIN` data in place. In Microservices, if multiple services access that table via direct SQL, it becomes a coupling hub:

~~~text
Ordering ----\
Pricing ------> shared_lookup_database
Shipping -----/
Reporting ---/
~~~

Problems arise:

- One service redefines a code, causing another service to misapply business logic.
- Teams share `UPDATE` rights without a clear owner.
- Schema migrations force synchronized deployments across apps.
- Consumers depend on private columns and join into a provider's database.
- DB outages or expensive queries impact multiple capabilities simultaneously.
- No one knows who owns fixing bad rows and replaying corrections.
- New values appear that older consumers fail to recognize.
- Historical transactions get reinterpreted through current catalog definitions.

Central principle:

**Information may be consumed by many services, yet it must have one authoritative source defining semantics and one controlled write path.**

Every lookup set does not need its own `ReferenceData` microservice. Ownership boundaries follow **business capabilities** and the invariants requiring protection.

## 2. Four data categories that should not be mixed into one table

| Category | Nature | Examples | Ownership view |
|---|---|---|---|
| **Reference data** | Reusable code sets, classifications, or definitions | Currency, Country, `ShippingMethod`, `ProductCategory` | Steward/Domain owner authorized to manage code lists |
| **Master data** | Business entities with independent identities and lifecycles | Customer, Product, Supplier, Warehouse | Service owning the capability |
| **Transactional data** | State and history of an action or transaction | Order, Payment, Reservation, Invoice | Service responsible for executing the transaction |
| **Configuration/policy** | Values governing runtime or business behavior | Feature flags, retry limits, discount rules | Platform or domain policy owner |

An "order statuses" set is usually not just a static lookup table. Rules governing when `DRAFT` moves to `CONFIRMED` belong to the **Ordering state machine**. A generic admin tool must never add arbitrary statuses without respecting state transitions.

Similarly, a "discount tiers" table may hold just a few rows, yet if it dictates customer charges, it belongs to **Pricing/Promotion policy**, not an unowned lookup table.

### Classifying by questions

- Does this value merely identify/display, or drive complex business rules?
- Does it have its own identity and lifecycle?
- Who holds authority to approve new values?
- Must invariants be guarded atomically on updates?
- Do consumers need current values or past transaction-time snapshots?
- Can changes impact money, access permissions, compliance, or operations?

Table names, row counts, or change frequency do not determine ownership.

## 3. Concrete ownership examples

| Dataset | Suggested owner | Consumers | What must be protected |
|---|---|---|---|
| `ProductCategory` | Catalog/Merchandising | Search, Product, Analytics | Taxonomy and category semantics |
| `ShippingMethod` | Fulfillment | Ordering, Checkout, Support | Which methods serve which regions |
| `PaymentMethodType` | Payment | Checkout, Billing | Valid payment methods |
| Currency display metadata | Reference steward | UI, Reporting | Codes and labels |
| `PricingTier` | Pricing | Sales, Ordering | Pricing application rules |
| Country labels | Reference steward | Address UI, CRM | Names, codes, and locales |
| `CustomerSegment` | CRM/Customer domain | Campaign, Sales | Meaning and eligibility |
| `WarehouseType` | Inventory/Logistics | Inventory, Reporting | Operational classification |
| Retry policy | Service/Platform owner | Runtime | Load and recovery limits |
| `OrderStatus` | Ordering | Support, Reporting | Order lifecycle and valid transitions |

These owners are illustrative. Real organizations must examine existing boundaries and make explicit assignments.

A frequent pitfall: **Currency codes** and **exchange rates** do not necessarily share an owner. VND/USD metadata is relatively stable reference data, whereas rates, lock timestamps, and rounding rules belong to dedicated financial capabilities.

## 4. Source of truth, snapshots, projections, and caches

Multiple copies of the same code do not imply multiple sources of truth.

| Storage form | Meaning | Who may write? |
|---|---|---|
| **Authoritative dataset** | Official definition, status, and validity | Authorized owner |
| **Consumer snapshot** | Accepted immutable release | Consumer fetching/syncing from owner |
| **Read projection** | Structure optimized for queries, joins, or sorting | Projection writer per contract |
| **Cache** | Temporary copy for speed and dependency reduction | Refresh/invalidation mechanism |
| **Historical business snapshot** | Value valid when a transaction finalized | Transaction-owning service |
| **Data warehouse copy** | Data serving analytics | Governed pipeline; never edits source txns |

For example, current list prices are determined by Pricing. Yet Ordering persists the finalized price on an order at submission. When Pricing changes prices later, **past orders do not automatically change**. Both numbers are right because they answer different questions.

Ownership always attaches to **specific business assertions**, never merely matching field names or values.

## 5. Reference data also has a lifecycle and evolves

Reference data changes more slowly than transactions, yet it is not immutable:

~~~text
DRAFT / PROPOSED
         |
         v
    REVIEWED
         |
         v
     APPROVED
         |
         v
      ACTIVE
         |
         +------> DEPRECATED
         |             |
         |             v
         +----------> RETIRED
~~~

Codes can be added, relabeled, updated in metadata, reparented, retired from new transactions, or mapped to replacements.

Distinguish:

- **Label change:** display text changes while semantics stay intact.
- **Metadata change:** supplemental attributes change without necessarily breaking consumers.
- **Semantic change:** code meaning shifts—high risk for consumers.
- **Deprecation:** old code remains historically valid yet barred from new transactions.
- **Retirement:** end of usable lifecycle per policy.
- **Correction:** fixing erroneous values, potentially impacting prior outcomes.

Never assume "reference data rarely changes, so versioning isn't needed." A single bad row in delivery zones can misroute thousands of orders.

## 6. Roles: owner, steward, publisher, and consumer

| Role | Responsibilities |
|---|---|
| **Business owner** | Determines meaning, usage policies, and business impact |
| **Data steward** | Standardizes codes, reviews changes, enforces quality and lifecycle |
| **Service owner** | Builds APIs, stores data, manages backups, migrations, and availability |
| **Publisher** | Releases snapshots/events or query APIs |
| **Consumer** | Uses data per contract, manages caches and copies |
| **Platform team** | Provides DB, broker, catalog, IAM, and observability infrastructure |
| **Security/privacy** | Classifies sensitivity, permissions, retention, and auditing |

One team can wear multiple hats. What matters is clarity on **who approves semantic changes**, who fixes records, and who owns divergence incidents.

A service catalog should record: dataset, owner, steward, code namespace, API/schema versions, publishing mechanism, consumer list, SLOs, security level, deprecation policy, and runbooks.

## 7. Assigning owners by business capability

Three common organizational patterns:

**A. Domain owners directly own catalogs.** Fulfillment manages shipping methods, Catalog manages product categories, Payment manages payment types. Fits when catalog semantics tie tightly to domain rules.

**B. Shared-steward Reference Data capability.** A team curates enterprise-wide standardized code lists, publishing versioned snapshots/APIs. Fits when datasets genuinely share governance and lifecycles.

**C. Versioned datasets/packages.** Highly stable code lists distributed as versioned/checksummed files or runtime packages. Fits when per-request network lookups aren't needed and deploy-time update cadences suffice.

Never dump every small lookup table into one giant `ReferenceDataService`. Doing so turns it into a **God Service** and single point of failure across capabilities.

Equally, never spin up a microservice per table just for "database-per-service." Boundaries must reflect meaningful capabilities and sensible operational cost.

## 8. Single authoritative writer

Anti-pattern:

~~~text
Shared DB: lookup_values
  type = SHIPPING_METHOD
  code = STANDARD

Ordering service: UPDATE lookup_values ...
Fulfillment service: UPDATE lookup_values ...
Support tool: UPDATE lookup_values ...
Pricing job: UPDATE lookup_values ...
~~~

Applications mutate each other's rows without unified validation or auditing.

Replace with:

~~~text
Fulfillment Owner
      |
      | command: Propose/Approve/Publish/Deprecate
      v
Authoritative Shipping Method Store
      |
      +---- Query API ------> Ordering / Checkout
      |
      +---- Change Event ---> Local projections
      |
      +---- Snapshot ------> Reporting / offline consumers
~~~

Only the owner service or an authorized governance tool writes the authoritative dataset. Consumers never directly `UPDATE` tables or share the owner's superuser credentials.

Direct SQL reads also introduce schema coupling and DB load. If permitted temporarily during migration, enforce scope, removal deadlines, and strict privilege controls.

## 9. Public codes, internal IDs, and display labels

A record may look like:

~~~json
{
  "id": "sm-542",
  "code": "STANDARD",
  "displayName": "Standard delivery",
  "status": "ACTIVE",
  "version": 7
}
~~~

- **`id`:** stable domain identity.
- **`code`:** code published in APIs and data contracts.
- **`displayName`:** human-readable label varying by locale.
- **`status`:** `ACTIVE`/`DEPRECATED`/`RETIRED` per contract.
- **`version`:** meaningful revision number.

Clients must never drive business logic by comparing `displayName` or enum ordinals. A label can shift from `"Standard delivery"` to `"Regular shipping"` without changing identity.

Once a code is persisted and passed by consumers, changing the code itself can be breaking. Aliases and deprecation periods can help, provided true semantic equivalence is verified.

## 10. Namespaces and code uniqueness

The code `"STANDARD"` can exist in both shipping methods and customer tiers with completely different meanings.

Define identity via:

~~~text
dataset / namespace
+ scope (global, tenant, region)
+ code
+ effective period (if applicable)
~~~

Examples:

~~~text
shipping-method:GLOBAL:STANDARD
customer-tier:tenant-A:STANDARD
~~~

Never concatenate parts naively if delimiters can appear in inputs; use proper encoding/escaping or structured composites. Specify case sensitivity and Unicode normalization rules.

When codes are public contracts, never rely solely on DB auto-increment IDs if storage migrations can alter them. Pair opaque stable IDs with properly versioned public codes.

## 11. Reference data is often more than a flat enum

A shipping method may contain:

~~~json
{
  "code": "EXPRESS",
  "status": "ACTIVE",
  "supportedRegions": ["REGION_A", "REGION_B"],
  "validFrom": "2026-11-20T00:00:00Z",
  "validTo": null,
  "labels": {
    "vi-VN": "Giao nhanh",
    "en-US": "Express delivery"
  }
}
~~~

Yet **which orders qualify for `EXPRESS`** can depend on address, weight, item type, operational capacity, and cutoff times. That is a Fulfillment business decision, not merely reading an enum.

Listing APIs serve UI display; `CreateShipment` commands or `GetEligibleDeliveryOptions` queries still require the owner to evaluate live context rules.

## 12. Versioning and effective dating in schema design

A useful reference record includes:

| Field | Purpose |
|---|---|
| `datasetId` | Dataset identifier |
| `recordId` | Immutable record identity |
| `code` | Integration code |
| `status` | `ACTIVE`/`DEPRECATED`/`RETIRED` |
| `labels` | Locale-keyed labels |
| `description` | Business meaning |
| `recordVersion` | Record-level version |
| `datasetVersion` | Published dataset release version |
| `schemaVersion` | Representation format version |
| `validFrom`/`validTo` | Business effective period |
| `createdAt`/`updatedAt` | System write timestamps |
| `replacedBy` | Replacement code, if any |
| `parentId` | Hierarchy link |
| `ownerReference` | Accountability and auditing |
| `attributes` | Schema-validated custom metadata |

Do not stuff everything into a generic EAV table with `value1`/`value2`/`json` lacking validation. Each dataset can maintain typed domain DTOs/schemas alongside shared metadata conventions.

### Illustrative SQL

~~~sql
CREATE TABLE reference_method_versions (
    method_id VARCHAR(80) NOT NULL,
    code VARCHAR(50) NOT NULL,
    business_version BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    valid_from TIMESTAMP NOT NULL,
    valid_to TIMESTAMP NULL,
    display_label VARCHAR(255) NOT NULL,
    PRIMARY KEY (method_id, business_version),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
~~~

Add constraints preventing two versions of the same code/scope from having **overlapping effective windows** when domain rules forbid it. Row-level `CHECK`s cannot prevent cross-row overlaps; use exclusion constraints or transactional validation per database engine.

## 13. Effective dating: valid as of which timestamp?

Suppose a shipping zone changes on November 20:

~~~text
Version 4: valid until 2026-11-20
Version 5: valid from 2026-11-20
~~~

An order placed before the cutoff yet delivered afterward must follow which version? Ask the domain owner.

Options:

- Version effective when the user created the request.
- Version effective when the quote finalized.
- Version effective at fulfillment execution.
- Version pinned across the entire workflow.
- An explicit migration rule for in-flight orders.

Never assume `updatedAt` equals business effective time. Changes are frequently **published ahead of effective dates**, or patched retroactively after errors are discovered.

Whenever data influences money, quotas, or contract states, store snapshots/versions on the transaction so history never mutates implicitly.

## 14. Bitemporality: valid time vs. recorded time

Two timelines may need separation:

1. **Valid time:** when a fact takes effect in business reality.
2. **System/transaction time:** when the system actually persisted the record.

For example, on Nov 15 a team discovers a rule should have taken effect on Nov 1. A correction record is written on Nov 15 with `validFrom = Nov 1`.

Tracking both allows answering:

- According to corrected records, which rule applied on Nov 5?
- On Nov 5, what did the system believe at that time?
- Which transactions were impacted and need reconciliation?

Simple code lists rarely need bitemporal databases. Introduce bitemporality only when audit, reconciliation, or historical semantics genuinely warrant the complexity.

## 15. Historical snapshots are not corrupted copies

Suppose Order stores:

~~~json
{
  "orderId": "O-101",
  "shippingMethodCode": "STANDARD",
  "shippingMethodVersion": 7,
  "shippingMethodLabelSnapshot": "Standard delivery",
  "shippingFeeSnapshot": {
    "amount": "35000",
    "currency": "VND"
  },
  "acceptedAt": "2026-11-01T10:00:00Z"
}
~~~

Tomorrow the `STANDARD` label changes. Ordering should not automatically alter locked fees or historical labels when contracts require transaction-time evidence.

For reporting, distinguish:

- Revenue grouped by taxonomy **at time of sale**.
- Revenue restated under **current** taxonomy.

Both calculations are valid yet answer distinct questions. Data design must preserve semantic distinctions rather than forcing every table to carry only the latest value.

## 16. Hierarchical data and taxonomies

Product categories, geographic zones, and org units form trees or graphs:

~~~text
Electronics
  |
  +-- Computers
  |      |
  |      +-- Laptops
  |
  +-- Audio
         |
         +-- Headphones
~~~

Clarify:

- Can a node have multiple parents or strictly one?
- Are cycles forbidden and depth bounded?
- Does reparenting preserve node identity?
- Do nodes carry effective periods?
- Do consumers need full trees, breadcrumbs, or descendant lookups?
- Does historical reporting use purchase-time taxonomy?
- When codes merge or split, how are legacy references mapped?

A company might run a merchandising display taxonomy alongside a financial classification taxonomy with distinct owners and rules. Never force both into one "universal tree" if doing so breaks business needs.

## 17. Multi-language and multi-region support

A code with localized labels:

~~~json
{
  "code": "STANDARD",
  "labels": {
    "vi-VN": "Giao tiêu chuẩn",
    "en-US": "Standard delivery"
  }
}
~~~

Contracts must define:

- Locale formats and fallbacks for missing translations.
- Whether labels can update independently of codes.
- Whether display metadata caches per locale.
- Which labels constitute legal copy requiring separate versioning.
- Whether country/region availability separates from language preferences.
- Whether any localized data is regionally sensitive.

Never use localized display labels as business keys. Consumers localize via stable codes, never inferring eligibility from display strings.

## 18. Multi-tenancy: global defaults and tenant overrides

In a SaaS application:

~~~text
Global methods:
  STANDARD
  EXPRESS

Tenant A:
  enabled = STANDARD only

Tenant B:
  enabled = both
  custom display label for EXPRESS
~~~

Separate:

- Global definition of codes and semantics.
- Which options a tenant has enabled/disabled.
- Permitted tenant-specific overrides (labels, cutoffs, preferences).
- Whether tenant-defined extension codes are supported.
- Who is authorized to edit tenant settings.

A cache key holding only `dataset=shipping-methods` can leak Tenant A data to Tenant B. Partition caches by tenant/scope, locale, filters, and policy version whenever responses vary along those axes.

Never trust a raw `tenantId` inside an unverified payload in place of authorization. Owners must validate workload identity, tenant scope, and access rights on reference records.

## 19. Business policy differs from code catalogs

`CustomerTier` may list `SILVER`, `GOLD`, `PLATINUM`—that is a code list. Yet who qualifies for `GOLD` and what discount applies belong to policy domains.

Dangerous design:

~~~text
Checkout reads tier = GOLD
Checkout assumes discount = 20%
Checkout calculates final price
~~~

when Pricing owns discount policy. Better:

~~~text
CRM provides customer segment
Pricing calculates quote using current policy
Ordering stores accepted quote snapshot
~~~

Reference values act as inputs to rules, not the rules themselves. When every consumer reimplements business rules, capability ownership fragments.

## 20. Distributing reference data

| Mechanism | Best fit | Trade-offs |
|---|---|---|
| **Sync API** | Fresh data, dynamic queries, or owner validation | Network latency and runtime dependency |
| **Local cache** | High read volume, staleness budget acceptable | Invalidation and stampedes |
| **Immutable snapshot** | Moderate datasets needing consistent releases | Download/version activation mechanics |
| **Change event** | Multiple consumers needing near-real-time updates | Duplicates, lag, ordering, gaps |
| **Versioned package** | Very static data updated on deploy cadence | Version drift across apps |
| **Read projection** | Combined queries or UIs spanning multiple owners | Eventual consistency |
| **CDC bridge** | Migrating from legacy DBs | Schema coupling; avoid keeping permanently |

Choose based on freshness, reliability, consumer count, dataset size, churn rate, and staleness risk. Never put a centralized `ReferenceData` HTTP call on the hot path of every request merely because code lists are grouped together.

## 21. Sync APIs and HTTP cache semantics

Catalog endpoint:

~~~http
GET /v1/reference-data/shipping-methods?locale=vi-VN
Accept: application/json
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shipping-methods-v17-viVN"
Cache-Control: private, max-age=300

{
  "dataset": "shipping-methods",
  "datasetVersion": 17,
  "items": [
    {"code": "STANDARD", "label": "Standard delivery", "status": "ACTIVE"},
    {"code": "EXPRESS", "label": "Express delivery", "status": "ACTIVE"}
  ]
}
~~~

Client revalidation:

~~~http
GET /v1/reference-data/shipping-methods?locale=vi-VN
If-None-Match: "shipping-methods-v17-viVN"
~~~

If unmodified, the server returns **304 Not Modified**. ETags save bandwidth, provided they cover every dimension affecting representation: locale, tenant, permissions, filters, data version, and visible fields.

Set `Cache-Control` `public`/`private` to match data sensitivity; never cache tenant-specific data inside shared caches without safe partitioning and access controls.

**An HTTP representation ETag is not automatically a business policy version.** Name and manage each version type distinctly.

## 22. Never replace domain decisions with global catalogs

`GET /shipping-methods` lists all defined methods. Yet Checkout needs **eligible options for a specific order**.

Example:

~~~http
POST /v1/delivery-options/quote
Content-Type: application/json

{
  "deliveryAddressId": "A-90",
  "items": [
    {"sku": "BOOK-21", "quantity": 2}
  ]
}
~~~

The Fulfillment/Pricing owner evaluates address, weight, item rules, carrier capacity, and pricing policies, returning eligible options or a time-bound quote.

At order submission, the owner verifies the quote/version remains valid. Frontends must never pull `code=EXPRESS` from a stale cache and unilaterally assume shipping eligibility.

Catalog APIs solve **data lookup**, not **domain decision-making**.

## 23. Caching: TTL is a freshness decision

Caching techniques:

- Local in-memory cache, Redis, or local snapshot files.
- Read-through loading on miss.
- Refresh-ahead prior to TTL expiration.
- Conditional ETag fetches.
- Event-driven invalidation.
- Request coalescing to prevent stampedes on cold misses.
- Stale-while-revalidate for non-sensitive data.
- Stale-if-error within a published window.
- Cache warming on startup/deploy.

Parameters to specify:

| Parameter | Meaning |
|---|---|
| Fresh TTL | How long cached entries count as fresh |
| Maximum stale age | Max tolerable age when serving stale fallback |
| Refresh interval | Background refresh cadence |
| Cache key scope | Dataset, tenant, locale, version, query |
| Negative cache TTL | How long missing/unknown codes remain cached |
| Refresh timeout | Deadline calling the source |
| Eviction policy | Behavior when memory fills |
| Failure fallback | Behavior when the owner is unreachable |

A 24-hour TTL may suit country labels yet fail badly when a payment method is urgently disabled. **Never apply one global TTL across all datasets.**

## 24. Stale caches: what is and isn't safe

| Task | Stale data tolerable? | Notes |
|---|---|---|
| Rendering country names | Usually yes | Purely UI |
| Rendering category labels | Within limits | Do not drive business commits off stale data |
| Viewing finalized order snapshots | Yes | Snapshots preserve historical truth |
| Calculating final shipping fees | Never rely solely on cache | Require an owner quote |
| Deciding refund eligibility | No | Domain owner must confirm |
| Checking tenant permissions | Strictly constrained | Follow security consistency policies |
| Analytics under historical taxonomy | Yes if intentional | Label historical vs. current clearly |
| Selecting delivery method | UI only; insufficient for submit | Owner validates on command |

When caches/sources are unavailable, services may degrade read-only, serve last-known-good, fail closed, or queue pending operations. Match fallback behavior to business consequences rather than blindly prioritizing availability.

## 25. Versioned snapshots and atomic activation

For a 1,000-row catalog, owners can publish:

~~~json
{
  "dataset": "shipping-methods",
  "datasetVersion": 18,
  "schemaVersion": 2,
  "generatedAt": "2026-11-11T10:00:00Z",
  "effectiveFrom": "2026-11-20T00:00:00Z",
  "checksum": "sha256-canonical-dataset-content",
  "items": [
    {"code": "STANDARD", "status": "ACTIVE"},
    {"code": "EXPRESS", "status": "ACTIVE"}
  ]
}
~~~

Consumers should:

1. Download the snapshot to a staging area.
2. Verify checksums/signatures if present, schema, size, and version.
3. Validate code uniqueness and referential integrity.
4. Persist the new release durably if needed.
5. Activate via **atomic pointer swap** once `effectiveFrom` arrives.
6. Emit active version and freshness metrics.
7. Keep rollback pointers/prior versions within reasonable retention.

Avoid mutating live cache entries record by record while traffic reads half-old, half-new datasets. **Atomic snapshot swaps** keep each release internally consistent.

## 26. Incremental events, deduplication, and gap detection

Sample event:

~~~json
{
  "eventId": "refevt-920",
  "eventType": "ReferenceDatasetPublished",
  "dataset": "shipping-methods",
  "schemaVersion": 2,
  "datasetVersion": 18,
  "occurredAt": "2026-11-11T10:00:00Z",
  "publisher": "fulfillment-service"
}
~~~

Consumers receive the event and pull snapshot v18 or apply deltas per contract.

Risks:

- Duplicate event delivery.
- Consumer receives v19 before v18.
- v18 is lost due to pipeline faults.
- Retried v17 arrives after v19.
- Events publish before snapshot artifacts become downloadable.
- Consumers subscribe to partial streams yet assume contiguous version numbers.

Safeguards:

- Deduplicate by `eventId`/`datasetVersion`.
- Never let older versions overwrite newer snapshots.
- Detect version gaps strictly against contract-guaranteed sequences.
- Re-fetch full canonical snapshots from owners when gaps occur.
- Maintain retention, replay, and reconciliation.
- Separate `schemaVersion` from `datasetVersion`.
- Monitor outbox lag, broker lag, and per-consumer active versions.

Change events are **distribution signals**, not license for consumers to invent new write sources.

## 27. Transactional Outbox for reliable publication

Failure scenario:

~~~text
Reference DB commits datasetVersion=18
Message broker publish fails
Consumers remain at v17
~~~

Outbox pattern:

~~~text
BEGIN TRANSACTION
  Update authoritative records
  Increase dataset version
  Insert outbox event: DatasetVersionPublished(18)
COMMIT

Dispatcher:
  Publish event
  Mark outbox as published
~~~

Publishers can emit duplicates if crashing after broker ACK before marking published. Consumers must be idempotent. With parallel dispatchers, guarantee per-dataset ordering if consumers depend on version sequences.

Publish major catalog updates as **one consistent dataset release** rather than streaming hundreds of uncoordinated deltas lacking atomic activation when business rules demand simultaneous switches.

## 28. Write APIs for reference data need workflows

A generic `PUT /lookup/{type}/{code}` open to all services easily bypasses governance.

Proposing a new shipping method:

~~~http
POST /v1/shipping-method-proposals
Content-Type: application/json

{
  "code": "SAME_DAY",
  "displayName": "Same-day delivery",
  "requestedEffectiveFrom": "2026-11-20T00:00:00Z",
  "reason": "Fulfillment capacity expanded"
}
~~~

Depending on impact, workflows follow:

~~~text
Propose
  |
  v
Validate
  |
  v
Approve
  |
  v
Build versioned dataset
  |
  v
Publish
  |
  v
Monitor consumer adoption
~~~

Low-impact lists may get by with audited CRUD validation. High-impact codes affecting thousands of transactions require approvals, effective dating, and rollback policies.

Never allow one Admin UI to directly mutate multiple services' databases simply because a user holds UI admin privileges.

## 29. Dataset releases must respect compatibility

Generally safer changes:

- Adding optional labels.
- Adding metadata with explicit defaults.
- Adding new codes when consumers tolerate unknown values.
- Adding new query APIs.
- Improving internal storage without altering public semantics.

Potentially breaking changes:

- Changing meanings of active codes.
- Deleting codes referenced historically.
- Changing units, precision, or identifier formats.
- Altering status semantics.
- Adding enum values when clients switch exhaustively without defaults.
- Shifting `validFrom` such that pending transactions alter behavior.
- Changing key normalization, namespaces, or compound ID assembly.
- Altering required fields or dropping old fields prematurely.

Versioning requires more than bumping a number. Run consumer impact analyses, contract tests, deprecation notices, telemetry, and migration plans.

## 30. Deprecation and aliases

Legacy codes transition through:

~~~text
ACTIVE
  |
  v
DEPRECATED
  |
  v
RETIRED
  |
  v
ARCHIVED (if allowed by retention policy)
~~~

When replacing a code:

1. Publish the new code and semantics.
2. Verify whether old and new codes are truly equivalent.
3. Preserve historical decoding for as long as needed.
4. Permit or block new transactions under old codes per policy.
5. Support time-bound aliases/mappings where helpful.
6. Track which consumers still send old codes.
7. Set sunset dates or retirement criteria.
8. Check impact on reports, ETL, warehouses, and snapshots.
9. Never silently rewrite codes on finalized transactions without business migration.

Retired codes may still need to **remain readable indefinitely in archived records**. Disallowing new usage differs from erasing history.

## 31. Pre-release data quality checks

Common validations:

- Non-empty codes matching patterns and unique within scope.
- No two `ACTIVE` records colliding inside overlapping effective windows.
- `validFrom` strictly precedes `validTo`.
- Parent codes exist with zero taxonomy cycles.
- `replacedBy` links form no cycles.
- Mandatory locale translations present.
- New enums/codes do not break critical consumers.
- Effective dating obeys policy.
- Zero accidental PII/secrets published.
- Owner, approver, and audit references recorded.
- Checksums and schema serialization consistent.
- Business policies covered by integration/contract tests.

Even a 30-row dataset causes massive damage if shipping fee classifications are wrong. Treat data quality as part of the **release pipeline**, not casual data entry.

## 32. Reconciling diverged copies

Suppose a consumer missed `DatasetPublished` v18 and sits on v17 while the owner reached v19.

Process:

~~~text
Consumer reports active datasetVersion
Owner reports published datasetVersion
         |
         v
Compare version and checksum
         |
         +--> equal: healthy
         |
         +--> mismatch:
                fetch canonical snapshot
                validate
                atomically replace local version
                record reconciliation outcome
~~~

Do not check row counts alone. Two 100-row datasets can still differ in statuses, effective windows, or parent hierarchies.

For massive datasets, use partition checksums and incremental backfills. For small/medium datasets, periodically pulling full snapshots is usually simpler than maintaining complex CDC syncs.

Reliable systems always support **recovering directly from authority**, never trusting that event streams never drop messages.

## 33. Java/Spring Boot: query API and ETag

Illustrative DTOs:

~~~java
import java.util.List;

public record ReferenceItem(
    String code,
    String label,
    String status,
    long recordVersion
) {}

public record DatasetResponse(
    String dataset,
    long datasetVersion,
    List<ReferenceItem> items
) {}
~~~

Controller:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/reference-data")
public final class ReferenceController {
    private final ReferenceQueryService query;

    public ReferenceController(ReferenceQueryService query) {
        this.query = query;
    }

    @GetMapping("/{dataset}")
    public ResponseEntity<DatasetResponse> get(
            @PathVariable String dataset,
            @RequestParam(defaultValue = "vi-VN") String locale,
            @RequestHeader(
                value = "If-None-Match",
                required = false
            ) String currentEtag) {

        DatasetResponse data = query.publishedDataset(dataset, locale);
        String etag = "\"" + dataset + "-" +
            data.datasetVersion() + "-" + locale + "\"";

        if (etag.equals(currentEtag)) {
            return ResponseEntity.status(304).eTag(etag).build();
        }
        return ResponseEntity.ok().eTag(etag).body(data);
    }
}
~~~

This is a skeleton omitting auth, tenant scoping, schema validation, and `Cache-Control`. Production must ensure ETags reflect **exact per-locale/tenant representations and every relevant field**. If a label updates without incrementing `datasetVersion`, this ETag becomes stale; hashing canonical representations avoids this.

Do not call public APIs on every internal lookup when local snapshots meet freshness and contract rules.

## 34. Java: atomic local snapshot

~~~java
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

public record ReferenceSnapshot(
    long version,
    Map<String, ReferenceItem> values
) {}

public final class ReferenceCache {
    private final AtomicReference<ReferenceSnapshot> current =
        new AtomicReference<>(
            new ReferenceSnapshot(0, Map.of())
        );

    public ReferenceItem find(String code) {
        return current.get().values().get(code);
    }

    public long currentVersion() {
        return current.get().version();
    }

    public boolean activate(ReferenceSnapshot next) {
        ReferenceSnapshot prev = current.get();
        if (next.version() <= prev.version()) {
            return false;
        }
        return current.compareAndSet(prev, next);
    }
}
~~~

`AtomicReference` prevents readers from seeing half-updated caches. Production usage additionally needs:

- Immutable maps or defensive copies.
- Checksum/schema validation prior to activation.
- Durable version persistence if needed across restarts.
- Retry loops when `compareAndSet` loses to concurrent refreshes.
- Effective-date gating so future releases never activate early.
- Tenant/locale cache isolation.
- Staleness policies, metrics, and refresh backoff.
- Keeping local caches subordinate to authoritative domain commands.

This code illustrates atomic in-process snapshot swapping only; it does not provide distributed coordination across clusters.

## 35. Multi-service example: shipping methods

Suppose:

- Fulfillment owns `ShippingMethod` and `DeliveryZone`.
- Pricing owns `ShippingQuote`.
- Ordering owns Order snapshots and lifecycle.
- Billing owns `Invoice`.

Flow:

~~~text
Client requests eligible options
             |
             v
      Fulfillment owner
             |
             v
    Client selects method
             |
             v
      Ordering SubmitOrder
          /     |     \
         v      v      v
    Pricing  Fulfillment  Payment
     quote    capacity     auth
         \      |      /
              v
         OrderConfirmed
              |
              v
            Billing
~~~

If `EXPRESS` is temporarily disabled:

- UI caches may keep showing `EXPRESS` within permitted staleness bounds.
- Fulfillment rejects invalid commands.
- Ordering never flips `EXPRESS=ACTIVE` on its own to "help" the user.
- Prior finalized orders keep their contracted reference snapshots.
- Billing leaves past invoices intact when current labels update.
- Consumer projections refresh upon receiving the new version.

Shared reference data never erases individual capability ownership.

## 36. Migrating away from a shared lookup table

Suppose a monolith has a `lookup_values` table holding `COUNTRY`, `SHIPPING`, `CURRENCY`, `PRODUCT_CATEGORY`, `CUSTOMER_TIER`, and `RETRY_POLICY` read/written directly by many services.

Roadmap:

1. **Inventory:** list types, rows, owner candidates, SQL readers/writers, business usage.
2. **Classify:** separate reference, master, business policy, and technical config.
3. **Assign ownership:** assign business stewards and writer services.
4. **Define contracts:** IDs, codes, statuses, versions, temporal semantics, auth.
5. **Single writer:** route writes through the owner; stop arbitrary consumer mutations.
6. **Backfill:** copy into new storage preserving legacy code mappings.
7. **Publish:** expose APIs/snapshots/events; use outbox for reliable propagation.
8. **Shadow reads:** compare new and old sources without altering decisions.
9. **Cutover:** switch consumer cohorts while measuring mismatches/staleness/errors.
10. **Revoke legacy grants:** block direct writes, phase out direct reads.
11. **Retire bridges:** remove legacy tables and CDC paths per plan.
12. **Operate:** monitoring, contract tests, reconciliation, ownership catalogs.

Never let two places serve as concurrent authoritative writers during cutover unless an explicit conflict/transaction protocol exists. **One primary writer at any moment** sharply cuts data-drift risk.

## 37. CDC is a bridge, not an ideal contract API

Change Data Capture streams legacy table changes to a broker:

~~~json
{
  "table": "lookup_values",
  "operation": "UPDATE",
  "before": {"type": "SHIPPING", "value1": "STANDARD"},
  "after": {"type": "SHIPPING", "value1": "EXPRESS"}
}
~~~

Consumers are forced to understand `value1` and `type`. Whenever the owner refactors storage, consumers break.

Use controlled CDC for migrations or specialized pipelines. Once domain owners stabilize, switch to **semantic events** such as `ShippingDatasetPublished` or `ShippingMethodDeprecated` with explicit schemas, versions, and contracts.

If legacy history lacks `validFrom`/`validTo`, never fabricate historical timestamps during migration. Tag provenance and confidence levels, drawing from audit logs/historical evidence where available.

## 38. Privacy, security, and tenant isolation

Reference data can hold sensitive info: customer risk tiers, fraud reason codes, unannounced launch regions, or tenant-specific entitlements.

Requirements:

- Classify datasets as public/internal/confidential/restricted.
- Authenticate and authorize all queries and writes.
- Enforce tenant-aware filtering and cache partitioning.
- Apply least-privilege permissions across read, propose, approve, publish, and rollback actions.
- Encrypt in transit and at rest where required.
- Audit who modified which code, version, and when.
- Govern retention across snapshots, event logs, DLQs, caches, and backups.
- Never place secrets or API tokens inside public "shared config."
- Never let frontends enforce security rules off stale enums.
- Test against cross-tenant cache leaks and unauthorized field access.

Data catalogs aid discovery without granting read permissions. Infrastructure platform teams do not automatically own dataset semantics.

## 39. Failure scenario: bad catalog release

An admin modifies `ShippingZone`, causing 10,000 new orders to calculate wrong shipping fees.

Recovery steps:

1. Identify affected dataset version, changed rows, and effective window.
2. Halt further publications if the source remains flawed.
3. Publish a corrective version or rollback release via controlled workflows.
4. Invalidate/refresh consumer caches.
5. Assess transactions created during the faulty window.
6. Execute data repair/compensation if domain owners determine necessary.
7. Measure recovery via `datasetVersion`, error rates, and business outcomes.
8. Preserve full audit trails—never erase evidence of the error.
9. Add validation, approval, and contract tests to prevent recurrence.

**Data rollback differs from code rollback.** Business actions already committed do not automatically unwind when reference codes revert.

## 40. Failure scenario: a consumer drops an event

Owner published v21, while Search projection sits on v19.

- Inspect active versions and checksums.
- Check outbox/broker/consumer lag.
- Replay v20/v21 if stream history and semantics permit.
- If events are missing, fetch canonical snapshot v21.
- Validate and swap atomically.
- Measure freshness age and recovery SLOs.
- Never edit owner DBs from Search.
- For critical clients, fail closed if staleness breaches budgets.

A `"service healthy"` dashboard is insufficient; monitor **consumer version lag**.

## 41. Failure scenario: cache mixing tenants

Cache key:

~~~text
shipping-methods:vi-VN
~~~

breaks when Tenant A and Tenant B enable different methods.

Include:

~~~text
dataset
+ tenant scope
+ locale
+ authorization or eligibility dimensions
+ dataset/policy version
~~~

Every parameter does not belong in every key, yet any variable altering responses must be isolated. Alongside cache keys, services must still enforce authorization; knowing an ID or code never authorizes access to another tenant's data.

Test cache hits, misses, refreshes, evictions, and concurrent multi-tenant traffic.

## 42. Observability and SLOs

Signals to track:

| Metric | Purpose |
|---|---|
| `publishedDatasetVersion` | Latest version at owner |
| `consumerActiveVersion` | How current each consumer is |
| `versionAdoptionLag` | How long sync lags behind |
| `snapshotAge` | Age of actively served data |
| `refreshFailures` | Broken synchronization paths |
| `checksumMismatch` | Diverged copies despite matching version numbers |
| `invalidCodeRate` | Clients submitting unknown or outdated codes |
| `deprecatedCodeUsage` | Unmigrated consumers |
| `publicationLeadTime` | Review-to-publish cycle duration |
| `outbox`/`brokerLag` | Delayed event delivery |
| `cacheHit`/`staleServeRate` | Cache efficiency vs. staleness exposure |
| `contractCompatibilityFailures` | Breaking changes |
| `businessRejectionRate` | Users rejected due to stale reference data |

Illustrative SLOs:

~~~text
99.9% of critical consumers apply a published
ShippingMethod dataset within 60 seconds.

99.9% of reference API reads succeed within
the agreed latency budget.

All new shipping commands are validated
against effective rules by the authoritative capability.
~~~

These thresholds are examples, not universal standards. Tailor targets to business deadlines and operational maturity.

Never attach unbounded raw `userId`/`orderId`/`tenantId` as metric labels; rely on aggregated metrics paired with access-controlled logs and traces.

## 43. Contract testing and data quality testing

Required tests:

- API schema and code-type compatibility.
- Consumer handling of unknown codes and new optional fields.
- Duplicate code and overlapping effective-period validation.
- Hierarchy cycles, missing parents, and `replacedBy` loops.
- Locale fallbacks and mandatory labels.
- Tenant isolation on cache hits.
- Outbox publish failures followed by retries/duplicate events.
- Consumer receiving dataset v19 before v18.
- Snapshot refresh detecting checksum mismatches.
- Future `effectiveFrom` timestamps and timezone boundaries.
- Commands submitted with stale codes.
- Historical transactions retaining snapshots across reference updates.
- Deprecation aliases across transition windows.
- Shared DB cutover preserving a single authoritative writer.
- Corrective/rollback releases preserving audits without erasing transactions.
- Provider/Reference API unavailability obeying stale-if-error/fail-closed policies.

Tests must verify more than HTTP 200; prove semantics, version adoption, and business correctness under delayed data.

## 44. Sample ADR

~~~text
ADR: Ownership of ShippingMethod reference data

Context:
  Ordering, Checkout, Support and Reporting use delivery codes.
  Legacy systems share a writable lookup table.

Decision:
  Fulfillment owns ShippingMethod semantics and lifecycle.
  Only Fulfillment has authoritative write privileges.
  Consumers use versioned snapshots, a query API and change events.

Contract:
  Stable code, record ID, status, locale labels,
  datasetVersion, schemaVersion, validFrom/validTo.

Consistency:
  UI may serve last-known-good labels within a bounded stale window.
  Business commands must be validated by the owner.
  Orders retain accepted shipping snapshots.

Publishing:
  Approved releases are immutable and checksummed.
  Outbox publishes DatasetVersionPublished.
  Consumers deduplicate and re-fetch snapshots on gaps.

Migration:
  Single-writer cutover, backfill, shadow-read,
  consumer adoption, revoke direct SQL grants.

Security:
  Least privilege, tenant-aware caching, publication audit.

Observability:
  Version adoption lag, refresh failures, unknown codes,
  deprecated usage and business command rejection.

Rejected:
  Shared SQL write access and runtime lookup for every UI request.
~~~

ADRs must materialize into database permissions, API contracts, deployments, tests, and runbooks. A document alone will not stop another service from running `UPDATE` on a shared table.

## 45. Practice exercise

**Scenario:** A company has a shared table:

~~~sql
CREATE TABLE common_codes (
  type VARCHAR(50),
  code VARCHAR(50),
  label VARCHAR(255),
  value1 VARCHAR(255),
  value2 VARCHAR(255)
);
~~~

Types include `COUNTRY`, `SHIPPING_ZONE`, `DISCOUNT_TIER`, `ORDER_STATUS`, `CURRENCY`, and `CUSTOMER_SEGMENT`. Multiple services read and write directly.

**Requirement:** Propose an ownership plan, distribution strategy (snapshot/API) per dataset, code-change strategy, and migration path.

### Hints

1. `COUNTRY`/`CURRENCY` metadata: designated steward, versioned datasets if suitable.
2. `SHIPPING_ZONE`: Fulfillment, with effective dating and related policies.
3. `DISCOUNT_TIER`: Pricing/Promotion, separating reference codes from pricing rules.
4. `ORDER_STATUS`: Ordering state machine; never let `common_codes` dictate transitions.
5. `CUSTOMER_SEGMENT`: CRM/Customer capability under appropriate tenant/PII policies.
6. Block non-owner writers after switching APIs/commands.
7. Backfill preserving legacy code mappings, shadow-read, and reconcile.
8. Consumers use snapshots/APIs/events rather than private SQL `JOIN`s.
9. Establish deprecation windows, unknown-code fallbacks, and compatibility tests.
10. Preserve historical snapshots, audits, and version adoption SLOs.

### Self-check questions

- When `SHIPPING_ZONE` labels change, should past orders change?
- Who decides when an option is disabled immediately?
- How can UIs show cached options while keeping order submission accurate?
- If a consumer misses a new version, how does it recover?
- Is one shared `ReferenceDataService` required for every dataset?
- When two tenants customize labels, what must the cache key include?
- Is changing a code while keeping its meaning always safe?
- When rolling back a faulty dataset, do already-placed transactions roll back automatically?

Every answer must specify **authority, semantics, versions, timing, consumers, and failure recovery**.

## 46. Implementation checklist

### Ownership and definitions

- [ ] Distinguished reference, master, transactional, config, and business policy data.
- [ ] Each dataset has a business owner/steward.
- [ ] Single authoritative writer enforced via permissions.
- [ ] Codes/IDs carry clear semantics, namespaces, and uniqueness scopes.
- [ ] Display labels never used as business keys.
- [ ] `ACTIVE`/`DEPRECATED`/`RETIRED` lifecycle defined where needed.
- [ ] `record`/`dataset`/`schema`/`policy` versions separated.
- [ ] Effective dating and historical snapshot policies defined where needed.
- [ ] Universal lookup tables do not hide business rules.

### Distribution and consistency

- [ ] API, cache, snapshot, event, or package chosen by freshness needs.
- [ ] Cache keys include tenant, locale, query, and version appropriately.
- [ ] Snapshots download and activate atomically.
- [ ] Event deduplication, gap detection, and reconciliation designed.
- [ ] Outbox used when DB state and publish intent must stay consistent.
- [ ] Consumers enforce bounded staleness policies and clear fallbacks.
- [ ] Domain owners validate all critical commands.
- [ ] Consumers never directly mutate owners' private storage.
- [ ] Migration plans exist for schema/dataset version bumps.

### Governance, security, and operations

- [ ] Approval, publication, and auditing match impact severity.
- [ ] Deprecation, aliases, mappings, and migration windows defined.
- [ ] Contract tests and data quality checks active.
- [ ] Authorization and tenant isolation enforced.
- [ ] Unnecessary secrets/PII excluded from snapshots/events.
- [ ] Published versions, consumer lag, and cache staleness monitored.
- [ ] Snapshot checksums and gap-recovery refreshes implemented.
- [ ] Runbooks ready for bad releases or missed events.
- [ ] Transaction history never rewritten by current catalog updates.
- [ ] Migration off shared DB enforces single writer and grant revocation.

## 47. Conclusion

Shared data in Microservices must be governed as **an owner-backed, semantic contract**, never a SQL table every service freely edits. Reference catalogs may be small in rows yet broad in blast radius: identities and codes must stay stable, changes follow lifecycles, effective dating, and compatibility controls, and historical transactions keep finalized versions/snapshots intact.

Systems can share via APIs, immutable snapshots, caches, events, or read models depending on freshness and reliability targets. A single authoritative writer, strict permissions, reliable publishing, idempotency, reconciliation, and domain validation let consumers share information without spawning competing sources of truth.

**Keep ownership aligned with business capabilities, share through explicit contracts, and govern changes by version.** That foundation keeps services independently deployable, data explainable, and systems recoverable whenever a release or consumer fails.
