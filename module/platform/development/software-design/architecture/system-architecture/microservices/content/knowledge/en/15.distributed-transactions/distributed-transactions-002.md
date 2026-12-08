# Two-Phase Commit (2PC), Applicability Conditions, and Trade-Offs

## 1. Context: Why are distributed transactions needed?

In a relational database, a transaction typically provides ACID guarantees within the scope supported by the database. For example, transferring funds between two accounts **in the same database** can use a single transaction to debit account A and credit account B: either both changes commit, or both roll back.

In a microservices architecture, two steps may reside in two different databases or resource managers:

~~~text
                  Transaction Coordinator?
                           |
              +------------+-------------+
              |                          |
        Orders database             Inventory database
              |                          |
        Create order              Reserve matching stock
~~~

A successful call from Checkout to the Orders DB does not make the call to the Inventory DB automatically succeed. If the second step fails, the system can end up with only one side modified.

**Two-Phase Commit (2PC)** is a protocol for coordinating commits across multiple resources capable of participating in transactions, in order to reach **a single global decision**: COMMIT if all participants have agreed and can commit, otherwise ABORT/ROLLBACK. The coordinator must handle durable state, potentially lost messages, participant crashes, and post-failure recoveries.

2PC does not mean "executing two APIs sequentially," is not a promise of uninterrupted availability during network partitions, and does not automatically apply to third-party payment services that only expose HTTP APIs.

### Learning Objectives

- Describe the roles of **coordinator** and **participant/resource manager**.
- Explain accurately the **prepare/voting phase** and the **decision/commit phase**.
- Understand the roles of durable logs, prepared state, in-doubt transactions, and recovery.
- Recognize issues around blocking, lock duration, coordinator outages, and heuristic outcomes.
- Distinguish 2PC from XA/JTA, local DB transactions, consensus, Saga, TCC, and transactional outbox.
- Know when to consider 2PC and when not to use it.
- Design appropriate examples, metrics, checklists, and operational runbooks.

**Key takeaway:** 2PC prioritizes the atomicity of the commit decision across multiple coordinated resources, at the cost of **coordination dependency**, latency overhead, and potential prolonged lock waits under certain failure scenarios.

## 2. Three transaction scopes to separate

| Scope | Common Mechanism | What It Solves | Limitations |
|---|---|---|---|
| **Single database** | Local transaction (`BEGIN`/`COMMIT`/`ROLLBACK`) | Atomicity within the same resource manager | Does not cover DBs, brokers, or APIs outside the transaction |
| **Multiple enlisted resources** | 2PC via transaction manager/XA or equivalent | A coordinated commit/abort decision | Blocking, longer locks, XA support, recovery logs |
| **Multiple independent services** | Saga, orchestration/choreography, outbox, idempotent commands | Step-by-step workflow completion and compensation when needed | Often involves intermediate states, eventual consistency, compensation is not ACID rollback |

Examples:

- **Debit and credit in the same PostgreSQL DB:** a local transaction is the clearer choice if multiple resource managers are unnecessary.
- **Updating two independent DBs that both support XA, orchestrated by one application:** 2PC may be considered if transactions are short and operational requirements are met.
- **Placing an order across Checkout, Inventory, and a Payment Gateway:** you generally cannot simply apply XA 2PC end-to-end because external providers do not "prepare" and hold resources under the XA protocol. You need a stateful workflow with idempotency and handling for uncertain outcomes.

**Caution:** two tables in two schemas of the same database engine can still share a single local transaction. Conversely, two connections opened to two independent databases/resource managers do not inherently belong to the same transaction just because they appear inside one annotated method.

## 3. Components in 2PC

### 3.1. Coordinator (transaction coordinator)

The coordinator orchestrates the entire transaction. It:

1. Identifies the participants that need to join.
2. Asks each participant to prepare to commit.
3. Collects **YES/READY** or **NO/ABORT** votes.
4. Decides COMMIT only when all required participants agree.
5. Writes the global decision to a durable log before sending COMMIT as required by the protocol.
6. Sends the outcome to participants, receives acknowledgments, and completes cleanup.
7. Recovers in-flight transactions after a crash using the durable log.

The coordinator does not have to be a separate custom microservice written by the project team. In enterprise Java environments, a **transaction manager** can fulfill this role via JTA/XA APIs.

### 3.2. Participant / resource manager

A participant is a resource that supports preparing and committing/rolling back according to the protocol, such as an XA-capable relational database or a messaging system with appropriate XA support.

When voting YES during PREPARE, the participant must reach a state where it is **ready to commit and recoverable** if the process crashes. Typically this requires prepared data or logs to be persisted durably. The participant may also hold locks, versions, or other resources to protect the validity of the final decision.

A participant **must not unilaterally declare a global COMMIT** simply because it returned YES. It must wait for the official decision from the coordinator, aside from special recovery/heuristic mechanisms whose risks must be documented.

### 3.3. Transaction identifier

A distributed transaction has an identifier so the coordinator and participants can distinguish runs. In XA, the transaction identifier typically takes the form of an **Xid** (consisting of a global transaction ID and a branch qualifier). An Xid serves recovery and branch reconciliation, unlike `orderId` or `paymentId` at the business layer.

### 3.4. Durable log

The coordinator needs a durable log so it knows on restart whether it decided COMMIT or ABORT. Participants need to know which branches they have PREPARED, even after a crash. Without durable recovery state, parties cannot make safe decisions after a failure.

**Durable here is a verifiable implementation property**, not merely calling a logger function that prints text to stdout.

## 4. The 2PC algorithm: two clear phases

Suppose there is one coordinator C and two participants A/B.

### 4.1. Phase one – PREPARE / VOTING

~~~text
Coordinator C                   Participant A                Participant B
     |                                |                            |
     |---------- PREPARE ------------>|                            |
     |------------------------------ PREPARE --------------------->|
     |                                |                            |
     |                         check & hold state             check & hold state
     |                         ready to commit                ready to commit
     |<---------- YES ---------------|                            |
     |<------------------------------ YES ------------------------|
     |                                |                            |
     |                      A, B are PREPARED and awaiting decision|
~~~

At each participant:

1. Verify that the transaction branch is valid and still capable of committing.
2. Synchronize required state via the resource manager's durability mechanism.
3. Vote YES if prepared successfully, or NO if unable to prepare.
4. If YES, retain the necessary conditions to commit properly later and avoid yielding control to a conflicting transaction.
5. Wait for the global decision.

Depending on the resource manager, a participant may return an optimized **read-only** result if the branch made no modifications; this is a protocol-supported optimization, not an ordinary YES vote requiring a commit.

### 4.2. Phase two – GLOBAL DECISION

If every required participant votes YES, the coordinator can decide COMMIT.

~~~text
Coordinator C                   Participant A                Participant B
     |                                |                            |
     |==== durable COMMIT decision ===|============================|
     |---------- COMMIT ------------->|                            |
     |------------------------------ COMMIT --------------------->|
     |                                |                            |
     |                     commit local work              commit local work
     |                     release resources              release resources
     |<----------- ACK --------------|                            |
     |<------------------------------ ACK ------------------------|
     |                                |                            |
     |------------ complete per log/recovery policy --------------|
~~~

**Critical ordering point:** once the coordinator has recorded a durable COMMIT decision, network failures must not cause it to switch to ABORT for that transaction. It must continue delivering the COMMIT decision to participants during recovery.

If any required participant votes NO, or the coordinator cannot satisfy prepare conditions before reaching a commit decision, the transaction follows the ABORT/ROLLBACK path per the protocol and current state.

~~~text
A votes YES, B votes NO
          |
          v
Coordinator chooses GLOBAL ABORT
          |
          +--> ROLLBACK A (if A prepared)
          |
          +--> ROLLBACK B / clean up branch
          |
          v
Record and finish after ACKs/recovery
~~~

Merely having a participant "receive the PREPARE request" is not enough to consider it agreed. You must distinguish **not yet responded**, **voted NO**, and **voted YES**.

## 5. Balance example across two databases

Suppose an internal application must transfer 100 currency units from account A in DB-1 to account B in DB-2. Both databases have the necessary prepare/recovery mechanisms.

Business requirement:

~~~text
Before:
  A = 500
  B = 200

After a successful transaction:
  A = 400
  B = 300

If the transaction aborts:
  A = 500
  B = 200
~~~

The system must not end up in **A = 400, B = 200** or **A = 500, B = 300** if the transaction is asserted to be atomic across the two resource managers.

An illustrative protocol flow:

~~~text
1. Transaction Manager opens global transaction X.

2. Enlist DB-1 and DB-2 into X.

3. In DB-1 branch:
   UPDATE accounts SET balance = balance - 100
   WHERE id = 'A' AND balance >= 100;

4. In DB-2 branch:
   UPDATE accounts SET balance = balance + 100
   WHERE id = 'B';

5. TM asks DB-1 and DB-2 to PREPARE.
   DB-1: YES
   DB-2: YES

6. TM writes durable COMMIT decision.

7. TM sends COMMIT to both DBs.
   Once sufficient acknowledgments are received, the transaction is cleaned up.
~~~

This is a logical flow diagram, not SQL statements that automatically perform 2PC. Each DB must enforce proper invariants and concurrency control; keeping account A's balance non-negative is a local condition to protect.

**Example scope:** assumes both resource managers support prepare and commit, the transaction manager has a durable recovery log, data is not modified via a bypass path, and all participating changes are properly enlisted. If another service modifies A outside the transaction, 2PC does not protect invariants outside the designed boundary.

## 6. Success and failure cases

### 6.1. Happy path

- Both participants return YES.
- Coordinator writes durable COMMIT.
- Participants receive COMMIT, finish local branches, and ACK.
- Locks/resources are released per DB mechanisms.

### 6.2. A participant refuses to prepare

For example, the Inventory DB detects a constraint violation or cannot guarantee the resource.

- Inventory returns NO or prepare fails.
- Coordinator decides ABORT if no durable COMMIT exists yet.
- All prepared participants must roll back per the decision.
- The caller receives a failure once the transaction manager determines the outcome.

Do not interpret every prepare error as "safe to auto-retry." Assess which errors are transient, business-request idempotency, and whether any branch may still be unresolved.

### 6.3. Coordinator crashes after participants vote YES

This is the classic problem.

~~~text
A: PREPARED ---- lock / resource held ---- ?
B: PREPARED ---- lock / resource held ---- ?
C: coordinator crashes or loses connectivity
~~~

A and B cannot independently determine whether the coordinator chose COMMIT or will ABORT, unless a properly designed durable decision/recovery query mechanism exists. They can remain in an **in-doubt** state, holding resources and **blocking other work**.

When the coordinator recovers, it uses its log to resume the decision. If a durable COMMIT exists, it must complete COMMIT. If no durable commit decision exists and the protocol allows ABORT during recovery, it must recover strictly according to protocol state and rules.

**2PC is a blocking protocol under standard failure models.** Simply "deploying the coordinator on three machines" does not automatically eliminate all blocked scenarios under network partitions; you must examine the exact logging and consensus/recovery mechanisms if any exist.

### 6.4. Participant crashes after YES

A participant may have persisted its prepared state without receiving COMMIT. Upon restart, the resource manager must **recover in-doubt branches** and obtain the decision from the transaction manager; a crash must not be treated as a safe automatic rollback.

If logs/transaction state are lost or manually altered, recovery may require investigation and intervention under controlled procedures.

### 6.5. Client times out after coordinator decides

~~~text
Client sends transfer request
      |
TM completes prepare on A/B
      |
TM writes durable COMMIT
      |
Client times out, response lost
      |
TM continues committing A/B
~~~

The client cannot conclude a rollback happened just because of a timeout. Resending the same command can create a **new business transaction** if there is no idempotency key or business operation ID.

2PC protects atomicity across enlisted resources; it **does not automatically** let clients retry an HTTP POST without causing duplicate side effects.

## 7. Failure points and expected behavior

| Failure Point | Possible State | Correct Recovery Behavior |
|---|---|---|
| Participant fails before voting YES | Not prepared successfully | Coordinator can decide ABORT if COMMIT not yet decided |
| Participant returns NO | Global prepare failed | ABORT and roll back related branches |
| Participant voted YES, coordinator hasn't sent decision | PREPARED / in-doubt branch | Wait or query decision via recovery |
| Coordinator crashes before durable COMMIT | Prepared branches may exist | Use durable protocol state to determine ABORT/continue recovery |
| Coordinator crashes after durable COMMIT | COMMIT decision is fixed | Redeliver COMMIT to unacknowledged participants |
| Participant crashes after YES | Prepared branch exists in durable recovery state | Recover and receive global outcome |
| Network loss between coordinator and participant | Uncertain if participant received decision | Retry control messages/recover; do not guess outcome |
| Client HTTP timeout | Business outcome unclear to client | Query by operation ID; bounded idempotent retry |
| Locks held too long | Other transactions may wait | Observe prepared age/lock waits, recover TM instead of arbitrarily forcing rollback |
| Third-party processing outside XA | Side effects outside global transaction | Use business protocols, outbox, reconciliation, or compensation |

In practice, failure cases can be further complicated by vendor timeouts, heuristic decisions, bugs, lost durable logs, or infrastructure failures. This table describes principles, not a substitute for your transaction manager/resource manager documentation.

## 8. Atomicity does not guarantee every other property

2PC aims for **atomic global commit/abort** within the scope of enlisted participants and assuming proper recovery. It does not automatically provide:

- **Uniform isolation levels:** database A may use READ COMMITTED while DB B uses a different isolation mechanism; overall serializability of the business flow does not follow automatically from having 2PC.
- **Correct business invariants:** if code does not check balances, prices, or write permissions, a global commit can still commit invalid business state.
- **Exactly-once HTTP requests:** client timeouts and retries with two new commands can execute the business operation twice.
- **Transactions with arbitrary APIs:** you cannot prepare/commit an arbitrary HTTP API.
- **High availability during network partitions:** PREPARED participants may wait for the coordinator.
- **Low latency:** prepare/decision adds round-trips, durable logging, and resource-holding time.
- **Independent database evolution:** coupling at the transaction manager and resource level remains.
- **Rolling back external side effects:** sent emails or captured partner charges do not revert simply because an XA resource rolled back.

Thus, saying "2PC makes all data consistent" is too broad. More accurately: 2PC coordinates **the commit decision of participating resources**; other guarantees depend on business logic and each resource's mechanisms.

## 9. Blocking: a structural trade-off

### 9.1. Why must participants wait?

Once A has voted YES, A has promised the coordinator that it can execute COMMIT later. If the coordinator becomes unreachable, A cannot unilaterally decide to ABORT just to release locks, because the coordinator may have logged a durable COMMIT and sent COMMIT to B.

Similarly, A cannot unilaterally COMMIT without knowing whether B voted NO.

This is the **inability to decide safely on its own** in traditional 2PC. Depending on the resource manager, a prepared transaction can hold:

- Row/table locks or version constraints.
- Transaction logs and recovery records.
- WAL/redo/undo space or replication retention.
- Connection/resource manager structures.
- Other operations blocked by the reserved resources.

These resources can outlive the initial HTTP request. That is why **you should not span 2PC across a multi-minute workflow or wait on user interaction**.

### 9.2. Blocking is not identical to full-system downtime

Not every query on the same database will necessarily stall. Impact depends on lock scope, schema, storage engine, and held resources. However, if a prepared transaction holds locks on a hot row, many other transactions can queue up and cause an incident.

Measure in practice: prepared transaction count/age, lock waits, blocked sessions, throughput, log retention, and recovery duration. Set early alerts rather than waiting for the database to "completely freeze."

## 10. Performance and operational cost

2PC requires more work than a local commit:

1. Coordinator sends prepare to participants.
2. Participants validate, persist state, and return votes.
3. Coordinator writes the decision durably.
4. Coordinator sends commit/rollback.
5. Participants execute, release resources, and acknowledge.
6. Coordinator cleans up state once sufficient evidence is gathered.

Depending on the technology, some steps can be optimized, parallelized, or bypassed in read-only/single-resource cases. Typically, however, 2PC increases:

- **Commit latency:** extra communication phase and disk durability.
- **Lock holding time:** resources may be held across multiple round-trips.
- **Availability coupling:** a slow or unavailable resource can prevent global completion.
- **Recovery complexity:** must retain logs, Xids, prepared state, and owner info.
- **Network/connection cost:** resource connections must span the transaction duration.
- **Difficulty scaling to long workflows:** more participants increase the probability of one unstable component.
- **Operational difficulty:** in-doubt transactions, heuristic recovery, log corruption, and deadlocks.

There is no universal multiplier for "how much slower 2PC is than a local transaction." Benchmark based on **participant count, cross-zone latency, database engine, transaction size, lock contention, and failure scenarios**.

### Illustrative timing example (not a benchmark)

~~~text
App -> DB-A & DB-B, business logic:       20 ms
PREPARE round-trip and durability:        15 ms
Coordinator decision log + COMMIT:        15 ms
Other lock/network overhead:              10 ms
---------------------------------------------
Total in example:                         60 ms
~~~

Reality can be much faster or slower. Tail latency (p95/p99) and recovery time when a participant dies often matter more than the average when deciding whether to use 2PC.

## 11. What is XA and how does it relate to 2PC?

**XA** is a distributed transaction interface associated with X/Open Distributed Transaction Processing. A Java system can use XA so a transaction manager coordinates resource managers such as compatible databases or JMS providers.

Key concepts:

| Concept | Role |
|---|---|
| **Transaction manager (TM)** | Manages global transactions, enlists branches, decides outcomes, and drives recovery |
| **XAResource** | Interface for a resource manager to participate in a global transaction |
| **Xid** | Identifier for the global transaction and branch |
| **XADataSource** | DataSource providing XA-capable connections to a database |
| **prepare(Xid)** | RM prepares and votes ready/read-only or reports failure |
| **commit(Xid, ...)** | Completes commit per the decision and applicable optimization |
| **rollback(Xid)** | Rolls back the branch |
| **recover(...)** | Retrieves in-doubt branches needing reconciliation/recovery |
| **JTA / Jakarta Transactions** | Transaction API and integration for Java applications |

**XA does not appear automatically simply because an application has two JDBC DataSources.** Both resources must be enlisted into a single global transaction managed by **the same transaction manager**, and the transaction manager must have a durable recovery log. If one source uses a local transaction manager and the other uses XA, the outcome may not be atomic the way developers expect.

### 11.1. One-phase commit optimization

If a transaction has only a single resource manager that needs to commit, the transaction manager can use **one-phase optimization** depending on the standard and implementation, instead of executing full two-phase prepare/commit.

This does not mean "2PC can arbitrarily skip prepare when there are two DBs." Understand actual participant enlistment and the transaction manager's optimization rules.

### 11.2. Read-only vote

A participant with no changes to commit can report **XA_RDONLY** during prepare, allowing the transaction manager to omit committing that branch. This can reduce overhead, but depends on resource manager support and does not replace business-layer consistency checks.

### 11.3. Heuristic outcomes

A participant can sometimes make a unilateral final decision during abnormal recovery/timeout situations via a **heuristic decision**. When participants make conflicting decisions, a **heuristic mixed** outcome can occur: one commits while another rolls back.

This is a severe incident requiring investigation and business reconciliation. You cannot treat 2PC as strictly preventing all divergent states under every condition of data loss, administrative action, or heuristic intervention.

## 12. Java example: transaction across two XA-capable DataSources

The snippet below is a **structural pattern**, not an application that runs simply by adding annotations. It assumes a Jakarta environment with a properly configured JTA/XA transaction manager, two repositories connected to **two XA-capable resources**, and databases configured for prepared transactions/recovery.

~~~java
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;
import java.math.BigDecimal;

@ApplicationScoped
public class InternalTransferService {

    @Inject
    AccountLedgerRepository ledgerRepository;   // XA resource A

    @Inject
    ClearingLedgerRepository clearingRepository; // XA resource B

    @Transactional
    public void transfer(
            String operationId,
            String sourceAccount,
            String destinationAccount,
            BigDecimal amount
    ) {
        // Must validate permissions, currency, amount, operationId.
        // Business-layer idempotency is still mandatory.
        ledgerRepository.debit(
            operationId,
            sourceAccount,
            amount
        );

        clearingRepository.credit(
            operationId,
            destinationAccount,
            amount
        );

        // Container / JTA transaction manager decides commit.
        // The annotation itself does NOT prove two resources are XA-enlisted.
    }
}
~~~

What **must exist outside this snippet**:

1. The transaction manager has a **persistent object store/recovery log**, not a temporary in-memory setup.
2. Both DataSources are configured for **XA**, with compatible drivers/databases, and enlist properly into one JTA transaction.
3. Repositories do not open connections outside the transaction or call local COMMIT on their own.
4. Handling exists for constraint violations, rollbacks, transaction timeouts, and TM exceptions.
5. Business operation ID/idempotency prevents clients from creating duplicate transfers after a timeout.
6. Proper isolation/concurrency prevents debiting below available balance.
7. Documentation and runbooks exist for in-doubt XA branches.
8. Crash tests at each point of prepare/commit and recovery after restart have been verified.

**Note:** identically or similarly named annotations in Spring, Jakarta, and other libraries do not by themselves guarantee an XA transaction; always inspect the **actual transaction manager in use**. Never treat placing two repositories inside a single Java method as proof of 2PC.

## 13. Pseudocode of a transaction manager

The pseudocode below illustrates the logical flow and recovery points, **not** how to build a production coordinator. A correct implementation must also handle retries, crashes, logging, duplicate messages, heuristic statuses, RM-specific recovery, and concurrent states.

~~~text
begin global transaction X
enlist participants = [A, B]

try:
    execute business writes under X

    votes = []
    for each participant p:
        votes.add(prepare(p, X))

    if every required participant is READY or READ_ONLY:
        durableLog(COMMIT, X)
        for each prepared writable participant p:
            send COMMIT(X) to p
        await/track acknowledgements via recovery
        report completion when consistent with contract
    else:
        durableLog(ABORT, X) as protocol requires
        for each relevant participant p:
            send ROLLBACK(X) to p
        await/track acknowledgements via recovery

on crash:
    recover coordinator log
    rediscover in-doubt branches
    if durable decision is COMMIT:
        resend COMMIT until resolved
    else:
        resolve according to protocol state and durable evidence
~~~

`durableLog(COMMIT, X)` is the point after which the decision cannot arbitrarily change. Waiting for ACKs or reporting completion to callers must follow the transaction manager's contract and durability model; do not infer that a lost ACK means a lost COMMIT.

## 14. PostgreSQL prepared transactions: relevance and limits

PostgreSQL supports **prepared transactions** at the database engine level when appropriately configured. Illustrative commands:

~~~sql
BEGIN;

UPDATE internal_accounts
SET balance = balance - 100
WHERE id = 'A' AND balance >= 100;

-- The transaction is prepared under a unique identifier.
PREPARE TRANSACTION 'transfer-branch-A-unique-id';

-- In another session, once a global COMMIT decision exists:
COMMIT PREPARED 'transfer-branch-A-unique-id';

-- Or, if the global decision is ABORT:
-- ROLLBACK PREPARED 'transfer-branch-A-unique-id';
~~~

This illustrates the protocol state at **one** database. To achieve global 2PC across DB-A and DB-B, you need a reliable coordinator tracking branches, durable decisions, and recovery. Running individual SQL commands on each database via a script **does not automatically create a safe transaction manager**.

Operational considerations:

- PostgreSQL configuration for prepared transactions must enable the feature (e.g., `max_prepared_transactions` as appropriate for the environment).
- Prepared transactions can continue holding locks and exerting resource pressure; they should not wait indefinitely.
- There must be procedures to inspect and reconcile prepared transactions (e.g., observing `pg_prepared_xacts`).
- Prepared transaction identifiers must be unique, manageable, and never collide with other branches.
- Do not manually run `COMMIT PREPARED` or `ROLLBACK PREPARED` based on intuition; you must have **evidence of the global decision**.
- Backup, failover, connection pooling, and operational procedures must be tested alongside actual prepared transaction/recovery capabilities.

An old prepared transaction is not automatically "junk that can be deleted." It could be a branch of a transaction whose coordinator already decided COMMIT but has not yet delivered completion.

## 15. Conditions under which 2PC is worth considering

2PC may be more suitable when **multiple conditions hold simultaneously**:

### 15.1. Genuinely strict atomic commit requirement

Two or a few resources must commit/abort together in a short transaction, and intermediate states or compensation are unacceptable to the business.

Ask: is global atomic commit truly required, or can the invariant be brought under a single owner/database? If a domain design change lets the entire invariant live in one local transaction, that simpler approach is usually preferable.

### 15.2. All participants support prepare and recovery

Each resource needs:

- Prepare/commit/rollback capability or XA equivalent.
- Durable prepared state and a recovery API.
- Drivers/integrations compatible with the transaction manager.
- Mechanisms to inspect in-doubt branches.
- Valid timeout, isolation, and locking policies.

If one step is "call a third-party API returning 200 OK," standard 2PC **cannot bring that step into a global atomic commit** unless the provider supports a real enlistment/prepare protocol and the entire stack is configured properly.

### 15.3. Short transactions and controllable participant count

If a transaction holds resources for tens of milliseconds over a stable internal network, the cost may be acceptable. If it holds locks for minutes waiting on user actions, message brokers, or payment providers, the blocking risk is very high.

There is no universal threshold for duration or participant count. Measure p95/p99, lock contention, failure recovery, and realistic load.

### 15.4. Infrastructure and organization have operational capability

You need:

- Properly designed HA/recovery for the transaction manager.
- Durable log storage, backup/recovery, and clear ownership.
- Dashboards, alerts, and runbooks for prepared/in-doubt transactions.
- Testing for network failures, crashes, and restarts.
- Restricted permissions for heuristic/manual recovery operations.
- An on-call operations team able to determine global commit status without triggering conflicting side effects.

### 15.5. Acceptable level of coupling

2PC ties participating resources to a shared transaction lifecycle. If teams want independent deployments/databases and distinct availability SLOs, this coupling may run counter to microservices goals. Accept this trade-off deliberately rather than attaching 2PC to every service-to-service call.

## 16. When should you NOT use 2PC?

### 16.1. Long workflows or waiting on humans

For example, "place order – wait for customer OTP – receive bank confirmation – ship order" spanning minutes or hours. Do not hold prepared database transactions and locks across the entire workflow.

**Better fit:** state machine/Saga, commands/events, business timeouts, compensation, and reconciliation.

### 16.2. Payment providers or email APIs that do not join XA

You cannot send PREPARE to a standard HTTP gateway and expect to COMMIT or ROLLBACK side effects later. A payment authorization already executed by a provider may require business capture/void/refund; an email already sent has no rollback.

**Better fit:** idempotency keys, operation statuses, reconciliation, outbox, and compensations genuinely supported by the provider.

### 16.3. Cross-region links prone to partitions or high availability demands

When a transaction spans multiple regions with high latency and potential network partitions, 2PC can hold locks/in-doubt branches for long periods and create severe operational coupling.

**Better fit when the business allows:** region-based ownership partitioning, single writers, event-driven integration, and workflows that tolerate eventual consistency. If global atomicity remains mandatory, design availability and failure recovery tightly and accept the trade-offs.

### 16.4. Splitting services just to simulate an old transaction

If tables requiring atomic updates still belong to the same bounded context, splitting them into two databases and stitching them back together with XA may add no value. Consider keeping them in one local transaction or shared module.

### 16.5. Consumers that do not need immediate synchronous results

For example, Search Index, BI, or notifications can be updated after Order commits.

**Better fit:** transactional outbox, event streaming, read models, and idempotent consumers. Do not keep the Order transaction open waiting for every downstream projection to finish.

## 17. Comparing 2PC with Saga

**Saga** breaks a long workflow into **local transactions**, with forward steps or compensation on failure.

~~~text
2PC:
  Global transaction
      |
      +-- PREPARE A
      +-- PREPARE B
      |
      +-- Global COMMIT / ABORT

Saga:
  T1: CreateOrder(PENDING)
      |
  T2: ReserveInventory
      |
  T3: AuthorizePayment
      |
  T4: ConfirmOrder
      |
  On appropriate failure:
      ReleaseInventory / VoidAuthorization / RejectOrder
~~~

| Criterion | 2PC | Saga |
|---|---|---|
| Commit unit | One global commit/abort across enlisted resources | Multiple local transactions |
| Intermediate states | Can be hidden inside global transaction until decision | Explicit, must be modeled clearly |
| Failure behavior | Participants can become in-doubt and blocking | Workflow can be pending/retrying/compensating |
| Locks | May hold locks across prepare/decision | Shorter local transactions when designed properly |
| Technical dependency | Resources must join the coordination protocol | Services provide commands/events and idempotency |
| Long-running tasks | Usually unsuitable | Usually better suited |
| Compensation | Global rollback within enlisted resources | Business compensation; not necessarily exact reversal |
| Consistency for consumers | Atomic global decision within 2PC scope | Usually eventual consistency |
| Complexity | TM/XA/recovery and distributed locking | State machines, retries, compensation, and reconciliation |

Saga is **not** "lock-free 2PC" with identical semantics. A committed step in a Saga can create observable side effects prior to compensation. For money or legal records, a compensating action may be a new transaction rather than erasing traces of the old one.

### 17.1. Saga orchestration and choreography

- **Orchestration:** a business workflow coordinator decides which step to call next, retries, compensations, and terminal states.
- **Choreography:** services react to each other's events; distributes responsibility, though it can obscure the overall workflow without strong conventions.

Do not confuse a **Saga orchestrator** with a **2PC transaction coordinator**. A Saga orchestrator manages business progress via local commits without requiring every database to vote PREPARE.

## 18. Comparing 2PC with TCC (Try–Confirm–Cancel)

**TCC** is a business coordination model:

1. **Try:** reserve resources or create a confirmable state.
2. **Confirm:** finalize the business operation.
3. **Cancel:** release reserved resources when completion is not possible.

~~~text
Try inventory reservation
Try payment authorization
      |
   success?
      |
  +---+---+
  |       |
Confirm  Cancel
~~~

TCC looks "two-phase" on the surface, but **it is not XA 2PC**:

- Try/Confirm/Cancel are business APIs/semantics that services must design themselves.
- Reservations have their own expiration, idempotency, recovery, and state.
- Cancel can arrive after Confirm or be sent twice; an explicit state machine is required.
- Calling Confirm on multiple services does not guarantee a single global ACID DB commit.

TCC is useful when the domain supports holding resources before finalizing and coordination across independent services is needed. However, it requires consistent state design and complex error handling, and does not automatically replace every 2PC need.

## 19. Comparing 2PC with transactional outbox

Outbox is a common pattern when you need to **synchronize DB changes with the intent to emit events** without committing the database and broker simultaneously via XA.

~~~text
Within one local transaction:
  UPDATE orders
  INSERT outbox_event
  COMMIT
          |
     Outbox relay
          |
       Message broker
          |
     Idempotent consumer
~~~

If the DB transaction commits, the outbox record is also present. The relay can retry to publish the event. However:

- Events can be published **more than once** if the relay crashes after publishing but before marking sent.
- Consumers need dedup/inbox/business idempotency.
- Downstream systems may update **after** Order commits.
- Outbox does not make multiple databases commit atomically together.
- Eventual-consistency lag and temporary data divergence must be documented, monitored, and reconciled.

**Distinguishing goals:** 2PC coordinates the commit decision of multiple XA resources; outbox combines data changes and event publication intent in **one local transaction**, then relays reliably over time.

### 19.1. When is outbox a better choice?

- Order commit does not need to wait for Analytics or Notification.
- Downstream processing after some delay is acceptable.
- Consumers can be designed to be idempotent.
- The goal is to prevent "DB committed but event publication failed."
- You do not want or cannot enlist the broker and database into a global XA transaction.

## 20. 2PC does not mean consensus or distributed database replication

Many documents use the phrase "two phase" for different protocols. They must be distinguished.

- **2PC:** a coordinator collects prepare votes and decides commit/abort for a transaction.
- **Consensus (e.g., Raft/Paxos):** a group of nodes agrees on a sequence of decisions or state under specific fault assumptions.
- **Quorum replication:** requires enough replicas to respond before considering a write to meet a durability/consistency threshold.
- **Two-phase read/write or rollout:** a two-step operational pattern, not necessarily related to transaction commits.
- **Saga/TCC:** coordinates business operations, different from global 2PC.

A distributed database can use both consensus **and** a distributed commit protocol across shards. "The database uses Raft" does not establish that all cross-shard transactions are 2PC, and "having 2PC" does not prove consensus completely eliminates blocking in all cases.

If a technology replicates its coordinator or uses leader election, inspect its specific durable decision recovery and participant state mechanisms. **Do not equate "2PC = consensus" or claim "consensus removes all 2PC trade-offs."**

## 21. 2PC and isolation/concurrency control

Suppose two distributed transactions concurrently attempt to transfer funds or modify the same resource. 2PC decides whether **each transaction commits or aborts**, but how they interleave depends on isolation and concurrency control at each participant.

Issues that must be designed for:

1. **Lost updates:** two transactions overwrite state without proper versioning/locking.
2. **Write skew:** multi-row invariants can break under insufficiently strong isolation levels.
3. **Deadlocks:** two transactions acquire locks on A/B in opposite orders.
4. **Lock waits:** a prepared transaction can hold locks for a long time after a network failure.
5. **Global consistency model:** different resources may not offer identical serializable semantics.
6. **Read-only participants:** reads do not necessarily see a globally consistent snapshot without additional mechanisms.

To protect invariants, design isolation, lock ordering, unique/foreign-key constraints within DB scope, optimistic concurrency, and proper transaction boundaries. **2PC does not fix a flawed concurrency design.**

## 22. 2PC in microservices and the autonomy principle

Microservices typically aim for:

- Independent deployment.
- Clear data ownership.
- Fault isolation.
- Stable contracts.
- Independent scaling.
- End-to-end team operational ownership.

A global 2PC spanning three services can work against some of these goals:

~~~text
Checkout Service -- XA transaction --> Orders DB
         |
         +------------ XA transaction --> Inventory DB
         |
         +------------ XA transaction --> Billing DB

One resource stops responding during prepare:
  the entire global transaction may remain unfinished.
~~~

If different services have separate teams, release cycles, and storage engines, enlisting them together in a global XA transaction increases coupling and exposes one service's DB infrastructure to another. It also complicates migrating a service's database engine or changing deployment topology.

Not every use of 2PC "breaks microservices." It can fit in a centrally managed system with well-defined resources and short transactions. However, you must document **why atomicity benefits outweigh coordination costs**, rather than defaulting to 2PC on every inter-service call.

## 23. Typical case requiring caution: ordering and payment

Path:

~~~text
Checkout -> Orders DB
         -> Inventory Service
         -> Payment Provider API
         -> Notification Service
~~~

Flawed mental model:

~~~text
BEGIN GLOBAL 2PC
   INSERT order
   reserve inventory
   charge customer via HTTP
   send confirmation email
COMMIT ALL
~~~

Problems:

- Payment Providers generally do not support XA PREPARE/COMMIT inside an enterprise's global transaction.
- A sent email has no rollback.
- If waiting for customer 3-D Secure or OTP authentication, the transaction can last unpredictably long.
- A timeout after charging does not prove the charge failed.
- Locks on Orders/Inventory would be held far too long while waiting on the provider.

An alternative model:

~~~text
1. Orders creates Order(PENDING) in a local transaction.
2. Outbox emits OrderCreated / ReserveInventory command.
3. Inventory processes with an idempotent operationId.
4. Payment processes with a provider idempotency key and status lookup.
5. Workflow updates CONFIRMED or REJECTED.
6. If needed, release reservation / void authorization.
7. Notification sends after state is finalized, with deduplication.
~~~

This model accepts intermediate states and requires compensation/reconciliation; it does not have identical semantics to 2PC, but fits independent service workflows much better.

## 24. Another example: legacy system migration using two DBs

Suppose an enterprise application is undergoing migration:

- Ledger A stores transaction data using an XA-capable database.
- Ledger B stores clearing data, also XA-capable.
- Both are operated by one team; traffic stays within a stable internal network zone.
- Accounting requirements dictate that a short operation must commit/abort together.
- A transaction manager, recovery logs, and an operations team experienced with prepared transactions are in place.
- The system has a long-term plan to reduce coupling while needing a transitional phase.

Here, 2PC **can be a justified choice** if:

1. Both resources truly enlist in the same global transaction.
2. Transactions are short, lock contention is low, and failure drills are conducted.
3. SLOs and in-doubt handling procedures exist.
4. Business operations have idempotency for caller retries.
5. No non-2PC HTTP side effects are included under the same atomicity promise.
6. The architectural roadmap defines when to retire XA or maintain it long-term with clear ownership.

**Applicability conditions are the decisive factor**, not industry labels like "accounting" or "banking." Many financial systems also rely on ledgers, idempotency, and reconciled workflows instead of XA everywhere.

## 25. Designing timeouts and deadlines for 2PC

Distinguish between:

- **Client request deadline:** how long the caller waits for a response.
- **Global transaction timeout:** how long the transaction manager allows before initiating or completing per policy.
- **Database lock/statement timeout:** limits on waiting for locks or SQL statements.
- **Prepare/commit network timeout:** limits on coordination RPCs.
- **Recovery timeout/alert threshold:** how long a branch may remain in-doubt before intervention.

Do not treat these timeouts as the same value. In particular, **a client timeout does not authorize a safe rollback** if a global COMMIT has already been logged.

If a request exceeds its deadline before 2PC reaches a global decision, the application/TM can request a rollback per protocol. Once a commit decision is durable, however, you must not switch to rollback simply because the client stopped waiting.

When participant latency is high, minimize work inside the global transaction: validate input and prepare non-locking data before `begin`, keep only what requires atomicity inside, and never make slow HTTP calls while already prepared.

### 25.1. Deadline propagation to non-participant services

If a workflow step calls a service not participating in XA, deadline propagation limits wait time but does not create global atomicity. Avoid confusing "sharing a request deadline" with "sharing a transaction."

## 26. Post-failure recovery: what to do?

When a system hits an in-doubt transaction, wrong manual actions can produce a commit on one side and a rollback on the other.

### 26.1. Safe investigation procedure

1. **Isolate the transaction:** identify the Xid/global transaction ID, participant branches, timeframe, and owner.
2. **Determine the durable decision:** inspect the transaction manager log/recovery state using vendor-supported tools.
3. **Inspect participant states:** check which branches are prepared, committed, rolled back, absent, or unknown.
4. **Avoid hasty intervention:** do not force ROLLBACK solely because prepared age is high.
5. **Prefer automatic recovery:** restore the coordinator, connectivity, and recovery service first.
6. **If intervention is needed:** require approval, evidence of the global decision, vendor runbooks, and auditing.
7. **Reconcile:** once branches are resolved, verify invariants and business outcomes.
8. **Document the incident:** root cause, lock duration, impact, and preventative actions.

### 26.2. Orphaned prepared transactions

A long-lived prepared branch can result from:

- The coordinator being down or unable to access its log.
- Connection/network partitions.
- Misconfigured recovery IDs after deployment.
- A participant changing resource name or credentials.
- Missing/unreadable TM object store.
- Operators resetting/restoring a DB out of sync with the TM.

The solution is not always "roll back the oldest transaction." You need to know whether a durable COMMIT decision exists and **who owns the decision**.

### 26.3. Heuristic mixed: when atomicity breaks during an incident

If one resource is force-committed while another is rolled back, treat it as a severe data integrity incident. The application must reconcile state and apply **audited corrective business operations**, rather than blindly "re-running the transfer API."

## 27. Observability for distributed transactions

Metrics and logs should cover both performance and recovery:

| Metric | Meaning |
|---|---|
| Global transaction start/commit/abort count | Completion vs. abort rates |
| Prepare latency p50/p95/p99 | Which participant slows down the voting phase |
| Commit completion latency | Time from decision to acknowledgment |
| In-doubt / prepared transaction count | Branches currently awaiting a decision |
| Prepared transaction age | Detects abnormally long-lived locks |
| Lock waits / blocked sessions | Impact on other DB operations |
| XA errors by code and resource | Distinguishes infrastructure vs. transaction errors |
| Heuristic outcome count | Severe divergence requiring intervention |
| Recovery retry count / duration | Effectiveness of recovery |
| Coordinator log durability errors | Risk of being unable to recover decisions |
| Transaction timeout rate | Whether timeout bounds are appropriate |
| Connection pool saturation | Branches holding connections/resources |
| Business reconciliation mismatch | Post-failure correctness verification |

Logs should link **trace ID**, **business operation ID**, and **transaction/Xid** under proper access controls, without placing passwords, tokens, full account numbers, or PII payloads into metric labels. Use bounded-cardinality labels such as resource name, region, phase, outcome, and error class.

### 27.1. Alerts

Recommended alerts:

- In-doubt transaction persisting past the operation's threshold.
- Prepared count rising rapidly while commit rate drops.
- Lock waits or DB log retention spiking after coordinator restart.
- Repeated recovery failures on the same Xid/resource.
- Any XA heuristic outcome appearing.
- TM recovery object store unavailable.
- Transaction timeout or abort spikes per resource.

Thresholds should be based on baselines and business criticality, not copied from a generic number.

## 28. Testing 2PC against real failure modes

Happy-path unit tests are insufficient to prove resilience.

| Scenario | Test Action | Expectation |
|---|---|---|
| Both participants agree | DB-A/DB-B prepare successfully | Both commit; no remaining in-doubt branches |
| One participant returns NO | Constraint violation on DB-B | Global rollback, no partial business effect |
| Participant crashes before prepare | Stop DB-B before voting | TM aborts/recovers per protocol |
| Participant crashes after YES | Kill DB-B while prepared | On restart, branch is discovered and resolved per durable decision |
| Coordinator crashes before durable decision | Kill TM at corresponding point | Recovery does not invent a decision violating protocol |
| Coordinator crashes after durable COMMIT | Kill TM before B receives COMMIT | After recovery, both complete COMMIT |
| Network loss after prepare | Block TM ↔ DB-A connectivity | Prepared branch does not erroneously roll back |
| Client times out after commit | Drop response | Operation status query verifies; retry does not double-transfer |
| High lock contention | Run competing transactions | Alerts fire, bounded resource use, and recovery succeeds |
| Heuristic/manual intervention | Simulate in lab with vendor tools | Identification, reconciliation, and audit procedures verified |
| DB failover | Trigger failover while prepared | Verify resource manager recovery under real topology |
| Deploy changing TM config | Change recovery identity carefully | Old Xids are not orphaned |

**Tests should run in isolated environments**—do not kill production databases or force-commit a live branch to "verify." For multi-zone/replicated platforms, also test primary failover and coordinator log recovery under the target topology.

### 28.1. The highest-value test

Suppose the coordinator has written **durable COMMIT**, A has committed, and B has not yet received the command. After restart, the system must finish committing B, never roll back B, and never create a new business transaction to "retry."

What must be verified is not just a method's return value, but that:

- A and B eventually reflect the expected business result together.
- Evidence of the recovery path exists.
- No in-doubt branches are left behind.
- Clients can query the operation ID without creating duplicate transactions.

## 29. Choosing among 2PC, local transactions, Saga, TCC, and Outbox

### 29.1. High-level decision tree

~~~text
Need atomic data changes?
           |
           +-- Single resource manager only?
           |          |
           |          +--> Prefer local transaction
           |
           +-- Multiple resource managers?
                      |
                      v
        Can the invariant live in one owner/DB?
                      |
              +-------+-------+
              |               |
             Yes             No
              |               |
        Redesign          Need immediate global
        boundary          atomic commit?
                              |
                      +-------+-------+
                      |               |
                     Yes             No
                      |               |
           All resources support   Saga / TCC / Outbox
           XA + recovery?          per business semantics
                      |
              +-------+-------+
              |               |
             Yes             No
              |               |
       Evaluate 2PC and     Do not "fake XA";
       blocking costs       design workflow/compensation
~~~

This is a thinking guide, not an automated architecture selector. Even with full XA support, evaluate transaction duration, RTO/RPO, availability, ownership, and operational readiness.

### 29.2. Quick selection table

| Situation | Usually Preferred | Reason |
|---|---|---|
| Updating multiple tables in one DB | Local ACID transaction | Low overhead, centralized invariant |
| Two XA databases, very short transaction, same ops team, mandatory atomic commit | Consider 2PC | Global atomicity provided recovery and blocking are acceptable |
| Checkout + HTTP Payment Provider | Domain-driven Saga/TCC, idempotency | External provider does not join XA |
| DB commit + emit message | Outbox and idempotent consumer | Eliminates gap between DB write and publish intent |
| Search index after Order commit | Event/read projection | No need to block on all consumers committing |
| High-latency cross-region transactions | Prefer redesigning ownership/workflow | 2PC increases latency and in-doubt duration |
| Workflow waiting for user/approval | Saga/state machine | Never hold prepared DB transactions for hours |
| Controlled legacy enterprise with XA systems | 2PC may fit | Mature transaction manager and recovery tooling available |

## 30. Architecture Decision Record (ADR) template

~~~markdown
# ADR: Should we use 2PC for <business operation>?

## Context
- Business capability:
- Why atomicity across multiple resources is needed:
- Number of participants and owners:
- Resource managers/drivers, XA support:
- Isolation/invariants per resource:
- Network topology/regions:
- Latency/availability SLOs, RTO/RPO:

## Alternatives Compared
1. Consolidate invariant under one owner/local transaction.
2. XA/2PC.
3. Saga orchestration or choreography.
4. TCC with reservation/confirm/cancel.
5. Transactional outbox + async reconciliation.

## 2PC Analysis
- Who acts as transaction manager/coordinator:
- Durable TM log/recovery object store:
- Enlistment and XADataSource/JMS XA configuration:
- Prepare/commit timeouts:
- Lock behavior/transaction duration:
- In-doubt and recovery runbook:
- Heuristic outcomes and approvers:
- Crash/failover tests:
- Data permissions, ownership/coupling:
- Client idempotency and unknown outcomes:

## Decision
- Chosen option:
- Why other options do not fit:
- Accepted trade-offs:
- Guardrails and metrics:
- Rollout/rollback plan:
- Owner and review date:
~~~

Write an ADR before coupling multiple services into a global transaction. If you cannot answer who owns recovery and how global decisions are determined after a crash, the system is not ready to operate 2PC on critical data.

## 31. Practice exercises

### Exercise 1: failure path analysis

Coordinator C orchestrates A and B. A votes YES, B votes YES. C writes durable COMMIT and sends COMMIT to A. A acknowledges, but before sending to B, C crashes.

Questions:

1. What state is B in?
2. Can B unilaterally ROLLBACK because it hasn't received COMMIT?
3. When C restarts, what data must it rely on to continue?
4. If the client timed out, what should the client do instead of submitting a new transfer?
5. Which metrics and alerts detect that branch B has been waiting too long?

**Hint:** the global COMMIT decision is already durable; recovery must carry out this decision. A client timeout does not change the global decision.

### Exercise 2: choosing an architecture

Given three scenarios:

- **Scenario A:** a single PostgreSQL database with `accounts` and `ledger_entries` tables; transferring funds between two accounts.
- **Scenario B:** two XA-capable databases in the same data center, an internal transaction lasting tens of milliseconds, requiring joint commit with dedicated TM/recovery.
- **Scenario C:** customer books a ticket, completes OTP verification, calls an HTTP payment provider, holds seats for 15 minutes, and sends a confirmation email.

Choose local transaction, 2PC, or Saga/TCC/Outbox for each case. State at least three decision criteria and one failure mode to test for each choice.

**Hint:** A needs no distributed transaction if data resides in the same resource manager; B may consider XA if costs/recovery are acceptable; C must not hold prepared transactions while waiting on OTP and external APIs.

### Exercise 3: finding bugs in a Java design

A Spring class has a method annotated with `@Transactional` that calls:

~~~text
accountRepository.save(...) -> DataSource A (local)
balanceRepository.save(...) -> DataSource B (local)
httpClient.post("/payment/charge")
~~~

The developer concludes "we have 2PC because `@Transactional` wraps the whole method."

Identify:

1. Why two local DataSources do not automatically participate in XA.
2. What configuration components are required for two DBs to share one global transaction.
3. Why the HTTP payment charge is not rolled back by the annotation.
4. What the system must do on a timeout after charging.
5. How business boundaries could be redesigned to avoid a long global transaction.

### Exercise 4: operating an in-doubt transaction

A dashboard shows a prepared branch holding locks on the `ledger` table for 20 minutes. A staff member proposes running `ROLLBACK PREPARED` immediately because the customer received HTTP 504.

Write the investigation steps, how to determine the durable global decision, the TM's role, evidence required before manual intervention, and post-recovery reconciliation.

**Hint:** HTTP 504 does not prove a global ABORT. Separate the caller's experience from the transaction manager's state.

## 32. Production readiness checklist for 2PC

- [ ] Genuine global atomic commit requirement that cannot be solved more simply inside one owner/local transaction.
- [ ] All participants verified to support prepare/commit/rollback and recovery in practice.
- [ ] Transaction manager has durable logs, backups, recovery identity, and clear operational ownership.
- [ ] Resources are enlisted into exactly **one global transaction**.
- [ ] `@Transactional` is not mistaken for automatic XA across databases.
- [ ] External HTTP APIs are not assumed to join 2PC automatically.
- [ ] Transactions are short and lock scopes are controlled.
- [ ] Isolation, concurrency, and business invariants are designed independently of 2PC.
- [ ] Idempotency/operation status model exists for client retries after timeouts.
- [ ] Clear transaction timeout and request deadline policies are defined.
- [ ] Failure modes before/after prepare and after durable commit decision are understood.
- [ ] Runbooks exist for in-doubt, heuristic, XA recovery, and business reconciliation.
- [ ] Alerts exist for prepared age, lock waits, aborts, heuristics, and recovery failures.
- [ ] Crash/failover tests have been run in both phases, not only happy paths.
- [ ] Latency/availability SLOs and costs are measured against local transactions/Saga.
- [ ] An ADR documents trade-offs in autonomy, coupling, and scalability.
- [ ] A plan exists to evolve away from or manage 2PC long-term as the system grows.

## 33. Key Takeaways

**2PC consists of two phases: PREPARE so all participants confirm readiness, then COMMIT/ABORT following a durable global decision.** When successful and resource/recovery assumptions hold, it coordinates commit atomicity across participating resources. However, prepared participants can become **in-doubt**, holding locks and waiting when the coordinator is unavailable; implementation also requires a transaction manager, XA-capable resources, durable logs, monitoring, and recovery procedures.

Use 2PC when there is **a genuine atomic commit requirement, short transactions, compatible participants, and strong operational capability**. For workflows spanning independent microservices, payment gateways, emails, events, or long-running tasks, consider **local transactions, Saga/TCC, transactional outbox, idempotency, and reconciliation**. A sound decision is one that protects business invariants within a level of dependency and operational cost your system can sustain.
