# Cross-Service Object Identification and Referencing

## 1. Problem: how do services know about each other's objects?

In a microservices architecture, each service may own its own data model, transactions, and database. Order needs to know which customer an order belongs to; Payment needs to link a charge to an order; Inventory needs to know which order a reservation is for; Shipping needs a delivery address and order ID to create a shipment.

This does not mean services are allowed to read and write each other's tables directly. When separating data ownership, we need a way to **stably identify objects** and **reference across boundaries** without depending on another service's internal storage layout.

Example:

    Customer Service
      owns: Customer(customerId)
               |
               | customerId + read/event contract
               v
    Order Service
      owns: Order(orderId, customerId, shippingSnapshot)
               |
               | orderId + amount + command
               v
    Payment Service
      owns: PaymentAttempt(paymentAttemptId, orderId)

Order stores `customerId` to indicate **the related customer**, without thereby becoming the owner of the Customer profile. Payment stores `orderId` to link a payment attempt to an order, yet must not modify order status by accessing Order's database directly.

**Core principle:** Every ID needs an issuing authority and a clear uniqueness scope; every reference needs an authoritative source, lifecycle semantics, and a way to handle changes or loss of accessibility in the referenced data.

### Learning objectives

After this lesson, you can:
1. Distinguish identity, reference, foreign key, business key, external ID, correlation ID, and idempotency key.
2. Choose an ID strategy suited for independent data creation, security, and operational needs.
3. Design cross-service references without imposing cross-database transactions or `JOIN`s.
4. Analyze how to verify existence, eligibility, and access permissions for objects from another service.
5. Handle deletion, merging, code changes, stale data, delayed events, and orphan references.
6. Design API/event contracts with IDs, versions, tenant scope, and valid snapshots.
7. Implement Java/Spring examples and build tests covering lifecycle, concurrency, and security.
8. Record architectural decisions via ADRs and practice exercises.

**Scope:** "Data ownership" here refers to authority over managing business state. It does not automatically cover legal ownership or every data protection obligation, though security, privacy, and erasure requirements must be incorporated into reference design whenever relevant.

---

## 2. Foundational concepts

### 2.1. Identity: who is this object?

**Identity** is a stable marker distinguishing one business object from others within a scope.

Examples:
- `customerId = cus_01HZY...` identifies a customer profile.
- `orderId = ord_01HZZ...` identifies an order.
- `paymentAttemptId = payatt_...` identifies a payment attempt.
- `reservationId = res_...` identifies an issued stock hold.
- `tenantId = ten_...` identifies an organization scope in a multi-tenant system.

An ID may be a string, integer, UUID, or another form. More important than format are **uniqueness semantics, stability, and issuance contract**.

### 2.2. Reference: a meaningful association

A **reference** is a link from one object or message to another object. For example, `Order.customerId` means "this order relates to the customer profile carrying that ID" under policy.

A reference is not necessarily a **database foreign key**. Inside the same database and ownership boundary, physical foreign keys can be appropriate. Across services, references are typically held as scalar IDs paired with contracts for validation, querying, and reacting when the target object changes.

### 2.3. A database primary key is not always a public ID

A table may have an auto-increment `id` column to optimize storage. Yet a public API may need an ID that does not change when:
- Migrating data to another database.
- Merging or splitting schemas.
- Replicating data across regions.
- Importing profiles from legacy systems.
- Moving to new partitions/shards.
- Changing ORM/persistence mechanisms.

If every consumer depends on an internal primary key, storage decisions force contract changes. You can expose a **stable public ID** while choosing internal keys to suit the datastore.

Example:

    internal_pk BIGINT  = 87234   (internal to Customer)
    customer_id VARCHAR = cus_8GK... (published contract)

Not every system must keep two separate fields. If an existing key is already stable and meets requirements, one ID may suffice. Separate them only with clear justification.

### 2.4. Natural keys vs. surrogate keys

A **natural key** is an attribute carrying business meaning such as email, phone number, tax ID, or product code. A **surrogate key** is an ID issued purely for identification.

Natural keys frequently change or have edge cases:
- Customers can change email/phone numbers.
- Emails may be unverified or shared contextually.
- Supplier product codes can be corrected.
- Some business registration codes vary by country/organization type.
- A code may be reused after some time.

Therefore, never default to treating email as `customerId`, or SKU as a system-wide immutable identifier. Use business keys for searching and policy-scoped uniqueness checks, while durable references usually rely on a stable ID independent of mutable attributes.

### 2.5. Correlation ID and idempotency key are distinct concepts

- **Business object ID:** Identifies a specific object, such as `orderId`.
- **Correlation ID:** Connects logs/traces of one process across multiple services.
- **Request ID:** Distinguishes a single request or communication call.
- **Idempotency key:** Identifies **the same state-mutating intent** to guard against duplicate writes across retries.
- **Event ID:** Distinguishes a single emitted event, aiding redelivery detection.
- **Aggregate version:** Expresses state revision within an aggregate scope.

Never use a fresh `traceId` generated on each retry as an idempotency key, or treat `eventId` as `orderId`. Each ID serves a distinct decision.

---

## 3. Who has authority to issue IDs?

A clear design must answer:
- Which capability owns the object?
- Which service has authority to create and declare the object exists?
- Is the ID issued before or after data is persisted?
- May callers pick the ID, or only supply a deduplication key?
- Is the ID unique system-wide, per tenant, or per object type?
- Can the ID ever change after creation?
- When an object is deleted, may its ID be reissued to a new object?

### 3.1. Provider-issued ID model

For example, Order receives a create-order command and returns `orderId`:

~~~http
POST /orders
Idempotency-Key: checkout-session-88
Content-Type: application/json

{
  "customerId": "cus_123",
  "items": [
    {"productId": "prod_77", "quantity": 2}
  ]
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /orders/ord_456
Content-Type: application/json

{
  "orderId": "ord_456",
  "status": "PENDING"
}
~~~

Order is the authority issuing and managing `orderId`; consumers use that ID for API calls or event correlation. If the request times out, the client does not blindly create another order, instead retrying with the stable idempotency key or querying per contract.

### 3.2. Client-generated IDs when genuinely needed

In offline-first or distributed systems, clients may need to generate IDs upfront to link unsynchronized records. UUIDs or sufficiently wide IDs with clear issuance rules work well here.

However, a caller generating an ID does not empower the caller to unilaterally declare an object valid:
- The owner service still validates data, permissions, and state.
- One client cannot overwrite another tenant's object using a guessable ID.
- Same ID with different payload requires conflict handling.
- If an ID can be generated before the object exists, references must tolerate pending/unresolved states.

### 3.3. What scope is an ID unique within?

A string `"123"` could be:
- An internal `customerId` in Tenant A.
- An internal `customerId` in Tenant B.
- An `orderId` from another system.

You cannot drop `"123"` into an event and assume the entire system knows which object it denotes. Contracts must clarify **namespace, object type, and tenant scope** when needed.

A logical key can be:

    (tenantId, objectType, objectId)

Or the provider issues globally unique IDs while still enforcing tenant authorization on access.

**Uniqueness does not replace authorization.** Global IDs distinguish objects, yet holding an ID never proves the caller is authorized to access the object.

---

## 4. Choosing an ID type: benefits and trade-offs

| ID type | Advantages | Risks / considerations |
|---|---|---|
| DB auto-increment integer | Short, index-friendly, internally convenient | Hard to issue offline/multi-source; can leak ordering and volume |
| Random UUID | Easy to generate anywhere; tiny collision risk if generated properly | Longer than integers; affects indexes and display |
| Time-based/sequential UUID | Can improve index locality and sorting | Do not infer security or correctness solely from timestamps |
| ULID or lexicographic ID | Readable, carries time component, sortable | Needs standardized encoding and same-millisecond generation rules |
| Snowflake-like ID | Compact, distributable via worker/time bits | Depends on node/clock config; collision risk if mismanaged |
| Business key (email, SKU) | User-friendly | Mutable, not always unique, potentially sensitive data |
| Prefixed opaque ID | Distinguishes object type, easy to support/debug | Prefix alone guarantees neither uniqueness, auth, nor checkability |

There is no single format right for all systems. Selection criteria include:
- Must IDs be generated independently offline or across multiple regions?
- How strongly do index performance and storage footprint matter?
- Are IDs exposed in public URLs?
- Is approximate creation-time ordering needed?
- Are generator configs and clocks reliable?
- Could data imports/merges occur?
- Will consumers persist IDs long-term?
- Does the ID format become part of a public contract?

### 4.1. UUIDs are not an authorization mechanism

An unguessable random ID **does not replace** authorization. If `GET /orders/{orderId}` fails to verify user/tenant permissions, anyone obtaining an ID from logs, emails, or URLs gains unauthorized access.

Conversely, sequential IDs are not insecure on their own, though they make enumeration easier when authorization controls and rate limits are missing. Protect access at the authoritative service.

### 4.2. Do not use ID order in place of business sequence

Time-based UUIDs or Snowflake-like IDs correlate roughly with creation time. Yet never compare IDs to decide:
- Which event took effect most recently.
- Which order confirmed first transactionally.
- Which state transition is permitted.
- Which charge must be processed next.

ID ordering never replaces aggregate versions, transaction order, or explicitly defined business timestamps. If legal sequencing is required for invoices or vouchers, manage that sequence as its own rule with proper scope and constraints.

---

## 5. Public IDs should be stable, opaque, and narrowly meaningful

A public ID is part of a contract because consumers store it long-term. Commitments to consider:
- **Stability:** Do not alter IDs merely because databases change or shards move.
- **No reuse:** An ID that represented one object must never be reissued to another while stale consumer references may exist.
- **Clear uniqueness scope:** Globally unique vs. unique per tenant/namespace.
- **No internal parsing required:** Consumers should never slice strings to infer region, timestamp, business state, or ownership.
- **Well-defined formatting:** Type, max length, allowed characters, case sensitivity, and URL-encoding rules.
- **Contract-based referencing:** Use published APIs/events, never using IDs to query another service's internal tables.

Prefixed ID examples:

    cus_01J8...
    ord_01J9...
    pay_01JA...

Prefixes help catch type mismatches, while business logic still validates exact type, permissions, and relationships. Never rely on prefixes in place of explicit object types or tenant fields where full identification is required.

### 5.1. Avoid contracts relying on internal ID structure

Mistake:

    if (orderId.startsWith("EU-")) {
        routeToEurope();
    }

If the provider later changes ID strategies or relocates regions, consumers break.

Prefer a route-lookup contract or explicit semantic metadata managed by the owner service or routing layer. If a system intentionally embeds region-aware routing in IDs, publish that property and its evolution plan explicitly rather than letting consumers guess from samples.

### 5.2. Standardize representation

All parties must agree on:
- Is the ID a string or a number?
- Is it case-sensitive?
- Are hyphens normalized?
- Are leading zeros allowed?
- Must IDs be encoded/escaped in URLs/paths?
- Is whitespace trimmed or Unicode normalized?
- In JSON serialization, could large integers lose precision in JavaScript?

Particularly for 64-bit numeric IDs, some JavaScript environments cannot accurately represent large integers as `Number`. Using strings in JSON is safer whenever ranges exceed consumer precision limits.

---

## 6. Cross-service references are not cross-DB foreign keys

Suppose Order owns its own database and Customer owns its own database:

    Customer DB
      customer(customer_id, name, status)
            |
            | contract/customerId
            v
    Order DB
      orders(order_id, customer_id, address_snapshot)

`Order.customer_id` is a **logical reference**, not a foreign key that the Order database can enforce via constraint against the Customer DB.

Benefits:
- Customer can evolve internal schemas without Order migrating alongside.
- Neither service needs a shared transaction for local writes.
- Each can deploy on its own cadence while honoring contracts.
- Consumers are not tightly coupled to physical existence of source rows.

Trade-offs:
- No physical FK across two databases automatically blocks invalid references.
- Validation and update timing must be designed at the application level.
- A source object may be locked, deleted, or merged after a consumer stores its ID.
- Projections and events can lag.
- Anomalies in logical references require detection and reconciliation.

### 6.1. Do not use cross-database JOINs on core business flows

A query such as:

~~~sql
SELECT *
FROM order_db.orders o
JOIN customer_db.customers c
  ON o.customer_id = c.id;
~~~

may execute on some infrastructure, yet if Order relies on this query operationally, it depends directly on Customer's schema and permissions.

Alternatives:
- Order stores snapshot data required for order operations.
- Call Customer API when up-to-date authoritative details are needed.
- Build an event-driven read model combining data for display.
- Use API composition in a BFF/query service for select screens.
- Use a dedicated data warehouse/reporting store for cross-domain analytics.

Not every `JOIN` inside a single database is bad. The problem is **crossing ownership boundaries** using another team's private implementation details.

### 6.2. Shared DB infrastructure can still separate ownership

Two services may share a physical database cluster for operational cost savings, while maintaining separate schemas, credentials, migrations, and write privileges. If Order has direct `UPDATE` rights on Customer tables, logical boundaries are broken regardless of how many boxes appear on a diagram.

---

## 7. Validating reference existence: when and where?

When Order receives `customerId` or `productId`, at least three questions arise:
1. Does the ID match **format and scope**?
2. Does the object **exist** at a defined point in time?
3. Is the object **eligible under business rules** for the current action?

An HTTP `200` from `GET` on Customer proves the object was found and readable per contract, yet does not necessarily prove the customer may place an order or that status won't change immediately afterward.

### 7.1. Synchronous check at decision points

When business logic needs immediate answers, Order can call Customer to verify eligibility, or Catalog to verify `productId` and purchase policies.

Example:

    Client ---> Order.CreateOrder
                 |
                 +-- Customer.ValidatePurchasingEligibility
                 |
                 +-- Catalog.QuoteItems
                 |
                 +-- Inventory.ReserveStock
                 |
                 +-- Order persists state and snapshot

Synchronous checks still suffer TOCTOU: between `Validate` and Order commit, the customer could be suspended, an item unpublished, or a reservation expired. If hard invariants require lasting guarantees, use issued tokens/holds or versioned, time-bound reservations.

### 7.2. Preliminary checks vs. authoritative decisions

Catalog may expose `ProductExists` for early UI feedback. Yet Inventory decides whether stock can actually be held during `ReserveStock`. Cached catalog data must never count as a stock reservation guarantee.

Likewise, permission to read a Customer profile does not authorize Order to initiate payment on Customer's behalf. Each decision belongs to a distinct capability.

### 7.3. Asynchronous validation and pending states

In some systems, an object is created in service A and an event flows to B. B may receive a reference before its read model sees the object due to event lag. Contracts can support states like:

    REFERENCE_PENDING
       |
       +-- Resolved --> ACTIVE
       |
       +-- Timed out / invalid --> REJECTED or REVIEW_REQUIRED

Define wait limits, retries, reconciliation, and state ownership. Never equate "not yet found in projection" with "the object never existed."

### 7.4. Orphan references

An orphan reference links to an object that no longer exists, is no longer valid, or cannot be found under policy. Not every orphan is data corruption: a historical snapshot may retain the ID of a deleted customer if allowed and governed by policy.

Classify carefully:
- **Unexpected orphan:** Order points to a `customerId` that never existed; requires investigation/recovery.
- **Logical deletion:** Customer was deactivated, while old orders preserve history.
- **Out-of-order propagation:** Source record exists, projection hasn't caught up.
- **Merge/alias:** Old ID redirected to a new canonical ID.
- **Hidden by authorization:** Object exists, caller lacks permission to see it.
- **Temporarily unavailable:** Source service failed, existence indeterminable.

Never collapse all of these into a single boolean `exists`.

---

## 8. Referencing and data-copying strategies

### 8.1. Store ID only

Order stores `customerId` and calls Customer when displaying the latest name.

Advantages:
- Minimal data duplication.
- Clear authoritative source.
- Easy to reflect live updates.

Drawbacks:
- Network calls on the read path.
- Dependency outages reduce availability.
- Historical info may shift relative to transaction time.

Fits when current state is desired and latency/availability budgets permit.

### 8.2. Store ID + business snapshot

Order stores `customerId` alongside `shippingAddressSnapshot`, `productNameSnapshot`, and `unitPriceSnapshot` at finalization.

Advantages:
- Serves historical invoices/orders accurately.
- Immune to subsequent Customer/Catalog edits.
- Faster reads and fewer cross-service calls.

Drawbacks:
- Must define capture timing and snapshot source.
- Sensitive data requires retention/deletion policies.
- Consumers might confuse snapshots with live values.

**Important:** A snapshot is a distinct fact carrying point-in-time semantics. When a customer updates their current address, finalized delivery addresses on past orders do not automatically change if business history must stay intact.

### 8.3. Read models or materialized views

A query service builds a projection from `CustomerUpdated`, `OrderCreated`, and other events:

    Customer ------ CustomerUpdated -----+
                                        |
    Order --------- OrderCreated -------+--> OrderSummary projection
                                        |
    Shipping ------ ShipmentStatus -----+

Projections serve reads and typically update asynchronously.

Publish:
- Possible lag.
- `sourceVersion` or `updatedAt` where helpful.
- Replay/backfill mechanisms.
- Duplicate and ordering handling.
- Missing-event handling.
- Explicit rule forbidding projection use for invariant-bearing decisions.

### 8.4. API composition

A BFF calls Order, Customer, and Shipping on incoming requests and merges responses. Good for screens requiring fresh views, though it raises latency and couples availability across services.

Do not let the BFF start deciding Payment rules or Inventory holds merely because it holds merged DTOs.

### 8.5. Caching

A Customer cache may hold the latest observed name or status. Yet cached state never guarantees freshness at command acceptance time. Define TTLs, invalidation, versions, and authoritative sources.

---

## 9. Object lifecycle: what does an ID mean after deletion?

This area is frequently overlooked. Stored consumer IDs often outlive source records. Deletion policies must distinguish:
- **Deactivate / disable:** Object exists but cannot perform certain actions.
- **Soft delete:** Excluded from normal queries while internal data may persist.
- **Hard delete:** Source record purged per policy.
- **Archive:** Moved to cold storage; access paths change.
- **Merge:** Two objects combine, turning one ID into an alias or retired ID.
- **Redaction:** Sensitive attributes wiped/masked while historical identity stays for audit.
- **Pseudonymization:** Identifying details replaced with unlinkable tokens per policy.

### 9.1. Do not reuse IDs casually

Suppose `customerId=123` belonged to customer A, was deleted, and later reassigned to customer B. Old orders still referencing `123` would mistakenly link to B—a severe integrity failure.

For published public IDs, policy typically forbids **reuse** anywhere old references may persist. If storage must recycle numeric internal keys, keep public IDs separate or guarantee identity cannot collide.

### 9.2. Tombstones

A **tombstone** marks that an object was deleted or invalidated, retaining minimal ID and metadata so consumers recognize it.

Event example:

~~~json
{
  "eventId": "evt-cus-789",
  "eventType": "CustomerDeactivated",
  "schemaVersion": 1,
  "aggregateId": "cus_123",
  "aggregateVersion": 14,
  "occurredAt": "2026-11-12T10:00:00Z",
  "data": {
    "customerId": "cus_123",
    "reasonCode": "ACCOUNT_CLOSED"
  }
}
~~~

Consumers use the event to halt disallowed actions, flag stale references, or update projections.

Tombstones need not retain all personal data. Design minimal payloads, retention windows, and access controls to meet applicable requirements.

### 9.3. Deletion events can arrive out of order

A projection receives:
1. `CustomerUpdated(version=13)`.
2. `CustomerDeactivated(version=14)`.
3. Delayed `CustomerUpdated(version=12)`.

Applying updates blindly by arrival order would "resurrect" the deleted record. With snapshot events, consumers enforce version guards and tombstone rules; with deltas, enforce proper sequencing or replay.

### 9.4. Privacy and historical records

A system may need to retain order transaction evidence while honoring personal-data erasure requests under applicable obligations. In that case:
- Distinguish fields legally/operationally required on transaction records from fields slated for erasure.
- Avoid embedding unnecessary sensitive fields inside every event.
- Govern snapshots, caches, search indexes, analytics, and backups by policy.
- Design erasure/redaction events and reconciliation procedures.
- Never assume deleting from Customer DB automatically purges copies in other services.

This requires coordination across data architecture, security, privacy, and lifecycle governance.

---

## 10. When two profiles merge: canonical IDs and aliases

Suppose a customer has two profiles:
- `cus_A`: created on the website.
- `cus_B`: imported from a physical store.
After confirming both belong to the same person, Customer merges them into `cus_A`.

If Order, Support, and Loyalty all reference `cus_B`, updating every ID across every database immediately is an unwieldy distributed transaction.

A sound strategy:
1. Customer designates canonical ID = `cus_A`.
2. Maintain an alias/tombstone mapping `cus_B → cus_A` for a published window.
3. Publish `CustomerMerged` carrying `sourceId`, `targetId`, `version`, and semantics.
4. Consumers migrate references or retain historical pointers as appropriate.
5. Lookup APIs queried with the old ID respond per contract (alias/redirect/retired).
6. Track unmigrated consumers and schedule alias retirement.
7. Never reissue the retired ID to anyone else.

### 10.1. Avoid alias loops

If a system lets `cus_A → cus_B` and `cus_B → cus_A`, resolution loops endlessly. The owner must prevent cycles, bound alias chain depth, and enforce versions and transactions during merges.

### 10.2. History does not always require rewriting

Issued invoices capturing transaction-time facts may need to keep original snapshots. `CustomerMerged` does not automatically authorize rewriting historical documents. Consumers should determine:
- Live data should point to the canonical ID.
- Whether historical data preserves old identifiers or attaches lookup mappings.
- Applicable audit, legal, and privacy policies.

### 10.3. IDs may carry organizational scoping

One person may have distinct `customerId`s across separate tenants under governance boundaries. Cross-tenant merges may be invalid or forbidden. Never infer from matching emails alone that two identities may be merged. Merge authority belongs strictly to the governing owner under policy.

---

## 11. Cross-service references and eventual consistency

Some links converge gradually because systems are distributed.

Example:
1. Customer creates `cus_123` and commits.
2. `CustomerCreated` is written to outbox.
3. Broker delivers the event to Order's projection a few seconds later.
4. Meanwhile, the user calls `CreateOrder` with `customerId=cus_123`.

Order's projection lacking `cus_123` does not mean Customer never created the profile. Options include:
- Call the authoritative Customer API to verify.
- Accept `order=PENDING_CUSTOMER_VALIDATION` per policy.
- Pass a verifiable profile-creation receipt/token.
- Temporarily reject so callers safely retry, if permitted by contract.
- Provide read-your-writes / stronger consistency on critical paths where warranted.

### 11.1. Versions and the source of truth

If a consumer holds `CustomerSnapshot` at `version=7` and receives `CustomerUpdated(version=6)`, it must not regress state.

~~~sql
UPDATE customer_projection
SET display_name = :name,
    source_version = :version
WHERE customer_id = :customerId
  AND source_version < :version;
~~~

This fits full-snapshot events. When events carry deltas (adding points, deducting quantities), skipping a version drops intermediate mutations. Contracts must match event type to handling logic.

### 11.2. Transactional outbox and referential events

If Customer commits a record and publishes `CustomerCreated` in two separate operations, crashing between commit and publish leaves Order's projection blind without recovery.

Outbox inside Customer's local transaction:
- Write Customer record.
- Write `CustomerCreated` outbox event in the same transaction.
- Commit.
- Publisher relays from outbox.
- Consumers deduplicate using `eventId`/unique constraints.

Outbox does not make Order see Customer instantaneously, yet it prevents losing publication intent after commit.

### 11.3. Anti-entropy and reconciliation

When maintaining projections/references, run periodic checks:
- Reconcile versions/checkpoints.
- Detect missing events, DLQs, or consumer lag.
- Scan logical references requiring verification.
- Replay/backfill from authoritative sources.
- Record unresolved states and owning responders.
- Never delete historical data just because a single lookup transiently returned 404.

Reconciliation is a recovery layer; for hard invariants like preventing oversell, it never replaces atomic decisions at the owner service.

---

## 12. Security: an ID is not an access pass

IDs leak via URLs, events, emails, logs, or clients. Every endpoint using an ID to query or mutate resources must authorize within **caller and tenant context**.

### 12.1. IDOR and Broken Object Level Authorization

Example:

~~~http
GET /orders/ord_123
Authorization: Bearer <user-token>
~~~

If the service checks only token validity and returns any order matching `orderId`, users can read others' orders simply by knowing their IDs—an object-level authorization flaw.

Order Service must check:
- Who is the caller?
- Which tenant does the caller belong to?
- Does this order belong to that tenant or permitted scope?
- Is the caller allowed to view this data type and status?
- Are there special rules for support staff or delegated access?

**Never use unguessable IDs in place of these checks.**

### 12.2. Tenant-scoped lookups

Example query:

~~~sql
SELECT order_id, status, customer_id
FROM orders
WHERE order_id = :orderId
  AND tenant_id = :authenticatedTenantId;
~~~

Updates must likewise restrict scope by tenant and resource. Never blindly trust a `tenantId` inside the request body when caller identity was authenticated in a different context.

When Order references a Customer, verify `customerId` belongs to the permitted tenant under Customer's contract; otherwise unauthorized cross-tenant links can form.

### 12.3. Never infer privileges from ID strings

Wrong:

    if (customerId.startsWith("vip_")) grantDiscount();

A prefix never proves VIP status. Entitlements must be verified from the owning policy/capability with proper versions and effective dates.

Similarly, roles or tenants can change after an ID was saved. Enforce authorization at action time rather than trusting stale permissions read long ago.

### 12.4. Do not leak PII through IDs

Emails, phone numbers, national IDs, or birthdates may serve as natural keys while also being sensitive data. Putting them directly into object IDs across URLs, logs, and events widens exposure. Issue opaque IDs and keep business keys inside owners under tighter access policies.

### 12.5. Confused deputy in service-to-service calls

Order calls Customer on a user's behalf. Customer must not assume "Order is an internal service, so any `customerId` is allowed." Authenticate service identities and authorize per use case, passing end-user context or explicitly declared delegated authorization.

---

## 13. Which objects truly need to be referenced?

Not every table and entity deserves a global public ID.

Ask:
- Do external callers need a stable link to this object?
- Does the object have an independent business lifecycle?
- Must an API query it directly by ID?
- Does another object hold ownership over its data?
- If storage moves, must external references survive intact?

Examples:
- `Customer`, `Order`, `PaymentAttempt`, and `Reservation` typically carry integration identities.
- An order line item can have an internal ID or an Order-scoped identity; give it a global ID only if external use cases address lines independently.
- A pure join table rarely needs a public ID.
- A shipping address snapshot inside an order can be a value object rather than a reference to a mutable address profile.
- Temporary configs or cache entries rarely have durable business identities.

**Do not invent global IDs for every row just to "microservicize" everything.** Assign identities per bounded context and lifecycle.

### 13.1. Value objects vs. entities

A finalized shipping address can be a value object embedded in Order, defined by its fields and capture timestamp. A Customer is an entity maintaining stable identity even if renamed.

Confusing the two breeds unnecessary references: Order points to `Customer.currentAddressId`, causing old invoices to change whenever the customer moves. When history must stay fixed, snapshot the effective address onto the order.

### 13.2. Composite IDs

An enrollment can be identified by `(tenantId, studentId, courseId, cohortId)`. If the organization treats each enrollment as an entity with its own lifecycle, a stable `enrollmentId` simplifies references across cancellations/re-enrollments. Either way, enforce uniqueness by **business scope**, not merely by relying on random ID generation.

---

## 14. API contracts for cross-service references

Contracts must publish more than "`id` is a string." Specify:
- When the ID is issued and by which authority.
- Uniqueness scope.
- Format and format-change policy.
- Queryable object states and meanings of `404`/`403`/`410`.
- Behavior when an object is merged or deactivated.
- Alias retention lifetimes.
- Allowed operations while a reference is pending.
- Idempotency and request identity rules.
- Tenant authorization rules.
- Whether responses may serve stale or snapshot data, and how to tell.

### 14.1. Never assume 404 means "never existed"

An API may return `404` when:
- The object genuinely does not exist.
- The object was soft-deleted.
- The caller is unauthorized to know it exists.
- A read model has not converged yet.
- The URL uses the wrong namespace/version.
- A partitioned/routed instance lacks the record.

Contracts must explain how clients handle this and when authoritative status lookups apply. If security mandates returning `404` instead of `403` to prevent existence probing, never instruct consumers to conclude the source record was deleted.

### 14.2. 410 Gone and aliases

An API can return `410 Gone` for retired resources or return `canonicalId`/redirects on merges. Keep status-code meanings consistent with security and API policies; not every service needs `410`.

Illustrative response (when callers are permitted to view aliases):

~~~json
{
  "requestedCustomerId": "cus_old",
  "canonicalCustomerId": "cus_new",
  "resolution": "MERGED"
}
~~~

Consumers should update references per policy, guard against infinite redirect loops, and never assume objects across different tenants can merge.

### 14.3. Avoid chatty reference validation

If an order contains 100 line items, calling Catalog individually per line inflates latency and load. Where fitting, contracts should provide **batch validation/quote** endpoints taking ID lists with per-item results, versions, and partial-failure semantics.

Publish batch guarantees clearly: is the output an atomic point-in-time snapshot, or may individual items evaluate at slightly different instants? When an atomic cart-level quote is required, provide a dedicated `QuoteCart`/`ReserveItems` command instead of stitching 100 read calls.

---

## 15. Event contracts and identity

A well-designed integration event provides enough identifiers for consumers to interpret facts accurately:

~~~json
{
  "eventId": "evt-ord-001",
  "eventType": "OrderConfirmed",
  "schemaVersion": 1,
  "aggregateId": "ord_456",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-12T09:55:00Z",
  "correlationId": "checkout_456",
  "data": {
    "orderId": "ord_456",
    "customerId": "cus_123",
    "paymentAttemptId": "payatt_789"
  }
}
~~~

Meaningful IDs:
- `eventId`: detects duplicate deliveries.
- `aggregateId`/`version`: tracks Order state and valid per-aggregate ordering.
- `orderId`/`customerId`/`paymentAttemptId`: business references.
- `correlationId`: links workflow traces.
- `schemaVersion`: governs contract decoding, distinct from `aggregateVersion`.

### 15.1. Delivery rules

Under at-least-once delivery, consumers can receive events multiple times. Consumers must:
- Deduplicate by `eventId` within appropriate scope.
- Handle versions or ordering.
- Avoid creating duplicate shipping requests for one order when disallowed.
- Commit consumer state and processed markers in one local transaction where feasible.
- Maintain DLQs, replay, or source-of-truth reconciliation.

When two events share `aggregateId` with different versions, never use `eventId` to determine which is newer. Each ID has a distinct role.

### 15.2. Identity across hops/transformations

Messages transformed by adapters or integration layers may carry both `originalEventId` and `newEventId`. Contracts must specify which ID drives deduplication and whether transformation creates a new business event or simply repackages the source fact.

Never casually reuse `eventId` for a brand-new event expressing a different business fact.

### 15.3. Minimal event payloads

Not every event needs a full `Customer`. Embedding entire profiles spreads PII, couples many consumers to private schemas, and raises overhead. Include only fields approved for the use case; consumers needing more can call APIs or subscribe to tailored projections.

---

## 16. Idempotency and create-with-reference

A tricky scenario:

    Client POST CreateOrder(customerId=cus_123)
    Order creates ord_456 and commits
    Response is lost due to timeout
    Client retries POST CreateOrder(customerId=cus_123)

If Order allocates a new `orderId` on retry, two separate orders appear. Therefore `CreateOrder` must recognize identical **intent** using an idempotency key or appropriate business key.

### 16.1. Difference between `orderId` and idempotency key

- `orderId` identifies the created order entity.
- The idempotency key identifies the `CreateOrder` intent that may be retried across network faults.

Matching idempotency key + matching payload returns the saved `orderId` or state per contract. Same key with a different payload must be rejected or flagged as a conflict—never silently treated as the same intent.

A transaction can:
1. Insert an idempotency request record guarded by uniqueness.
2. Create the Order and allocate `orderId`.
3. Persist the outcome in the same transaction.
4. Commit.
5. Return the response.

Concurrent competing requests must be protected by unique constraints/locks; plain `SELECT` followed by `INSERT` is insufficient.

### 16.2. Caller-generated `orderId` also needs validation

If clients supply their own `orderId`, still enforce uniqueness constraints and verify tenant/ownership. Reusing an already-taken ID must never overwrite another record.

### 16.3. External provider references

Payment may track:
- Payment's own `paymentAttemptId`.
- `providerPaymentId` issued by the payment gateway.
- Related `orderId`.
- Command idempotency key.

Never expose `providerPaymentId` as Payment's primary public business ID if you want the freedom to switch providers without impacting consumers. Store the `providerPaymentId ↔ paymentAttemptId` mapping inside Payment; let other services depend on `paymentAttemptId` and business state contracts.

---

## 17. Transactions and correctness when creating references

Suppose Order creates an order pointing to a Customer and an `InventoryReservation`.

**There is no automatic ACID transaction spanning all services.** An Order transaction protects only Order data; it does not lock Customer state or reservations inside other services.

Options:
- Validate eligibility synchronously before creating the order when change risk is acceptable.
- Obtain time-bound tokens/quotes/reservations and verify them upon use.
- Create the order in `PENDING` and run a confirmation saga/workflow.
- Combine truly inseparable atomic invariants into one business boundary if genuinely warranted.
- Design compensations and reconciliation when one step succeeds and another fails.

### 17.1. An ordering saga

    Order: CREATE PENDING
       |
       +-- Inventory.Reserve(orderId)
       |      -> reservationId
       |
       +-- Payment.Charge(orderId)
       |      -> paymentAttemptId
       |
       +-- Order.CONFIRMED / REJECTED / PENDING_RECONCILIATION

Each service holds authority over its data:
- Inventory decides whether `reservationId` is valid.
- Payment decides whether `paymentAttemptId` collected funds.
- Order decides order status from those authoritative outcomes.

If Payment times out, Order cannot assume "no `paymentAttempt` exists." It must query by operation ID or idempotency key before issuing any new attempt.

### 17.2. Releasing is not arbitrarily deleting a reference

When an order cancels, Order sends `ReleaseReservation` with `reservationId`/idempotency key. Inventory checks state and releases at most once per policy; Order never edits stock tables directly or nulls out `reservationId` pretending stock returned.

### 17.3. Race when the source object is disabled

Suppose Customer is marked `SUSPENDED` moments after Order validated eligibility. Policies may specify:
- Orders accepted prior to suspension continue per policy.
- Orders must halt if suspension occurs before final confirmation.
- A `CustomerSuspended` event triggers cancellation/compensation.

Contracts must specify **decision timestamps and evidence sources**. Never merely state "Customer must be active" without saying active at what moment, for how long, and who handles mid-flight state shifts.

---

## 18. Java/Spring: typed IDs and boundary mapping

Treating every ID as raw `String` invites bugs:

    repository.findCustomerById(orderId);
    paymentService.refund(reservationId);

Both lines compile despite passing the wrong kind of identifier. Value objects or wrapper types improve type safety.

Java record example:

~~~java
public record CustomerId(String value) {
    public CustomerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("CustomerId required");
        }
    }
}

public record OrderId(String value) {
    public OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("OrderId required");
        }
    }
}
~~~

This illustrates typed IDs without full format and namespace validation. Exact validation rules belong to each ID's contract.

### 18.1. Domain models store only valid references

~~~java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final ShippingAddressSnapshot shippingAddress;
    private OrderStatus status;

    public Order(
            OrderId id,
            CustomerId customerId,
            ShippingAddressSnapshot address) {
        this.id = id;
        this.customerId = customerId;
        this.shippingAddress = address;
        this.status = OrderStatus.PENDING;
    }
}
~~~

Order does not import a `Customer` JPA entity from Customer's repository. If Order needs to verify eligibility, the application service calls an outbound port adapter per contract:

~~~java
public interface CustomerEligibilityPort {
    EligibilityResult checkCanPurchase(
        TenantId tenantId,
        CustomerId customerId,
        PurchaseContext context
    );
}
~~~

Thus the domain model stays decoupled from external persistence schemas.

### 18.2. Do not blindly use `@ManyToOne` across services

Within one service sharing a database, JPA `@ManyToOne` models local relations. Yet if Customer is an independent service, Order entities must not use `@ManyToOne` to `JOIN` Customer tables directly.

A simpler representation:

~~~java
@Entity
@Table(name = "orders")
public class OrderJpaEntity {
    @Id
    private String orderId;

    @Column(nullable = false)
    private String customerId;

    @Column(nullable = false)
    private String tenantId;
}
~~~

Application adapters convert `String`s into typed IDs entering the domain. Reading Customer details goes through explicit APIs/contracts instead of JPA lazy loading across another database.

### 18.3. REST controllers and access control

Pseudocode example:

~~~java
@GetMapping("/orders/{orderId}")
public OrderResponse getOrder(
        @PathVariable String orderId,
        Authentication authentication) {

    TenantId tenant = tenantFromAuthenticatedContext(authentication);
    OrderId id = new OrderId(orderId);

    Order order = orderApplication.getAuthorizedOrder(tenant, id, authentication);
    return OrderResponse.from(order);
}
~~~

Method names are illustrative rather than complete Spring APIs. The core point is checking tenant/resource authorization on authoritative paths rather than merely parsing a valid ID.

### 18.4. Tenant-scoped data access

~~~sql
SELECT *
FROM orders
WHERE tenant_id = :authenticatedTenantId
  AND order_id = :orderId;
~~~

Even with unguessable random IDs, authorization checks remain mandatory. `UPDATE` statements must similarly scope writes by tenant and valid state.

---

## 19. Event versions and deletion states in Java consumers

A projection consumer may receive `CustomerUpdated` or `CustomerDeactivated`. Separate:
- `eventId` to catch duplicate deliveries.
- `aggregateId` to target the right record.
- `aggregateVersion` to prevent older events from overwriting newer state.
- `eventType`/`schemaVersion` to decode behavior.

Transaction pseudocode:

~~~java
@Transactional
public void consume(CustomerEvent event) {
    if (processedEventRepository.exists(event.eventId())) {
        return;
    }

    CustomerProjection current =
        projectionRepository.find(event.customerId());

    if (current == null || event.aggregateVersion() > current.version()) {
        projectionRepository.apply(event);
    }

    processedEventRepository.insert(event.eventId());
}
~~~

This illustrates **full-state events** paired with proper database uniqueness checks. Checking `exists` then `insert` without a unique constraint allows two concurrent consumers to apply effects twice. With delta events, a higher version does not automatically justify skipping missing versions.

When tombstones exist and older events arrive later, keep version/tombstone guards so removed objects never resurrect.

---

## 20. Changing IDs and contract versioning

ID formats belong to the contract. Suppose public API v1 used numeric IDs and v2 moves to opaque strings. Directly changing:

~~~json
{"orderId": 123456789}
~~~

to:

~~~json
{"orderId": "ord_01J9..."}
~~~

breaks consumers due to differing types, parsers, DB column mappings, sorting, and uniqueness assumptions.

Migration plan:
1. **Expand:** Provider exposes new IDs alongside legacy IDs or supports resolving both with clear semantics.
2. **Migrate:** Consumers update storage/reads to new IDs and test mixed old/new data.
3. **Reconcile:** Verify `oldId ↔ newId` mappings, aliases, duplicates, and historical records.
4. **Contract:** Drop the legacy path after the support window closes and consumer migration is verified.
5. **Prevent reuse:** Never reissue legacy IDs while historical references survive.

Never parse new IDs by string-slicing unless the provider explicitly committed to internal format rules. Provide a `ResolveIdentifier` API if long-term mapping is needed.

### 20.1. User-facing display numbers

An order may carry:
- Opaque `orderId`: stable integration identifier.
- `orderNumber`: short, human-readable reference for call centers.

Differences:
- `orderNumber` may encode year, store, or tenant prefixes.
- Display numbers might be reformatted or reissued without changing `orderId`.
- `orderNumber` might be unique only per tenant/year rather than globally.

Document scopes and purposes clearly. Never use `orderNumber` for cross-service referencing if policy allows changes or reuse.

### 20.2. Merging legacy systems

When importing two systems that both contain `customerId=42`, introduce namespaces:

    (sourceSystem=A, legacyId=42) -> cus_A
    (sourceSystem=B, legacyId=42) -> cus_B

Never merge rows purely by raw `42`. An owner-governed external identifier mapping table with strict uniqueness holds links:

    external_system
    external_id
    canonical_customer_id
    valid_from
    valid_to

Protect mappings with permissions, audits, and change policies; never let arbitrary services rewrite canonical IDs.

---

## 21. Observability and reference reconciliation

An architecture heavy on logical references must monitor not only HTTP latency, but **data link quality**.

Suggested metrics:

| Metric / event | Meaning |
|---|---|
| Unknown reference count | IDs failing resolution against authoritative sources |
| Reference validation failures | Invalid format/scope/state rejections |
| Pending reference age | How long references remain awaiting verification |
| Orphan references by reason | Distinguishes deleted, missing, unauthorized, stale projection |
| Alias resolution count | Lookups redirecting legacy IDs to canonical IDs |
| ID conflict/collision errors | Duplicate IDs or invalid scopes |
| Cross-tenant reference rejections | Detected cross-tenant link attempts |
| Projection lag and source version gaps | Event delay or missing versions |
| Event duplicate/out-of-order counts | Message stream health |
| Reconciliation backlog | Records awaiting verification |
| Event/tombstone processing failures | Risk of resurrecting deleted objects |
| API lookup p95/p99 and timeouts | Latency impact of reference validation |
| Idempotency hits/conflicts | Retries vs. mismatched key payloads |
| Privacy deletion propagation lag | Delay propagating erasures/redactions to copies |

### 21.1. Never log PII just for search convenience

A log entry such as:

    Failed to resolve customer email abc@example.com

leaks sensitive info into logging pipelines. Log opaque IDs, `correlationId`, and reason codes under proper log access controls. When sensitive fields are genuinely needed for investigations, follow authorized access procedures.

### 21.2. Runbook for unresolvable references

1. Identify the owner of the object ID and its tenant scope.
2. Check whether the ID matches expected namespace and format.
3. Query the source of truth via authorized API/admin paths.
4. Distinguish not found, deleted, merged, unauthorized, and temporarily unavailable.
5. Check versions, event lag, DLQs, or outbox backlogs.
6. If aliased, resolve canonical ID per policy.
7. Replay/backfill projections if events went missing.
8. If caused by bad client input, return contracted error responses and audit.
9. Never directly `UPDATE` another owner's database as a "quick fix" for missing references.

---

## 22. Common design mistakes

**Mistake 1 — Treating internal DB primary keys as unconditionally stable public contracts.** Migrating databases or merging systems breaks consumer references. Use independent public IDs when lifecycles demand it.

**Mistake 2 — Using emails or phone numbers as immutable identities.** Users change contacts, breaking links or leaking PII. Use opaque IDs paired with separate business keys.

**Mistake 3 — Adding cross-service foreign keys in the database.** Creates cross-service access coupling and schema/transaction lock-in. Use logical references and authoritative contracts.

**Mistake 4 — Omitting tenant scope.** Two tenants collide on local IDs or requests reference another tenant's customers. Validate tenant alongside ID in all queries and commands.

**Mistake 5 — Mistaking UUIDs for security.** Unguessable IDs never replace object-level authorization, scoping, and rate limiting.

**Mistake 6 — Treating cached `GET` snapshots as live decision proof.** Caches and projections lag; verify at the owner on invariant-bearing steps or use time-bound quotes/reservations.

**Mistake 7 — Deleting sources without consumer lifecycle plans.** Leaves orphan references, stale projections, and lingering PII in copies. Design lifecycle contracts and deletion propagation.

**Mistake 8 — Reusing old IDs.** Past orders become linked to new people. Never reissue public IDs while historical references exist.

**Mistake 9 — Merging by rewriting all IDs without mapping.** Loses history and breaks consumers. Use canonical IDs, aliases, migrations, and audits.

**Mistake 10 — Letting consumers parse IDs for region or business state.** Breaks opacity; changing generators or shards breaks downstream logic.

**Mistake 11 — Joining tables across team schemas.** Prevents providers from changing storage independently. Use APIs, read models, or analytical warehouses.

**Mistake 12 — Using `traceId` or `eventId` as fresh idempotency keys on retries.** Produces duplicate side effects. Match each ID strictly to its purpose.

**Mistake 13 — Ignoring event ordering.** An older `CustomerUpdated` arriving after `CustomerDeactivated` resurrects records. Enforce versions and tombstone semantics.

**Mistake 14 — Letting every service "own" Customer.** Eliminates any single truth for current state. Separate historical snapshots from live profiles and clarify write authority.

**Mistake 15 — Issuing global IDs for every minor row.** Inflates complexity, contracts, and operational overhead without value. Issue public IDs only for independent lifecycles.

**Mistake 16 — Treating 404 as proof an object never existed.** Could reflect lack of permission, soft delete, projection lag, or storage faults. Follow contract definitions.

**Mistake 17 — Validating references via hundreds of sequential API calls.** Creates chatty networks and high latency. Use batching, quotes/reservations, or read models appropriate to correctness.

**Mistake 18 — Publishing schemas with IDs but no lifecycle rules.** Leaves teams guessing what happens on merge, deletion, or deactivation.

---

## 23. Process for designing a new reference

### Step 1 — Define object and ownership

Write one clear sentence: "Customer Service is the source of truth for live customer profiles; Order Service owns orders and stores `customerId` as a link."

### Step 2 — Define the identity contract

Specify ID type, uniqueness scope, issuing authority, whether clients may pre-generate it, migration stability, and non-reuse policy.

### Step 3 — Define consumer-side data

Does the consumer keep ID only, historical snapshot, projection, or a combination? Which fields stay live vs. frozen at transaction time?

### Step 4 — Define reference usage conditions

Is mere existence enough, or must the target be active, eligible, paid, undeleted, or hold a valid lease? Who performs the final check and when?

### Step 5 — Design source-change handling

What happens on disable/delete/merge? Are there events, tombstones, aliases, or status lookups? What are convergence deadlines and reconciliation rules?

### Step 6 — Design authorization

Rely on tenant/user/service identity rather than unguessable IDs. Block cross-tenant references and unauthorized object access.

### Step 7 — Design retries and idempotency

When creating objects or invoking commands with references times out, can callers look up outcomes? Are keys stable and unique-constrained?

### Step 8 — Choose consistency guarantees

Hard invariants require owner decisions or reservations/quotes. Display screens may read lagging projections when UX/contracts allow.

### Step 9 — Define events and versioning

Specify `eventId`, `aggregateId`, versions, schema version, delivery semantics, replay, ordering, and deduplication. Omit unnecessary PII.

### Step 10 — Test and operate

Test orphan IDs, deletions, merges, cross-tenant attempts, historical replays, provider timeouts, concurrent retries, migrations, and reconciliation. Monitor key metrics.

---

## 24. Practice exercise: event ticketing system

A platform has four capabilities:
- **Account:** Owns user profiles and account status.
- **EventCatalog:** Owns events, showtimes, and current descriptions.
- **Reservation:** Owns seat holds and sellable seat inventory.
- **Ticketing:** Owns issued tickets and ticket validity status.

Scenario facts:
- Users can change their email addresses.
- One person may hold accounts from two legacy systems needing a future merge.
- Showtimes have auto-incrementing internal IDs per tenant.
- Some tickets are issued before Account projection updates reach Ticketing.
- `UserDeactivated` events can arrive out of order before older `UserUpdated` events.
- Accounts can be deleted under privacy requests, while ticket history follows retention rules.
- Clients may retry `CreateReservation` on timeouts.
- The EventCatalog team plans to migrate databases and change numeric primary key generation.

### Requirements

1. Identify service owners for Account, Event, Reservation, and Ticket. Distinguish live profiles from ticket-issuance snapshots.
2. Propose public IDs, uniqueness scopes, prefixes/formats if needed, and non-reuse policies.
3. Explain why email should not be the stable `userId`, and why EventCatalog's internal DB ID should not be used directly if storage must change independently.
4. Design a `CreateReservation` command with `eventId`, `userId`, `seatId`, `tenantId`, and idempotency key; note that `eventId` here could mean showtime ID, so name it clearly (e.g., `eventOccurrenceId`) to avoid confusion with message `eventId`.
5. Write `ReservationCreated`/`ReservationConfirmed` events carrying `messageEventId`, `aggregateId`/version, timestamp, and proper references.
6. Explain how Reservation verifies seat eligibility **at issuance time** rather than trusting EventCatalog projections alone.
7. If an Account merges from `user_old` to `user_new`, how should Ticketing preserve history and when should canonical IDs update?
8. If an Account is deleted, how should personal data inside Ticketing and projections be handled per policy?
9. When `UserUpdated` version 8 arrives after `UserDeactivated` version 10, what must the consumer do?
10. Design authorization checks stopping one tenant from creating reservations for a `userId` belonging to another tenant.
11. Describe how to avoid creating two reservations when a client retries `CreateReservation` after a timeout.
12. Write two integration tests for ID migration and two for merge/delete.
13. Propose metrics for orphan references, alias resolution, replay lag, and idempotency conflicts.

### Reference guidance

Account owns current profiles; Reservation owns seat holds; Ticketing owns issued tickets. Ticketing can store snapshots of display names or required ticket details at issuance per policy, without mutating Account's source email.

Stable public IDs must not rely on storage primary keys EventCatalog wants to change. Account merges need owner-governed alias/canonical mappings; historical references must not be blindly rewritten. When an Account is deleted, handle PII in projections and snapshots per applicable obligations rather than blindly hard-deleting historically significant tickets.

When two create commands share an idempotency key, ensure one intent creates at most one reservation. Reservation verifies seat availability atomically; EventCatalog only provides show descriptions. Lagging read models must not approve ticket issuance.

---

## 25. ADR template for cross-service identity and references

~~~text
ADR: Identity and Cross-service References for <entity>

Business context:
Bounded context / service owner:
Object and lifecycle:
Public ID:
  Format/type and namespace:
  Uniqueness scope:
  Issuer:
  Can clients pre-generate it:
  Stable across DB migrations:
  Ever reused:
Internal PK and mapping (if any):
Mutable business keys:
Tenant scope and authorization:
Consumer references:
  Which consumers store the ID:
  ID only, snapshot, or projection:
  Query/command/event contracts:
  Consistency and acceptable staleness:
Validation:
  Format, existence, eligibility:
  Business decision point:
  Quote/reservation/version/expiry:
Lifecycle:
  Deactivate, delete, archive, merge:
  Aliases and canonical ID:
  Tombstone/event/replay:
  Orphan reference handling:
Security and privacy:
  PII exposure, audit, and retention:
  Cross-tenant checks:
Resilience:
  Timeout, retry, idempotency:
  Event ordering, duplicates, and DLQ:
  Reconciliation/backfill:
Compatibility:
  Changing ID format/storage/provider:
  Expand-migrate-contract and deprecation:
Tests:
  Collisions, races, tenants, deletes, merges, staleness:
Metrics, alerts, and runbook:
Owner and remaining risks:
~~~

## 26. Key principles to remember

1. **Identity is a lifecycle-bearing contract**, not merely a database primary key.
2. **Cross-service logical references** link objects through IDs and semantics without requiring cross-DB physical foreign keys.
3. **Owner services issue and interpret IDs authoritatively**; consumers never use IDs to mutate source data directly.
4. **Uniqueness scope, tenant, and object type must be explicit**; identical raw IDs can belong to different namespaces.
5. **Opaque, stable IDs lower coupling**, yet never replace authentication, authorization, and object-level checks.
6. **Business keys like email/SKU change**; prefer surrogate/public IDs for durable references.
7. **References can go stale, be deleted, or merge**; define tombstones, aliases, canonical IDs, and reconciliation.
8. **Historical snapshots differ from live state**; both copies can be simultaneously accurate for their respective timestamps and meanings.
9. **Giving up cross-service FKs is a deliberate trade-off**: protect real invariants where decision authority lives.
10. **Idempotency, event versions, and source authority** prevent references from duplicating, regressing, or resurrecting during retries/replays.
11. **Migrating databases should not force consumers to change public IDs** unless part of an explicit contract transition.
12. **Reference design must cover security and privacy**: keep PII out of IDs/events, prevent cross-tenant access, and propagate deletions per policy.
