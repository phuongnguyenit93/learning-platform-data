# Managing Read Data Replicas and Consistency Requirements

## Objectives

A system can create data replicas to serve queries without forcing every read operation to run against the primary write location. Read replicas help distribute load, shape data models for queries, and decouple consumers from the data-owning component's storage structure. However, replicas can lag behind the source, so two consecutive reads might observe different states.

Loose coupling design requires managing both sides: **who owns the original data and what consistency contract readers are allowed to expect**. If an API merely says "read order" without describing freshness, update ordering, or post-write behavior, callers may inadvertently rely on stale data as if it were the latest.

This lesson explains the role of read replicas, consistency guarantee levels, how to express requirements per use case, and how to handle replication lag. The focus is on keeping data contracts clear so read implementations can change without causing other components to misinterpret business state.

After this lesson, you will be able to:

- Distinguish authoritative data sources from read replicas or projections.
- Explain why read replicas can lag and the impact of that lag.
- Choose consistency levels suited to the requirements of each operation.
- Design read-your-writes behavior, monotonic reads, and staleness bounds.
- Test, monitor, and handle situations where read replicas have not caught up with the source.

## 1. Distinguishing Original Data from Read Replicas

In a system, one component should have clear ownership over data and the rules for updating it. That owner is usually considered the source of truth. Read replicas are derived from this source to serve querying, reporting, or search needs.

For example, the order service manages order statuses and writes changes to the primary database. A read replica may replicate data from the primary database to serve order list queries. Another projection may combine order, customer, and shipping information into a structure convenient for a customer support screen.

Concepts to distinguish:

- **Source of truth:** the place that decides valid states and accepts official changes.
- **Read replica:** a data copy maintained from the source database, usually sharing a schema close to the source and serving read queries.
- **Read model or projection:** a data structure built for a specific query purpose; may aggregate, rename, or transform source data.
- **Cache:** temporary storage of results or data to reduce access cost; data may expire or be evicted and require reloading.
- **Snapshot:** a capture of state at a point in time or a specific data version.

All these forms may hold copied data, yet they have different lifecycles and contracts. Read replicas typically replicate changes at the database level. Projections are built around query models. Caches typically prioritize speed and have expiration policies. Snapshots represent a fixed version.

A read replica does not become authoritative merely because it contains the same fields as the source. If readers are allowed to edit a replica and treat that edit as official business state, the system ends up with multiple data owners and struggles to determine which outcome is correct.

## 2. Why Create Read Replicas?

A system may create read replicas for several reasons:

1. **Distributing read load:** heavy reporting or large list queries do not consume all resources of the write handler.
2. **Organizing data for query needs:** projections can pre-store totals, delivery statuses, or aggregated information to avoid many joins.
3. **Isolating internal models:** consumers read through an appropriate contract or read model without needing to know write table structures.
4. **Supporting independent scale and ownership:** the data-owning team can provide an event stream or read API for multiple consumers.
5. **Serving specialized queries:** full-text search, analytics, or dashboards can use dedicated read stores suited to those query types.

High-level diagram:

~~~mermaid
flowchart LR
    C[Command / write operation] --> W[Write service]
    W --> DB[(Authoritative data source)]
    DB --> R[Replica sync]
    R --> RR[(Read replica)]
    RR --> Q[Read API]
    Q --> U[Consuming application]
    DB --> E[Outbox / change events]
    E --> P[Projection consumer]
    P --> RM[(Read model)]
    RM --> Q2[Query API]
    Q2 --> U
~~~

Read replicas and projections can be implemented in different ways. What they share is that read data is derived from an authoritative source, requiring clear rules for updates and freshness.

Read replicas also carry costs: extra infrastructure, storage, sync pipelines, lag monitoring, error handling, and consistency testing. Do not create replicas simply because a component wants to avoid calling the data owner's API. When load is low and queries are simple, reading through the official API can be easier to understand and require less operations.

## 3. Understanding Replication Lag and Stale Data

When a change is written to the source, replicas take time to receive and apply it. The interval between when the source commits a change and when the replica reflects it is called replication lag or projection update lag.

Example:

1. A customer places an order; the order service writes status `PLACED` to the primary source.
2. The source confirms the transaction succeeded.
3. The projection updates the order list after receiving the event.
4. In the interval between step 2 and step 3, querying the read model may still return the old status or not show the order yet.

This is not necessarily a data bug. It is a consequence of asynchronous updates. Problems arise when the contract fails to state this and consumers assume every query immediately reflects the just-completed write.

Lag can be caused by:

- Queues or event streams backing up.
- Replicas having to apply more transactions than current capacity allows.
- Consumers failing, stopping, or needing retries.
- Network, resource, or storage failures.
- A large event or time-consuming projection transformation.
- Maintenance tasks, deployments, or schema changes slowing updates.

Distinguish **normal lag** from **stuck consumers or lost data**. A replica updating slowly yet continuing to make progress differs from a projection that has stopped receiving events. Systems must therefore track watermarks, applied versions, last event timestamps, and queue depths.

## 4. Consistency Requirement Levels

Not every read operation needs strictly latest data. The right consistency level depends on the decision the consumer will make based on the result.

### 4.1. Strong Consistency

Under strong consistency, read operations must observe committed state according to the system's consistency order, including writes completed prior to the read under the chosen guarantee. A read must not return stale state if the contract requires reading the latest.

This level fits decisions where stale data causes direct consequences, such as:

- Checking account balances before approving financial transactions.
- Checking final stock before confirming a reservation when business rules prohibit overselling.
- Checking ownership or current status before a sensitive operation.
- Verifying a state transition whose precondition must be evaluated on the latest data.

Implementation may involve reading from the primary source, using transactions with appropriate isolation levels, or synchronous mechanisms ensuring the replica has applied the required version. Merely routing queries to a read replica does not guarantee strong consistency.

### 4.2. Eventual Consistency

Under eventual consistency, if no new changes arrive and synchronization continues operating, replicas will gradually converge toward the source's state. A query during updates may observe stale data.

This level fits places where lag is acceptable, such as:

- Revenue summary dashboards.
- Recent activity lists.
- Product search filters.
- Operational reports updated in batches or via events.
- Analytics metrics not used to settle transactions.

Eventual consistency does not mean "data can stay wrong forever." The system needs convergence conditions, retry handling, detection of lost events, and mechanisms to rebuild projections when needed.

### 4.3. Bounded Staleness

Some use cases tolerate delayed data but need clear bounds. For example, a shipment status screen might tolerate a few seconds of lag, while a revenue dashboard might tolerate several minutes.

The contract must express thresholds via concrete measurements, such as:

- Up to which timestamp or version data has been applied.
- Maximum lag committed by the system under normal operation.
- Behavior when thresholds are exceeded: read primary source, return temporary error, mark data as stale, or let users proceed with a warning.

Avoid vague phrases like "near real-time data" without measurable meaning and fallback behavior when targets are missed.

### 4.4. Session Consistency

A user may need reads within the same session not to regress to older states than what they have already seen. For instance, after a screen shows an order is confirmed, the next page load should not show an earlier status simply because the request hit a slower replica.

A related guarantee is **monotonic reads**: within a session, observed data never goes backward to an older version than previously observed.

This can be implemented by tracking the minimum version observed, routing the session to sufficiently up-to-date replicas, or using a read source with suitable guarantees. Relying solely on sticky sessions reduces switching between replicas, yet does not guarantee a replica catches up if it falls behind.

## 5. Read-Your-Writes: Reading Changes Just Written

**Read-your-writes consistency** guarantees that a user or business flow can read changes it just wrote once the write is confirmed.

For example, a customer updates a shipping address and receives confirmation. If the next screen reads from a replica that has not received the change yet, the customer might see the old address. This erodes trust and prompts the user to retry updating.

Several implementation approaches:

1. **Read back from primary source:** after writing, the next read goes to the authoritative source.
2. **Wait for replica to reach required version:** writes return a version or commit position; reads only use replicas that have applied at least that version.
3. **Attach a consistency token:** the writer returns a token, and the reader sends this token to require data at least as fresh as the written version.
4. **Hold write results in session:** the UI temporarily displays confirmed results while the read model converges, with clear rules on when to replace with read data.

Example contract:

~~~java
record WriteReceipt(
    OrderId orderId,
    long committedVersion
) {}

record ReadRequirement(
    long atLeastVersion
) {}

Optional<OrderSummary> findOrder(
    OrderId orderId,
    ReadRequirement requirement
);
~~~

In this example, `committedVersion` is a version milestone meaningful to the data source. The Read API must define how it is interpreted and what to do if no replica has reached that milestone yet. Do not use arbitrary version numbers if components do not share the same understanding of ordering.

If waiting is not possible, the API can read from the primary source or return a "not yet ready at required version" status. Returning stale data silently violates the read-your-writes commitment.

## 6. Choosing Consistency Levels per Use Case

Do not apply a single consistency level across the entire application. Different operations have different consequences when data is stale.

| Use Case | Usually Suitable Requirement | Reason and Suggested Behavior |
|---|---|---|
| Payment confirmation | Strong consistency against authoritative source | Do not make transaction decisions from a lagging projection |
| Reserving last item in stock | Strong consistency or atomic operation at stock owner | Prevent two orders from claiming one stock unit |
| Screen after profile update | Read-your-writes | Users need to see changes just confirmed |
| Recent orders list | Read-your-writes or session consistency | Prevent newly created orders from disappearing right after creation |
| Product search | Eventual consistency or bounded staleness | Delayed price/stock updates acceptable within stated limits |
| Revenue dashboard | Eventual consistency with watermark | Aggregated figures can lag but must show up to what time data covers |
| Audit reports | Fixed snapshot or defined consistent version | Readers need to reproduce the exact same dataset when reviewing reports |

This table is a starting point, not an absolute rule. For instance, a search screen might display estimated stock from a projection, while the "Place Order" button must still confirm reservation at the authoritative inventory service. Informational displays may tolerate staleness; write decisions must check the latest conditions.

## 7. Designing Read Contracts to Publish Freshness

A read API should tell callers what kind of data and consistency guarantee it provides. This can be expressed in contract documentation or result types:

~~~java
enum Freshness {
    CURRENT,
    MAY_BE_STALE
}

record ReadMetadata(
    Instant generatedAt,
    long sourceVersion,
    Freshness freshness
) {}

record ReadResult<T>(
    T data,
    ReadMetadata metadata
) {}
~~~

`generatedAt` indicates when the projection was created or updated as defined by the system. `sourceVersion` identifies which source version has been applied. `freshness` expresses a classification defined by the contract; it does not replace lag metrics or thresholds.

For a dashboard API, results may include a watermark:

~~~java
record SalesDashboard(
    Money revenue,
    long orders,
    Instant dataThrough
) {}
~~~

The `dataThrough` field tells users up to what point in time figures were aggregated. When data updates asynchronously, showing this timestamp is far more helpful than a vague label like "live".

Do not add metadata to every response if callers do not need it. Publish it when users or consuming components need to make decisions based on freshness. For internal APIs, contract documentation can state consistency levels without repeating metadata in every result.

## 8. Handling Situations When Read Replicas Lag Behind

Consistency contracts must specify behavior when replicas do not meet requirements. Options include:

- **Fallback to primary source:** suitable for critical queries when extra load is tolerable; avoid turning the primary source into a bottleneck.
- **Wait until version is reached:** suitable when lag is normally short and callers can wait within a bounded timeout.
- **Return not-fresh-enough status:** suitable when callers can retry or display a pending state.
- **Return stale data with metadata:** suitable for informational screens or reports that tolerate lag.
- **Reject write decisions:** if data is not fresh enough to verify invariants, delegate the decision to the authoritative component.

Do not silently fall back to stale data when callers require latest data. Likewise, do not fall back to the primary for every query without accounting for load, as a replica outage could shift all read traffic onto the write source.

Example handling per contract:

~~~java
ReadResult<OrderSummary> readOrder(
    OrderId id,
    ConsistencyRequirement requirement
) {
    return switch (requirement) {
        case EVENTUAL -> readModel.find(id);
        case READ_YOUR_WRITES -> readModel.findAtLeast(
            id,
            currentSessionVersion()
        );
        case STRONG -> authoritativeStore.findCurrent(id);
    };
}
~~~

This code illustrates categorizing requirements. Real implementations must define timeouts, replica selection, version checks, and error reporting when requirements cannot be met.

## 9. Managing Projection Updates and Events

When read models are updated from events, data flows must ensure projections can converge properly.

A typical workflow:

1. The data-owning service writes changes to the authoritative source.
2. In the same transaction, write an event to an outbox, or use a mechanism ensuring events are published after commit.
3. Consumers read events and update projections.
4. Consumers record the processed position or version.
5. The Read API serves queries from projections and supplies freshness metadata if needed.

Key technical requirements:

- **Idempotency:** reprocessing the same event must not double-count or corrupt data on the second pass.
- **Ordering:** if events for the same entity must follow sequence, preserve or check versions.
- **Tombstones:** data deletions must be represented so projections do not accidentally recreate records from older events.
- **Retries and dead-lettering:** transient errors are retried; unprocessable errors route to investigation flows.
- **Rebuild:** ability to reconstruct projections from the source or event log when projection logic changes or data becomes corrupted.
- **Schema evolution:** consumers must handle event versions under agreed compatibility policies.

For example, if a projection receives version 12 and then receives version 11, it must not overwrite newer state with older data. You can check event versions before applying, or ensure ordered processing per entity key.

If a projection performs incremental aggregations, duplicate handling requires special care. Receiving the `OrderPaid` event twice must not double revenue. Consumers can track processed event IDs, or design updates whose outcome is determined from state and version.

## 10. Monitoring Lag and Detecting Desynchronization

Bounded consistency cannot be promised without measuring replica state. Useful metrics include:

- Time from source commit until the projection applies the change.
- Latest version or log sequence number of the source and of each replica.
- Timestamp of the last processed event.
- Pending message count and age of the oldest message.
- Error rate, retries, and dead-lettered messages.
- Wait time to satisfy read-your-writes.
- Rate of queries falling back to the primary source.

Distinguish measured lag from record creation time. A projection may have just updated some new records while still lagging behind on another partition. Watermarks must reflect the actual scope guaranteed—for example, per partition, tenant, or data source.

When lag exceeds thresholds, systems should have clear behavior: operational alerts, query throttling, routing critical requests to the primary source, or notifying users that data is stale. Do not keep displaying an "up to date" badge when watermarks no longer meet the contract.

## 11. Testing Consistency Requirements

Tests should verify observable behavior from the consumer's perspective, not just check that a consumer called a projection update method.

Scenarios to test:

1. **Read after write:** after a write is confirmed, do queries satisfy read-your-writes when required by the contract?
2. **Lag:** when projections are behind, does the API return stale data, wait, fall back, or report not-ready per contract?
3. **Monotonic reads:** can a session that observed a newer version later receive an older version?
4. **Duplicate events:** does a consumer processing the same event twice inflate metrics twice?
5. **Out-of-order events:** does an older-version event arriving late overwrite newer state?
6. **Lost or failed events:** can they be detected, retried, and used to rebuild projections?
7. **Data deletion:** are tombstones applied properly without old events resurrecting deleted records?
8. **Schema changes:** do old and new consumers handle transition periods smoothly?

You can use test fixtures with controlled versions. For example, write version 21, hold the projection at version 20, and confirm the Read API does not claim data satisfies `atLeastVersion=21`. Then advance the projection to 21 and confirm queries return the new state.

Integration tests should run against real replicas or brokers in an appropriate environment to verify sync assumptions. Unit tests for projection logic are useful, yet insufficient to prove real replication pipelines meet SLAs.

## 12. Common Mistakes

**Treating read replicas as authoritative sources.** Replicas are derived from sources. To change business state, send commands to the data-owning component.

**Assuming read replicas are always up to date.** Replicas can lag. Define freshness requirements and behavior when targets are missed.

**Using eventual consistency for every decision.** Dashboards can tolerate stale data, while payment confirmation or stock reservation must check authoritative state.

**Calling data "real-time" without defining thresholds.** Specify watermarks, maximum lag, or behavior when thresholds are exceeded.

**Using only sticky sessions to guarantee read-your-writes.** Session affinity does not guarantee the replica has applied the latest commit. Use version tokens, primary reads, or version-wait mechanisms.

**Ignoring duplicate and out-of-order events.** Projections can become wrong even when every individual event is valid. Use idempotency, versioning, and rebuild strategies.

**Optimizing read load while ignoring operational cost.** Replicas and projections add infrastructure, monitoring, recovery, and testing. Add them only when benefits match actual needs.

## Conclusion

Read replicas help distribute load and organize data for queries, yet do not automatically guarantee the latest data. Good design clearly designates authoritative sources, specifies consistency levels per use case, and defines behavior when replicas lag behind. Read-your-writes, monotonic reads, bounded staleness, version tokens, idempotency, and watermark monitoring turn consistency requirements into verifiable contracts. When consumers know how stale read data can be and what to do in that case, components can change how replication and queries are implemented while still collaborating as expected.
