# Choosing Storage Types Based on Requirements and Operational Cost

## 1. Why is storage selection an architectural decision?

In a microservices architecture, each service owns a portion of the data and its associated business rules. Data in an Order Service, Catalog Service, Inventory Service, or Payment Service differs not only in shape; each also carries different requirements for transactions, querying, scaling, availability, security, retention, and disaster recovery.

A poor storage decision incurs two kinds of costs:

1. **Technical and business costs:** difficulty ensuring correctness, slow queries, data drift, risky migrations, failure to meet recovery or compliance requirements.
2. **Full-lifecycle operational costs:** infrastructure, replicas, backups, networking, licensing, monitoring, upgrades, on-call staffing, testing, and development time.

For instance, a small team adopts a complex distributed database solely because it can handle millions of requests per second, while their new product has only a few hundred users and order transactions require consistency constraints. The team ends up spending heavy time operating clusters, managing consistency, and re-implementing capabilities already built into a relational database.

Conversely, a high-throughput system writing every telemetry event into a heavily indexed OLTP table with infinite retention can hit write bottlenecks and cost spikes. In that case, time-series or analytical storage with proper retention and ingestion design is far more effective.

**Central principle:** start from data, access patterns, business invariants, and operational capability. Only then choose storage engines, managed services, and scaling strategies. There is no single best database for every workload.

This lesson covers:

- How to establish data ownership at microservice boundaries.
- How to read workload characteristics and choose relational, document, key-value, wide-column, graph, search, time-series, object storage, or analytical storage.
- How to evaluate consistency, transactions, availability, backups, security, and scaling.
- How to calculate Total Cost of Ownership and practical operational costs.
- How to make decisions using matrices, experiments, case studies, and ADRs.
- How to change storage types while protecting data contracts and avoiding dual-write pitfalls.

## 2. Data ownership must be established before technology

**Data ownership** means a service or bounded context holds authority over the domain model, invariants, lifecycle, and how data within its scope changes.

E-commerce example:

| Service | Owned data | Typical invariants |
| --- | --- | --- |
| Identity | Users, credentials, or identity references | Valid access rights and identities |
| Catalog | Product details, descriptions, categories | Valid SKUs and publication rules |
| Inventory | Available stock, reservations, movements | No holds exceeding policy limits |
| Order | Orders, statuses, change history | Valid state transitions, accurate order totals |
| Payment | Payment intents, transaction statuses, reconciliation | No duplicate money-collection side effects |
| Notification | Templates, delivery attempts, send status | Retries cause no unintended effects per contract |
| Analytics | Read models, reports, aggregated metrics | Defined update lag and clear data lineage |

**Database per service** is a **logical ownership** principle—it does not require a dedicated physical server or cloud account per service from day one. A small organization can run one PostgreSQL cluster with separate databases/schemas, access credentials, and migrations per service as long as direct cross-service data access is prevented.

What must be avoided is service A and service B mutating the same table, independently enforcing business rules, or using cross-database joins to bypass API contracts. When ownership boundaries blur, changing one service's database forces changes across many others.

### 2.1. Can one service use multiple storage types?

Yes. A single service may own:

- **Primary transactional store** for business state.
- **Cache** for frequently read, reconstructible data.
- **Search index** for full-text or faceted search.
- **Object storage** for images and large binary files.
- **Event log or outbox** for integration.
- **Read model** for specialized queries.

However, you must designate **the authoritative source of truth**. A search index or cache is typically a derived representation, not the sole record of paid amounts. If data temporarily diverges across stores, you need clear update rules, acceptable lag bounds, and rebuild mechanisms.

### 2.2. Shared infrastructure vs. shared ownership

Two services sharing a database server do not violate data ownership if permissions and schemas are isolated. Conversely, giving each service its own database while still running direct SQL across services via admin credentials breaks ownership.

A healthy boundary requires:

1. One team or service owns authority to modify schemas and business logic.
2. Only the owner writes authoritative data.
3. Other services use contracted APIs, commands, or events.
4. Migrations have clear ownership and deployment pipelines.
5. Technical access controls enforce ownership rather than relying solely on convention.

## 3. Start from requirements, not database brand names

Before listing technologies, describe the data and how it is used.

### 3.1. Mandatory questions

| Aspect | Question |
| --- | --- |
| Business invariants | Which conditions must never be violated? |
| Consistency | After a write, must users or other services see new data immediately or can it lag? |
| Transactions | Must multiple records update atomically? |
| Access patterns | Mostly ID lookups, joins, ranges, aggregations, full-text, or graph traversals? |
| Read/write ratio | What is the read/write mix and hourly/daily variability? |
| Data shape | Tabular structure, rapidly evolving JSON, time series, binary, or vectors? |
| Size/growth | Current total volume, growth rate, and expected retention? |
| Latency | Target p95/p99 under defined load conditions? |
| Availability | Acceptable downtime, RPO, and RTO? |
| Durability | Is losing a record ever acceptable? |
| Security | Sensitive data, encryption, access control, auditing, data residency? |
| Team skills | Can the team operate, back up, tune, and recover the system? |
| Budget | Cloud/license pricing, egress, staffing, and total cost over time? |
| Migration | Is there a plan for schema/technology changes and rebuilding read models? |

Never merely write "needs high scale." Define **how high, on which queries, when, under what growth trajectory, and which data can be partitioned**.

### 3.2. Example workload profile

Assume the Order Service has:

- 400 order-creation requests/minute at peak.
- 90% of reads look up orders by `orderId` or `customerId`.
- Each order contains header, line items, amounts, and status.
- Transactions required to create order and line items together.
- Indexes needed by user, creation date, and status.
- Must not record an order twice when a client retries with the same `operationId`.
- Retention governed by accounting and business policies.
- A team of three backend developers with limited experience operating large distributed systems.

This profile gives far better guidance than "pick NoSQL to scale." For such a workload, a relational database with transactions and indexing is usually a strong first candidate to evaluate. Final selection still requires testing load, budget, managed offerings, and practical constraints.

## 4. Classifying needs by data and query patterns

A system can contain multiple data patterns at once:

- **Transactional entities:** orders, payments, inventory movements.
- **Document aggregates:** profiles, catalog attributes, flexible configurations.
- **Key lookups:** sessions, feature flags, token metadata, caches.
- **High-throughput append:** telemetry, clickstreams, sensor events.
- **Text retrieval:** searching names/descriptions, multi-facet filtering, ranking.
- **Relationship traversal:** social graphs or fraud link detection.
- **Time-series:** continuous measurements with timestamps and retention.
- **Analytical queries:** large multi-dimensional aggregations across months/years.
- **Binary objects:** images, documents, videos, data archives.
- **Vector similarity:** finding nearest semantic embeddings.

Some products cover several workloads. For example, PostgreSQL supports JSON, full-text search, and vector extensions; a managed cloud database may handle key-value and document patterns. **Classifying workloads does not require adopting a separate engine for every single line.**

## 5. Relational databases: sensible default when transactions matter

Examples: PostgreSQL, MySQL, and other RDBMSs.

### 5.1. Strengths

- Clear schemas with entity relationships expressed via tables and keys.
- ACID transactions within the engine's supported scope and configuration.
- `UNIQUE`, `FOREIGN KEY`, and `CHECK` constraints enforce invariants.
- SQL supports joins, range queries, filters, aggregations, and indexes.
- Mature ecosystem for tooling, migrations, backups, and observability.
- Supports read replicas, partitioning, connection pooling, and other scaling techniques.

Example creating an order header and line items in one transaction to prevent saving an order with zero items:

~~~sql
BEGIN;

INSERT INTO orders(order_id, customer_id, status, total_minor)
VALUES ('O-8421', 'C-17', 'PENDING', 250000);

INSERT INTO order_items(order_id, sku, quantity, unit_price_minor)
VALUES ('O-8421', 'SKU-1', 2, 125000);

COMMIT;
~~~

This is a simplified example; production also requires validation, idempotency constraints, server-side total recalculation, and concurrency guards.

### 5.2. Limitations and costs

- Poorly indexed joins and queries become very expensive as data grows.
- Centralized writes can bottleneck; horizontal write scaling requires deliberate strategy.
- Cross-region consistency increases latency and complexity.
- Schema migrations require versioning and safe rollout practices.
- Connection pools, locks, vacuum/compaction, replication lag, index bloat, and backups require proper operation.
- SQL does not automatically make transactions atomic across microservices or external payment providers.

**Myth:** "SQL cannot scale." Many large workloads run smoothly with indexing, caching, read replicas, partitioning, query redesign, or distributed SQL architectures. Measure real bottlenecks before abandoning the relational model.

### 5.3. When to prefer

- Orders, payment intents, inventory ledgers, or strongly transactional aggregates.
- Clear relational data requiring uniqueness and joins.
- Small teams needing fast delivery on familiar foundations.
- Workloads that have not proven a need for a specialized access model.

## 6. Document databases: flexible aggregate data

Examples: MongoDB and other document databases, with transaction behavior and features depending on the product.

Document databases store an entity or aggregate as a document, typically JSON/BSON or a similar representation.

Catalog product example:

~~~json
{
  "productId": "P100",
  "name": "Keyboard",
  "brand": "Example",
  "attributes": {
    "layout": "75%",
    "switchType": "linear",
    "connectivity": ["usb", "bluetooth"]
  },
  "variants": [
    {"sku": "P100-BLK", "color": "black"},
    {"sku": "P100-WHT", "color": "white"}
  ]
}
~~~

### 6.1. When the document model fits

- An aggregate is read/written together.
- Attributes vary widely or evolve quickly.
- Queries center on keys and fields inside the document.
- Indexes can be designed directly around access patterns.
- The team understands document size limits and concurrent updates.

### 6.2. Trade-offs

- Over-embedding causes bloated documents or awkward partial updates.
- Duplication can grow, requiring synchronization and invalidation strategies.
- Many-to-many relationships, complex joins, and reporting can be less convenient depending on engine.
- Multi-document transaction/consistency features **vary by product**; never generalize that no document DB supports ACID.
- Indexes and query patterns still require governance; flexible schemas do not eliminate schema validation/versioning.

Never pick a document database merely because "no migrations are needed." Clients, APIs, and events still expect consistent contracts; unstructured drift causes errors as versions evolve.

## 7. Key-value storage: great for key-based lookups

Examples: Redis with appropriate persistence/config modes, or managed key-value/database services supporting key-based access.

Model:

~~~text
key                       value
session:abc123             session metadata
rate:tenant-17:2026-11-11  counter/state
feature:tenant-17          feature flags
product:P100:summary       cached product summary
~~~

### 7.1. Good fit for

- Caching recomputable data.
- Sessions/state with TTL when security and durability allow.
- Rate-limit counters.
- Low-latency key lookups.
- Certain workflows using supported scoped atomic operations.

### 7.2. Distinguish caches from primary databases

Redis is commonly used as a cache, though durability depends on persistence configuration, replication, failover, and the product/managed service. **Never assume every Redis deployment is durable storage**, nor assume every Redis deployment loses all data on restart.

A cache miss is not a business failure if data can be fetched from the primary store. A payment state stored solely in a cache becomes a serious risk if evicted or expired before reconciliation.

### 7.3. Costs and risks

- In-memory storage scales cost by RAM; eviction policies must be well understood.
- Hot keys cause uneven load distribution.
- Cache stampedes occur when many requests reload expired entries simultaneously.
- Broken invalidation serves stale data, corrupting decisions requiring strong consistency.
- Replication and failover carry specific semantics; writes are not automatically durable across all nodes.

**Rule:** caching reduces read cost or latency for measured workloads—it is not a shortcut to eliminate consistency requirements.

## 8. Wide-column / distributed key-based databases

Examples: Apache Cassandra, Google Bigtable, and distributed engines organized by partition/row keys, with product-specific features.

### 8.1. Strengths

- Built for massive datasets, high write throughput, and horizontal scaling.
- Fast lookups when queries match the designed partition key.
- Well suited to large telemetry or event-like workloads.
- Some engines offer multi-region replication and specialized availability mechanisms.

### 8.2. Trade-offs

- Partition key design is critical. Poor choices cause hot partitions, awkward queries, or expensive scans.
- Inconvenient for ad-hoc joins and unanticipated query patterns.
- Consistency levels, transactions/counters/conditional writes have semantics distinct from RDBMSs and across engines.
- Compaction, tombstones, repairs, hotspots, capacity planning, and restores complicate operations.
- Teams need experience modeling **by query** rather than purely by entity relationships.

Writing billions of metrics by `deviceId` and time bucket fits partition-oriented storage, but for a new product with a few million records requiring joins and complex transactions, adopting it early adds unnecessary cost.

## 9. Search engines and full-text indexes

Examples: Elasticsearch/OpenSearch, Lucene-based systems, and relational database full-text search capabilities.

### 9.1. Why search storage is needed

Needs include:

- Multi-field text search.
- Tokenization, stemming, synonyms, and language analyzers.
- Fuzzy search and relevance scoring.
- Faceted filtering: price, category, brand.
- Autocomplete, ranking, and keyword combinations.

Catalog can keep authoritative product data in its primary database while syncing search documents to a search index.

~~~mermaid
flowchart LR
    C["Catalog Service"] --> DB[("Catalog primary DB")]
    DB --> O[("Outbox / CDC")]
    O --> S[("Search Index")]
    U["Search API"] --> S
~~~

### 9.2. Search indexes are usually derived data

If the primary DB commits a new product price while the index lags, users briefly see outdated prices in search results. The system must specify tolerable lag and how strictly accurate fields are handled.

For example, final checkout pricing should be verified against the service owning pricing and business rules, not trusted solely from a pre-indexed search record.

### 9.3. Operational costs

- Ingestion pipelines, index mappings, and reindexing.
- Shards, replicas, cluster topology, memory, and storage.
- Data duplication from the primary database.
- Query tuning and relevance engineering.
- Rebuilding indexes after failures or analyzer changes.
- Managing consistency and schema evolution.

Before deploying a separate search cluster, test the built-in full-text capabilities of your existing database; for straightforward search needs, that can suffice and lower costs.

## 10. Time-series databases: optimized for time-ordered data

Examples: InfluxDB, TimescaleDB, or appropriately configured time-series engines.

Typical workload:

~~~text
timestamp             metric          tags                  value
2026-11-11T10:00Z     cpu_usage       service=orders        61.2
2026-11-11T10:01Z     cpu_usage       service=orders        64.8
2026-11-11T10:02Z     request_count   service=orders        940
~~~

### 10.1. Good fit when

- Writing continuous timestamped measurements.
- Querying time ranges and window aggregations.
- Applying retention policies, downsampling, and compression.
- Aggregating metrics/telemetry/sensors over time.

### 10.2. Pitfalls

- High cardinality of tags/labels can blow up index and RAM usage.
- Infinite retention drives runaway storage costs; define raw data lifecycles.
- Joining across highly relational business entities can be awkward.
- For billing metrics, define accuracy, late arrivals, and aggregation semantics carefully.
- Never turn a time-series store into the source of truth for payment transactions simply because events have timestamps.

A relational database with partitioning/time-series extensions can be a pragmatic fit if the team wants fewer engines to operate.

## 11. Object storage: suited for files and large binaries

Examples: cloud object storage services and equivalent systems.

Use cases:

- Product images, videos, PDF invoices, documents.
- Backups and archival.
- Data lakes, raw logs, export outputs.
- Static assets paired with CDNs.

An object typically has a **key/path**, binary content, metadata, and access policies. Applications usually keep business metadata in the primary database while storing bytes in object storage.

Example:

~~~text
Document Service DB:
  documentId
  ownerId
  objectKey
  contentType
  checksum
  status
  retentionPolicy

Object storage:
  tenant-17/documents/7d2a/invoice.pdf
~~~

### 11.1. Do not put large binaries into an RDBMS out of habit

Storing images/videos directly in transactional tables inflates backup, replication, memory, and I/O costs. Object storage suits large mostly-immutable blobs, while still requiring metadata, permissions, versioning, and lifecycle management.

Not every blob requires object storage: tiny files needing atomic commits alongside a record might justify a different choice. Weigh size, traffic, and semantics.

### 11.2. Hidden costs

- Storage classes and capacity.
- `PUT`/`GET`/`LIST` request charges.
- Data retrieval fees from archival tiers.
- Egress/CDN and inter-region transfer.
- Replication and versioning.
- Lifecycle rules, retention locks, and deletion policies.
- Malware scanning, metadata processing, and presigned URL access logic.

Low per-GB pricing does not guarantee low total cost when objects are heavily read over networks or urgently restored.

### 11.3. Security

Never treat an obscure object key as authorization. Presigned URLs need short TTLs and minimal scope; avoid logging tokenized URLs. Sensitive data requires encryption, access audits, retention policies, and legally compliant deletion.

## 12. Graph databases: multi-hop relationship queries

Examples: Neo4j and graph-oriented systems.

Use cases:

- Relationship paths across accounts, devices, and transactions for fraud detection.
- Network-based recommendation systems.
- Knowledge graphs and dependency graphs.
- Pathfinding or multi-hop link analysis.

**Benefit:** when queries center on deep, complex relationship traversals, a graph model can be more natural and efficient than writing repeated self-joins per case.

**Trade-offs:** adds a new tech stack, query language, data governance, partitioning constraints, and operational cost. For relationships across a few tables with simple joins, a relational DB usually suffices.

Never pick a graph database merely because foreign keys exist; base the decision on traversal depth, query latency, and genuine relationship-modeling needs.

## 13. Analytical / OLAP storage and data warehouses

Examples: ClickHouse, BigQuery, Snowflake, and columnar/analytical engines.

### 13.1. OLTP vs. OLAP

| Aspect | OLTP | OLAP |
| --- | --- | --- |
| Purpose | Short transactions, per-entity updates | Large dataset analysis and aggregation |
| Queries | Lookups, writes, transactions | Scans, group-bys, large joins, historical analysis |
| Correctness | Transactions and business constraints | Snapshots, freshness, transformation accuracy |
| Latency | Usually targets interactive requests | Longer queries acceptable depending on report |
| Modeling | Normalized/aggregates by use case | Star schemas, wide tables, columnar, materialized views |

An operational system can run simple reports, and a warehouse can ingest writes, but do not treat both purposes as interchangeable.

### 13.2. Isolating analytics to protect the transactional path

If reporting runs full order-history scans continuously on the checkout database, CPU and I/O contention can hurt users. Use replication/ETL/CDC to feed an analytical store.

Define:

- Acceptable reporting data lag.
- Replay and late/out-of-order event handling.
- Metric calculation rules (gross/net/refunds).
- Data quality, deduplication, and schema evolution.
- Ingest, storage, and query-scanning costs.
- Security policies, as warehouses consolidate sensitive records.

Warehouse data guides decisions, yet checkout payment verification must still go through the payment/order owners.

## 14. Vector search and embeddings: specialized needs

When semantic search or retrieval-augmented generation is needed, store embeddings and query nearest neighbors using:

- Vector extensions inside a relational database.
- Vector capabilities in an existing search engine.
- A dedicated vector database/service when workload, scale, or features demand it.

Costs encompass not just vector storage, but embedding generation, model updates, reindexing, metadata filtering, latency, memory/index footprint, and data permissions.

**Do not spin up a vector DB just because a project uses AI.** For moderate datasets on teams already operating PostgreSQL, testing an extension first is simpler. Conversely, managing huge embedding collections with strict SLAs may justify specialized engines after benchmarking.

## 15. Are event logs and message brokers databases?

Kafka or message logs can retain events with configurable retention and replay, sometimes supporting event sourcing. Yet **message brokers do not automatically replace operational query databases**.

Brokers optimize for append, distribution, and partition/offset consumption. To answer "what is the current status of order 8421?", you typically need:

- A materialized view/read model.
- A reconstructed event-sourced aggregate with snapshots.
- A service state store with its own contract.

When using event sourcing, events become the source of truth, demanding:

- Stable event schemas/versions.
- Per-aggregate ordering.
- Replay/snapshotting.
- Invariant and concurrency handling.
- Retention and legal erasure capability.
- Reconciliation for external effects.

Do not label any Kafka-based system "event-sourced" or promise brokers guarantee end-to-end exactly-once semantics automatically.

## 16. Workload-based storage selection matrix

| Dominant need | Candidates to evaluate | Points to verify |
| --- | --- | --- |
| Multi-table transactions, strong constraints | Relational DB | ACID, indexes, locking, write scaling |
| Flexible JSON aggregates | Document DB or JSON in relational | Size, queries, indexing, consistency |
| Key/TTL lookups, caching | Key-value store | Persistence, eviction, hot keys |
| Massive partitioned writes | Wide-column / distributed key-based | Partition design, consistency, ops |
| Full-text, fuzzy, ranking | Search index or DB full-text | Reindexing, freshness, search relevance |
| Timestamped metrics + retention | Time-series store | Cardinality, downsampling, compression |
| Files/images/video/archives | Object storage | Metadata, IAM, egress, retrieval |
| Multi-hop relationships | Graph DB or SQL | Traversal cost, model complexity |
| Reporting / large scans | OLAP / warehouse | Freshness, query cost, governance |
| Vector similarity | Vector extension / search / vector DB | Index/update cost, metadata security |
| Event replay | Log/broker + state model | Retention, ordering, business source of truth |

The matrix lists **candidates**, not mandates. One RDBMS can cover several rows in this table; avoid "polyglot persistence" without evidence justifying an extra technology.

## 17. Quality attributes that must be quantified

### 17.1. Consistency and transactions

Ask which data must be consistent immediately within a transaction, and which can be eventually consistent.

Examples:

- Order lines and order totals likely require atomic persistence in an Order transaction.
- Search indexes may lag Catalog updates by a few seconds if the product allows it.
- Final payment status must be verified by the owner; stale cached status cannot justify assuming unpaid state.
- Analytics dashboards may target minutes or hours of freshness depending on business decisions.

Never split a tight invariant across services just so each service uses a different database. When an invariant regularly spans transactions, re-evaluate **bounded contexts and service boundaries**.

### 17.2. p95/p99 latency and access patterns

Databases are often marketed as "blazing fast" for one narrow query type. Your application might need:

- Single partition-key lookups.
- Fetching the 100 latest orders by `customerId`.
- Multi-field filtering with sorting.
- Transactional updates across multiple rows.
- Aggregations over 100 million rows.
- Semantic or full-text retrieval.

Only benchmarks matching real queries, distributions, indexes, and hardware/managed tiers are meaningful. Measure p95/p99 under target concurrency and data volume—not single queries in an empty database.

### 17.3. Durability, RPO, and RTO

**RPO (Recovery Point Objective)** defines maximum tolerable data loss in an outage. **RTO (Recovery Time Objective)** defines target time to restore operation.

A payment service demands near-zero data loss and clear auditing, while a cache can be rebuilt from the primary store. Replication costs, backup frequency, WAL/PITR, snapshots, and restore drills must align with each data class's RPO/RTO.

"Having backups" is insufficient. Verify **you can restore, how fast, to what point in time**, and who is authorized to run it.

### 17.4. Availability and distributed trade-offs

Multi-AZ, multi-region replication, failover, and quorums improve availability while increasing cost and complexity. Choosing strong consistency may trade off latency or availability during network partitions depending on system and configuration.

Do not oversimplify to "SQL is always consistent, NoSQL is always eventually consistent." Every product has its own contracts and consistency/transaction tunings. Read version-specific documentation and test under failure conditions.

## 18. Cost: never compare just per-GB pricing

**TCO (Total Cost of Ownership)** comprises direct resource charges plus all effort required to operate reliably across the lifecycle.

A monthly cost model:

~~~text
Monthly TCO ≈
  Compute / provisioned capacity
+ Data storage + indexes + replicas
+ Backup + PITR + archival + restore
+ Read/write/query/request charges
+ Network and cross-region egress
+ Monitoring, logging and security
+ License/support
+ Engineering/on-call time
+ Migration and incident costs (estimated amortized)
~~~

This formula is a comparison framework, not a vendor quote. Unit rates vary by region, service tier, commitment plans, workloads, and policies.

### 18.1. Direct infrastructure costs

Evaluate:

- Node/instance sizes or serverless capacity units.
- Provisioned IOPS, throughput, and storage tiers.
- Read/write requests or consumed capacity units.
- Index storage, materialized views, and replicas.
- Backup snapshots, transaction log retention, cross-region copies.
- Data transfer across AZs, regions, and out to the internet.
- Restore/recovery operations and cold-storage retrieval fees.
- Peak provisioning: paying 24/7 vs. pay-per-consumption?

For example, request-billed systems can be cheap under steady modest traffic yet expensive when queries generate billions of small reads. Provisioned systems stay predictable at high load while wasting budget during idle periods.

### 18.2. Operational staffing costs

A self-hosted cluster may save service markup while consuming:

- Setup, upgrades, compatibility testing.
- Replication, failover, backups, restores.
- Security patching, secret rotation, key management.
- Query/index tuning, memory management, compaction.
- Capacity planning, monitoring, alerting.
- On-call rotation, corruption investigation, recovery.
- Runbooks, disaster recovery drills, audits.

A 4-person team on one familiar database can ship features far faster than managing four independent stores, even if paper cloud pricing for a newer engine looks lower.

### 18.3. Complexity and risk costs

Each new platform adds release dependencies, security reviews, compliance checks, training, and hiring overhead. Each adds another schema lifecycle, backup chain, monitoring stack, and incident playbook.

If a search index or cache shaves 10 ms off latency yet requires a new cluster plus weekly on-call hours, prove the business value justifies it.

### 18.4. Comparing cost per business unit

Alongside cloud bills, measure:

~~~text
Cost per 1,000 successful orders =
    monthly storage-related total cost
    / monthly successful orders
    × 1,000
~~~

Or cost per million events ingested, cost per TB retained/month, cost per completed report. These unit metrics clarify scaling economics, provided **costs are accurately allocated** and ratios do not mask reliability incidents.

## 19. Illustrative TCO example: choosing beyond sticker price

Suppose three options for order data in a new product:

- **A:** Managed PostgreSQL.
- **B:** Self-hosted distributed database.
- **C:** Managed document database.

All numbers below are **illustrative cost points**, not real vendor pricing:

| Item (points/month) | A | B | C |
| --- | ---: | ---: | ---: |
| Compute and storage | 30 | 20 | 40 |
| Backup/monitoring/network | 10 | 20 | 15 |
| Equivalent operational effort | 10 | 45 | 20 |
| Equivalent dev/migration cost | 5 | 25 | 15 |
| **Hypothetical total** | **55** | **110** | **90** |

Comparing compute alone makes B look cheapest. Including recovery, on-call, training, and migrations makes A lower in total cost under these assumptions.

This does not mean managed PostgreSQL is always cheapest. If workloads shift to massive write ingestion with zero joins and clean partitioning, a distributed database can win at scale. The lesson is **use consistent accounting and shared assumptions** before comparing.

### 19.1. Model across three scenarios

Build scenarios for:

- **Base:** realistic expected traffic and data growth.
- **Peak:** peak events, marketing campaigns, batch imports, or cache outages.
- **Growth:** 12–24 months out as tenants, data, and queries expand.

For each scenario, assess cost, p95/p99, error rates, quotas, operator staffing, and scaling plan. Never treat growth forecasts as guarantees; mark assumptions and review thresholds.

## 20. Managed service vs. self-hosted?

### 20.1. When managed services usually make sense

- Small teams wanting to focus on business features.
- Need managed backups, patching, replication, monitoring, or failover.
- Lack dedicated DBA/SRE expertise for complex data systems.
- Prioritize time-to-market and controlled operational risk.

Managed does not mean the provider handles everything. Teams still design schemas, indexes, queries, IAM, backup policies, DR runbooks, tier selection, and cost controls.

### 20.2. When self-hosting can make sense

- Deep internal operational expertise.
- On-premises/air-gapped requirements or specialized control.
- Large, steady workloads whose economics justify it.
- Strong tooling, automation, support, on-call, and recovery drills.
- Migration/lock-in and compliance costs evaluated.

Never compare raw VM instance cost against managed pricing and declare self-hosting cheaper. Account for staffing, SLAs, backups, recovery time, upgrades, and opportunity cost.

### 20.3. Is vendor lock-in always bad?

Vendor lock-in is a cost/risk trade-off, not automatically wrong. A specialized cloud service can accelerate launch, cut operations, and meet requirements cleanly. Identify dependency depth:

- Proprietary APIs/query languages.
- Export/import formats and data transfer speed.
- Proprietary consistency, indexing, backup, and IAM features.
- Scenarios where providers change pricing, quotas, or regional availability.
- Ability to test an alternative option.

Avoid building heavy "database-agnostic" abstractions upfront if they strip away core engine capabilities. Instead, keep **domain/API contracts independent** of storage internals, document decisions, and maintain feasible migration paths.

## 21. Weighted decision matrix

With multiple candidates, a matrix keeps discussions transparent. Pick context-appropriate criteria; e.g., an Order Service:

| Criterion | Weight |
| --- | ---: |
| Transactions and data correctness | 30% |
| Fit for query/access patterns | 25% |
| Team capability and operational cost | 20% |
| Scalability within forecast | 15% |
| Direct cost | 10% |
| **Total** | **100%** |

Assuming a 1 = poor fit, 5 = strong fit scale:

| Candidate | Correctness | Query fit | Operations | Scale fit | Direct cost | Weighted score |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Managed relational | 5 | 5 | 4 | 4 | 4 | 4.55 |
| Managed document | 3 | 4 | 3 | 4 | 3 | 3.40 |
| Managed key-value | 2 | 2 | 4 | 5 | 4 | 3.05 |

Scores equal sum of (weight × score) / 100. These numbers are **hypothetical examples**, not benchmarks or universal product ratings.

Proper usage:

1. Lock down **hard constraints** first. A candidate failing mandatory data residency or business transactions must be eliminated regardless of total score.
2. Back key scores with benchmark/POC evidence.
3. Document who supplied assumptions and uncertainty levels.
4. Test sensitivity: if scaling weight rises, does the winner change?
5. Never let scores replace engineering judgment in real context.

### 21.1. Hard constraints vs. soft preferences

**Hard constraints**: non-negotiable rules, such as mandatory storage region, encryption, maximum recovery time, unique transactions/invariants that cannot be dropped.

**Soft preferences**: desirable traits like convenient queries, managed service ergonomics, rich ecosystems, or lower projected cloud bills.

A high-scoring database that violates a hard constraint cannot be chosen merely for attractive features.

## 22. Case study 1: small-scale e-commerce

**Hypothetical context:**

- 6 backend engineers.
- Target launch in 3 months.
- Catalog of ~20,000 products, steadily growing orders.
- Checkout requires accurate transactions, idempotency, and reconciliation.
- Search can start with basic filtering.
- Product images are read-heavy and rarely change.
- On-call load and time-to-market are critical factors.

### 22.1. Initial approach

| Need | Suggested initial choice | Rationale |
| --- | --- | --- |
| Orders, payment intents, inventory ledger | Managed PostgreSQL or equivalent relational | Transactions, constraints, familiar to team |
| Catalog metadata | Relational tables/JSON where sensible | No proven need for a separate document cluster |
| Product images | Object storage + CDN | Keep binaries out of OLTP |
| Basic search | DB indexes/full-text | Avoid premature search cluster |
| Sessions/cache | Omit if DB suffices; add key-value with metrics | One fewer system to operate |
| Analytics | Light reporting/read replica or simple pipeline | Add warehouse only when queries impact OLTP |

Favor a minimal set of well-understood stores, clear data ownership, separated access privileges, and tested backups/restores.

### 22.2. When to revisit?

- Search requires fuzzy relevance or complex faceted analytics where DB misses SLOs.
- Cache misses/hot reads overload DB after indexes and queries are tuned.
- Analytics scans degrade checkout p95 despite separation/throttling.
- Telemetry volume spikes and retention policies become inefficient.
- Data size or tenant count makes current partitioning a bottleneck.
- RTO/RPO or regional compliance requirements shift.

**Do not re-architect solely because user count hits an arbitrary milestone.** Measure bottlenecks and prototype alternatives first.

## 23. Case study 2: high-volume event ingestion platform

**Hypothetical context:**

- Millions of events/day from devices.
- Each event carries timestamp, `deviceId`, and metrics.
- Write-heavy, rare updates to historical records.
- Heavy time-range and aggregation queries.
- Short retention for raw data, longer retention for aggregates.
- Portion of data routed to a warehouse for analytics.

### 23.1. Candidate design

~~~mermaid
flowchart LR
    D["Devices"] --> I["Ingestion API"]
    I --> Q[("Event Stream")]
    Q --> T[("Time-Series Store")]
    Q --> O[("Object Archive")]
    O --> A[("Analytics Engine")]
    M["Metadata Service"] --> R[("Relational DB")]
~~~

This separates:

- Device metadata needing identity, policies, and transactions.
- Telemetry needing ingestion throughput and time-window queries.
- Archives needing long-term storage, compression/lifecycle.
- Analytics needing large-scale scans and aggregations.

You do not strictly have to run four separate engines; pick multi-workload options or simplify to match scale. Prove effectiveness through benchmarks and TCO.

### 23.2. Decisions that cannot be skipped

- Partitioning by device/time bucket to prevent hot partitions.
- Retention and downsampling to avoid storing raw data forever.
- Backpressure when consumers fall behind, preventing unbounded queues.
- Deduplicating `eventId` when producers retry.
- Handling late-arriving or out-of-order events.
- Schema registry/evolution.
- Per-tenant data access control.
- Recovery from event logs/archives if read stores need rebuilding.

At massive event volumes, keeping unnecessary indexes inside one OLTP DB scales costs disproportionately to data value.

## 24. Case study 3: multi-tenant B2B SaaS

**Hypothetical context:** a SaaS product serving hundreds of enterprises, each with private data, some requiring specific regions or contractual data deletion.

### 24.1. Tenancy models

Common patterns:

- Shared database, shared schema, using `tenant_id` and row-level access controls.
- Shared database, separate schema per tenant.
- Separate database per tenant on shared infrastructure.
- Dedicated infrastructure for tenants requiring strong isolation.

No single model wins universally. Comparison:

| Criterion | Shared schema | Separate schema/DB | Dedicated infrastructure |
| --- | --- | --- | --- |
| Cost for many small tenants | Can be low | Grows with partitioning overhead | Usually high |
| Isolation | Relies on RLS/app controls | Stronger logical separation | Strongest when properly configured |
| Migrations | Single schema, must account for tenant logic | Multiple schemas/DBs require orchestration | Multiple deployments |
| Per-tenant backup/restore | Can be complex | Easier depending on topology | Most independent |
| Data residency | Depends on deployment partitioning | Can pin DB/region | Tied to dedicated region |
| Noisy neighbor | Needs quotas/limiters | Can isolate better | Strongest isolation |

RLS or tenant filters must be tested against cross-tenant data leaks—never rely solely on developers remembering `WHERE tenant_id`. Per-tenant restore/erasure plans must also cover backups, caches, search indexes, and warehouses.

### 24.2. Tenancy does not erase ownership

Tenant isolation is orthogonal to service data ownership. Order Service still owns orders across all tenants, while tenancy policies determine storage isolation inside the store.

## 25. Adding a cache or search index: synchronization strategies

A key question in polyglot storage is **how to keep derived data fresh enough and recoverable?**

For example, Catalog keeps primary data in PostgreSQL and updates a search index and Redis cache. If updating the primary DB succeeds while updating search fails, data drifts.

### 25.1. Avoid unsafe dual-writes

~~~text
UPDATE products in DB -> COMMIT
Call Search API to reindex
Process crashes in between
~~~

Without durable retries, the index may never catch up. Common solutions:

- Transactional Outbox recording business changes + events in one DB transaction.
- Publisher/CDC emitting events.
- Idempotent consumer updating the search index.
- Monitoring lag and maintaining a rebuild process.

### 25.2. Cache invalidation

Caches may use TTLs, explicit invalidation, versioned keys, or write-through/write-behind depending on semantics. Choose based on:

- Acceptable data staleness.
- Impact if stale data is served.
- Load and cache hit ratio.
- Stampede/hot-key exposure.
- Rebuild cost and memory usage.

If sellable stock is cached without checking constraints at the Inventory owner, clients can receive false outcomes. Caches should support display/load reduction, while reservation decisions stay with the invariant-protecting service.

## 26. Designing data access without locking into a storage engine

Domain models do not have to mirror database schemas directly.

A service can structure boundaries as:

~~~text
Application / Domain
    -> Repository interface / Port
        -> PostgreSQL adapter
        -> Search/read-model adapter
        -> Object storage adapter
~~~

The goal is **keeping business rules in the right service** and keeping SQL/SDK calls from leaking everywhere. However, do not construct fake abstractions pretending all databases behave identically. Transactions, query semantics, consistency, and indexing vary sharply across engines.

**Good practice:** interfaces express domain use cases and invariants. For example, `loadOrderForUpdate(orderId)` and `reserveInventory(operationId, lines)` carry far clearer meaning than a generic CRUD abstraction hiding transaction boundaries.

### 26.1. Do not design a fake transaction spanning multiple adapters

If a service updates PostgreSQL and then a Search Index, calling two repositories sequentially does not make them atomic. Use outbox records, async projection updates, or explicit protocols. An interface layer does not create distributed transactions.

## 27. Data migration and changing storage types

Migrating storage is an architectural project, not just dumping and importing data.

### 27.1. Phased plan

1. **Define goals:** which queries fail, which costs must drop, which SLAs must be met?
2. **Profile data:** schemas, constraints, row counts, size, PII, retention, duplicate/dirty records.
3. **Design target model:** partitions/indexes/primary keys, consistency, backups, access patterns.
4. **Build migration mechanism:** snapshots/backfills, incremental CDC/event sync, or maintenance windows.
5. **Shadow reads/dual observations:** compare target vs. source outputs in controlled environments.
6. **Consistency verification:** row counts, checksums, sample queries, business invariants.
7. **Cutover plan:** routing, feature flags, freeze windows, handling in-flight writes.
8. **Rollback plan:** reverting to the legacy source if the target fails, avoiding post-cutover write conflicts.
9. **Monitoring:** latency, errors, mismatches, replication lag, cost.
10. **Decommission:** remove old stores only after retention, auditing, backup, and recovery needs are handled.

### 27.2. Dual-write risks

If an application writes to both old and new databases concurrently without a shared transaction, one write can succeed while the other fails. Choose synchronization with clear recovery—outbox/CDC or reliable transaction protocols—rather than assuming "both calls usually return 200."

### 27.3. Expand-contract for schema migrations

For schema changes inside a single database:

- Expand: add new fields/tables/indexes compatible with existing code.
- Deploy code supporting phased reads/writes.
- Run controlled data backfill.
- Switch readers and writers to the new structure.
- Contract: drop legacy fields/structures once no dependencies remain.

Account for coexisting service versions, older queued events, rollbacks, and long backfills. A schema change might run in minutes, while backfilling billions of records can take hours or days.

## 28. Backup, restore, and disaster recovery are part of the decision

A database that is easy to deploy yet cannot reliably restore data after failure is unfit for critical business workloads.

### 28.1. Recovery checklist

- [ ] Automated backups matching required RPO.
- [ ] Point-in-time recovery available where needed and supported.
- [ ] Backups encrypted with separated permissions.
- [ ] Retention, legal hold, and deletion rules configured.
- [ ] Restores rehearsed in controlled environments.
- [ ] Actual restore duration measured against RTO.
- [ ] Plans for failover, DNS/app reconnection, and post-failover data consistency.
- [ ] Restores tested across object storage, search indexes, and related metadata.
- [ ] Runbooks and accountable owners assigned.

### 28.2. Replication does not replace backups

Replication faithfully copies accidental deletes or corrupted writes to replicas. Backups/versioning and restore tests address a different class of risks. Replication improves availability during certain outages; backups support recovering corrupted/deleted data to a prior point in time.

### 28.3. Tailor RPO/RTO to data type

Caches can be reconstructed. Search indexes can reindex, though it may take hours. Payment ledgers require strict durability, auditing, and reconciliation. Applying one blanket backup policy across all stores either wastes budget or leaves critical requirements unmet.

## 29. Security, privacy, and governance

Storage decisions also govern:

- Encryption at rest and in transit.
- IAM, service identities, least privilege.
- Audit logs and data access monitoring.
- Data residency and cross-border transfers.
- Tenant isolation and row-level security.
- Key management/rotation.
- Data retention, archival, and deletion policies.
- Masking/tokenization/pseudonymization for sensitive data.
- Access reviews, incident response, and forensics.

### 29.1. Data ownership must align with technical privileges

If only Payment Service may write to `payment` tables, other services must not share admin accounts. When sharing a cluster, enforce explicit database users/roles/schema privileges so services cannot read/modify each other's tables.

### 29.2. Derived data also requires protection

Search indexes, logs, caches, analytics, and backups can contain PII. Moving source data into a warehouse or index does not waive legal obligations for erasure or access restriction.

For instance, personal data erasure requires deleting or masking data in the primary store, copies/read models, and following contractual/legal backup policies.

### 29.3. Preventing cross-tenant leakage

In multi-tenant systems, cache keys must include tenant scope when needed; search queries must filter by authorization; object keys and signed URLs must never replace auth. One missing data constraint can leak records even with the right database engine.

## 30. Common anti-patterns

**1. Picking databases by hype.**  
"Use NoSQL for microservices" or "use a vector DB because AI" are not technical requirements. Start with workloads and evidence.

**2. Forcing one dedicated database server per microservice.**  
Logical ownership can separate cleanly on shared infrastructure with clear roles and schemas. Split physically when isolation, scaling, or reliability demands it.

**3. Letting every service read each other's DBs directly.**  
Creates schema coupling and blocks independent evolution. Use public/internal APIs or event contracts.

**4. Treating caches as the source of truth for money or stock.**  
Caches experience TTLs/eviction/staleness; business invariants require owner-enforced guarantees.

**5. Using a search index to validate checkout.**  
Search projections can lag. Verify critical values from the source of truth.

**6. Choosing stores by per-GB sticker price.**  
Total cost includes requests, replication, egress, staffing, backups, and queries.

**7. Adopting a distributed database just to "scale later."**  
Before workloads warrant it, complexity and consistency costs often exceed benefits.

**8. Forcing relational DBs onto every workload regardless of metrics.**  
An OLTP DB bottlenecks when abused as a warehouse, object store, and unbounded raw telemetry sink.

**9. Neglecting partition key design.**  
Wide-column/key-based stores suffer hotspots and expensive scans.

**10. Ignoring indexes and query plans.**  
Even strong databases cannot rescue unindexed queries, N+1 loops, or unbounded loads.

**11. Running multiple stores without ownership.**  
Unclear where truth lives, who updates indexes, or who handles stale caches.

**12. Dual-writing without recovery.**  
Business DB commits while index/broker fails, leaving permanently diverged state.

**13. Never testing restores.**  
Backups exist, yet no one knows how long restoration takes or whether data is complete.

**14. Ignoring data retention.**  
Storage, indexes, and backups grow unchecked; queries degrade and cloud bills climb.

**15. Dropping access controls during data movement.**  
Read models/search/caches leak PII or cross-tenant data.

**16. Omitting people costs.**  
Self-hosted setups show lower cloud invoices while racking up steep on-call and downtime expenses.

**17. Unrepresentative benchmarks.**  
Testing 1,000 rows, one client, zero concurrency, and zero background load, then extrapolating to 100 million records.

**18. Building over-complicated database-agnostic abstractions.**  
Generic layers strip away transactions, query semantics, and engine strengths.

**19. Having no exit plan.**  
Vendor pricing or workloads change, leaving migrations without data or rollback paths.

**20. Believing polyglot persistence is always superior.**  
Adding engines pays off only when benefits outweigh operational and data-sync costs.

## 31. Step-by-step selection process

### Step 1 — Write down business invariants

Example: each `paymentId` charges without duplicates; order line sums are valid; stock holds never exceed limits.

If a candidate cannot enforce invariants within your team's operational capability, disqualify it or validate compensating designs first.

### Step 2 — List top access patterns

Specify concretely:

- Lookups by which keys?
- Joins or aggregations needed?
- Frequency and target latencies?
- Is immediate consistency required?
- Frequent ad-hoc queries vs. predetermined queries?

### Step 3 — Estimate data volume and growth

Record counts, average sizes, index overhead, retention, replication, peak writes, and hot partitions.

### Step 4 — Identify hard constraints

Compliance, regions, encryption, RPO/RTO, consistency, SLAs, data residency, non-negotiable budget caps.

### Step 5 — Shortlist a few candidates

Usually evaluate the already-operated store first, plus 1–2 specialized candidates if justified. Do not turn every selection into an exhaustive market bake-off.

### Step 6 — POC/benchmark on realistic workloads

Model data distributions, indexes, query patterns, concurrency, failures, backup/restore, and cost measurements.

### Step 7 — Calculate scenario-based TCO

Base/peak/growth, adding infrastructure + operator time + migration/incident risk.

### Step 8 — Make an explainable decision

Record trade-offs, assumptions, hard constraints, metrics, and why alternatives were rejected.

### Step 9 — Build runbooks before production

Migrations, backups, restores, alerts, capacity, on-call, tenant security, and recovery.

### Step 10 — Set review triggers

For example: p99 consistently misses SLOs, cost per million events spikes, restore exceeds RTO, index growth beats forecasts, or staffing cannot keep up.

## 32. ADR template for storage decisions

~~~markdown
# ADR-012: Select primary storage for Order Service

Status: Accepted
Owner: Order Team
Date: YYYY-MM-DD

## Context
- Each order has a header and multiple line items.
- Transactions required for order creation and status updates.
- Primary queries: by orderId, customerId, creation date.
- 6 engineers, 3-month launch target.
- RPO/RTO and data residency per defined contracts.

## Options Considered
1. Managed relational database
2. Managed document database
3. Distributed key-based database

## Decision
Use a managed relational database as Order's primary store.
Each service owns its own schema and write privileges.
Object storage handles large files; search/cache added only with metrics.

## Rationale
- Transactions and uniqueness align with invariants.
- SQL/indexes fit access patterns.
- Team already has skills and runbooks.
- Base/growth TCO fits assumed limits.

## Consequences
- Requires index reviews and query performance monitoring.
- Requires backup/PITR/restore drills.
- Use outbox for post-commit event publishing.
- Prohibit direct access to Order tables from other services.

## Rejected Options
- Document DB: insufficient benefit over current transactions/queries.
- Distributed key-based: modeling/ops costs not justified by workload.

## Review Triggers
- p99 breaches SLO due to measured bottlenecks.
- Data growth outstrips partitioning/capacity.
- TCO exceeds projections.
- Region/compliance requirements change.
~~~

ADRs should capture real assumptions and benchmark results; this example illustrates structure only.

## 33. Practice exercises

### Exercise 1 — Order Service

A service persists orders with multiple line items, requiring transactions and lookups by `customerId`. The team has four engineers, currently 100,000 orders growing ~10% monthly.

Pick 2–3 storage candidates, state hard constraints, and design an evaluation experiment. Do not use "NoSQL scales easily" as your sole argument.

### Exercise 2 — Multi-attribute Catalog

Catalog handles varied product types with differing attributes. The system requires filtering by category, price, and color, full-text search, and fast price updates.

Compare relational + JSON/full-text against document DB and a separate search index. Identify the source of truth and how checkout prices remain accurate.

### Exercise 3 — Logs/telemetry

One million devices send timestamped metrics. Raw data needs 30-day retention, aggregate reports 2 years. Common queries aggregate by device group and time bucket.

Design partitioning, retention, downsampling, object archiving, and analytical paths. Explain how to avoid high cardinality and cost overruns.

### Exercise 4 — TCO estimation

Compare managed relational, managed document, and self-hosted distributed options. Build a monthly cost model covering compute, storage, backups, egress, on-call, incidents, and migrations. Calculate base/peak/growth scenarios using assumptions you define.

Explain why per-GB pricing alone cannot decide.

### Exercise 5 — Adding a Redis cache

`GET /products/{id}` is read-heavy while Catalog needs fast stock updates. Design cache keys, TTLs, invalidation, fallback when cache is unavailable, and how to prevent cached stock from approving reservations.

### Exercise 6 — Migrating to a search engine

A catalog needs fuzzy search, autosuggest, and facets. Design outbox/CDC, idempotent consumers, full rebuilds, lag SLOs, and handling stale search data on price updates.

### Exercise 7 — Multi-tenant SaaS

Choose between shared schema, separate schema/DB, or dedicated instances for customers requiring data residency, isolation, and per-tenant backups. Document trade-offs for cost, migrations, and cross-tenant security.

### Exercise 8 — High-risk migration

Order DB switches engines while zero orders may be lost. Design snapshots, backfills, CDC, validation, cutover, rollback, dual-write risks, and criteria for shutting down the old source.

## 34. Knowledge self-check questions

1. Why must data ownership be established before picking PostgreSQL, MongoDB, or Redis?
2. Does Database per Service require every service to run on its own dedicated server?
3. Which access patterns typically make a relational DB fit the Order Service?
4. How does the document model aid flexible aggregates, and what are the trade-offs of embedding?
5. When does a key-value store outperform relational queries?
6. Can a Redis cache replace a payment ledger? Why?
7. How do hot partitions arise in wide-column/distributed stores?
8. Why is a search index usually not the source of truth for checkout prices?
9. How does time-series storage benefit from retention/downsampling?
10. When is object storage appropriate for images, documents, and archives?
11. Which workloads benefit from graph databases?
12. How do OLTP and OLAP differ in goals and query patterns?
13. Does vector search require adopting a separate vector database?
14. Can a Kafka log directly answer current order status queries?
15. How does RPO differ from RTO, and how do you prove restores meet targets?
16. Does replication replace backups?
17. Which cost components cause TCO to differ from raw compute/storage prices?
18. Does a managed service eliminate all team operational responsibilities?
19. Why does derived data require outbox/sync mechanisms and rebuild capabilities?
20. Which concurrently running service versions must safe schema migrations account for?
21. Can a scoring matrix override hard constraints?
22. Under what conditions should a workload on a relational DB add search or caching?
23. How does tenant isolation influence storage choices and data governance?
24. During data migration, why is dual-writing to two independent systems risky?
25. Which review triggers should be documented in a storage decision?

## 35. Pre-finalization checklist

- [ ] Service/bounded context owning the data identified.
- [ ] List of business invariants and transaction boundaries documented.
- [ ] Top queries, read/write ratios, bursts, data shapes, and retention described.
- [ ] Latency/throughput SLOs, RPO/RTO, and consistency requirements defined.
- [ ] Hard constraints for security, regions, compliance, and tenancy captured.
- [ ] Existing relational store evaluated before adding new technologies.
- [ ] Transaction/index/partition limitations reviewed per candidate.
- [ ] Benchmarked at target data size and concurrency.
- [ ] TCO calculated including compute, requests, backups, network, and staffing.
- [ ] Managed/self-hosted plan, on-call ownership, and runbooks in place.
- [ ] Backup policy and restore drills scheduled, not just a "backup enabled" checkbox.
- [ ] Primary source of truth clearly separated from caches/search/read models.
- [ ] Outbox/CDC or durable sync present when updating derived data.
- [ ] Handling for duplicate, out-of-order events, and replays designed.
- [ ] Migration/cutover/rollback and schema evolution plans ready.
- [ ] IAM, secrets, encryption, auditing, PII, and tenant isolation verified.
- [ ] Cost-per-unit and resource saturation metrics tracked.
- [ ] Review triggers set for shifts in workload, compliance, or cost.
- [ ] ADR written explaining selection, trade-offs, and limits.
- [ ] Polyglot persistence not chosen merely to follow trends.

## 36. Conclusion

**Choosing storage types is a decision about data ownership, access patterns, correctness, and operational cost—not merely picking a database product.** Relational databases form a solid base for transactions; document stores suit flexible aggregates; key-value stores support lookups/caching; wide-column stores serve massive distributed workloads; search, time-series, graph, object, and OLAP stores address specialized needs. Yet every added engine introduces limits, data synchronization work, and operational responsibility.

In microservices, protect sources of truth and business invariants first, measure real workloads, and select **the minimum number of storage systems that satisfy requirements**. Calculate total costs including teams, backups, replication, queries, networking, incidents, and migrations. Add new technologies only when proven benefits outweigh costs and recovery strategies are ready.

A sound decision does not have to last forever. It carries **contextual rationale, evidence, operational plans, and review triggers**, enabling the system to evolve with real demands and budgets instead of chasing trends.
