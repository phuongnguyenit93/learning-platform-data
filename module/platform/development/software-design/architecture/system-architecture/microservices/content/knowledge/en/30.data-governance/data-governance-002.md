# Sensitive Data Classification and Copy Limitation

> **Domain:** Software Design / Software Architecture / System Architecture / Microservices  
> **Knowledge Area:** Data Governance  
> **Objective:** Design how to identify data sensitivity levels, enforce usage and copying rules, control data sprawl into secondary systems, test environments, caches, logs, and backups; and demonstrate that every copy has an owner, purpose, access scope, and appropriate lifecycle.

## 1. Why Can One Record Become Dozens of Copies?

A customer record may be created in Customer Service, synced to Order Service, sent through a message broker, exported into a Data Warehouse, cached in Redis, indexed in a search engine, logged in an error trace, forwarded to customer support tooling, and exported as a CSV file. The original database may be well protected, yet **data exposure risk depends on every copy**, including copies that the source-owning team never explicitly created.

Order example:

~~~text
Customer Database  ← customer data source
      |
      +-- Customer API → Order Service → Order DB
      |                                 |
      |                                 +-- OrderCreated event
      |                                           |
      |                              +------------+------------+
      |                              |            |            |
      |                              v            v            v
      |                         Search Index   Analytics     Notification
      |
      +-- Customer profile cache
      +-- Data export / reports
      +-- Operations and support tooling
      +-- Backups / snapshots
      +-- Logs, traces, error reports
~~~

If the `OrderCreated` event includes phone numbers, home addresses, national IDs, and unnecessary notes, every consumer and event-logging system can receive those fields. Even with tight Customer DB permissions, the event inadvertently turns sensitive fields into **distributed data that is hard to recall**.

Therefore, sensitive data governance must answer:

1. **What is this data, which sensitivity tier does it belong to, and why?**
2. **Who is authorized to see or process it, and for what purpose?**
3. **Where is the source data, where are the copies, and is copying actually necessary?**
4. **Do copies have commensurate protection, lifecycle, retention limits, and deletion mechanisms?**
5. **How are newly emerging, uncontrolled copies detected?**
6. **During an incident, purpose change, or erasure request, who can trace and remediate every location holding the data?**

**Core principle:** do not protect only the source database; **reduce the number of places storing sensitive data and protect every instance of copying, transfer, or transformation**.

## 2. Distinguishing Classification, Labeling, Access Control, and Data Minimization

- **Data classification:** determines sensitivity levels, protection obligations, and consequences if data is leaked, corrupted, or unavailable.
- **Labeling:** records the classification as metadata, tags, or policies readable by humans and tools.
- **Access control:** specifies which principals may read, write, export, share, or delete data at a given time and context.
- **Purpose limitation:** processes data strictly for defined and authorized purposes; technical access does not automatically grant permission for arbitrary uses.
- **Data minimization:** collects, transmits, and stores only the fields genuinely required for the purpose.
- **Copy limitation:** curtails data replication and sets boundaries on storage locations and copy lifetimes.
- **Retention:** defines how long data is kept and when it must be deleted or transitioned per policy.
- **Data lineage:** tracks where data originated, which transformations it underwent, and which systems currently hold it.
- **De-identification:** removes or transforms identifiers to reduce linkability to an individual; effectiveness depends on method, context, and auxiliary data.
- **Anonymization:** renders data no longer identifiable to the data subject under the applicable standard and threat model; simply removing names does not automatically make data anonymous.

Having a "Confidential" label in a schema while allowing every service to read it provides no real protection. Conversely, access control may be technically correct while excessive copying makes revocation and deletion unmanageable.

### 2.1. Sensitivity is not solely about privacy

Data can be sensitive for many reasons:

| Risk Category | Examples | Consequences |
|---|---|---|
| Privacy | Contact info, location, customer profiles | Privacy invasion, abuse |
| Authentication and access | API keys, access tokens, private keys, reset codes | Account takeover, unauthorized API calls |
| Financial and transactional | Payment details, credit limits, invoice data | Fraud, financial loss |
| Health and special categories | Medical records, sensitive personal data | Severe harm if exposed |
| Trade secrets | Undisclosed contract pricing, proprietary algorithms | Competitive harm |
| Infrastructure security | Internal network maps, admin endpoints, key configs | Increased attack surface |
| Integrity | Payment status, balances, asset ownership | Wrong decisions, monetary loss |
| Availability | Sole decryption key, recovery backups | Unrecoverable data loss |

Systems should evaluate **confidentiality, integrity, and availability** of data, not merely "PII or not." For instance, an aggregated pricing table with no personal names can still be a trade secret, while an inaccurate inventory count can cause overselling.

## 3. Designing a Pragmatic Classification System

There is no single mandatory label set for every organization. You can start with four illustrative tiers and tailor them to internal policies, industry regulations, and risks:

| Tier | Meaning | Illustrative Examples | Control Direction |
|---|---|---|---|
| PUBLIC | Approved for intentional public release | Approved marketing content | Integrity control, publishing source |
| INTERNAL | Internal work use, not public by default | Operational procedures, low-sensitivity internal stats | Staff accounts and role-based access |
| CONFIDENTIAL | Exposure or misuse causes significant harm | Customer emails, shipping addresses, contract data | Need-to-know, encryption, export restrictions, retention |
| RESTRICTED | Very high risk or special protection obligations | Private keys, secrets, sensitive payment data, special-category data | Isolated storage, strict controls, audit, no arbitrary copying |

These labels are **design patterns**, not substitutes for actual laws, contracts, or organizational policies. An organization might use "Highly Confidential," "Regulated," "Sensitive Personal Data," or independent attributes. Avoid assuming all fields share the same protection level simply because they sit in the same table.

### 3.1. Attribute- and context-level labeling

Example `customer` table:

| Field | Suggested Classification | Is a Copy Needed? |
|---|---|---|
| random `customer_id` | INTERNAL/CONFIDENTIAL depending on linkability | Only where used as a reference key |
| `display_name` | CONFIDENTIAL in private profile contexts | May be displayed for authorized use cases |
| `email` | CONFIDENTIAL | Notification needs it; analytics typically does not |
| `phone` | CONFIDENTIAL | Logistics may need it for a bounded period |
| `delivery_address` | CONFIDENTIAL or RESTRICTED per policy | Fulfillment needs it; public search does not |
| `password_hash` | RESTRICTED | Never emit in events or pass to other services |
| `reset_token` | RESTRICTED | Store in auth system as an appropriate verifier |
| `consent/preferences` | CONFIDENTIAL with integrity requirements | Enforces authorized processing purposes |
| `risk_score` | CONFIDENTIAL/RESTRICTED depending on risk | Only services with a clear use case |

Even a pseudorandom identifier can become personal data if easily linked to a subject via a mapping table. Never treat hashed emails or pseudonyms as "absolutely anonymous."

### 3.2. Labels need not be a single scalar value

A richer model can hold multiple dimensions:

~~~yaml
dataAsset: customer.deliveryAddress
classification: CONFIDENTIAL
personalData: true
purposeTags:
  - FULFILL_ORDER
allowedConsumers:
  - fulfillment-service
retentionPolicyRef: customer-address-retention-v2
residencyPolicyRef: customer-region-policy
ownerTeam: customer-platform
sourceSystem: customer-service
exportRestricted: true
copyRequiresApproval: true
~~~

This is illustrative metadata, not a mandatory schema standard. Fields like `retentionPolicyRef` and `residencyPolicyRef` must not have arbitrary day counts or regions invented if the organization has not approved those policies.

Some organizations must distinguish **confidentiality tier**, **personal data category**, **legal basis**, **geography**, **purpose**, **steward**, and **retention** as independent labels. Collapsing every meaning into a single enum can make policies ambiguous.

## 4. Classification Rules Must Tie Into the Data Lifecycle

A governance cycle:

~~~text
Discover data / define asset
          |
          v
Classify fields, records and datasets
          |
          v
Define allowed purposes and consumers
          |
          v
Approve storage, access and copy paths
          |
          v
Collect / ingest only required fields
          |
          v
Process, transmit and observe safely
          |
          v
Track derived copies and destinations
          |
          v
Retention, correction, revocation, deletion
          |
          v
Audit and periodically reassess classification
~~~

Classifying once at schema design time is insufficient. A column originally meant for "delivery notes" might later be used to store free-text national ID numbers entered by users. Whenever source data, pipelines, or processing purposes change, classification and distribution paths must be re-evaluated.

### 4.1. Who is responsible?

Distinguish the roles:

- **Data owner:** decides purpose, sensitivity level, recipients, and usage constraints.
- **System owner:** responsible for operating components that store/transmit data.
- **Security/privacy/compliance:** defines control requirements, advises, and evaluates risk cases per policy.
- **Data steward/governance:** manages catalog, metadata quality, lineage, and procedural compliance.
- **Application team:** implements projections, minimization, access, logging, deletion, and testing.
- **Operator/support:** accesses within granted scope, with explicit purpose, time bounds, and proper auditing.

Do not assume the engineer who first created a table inherently holds authority to approve all future copies. Every sensitive asset needs a reachable owner and an ownership transfer mechanism when systems change.

## 5. Copy Limitation: Why "One Full Copy per Service" Is Dangerous

In microservices, teams often want each service to manage its own data to reduce coupling. However, giving a service its own database **does not mean copying the entire customer profile** into that database.

Every copy creates protection costs across multiple dimensions:

1. Additional access points, credentials, operators, and service accounts.
2. Additional data-at-rest requiring encryption and key management.
3. Additional logs, backups, snapshots, replicas, indexes, and secondary caches spawned from the copy.
4. Higher risk of stale, out-of-order, or policy-divergent data when the source updates.
5. Additional endpoints to handle when users edit, revoke consent, or request deletion.
6. Potential processing in unauthorized regions/organizational units.
7. Risk from data exports, ad hoc queries, and unsynchronized permissions.

Separate two questions:

- **Does the service need to know this data to complete the business operation?**
- **Does the service need to persist a durable copy of that data itself?**

A service might need a phone number transiently to send a notification without writing the phone number into the Order table. Analytics might need order counts by region without needing each customer's street address.

### 5.1. Purpose-driven data minimization

Options:

| Need | Preferred Approach When Appropriate |
|---|---|
| Identify which customer placed an order | Store customer ID / opaque reference |
| Display customer name in an authorized dashboard | API with authorization or field-limited view |
| Send notifications | Service owning contact details receives command and handles delivery |
| Fulfillment needs delivery address | Provide minimal copy with bounded TTL/retention and access controls |
| Aggregate revenue by region | Use aggregated data or sufficiently broad geographic buckets |
| Count logins | Events with pseudonymous/aggregated IDs, never credentials |
| Debug an error | Correlation ID, error code, and safe metadata |
| Use production data in testing | Generate synthetic data or policy-transformed datasets |

No single answer fits every need. Data replication may be necessary for availability or business consistency; when copying, justify **why it is required, what is copied, who has access, how long it survives, and how it is deleted/reconciled**.

### 5.2. "Copy budget" as a governance tool

The **copy budget** concept is an internal design practice: each sensitive asset has an approved list of storage destinations and propagation limits. It is not necessarily an absolute count—since backups/replicas may be needed for recovery—but prevents unowned, ad hoc copies.

Example:

~~~text
Asset: customer.delivery_address
Owner: Customer Platform
Approved durable stores:
  - Customer primary database
  - Encrypted recovery backups under retention policy
  - Fulfillment store (required fields only; bounded retention)
Approved transient uses:
  - Fulfillment API request over authenticated TLS
  - Shipment label generation in a controlled worker
Not approved by default:
  - Analytics raw lake
  - Application logs / traces
  - Developer laptops
  - Search index available to other tenants
  - General-purpose customer event
~~~

Permitted locations must come from approved policies. This example shows **the shape of the decision**, not a confirmation of an organization's actual policy.

### 5.3. Copy lifecycles must be stateful

When creating an authorized copy, know:
- When and for what purpose was the copy created?
- Which key or identifier locates it for deletion?
- Can it drift out of sync from the source?
- What TTL or retention policy governs the copy?
- Is creating secondary copies allowed?
- Who is permitted to export or share it?
- Which systems must be notified when the source changes or is deleted?
- If a deletion-event consumer fails, who detects and recovers it?

A data lineage table stating only "Customer → Analytics" is insufficient if analytics also produces temporary datasets, ML feature stores, notebook outputs, and CSVs. Trace lineage to places carrying real risk, within technical capabilities and data sensitivity.

## 6. Choosing Between Reference, API, Projection, and Event

### 6.1. Storing only a reference

Instead of replicating email across 7 services, Order Service stores `customerId` and calls a controlled API when it genuinely needs the email. Pros: single authoritative management point, simpler updates/revocation; cons: increased runtime coupling and latency/availability risk.

Short-lived caching under an authorization/freshness contract may be permitted, but a cache is also a **data copy** needing labeling, TTL, and deletion.

### 6.2. Minimal projection

A service needing fast queries can store a projection containing only required fields:

~~~text
Customer Service
  customer_id
  display_name
  email
  phone
  address
  preferences
  status

Order read projection
  customer_id
  display_name (if permitted)
  account_status_for_checkout
~~~

Projections must not automatically carry every field "just in case for the future." Every added field brings update/deletion duties, authorization checks, and testing overhead.

### 6.3. Event schemas with data minimization

**Bad example** if consumers only need order status yet the event ships full customer data:

~~~json
{
  "eventType": "OrderCreated",
  "orderId": "ord-123",
  "customer": {
    "name": "Nguyen Van A",
    "email": "person@example.invalid",
    "phone": "+00...",
    "deliveryAddress": "full address",
    "accountRecoveryData": "sensitive material"
  }
}
~~~

More minimal pattern:

~~~json
{
  "eventId": "evt-456",
  "eventType": "OrderCreated",
  "orderId": "ord-123",
  "customerRef": "customer-opaque-ref",
  "orderVersion": 1,
  "occurredAt": "2026-11-12T03:00:00Z"
}
~~~

However, minimal events alone do not solve all needs: Fulfillment genuinely needs the address, so it may require a separate purpose-scoped payload, or a dedicated service can dispatch delivery commands with minimal data. Do not force every consumer to hammer the Customer API if that creates a new bottleneck; balance autonomy against copy reduction based on risk, SLOs, and design.

### 6.4. Event retention and brokers are copies too

Kafka topics, retry topics, DLQs, and compacted topics are data stores. A sensitive message can reside in:
- Producer log / transactional outbox.
- Broker partitions and broker replicas.
- Consumer retry storage.
- Dead-letter queues.
- Schema debugging/error logs.
- Sink connectors and downstream warehouses.
- Backups/snapshots of brokers or consumer state.

When deciding to transmit a field in an event, account for all of these locations. Set appropriate topic and DLQ retention, enforce ACLs, transport/at-rest encryption, payload filtering, and access control on debug consoles/tools.

**A DLQ is not a safe trash bin.** Messages in a DLQ may be retained longer than the main stream and are often opened by operators during investigation, making sensitive field minimization and redrive controls even more vital.

## 7. Protection Rules by Classification

A sample baseline control matrix:

| Control | PUBLIC | INTERNAL | CONFIDENTIAL | RESTRICTED |
|---|---|---|---|---|
| Read access | Per publishing policy | Authorized staff/services | Need-to-know, scoped | Minimal, extra approval/conditions |
| Encryption in transit | HTTPS/TLS per service standard | Required internally per policy | TLS and recipient verification | TLS/mTLS or approved mechanism |
| Encryption at rest | Per infrastructure | Recommended / infra baseline | Mandatory per policy | Strong encryption and strict key management |
| Payload logging | Content-limited | Safe data only | Redaction / no raw values | Never log values; audit metadata only |
| Export | Via publishing process | Authorized business privilege | Controlled and audited | Heavily restricted, approval if required |
| Non-production | Appropriate public data | Per policy | Controlled synthetic/masked | Avoid real copies; governed exceptions |
| Retention | Per purpose | Per policy | Bounded, verifiable deletion | Minimum necessary and tightly controlled |
| Copying to new service | Per data contract | Owner review as needed | Owner/purpose approval | Special controls or prohibited |

This is a reference matrix. Align with laws, contracts, internal policies, and specific datasets before applying. Raising a classification tier does not mean "turning on TLS is enough"—access, purpose, minimization, audit, and deletion remain essential.

### 7.1. Apply default-deny to sensitive flows

Instead of letting every consumer subscribe to a full-profile topic and promise not to use extra fields, enforce ACLs per producer/consumer, restrict event schemas, and use purpose-scoped APIs. Permission to read a topic whose payload contains all fields means the recipient **has the capability to know all those fields**.

A service needing a display name should not be able to see reset tokens or street addresses. Splitting events by domain/use case reduces the pressure for "giant events" and overly broad permissions.

## 8. Field- and Record-Level Data Protection

### 8.1. RBAC and ABAC

**RBAC:** permissions based on roles such as `support-agent`, `fulfillment-worker`, `billing-service`. Easy to manage functionally, but can become overly broad if a role spans many record types.

**ABAC:** permissions based on attributes like tenant, owner, purpose, region, data tier, time, and request state. For example, a support agent may view contact fields only while working on an assigned ticket.

An access decision can evaluate:

~~~text
allow =
  caller authenticated
  AND caller role/scope permits this action
  AND requested record belongs to authorized tenant
  AND requested fields allowed for purpose
  AND policy permits requested environment/region
  AND additional approval/step-up satisfied if required
~~~

Do not treat "has role SUPPORT" as permission to read the entire customer table if the purpose is only verifying a single order.

### 8.2. Column-level, row-level, and application authorization

- Field/column filtering: APIs return only permitted columns.
- Row-level/tenant predicates: queries must constrain resources to verified tenant/owner.
- API authorization: verify caller, action, and object; not just JWT signature.
- Database grants / row-level security: add defense-in-depth where engine and policy support it.
- Service-to-service identity: each workload gets its own identity; avoid one shared superuser across services.

When returning JSON, never serialize whole ORM entities and hope the client hides extra fields. Use explicit response DTOs/projections and test that forbidden fields never appear.

### 8.3. Minimal DTO example in Java

~~~java
public record CustomerInternal(
        String customerId,
        String displayName,
        String email,
        String phone,
        String deliveryAddress,
        String passwordHash
) {}

public record OrderCustomerSummary(
        String customerRef,
        String displayName
) {}

public final class CustomerProjectionMapper {
    public OrderCustomerSummary toOrderSummary(
            CustomerInternal source
    ) {
        return new OrderCustomerSummary(
                source.customerId(),
                source.displayName()
        );
    }
}
~~~

This is an illustrative mapping pattern. Having a DTO does not replace authorization, does not prove all fields are approved for copying, and does not guarantee the source record is the right model. When the purpose only needs `customerRef`, omit `displayName` as well.

## 9. Secrets and Credentials: A Specially Controlled Data Class

Passwords, private keys, API keys, access tokens, and refresh tokens are not merely "personal info"; anyone possessing them can hijack access.

Policies typically require:

- Never put credentials into business events, analytics, error payloads, logs, or traces.
- Never commit secrets into repositories, container images, frontend bundles, or example files.
- Keep secret material in a secret manager / KMS / HSM or equivalent governed store.
- Pass references/identities instead of raw secrets whenever architecture allows.
- Scope access by workload and environment; rotate and revoke with audit trails.
- Never use real passwords or production tokens in tests.
- Never store plaintext passwords; use appropriate password hashing for login credentials.
- Avoid storing raw access/refresh tokens unnecessarily; apply verifiers/hashes or secure storage per token type and purpose.

If a service needs to call an API on behalf of a user, design proper delegation/token exchange or workload identity instead of distributing user refresh tokens across microservices.

### 9.1. Do not confuse encryption with copy limitation

Encryption at rest lowers the risk of low-level device/storage theft, yet a service authorized to decrypt and export can still leak data. **Encryption does not reduce the number of copies or authorized principals**, so minimization and authorization remain necessary.

## 10. Logs, Traces, Metrics, and Error Reports Are Common Leak Vectors

A request can be recorded via:
- HTTP access logs containing query strings.
- Application logs printing "request body" and exception stacks.
- HTTP client debug logs.
- Distributed trace attributes/baggage.
- APM, analytics, crash reporting.
- Reverse proxies, WAFs, or service meshes.
- Support tickets attaching payloads for investigation.

### 10.1. Design safe logging from the start

What to avoid:

~~~text
ERROR Payment request failed:
  customerEmail=person@example.invalid
  cardNumber=<sensitive>
  authorization=Bearer <token>
  deliveryAddress=<full address>
~~~

Sufficient log for investigation:

~~~json
{
  "event": "payment_request_failed",
  "service": "checkout",
  "requestId": "req-123",
  "orderId": "ord-456",
  "dependency": "payment",
  "failureClass": "TIMEOUT",
  "retryable": true,
  "elapsedMs": 850
}
~~~

Even `orderId` may be considered a sensitive identifier depending on lookup/linkability; restrict log access, retention, and correlation access. In some systems, use transformed internal IDs or separate privileged lookups.

**Avoid placing sensitive data in URL query strings**, because proxies, browser histories, referrers, and logs routinely capture URLs. Use headers/bodies per protocol while still redacting at the observability layer.

### 10.2. Redaction and allowlists outperform pure blocklists

Blocklisting field names like `password`, `token`, `ssn` can miss new names like `authProof` or `externalCredential`. A stronger strategy:
- Structured logging using an explicit **field allowlist**.
- Automatic classification/masking for known fields.
- DLP scanning on log/telemetry pipelines per policy.
- Never logging raw request/response bodies in production for sensitive endpoints.
- Secret/personal data leak detection in tests and observability.
- Restricted access to debug tools.

DLP is a detection layer, not a substitute for data-minimized design. Regexes do not catch all identifiers, and encrypted/encoded data can bypass filters.

### 10.3. Metrics must not carry high-cardinality labels

Never place `email`, `customerId`, full URLs, tokens, phone numbers, or addresses into metric labels. Beyond privacy risks, time-series cardinality will explode. Use bounded-cardinality labels such as `environment`, `service`, `data_classification`, `access_result`, or `error_class`.

## 11. Caches, Search Indexes, and Temporary Copies

**A cache is also a data copy.** An entry with a one-hour TTL can still be replicated via cache replication, cache backups, dumps, snapshots, debug requests, or memory crash dumps.

### 11.1. Cache keys and payloads

- Avoid raw secrets or readable PII in cache keys whenever possible.
- Cache keys must include tenant, locale, authorization scope, or version when those determine the data.
- Cache filtered response DTOs, never whole internal entities.
- Set TTL/hard retention based on classification and business freshness.
- Govern cache operators, replication, snapshots, and telemetry.
- Implement invalidation for updates/deletes rather than relying solely on TTL if policy demands prompt revocation.

For example, a cache key `customer:42` is inappropriate if the same entry holds private profile, email, address, permissions, and personal status. Consider splitting views by need.

### 11.2. Search indexes

Search indexes often replicate tokenized data and make content easier to discover than the source DB. When an index holds emails, addresses, or free-text notes, verify:
- Who has permission to query the index and fields?
- Is the index partitioned by tenant?
- Which fields need to be searchable, and which do not?
- Does the index store raw `_source`, snippets, and sensitive metadata?
- When deleted from the DB, within what SLA is the index updated?
- How are index snapshots and replicas governed?

Full-text search over sensitive data can create discovery capabilities beyond the original purpose. Do not index every field automatically "to make searching easier later."

### 11.3. Scratch files and temporary storage

Temporary CSVs, export files, notebook outputs, and temporary object stores can outlive requests if cleanup fails. Use storage with TTL/lifecycle policies, least privilege, and restricted export paths. Deleting temp files in application code is insufficient if backups, snapshots, or replicas exist.

## 12. Never Put Raw Production Data Into Test Environments

Real data helps reproduce bugs, yet creates fresh copies in environments that typically have broader permissions, abundant debug tools, and developer laptops.

### 12.1. Preference order for test data

1. **Synthetic data:** generated according to schema/business constraints with no real individuals.
2. **Curated fixtures:** selected and approved test scenarios.
3. **Transformed dataset:** data transformed per policy while preserving properties needed for testing.
4. **Controlled exception:** only with clear justification, approval, and strict environment/account/TTL controls.

Do not confuse simple masking with anonymization. Preserving exact birthdates, detailed postal codes, and transaction histories can re-identify individuals even after replacing names.

### 12.2. Risks in test transformations

- Deterministic pseudonymization helps preserve joins, yet carries mapping tables and re-linking risks.
- Unsalted/unkeyed email hashes can be brute-forced against common email lists.
- Scrambling names while keeping real addresses, locations, or phone numbers leaks real data.
- Preserving rare outliers enables easy identification.
- Breaking foreign keys invalidates tests and pushes developers back toward real data.
- Exported transformed data lacks a retention/deletion plan.

Good transformations require a threat model, test objective, re-identification analysis, and correctness verification. When suitability cannot be assured, prefer synthetic data.

### 12.3. Controlling developer access

Only individuals with genuine need should access sensitive data. High-risk exports should require logging/approval and restrict record/field counts, expiration, and storage location. Never send database dumps over email/chat or copy them onto unmanaged personal machines.

## 13. Analytics, BI, and Machine Learning

An analytics pipeline can replicate data across multiple layers:

~~~text
OLTP DB
   |
   v
CDC / ETL
   |
   v
Raw landing zone
   |
   v
Curated tables
   |
   +-- BI reports
   +-- Feature store
   +-- ML training data
   +-- Notebook exports
   +-- External sharing
~~~

Every layer requires classification, access control, retention, and deletion. Never treat a data lake as a "safe internal bucket" for dumping all raw data.

### 13.1. Reducing identifiability for analytical needs

For example, an "orders by region" report may need only:
- Region aggregated to an appropriate level.
- Date or week key.
- Transaction count.
- Total revenue/value per policy.

Keeping names, emails, phone numbers, and street addresses is unnecessary. Aggregation lowers risk, yet **very small groups or outliers can still enable re-identification**; evaluate group thresholds and external data linkage risks.

### 13.2. ML data is not automatically exempt

Training datasets, feature stores, embedding/vector databases, evaluation artifacts, prompt/response logs, and model outputs can contain or leak sensitive data. Apply the same contracts for purpose, provenance, consent/authorization where applicable, retention, access, deletion, and third-party transfers.

Never assume "embeddings contain no PII because they aren't directly readable." Leakage risk depends on the model, data, and retrieval methods; assess it in a threat model.

### 13.3. Aggregated data still carries sensitivity

An unreleased revenue report may contain no PII yet still be a trade secret. Classify transformed datasets based on actual content and risk; never downgrade them to PUBLIC merely because names were removed.

## 14. Backups, Replication, and Disaster Recovery

Backups exist to protect recoverability, so not every copy is wrong. However, sensitive backups still require governance:

- Inventory of backup types, frequencies, locations, and encryption keys.
- Read/restore permissions and audits for humans and automation.
- Exact retention and automated expiration mechanisms.
- Immutable backup policies against ransomware.
- Data residency, contractual terms, and operator access rights.
- Testing restores without spawning stray unmanaged copies.
- Plans for handling previously deleted/revoked data when restoring older snapshots.

### 14.1. Backups as a special deletion case

If a record is deleted from the primary DB today yet remains in last week's backup, you cannot claim "all copies vanished immediately" unless a mechanism genuinely achieves that.

A design may specify:
- Active data is deleted/disabled within a defined SLA.
- Backups are retained for an approved recovery window and not used for routine operations.
- Backup access is restricted, encrypted, and audited.
- Upon restore, a step **replays deletion tombstones / suppression lists** before data is served again.
- Expired backups are purged per storage capabilities and retention policy.
- Other legal/contractual obligations are handled by explicit policy rather than guesswork.

### 14.2. Immutable backups and legal holds

Immutable backups or legal holds may prevent immediate deletion. This makes it even more important to honestly describe deletion capabilities at each storage tier, rather than promising "delete from everywhere instantly" when the system cannot fulfill it.

When a legal hold applies, record the proper legal basis/authorizing party and restrict access; never use legal holds as an excuse to retain data indefinitely outside policy.

## 15. Tracing Lineage and Copy Inventories

A useful **data inventory** is more than a table list. It describes which data traverses which paths, who receives it, and under what contract.

### 15.1. Minimum metadata schema

| Attribute | Meaning |
|---|---|
| `asset_id` | Data asset identifier |
| `owner_team` | Owning team and accountable person |
| `source_of_truth` | Source system |
| `classification` | Sensitivity tier and data category |
| `data_subject_reference` | How to trace back to the data subject if applicable |
| `business_purpose` | Permitted purposes |
| `allowed_consumers` | Approved recipients/services |
| `allowed_regions` | Geographic constraints if any |
| `storage_locations` | DB, cache, index, bucket, queue, backup |
| `retention_policy` | Duration/lifecycle and exception handling |
| `export_policy` | Export, sharing, and download restrictions |
| `deletion_contract` | How deletion is requested and verified |
| `data_lineage` | Upstream, transformations, downstream |
| `schema_version` | Data contract version |
| `review_date` | Next review date and owner contact |

Lineage example:

~~~text
customer.contact_email [CONFIDENTIAL]
  ├─ Customer DB: source
  ├─ Notification Service: transient send use
  ├─ Email delivery provider: contracted recipient
  ├─ Support Tool: restricted view
  └─ Backups: encrypted, bounded retention
Not allowed by default:
  ├─ Generic OrderCreated event
  ├─ Open search index
  ├─ Analytics raw export
  └─ Application/HTTP debug logs
~~~

Lineage arrows must be verified against actual deployments. A dataset can acquire new sinks whenever an engineer sets up a new CDC connector, dashboard, or SaaS integration.

### 15.2. Detecting unexpected copies

- Schema registry and event-contract reviews.
- Data catalog/lineage from ETL, CDC, orchestration.
- Cloud inventory: databases, buckets, storage snapshots, indexes, caches.
- Authorized DLP scanning and secret scanning over content.
- Audit logs for exports, shares, queries, and restores.
- CI checks when adding payload fields to events/DTOs.
- Inspecting observability and error-tracking outputs.
- Periodic reviews of third-party integrations.
- Inventorying temporary export files, data science workspaces, and retention jobs.

Do not assume scanning tools will catch every copy. The essential practice is **requiring every new distribution path to register with governance before going live**, rather than relying on post-incident scans.

## 16. Enforcing Copy Limits with Data Contracts and Policy-as-Code

A data-sharing contract should clearly describe:

~~~yaml
contractId: order-customer-summary-v2
source: customer-service
consumer: order-service
purpose: DISPLAY_ORDER_OWNER
classification: CONFIDENTIAL
fields:
  - customerRef
  - displayName
storage:
  durableCopyAllowed: true
  destination: order-read-model
  retentionPolicyRef: order-retention-policy
transport:
  authenticatedTlsRequired: true
  consumerIdentityRequired: true
audit:
  enabled: true
  includeRawPayload: false
changeReview:
  ownerApprovalRequired: true
~~~

This is an illustrative declarative contract, which has no effect unless the system has corresponding validators/enforcement. It clarifies in review that Order Service receives only `customerRef` and `displayName`, not email/phone just because they "happened to be in the event."

### 16.1. Enforcement at boundaries

- **Source API:** response field allowlists and consumer/purpose policies.
- **Schema registry / producer:** reject events containing fields outside the consumer/topic contract.
- **Gateway:** authenticate callers and restrict routes/scopes without sending sensitive data to logs.
- **Message broker:** topic ACLs, retention, encryption, and consumer identity.
- **ETL/CDC:** column allowlists and destination classifications.
- **Data warehouse:** schemas/tags, role grants, row/column policies.
- **Export endpoints:** approvals, record caps, signed downloads, and audits.
- **CI/CD:** checks on schema, config, permission, and storage destination changes.
- **Storage:** IAM, encryption keys, retention/lifecycle.

Policy-as-code can verify rules like "RESTRICTED fields must not be published to multi-team topics" or "only approved sinks receive `customer.email`." However, if serialization libraries emit objects different from declared schemas, paper policies fail; test actual payloads and control emitters.

### 16.2. Pseudocode for copy authorization decisions

~~~text
function mayCopy(asset, source, destination, caller, purpose):
    require caller is authenticated and authorized
    require asset.classification is known
    require purpose is approved for asset
    require destination is an approved consumer and storage location
    require destination.region meets residency policy
    require requested fields are a subset of permitted fields
    require encryption, audit and retention controls are configured
    require deletion/reconciliation contract is registered
    return ALLOW; otherwise DENY with audit metadata
~~~

This is decision logic, not a complete program. Prevent "read access to an asset" from automatically implying permission to "export the entire asset" or "copy it into a new system."

## 17. Designing Deletion and Correction Across Microservices

A correction/deletion right or retention policy can require mutations across many stores.

~~~text
Deletion / correction request
        |
        v
Identity and policy validation
        |
        v
Data governance workflow
        |
        +--> Source DB action
        +--> Projection update/delete
        +--> Search index remove/update
        +--> Cache invalidate
        +--> Analytics/warehouse action
        +--> External processor request
        +--> Backup retention / restore suppression policy
        |
        v
Track acknowledgments, failures and verification
~~~

A `DELETE` on the primary table **does not delete read models, caches, DLQs, data exports, or backups**.

### 17.1. Using identity and version for tracing

A deletion event can carry a reference/opaque ID and record version instead of full PII:

~~~json
{
  "eventId": "evt-delete-123",
  "eventType": "CustomerDataDeletionRequired",
  "customerRef": "opaque-customer-ref",
  "recordVersion": 38,
  "policyActionId": "action-456",
  "issuedAt": "2026-11-12T03:00:00Z"
}
~~~

Consumers use the reference to locate and erase data they are permitted to manage. Duplicate events must be idempotent; late updates must be blocked by version/policy from recreating deleted data.

### 17.2. Tombstones and suppression

A deleted record can return via:
- CDC replay from old logs.
- Projection rebuilds from historical events.
- Restoring old backups.
- Retry queues delivering an older profile event.
- Long-offline consumers resuming operations.

**Tombstones/deletion markers** or suppression state alert pipelines not to resurrect deleted records. Markers themselves need metadata/retention and can constitute personal data; do not retain an identifier table unconditionally forever.

### 17.3. Measurable deletion latency

Define targets for:
- Source deletion/correction latency.
- Cache invalidation delay.
- Projection/index deletion propagation lag.
- Downstream acknowledgment age.
- Pending deletion requests count.
- Copies with missing owners or unconfirmed status.
- Policies for backups/immutable storage.

Never claim "deleted system-wide" solely because an event was published. Gather evidence from each recipient and record exception states.

### 17.4. When data cannot or may not yet be deleted

Some data may carry retention obligations under law, contracts, investigations, or financial integrity. Handle via defined policies: restrict access, segregate purposes, place holds, keep minimal metadata, or erase unnecessary copies. Never assume either "every deletion request means delete immediately" or "financial data is kept forever."

## 18. Third-Party Sharing and Geographic Limits

When data leaves infrastructure directly operated by the organization, verify:

1. Does the recipient genuinely need this data?
2. What is the field scope and processing purpose?
3. Are agreements and legal bases established per relevant policy/regulation?
4. In which regions/countries does the recipient store data, and who are their subprocessors?
5. Can access be audited, restricted, and revoked/deleted?
6. How are retention, backups, breach notification, and incident response governed?
7. Are encryption, authentication, networking, and access logging adequate?
8. Does data leak into third-party API responses or their support logs?
9. When vendors change infrastructure or contracts, does a re-review trigger?

Do not assume a "certified" SaaS is authorized to receive all data. Certifications help, yet never substitute for proper purpose, data minimization, contracts, and verifying real controls.

### 18.1. Data residency is more than the primary DB region

If the primary DB sits in one region while backups, analytics exports, logs, or error reports live in another, data flows can still cross undesired residency boundaries. Inventory **every durable store and every processor**, not just primary DB connections.

## 19. Sample Approval Workflow for a New Copy

Suppose the Analytics team wants customer email to measure campaign effectiveness.

### Step 1: Describe the decision needed

Analytics wants repeat purchase rates by cohort. Question: is raw email actually needed? Can a pseudonymized `customerRef`, cohort tag, or aggregate suffice?

### Step 2: Identify data asset and classification

Email is sensitive; it links to individuals and carries export risk. Check owner, permitted purposes, applicable policies, and source data.

### Step 3: Propose the lowest-copy alternative

Prefer an event/dataset containing only:
- Analytics-scoped pseudonymous customer reference.
- Cohort and purchase count.
- Timestamps at minimum required granularity.

If email is still needed for a specific purpose, justify it explicitly with dedicated controls; never drop email into the raw lake by default.

### Step 4: Vet the destination

Inspect access permissions, encryption, exports, retention, region, backups, notebooks, dashboards, and third parties. Who can view raw rows? Who can download CSVs?

### Step 5: Update contracts and lineage

Document schema, allowed fields, source, sink, purpose, owner, duration, deletion workflow, and reviews. Add policy-as-code or CI checks where feasible.

### Step 6: Implement with verification

Use allowlist transforms and schema validation—never `SELECT *` and drop fields in the UI. Verify actual events/payloads, logs, permissions, and storage destinations. Never create ad hoc temporary dumps outside governance just to debug.

### Step 7: Monitor and reassess

Track record counts, storage locations, export rights, retention jobs, deletion acknowledgments, schema drift, DLP findings, and purpose changes.

## 20. SQL Example: Minimal Projection Instead of Full Replication

Suppose the source has a `customers` table:

~~~sql
CREATE TABLE customers (
    customer_id UUID PRIMARY KEY,
    display_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT,
    delivery_address TEXT,
    account_status TEXT NOT NULL,
    password_hash TEXT NOT NULL
);
~~~

Order Service needs only customer ID and account status to enforce a business rule. Rather than replicating every column, an approved projection can contain:

~~~sql
CREATE TABLE order_customer_reference (
    customer_id UUID PRIMARY KEY,
    account_status TEXT NOT NULL,
    source_version BIGINT NOT NULL
);
~~~

The consumer applies permitted events:

~~~sql
UPDATE order_customer_reference
SET account_status = :newStatus,
    source_version = :eventVersion
WHERE customer_id = :customerId
  AND source_version < :eventVersion;
~~~

This illustrates version-guarded update logic, omitting inserts/transactions/duplicate handling or deletion. In production, use DB-appropriate upserts, handle out-of-order and duplicate messages, enforce access control, and verify `account_status` is genuinely approved for replication. Never copy `password_hash` or `email` just because the source has those columns.

### 20.1. Avoid `SELECT *` by default

If an API needs only three fields for the UI, select those three fields explicitly. `SELECT *` couples contracts to schemas and can accidentally pull newly added sensitive columns into serialization/logging paths. Use explicit DTOs/mappings with tests ensuring prohibited fields do not leak.

### 20.2. Transaction boundaries and copying

When a source writes a transaction and emits update events, a transactional outbox avoids cases where the DB commits while event publishing fails unrecoverably. However, the outbox is also a copy of the event payload; keep payloads minimal with proper retention. Never assume exactly-once delivery; downstream projections must be idempotent.

## 21. User Downloads and Report Exports

Exporting **creates a portable copy**, requiring tighter controls than screen viewing, especially for personal or restricted data.

An export endpoint should determine:
- **Which fields** on **which records** is the caller permitted to export?
- Purpose and maximum record cap.
- Format (CSV/JSON/Parquet) and preventing leaks via filenames/URLs.
- Does the job require approval or re-authentication?
- Do download links expire, require authentication, and restrict reuse?
- Does temporary object storage enforce TTL/lifecycle and encryption?
- Can exports be routed to email, chat, CDNs, or public buckets?
- What metadata audits the action without storing raw files in logs?
- Upon expiration or deletion requests, can exported files be located and deleted?

For CSVs, address formula injection risks when user-entered data is opened in spreadsheet apps; apply output encoding/escaping suitable for the format and target software. This is a distinct safety concern beyond storage security.

## 22. Common Governance Mistakes

| Mistake | Harm | Mitigation |
|---|---|---|
| Copying full objects into every event | Every consumer gets extra unneeded PII | Minimal event DTOs, schema contracts |
| Using production data in staging | Expanded attack surface lacking equal controls | Synthetic/transformed data |
| Enabling full-request debug logging | Credentials and personal data enter logs | Allowlist logging, redaction |
| Using `SELECT *` in ETL | New sensitive columns flow silently into data lake | Column allowlists, schema reviews |
| Unbounded profile caching in Redis | Data persists/replicates longer than expected | TTL, ACLs, invalidation, no raw secrets |
| Using global customer events | Consumers without use cases still see details | Purpose-scoped topics/contracts |
| Deleting source without handling projections | Data continues appearing on read APIs | Deletion workflow and acks |
| Ignoring DLQs and snapshots | Sensitive data lingers and resists deletion | Inventory, retention, access controls |
| Treating hashes as anonymous | Re-linkable or guessable identities | Threat modeling, pseudonymization controls |
| Treating encryption as minimization | Key-holding services still read/export data | Purpose, access, and copy limits |
| Treating backups as non-copies | Restores resurrect deleted data | Restore suppression, retention |
| Treating BI dashboards as always public | Exposes business secrets or small cohorts | Reclassify after aggregation |
| Leaving datasets ownerless | Nobody handles retention/deletion | Data catalog ownership |
| Not tracking temporary exports | CSVs linger in object storage | TTL, audit, cleanup |
| One shared service account | Cannot isolate permissions by consumer | Workload identity, least privilege |
| Putting `customerId`/email in metric labels | Data leaks and cardinality explosion | Bounded labels, protected logs |

## 23. Incident: PII Discovered in Logs or Events

Suppose Order Service application logs are found to contain emails, addresses, and access tokens because an exception logger printed the entire HTTP request.

An incident runbook can include:

1. **Scope assessment:** services, environments, timeframe, record count, data types, log sinks, retention, and who has view permissions.
2. **Stop further spread:** disable raw payload logging, deploy allowlists/redaction, block risky exports or access per procedure.
3. **Assess credential compromise:** if access tokens/API keys leaked, revoke/rotate within scope and monitor for unauthorized access.
4. **Check downstream copies:** log aggregation, APM, backups, support tickets, dashboards, error reports, exports.
5. **Assess incident obligations:** security/privacy/compliance teams determine handling, notifications, and evidence preservation per applicable regulations.
6. **Remediate exposed data:** restrict access, delete/purge within technical capability and policy, accounting for immutable retention / legal holds.
7. **Verify the fix:** reproduce the error with synthetic data and ensure sensitive payloads no longer appear in telemetry.
8. **Prevent recurrence:** logging contract tests, schema reviews, DLP monitoring, training, and change controls.

Never copy leaked data into investigation tickets. Incident reports should use counts, data categories, reference IDs, and safe metadata rather than duplicating sensitive content into yet another system.

## 24. Measuring Copy-Limitation Effectiveness

A set of governance signals can include:

| Signal | Meaning |
|---|---|
| `sensitive_assets_with_owner_ratio` | Share of sensitive assets with a clear owner |
| `approved_copy_destinations` | Number of approved storage locations per asset |
| `unapproved_destination_findings` | Copies found outside the approved list |
| `raw_sensitive_fields_in_events` | Sensitive columns present in event schemas |
| `data_export_count_by_class` | Export trends by classification tier |
| `access_denied_by_policy` | Access attempts rejected by policy |
| `retention_overdue_assets` | Datasets/copies past retention |
| `deletion_requests_pending` | Incomplete deletion requests |
| `deletion_propagation_age` | Update/deletion propagation lag downstream |
| `backup_restore_policy_exceptions` | Exceptions during restore/resurrection of deleted records |
| `telemetry_sensitive_data_findings` | Logs/traces containing sensitive data |
| `nonprod_production_data_findings` | Production data appearing in unauthorized environments |
| `schema_contract_violation_count` | Payload fields outside contracts |
| `third_party_dataset_review_overdue` | Integrations overdue for review |

Never attach subject IDs, emails, phones, or tokens to metric labels. Detailed investigation records must be access-controlled, retention-bounded, and audited.

### 24.1. Completion means more than "wrote a policy"

Effective copy limitation is demonstrated when:
- Consumers physically receive only permitted fields.
- No hidden copies exist in logs/caches/test/analytics.
- Retention jobs and deletion workflows run reliably in practice.
- Low-privilege users cannot query other tenants' resources.
- Incidents can rapidly pinpoint data scope and owners.
- New data-sharing paths undergo review before activation.
- Systems can prove copies were deleted/revoked or cite documented exceptions when not yet possible.

## 25. Design Exercise: Sharing Customer Data in an E-Commerce System

A system comprises:
- Customer Service: `customerId`, `email`, `phone`, `deliveryAddress`, `passwordHash`, `marketingPreference`.
- Order Service: creates orders and displays history.
- Fulfillment Service: prints shipping labels.
- Notification Service: sends emails/SMS.
- Analytics Service: aggregates order counts by region.
- Support Portal: views orders with authorization.
- Data Warehouse: ingests events from Kafka.
- Redis, Elasticsearch, log aggregation, backups.

Currently, `CustomerUpdated` emits the entire Customer object and every service subscribes. In staging, developers use a production DB dump. Some logs print full requests on errors. When users change emails, notifications still go to old emails from a read model.

### 25.1. Questions

1. Which fields should be classified CONFIDENTIAL/RESTRICTED? Do any require special policies?
2. Which services need to **store** `email`, `phone`, `deliveryAddress`, and which need only references or commands?
3. Why must `passwordHash` never be in `CustomerUpdated`?
4. How do you replace the "full profile" event with minimal contracts without creating excessive coupling?
5. When `CustomerUpdated` arrives late or duplicated, how do you prevent read models from rolling back versions?
6. In staging, what datasets should be used to reproduce bugs?
7. How do you handle stale data in Redis, search indexes, analytics, and backups after user edits/deletions?
8. How do you know which topics, DLQs, sinks, and exports copies have reached?
9. How should logs already containing raw profiles be handled during incident response?
10. What evidence proves the system limits copies better after refactoring?

### 25.2. Solution guidance

- Assign owners, classifications, purposes, and retention to fields.
- Notification can receive send commands via a contact-managing service rather than every service storing emails locally.
- Fulfillment may need the delivery address during order processing, never `passwordHash` or `marketingPreference`.
- Analytics can use a governed `customerRef` or regional aggregates, without email or phone.
- Order projections retain only `customerRef` and approved display fields; use versions to block stale events.
- Split event contracts by use case, using allowlists instead of serializing full entities.
- Test/staging environments use approved synthetic/transformed data.
- Deletion/correction uses workflows with acks, retries, idempotency, tombstones/versions, and backup/restore runbooks.
- DLP/secret scanning and structured logging block sensitive payloads from entering logs.
- Measure approved fields and destinations, schema violations, overdue retention, deletion lag, and incident findings.

## 26. Production Implementation Checklist

1. **Inventory:** catalog data and storage locations, including sources, replicas, caches, indexes, queues, DLQs, warehouses, logs, backups, exports.
2. **Classification:** label fields/datasets accurately with owners and rationale.
3. **Purpose:** establish approved purposes per consumer; reject "just in case" rationales.
4. **Minimization:** trim fields at collection, processing, API responses, and event payloads.
5. **Copy contract:** record recipient, purpose, fields, durable vs. transient, retention, region, permissions, deletion.
6. **Default deny:** require approval before enabling new sharing flows, exports, or sensitive copies.
7. **Isolation:** segregate permissions by workload, tenant, region, and data category.
8. **Encryption:** protect in transit and at rest, govern keys, and never rely on encryption alone.
9. **Secret handling:** never send credentials via events/logs/warehouses; use secret managers/workload identities.
10. **DTO/schema:** field allowlists; never serialize raw entities or run uncontrolled `SELECT *`.
11. **Observability:** log allowlists, redaction, no PII in metric labels.
12. **Non-production:** prefer synthetic data; process exceptions formally.
13. **Analytics/ML:** reduce identifiers, catalog all derived datasets and export paths.
14. **Retention:** define TTL/lifecycles, owners, enforcement jobs, and monitoring.
15. **Deletion/correction:** use idempotent events, tombstones/versions, reconciliation, and acknowledgments.
16. **Backups:** document retention, access control, and restore suppression for deleted data.
17. **Third parties:** evaluate purpose, data residency, contracts, subprocessors, and revocation mechanisms.
18. **CI/CD:** review event schemas, API DTOs, data sinks, IAM, logs, and policy-as-code.
19. **Detection:** DLP/data inventory/export audits detect unauthorized copies.
20. **Incident response:** maintain runbooks for data or secret exposure.
21. **Business correctness:** classification protects integrity too, not just confidentiality.
22. **Periodic review:** reassess when sources, schemas, purposes, consumers, or laws/policies change.

## 27. Core Takeaways

- **Sensitive data must be classified by risk and purpose**, not merely by table name or whether it contains personal names.
- **Every new copy introduces a new attack surface and governance obligation.** Restrict storage locations, emitted fields, recipients, export rights, and retention lifetimes.
- **Microservices do not need full object copies to be autonomous.** Use references, APIs, minimal projections, or use-case-specific event DTOs.
- **Logs, caches, search indexes, retry queues, DLQs, analytics, test environments, and backups can all hold sensitive data.** Govern them as real copies.
- **Encryption and access control are necessary but insufficient.** Data minimization, purpose limitation, retention, lineage, deletion, and auditing control the full lifecycle.
- **Pseudonymous data is not automatically anonymous.** Assess re-linkability and contextual risk.
- **Deleting at the source does not erase across the system.** Design propagation, tombstones, reconciliation, acknowledgments, and restore policies.
- **Claim good governance only with operational evidence:** approved copies, enforced policies, verifiable data lineage, and rapid incident containment/remediation.
