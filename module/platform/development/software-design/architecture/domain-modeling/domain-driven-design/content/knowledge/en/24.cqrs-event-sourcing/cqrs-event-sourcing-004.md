# Event Sourcing: Storing Event Streams to Reconstruct State

In a banking system, the current account balance might be 1,500,000 VND. Looking at this number alone, we do not know when the account was opened, where deposits came from, how much was withdrawn, which transactions were reversed, or why the balance changed. If the system records events such as account opened, money deposited, money withdrawn, and transaction adjusted, we can reconstruct the account state by applying those events sequentially.

**Event Sourcing** is a storage organization approach in which the sequence of events that occurred is treated as the authoritative source of data. Instead of overwriting only the latest state, the system appends immutable events to an event stream. Current state is reconstructed by reading and applying events in the exact order they occurred. Snapshots can be created to speed up state restoration, yet snapshots are only an optimization; the event stream remains the authoritative history.

In Domain-Driven Design (DDD), Event Sourcing can help preserve an Aggregate's change history, support explaining decisions, and build multiple read models. However, it is an architectural choice with significant costs: you must manage event versioning, concurrency, replay, schema evolution, projections, idempotency, and sensitive data. Not every system needs to store every change as events.

After this lesson, you will be able to:

- Explain Event Sourcing and how state is reconstructed from an event stream.
- Distinguish Event Sourcing from audit logs, event-driven architecture, and CQRS.
- Design per-Aggregate event streams and append events with an expected version.
- Reconstruct an Aggregate by applying events in order.
- Use snapshots to reduce replay cost.
- Manage event schema evolution and historical data.
- Build projections/read models and handle replay, duplicates, and ordering.
- Identify the limitations of Event Sourcing regarding transactions, integration, privacy, and operations.

## 1. The Core Idea of Event Sourcing

In traditional state-based storage, systems typically update a record to reflect the latest result:

~~~text
Account
  account_id = ACC-01
  balance = 1,500,000
~~~

After a deposit, the balance column is updated. The old value may no longer exist in the main table. To know why the balance is 1,500,000, the system has to rely on a transactions table, audit log, or another historical source.

With Event Sourcing, the system stores the facts that changed state:

~~~text
AccountOpened       openingBalance = 1,000,000
MoneyDeposited      amount = 800,000
MoneyWithdrawn      amount = 200,000
MoneyDeposited      amount = 100,000
MoneyWithdrawn      amount = 200,000
~~~

Current state is computed by sequential application:

~~~text
1,000,000
  + 800,000
  - 200,000
  + 100,000
  - 200,000
  = 1,500,000 VND
~~~

The event stream retains the recorded facts. When current state is needed, the application reads the stream and applies the events in order. When history needs explanation, the system can inspect individual events and their corresponding metadata.

### Events Are Facts That Happened

An event should describe a fact that happened in the domain, typically named in the past tense:

- AccountOpened
- MoneyDeposited
- MoneyWithdrawn
- OrderPlaced
- PaymentCaptured
- StockReserved
- SubscriptionCancelled

An event is not a future request. DepositMoney is a command requesting a deposit; MoneyDeposited is the fact confirming money was deposited. MoneyDeposited must not be recorded before business rules accept the command and the event append succeeds.

### An Event Stream Is the History of One Aggregate

In many DDD designs, each Aggregate has its own stream identified by the Aggregate ID:

~~~text
Stream: account-ACC-01
  version 1: AccountOpened
  version 2: MoneyDeposited
  version 3: MoneyWithdrawn
  version 4: MoneyDeposited
~~~

Events within a stream have a clear order. Version/sequence increases with each successfully appended event. Which stream an event belongs to and what version it has are essential details for reconstructing state and detecting concurrent writes.

An event store usually provides append-only operations: adding new events to the end of a stream. Already-written events must not be arbitrarily modified like ordinary state records.

## 2. How Does Event Sourcing Differ from Storing Current State?

The two storage approaches serve different goals.

| Criterion | State-based persistence | Event Sourcing |
|---|---|---|
| Authoritative data | Current state | Sequence of events |
| Updates | Usually overwrites fields or rows | Appends new events |
| History | Needs separate audit/history if retention is desired | Directly represented by the event stream |
| State restoration | Reads stored state | Replays events, optionally starting from a snapshot |
| Current queries | Usually direct | Usually via projections or snapshots |
| Model changes | State data migration | Must manage schema and meaning of historical events |
| Operational complexity | Usually lower | Higher: streams, replay, projections, versioning |

State-based persistence fits many CRUD applications and domains with simple history. Event Sourcing adds value when event history is a critical part of the domain, requiring state reconstruction, decision explainability, or multiple views from the same source of truth.

Do not choose Event Sourcing solely to get an audit trail. A separate audit log, history table, or temporal table can meet that need more simply if replaying Aggregates from events is not required.

## 3. Distinguishing Event Sourcing, Audit Logs, and Event-Driven Architecture

These three concepts often appear together, yet they are not synonymous.

### Event Sourcing

The sequence of events is the authoritative data source. State is built from events. If all projections are deleted, the system can rebuild them from the event stream.

### Audit Log

An audit log records who did what, when, and optionally before/after values. It serves auditing, investigation, or compliance. A system can still use a current-state table as its primary data source. An audit log does not necessarily contain enough information or the right design to replay into an Aggregate.

### Event-Driven Architecture

Event-driven architecture (EDA) is a communication style in which components emit and receive events to coordinate. An EDA system can still store current state in a relational database. Conversely, an Event Sourcing application can replay events internally without needing a distributed broker.

| Question | Event Sourcing | Audit log | Event-driven architecture |
|---|---|---|---|
| What is the source of truth? | Event stream | Can be another state table | Not prescribed |
| Can state be rebuilt from events? | Yes, that is the core principle | Not necessarily | Not necessarily |
| Is a message broker required? | Not mandatory | No | Common in distributed systems, though not mandatory |
| Primary goal | Store domain history and reconstruct state | Auditing and traceability | Coordinate components via events |

A system can combine all three: use Event Sourcing as the source of truth, audit metadata for access and sensitive changes, and emit Integration Events to other contexts.

## 4. Event Sourcing Does Not Mean CQRS

CQRS separates command (write) and query (read) processing models. Event Sourcing stores event sequences as the authoritative data source. The two techniques can be combined, yet they are conceptually independent.

- You can use CQRS without Event Sourcing: commands update a relational database, and projections are updated separately.
- You can use Event Sourcing without strict CQRS separation: the application replays streams to build Aggregates and serves some simple queries.
- You can combine both: commands append events; projection consumers build read models optimized per query.

Example:

~~~text
Command
  |
  v
Load Aggregate from Event Stream
  |
  v
Validate and Decide
  |
  v
Append New Events
  |
  +------------------------------+
                                 |
                                 v
                         Event Stream
                                 |
                   +-------------+-------------+
                   |             |             |
                   v             v             v
              Account View   Daily Report   Risk Projection
                   |             |             |
                   +-------------+-------------+
                                 |
                                 v
                              Queries
~~~

The event stream is the write data source. Read models are projections that can be rebuilt. Queries do not have to replay streams every time; doing so is usually too expensive.

## 5. Structure of an Event

A stored event typically has two parts: business payload and metadata for storage, tracing, and versioning.

Payload example:

~~~json
{
  "accountId": "ACC-01",
  "amount": "800000",
  "currency": "VND",
  "depositReference": "DEP-2026-00042"
}
~~~

Metadata can include:

~~~json
{
  "eventId": "evt-01J...",
  "streamId": "account-ACC-01",
  "streamVersion": 2,
  "eventType": "MoneyDeposited",
  "schemaVersion": 1,
  "occurredAt": "2026-11-18T09:30:00Z",
  "recordedAt": "2026-11-18T09:30:01Z",
  "correlationId": "cmd-...",
  "causationId": "cmd-deposit-..."
}
~~~

Commonly useful metadata fields:

| Field | Meaning |
|---|---|
| eventId | Unique identifier of the event |
| streamId / aggregateId | Stream or Aggregate owning the event |
| streamVersion | Position of the event in the stream |
| eventType | Name of the event type |
| schemaVersion | Version of the payload structure |
| occurredAt | Domain timestamp when the fact occurred |
| recordedAt | Timestamp when the event was recorded by the event store |
| correlationId | Groups operations belonging to the same flow |
| causationId | Command or event that directly caused this event |
| actor/source | Initiating user or component, if needed and permitted to store |

Do not confuse occurredAt with streamVersion. Clocks across machines can drift; ordering within a stream must rely on the sequence/version guaranteed by the event store.

### What Should the Payload Record?

An event should contain enough data to express the fact that occurred and allow required consumers to process it without guessing from already-changed current state.

For example, MoneyDeposited should contain amount, currency, and transaction reference. If the event only carries accountId, consumers must query another source to learn how much was deposited; the source data might have changed or become unavailable.

However, do not copy the entire Aggregate into every event. The payload should be sufficient for the event's meaning, history, and identified consumers. Personal or sensitive data must be minimized.

## 6. Command Processing Flow in Event Sourcing

Event Sourcing does not mean a command is immediately turned into an event upon receiving a request. The application must restore current state, apply domain rules to decide which events are permitted to occur, and then append those events.

General flow:

1. Receive a command, e.g., WithdrawMoney.
2. Read the Account's event stream.
3. Rehydrate the Aggregate by applying events in order.
4. Invoke domain behavior to evaluate the command against current state.
5. The Aggregate produces one or more new events if the command is valid.
6. The event store appends events with an expected version.
7. If appending succeeds, the command is accepted.
8. Projections update read models from the new events.

~~~text
WithdrawMoney(accountId, amount)
        |
        v
Event Store: load stream
        |
        v
Account Aggregate: rehydrate
        |
        v
Account.withdraw(amount)
        |
        +--> InsufficientFunds -> reject command
        |
        +--> MoneyWithdrawn event
                    |
                    v
             append(expectedVersion)
                    |
           +--------+--------+
           |                 |
        success            conflict
           |                 |
           v                 v
      command accepted   reload and decide again
~~~

An event is only considered a persisted fact once append succeeds. If a command is rejected, do not record a fake event such as MoneyWithdrawn. A separate audit/security event may be recorded for rejections if required by the domain or operational policy, but it must be distinguished from events representing successful state changes.

## 7. Reconstructing an Aggregate from an Event Stream

The process of reading an event stream and sequentially applying events to build current state is commonly called rehydration.

Suppose Account starts with a balance of 1,000,000 VND:

~~~text
v1 AccountOpened(openingBalance = 1,000,000)
v2 MoneyDeposited(amount = 800,000)
v3 MoneyWithdrawn(amount = 200,000)
v4 MoneyDeposited(amount = 100,000)
~~~

The system reconstructs the state:

~~~text
state0 = empty
state1 = apply(state0, AccountOpened)      -> balance 1,000,000
state2 = apply(state1, MoneyDeposited)      -> balance 1,800,000
state3 = apply(state2, MoneyWithdrawn)      -> balance 1,600,000
state4 = apply(state3, MoneyDeposited)      -> balance 1,700,000
~~~

This is the state after event v4. To process the next command, the Aggregate must be constructed from a state reflecting all committed events in the stream.

### Applying Events Differs from Deciding Events

Two responsibilities should be separated:

- **Decide:** evaluate a command against current state and decide which events to produce.
- **Apply:** apply an already-recorded event to transition state.

Decide can reject a command. Apply must faithfully reconstruct state from an existing event. Apply must not call APIs, read the current clock, or generate random numbers, because replaying the same events would produce different results.

Example:

~~~java
public final class Account {
    private AccountId id;
    private Money balance;
    private AccountStatus status;

    public List<AccountEvent> decide(WithdrawMoney command) {
        if (status != AccountStatus.OPEN) {
            throw new AccountNotOpenException();
        }
        if (command.amount().isZeroOrNegative()) {
            throw new InvalidAmountException();
        }
        if (balance.isLessThan(command.amount())) {
            throw new InsufficientFundsException();
        }

        return List.of(new MoneyWithdrawn(
            id, command.amount(), command.reference()
        ));
    }

    public void apply(AccountEvent event) {
        switch (event) {
            case AccountOpened e -> {
                id = e.accountId();
                balance = e.openingBalance();
                status = AccountStatus.OPEN;
            }
            case MoneyDeposited e -> balance = balance.add(e.amount());
            case MoneyWithdrawn e -> balance = balance.subtract(e.amount());
            case AccountClosed e -> status = AccountStatus.CLOSED;
        }
    }
}
~~~

This is illustrative Java code supporting pattern matching over a sealed hierarchy. Corresponding event and domain types must be defined. In real implementations, the Aggregate typically has a factory method to construct from event history and an explicit mechanism to retrieve pending events.

### Apply Must Be Deterministic and Repeatable

When replaying the same stream with the same version of event logic, the reconstructed state must be identical. Therefore, apply handlers should be deterministic state transitions:

- Do not call a live exchange-rate service when applying MoneyConverted if the event already recorded the exchange rate used.
- Do not read the current time to determine renewal dates if the event did not store the effective date.
- Do not send emails or call a payment provider during replay.
- Do not implicitly generate new events while applying history.

Side effects should run only during controlled command handling or projection/integration pipelines, never on every Aggregate reconstruction.

## 8. Event Store and Event Streams

An Event Store is the component that stores and retrieves event streams. It typically needs capabilities to:

- Create or read a stream by Aggregate ID.
- Return events in sequence/version order.
- Append a batch of events to the end of a stream.
- Check expected version to detect concurrent writes.
- Store metadata and schema versions.
- Support reading from a position or subscriptions/checkpoints for projections.
- Ensure appended events are durably persisted under a durability contract.

An Event Store is not simply a log table that any service can arbitrarily insert/update/delete. A clear contract is required to protect stream ordering and append-only semantics.

### An Illustrative Storage Schema

~~~sql
CREATE TABLE event_streams (
    stream_id VARCHAR(200) PRIMARY KEY,
    current_version BIGINT NOT NULL
);

CREATE TABLE stored_events (
    event_id UUID PRIMARY KEY,
    stream_id VARCHAR(200) NOT NULL,
    stream_version BIGINT NOT NULL,
    event_type VARCHAR(200) NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    metadata JSONB NOT NULL,
    recorded_at TIMESTAMP NOT NULL,
    UNIQUE (stream_id, stream_version)
);
~~~

This is just one illustrative layout. Dedicated Event Stores may use different structures. If building on a relational database, updating current_version and inserting events must occur within a transaction, with concurrency guards against simultaneous appends and a unique constraint on (stream_id, stream_version).

Do not merely read current_version and then insert events without locking or compare-and-swap. Two writers could both read version 10 and both attempt to write event version 11. The Event Store must ensure only one append succeeds.

## 9. Expected Version and Concurrent Writes

Suppose two commands both load Account at version 8. Both decide to emit events based on the same state:

~~~text
Writer A: expectedVersion = 8
Writer B: expectedVersion = 8
~~~

Writer A appends successfully, advancing the stream to version 9. Writer B must be rejected because expected version 8 is no longer valid.

An event store API might look like:

~~~java
public interface EventStore {
    EventStream read(StreamId streamId);

    AppendResult append(
        StreamId streamId,
        long expectedVersion,
        List<NewEvent> events
    );
}
~~~

Convention in this example: an empty stream has version 0; the first event is written at version 1. When appending, expectedVersion is the last version read by the caller. If the current version does not match, the Event Store returns a concurrency conflict.

Compare-and-swap SQL can be illustrated as follows:

~~~sql
UPDATE event_streams
SET current_version = :new_version
WHERE stream_id = :stream_id
  AND current_version = :expected_version;
~~~

The application must check the updated row count and insert the events in the same transaction. If the version update fails, the entire append must roll back.

### Conflicts Must Be Handled by Reloading and Re-deciding

Do not re-append old events with a new version without re-evaluating the command. The state has changed; a command that was valid before may no longer be valid.

For example, two people withdraw money concurrently:

- A withdraws 80, initial balance 100.
- B withdraws 50, also reading balance 100.
- A appends MoneyWithdrawn(80), succeeding.
- B appends with the old expected version, hitting a conflict.
- B reloads the stream; balance is now 20.
- B re-runs the decision to withdraw 50 and is rejected for insufficient funds.

Expected version protects append order for a single stream. It does not automatically protect invariants spanning multiple Aggregates, such as two accounts sharing an aggregate limit in another Aggregate.

## 10. Snapshots to Speed Up Recovery

A long stream can hold millions of events. Replaying the entire stream on every command can consume substantial time and resources. A snapshot stores the state built up to a specific version so the next read only needs to apply newer events.

Example:

~~~text
Event stream:
  v1 ... v5000
  v5001
  v5002
  v5003

Snapshot:
  state at version 5000

Rehydrate:
  load snapshot v5000
  apply events v5001, v5002, v5003
~~~

A snapshot is a cache/checkpoint of state. It does not replace the event stream and is not an independent source of truth. If a snapshot is corrupted or incompatible, the system can discard the snapshot and rebuild from events if full history remains available.

### What Should a Snapshot Contain?

A snapshot typically needs:

- Aggregate ID/stream ID.
- Last applied version.
- State needed to continue processing commands.
- Snapshot schema version.
- Creation timestamp and required metadata.

Example:

~~~json
{
  "streamId": "account-ACC-01",
  "streamVersion": 5000,
  "snapshotSchemaVersion": 2,
  "state": {
    "balance": "1500000",
    "currency": "VND",
    "status": "OPEN"
  }
}
~~~

When reading, ensure the snapshot version truly corresponds to the state inside the snapshot. Then replay only events with sequences greater than that version.

### When Should Snapshots Be Created?

There is no fixed threshold for all systems. Snapshots can be created:

- After a certain number of events.
- When streams are read frequently and replay becomes expensive.
- On a schedule or during maintenance tasks.
- When an Aggregate reaches a suitable business milestone.

Snapshotting too frequently increases write and management overhead. Snapshotting too rarely makes replays long. Measure rehydration time, stream length, and command frequency before choosing a strategy.

### Snapshots Must Be Verifiable

There should be tests comparing:

1. Full stream replay from the beginning.
2. Loading a snapshot at version N and replaying the remaining events.
3. Comparing the two final states.

If the results differ, either the snapshot or the apply logic has a bug. Never alter historical events just to match a faulty snapshot.

## 11. Projections and Read Models

Event streams are optimized for reconstructing Aggregates per stream. They are generally not optimized for queries such as:

- Finding all accounts with a balance above a threshold.
- Reporting daily deposit/withdrawal totals.
- Searching orders by customer name and shipping status.
- Calculating revenue by region, product group, or month.

A projection is the process of reading events and updating a read model tailored to queries. For example, an Account Balance projection maintains one row per account with current balance; a Daily Transactions projection maintains daily aggregations.

~~~text
Event Store
    |
    +--> Account Balance Projection
    |
    +--> Transaction History Projection
    |
    +--> Daily Cashflow Projection
    |
    +--> Risk Analytics Projection
~~~

Projections can have different structures because each query needs a different view. They are derived data and can be rebuilt from the event stream if design and retention permit.

### Projections Can Lag

Consumers may update read models after events are appended. During that window, the command side has succeeded while the query side has not yet reflected the new events. This is eventual consistency.

If the UI needs to show the new state right after a command, you can:

- Return the state or result from the command response.
- Read directly from the Aggregate/event stream for a specific query.
- Wait for the projection to reach the required checkpoint.
- Use read-your-writes tokens/versions so the client knows the projection has caught up.

Never assume every projection updates instantaneously just because an event was persisted.

## 12. Replaying and Rebuilding Projections

A benefit of Event Sourcing is the ability to replay events to recreate read models or introduce a new view.

For example, initially the system only has an Account Balance projection. Later, the team needs a report of daily deposit and withdrawal amounts. A new projection can be built by re-reading history:

~~~text
Event Store
    |
    v
Replay events from checkpoint 0
    |
    v
Daily Cashflow Projection
    |
    v
Read model populated
~~~

Replaying projections must not re-trigger external side effects. If a consumer both updates a read model and sends emails, replay could resend millions of emails. Separate projection handlers from notification handlers and replay only consumers that can safely reprocess events.

### Rebuilding Projections While the System Is Running

A safe rebuild procedure usually requires:

1. Create a new projection version or separate target table.
2. Choose the starting checkpoint/position.
3. Replay history up to a defined position.
4. Continue receiving new events while managing the gap between replay and live traffic.
5. Ensure no events are skipped and duplicates do not corrupt results.
6. Verify figures and switch queries to the new projection.
7. Retain the old projection for a period to roll back if needed.

Do not delete a production projection and replay directly in-place if rebuild takes long or lacks recovery safeguards.

## 13. Projection Idempotency and Checkpoints

Event delivery can often repeat. Consumers may receive the same event multiple times due to retries, process crashes, or broker redelivery. Projection handlers must be idempotent or store checkpoints/processed events so they do not double-count.

For example, a projection summing total deposits:

~~~text
MoneyDeposited(amount = 100)
~~~

If the event is processed twice, the total can jump to 200. Deduplicating by eventId or processing sequentially by stream version prevents this bug.

### Checkpoints

A checkpoint records how far a consumer has processed. It can be a global position issued by the event store, a broker partition offset, or a per-stream version depending on the system.

When updating the projection and checkpoint in the same transactional resource, they can commit together. If the projection resides in one database and the checkpoint elsewhere, a mechanism is needed to ensure events are neither lost nor misapplied.

### Duplicates and Gaps

Consumers should handle:

- An event with an already-processed eventId: ignore or return an idempotent result.
- An event with a version lower than the applied version: ignore per policy once confirmed as duplicate/stale.
- An event with a version higher than the next expected version: detect a gap, wait for the missing event, or rebuild from source.
- An event with the same version but a different payload: treat as a severe data error and investigate.

Do not rely solely on timestamps to deduplicate or determine ordering.

## 14. Event Schema Evolution

Stored events can live for many years. During that time, the domain model and codebase change. An older event may lack a field required by new code, field names may change, or a concept's meaning may be refined.

This is one of the biggest challenges of Event Sourcing: the new system must read history recorded under prior schema versions.

Old event example:

~~~json
{
  "eventType": "MoneyDeposited",
  "schemaVersion": 1,
  "amount": "100000"
}
~~~

A new version needs to add currency and deposit channel:

~~~json
{
  "eventType": "MoneyDeposited",
  "schemaVersion": 2,
  "amount": "100000",
  "currency": "VND",
  "channel": "BANK_TRANSFER"
}
~~~

You cannot assume all historical events automatically contain new fields.

### Common Strategies

**Backward compatibility:** add optional fields with clear defaults, preserve the meaning of old fields, and avoid arbitrary renames.

**Upcasting:** transform old schema events into the representation understood by current code at read time. Upcasters are typically pure, deterministic transformations that do not modify original events.

**Event versioning:** store schema version or event type version so serializers know how to read them.

**New event types:** when business meaning changes significantly, create a new event instead of reusing an old name with different semantics.

**Controlled migration:** only with strong justification, transform historical data through a backed-up, verified, and audited procedure. Do not directly mutate historical events in untraceable ways.

### Upcaster

For example, event version 1 lacks currency, yet the old domain guaranteed every account in the stream used only one default currency:

~~~java
public MoneyDepositedV2 upcast(MoneyDepositedV1 oldEvent) {
    return new MoneyDepositedV2(
        oldEvent.accountId(),
        oldEvent.amount(),
        CurrencyCode.VND,
        DepositChannel.UNKNOWN
    );
}
~~~

Only use a default such as VND if historical rules truly guarantee it. Never guess missing data. If the right value cannot be determined, keep an unknown state, look up another authoritative source, or execute a verified migration.

Upcasters should not call external APIs or depend on current data, because the same historical event must convert consistently on every replay.

## 15. Changing Business Meaning Is Harder Than Changing Schema

Adding a field can be handled with an upcaster. However, if business meaning changes, replaying history under new rules can produce results different from the decision originally accepted at the time.

For example, previously withdrawal fees were 1%. From a new date onward, the policy changed to 1.5%. If the event only stored MoneyWithdrawn(amount) and on replay the system recalculates the fee using the current policy, history will be misinterpreted.

Events must store the facts needed to explain what happened:

- Calculated amount.
- Currency.
- Policy/rate or policy version applied if needed.
- Effective date.
- Transaction reference.

Not every event needs to store the entire rule engine. However, events must hold enough data to restore accepted facts rather than recalculating history with current policies when doing so changes the outcome.

## 16. Immutable Events and Sensitive Data

Event Sourcing stores long-lived history, so personal or sensitive data must be considered from the initial design.

If events contain names, emails, addresses, ID numbers, or payment data, editing or deleting them later can be difficult because event streams are designed to be append-only.

Some design directions:

- Store only the minimum data needed for domain meaning.
- Use references to sensitive profiles managed in a place with proper retention policies.
- Encrypt sensitive data and manage keys separately.
- Separate sensitive payloads from non-sensitive event parts.
- Use tokens instead of card numbers or payment secrets.
- Have deletion/anonymization workflows compliant with legal obligations and product requirements.
- Consider crypto-shredding when the encryption architecture allows revoking decryption capability for a subject.

Crypto-shredding does not automatically satisfy all deletion obligations. You must check replicas, snapshots, projections, backups, logs, message brokers, and downstream systems. Do not put personal data into events simply because it is convenient for projections.

## 17. Event Sourcing and Transactions

Within one command, appending new events for an Aggregate must be atomic: either the entire batch of events is appended, or none are appended. If a command produces two related events, only the first event must never be persisted alone.

For example, a withdrawal command may emit:

~~~text
MoneyWithdrawn
WithdrawalFeeCharged
~~~

If both events describe one domain decision that must be recorded as a unit, the Event Store must append them atomically to the stream. If the second event fails while the first already exists, the Aggregate can fall into an unintended state.

Event Stores usually provide appending multiple events at once with an expected version. If self-implementing on a relational database, checking the version, updating the stream version, and inserting all events must occur in the same database transaction.

### One Stream Is Not a System-Wide Transaction

Atomic append on one stream does not guarantee atomic appends across multiple streams simultaneously. If a use case needs to write events to two Aggregates, you must decide:

- Can both streams be placed in the same database transaction?
- Should a single Aggregate own the shared invariant?
- Can eventual consistency be accepted and coordinated with a Saga?
- Is a command/Process Manager needed to track progress?

Never assume an Event Store supports transactions across all streams unless its contract explicitly states so.

## 18. Event Sourcing and Integration Events

Events in an event stream typically serve to reconstruct Aggregates inside a Bounded Context. Integration Events are contracts published for other contexts to react to. The two event types can be related, yet they do not have to be identical.

Example:

~~~text
Internal stream event:
  OrderPlaced
    - orderId
    - buyerAccountId
    - pricingPolicyVersion
    - internalDiscountBreakdown

Published integration event:
  SalesOrderAccepted
    - orderReference
    - acceptedAt
    - fulfillmentLines
    - deliveryAddressSnapshot
~~~

Fulfillment does not need to know all internal pricing details of Sales. The source context should map internal events to published contracts with versions and minimal data.

### Reliable Event Publishing

If the Event Store and message broker are separate systems, succeeding on event append while failing on publish can leave consumers uninformed. Conversely, publishing before append succeeds can emit an unrecorded fact.

You can use:

- The Event Store's subscription/change feed if it guarantees reading all appended events.
- Transactional Outbox if the event store and outbox can be written in the same transaction.
- A durable relay with checkpoints and retries.
- Consumer idempotency to handle duplicate deliveries.

Choose the mechanism based on the Event Store's actual capabilities. You cannot assume every Event Store can participate in a transaction with a broker.

## 19. Event Sourcing Does Not Automatically Solve Distributed Transactions

Event Sourcing helps store history within a stream. It does not automatically guarantee that a workflow spanning Sales, Payment, Inventory, and Fulfillment commits atomically.

Order placement example:

1. Sales appends OrderPlaced.
2. Payment receives a request and processes payment.
3. Inventory receives a request to reserve stock.
4. Fulfillment begins preparing items.

Each context has its own event stream and transactions. The workflow must track outcomes, duplicates, timeouts, retries, and compensation. A Process Manager/Saga can coordinate:

~~~text
OrderPlaced
    |
    +--> PaymentRequested
    |       +--> PaymentCaptured
    |       +--> PaymentFailed
    |
    +--> StockReservationRequested
            +--> StockReserved
            +--> StockUnavailable
~~~

If payment succeeds yet stock is unavailable, the system can void/refund according to policy. Compensation is a new business fact, not deleting old events or rolling back across contexts.

## 20. Designing Event Stores and Projections for Resilience

An operational design needs to specify:

- How streams are partitioned or stored by Aggregate ID.
- How to read a stream or a version range.
- How to append multiple events atomically.
- How to detect expected-version conflicts.
- How consumers track global position or per-stream version.
- How snapshots are created and verified.
- How projections are rebuilt without disrupting queries.
- How schema versions and upcasters are stored.
- How backups, restores, and integrity checks work.
- How archiving or retention is handled per policy.

### Global Position and Stream Version

Stream version is the event order within one Aggregate. Global position is the event position across the entire Event Store or a partition/subscription. Not every Event Store provides a strict global order.

Projections aggregating multiple streams may need global position, partition offsets, or per-source checkpoints. Do not compare Aggregate A's stream version directly with Aggregate B's version.

### Partitioning and Querying

Event Stores are usually optimized for reading streams by ID and appending events. Analytical queries spanning many Aggregates should run on projections or a data warehouse. Avoid scanning the entire event store inside synchronous user requests.

## 21. Testing Event Sourcing

Event Sourcing requires testing both domain decisions and state recovery from history.

### Command-to-Event Tests

Given a state built from history, when receiving a valid command, the Aggregate emits the right events. When the command is invalid, no new events are emitted.

Example:

~~~text
Given:
  AccountOpened(1000)
  MoneyDeposited(500)

When:
  WithdrawMoney(300)

Then:
  MoneyWithdrawn(300)
~~~

And:

~~~text
Given:
  AccountOpened(1000)

When:
  WithdrawMoney(1500)

Then:
  InsufficientFunds
  no new event
~~~

### Replay Tests

For a fixed event stream, the state after replay must match the expected result. Replaying the same stream multiple times must yield the same result.

### Expected Version Tests

Two writers read version N; only one append with expected version N succeeds. The other writer receives a conflict and must reload.

### Snapshot Tests

Replaying from the beginning and replaying from a snapshot plus remaining events must produce the exact same state.

### Schema Evolution Tests

Historical events of supported schema versions must deserialize/upcast into current form without losing meaning.

### Projection Tests

Projections handle duplicates safely, detect gaps/stale versions, and can rebuild from source.

## 22. Common Mistakes

**Treating events as an optional audit log.** In Event Sourcing, the event stream is the authoritative data source and must suffice to reconstruct state.

**Naming events like commands.** DepositMoney is a request; MoneyDeposited is a fact that occurred. Append events only after the domain accepts the command.

**Arbitrarily editing or deleting historical events.** Doing so breaks explainability and replay. Correct errors with adjusting events or controlled migrations.

**Putting business logic in projection handlers.** Projections can be rebuilt; command decision logic must not depend on a lagging read model.

**Calling APIs or sending emails in apply/replay.** Replay would repeat side effects. Apply only reconstructs state deterministically.

**Not checking expected version.** Two writers can write events based on the same state and break invariants.

**Using timestamps as stream ordering.** Sequence/version managed by the Event Store is the authoritative order within a stream.

**Treating snapshots as the source of truth.** Snapshots are rebuildable checkpoints; the event stream is the authoritative history.

**Changing event schemas without a history-reading strategy.** Old events will fail to deserialize or be misinterpreted.

**Recalculating history using current policy.** Events must store the facts needed to preserve the outcome accepted at the time they occurred.

**Assuming exactly-once delivery.** Publishers and brokers can deliver duplicates; consumers need idempotency/deduplication.

**Treating Event Sourcing as a distributed transaction.** Each stream has its own append boundary; cross-context workflows need coordination and compensation.

**Storing too much personal data in events.** Events are hard to modify/delete; minimize, encrypt, and establish a retention/privacy strategy.

**Using Event Sourcing for every Aggregate.** The costs of schema evolution, replay, projections, and operations can exceed the value gained.

## 23. Decision Process for Adopting Event Sourcing

Before choosing Event Sourcing, answer:

**Step 1: Does history have business value?** Does the system need to explain how current state came to be, or does it only need current state?

**Step 2: Is replay needed?** Is there a need to reconstruct Aggregates, build new projections, or recalculate historical data?

**Step 3: Does the domain have clear events?** Can experts express meaningful facts as stable events?

**Step 4: Can events be kept long enough with enough data?** Are there privacy, retention, archiving, or deletion requirements to resolve?

**Step 5: Who owns the stream?** Which Aggregate does the stream belong to, how is versioning handled, and which commands may append?

**Step 6: Can schema evolution be managed?** Can the team maintain event versions and read historical data across multiple changes?

**Step 7: What do queries need?** Which projections must be built, updated, and rebuilt?

**Step 8: How are concurrency and consistency handled?** Expected version protects a stream; cross-Aggregate invariants need separate mechanisms.

**Step 9: How are operations handled?** Are backup, restore, replay, monitoring, outbox, dead-letter, and retention designed?

**Step 10: Compare against simpler options.** Does state-based persistence + an audit log meet requirements at lower cost?

## 24. Implementation Checklist

- [ ] Events describe domain facts that occurred, not commands.
- [ ] Event streams have a clear owner and Aggregate ID.
- [ ] Each event has eventId, event type, schema version, and stream version.
- [ ] Appending multiple events for one command is atomic.
- [ ] Expected version is checked in the append operation.
- [ ] Decide and Apply are separated.
- [ ] Apply/replay is deterministic with no external side effects.
- [ ] Events contain enough facts to preserve historical meaning.
- [ ] Snapshots store version and are verifiable via replay.
- [ ] Projections have checkpoints and handle duplicates/gaps.
- [ ] Schema evolution has versioning/upcasters and historical data tests.
- [ ] Integration Events are intentionally mapped from internal contracts.
- [ ] Message publishing has a durable mechanism such as subscriptions/outbox.
- [ ] Consumers have idempotency/deduplication.
- [ ] Cross-Aggregate or cross-context invariants have separate protection mechanisms.
- [ ] Sensitive data is minimized and has a privacy/retention strategy.
- [ ] Backup, restore, replay, and monitoring exist.
- [ ] Benefits have been compared against state-based persistence and audit logs.

## 25. Self-Check Exercise

An e-wallet platform manages Wallet. Possible occurrences:

- Wallet is opened with a specific currency.
- User deposits money.
- User withdraws money.
- A transaction is refunded.
- Wallet is locked.
- A fee is charged.

Design Event Sourcing for Wallet and answer:

1. Which key should identify the event stream?
2. Which event is produced when a withdrawal command is valid? What if the balance is insufficient?
3. How are the balance and wallet status reconstructed from the event stream?
4. If the stream has hundreds of thousands of events, what should a snapshot contain?
5. Two withdrawal commands both read version 20; how does expected version protect them?
6. If the MoneyWithdrawn schema changes to add a transaction reference, how are old events read?
7. How should the transaction history projection handle receiving the same event twice?
8. If the payment provider times out after receiving a deposit request, should MoneyDeposited be emitted immediately?
9. If an old event contains personal data that is no longer needed, which places holding copies must the system consider?
10. When would a state table and an audit log be a simpler choice?

Hints:

| Question | Answer Guidance |
|---|---|
| Stream identity | One Wallet Aggregate has its own WalletId; events are appended to that Wallet's stream |
| Withdrawal | Command is evaluated on current state; emit MoneyWithdrawn only if wallet is active and balance is sufficient |
| Reconstruction | Replay WalletOpened, MoneyDeposited, MoneyWithdrawn, MoneyRefunded, WalletLocked... by stream version |
| Snapshot | WalletId, version, balance, currency, status, and state needed for subsequent commands |
| Expected version | Only one append with expected version 20 succeeds; the other request reloads and re-decides |
| Schema | Upcast old events or support multiple schema versions; do not fabricate missing data |
| Projection duplicate | Deduplicate by eventId or checkpoint/stream version |
| Provider timeout | Outcome is unknown; query/retry with the same idempotency key, emitting the event only upon business proof of completion |
| Privacy | Check event streams, snapshots, projections, backups, logs, brokers, and downstream systems |
| Simpler option | If only current state and basic audit are needed, state persistence with an audit log may suffice |

## Conclusion

Event Sourcing stores the sequence of events that occurred as the authoritative data source. Aggregates are reconstructed by applying events in order; commands only produce events after the domain accepts the request and the Event Store appends successfully with expected version. Snapshots speed up replay, while projections create read models suited to queries.

The value of Event Sourcing lies in preserving domain history, explaining state, and regenerating derived models. In return, the development team must manage concurrency, schema evolution, replay, projections, idempotency, integration, and sensitive data over the long term. Choose this technique when event history genuinely adds value and the organization is ready to operate it; if the need is simply storing current state with a simple audit trail, a traditional persistence model may be more suitable.
