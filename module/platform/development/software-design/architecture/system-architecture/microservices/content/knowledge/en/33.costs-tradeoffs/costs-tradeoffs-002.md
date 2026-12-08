# Network, Broker, Storage, and Data Replication Costs

> **Topic:** Software Design · System Architecture · Microservices  
> **Knowledge Group:** Costs and Trade-offs  
> **Goal:** Analyze infrastructure costs arising from network communication, message brokers, storage, and data replication; measure the right consumption units, forecast by load, choose architectures based on SLOs, and optimize total cost of ownership without degrading correctness, security, or resilience.

## 1. Why must infrastructure cost be treated as part of architecture?

A microservices system may run well in its early stages, yet costs can escalate rapidly as users, traffic, service count, and data grow together. A checkout does not consume only Order API CPU. It can generate multiple network calls, database queries, message events, data copies, logs, traces, and backups.

Example flow of an order:

~~~text
Client
  |
  v
API Gateway
  |
  v
Order Service
  |----> Inventory Service
  |----> Payment Service
  |----> Pricing Service
  |
  +----> PostgreSQL
  |
  +----> Outbox / Message Broker
             |
             +----> Notification
             +----> Analytics
             +----> Search Projection
~~~

A single incoming request can produce:

- Multiple network hops across gateways, services, databases, and brokers.
- Inter-region or cross-availability-zone traffic.
- NAT gateway, load balancer, public IP, or provider data transfer charges.
- Message ingress/egress, broker storage, partition replicas, and consumer traffic.
- Multiple data writes: source database, read replicas, event logs, search indexes, warehouse.
- Hot storage, snapshots, backups, archives, and historical data retrieval fees.
- Telemetry, retention, data processing, and analytics egress costs.
- Operational costs from managing extra clusters, replication topologies, and failure modes.

A design that optimizes CPU in isolation can drive up network and storage costs. A design that reduces network calls by replicating data can drive up consistency, reconciliation, and backup costs.

**Cost optimization must look across the entire data and request journey**, not just a single service's invoice or a single CPU metric.

## 2. Distinguish direct, indirect, and risk costs

| Category | Examples | Lens |
|---|---|---|
| **Compute** | CPU, RAM, nodes, serverless invocations | Execution time and resource tier |
| **Network** | Egress, cross-zone, cross-region, NAT, LB, CDN | Bytes, connections, requests, transfer paths |
| **Broker** | Partitions, throughput, requests, retained bytes, replication | Message volume, size, retention, consumer count |
| **Storage** | GB-month, IOPS, throughput, snapshots, requests | Capacity, access frequency, and performance |
| **Replication** | Replica compute/storage, transfer, log shipping | Copy count, distance, and lag |
| **Observability** | Logs, metrics, traces, query/retention | Ingestion volume, cardinality, retention |
| **Operations** | On-call, upgrades, capacity planning, incident recovery | Complexity and required skills |
| **Risk / opportunity** | Outages, data loss, lock-in, slower delivery | Business impact, not just the bill |

**Direct costs** appear on the invoice. **Indirect costs** include team time, operational complexity, and remediation effort. **Risk costs** are the potential consequences of cutting redundancy, backups, or capacity too aggressively.

Do not evaluate an architecture solely on this month's compute spend. If an option is 20% cheaper but increases data-loss risk or lengthens RTO, the overall trade-off may be unfavorable.

## 3. Build a cost model from real workloads

Before comparing technologies, characterize the workload:

- Average and peak requests per second.
- Average internal requests/service calls per business transaction.
- Average and p95/p99 payload sizes.
- Number of messages produced per transaction.
- Daily/monthly rate of new data growth.
- Number of consumers and how many times each message is read.
- Retention for databases, brokers, logs, and backups.
- Number of replicas, deployment zones, and geographic distance.
- SLOs for latency, availability, and RPO/RTO.
- Cache hit ratios, compression, retries, and duplicate deliveries.

A general model:

~~~text
Total Cost
  = Compute
  + Network
  + Broker
  + Primary Storage
  + Replication
  + Backup / Archive
  + Observability
  + Operational Overhead
  + Risk Allowance
~~~

For a concrete workload, build a table:

| Input | Unit | Illustrative example |
|---|---|---:|
| API requests | requests/day | 10,000,000 |
| Average network payload | KB/request | 12 |
| Internal service hops | calls/request | 4 |
| Events produced | events/order | 6 |
| Average event size | KB/event | 3 |
| Broker retention | days | 7 |
| Replication factor | copies | 3 |
| New persistent data | GB/day | 80 |
| Backup retention | days | 30 |
| Read replicas | count | 2 |

These numbers only illustrate how to structure a model. Do not use them as default sizing. Measure from production telemetry, load tests, or grounded forecasts.

**A good model explicitly states assumptions, units, measurement windows, and billing scope.** For example, decimal GB differs from binary GiB; some providers bill egress per GB, while others bill by tier or request.

## 4. Network costs: bytes are only part of the story

Network costs can include:

- Data transfer out to the Internet.
- Transfer between availability zones.
- Transfer between regions.
- Transfer between cloud accounts/projects or across cloud providers.
- Traffic through NAT gateways, firewalls, proxies, and load balancers.
- Public IPv4 addresses, bandwidth reservations, or dedicated connectivity.
- CDN requests, cache fills, and origin fetches.
- Cross-region replication and backup transfers.
- Traffic to observability vendors or SaaS APIs.

**There is no single universal price table across all clouds and regions.** Rates depend on provider, source/destination locations, service type, tier, contracts, and timing. Cost models should pull real rates from the applicable billing catalog/contract.

### 4.1. Ingress and egress

Cloud providers may charge differently—or nothing—for inbound traffic, internal traffic, and outbound Internet traffic. Never assume every direction is free.

Example:

~~~text
Internet user
    |
    | request ingress
    v
Cloud load balancer
    |
    | internal traffic
    v
Application
    |
    | response egress
    v
Internet user
~~~

A large response can cost far more in egress than the incoming request. A service calling a SaaS API can incur egress fees on total outbound bytes in addition to the vendor's API fees.

**Measure both directions** and separate by destination class: Internet, same-zone, cross-zone, cross-region, private endpoint, and third-party.

### 4.2. Cross-zone traffic

If an Order Pod runs in zone A while a Payment Pod, database, or broker leader sits in zone B, each request may traverse cross-zone networking.

~~~text
Zone A                       Zone B
Order Pod  ----------------> Payment Pod
           cross-zone bytes
Order Pod  ----------------> DB endpoint
           cross-zone bytes
~~~

Cross-zone traffic can increase latency and transfer fees depending on provider policy. Yet placing every component in a single zone to avoid fees creates a single-zone failure domain.

Balance:

- Availability and zone-loss tolerance.
- Latency between services.
- Data transfer charges.
- Placement of replicas, partitions, and database leaders.
- Failover capability when a zone is lost.
- Topology spread and workload locality.

**Never sacrifice HA solely to eliminate cross-zone cost** if the SLO requires zone-failure resilience. You can optimize placement to reduce routine traffic while still maintaining sufficient redundancy.

### 4.3. Cross-region traffic

Cross-region transfer generally carries higher cost and latency than intra-region traffic. Sources include:

- Active-active service calls across regions.
- Database replication/WAL shipping.
- Kafka MirrorMaker or broker replication.
- Backups and object replication.
- Centralized logs/traces.
- Client requests routed to a distant region.

An active-active architecture can lower latency for global users, but it increases replication traffic, conflict resolution, and data costs. Active-passive can be cheaper, though failover may be slower or RPO higher.

Evaluate using **total cross-region bytes, replication lag, failover time, and cost per successful transaction**, not just bytes on a single link.

## 5. Estimating network transfer

A rough calculation:

~~~text
Transfer per day
  = requests per day
    × average payload bytes
    × network hops included in the billing scope
~~~

Example: 10 million responses/day at an average of 12 KB:

~~~text
10,000,000 × 12 KB
= 120,000,000 KB
≈ 120 GB/day (decimal units)
≈ 3,600 GB/month assuming 30 days
~~~

This is a **simple estimate for one payload stream**. Do not blindly multiply by hop count: some hops sit within a zone/path not billed like Internet egress, and some payloads are compressed or cached. Conversely, retries, replication, sidecar proxies, telemetry, and multiple consumers can make actual total bytes much higher.

To estimate the bill:

1. Identify which bytes fall under billable transfer categories.
2. Separate ingress, Internet egress, same-zone, cross-zone, and cross-region.
3. Calculate effective payload size after compression.
4. Add retries, replication, and fan-out.
5. Apply free tiers/tiered pricing/committed discounts per contract.
6. Reconcile against billing exports after deployment.

Do not rely on a single **network bytes per request** figure when one request triggers many downstream calls or payloads vary widely.

## 6. NAT Gateways and traffic paths

Some architectures route outbound traffic from multiple private subnets through a NAT gateway:

~~~text
Private application Pods
       |
       v
Private subnet route
       |
       v
NAT Gateway
       |
       v
Internet / External API
~~~

Costs can stem from the number of running NAT gateways, bytes processed, public IPs, and provider data transfers. A centralized NAT can become a bottleneck or failure concentration point if not designed for HA.

Optimizations:

- Use private endpoints for cloud services where cost, security, and routing are favorable.
- Place workloads appropriately by zone to avoid hairpinning through NAT in another zone.
- Keep internal service traffic from routing out over the public Internet.
- Verify endpoint policies, DNS, and route tables when adopting private connectivity.
- Restrict unnecessary egress and eliminate redundant calls.
- Monitor bytes processed, connection errors, port exhaustion, and per-destination traffic.

**Private endpoints are not automatically cheaper than NAT.** Compare hourly endpoint fees, data processing fees, network paths, and operational overhead for each specific service.

## 7. Load balancers, proxies, and service meshes

Every intermediate layer can introduce cost:

- Load balancer hourly/LCU fees or per-request/byte charges.
- API Gateway request counts, policy execution, and data transfer.
- Sidecar proxy CPU/RAM and extra network hops.
- Service mesh control plane, telemetry, and certificate rotation.
- WAF inspection, TLS termination, and logging.
- Ingress controller replicas and egress gateways.

A service mesh brings mTLS, identity-based policies, retries/timeouts, and telemetry, at the price of CPU, memory, latency, and data volume overhead. For very high-traffic services, small per-request overhead can become significant cost.

Before adopting, measure:

- Proxy CPU/memory per Pod.
- Bytes/request and network hop count.
- p50/p95/p99 latency with and without proxies.
- Telemetry generated per request.
- Control plane and data plane costs.
- Fraction of mesh features actually used.

Do not rip out a mesh solely for its overhead if it satisfies critical security/operability requirements. Compare **incremental cost against gained capability and reduced risk**.

## 8. How CDNs and caches lower origin costs

A CDN caches content near users and reduces how often the origin must serve identical payloads.

~~~text
User
  |
  v
CDN edge
  |
  +-- Cache hit --> Return object
  |
  +-- Cache miss --> Origin storage / application
                         |
                         v
                    Cache fill
~~~

CDNs can reduce:

- Origin egress.
- Origin compute for static or cacheable content.
- User latency.
- Database load when caching the right data.
- Bandwidth for repeated assets.

Yet they also bring costs:

- CDN requests and data transfer.
- Cache invalidation/purging.
- Origin fetches and cache misses.
- Cache key complexity.
- Security controls, signed URLs/cookies, and WAF.
- Stale content or data leakage if cache policies are wrong.

Never cache user- or tenant-specific data without proper cache key scoping. A cross-tenant cache hit is a security bug, no matter how low the bill is.

Measure **cache hit ratio**, origin bytes, invalidation count, stale response incidents, and cost per delivered GB. A high cache hit ratio does not prove value if objects are tiny or origin costs are negligible.

## 9. Message brokers: cost is more than message count

Kafka, RabbitMQ, cloud queues, and streaming platforms price differently. Common cost drivers include:

- Number of messages or requests.
- Total bytes produced/consumed.
- Number of partitions, queues, topics, and connections.
- Broker nodes, CPU, memory, disk, and IOPS.
- Replication factor and cross-zone/region replication.
- Retention, compaction, and segment overhead.
- Consumer count and consumer lag.
- Data transfer to consumers/connectors/analytics.
- Schema registry, connector runtimes, and managed control planes.

A small message fanned out to many topics/consumers or retained for a long time can cost more than a large message read once.

### 9.1. Estimating broker storage

An approximate model for retained logs:

~~~text
Logical retained bytes
  = incoming bytes per second
    × retention seconds

Physical broker storage
  ≈ logical retained bytes
    × replication factor
    × overhead factor
~~~

Example: a topic receives 2 MB/s, retained for 7 days, with replication factor 3:

~~~text
2 MB/s × 86,400 × 7
= 1,209,600 MB
≈ 1.21 TB logical (decimal)

Physical copies at RF=3
≈ 3.63 TB before additional overhead
~~~

This is an estimate for capacity planning, not an exact billing figure. You must still account for segment/index overhead, compression, compaction, retention cleanup delays, broker filesystem headroom, and provider-specific storage accounting.

**Replication factor 3 does not automatically mean three independent regions or three distinct failure domains.** Verify rack/zone awareness and broker placement.

### 9.2. Partitions carry operational cost

Adding partitions can increase parallelism and throughput, yet also increases:

- Metadata and leader/replica management.
- File handles, segment counts, and recovery work.
- Consumer assignment/rebalance overhead.
- Network replication streams.
- Operational complexity and failover duration.
- Risk of skew if key distribution is uneven.

Do not create thousands of partitions just to accommodate many consumers. Base partition counts on throughput, parallelism, ordering requirements, broker capacity, and growth plans.

### 9.3. Retention and compaction

Time-based retention keeps events for a fixed window; compaction retains the latest value per key according to broker semantics. The two policies serve different purposes.

- Event histories used for audit/replay may require sufficiently long retention.
- Topics representing current state can suit log compaction if semantics allow.
- Tombstones must be retained long enough for consumers to observe deletions.
- Short retention cuts storage but shrinks replay/recovery windows.
- Long retention increases storage, replication, and backup/restore effort.

**Never shorten retention purely to trim the bill before verifying downstream consumers have processed the data or have another recovery source.**

## 10. Message fan-out and read amplification

One event can be read by multiple consumer groups:

~~~text
OrderConfirmed topic
       |
       +--> Inventory consumer group
       +--> Notification consumer group
       +--> Analytics consumer group
       +--> Fraud consumer group
       +--> Search indexing consumer group
~~~

In Kafka, each consumer group typically reads the log independently, so an event can be transferred and processed multiple times across groups. Broker storage does not necessarily multiply per group, yet networking, consumer compute, and downstream writes can grow.

Measure:

- Bytes produced.
- Bytes fetched per consumer group.
- Successful processing counts and retries.
- Consumer lag and reprocessing volume.
- Sink writes generated.
- Connector/egress costs if consumers live in another region.

If a consumer needs only part of a payload, consider bounded-context events or a dedicated projection, while avoiding excessive duplicate topics/events that inflate schema and governance overhead.

## 11. Message size, compression, and batch size

Large messages increase network, broker storage, replication, memory, and latency. Optimizations include:

- Avoid embedding large files in events; store objects in object storage and pass a securely scoped reference.
- Include only fields consumers need, without stripping essential semantics.
- Compress when CPU overhead is smaller than network/storage savings.
- Batch producers/consumers in line with throughput and latency SLOs.
- Enforce payload size limits and reject messages violating contracts.
- Use compact schemas and avoid repeating unnecessary metadata.
- Set max in-flight/prefetch limits to prevent excessive RAM buffering.

Compression carries trade-offs: higher CPU usage, data-dependent compression ratios, and potentially higher batch latency. For already compressed data like JPEG/ZIP, gains may be minimal.

**Measure actual compressed bytes** rather than applying a fixed compression ratio across every topic.

## 12. Consumer lag: the cost of backlog

When producers outpace consumers, a backlog builds:

~~~text
Producer rate: 20,000 events/s
Consumer rate: 15,000 events/s
Net backlog growth: 5,000 events/s
~~~

Without intervention, the backlog grows by 300,000 events per minute. Consequences:

- Retained storage and broker disk pressure rise.
- Consumer recovery/replay takes longer.
- Downstream data becomes stale.
- Scaling consumers up can overload downstream DBs/APIs.
- Old jobs may lose business value while still consuming resources.

Optimization is not just adding consumers. Identify whether the bottleneck lies in broker fetch, deserialization, CPU, DB writes, external APIs, partition skew, or rate limits.

A sound policy can combine bounded consumer concurrency, backpressure, batch sizing, pause/resume, DLQs, and expiry policies for obsolete events. Never drop financial/critical events solely due to high lag; follow data contracts and business policy.

## 13. Brokers and choosing queues vs. streams

| Need | Suitable option | Trade-offs |
|---|---|---|
| Simple work queue, ack/retry | Managed queue or RabbitMQ | Differences in visibility/ordering/throughput |
| Event log, replay, multiple consumers | Kafka or managed streaming | Partitions, retention, operations |
| Pub/sub notifications | Managed pub/sub | Delivery semantics, ordering, egress |
| Delayed/scheduled jobs | Queue with delay or scheduler | Timing accuracy, duplicate handling |
| Event sourcing | Append-only event store/log | Schema evolution, replay, and query complexity |

Do not pick Kafka solely because the system uses microservices. If you only need a small job queue, a managed queue can reduce operational overhead. Conversely, if you need long replay, multiple consumer groups, and high throughput, a simple queue may fall short.

Compare on:

- Delivery semantics, ordering, and durability.
- Throughput and message size.
- Retention/replay.
- Replication/failure domains.
- Consumer concurrency and lag behavior.
- Security, tenancy, and auditing.
- Cost model and team expertise.
- Backup/restore and DR strategy.

## 14. Storage: GB-month is not the whole cost

Storage costs can include:

- Provisioned or consumed capacity.
- Provisioned IOPS and throughput.
- Read/write requests.
- Snapshot storage and incremental changed blocks.
- Backup retention.
- Cross-region replication.
- Retrieval fees and early deletion fees.
- Metadata/index overhead.
- Encryption/KMS operations.
- Data transfer when reading or exporting data.
- Operational costs of storage classes and lifecycle rules.

A volume with low GB-month pricing but expensive IOPS can become a major expense. A cheap archive taking hours to retrieve may fail low-RTO requirements.

**Separate storage capacity from performance capacity.** Capacity alone is insufficient to select a storage class.

## 15. Storage tiers: hot, warm, cold, and archive

| Tier | Purpose | Trade-off profile |
|---|---|---|
| **Hot** | Frequently queried/transactional data | Low latency, high IOPS, typically higher cost |
| **Warm** | Less frequently accessed, still needs reasonable query speed | Lower cost, potentially reduced performance |
| **Cold** | Rarely read data, delays tolerated | Retrieval delays/fees, operational restrictions |
| **Archive** | Long-term retention, compliance/forensics | Lower storage cost, much slower recovery |

Example lifecycle policy:

~~~text
New transaction data
        |
        v
Hot storage
        |
        | after 30 days (example)
        v
Warm storage
        |
        | after 180 days (example)
        v
Archive / immutable retention
        |
        | after policy expiry
        v
Approved deletion
~~~

The 30/180-day thresholds are purely examples. Base them on access patterns, legal retention, data classification, backup policies, and RTO.

Do not archive data before knowing how far back the system must query history. A support API needing 5 years of invoices cannot assume archived data responds like a hot table.

## 16. Database storage and index overhead

Database footprint includes:

- Table data.
- Indexes.
- Transaction logs/WAL/binlogs.
- Temporary files and sort/hash spills.
- MVCC dead tuples or engine-dependent fragmentation.
- Replicas and snapshots.
- Full/incremental/log backups.
- Metadata/catalog and system overhead.

Indexes speed up queries but consume storage and slow down writes/maintenance. Rarely used indexes can inflate backup, replication, and cache pressure without delivering value.

Measure:

- Table/index sizes by dataset.
- Index hits/usage and query plans.
- Engine-specific bloat/dead tuples.
- Write amplification.
- WAL/binlog generation rate.
- Vacuum/compaction/maintenance cost.
- Storage IOPS/latency and connection saturation.

Do not drop an index just because it had few hits during one week if seasonal or rare-but-critical queries depend on it. Analyze the full workload horizon and test first.

## 17. Snapshots and backup storage

Snapshots can shorten copy creation or support environment cloning, yet still carry costs:

- Snapshot metadata and changed blocks.
- Snapshot retention.
- Cross-region copies.
- Restore/clone operations.
- Performance impact if the provider exhibits copy behavior effects.
- Orphan snapshots lacking owners.
- Data growth when multiple snapshots pin old blocks.

An incremental snapshot does not necessarily bill changed blocks identically across all providers; verify billing semantics. Deleting old snapshots also requires understanding dependency chains or snapshot lineage.

**Backups and snapshots require owners, retention rules, recovery tests, and deletion policies.** Never let snapshots accumulate indefinitely simply because no one knows whether they are still needed.

## 18. Replication: the cost of durability and recovery

Replication creates extra copies of data to boost availability, read capacity, or geographic reach. Models include:

- **Synchronous replication:** commits wait for replica acknowledgment per engine semantics, reducing certain forms of data loss at the expense of higher latency and coupling to replica availability.
- **Asynchronous replication:** primary does not wait for replicas; lower latency, but introduces replication lag and potential loss of unshipped data in a disaster.
- **Semi-synchronous/quorum:** trade-offs defined by the specific mechanism.
- **Multi-region replication:** improves geographic resilience while adding transfer, conflict, and failover complexity.
- **Read replicas:** offload reads, though data may be stale.

~~~text
Primary DB
   |
   +---- synchronous replica (same failure domain policy)
   |
   +---- asynchronous replica (another zone)
   |
   +---- backup/PITR archive (separate account/region)
~~~

Do not equate a **replica** with a **backup**. Accidental deletion, logical corruption, or ransomware can propagate to replicas. You need independent historical/immutable backups or PITR.

## 19. Replication factor and physical cost

If a dataset has logical size S and replication factor R:

~~~text
Approximate replicated capacity = S × R
~~~

For example, 4 TB of logical data at replication factor 3 may require roughly 12 TB of raw capacity before overhead. Actual billing also depends on compression, storage engine, reserved capacity, erasure coding, snapshots, and provider pricing.

Higher replication factors can increase:

- Storage capacity.
- Network replication bytes.
- Write amplification.
- Recovery/rebalance traffic.
- Broker/database CPU and I/O.
- Operational complexity.

In exchange, durability/availability or read throughput can improve depending on topology. Choose the factor based on failure model, durability target, and technology; do not assume RF=3 is always right.

**Three replicas on the same host or in the same failure domain do not provide the fault tolerance of three copies across independent failure domains.**

## 20. Read replicas and consistency trade-offs

Read replicas can offload queries from the primary and place data closer to users. However, async replication introduces **staleness**:

~~~text
Write: Order status = CONFIRMED on primary
                 |
                 | replication lag
                 v
Read replica still shows PENDING
~~~

If an API needs read-your-writes, you can:

- Read from the primary right after writing.
- Use a session consistency token/version.
- Wait for the replica to catch up within a bound.
- Route critical queries to the primary.
- Design command responses to return the newly committed state rather than re-reading a replica.

Do not send every read to the primary just to avoid staleness when most use cases tolerate eventual consistency. Conversely, do not use stale replicas for payment/authorization decisions where business rules require fresh state.

Read replicas carry compute/storage/network costs and can increase cross-zone/region transfer charges. Weigh replica cost against saved primary capacity and latency gains.

## 21. Data locality: placing compute close to data

A service querying a database across regions can incur:

- High latency.
- Transfer costs.
- Longer-held connections.
- Increased retries/timeouts.
- Dependence on long network paths.
- Availability impacts during inter-region link issues.

Data locality cuts transfer and latency, though it can lead to more data copies or harder load balancing. A guiding principle:

**Place compute near the data it accesses frequently; replicate data only when read, availability, or latency needs are clear.**

Do not create global replicas for every table just because you want "fast access everywhere." Check which data is permitted in which regions, freshness needs, conflicts, privacy, and synchronization costs.

## 22. Replication and data consistency

Three questions must be answered:

1. **Durability:** Once a write is acknowledged, which copies hold the data durably?
2. **Consistency:** Which readers can see that write, and when?
3. **Availability:** When a replica or network partition fails, under what policy does the system keep reading/writing?

No single choice optimizes everything. Synchronous replication can raise commit latency and reduce write availability if a quorum/replica is unreachable. Asynchronous replication boosts responsiveness while accepting lag and a data-loss window if the primary fails.

Concepts like strong consistency, eventual consistency, read-your-writes, and causal consistency must be tied to **specific operations**, not applied vaguely to an entire system.

For example:

- Payment ledgers may require strong commit semantics and auditing.
- Search indexes can tolerate a few seconds of eventual consistency.
- Product catalog caches can tolerate staleness within an accepted window.
- Inventory reservations need atomicity/locking or a clear allocation policy to prevent overselling.

## 23. Multi-region active-active: sharply higher cost and complexity

~~~text
Region A                         Region B
API + DB                         API + DB
   |                                |
   +---------- replication ---------+
   |                                |
   +---------- conflict resolution -+
~~~

Active-active can improve global latency and availability, but requires solving:

- Concurrent writes to the same record.
- Conflict resolution and ordering.
- Unique ID generation.
- Cross-region replication lag.
- Data residency.
- Split-brain and network partitions.
- Per-region quotas and provider capacity.
- Failback and reconciliation.
- Double processing/side effects.
- Continuous transfer and compute costs across multiple regions.

If data requires single-writer semantics, active-passive or regional ownership can be far simpler. Active-active is not automatically better simply because multiple regions exist.

**Do not deploy active-active just to save a few GB of egress** if consistency and operational costs outweigh the gains.

## 24. Event sourcing and replicated data

Event sourcing stores an event log as the historical source of truth; read models/projections are built via replay.

Costs:

- Event log storage and retention.
- Multiple projection databases/indexes.
- Consumer compute to build/rebuild projections.
- Replay traffic and rebuild duration.
- Schema evolution/upcasting.
- Log backups and snapshots of aggregate state.
- Observability for lag and projection correctness.

Advantages include auditability/history and the ability to regenerate read models when complete source events exist. However, an event log is not free and does not automatically solve querying/reporting. Many systems only need transactional outbox + event broker with simple snapshots/read models, rather than full event sourcing.

Retain long event histories only when audit, temporal reconstruction, or clear business value justifies it; pair this with retention/archival and privacy policies.

## 25. Data duplication: when should data be copied?

A data copy may be created to:

- Reduce read latency.
- Offload the primary database.
- Serve search/analytics.
- Separate operational and analytical workloads.
- Bring data closer to regional users.
- Improve availability or support DR.

Yet every copy brings:

- Storage and replication transfer.
- Consumer/ETL compute.
- Schema evolution and contract management.
- Freshness lag and stale reads.
- Reconciliation, backfills, and data quality monitoring.
- Separate backup/retention.
- Security/privacy access controls.
- Deletion propagation and access rights enforcement.
- Incident cost when copies diverge.

**A copy only has value if it has clear consumers, SLOs, and an owner.** Unused, unchecked, unowned copies are pure cost and risk.

### 25.1. Materialized views and search indexes

Materialized views and search indexes are derived data. They can be rebuilt from the source if:

- The source is complete.
- Transformations are deterministic/versioned.
- Replay throughput meets RTO.
- Older schemas and mappings remain compatible.
- Rebuilding does not overload the source.

If a rebuild takes 3 days while RTO is 2 hours, that derived dataset effectively needs snapshots/backups or a warm replica. The decision rests on **the cost of keeping a copy versus the cost and time to rebuild it**.

## 26. Observability storage and network costs

Logs, metrics, and traces can be among the largest consumers of data:

~~~text
Service instrumentation
      |
      +--> Logs
      +--> Metrics
      +--> Traces
               |
               v
        Collector / Gateway
               |
               v
       Observability backend
               |
               v
        Query, retention, export
~~~

Costs include:

- Ingestion bytes/events.
- Metric cardinality and series count.
- Trace spans per request and sampling.
- Indexing/query compute.
- Retention and archiving.
- Cross-region export or SaaS egress.
- Replication/HA of the observability backend.

Responsible optimization:

- Use structured logs and sensible log levels.
- Avoid logging large payloads or unnecessary PII.
- Avoid unbounded metric label cardinality.
- Sample traces for diagnostic goals; ensure SLIs/error rates are not inferred from biased samples.
- Apply retention tiers based on need.
- Aggregate metrics near the source when raw high-cardinality data is unnecessary.
- Alert when collectors drop telemetry rather than dropping volume silently.

Never cut mandatory audit/security logs to trim telemetry bills. Distinguish observability sampling from audit retention requirements.

## 27. Cost per transaction and unit economics

A useful metric is **cost per successful business transaction**:

~~~text
Cost per successful order
  = total attributable infrastructure cost
    / successful orders
~~~

It can be decomposed into:

~~~text
Order cost
  = API compute
  + network transfer
  + database read/write
  + broker production/consumption
  + storage growth
  + replication/backup share
  + observability share
~~~

Allocation requires care: a broker topic may serve multiple domains; a shared database may hold multiple datasets. Use cost allocation tags, namespaces, workload identities, topic ownership, database schemas, or usage telemetry.

Do not split cluster bills evenly across all services when traffic and resource usage differ. Equally, do not build an overly complex chargeback system whose operational cost exceeds its value.

**Unit economics answers whether an architectural change raises or lowers cost per order**, even when the total bill grows alongside order volume.

## 28. FinOps: tying costs to owners and workloads

A governance model:

- **Cloud/platform team:** provides billing exports, pricing, tags, and dashboards.
- **Service owner:** understands workloads, optimizes code, requests, network calls, and data retention.
- **Finance/FinOps:** defines allocation, budgets, forecasts, and anomaly reviews.
- **Architecture:** evaluates trade-offs in replication, brokers, storage, or topology.
- **Security/compliance:** ensures optimizations do not break retention, privacy, encryption, or resilience.

Practices:

1. Tag resources by service, domain, environment, owner, and cost center.
2. Enforce naming conventions for buckets, topics, volumes, and clusters.
3. Track idle/unattached resources, orphan snapshots, and old disks.
4. Set budgets/alerts by workload and environment.
5. Compare forecasts with actual billing.
6. Record cost changes in ADRs when impact is significant.
7. Include cost/performance measurements in load tests.
8. Periodically review retention and replication.
9. Build dashboards for cost per transaction and cost per GB/event.
10. Never delete production resources just for missing tags; run inventory and owner resolution.

**Cost allocation is not a tool to punish teams.** It reveals consumption drivers and supports data-driven architectural decisions.

## 29. Example: comparing two ways to store events

Suppose a system emits 100 million events/month, averaging 2 KB per event, serving three consumer groups.

### Option A — Keep 30-day broker retention

- Broker retains events long enough for consumers to replay.
- Storage multiplies by replication factor.
- Consumer groups read independently.
- Simpler operations for replays within the retention window.
- Retention and replication incur ongoing costs.

### Option B — Short broker retention, archive raw events to object storage

- Broker retains a few days for streaming.
- Raw events are archived by partition/time.
- Historical replay requires an import/backfill job.
- Archive storage can be cheaper, though retrieval/processing is slower.
- Requires schema versions, manifests, checksums, and restore tooling.
- Adds connector/ETL compute and egress during replay.

Comparison:

| Criterion | Long broker retention | Short broker + object archive |
|---|---|---|
| Near-real-time replay | Convenient | Requires loading from archive |
| Hot storage | Higher | Lower |
| Archive cost | Minimal/not separate | Present |
| Projection rebuild RTO | Often faster | Depends on retrieval/import |
| Complexity | Lower if broker is well managed | Higher, requires archive pipeline |
| Data governance | Broker retention policy | Additional lifecycle/manifest/privacy |

There is no default answer. If instant multi-month replay is required, cold archives may miss RTO. If historical replay is rare, keeping everything on the broker may be wasteful.

## 30. Example: choosing read replica count for a database

Suppose a primary DB handles 70% reads and 30% writes. Analytical queries are driving up OLTP latency.

Options:

1. Optimize queries/indexes and caching first.
2. Offload analytics to a warehouse or dedicated read replica.
3. Add a read replica aligned with region/zone topology.
4. Add a replica closer to users if demand and consistency policies warrant it.
5. Create a dedicated projection if query shapes differ sharply from the transactional model.

Each replica adds compute/storage/transfer cost and replication lag. If 90% of reads can safely be cached for 60 seconds, a cache may be cheaper than a third replica. If reads require strong consistency, stale caches/replicas may not fit.

Evaluate:

- Read QPS actually shifted off the primary.
- Reduction in primary CPU/IOPS.
- Replica lag and stale-read incidents.
- Cross-zone/region bytes.
- Monthly replica cost.
- Impact on failover and recovery.
- Cache invalidation/consistency cost if caching is used.

**Do not add a replica if queries remain bottlenecked by locks, missing indexes, or a hot partition.** Find the bottleneck first.

## 31. Example: calculating new data growth and retention costs

Suppose an application generates 80 GB of new data per day, kept hot for 30 days, warm for the next 90 days, and archived for 2 years. Ignoring compression, indexes, and replication:

~~~text
Hot capacity ≈ 80 GB/day × 30 days = 2.4 TB
Warm capacity ≈ 80 GB/day × 90 days = 7.2 TB
Archive capacity ≈ 80 GB/day × 730 days = 58.4 TB
~~~

Total logical data approaches 68 TB assuming steady growth and retention without deletion. With a replication factor of 2 in the hot tier, snapshots, indexes, and backups, physical/billable capacity can be substantially larger.

In practice, account for:

- Non-uniform daily data growth.
- Compression ratios by data type.
- Index/table overhead.
- Retention expiry and legal holds.
- Incremental snapshot behavior.
- Replication copies and cross-region transfers.
- Archive retrieval volume.
- Data deletion and compaction.
- Storage minimum billing/early deletion terms.

**Retention is an architectural and governance decision**, not merely a number in a lifecycle rule.

## 32. Cost optimization must not break consistency or security

Seemingly attractive but risky cost cuts:

- Lowering replication factors, degrading durability/availability.
- Shortening retention, losing replay and audit capability.
- Aggressive caching causing stale reads or cross-tenant leakage.
- Packing every service onto one broker/DB to reduce cluster count while enlarging blast radius.
- Turning off TLS to save CPU/bytes while breaking trust boundaries.
- Stripping logs so severely that incidents become impossible to investigate.
- Using a single region to save egress while failing DR requirements.
- Compressing or making incompatible schema changes that cause consumers to lose data.

Every optimization needs **guardrails**:

1. SLOs still pass.
2. RPO/RTO stay within commitments.
3. Data contracts and event replay remain functional.
4. Security/privacy controls are not weakened.
5. Monitoring and rollback are in place.
6. Ownership and before/after evidence exist.

**Good cost optimization eliminates waste while preserving the system properties that must be protected.**

## 33. Network optimization: reducing bytes and hops safely

Measures:

- **Payload minimization:** send only fields consumers need.
- **Compression:** reduce bytes when the CPU trade-off pays off.
- **Batching:** group operations to amortize per-request overhead.
- **Connection reuse:** avoid unnecessary TLS handshakes/connection churn.
- **Locality-aware routing:** place services near frequently used dependencies.
- **CDN/cache:** cut origin fetches for eligible data.
- **Private endpoints:** optimize routes and trust boundaries when beneficial.
- **Avoid chatty APIs:** replace many tiny calls with use-case-aligned APIs.
- **Async events:** reduce synchronous coupling, while accounting for broker/consumer costs.
- **Avoid duplicate telemetry:** avoid exporting the same logs/spans through multiple redundant pipelines.

Measure before and after:

- Bytes per transaction.
- Cross-zone/cross-region bytes.
- Request count and network hops.
- p95/p99 latency.
- Compression/proxy CPU overhead.
- Error/retry rates.
- Cost per successful operation.

Do not cram huge amounts of data into one giant response just to reduce call counts; oversized payloads increase memory, latency, egress, and retry costs.

## 34. Broker optimization: retention, partitions, and consumers

- Delete unowned topics/queues after checking consumers and retention obligations.
- Tune retention to replay/DR requirements.
- Apply compression/batching matching payload and latency profiles.
- Size partition counts to real parallelism.
- Avoid key skew that creates hot partitions.
- Cap message sizes and offload binary blobs to object storage.
- Consolidate duplicate consumer groups building identical projections.
- Monitor consumer lag and fix root causes instead of scaling blindly.
- Optimize batch writes to databases.
- Enforce DLQ policies so poison messages do not loop indefinitely.
- Review replication factors against failure domains and durability SLOs.
- Plan capacity for rebalances/replays, not just steady state.

**Never lower replication or retention on critical topics without verifying backup/replay paths.**

## 35. Storage optimization: lifecycle, compression, and data models

- Purge temporary/derived data under owner-backed policies.
- Archive infrequently accessed data.
- Apply suitable compression and measure CPU/latency.
- Remove redundant indexes; check query plans before dropping.
- Partition large tables by query pattern and retention.
- Pick appropriate block/object sizes to avoid excessive tiny objects.
- Use columnar formats for analytical workloads where suitable.
- Avoid storing the same large payload across multiple systems when an immutable reference works.
- Deduplicate where semantics permit.
- Define separate retention for WAL/binlogs, snapshots, and backups.
- Track orphan volumes, unattached disks, and unowned snapshots.
- Exempt audit/financial data from routine cost-cutting deletions.

Object references require access control, checksums, versioning, and retention. Using a public URL instead of copying a file is not a safe optimization for sensitive documents.

## 36. Replication optimization: replicate only what is needed

Questions before replicating:

- Is the copy for read throughput, lower latency, or DR?
- Can it be rebuilt from the source, or must snapshots be retained?
- Which data needs immediate synchronization versus eventual consistency?
- Can a smaller projection be replicated instead of the entire database?
- Can only required fields be replicated under privacy policy?
- Can replicas stay within a region/zone topology that cuts transfer while meeting failure objectives?
- Can immutable backups replace an active replica if a longer RTO is acceptable?
- During failover, who holds write authority and how is the old primary fenced?
- How is replication lag alerted relative to RPO?
- Are reconciliation and conflict-resolution costs included?

**Replicating less is not automatically better.** Retain enough data to recover and serve committed user-facing workflows.

## 37. Capacity planning and headroom

Minimizing cost at average load can leave the system unable to survive peaks. Forecast:

- Average, peak, and burst traffic.
- Monthly/quarterly growth rates.
- Seasonality/campaign spikes.
- Failure scenarios: how much load survivors must carry if a zone/replica drops.
- Replay/backfill/restore workloads running concurrently with production.
- Broker rebalances and database failovers.
- Storage headroom for compaction, WAL, and snapshots.
- Network bandwidth during replication catch-up.

A system running at 80% normal utilization that needs 2x capacity when a zone drops must either pay for headroom or accept degraded service. This is an approved **availability-vs.-cost trade-off**, not default waste.

## 38. FinOps dashboards and allocation metrics

Metrics to track per service/domain/environment:

~~~text
network_egress_bytes_total
network_cross_zone_bytes_total
network_cross_region_bytes_total
nat_bytes_processed_total
cdn_cache_hit_ratio
broker_bytes_in_total
broker_bytes_out_total
broker_retained_bytes
broker_consumer_lag
storage_logical_bytes
storage_billable_bytes
storage_read_iops
storage_write_iops
replication_lag_seconds
replication_bytes_total
backup_retained_bytes
cost_per_successful_transaction
~~~

These are illustrative metric names; several figures must come from cloud billing exports/provider APIs rather than application instrumentation. Billing is the authoritative cost record; runtime telemetry explains why costs move.

Dashboards should cover:

- Cost by service/team/environment.
- Cost by resource type/provider/region.
- Cost per successful order/payment/report.
- Unit cost trends alongside traffic growth.
- Unallocated/shared costs.
- Idle and orphaned resources.
- Forecast vs. actual.
- Top cost anomalies.
- Data transfer paths and storage growth.
- Replication/backup costs paired with SLOs.

Do not confuse **estimated cost telemetry** with provider-confirmed invoices; display sources and update lag clearly.

## 39. Anomaly detection and budgets

A bill spike can stem from legitimate traffic growth, retry storms, bugs producing duplicate messages, log-level changes, or unexpected data egress.

Procedure:

1. Detect increases above baseline/budget.
2. Break down by service, resource, region, account, and time.
3. Correlate with deployment/config/traffic changes.
4. Identify the new source of bytes/requests/storage.
5. Confirm whether it is valid workload or a defect.
6. Estimate impact before throttling or rolling back.
7. Make changes only with clear owners and risk controls.
8. Record savings and SLO impact.

Budgets should define **warnings and action policies**. Never automatically shut down production databases or delete backups when a budget threshold is crossed. A budget alert is a signal to investigate, not authorization to destroy resources.

## 40. ADR for a cost-impacting decision

An Architecture Decision Record should capture:

~~~text
Title: Keep 30-day broker retention or archive after 3 days

Context:
- 30-day replay currently used by reporting rebuilds.
- Broker storage and replication costs are rising.
- Finance requires recoverability for settlement events.

Options:
A. Keep 30 days on broker.
B. Keep 3 days on broker and archive raw events to object storage.
C. Keep 7 days plus a separate immutable event archive.

Decision:
- Chosen option and why.

Cost model:
- Broker storage, replication, archive, retrieval, compute, egress.
- Cost per month and per replay exercise.

Operational impact:
- Replay RTO, data validation, schema availability, owner.

Risks:
- Archive gap, restore tooling, permissions, provider lock-in.

Guardrails:
- RPO/RTO, checksums, reconciliation, alert thresholds.

Review date:
- When workload or pricing assumptions should be revisited.
~~~

An ADR prevents decisions from degrading into "pick the cheapest service" without context. Because provider pricing changes, record the date and source of pricing assumptions.

## 41. Vendor pricing and cloud lock-in

Managed services reduce operational overhead but may tie you to specific pricing models, APIs, and network topologies.

Evaluate:

- Regional compute/storage/network pricing.
- Request, IOPS, throughput, egress, and retrieval fees.
- Minimum commitments/reserved capacity.
- Managed control plane and support tiers.
- Data export/migration costs.
- API limits and quotas.
- Encryption/KMS dependencies.
- Backup export formats and ability to restore elsewhere.
- Staffing/operations cost if self-managed.
- Cost of downtime or migration.

**Never assume self-hosting is always cheaper than managed services.** Add engineering time, upgrades, on-call, capacity reserves, hardware failures, and support.

Equally, never assume managed services have zero lock-in. Assess practical portability, especially for large datasets and proprietary services.

## 42. Comparing managed brokers and self-managed brokers

| Criterion | Managed broker | Self-managed |
|---|---|---|
| Provision/upgrade | Provider handles much of the work | Team bears primary responsibility |
| Compute/storage | Per service pricing model | Dedicated VMs/nodes/disks/network |
| Replication/HA | Per capability/tier | Team designs and operates |
| Monitoring | Built-in to varying degrees | Self-deployed and maintained |
| Scaling | Per quota/plan/provider | Self-planned capacity |
| Customization | Limited | More flexible |
| Operational staffing | Typically lower | Can be significantly higher |
| Portability | Dependent on APIs/formats | More control, though not free |

A managed service can look pricier on the invoice while costing less in total cost of ownership. Self-managed makes sense only when scale, operational capability, and control needs justify it.

## 43. Trade-offs by workload type

| Workload | Typical priorities | Trade-offs to examine |
|---|---|---|
| Transactional OLTP | Latency, consistency, durability | Replication, storage IOPS, backups |
| Search | Read latency, index availability | Derived storage, rebuild time |
| Analytics | Scan throughput, retention | Columnar storage, egress, compute |
| Event streaming | Throughput, replay, ordering | Broker partitions, retention, replication |
| Media/static assets | Delivery latency, bandwidth | CDN, caching, object tiers |
| Audit/ledger | Integrity, retention, traceability | Immutable storage, controlled access |
| Cache | Low latency, low compute | Memory cost, staleness, rebuilds |
| Batch/ETL | Throughput, cost per record | Spot/preemptible compute, queues/backfills |

Never apply a single storage class, replication policy, or broker configuration to every workload. Tier by **criticality, access pattern, consistency, RPO/RTO, and retention**.

## 44. Process for evaluating cost impact of architectural changes

1. **Define the business goal:** lower latency, higher availability, lower bill, or stronger replay capability?
2. **Measure the baseline:** requests, bytes, storage, broker lag, replicas, bill.
3. **Build a workload model:** average/peak/burst, data growth, and retention.
4. **List options:** keeping status quo, optimizing code/config, changing topology, or switching services.
5. **Estimate total cost:** direct, shared, operations, backup/DR, and migration.
6. **Assess non-functional traits:** SLOs, security, consistency, RPO/RTO, privacy.
7. **Load test/benchmark:** using a realistic traffic mix.
8. **Pilot/canary:** limit blast radius and watch bills/runtime.
9. **Compare actuals to forecast:** refine assumptions.
10. **Record ADR and owner:** decision, guardrails, expiry/review triggers.

Never approve an optimization based solely on a static price sheet before the workload is measured.

## 45. Common anti-patterns that inflate costs

**1. Chatty microservices:** one business request triggers dozens of tiny network calls and heavy serialization overhead.

**2. Every service replicates the entire database:** inflates storage, replication, privacy surface, and consistency work.

**3. Cross-region calls on every request:** increases latency, transfer charges, and failure dependencies.

**4. Uncontrolled centralized NAT:** traffic hairpins, raising bytes processed and creating bottlenecks.

**5. No CDN/cache for large static content:** origin egress and compute repeat needlessly.

**6. Message payloads embedding large files:** broker storage/replication/network inflate unnecessarily.

**7. Infinite retention:** brokers, databases, logs, and object storage grow without bound.

**8. Adding partitions without throughput evidence:** increases metadata/rebalance/operational overhead.

**9. Duplicate consumer groups:** independently reading and writing near-identical projections.

**10. Scaling consumers while ignoring the database:** broker lag drops while DB connections/IOPS saturate.

**11. Adding read replicas when queries are broken:** raises cost without fixing locks/missing indexes/hot partitions.

**12. High replication factor inside the same failure domain:** bill rises without commensurate resilience gains.

**13. Active-active for every dataset:** conflict resolution and cross-region traffic add excessive complexity.

**14. Snapshots without retention/owners:** orphan snapshots and changed blocks accumulate.

**15. Backing up all derived data without assessing rebuildability:** expensive duplicate storage.

**16. Archiving data without testing retrieval:** saves storage while missing RTO.

**17. Indiscriminate telemetry sampling:** lowers the bill while blinding SLO tracking and incident response.

**18. No cost allocation:** nobody knows which service/team drives the bill.

**19. Optimizing one service while inflating another's cost:** e.g., caching shrinks DB spend while raising egress and invalidation cost.

**20. Treating the cloud bill as the only cost:** ignoring engineering time, incident risk, migration, and support.

## 46. Checklist for network, broker, storage, and replication design

1. **Workload:** Are request rates, peaks, payload sizes, message rates, and data growth measured?
2. **Network:** Are ingress, Internet egress, same-zone, cross-zone, and cross-region separated?
3. **Topology:** Is traffic hairpinning unnecessarily through NAT/proxies/regions?
4. **CDN/cache:** Are cacheable assets covered with correct cache keys and security policies?
5. **Broker:** Are throughput, partitions, retention, replication factors, and consumer groups sized to workload?
6. **Message size:** Are binary blobs or redundant payloads eliminated?
7. **Consumers:** Are lag, backpressure, bounded concurrency, and DLQ policies in place?
8. **Storage:** Are data, indexes, logs, snapshots, IOPS, and request charges accounted for?
9. **Tiering:** Are access patterns, retrieval times, and legal retention clear?
10. **Replication:** Is the goal HA, read scaling, locality, or DR?
11. **Consistency:** Are sync/async, lag, and read-your-writes semantics explicit?
12. **Failure domains:** Where do replicas sit, and are they truly independent?
13. **Backups:** Are backups independent of replicas and restore-tested?
14. **Observability:** Are telemetry volume, cardinality, retention, and egress controlled?
15. **Cost allocation:** Are service/owner/environment tags and unit economics in place?
16. **Forecast:** Is there an average/peak/growth model plus zone-loss headroom?
17. **Trade-offs:** Are SLOs, RPO/RTO, security, consistency, and operational cost weighed together?
18. **Evidence:** Are load tests, billing exports, canaries, and post-deploy reviews performed?
19. **Ownership:** Who monitors budgets, alerts, and remediation?
20. **Lifecycle:** Do topics, volumes, snapshots, backups, and replicas have owners and retention policies?

## 47. Synthesis example: designing a cost-effective architecture that still meets SLOs

Suppose a retail platform requires:

- Order and Payment must be durable.
- Search can be eventually consistent.
- Notifications can run asynchronously.
- Reporting can lag by several minutes.
- Invoices require long-term retention and policy-controlled retrieval.
- The system must survive a single-zone failure and have a DR region.

A candidate structure:

~~~text
Primary region
  |
  +-- API Gateway / CDN
  |
  +-- Order + Payment services
  |      |
  |      +-- Transactional databases
  |      |      +-- HA replicas across failure domains
  |      |      +-- PITR backup to protected storage
  |      |
  |      +-- Outbox
  |             |
  |             v
  |          Managed broker
  |             +-- Short operational retention
  |             +-- Replication across zones
  |             +-- Consumers with bounded concurrency
  |
  +-- Search projection
  |      +-- Rebuildable index
  |
  +-- Reporting pipeline
  |      +-- Raw event archive in object storage
  |      +-- Analytical storage tier
  |
  +-- Invoice objects
         +-- Versioning/retention policy
         +-- Protected cross-region copy

DR region
  +-- IaC/bootstrap definitions
  +-- Protected database backups / selected replicas
  +-- Artifact and configuration recovery
  +-- Controlled restore and traffic cutover
~~~

Trade-offs:

- CDN lowers egress/compute for static assets.
- Database HA replicas serve availability; PITR backups protect against logical corruption.
- Shorter broker retention works if the raw event archive can replay within RTO.
- Search indexes are rebuilt rather than backing up every index version.
- Reporting uses storage tiers matched to access patterns.
- Invoice objects have retention and integrity checks.
- The DR region keeps sufficient data/infrastructure to meet approved RPO/RTO.
- Bounded consumers prevent scale-outs from overwhelming databases.
- Billing tags and cost per order expose impact as traffic grows.

This is an **architectural pattern**, not an optimal setup for every organization. Final choices must rest on provider pricing, data residency, workloads, and real RPO/RTO.

## 48. Conclusion

Network, broker, storage, and data replication costs are the direct consequence of how an architecture moves, retains, copies, and serves data.

A sound decision answers:

- **Where does data travel?** Ingress, egress, cross-zone, cross-region, NAT, CDN, and consumer fan-out.
- **Where is data kept?** Broker retention, databases, indexes, snapshots, backups, archives.
- **Why is data replicated?** HA, read scaling, locality, DR, or replay.
- **What value does each copy deliver?** Consumers, freshness, SLOs, owner, and recovery path.
- **How is cost measured?** Bytes, requests, IOPS, GB-month, replication lag, cost per transaction.
- **Which trade-offs are accepted?** Latency, consistency, availability, RPO/RTO, security, and operational complexity.

**Self-check question:** *If order volume triples, which bytes grow across requests, brokers, replication, and backups; which data must stay hot versus be archived or rebuilt; and do bill-reduction measures still satisfy consistency, security, RPO/RTO, and SLOs?*

A strong cost-management approach does not just hunt for cheaper services. It understands **why every byte, message, replica, and snapshot exists**, who owns them, what value they create, and what happens if policies change.
