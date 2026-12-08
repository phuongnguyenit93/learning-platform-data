# Scaling Consumers by Partitions and Workload Characteristics

## 1. Context: Adding Consumers Does Not Always Increase Throughput

In microservices, a producer can publish thousands of events per second into Kafka, RabbitMQ, Amazon SQS, or another streaming platform. Consumers process events to persist state, send notifications, compute reports, synchronize data, or call external APIs. When traffic climbs, the reflexive response is scaling consumer replicas from 2 to 10.

However, instance count is not the sole variable governing processing capacity. In Kafka, **the number of partitions in a consumer group bounds how many consumers can actively read in parallel** from that topic. In RabbitMQ or SQS, distribution and ordering mechanics differ: a queue can be shared across multiple workers, yet prefetch, visibility timeouts, FIFO message groups, and downstream capacity still limit real throughput.

Common scenarios:
- A Kafka topic has 6 partitions, 12 consumers deployed in the same group: typically at most 6 members receive partition assignments; the remaining members sit idle.
- A topic has 24 partitions and 24 consumers, yet 70% of events share one customer key: the partition holding the hot key bottlenecks while most other partitions sit lightly loaded.
- Scaling from 4 to 16 consumers multiplies database connections and write concurrency by 4x: consumers run faster for a few seconds until the database overloads, raising timeouts and retries.
- CPU-heavy consumers fail to gain throughput because pod CPU limits are too low.
- Consumers call an API rate-limited to 100 requests/second; adding replicas only produces more 429s.
- Consumers process batches slower than `max.poll.interval.ms` and suffer repeated rebalances, growing lag despite scaling.

**Lesson objective:** choose parallelism based on **data partitioning, workload type, downstream limits, ordering requirements, and failure behavior**, rather than blindly scaling replicas.

After this lesson, you will be able to:
1. Explain the relationship between topic partitions, consumer groups, and worker concurrency.
2. Distinguish partition-level scaling from intra-consumer concurrency.
3. Choose partition keys to balance load without breaking business ordering.
4. Estimate processing capacity, backlog drain times, and bottlenecks.
5. Optimize for CPU-bound, I/O-bound, DB-bound, and external API-bound workloads.
6. Design autoscaling based on consumer lag, message age, and resource limits.
7. Handle offset commits, rebalances, idempotency, retries, DLQs, and backpressure.
8. Apply appropriate models to Kafka, Kafka Streams, RabbitMQ, SQS, and Kinesis.

## 2. Distinguishing Four Levels of Parallelism

In event-driven architectures, there are typically at least four levels:

| Level | Parallelism Unit | Coordinated By | Key Constraint |
| --- | --- | --- | --- |
| **Partition/shard** | Independently ordered record streams | Broker/stream platform | Partition count, key distribution, and ordering |
| **Consumer instance/member** | Processes/pods sharing a group | Group coordinator / consumer framework | Each partition is normally handled by one member in a group |
| **Processing worker/thread** | Tasks executing business logic | Application or framework | Ordering, offset commits, CPU, thread safety |
| **Downstream operation** | DB connections, HTTP requests, transactions | Pools, limiters, database/API | Quotas, locking, connection limits, latency |

Adding worker threads inside a consumer can increase concurrent processing, but does not create extra partitions. Conversely, adding partitions does not boost throughput if consumer pools or downstream systems are already saturated.

**Useful parallelism** is the minimum among the meaningful limits at every stage of the pipeline. For instance, 32 partitions, 16 consumers, 1 worker per consumer, yet a database sustaining only 40 writes/second: 16 consumers cannot turn the DB into 160 writes/second.

Therefore, build an **end-to-end capacity budget** rather than only measuring how many messages get `poll`ed.

## 3. How Do Kafka Partitions and Consumer Groups Work?

Kafka stores records in monotonically increasing offset order **within each partition**. There is no simple global order across all partitions of a topic.

```text
Topic orders.events: 6 partitions

P0: [o1] [o4] [o9]  ----> Consumer A
P1: [o2] [o7]       ----> Consumer B
P2: [o3] [o6]       ----> Consumer C
P3: [o5] [o8]       ----> Consumer A
P4: [o10]           ----> Consumer B
P5: [o11]           ----> Consumer C

Consumer group: order-projection
  A, B, C  (each partition assigned to one member at a time)
```

In a standard consumer group subscription:
- Members **sharing `group.id`** divide the partitions among themselves.
- A partition is assigned to one member in the group at a time; one member can receive multiple partitions.
- Different groups read independently with separate offsets. For example, `order-projection` and `order-audit` can both read the entire topic.
- When members join/leave or topology changes, the coordinator may **rebalance** partition assignments.
- Partition count bounds the number of usefully active members when subscribing to a single fixed-partition topic.

Example with 8 partitions:
- 1 member can receive 8 partitions.
- 4 members can each receive ~2 partitions.
- 8 members can each receive 1 partition.
- 12 members typically leave 4 members with no partitions assigned for this topic.

This is the common rule for one topic and one group. If a group subscribes to multiple topics, actual assignment depends on total partitions, the assignor, subscription patterns, and distribution policies; you cannot look at a single topic's partition count and assume extra members are always idle.

**Do not confuse consumer groups with "every replica needs every event" subscriptions.** Giving each replica a distinct `group.id` makes every replica read the entire topic, duplicating side effects rather than scaling capacity for one logical consumer.

## 4. Partition Keys Are a Business Architecture Decision

Kafka uses a partitioner to select a partition. Providing a consistent key generally routes records with the same key to the same partition under the active partitioner policy. This preserves order for related event sequences when producers emit in order and delivery semantics are handled properly.

Example:

```text
Event key: orderId
  order-42 -> P2: Created, Reserved, Paid, Shipped
  order-77 -> P5: Created, Cancelled
```

The key should represent **the unit requiring ordering**, typically an aggregate ID such as `orderId`, `accountId`, or `shipmentId`. Choosing random keys for every event spreads load, but scatters events of the same aggregate across partitions, making ordered state-machine processing difficult.

Overly broad keys are also dangerous:
- Keying by `tenantId` funnels all events of a large tenant onto one partition.
- Keying by a constant value `billing` puts all load onto one partition despite having many.
- Keying by second-level timestamps causes skew and ignores business ordering.
- Keying by entity ID when one entity is extremely hot can saturate a partition.

### Key Selection Rules

1. Identify the truly required ordering scope: per order, per account, per customer, or none.
2. Measure key cardinality and traffic distribution, not just key count.
3. Ensure producers send keys accurately and consistently across all event emitters.
4. Define behavior for null keys, serializer changes, partitioner changes, or partition count increases.
5. Never assume per-key ordering if competing producers emit events without sequences/versions.
6. For extreme hot keys, evaluate workload splitting or aggregate model changes when business rules permit.

**There is no automatic way to split a strictly sequential aggregate stream across multiple partitions while preserving order.** Parallelizing the same aggregate requires sequences, optimistic concurrency, reconciliation, or domain model adjustments.

## 5. Partition Count: A Parallelism Bound, Not an Infinite Speed Dial

Increasing partition counts raises the ceiling on active consumers, yet each partition carries metadata, file handles, scheduling, networking, replication, and operational overhead. Too many partitions inflate broker and consumer overhead, while too few lock down horizontal scaling.

At initial design time, ask:
- What are current and projected peak events/second?
- How much CPU, I/O, database writes, and external requests does each event require?
- Is any per-key ordering mandatory?
- How many events/second can one partition sustain for this workload?
- Up to how many consumer instances/processing slots do we expect to scale?
- How many topics/consumer groups, retention periods, and replication factors exist?
- Does the broker cluster have capacity for that partition count?

A rough initial estimate:

```text
required_partitions ≳ ceil(peak_rate / sustainable_rate_per_partition)
```

For example, peak 12,000 events/second with one partition sustaining 500 events/second under measured workload: at least ~24 partitions **assuming relatively even key distribution and sufficient downstream throughput capacity**. This is only a starting point; add headroom and benchmark rather than assuming "24 partitions guarantees hitting the target."

### Increasing Partitions on a Live Topic

In Kafka, increasing a topic's partition count can alter key-to-partition mappings when partitioners hash modulo partition count. During the transition, older events for a key sit in the old partition while newer ones land in a new partition, breaking **historical/cutover per-key ordering guarantees** under the old assumption.

Therefore, **do not increase partition counts in production without assessing ordering requirements and consumer state**. Options include:
- Increasing only when the workload needs no strict per-key ordering across the transition.
- Introducing a versioned new topic with a different partition count and planned migration.
- Applying controlled routing/partitioning policies and per-key cutovers.
- Using per-aggregate sequences/versions, conditional writes, or domain-level ordering.
- Pausing/coordinating producers and consumers on a bounded plan when contracts require.

If multiple consumer groups read the topic, evaluate all groups and Kafka Streams/stateful processors. Partition changes are **storage and routing contract decisions**, not mere throughput tuning knobs.

## 6. CPU-Bound Workloads: Limited by Compute Capacity

CPU-bound work includes:
- Heavy payload parsing and validation.
- Encryption/decryption, compression, hashing, or data transformation.
- Pricing calculations, scoring, analytics, or image processing.
- Complex validation over large records.

Symptoms:
- High CPU usage and throttling.
- Growing poll/consumer lag while network/DB remain unsaturated.
- Per-record processing latency rises when worker threads exceed CPU quota.
- Adding replicas helps until cluster CPU or partition concurrency hits its limit.

Remediation:
1. Profile CPU before scaling to avoid optimizing the wrong thing.
2. Measure average and p95/p99 processing cost per event type.
3. Size worker threads to actual allocated CPU; avoid spawning hundreds of threads competing for a few cores.
4. Scale replicas if partitions and cluster capacity allow.
5. For very heavy records, consider batching/vectorization or multi-stage splitting.
6. If processing asynchronously inside the consumer, document how offset completion is safely tracked.

For instance, a container allocated 1 vCPU spawning a 32-worker pool for CPU-bound hashing may gain zero throughput while worsening context switching, GC, and throttling. Benchmark under realistic CPU limits.

## 7. I/O-Bound Workloads: Limited by Latency and Concurrency

I/O-bound work includes calling HTTP APIs, querying databases, reading object storage, or waiting on networks. Workers spend most of their time waiting, so concurrency can boost throughput—**only up to where downstream services and connection pools saturate**.

Approximate model:

```text
throughput ≈ in_flight_operations / average_latency
```

If each downstream request averages 200 ms, 10 in-flight requests theoretically yield ~50 requests/second assuming zero errors or overhead. If downstream only permits 30 requests/second, increasing to 100 in-flight does not grant more quota.

Bound:
- Max concurrent requests per provider/tenant.
- HTTP connection pools per route, timeouts, and retry budgets.
- DB connection pools and transaction concurrency.
- Memory buffers for pending requests.
- End-to-end operation deadlines and remaining time upon dequeue.
- Token buckets/rate limiters in the consumer rather than triggering constant upstream 429s.

An I/O-bound consumer can use async I/O or bounded-concurrency worker pools. However, **standard `KafkaConsumer` APIs are not thread-safe**; `poll`, assignment, `commit`, and `seek` need a clear ownership model rather than sharing one `KafkaConsumer` arbitrarily across threads.

## 8. DB-Bound Workloads: Adding Consumers Can Reduce Throughput

A consumer pipeline commonly writes to a database:

```text
Kafka partitions → Consumer workers → DB connection pool → PostgreSQL
```

If the DB is already saturated on CPU, IOPS, locks, or connections:
- Adding replicas opens more connections and transactions.
- Lock contention drives up p99 latency.
- Retries after deadlocks/timeouts add extra load.
- Consumer lag grows because every message takes longer.
- Actual throughput can even drop.

Remediation:
- Batch writes appropriately using prepared statements or conditional upserts.
- Inspect schemas/indexes and long-lock transactions.
- Cap concurrent writes by DB capacity, not partition count.
- Partition tables or separate storage workloads when truly appropriate.
- Separate read-heavy events from write-heavy events into different topics/consumer groups if separate SLAs are needed.
- Monitor `connection_pool_active/pending`, lock waits, deadlocks, IOPS, WAL/redo, and DB p95 latency.

**Partitions divide the work stream; they do not automatically partition a shared database's write capacity.**

## 9. External API-Bound Workloads: Quotas and Idempotency Dictate Speed

Suppose a consumer processes `ShipmentRequested` by calling a shipping API. The provider allows 100 requests/second, while Kafka has 48 partitions and the team scales consumers to 48 pods.

If each pod enforces a local 100 requests/second rate limit, aggregate traffic can hit 4,800 requests/second and draw massive 429s. Quotas usually apply per **account/client/tenant**, not per pod.

Proper design:
1. Identify global quotas per credential/tenant/provider.
2. Use a distributed rate limiter or controlled quota allocation across consumers.
3. Respect `Retry-After` and appropriate backoff/jitter.
4. Do not retry all 4xx errors; separate transient from permanent failures.
5. Attach idempotency keys/operation IDs to side-effecting APIs where supported.
6. When timeouts leave outcomes unknown, reconcile instead of issuing new operations without shared identity.
7. Maintain DLQs/manual review for failures exhausting retry budgets.
8. Keep consumer concurrency below provider congestion limits, even with many Kafka partitions.

With strict provider rate limits, consumer counts must usually be sized by **quota** first, then by partition count.

## 10. Skewed Workloads: Average Lag Can Hide a Hot Partition

Suppose a topic has 8 partitions and total lag is 80,000 messages. Distribution:

```text
P0: 70,000  #############################  HOT
P1:  2,000  ##
P2:  2,000  ##
P3:  1,500  #
P4:  1,500  #
P5:  1,000  #
P6:  1,000  #
P7:  1,000  #
```

Large total lag does not automatically mean add consumers. If P0 is hot due to a single key requiring sequential handling, scaling from 8 to 16 consumers **will not let 2 members of the same group read P0 concurrently**.

Common causes:
- One tenant/customer generates most events.
- Low-cardinality event keys that distribute unevenly.
- One event type has heavy processing time.
- A poison message repeating at an offset blocks the partition.
- One partition hits a locked downstream key or hot DB shard.
- Uneven consumer assignment across multiple topics, partition sizes, or assignor settings.

Fixes must target the cause:
- Measure lag and throughput **per partition**, plus processing latency per event type.
- Change keys or isolate large tenants onto dedicated flows if business rules permit.
- Split heavy work into separate pipelines/topics with separate pools.
- Optimize hot handlers, batching, or DB access patterns.
- Bound poison message retries rather than retrying forever.
- Increase partitions/replicas only when valid parallelism and capacity exist.

Never arbitrarily replace keys with random UUIDs if the domain requires ordering per order/account.

## 11. Parallelism Within a Partition: Benefits and Costs

Kafka assigns each partition to one member in a group, yet the app can **poll batches and dispatch records to a worker pool**. This can accelerate independent or I/O-bound work, at the cost of complex offset commits and ordering.

Example:

```text
P2 offsets: 100, 101, 102, 103

Consumer poll:
  100 -> worker A (slow)
  101 -> worker B (done)
  102 -> worker C (done)
  103 -> worker D (done)

Do not commit offset 104 if 100 has not finished
unless the app has its own replay/transaction mechanism.
```

Committing a higher offset before lower-offset tasks succeed means consumer restarts can skip unprocessed records: **lost work**. Holding the offset while letting same-aggregate events run out of order can corrupt state machines.

Strategies:
- **Sequential per partition:** easiest for preserving order and commits, though limits throughput.
- **Parallel per independent key:** route same-key records to the same worker lane, sequential within a lane, parallel across keys; still commit only contiguous completed offsets.
- **Bounded-concurrency batching:** wait for the whole batch to finish before committing valid offsets; requires timeouts/backpressure and may affect latency.
- **Outbox/inbox local durable handoff:** consumer persists work to a durable store per contract before acking the source; independent workers process downstream.
- **Kafka Streams/processors:** use frameworks that manage partition ownership/state rather than hand-rolling fragile offset bookkeeping.

**Never blindly commit the "highest completed offset."** Commit the **contiguous boundary** up to which all prior offsets have completed or been durably handed off per contract.

## 12. Preliminary Throughput and Backlog Drain Calculations

A simple capacity model:

- `P`: partitions with work.
- `C`: consumer members in a group.
- `R`: sustainable throughput of one partition-worker for the current event type.
- `λ` (lambda): average/peak event arrival rate.
- `μ` (mu): total sustainable processing capacity.

If each consumer processes assigned partitions sequentially, estimate a rough ceiling:

```text
effective_parallel_slots ≤ min(P, C × slots_per_consumer)
μ ≈ effective_parallel_slots × R
```

When one member owns multiple partitions, poll overhead, CPU, batching, and handler behavior mean "slots" do not map trivially to partition count; benchmark it. Moreover, the true ceiling is the lesser of consumer-side capacity and downstream capacity.

Example:
- P = 12 partitions, C = 6 members.
- Each partition sustainably processes ~150 events/second under current workload.
- If all 12 partitions actually run in parallel and downstream is healthy, estimated ceiling is ~1,800 events/second.
- Producer writes 2,200 events/second: lag grows by ~400 events/second under this steady model.

If ingest drops to 1,000 events/second while processing remains 1,800:
- Net backlog drain rate ≈ 800 events/second.
- With an 80,000-event backlog, theoretical catch-up time is ~100 seconds.
- Real time will be longer due to skew, rebalances, spikes, retries, consumer startup, and downstream limits.

A properly scaled system needs **μ meaningfully above peak λ for sustained durations** or an explicit policy tolerating backlog/completion latency. When capacity stays below continuous arrivals, tuning retries or enlarging queue buffers will not clear lag on its own.

### Little's Law as a Complementary Tool

In a steady system, average in-flight work items roughly equal arrival rate times system residence time:

```text
L ≈ λ × W
```

If 100 operations/second take 0.2 seconds end-to-end, roughly 20 operations are in-flight on average under the formula's assumptions. This helps size bounded concurrency, without replacing tail-latency measurement and downstream constraints.

## 13. Poll Loop, Processing Time, and Rebalances

Kafka consumers must keep participating in the group and satisfy liveness bounds. If the poll loop blocks too long in business logic, the consumer can exceed `max.poll.interval.ms`; the group treats the member as stalled and reassigns partitions to other members, causing replays and duplicates.

Key settings to understand:
- `max.poll.records`: max records returned per `poll`; **not** a byte-size cap on fetched data.
- `max.poll.interval.ms`: max allowed interval between `poll` calls before the group evicts the member for lack of progress.
- `session.timeout.ms` and heartbeats: govern member disconnect detection per protocol/config.
- `fetch.min.bytes` / `fetch.max.wait.ms`: govern batching/network tradeoffs.
- `max.partition.fetch.bytes` and `fetch.max.bytes`: govern fetch sizes and memory.
- `enable.auto.commit`: controls automatic offset commits; for slow side effects, understand exact commit timing.

Practices:
1. Do not block the poll thread waiting minutes on external APIs without controlling deadlines/intervals.
2. Bound batch sizes or offload processing to a bounded-capacity worker queue.
3. Use `pause` on partitions when queues fill and `resume` when space frees; keep `poll`ing appropriately to maintain membership.
4. Commit offsets for completed work, handling partition revocations.
5. Handle shutdown/rebalances safely: stop taking new work, drain within deadlines, commit completed work, and allow replay of uncertain items.
6. Measure rebalance counts and downtime, not just lag.

Modern protocols/assignors reduce rebalance disruption, but **never replace** safe duplicate handling, offset bookkeeping, and in-flight record management.

## 14. Cooperative Rebalance and Static Membership

When scaling consumer groups up/down or during rolling deploys, Kafka may reassign partition ownership. Frequent rebalances interrupt processing, create temporary lag, and trigger replays of uncommitted records.

Two optimizations:
- **Cooperative/incremental rebalancing** with supported assignors reduces how many partitions are revoked simultaneously in certain scenarios.
- **Static membership** with stable `group.instance.id` avoids unnecessary membership churn during quick restarts under supported conditions.

Never share the same `group.instance.id` across two concurrently running replicas; member identity must be unique within the group. In Kubernetes, bind instance identity to a stable pod/slot and understand workload lifecycle/rollouts.

Exact details depend on Kafka client/broker versions, group protocols, and assignors; validate configs on your live setup. Proper rollouts include readiness, `preStop`/shutdown deadlines, and paced replica replacement to avoid cascading rebalances.

Measure at least:
- Rebalance count/duration.
- Partition assignments per member.
- Commit latency/failures.
- Per-partition lag after rollouts.
- Duplicate processing rate after revocations/crashes.

## 15. Offsets, Acknowledgments, and Delivery Guarantees

In Kafka, "fetched record" does not mean "side effect completed." Offset commits determine where a consumer resumes after restart.

Delivery semantics:
- **At-most-once:** commit first, then process; crashes after commit can lose work.
- **At-least-once:** process, then commit; crashes after side effect but before commit can reprocess records.
- **Exactly-once within supported scope:** Kafka transactions can atomically link Kafka output writes with offset commits, or target systems can be idempotent/transactional. Never extrapolate "Kafka exactly-once" to mean "external HTTP/DB/email automatically happens once."

For PostgreSQL side effects, a common pattern:
1. Receive an event carrying a stable `eventId` / `operationId`.
2. Inside one DB transaction, check/insert an idempotency record with a unique constraint.
3. Execute the business update and record the processed event in the same transaction.
4. Commit the DB transaction successfully.
5. Then commit the Kafka offset appropriately.
6. On mid-flight crashes, the record replays, the DB detects prior processing, and side effects are not duplicated.

Example inbox schema:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

This structure is illustrative. Place deduplication and business writes inside an appropriate transaction and guard concurrent handling against races. If an event calls an external payment API, a DB unique constraint does not prevent the provider from receiving two requests if a crash occurs in the uncertainty window; use provider idempotency keys and reconciliation.

**Scaling consumers is only safe when duplicates/replays are already accounted for in the design.**

## 16. Common Concurrency Processing Patterns

### Pattern A — Single Poll Loop, Synchronous Per-Record Processing

```text
KafkaConsumer.poll()
    -> record 1: finish processing
    -> record 2: finish processing
    -> record 3: finish processing
    -> commit completed offsets
    -> next poll
```

Pros: simple, preserves per-partition ordering, straightforward commits. Cons: one slow record extends the poll interval and stalls other assigned partitions. Suits fast, steady workloads or high-ordering requirements.

### Pattern B — Poll Thread + Bounded Worker Pool

```text
Poll thread (owner of KafkaConsumer)
       |
       +--> bounded queue / per-key lanes
                    |
                    +--> worker-1
                    +--> worker-2
                    +--> worker-3
       |
       +--> track completed offsets per partition
       +--> commit only contiguous completed offsets
```

Pros: leverages CPU and I/O concurrency. Cons: complex state tracking, requires pause/resume, cancellation/revocation handling, and avoiding out-of-order offset leaps. If same-key ordering is needed, route by key or use sequential lanes.

### Pattern C — Consumer Persists to Durable Inbox/Task Store

```text
Kafka → Ingest Consumer → Durable Inbox DB
                             |
                             +→ Worker pool
                                   |
                                   +→ downstream
```

The ingest consumer can commit Kafka offsets once work is durably stored per contract. Worker pools scale independently by processing speed and DB/job state. Tradeoffs include extra storage, transactions, cleanup, and two retry tiers. Fits very slow business tasks, stateful workflows, or strict retry control.

### Pattern D — Kafka Streams or Stream Processing Frameworks

The framework manages assignments, processing topologies, state stores, and recovery; well-suited to aggregations, joins, transformations, or per-key stateful logic. However, partitioning, repartition topics, state restoration, and topology compatibility must be well understood. Do not assume a framework automatically eliminates skew or downstream API limits.

### Pattern E — Split Heavy Workloads to Separate Topics

```text
RawEvents
   |
   +--> LightweightIndexer (fast, many partitions)
   |
   +--> HeavyScoringTopic → ScoringWorkers (CPU-heavy)
   |
   +--> ExternalDeliveryTopic → RateLimitedWorkers
```

This lets each workload have its own retries, concurrency, timeouts, and SLOs, while requiring clear event contracts, idempotency, and step ordering.

## 17. Pseudocode: Kafka Poll Loop with Bounded Processing

Illustrative architectural example (not a complete drop-in runnable class):

```java
// A single thread owns KafkaConsumer.
// Worker pool processes payloads; poll-thread is the sole place
// modifying assignment, pause/resume, seek, and commit.

while (running) {
    ConsumerRecords<String, OrderEvent> batch =
        consumer.poll(Duration.ofMillis(250));

    for (ConsumerRecord<String, OrderEvent> record : batch) {
        TopicPartition partition =
            new TopicPartition(record.topic(), record.partition());

        if (!inFlight.tryAcquire(partition)) {
            consumer.pause(Set.of(partition));
            // Record must be held in a bounded buffer/queue with clear ownership;
            // never drop a polled record and commit past it.
            buffer.defer(record);
            continue;
        }

        workers.submit(() -> {
            try {
                processIdempotently(record);
                completions.markSuccess(partition, record.offset());
            } catch (Exception e) {
                failures.record(partition, record.offset(), e);
            } finally {
                inFlight.release(partition);
            }
        });
    }

    // Inspect contiguous completed offsets on the poll-thread.
    // Commit offset = highest contiguous processed offset + 1.
    Map<TopicPartition, OffsetAndMetadata> safeOffsets =
        completions.contiguousCommitPositions();
    consumer.commitSync(safeOffsets);

    // Resume when buffer has space, respecting actual assignment state.
    flowControl.resumePartitionsWithCapacity(consumer);
}
```

This is **design pseudocode**; `buffer`, `completions`, `inFlight`, and `flowControl` are undefined here. Dedicated logic is needed for zero record loss, retry/requeue, revoke callbacks, shutdown, duplicate completions, and assignors. `KafkaConsumer` is not thread-safe for worker threads calling `commit` or `pause`; keep those on the consumer-owning thread.

If your team lacks experience with offset bookkeeping, prefer proven frameworks/processing models over building complex executor queues from scratch.

## 18. Spring Kafka: Concurrency Does Not Exceed Partition Ceiling

In Spring Kafka, listener containers can manage multiple consumer instances and expose a `concurrency` setting. Illustrative example:

```java
@KafkaListener(
    topics = "orders.events",
    groupId = "order-projection",
    concurrency = "4"
)
public void onOrderEvent(OrderEvent event) {
    orderProjectionService.applyIdempotently(event);
}
```

Meaning:
- The container can spin up multiple consumer delegates to read partitions.
- Effective parallelism remains bounded by total partitions assigned to the group.
- If the topic has 3 partitions, setting `concurrency = 16` does not create 16 active partitions.
- In multi-topic/container setups, assignment depends on subscriptions and configuration.
- Handlers must tolerate duplicate delivery, rebalances, and concurrent calls to shared dependencies.
- When code requires manual acks, transactions, batch listeners, or async processing, configure and handle them per listener container mechanics; do not extrapolate from simple methods.

Illustrative YAML config:

```yaml
spring:
  kafka:
    consumer:
      group-id: order-projection
      enable-auto-commit: false
      max-poll-records: 200
    listener:
      concurrency: 4
```

Actual properties depend on Spring Boot/Spring Kafka versions and acknowledgment modes; setting `enable-auto-commit: false` **does not automatically make processing exactly-once**. `max-poll-records` itself must match processing time, memory, and deadlines. If each record is slow, a batch of 200 can breach the poll interval even if consumer count looks reasonable.

For batch processing, error handlers and DLQs must clearly identify which parts of a batch succeeded, can be retried, and should be committed.

## 19. Backpressure: When You Cannot Keep Up, Limit Intake

When producers outpace consumers, Kafka buffers the backlog. This decouples production and consumption within retention and storage bounds, but does not mean consumers can hold unbounded work in memory.

A stable design:

```text
Broker backlog
      |
      v
Poll bounded batch
      |
      v
Bounded in-flight queue  ---> capacity full?
      |                         |
      v                         +→ pause partitions
Workers                             and keep group alive
      |
      v
Downstream limiter
      |
      v
Ack/commit after durable completion
```

Avoid:
- Polling 10,000 messages and enqueueing them unboundedly on the heap.
- Using thread pools with unbounded queues, moving backlog from durable broker storage into volatile JVM memory.
- Raising concurrency without limit while downstream returns 429/503.
- Committing offsets immediately upon **non-durable** enqueueing and assuming completion.
- Shutting down consumers on full queues without accounting for rebalances, shutdown, and retries.

Do:
1. Bound max in-flight items by memory and latency budgets.
2. Bound queue length and worker concurrency.
3. Pause saturated partitions, resuming on a low watermark.
4. Maintain polling/heartbeats per client protocol.
5. Defer or reject work per contract; never silently drop records.
6. Apply flow control toward DBs/APIs and cap retries.
7. Monitor the age of the oldest record, not just total lag.

True backpressure aligns **consumption rate with work-completion capacity**, rather than merely spawning more threads.

## 20. Batching and Record Size: Do Not Optimize by Record Count Alone

Batching reduces network/DB round-trip overhead, but introduces latency, memory, and fault-isolation tradeoffs.

Suppose a consumer receives 200 records:
- Batch DB inserts can outperform 200 tiny transactions.
- Yet one bad record can roll back the whole batch, requiring splitting/filtering strategies.
- A 5 MB record is not equivalent to a 1 KB JSON record; `max.poll.records` alone does not bound memory.
- Large batches hold partitions longer and stretch ack times.
- If per-key ordering is required, batch parallelization must preserve contract boundaries.

Questions to ask:
1. Can side effects be safely batched?
2. Does every record carry its own idempotency key?
3. If one record fails, can it be isolated and retried individually?
4. Are there transaction-size, lock, or WAL/redo constraints?
5. Does batch p99 latency breach SLAs?
6. Does the consumer stay within poll intervals and memory limits?

Never assume bigger batches are always faster; benchmark with realistic payloads and downstream systems. Throughput optimization must preserve correctness and completion deadlines.

## 21. Autoscaling on Lag: When Should Replicas Increase?

CPU-based HPA is helpful for CPU-bound consumers, but insufficient when I/O waits or backlogs grow while CPU stays low. Autoscalers like KEDA can use Kafka lag or custom metrics to propose replicas, depending on trigger/scaler config and environment.

Control flow idea:

```text
Lag / oldest message age / processing rate
                     |
                     v
           Autoscaler decides
                     |
         +-----------+-----------+
         |                       |
         v                       v
Scale up if capacity       Scale down if stable,
available and needed       safe drain and low backlog
         |
         v
Consumer group rebalance
         |
         v
Effective throughput measured
```

Practical constraints:
- `maxReplicas` should not exceed useful parallelism when subscribing to one P-partition topic, absent other proven reasons.
- Downstream has quota/concurrency budgets; autoscaling must not breach those budgets.
- Startup/rebalances take time; overly sensitive lag triggers cause scaling oscillation.
- A hot partition is not solved by adding idle members.
- Very long async workloads may need scaling on in-flight tasks and age rather than upstream lag alone.
- On scale-down, drain safely and commit processed offsets to avoid uncontrolled replays.
- Keep `minReplicas` aligned with recovery and availability needs.

### Lag Count Differs from Message Age

10,000 messages of lag could take:
- Just 10 seconds to clear if records are lightweight with high parallelism.
- 3 hours if every record calls a slow, rate-limited provider.

Therefore monitor:
- `records-lag-max` / lag per partition/group.
- **Age of oldest unprocessed record** or end-to-end event-to-effect latency.
- Incoming rate and completed processing rate.
- Per-record processing time by event type.
- Rebalance downtime, error/retry rates.
- Downstream saturation.

Good autoscalers target **completion-latency goals**, not just unread message counts.

## 22. Controlled Autoscaling and Anti-Thrashing

When consumers oscillate 4 → 10 → 4 → 10:
- Kafka consumer groups repeatedly rebalance.
- In-flight tasks get interrupted/re-read.
- Connection pools repeatedly open/close.
- Caches never warm up, cutting real throughput.
- Rising lag tricks the system into scaling further, creating a vicious cycle.

Controls:
1. Use appropriate polling intervals and smoothing windows.
2. Set scale-down stabilization windows/cooldowns.
3. Cap replica step changes per scaling cycle.
4. Measure **sustainable throughput after rebalance**, not just Running pod counts.
5. Maintain suitable minimum replicas for critical services.
6. Throttle rate/concurrency if DB/providers saturate even as lag rises.
7. Manage graceful shutdown/revocation; never force-kill pods with unfinished side effects.
8. Keep incident overrides ready to curb retry storms.

Exact Kubernetes HPA, KEDA trigger, and Kafka scaler parameters depend on live versions/configs; this lesson does not prescribe a single default manifest for all systems.

## 23. Kafka vs. RabbitMQ, SQS, and Kinesis

You cannot copy Kafka's `consumer_count ≤ partition_count` rule verbatim to every message queue.

| Platform | Primary Parallelism Unit | Ordering and Limits |
| --- | --- | --- |
| **Kafka** | Partitions divided within a consumer group | Per-partition order; group member assignment caps active consumers |
| **Kafka Streams** | Topology tasks/partitions, optionally with state stores | Source/repartition partitions affect task parallelism and state recovery |
| **RabbitMQ** | Queues with competing consumers, prefetch, and acks | No equivalent "Kafka partition ceiling"; ordering with multiple consumers/acks can be tricky |
| **Amazon SQS Standard** | Messages received by workers via queue mechanics, visibility timeouts | At-least-once, duplicates possible, strict ordering not guaranteed |
| **Amazon SQS FIFO** | Message groups and FIFO mechanics | Sequential per message group per contract; multiple groups allow parallelism |
| **Amazon Kinesis Data Streams** | Shards, partition keys, and consumer models | Per-shard order; shard throughput/limits and split/merge affect scaling |

### RabbitMQ

One queue can have multiple competing consumers pulling messages; prefetch bounds unacknowledged messages delivered per consumer or channel depending on broker config/mechanics. Too many unacked messages inflate memory and skew load. Adding consumers helps until queue, broker, app, or downstream limits hit. For strict order, use single-active-consumer/sequential design or adjust the processing model instead of assuming multiple workers maintain end-to-end FIFO.

### SQS Standard

Adding workers increases concurrency, but requires:
- Visibility timeouts long enough for processing, or extensions when needed.
- Idempotency because duplicate deliveries can happen.
- DLQs and receive-count limits.
- Downstream-aligned concurrency budgets.
- Long polling/batching to manage cost/throughput.

### SQS FIFO

`MessageGroupId` is the meaningful serialization unit. If all messages share one `MessageGroupId`, throughput concurrency stays bounded regardless of worker count. Splitting across groups is only valid if groups can process independently. Understand provider deduplication and ordering semantics.

### Kinesis

Partition keys govern shard routing; shards have bounded throughput/quotas. Adding shards raises capacity, though consumer fan-out, checkpointing, shard lifecycles, and ordering during resharding must be handled. Quotas vary by service mode and provider, so do not copy Kafka values blindly.

**Core message:** identify the work-distribution unit and concurrency boundaries of your broker, then combine them with workload type and business ordering.

## 24. Handling Poison Messages and Retries Without Blocking Partitions

A record with malformed schema or invariant violations can throw an exception every time it is processed. If a consumer retries the same offset endlessly, the partition stalls even though subsequent records are completely valid.

Distinguish:
- **Transient:** timeouts, 503s, temporary broker/network glitches; retry within a deadline/budget.
- **Permanent:** unsupported schema, invalid unprocessable data; route to errors/DLQ or data-repair workflow.
- **Unknown outcome:** external operation may have succeeded with lost response; reconcile/deduplicate.

A policy:
1. Validate schema and classify errors.
2. For transient errors, retry briefly with backoff/jitter; avoid blocking the poll loop past `max.poll.interval.ms`.
3. For longer waits, offload to a retry topic/task store with scheduled execution and enough metadata to preserve business context.
4. For permanent errors, send the record to a DLQ with error class, original topic/partition/offset, event ID, and non-sensitive correlation ID.
5. Commit/advance the source offset only after DLQ persistence or alternative handling is **durable** per contract.
6. Assign owners to monitor DLQs, age alerts, replay procedures, and sensitive-data rules.
7. During replays, idempotency must block duplicate side effects.

Note: moving a bad record to a DLQ and continuing can break strict aggregate ordering if later records run ahead of the failed one. When ordering is mandatory, use **per-key/lane quarantine** or ordered recovery workflows rather than a global DLQ that skips ahead unconditionally.

## 25. Metrics and Dashboards for Consumer Scaling

A useful dashboard covers **traffic, processing progress, resources, and business quality**.

| Group | Metrics | Decision Supported |
| --- | --- | --- |
| Input | `records_in_per_second` / bytes in | Sustained producer surge or brief burst? |
| Backlog | Lag per group/topic/partition | Which partition is backing up? |
| Backlog age | Oldest unprocessed message age | How far behind is the processing SLO? |
| Output | Successfully completed events per second | Did scaling boost **completion throughput**? |
| Processing | Handler p50/p95/p99, time by event type | CPU, I/O, locks, or heavy payloads? |
| Consumers | Assigned members, partitions per member | Are consumers idle due to partition ceiling? |
| Rebalance | Count/duration, partitions revoked | Is scaling causing downtime or churn? |
| Offset | Commit latency/errors, replay/duplicate rate | Safety and progress of processing |
| Failures | Retry rate, DLQ rate, poison event counts | Transient or permanent failures? |
| Memory | In-flight queue length, heap/GC, OOM | Is backpressure taking effect? |
| CPU | CPU usage, throttling, quota | Is workload CPU-bound? |
| Database | Connection pool active/pending, latency, locks | Is downstream saturated? |
| External API | 429/503, timeouts, remaining quota | Did scaling breach rate limits? |
| Business | Event-to-effect latency, pending workflows | Are users receiving timely outcomes? |

Design metric labels to avoid cardinality explosions. Never put raw `orderId`, `customerId`, API secrets, or payloads into time-series labels. Break down by event type, topic, partition, consumer group, and service with bounded label sets.

### Two Essential Questions

- **Did scaling work?** After growing from 4 to 8 members, did completion rate climb, lag age drop, and downstream retain headroom?
- **Did we scale the right thing?** Is lag concentrated in one partition/key, one event type, or a capacity-limited backend?

A dashboard plotting only "pod count" and "total lag" cannot answer either question.

## 26. Sequential Bottleneck Analysis

When lag climbs, an investigation tree:

```text
Lag rising?
   |
   +→ Did producer rate rise or processing rate drop?
   |
   +→ Is lag spread evenly or on one hot partition/key?
   |      |
   |      +→ One hot partition: key skew / poison / heavy record
   |      +→ Many partitions hot: capacity or downstream
   |
   +→ High CPU throttling?
   |      +→ CPU-bound: profile, adding CPU/slots helps
   |
   +→ Rising DB/API latency or 429s?
   |      +→ Downstream-bound: cap concurrency, optimize backend
   |
   +→ Rising rebalance count?
   |      +→ Membership/poll interval/rolling deploy issue
   |
   +→ In-flight queue full?
          +→ Backpressure needed; plan backlog handling
```

On every branch, prioritize measuring **completion throughput**. Consumers polling faster without finishing side effects only shift backlog from Kafka into memory or task stores without improving SLOs.

Scaling experiments should vary one main variable at a time (replicas, worker concurrency, or DB pool) under representative load. Do not change everything at once and lose visibility into what actually helped.

## 27. Practical Scenario: Order Projection and Shipment API

Suppose a system runs two distinct consumer groups over the same event stream:

```text
orders.events (24 partitions, key=orderId)
       |
       +--> order-projection group
       |      writes PostgreSQL read model
       |      goal: < 3s event-to-view
       |
       +--> shipment-request group
              calls shipping partner API
              quota: 120 requests/second
              goal: < 2 minutes to create shipment
```

### Consumer A: Order Projection

Characteristics:
- Database writes, many small records.
- Requires per-`orderId` ordering.
- Easy to batch and use version-aware upserts where contract allows.

Design:
- Key by `orderId`, 24 partitions for work distribution.
- Benchmark writes/second, DB CPU/IOPS/locking.
- Choose consumer count ≤ useful partition capacity and DB connection budget.
- Avoid parallelizing the same `orderId` and overwriting newer state with older state.
- Use inbox/idempotency keys and optimistic sequence/version checks.
- Track max lag and age per partition, database p99, and duplicate handling.

### Consumer B: Shipment Request

Characteristics:
- Calls external HTTP API with 120 req/s quota.
- Per-request latency can be high; timeout outcomes sometimes uncertain.
- Needs idempotency, retry budgets, and reconciliation.

Design:
- Separate consumer group with independent offsets/lag.
- Bounded concurrency derived from quota, latency, and processing time—never give every pod 120 req/s.
- Global limiter or controlled quota allocation across all replicas.
- On partner 429s, slow sending rate and retain backlog safely.
- Pass `shipmentOperationId` as provider idempotency key where supported.
- DLQ/manual intervention for permanent failures without breaking shipment lifecycle order.
- Monitor oldest request age and pending shipment count.

**Lesson learned:** sharing 24 Kafka partitions does not mean two consumer groups should share the same replica or worker-thread counts. One group is bounded by PostgreSQL throughput and ordering; the other is bounded by API quota and latency.

## 28. Illustrative Sizing Problem

System parameters:
- Topic with 16 partitions; group currently runs 4 consumer pods.
- Each pod averages 400 events/second when downstream is healthy and partitions are balanced.
- Producer ramps to 2,400 events/second.
- Database sustains 2,000 writes/second.
- Each event requires one DB write.

Analysis:
1. With 4 pods, theoretical consumer capacity is 1,600 events/second: lag grows ~800/second.
2. Scaling to 6 pods gives theoretical consumer-side 2,400/second; yet the database only sustains 2,000/second.
3. Thus total **completed events** cannot sustainably reach 2,400/second without improving the DB or changing the write model.
4. Scaling to 16 pods will not bypass the DB limit; it can trigger lock/connection contention and cut throughput.
5. Optimize batching, queries/indexes, data partitioning, or DB usage while managing ingress/backlog/age SLOs.

These numeric assumptions only illustrate capacity reasoning, not Kafka or PostgreSQL benchmarks. Production decisions require measuring steady-state, p99 latency, spikes, retries, skew, and headroom.

## 29. Testing Load, Rebalances, and Fault Tolerance

A testing strategy before scaling up:

**Scenario A — Partition balance**
- Generate test data with production-like key distribution.
- Inspect assignments and per-partition lag/throughput.
- Compare 2, 4, 8 consumer members and identify diminishing returns.

**Scenario B — Hot key**
- Route 60–80% of traffic to one key/tenant.
- Identify the hot partition, backlog age, and memory usage.
- Verify whether adding replicas actually lowers that key's age.
- Propose a new shard key only if it preserves business ordering.

**Scenario C — CPU-bound**
- Increase payload complexity at constant input rate.
- Monitor CPU throttling, GC, processing time, and lag.
- Benchmark workers and CPU limits together.

**Scenario D — DB/provider-bound**
- Constrain DB writes or HTTP quotas under controlled conditions.
- Scale replicas and confirm rate limiters/backpressure cap load.
- Verify retries do not cause 429/503 storms.

**Scenario E — Rebalance/rolling deploy**
- Add/remove members while actively processing events.
- Kill a member after side-effect commit but before offset commit.
- Verify replay creates zero duplicate side effects.
- Measure rebalance duration and recovery progress.

**Scenario F — Poison message**
- Inject one malformed record followed by valid records.
- Verify DLQ/retry budget, zero record loss, and ordering policy.
- If pausing partitions, ensure alarms/owners can respond.

**Scenario G — Backlog recovery**
- Pause downstream briefly to build a backlog.
- Re-enable downstream and measure catch-up time.
- Inspect retention, pending age, connection pools, and DLQ backlog.

Test in authorized environments with representative workloads. Never arbitrarily inject overload traffic into production; any production chaos/load canary requires formal approval and safety limits.

## 30. Common Anti-Patterns

**"Lag is growing, so add pods."** When partition ceilings or downstream limits are saturated, adding pods only adds cost, rebalances, and connection contention.

**"100 partitions guarantees 100x throughput."** Brokers, CPU, DBs, networks, key skew, and consumer logic can set a far lower ceiling.

**"Give every replica its own consumer group so all replicas stay busy."** That makes every replica read every event and duplicate side effects, rather than scaling one logical consumer.

**"Commit right after poll."** If records are not yet durably processed, crashes lose work.

**"Use a worker pool and commit the highest completed offset."** A still-pending lower offset can be skipped after restart.

**"Key all messages by `tenantId`."** Large tenants create hot partitions; determine whether ordering is truly per-tenant or per smaller aggregate.

**"Increasing partition counts has no effect on business semantics."** Key mappings can change, impacting per-key ordering during migration.

**"Async has no limits."** Queues only defer pressure; backlogs have retention limits and costs, and downstream quotas remain.

**"Retry every error."** Permanent errors never self-heal; unbounded retries block partitions and add load.

**"Exactly-once only takes a Kafka flag."** Side effects in DBs, email, or HTTP still need idempotency/transactions/reconciliation across boundaries.

**"Track only total lag."** One hot partition can breach SLOs for critical events even while total lag looks moderate.

**"Maximize polled message count."** Poll rate does not equal successfully processed events.

**"Setting `concurrency=100` with 8 partitions will clear lag."** Useful concurrency is bounded by partition assignment and workload; one member can own multiple partitions without multiplying capacity.

## 31. Consumer Scaling Design Checklist

Before increasing replicas/concurrency, verify:

### Data and Ordering
- [ ] Partition/shard/message-group keys reflect true business ordering boundaries.
- [ ] Key cardinality and traffic distribution have been measured.
- [ ] Impact of increasing partitions/resharding on key mapping and consumer state is understood.
- [ ] Handlers tolerate duplicates, replays, and out-of-order events per contract.

### Capacity
- [ ] Measured input rate, completion rate, peaks, and backlog age.
- [ ] Classified bottleneck as CPU, I/O, DB, external API, or skew.
- [ ] Benchmarked per-partition/worker rates and downstream limits.
- [ ] Set max in-flight, queue, connection pool, rate limit, and retry budgets.
- [ ] New replicas actually receive useful partitions/work.

### Processing Safety
- [ ] Offsets/acks confirm only after durable completion.
- [ ] Worker concurrency preserves ordering or explicitly handles reordering.
- [ ] Tested shutdown/rebalance draining and revoke callbacks.
- [ ] Poison/retry/DLQ policies have owners and avoid infinite stalls.
- [ ] Idempotency keys match business operations.

### Operations
- [ ] Autoscaling has cooldowns and caps aligned with real capacity.
- [ ] Dashboards show per-partition lag, oldest age, p95/p99, rebalances, and backend saturation.
- [ ] Downtime catch-up scenarios and retention-breach plans exist.
- [ ] Runbooks exist to throttle concurrency when downstream overloads.
- [ ] Ownership assigned for consumer groups, topics, brokers, and downstream services.

## 32. Practical Exercises

### Exercise 1 — Parallelism Ceiling

Topic `orders.events` has 12 partitions. Consumer group `order-projection` runs 3, then 6, 12, and 18 pods. Describe typical partition assignments, active consumers, and why 18 pods is not inherently better than 12.

### Exercise 2 — Choosing a Partition Key

Events are `OrderCreated`, `OrderReserved`, and `OrderPaid`. Business rules require applying state transitions in order per order. Compare keys `orderId`, `tenantId`, and random UUID; explain pros/cons regarding load skew and ordering.

### Exercise 3 — Catch-Up Time

Producers write 1,800 events/second; consumers sustainably process 2,200 events/second; current backlog is 120,000 events. Calculate theoretical backlog drain time at constant rates. List three factors making real catch-up slower.

### Exercise 4 — Async Offset Commit

A partition has offsets 100, 101, 102. Workers finish 101 and 102 before 100. Decide which offset can be safely committed under the contiguous completion rule and explain what happens on consumer restart.

### Exercise 5 — Workload-Bound Scaling

There are 16 partitions, 8 consumer pods, and an API provider capped at 80 requests/second. Each pod sets a local limiter of 80 requests/second. Explain the problem, propose a total cap mechanism, and specify verification metrics.

### Exercise 6 — Rebalancing During Slow Processing

A handler takes 7 minutes while `max.poll.interval.ms` is 5 minutes in an illustrative setup. Redesign polling/processing or task handoff to avoid continuous rebalances without dropping records.

### Exercise 7 — Poison Events and Ordering

An event missing a required field sits at offset 400, followed by updates to the same order. Design retries, DLQ/quarantine, offset policy, and how to prevent order state from advancing past the broken event.

### Exercise 8 — Broker Comparison

For the same notification-sending workload, identify parallelism mechanics across Kafka partitions, RabbitMQ competing consumers, SQS Standard, and SQS FIFO message groups. What constraints differ for ordering/duplicates?

### Exercise 9 — Autoscaling

Design a scaling policy from 2 to 12 pods based on oldest unprocessed age and completion throughput. Include cooldowns, `maxReplicas` aligned with partition counts, DB capacity, and safe draining on scale-down.

### Exercise 10 — End-to-End Business Flow

A consumer receives `PaymentCaptured`, updates a database, and calls an invoicing service. Describe inbox/idempotency, transactional boundaries, and crash scenarios between DB commit, invoice call, and offset commit.

## 33. Key Takeaways

- **Partition/shard/message-group counts and key distribution bound true parallelism, not pod count alone.**
- **Kafka consumer groups normally assign each partition to one member; scaling past partition counts yields no throughput from extra replicas alone.**
- **Partition keys are ordering and hot-key risk decisions**, based on aggregate boundaries and traffic distribution.
- **CPU-bound, I/O-bound, DB-bound, and external API-bound workloads require distinct concurrency strategies.**
- **Measure completed processing rates and message age**, not only poll rates or total lag.
- **Adding consumers can worsen downstream congestion** without connection/rate/concurrency budgets.
- **Polling/committing/rebalancing are part of correctness**: premature acks lose work, while improper parallelization breaks order.
- **Backpressure must bound buffers and keep backlogs in durable storage**, not shift them unboundedly onto the heap.
- **Idempotency and reconciliation are operational prerequisites under replays/duplicates**; never assume Kafka exactly-once covers external side effects.
- **Autoscaling must account for partition ceilings, skew, rebalances, startup, and shutdown**, rather than reacting blindly to one lag chart.
- **Each queue/stream platform has distinct semantics**: never blindly copy Kafka rules to RabbitMQ, SQS FIFO, or Kinesis.

A well-scaled consumer architecture **does not just read faster**—it **correctly completes more work within resource limits and business contracts**, while knowing how to slow down, recover, and handle duplicates when operating conditions shift.

### References

- Apache Kafka — Consumer Configuration: https://kafka.apache.org/documentation/#consumerconfigs
- Apache Kafka — Design and Consumer Groups: https://kafka.apache.org/documentation/#design
- Spring for Apache Kafka — Reference Documentation: https://docs.spring.io/spring-kafka/reference/
- Kafka Streams — Core Concepts: https://kafka.apache.org/documentation/streams/core-concepts
- RabbitMQ — Consumer Prefetch: https://www.rabbitmq.com/docs/consumer-prefetch
- AWS SQS — FIFO Queue Logic: https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/FIFO-queues-understanding-logic.html
- AWS Kinesis Data Streams — Key Concepts: https://docs.aws.amazon.com/streams/latest/dev/key-concepts.html
- Kubernetes — Horizontal Pod Autoscaling: https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/
- KEDA — Kafka Scaler: https://keda.sh/docs/latest/scalers/apache-kafka/
- Google SRE Book — Addressing Cascading Failures: https://sre.google/sre-book/addressing-cascading-failures/

Examples, formulas, and configurations in this lesson support architectural reasoning. Verify Kafka client, Spring Kafka, broker, autoscaler plugin versions, and real workload traits before applying to production.
