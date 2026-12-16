# Evaluating Synchronization and Contention on Shared Resources

## Learning Objectives

After this lesson, you will be able to:

- Distinguish race conditions, data races, and resource contention.
- Identify mutable state or resources concurrently accessed by multiple threads, processes, or services.
- Evaluate critical section scope and locking granularity appropriate for a resource.
- Analyze deadlocks, starvation, lock convoys, and the performance impact of synchronization.
- Choose synchronization mechanisms or state-ownership designs to reduce contention.
- Test correctness when multiple operations execute concurrently.

## 1. Shared State Creates Coupling Between Components

Two components may never call each other directly yet still depend on the same state or resource. For example, multiple requests update the same account balance, multiple workers process one queue, multiple processes write to one file, or multiple services share a single vendor rate limit.

**Shared state** is data or a resource accessible by multiple components. It can be an in-memory variable, cache, queue, file, database record, device, or external service.

Sharing state can be convenient, but it creates a form of coupling: components depend jointly on how data is structured, update rules, and when changes happen. If multiple parties can write, determining who owns decisions and how to coordinate becomes harder.

When operations execute concurrently, execution order can vary from run to run. If the outcome depends on that order, the system can suffer bugs that surface only under high load or within narrow timing windows.

The design goal is to ensure operations on shared resources remain correct and predictable while limiting how many components must know how synchronization works. A good boundary usually places state ownership and update rules in one clear location.

## 2. Distinguishing Race Conditions, Data Races, and Contention

These three concepts are related, not synonymous.

### 2.1. Race Condition

A **race condition** occurs when a system's outcome depends on the relative order or timing of concurrent operations. If the order changes, the result can differ or violate business rules.

For example, two requests both read a balance of 1,000,000 VND. Each request wants to deduct 700,000 VND. If both read the old value before writing, both may conclude the account has enough funds and apply the update. The final balance can violate the business rule "negative balances are not allowed."

### 2.2. Data Race

A **data race** is a form of concurrent memory access where at least one access is a write and the accesses are not synchronized under the language or platform's memory model. Data races can produce inconsistent reads or undefined behavior in some languages.

A business-level race condition can occur even when every individual read and write is runtime-safe. For instance, a multi-step read-then-write sequence can be interleaved by another request. Thus, "each instruction is atomic" does not mean "the whole workflow is atomic."

### 2.3. Resource Contention

**Resource contention** occurs when multiple operations need the same limited resource simultaneously and must wait for one another. The resource might be a mutex, connection pool, CPU, disk, queue, locked database row, or external service request quota.

Contention can occur even when a system is completely correct with respect to synchronization. For instance, a mutex protects data accurately, yet every request waits on that single lock, causing throughput to drop as load grows.

| Concept | Question to Ask | Typical Consequence |
| --- | --- | --- |
| Race condition | Does the outcome depend on execution order? | Incorrect or inconsistent business results. |
| Data race | Are there conflicting memory accesses lacking synchronization? | Corrupted data or unsafe behavior under the memory model. |
| Resource contention | Must multiple parties wait on the same resource? | Rising latency, dropping throughput, and variable wait times. |

A design must check both correctness and scalability. Simply adding locks can eliminate a race condition while introducing severe contention.

## 3. Why Are Read-Then-Write Operations Error-Prone?

Many updates follow a pattern of "read current value, compute new value, then write back." If this sequence is not protected as a unified operation, requests can interleave.

Illustrative example:

~~~ts
async function withdraw(accountId: string, amount: number): Promise<void> {
  const account = await repository.findById(accountId);
  if (account.balance < amount) {
    throw new Error("Insufficient funds");
  }

  account.balance -= amount;
  await repository.save(account);
}
~~~

Suppose the initial balance is 1,000,000 VND and two requests simultaneously withdraw 700,000 VND. Both may read the old balance before either saves its result. Both pass the check even though the total withdrawal exceeds the balance.

One possible execution schedule is:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Repository
    A->>DB: Read balance = 1,000,000
    B->>DB: Read balance = 1,000,000
    A->>A: Check sufficient funds
    B->>B: Check sufficient funds
    A->>DB: Write balance = 300,000
    B->>DB: Write balance = 300,000
    Note over A,DB: Both requests can report success even though total withdrawals exceed the initial balance.
~~~

This is a logic bug caused by check and update not executing as a single consistent unit. Choose a protection mechanism matching where state is stored and the deployment scope.

## 4. Identifying the Resource and Region to Protect

Before picking a mutex, lock, or transaction, identify precisely which resource is shared and which invariants must hold.

Examples:

- A counter tracking the number of active requests.
- An account record holding a balance.
- A log file written by multiple workers.
- A cache holding login session state.
- A job queue with multiple consumers.
- A shared quota across all instances calling a partner API.

For each resource, answer:

1. Who reads and who writes?
2. How many threads, processes, or instances access it concurrently?
3. Which operations must be treated as one atomic unit?
4. Which invariants must always hold before and after an update?
5. Does the resource live in one process, one machine, or across multiple machines?
6. If one party stops mid-operation, how can state recover?

Not every code block accessing shared data needs a lock. If data is immutable after creation, or each component owns a private copy that cannot be overwritten, synchronization may be unnecessary. Locks make sense only when protecting an invariant against potentially conflicting operations.

## 5. Critical Sections and Lock Scope

A **critical section** is a segment of operations on a shared resource that must execute under an exclusion or synchronization rule. With a mutex, only one owner at a time may enter the region protected by that mutex.

Lock scope must be wide enough to protect the entire invariant, yet narrow enough to avoid holding the resource longer than necessary.

### 5.1. Locking Too Narrowly

If only the write operation is locked while read and check stay outside, two requests can still read the same stale value and then write sequentially. The lock fails to cover the complete read, check, and update sequence.

Example of flawed thinking:

~~~ts
const current = await readBalance(accountId);
if (current >= amount) {
  await mutex.runExclusive(async () => {
    await writeBalance(accountId, current - amount);
  });
}
~~~

Two requests can read the same balance before acquiring the lock. Even though writes are serialized, the calculation uses stale data. The protected region must include re-reading the current value, checking the condition, and updating—or using a single atomic operation at the storage layer.

### 5.2. Locking Too Broadly

If a lock is held during network calls, user waits, large file reads, or unrelated calculations, other requests must wait a long time. This reduces concurrency and can create queues waiting on the lock.

Practical guidelines:

- Prepare data that does not depend on shared state before acquiring the lock.
- Keep the critical section focused on reading, checking, and updating the protected state.
- Release the lock as soon as the invariant is secured.
- Avoid holding locks across slow I/O if transactions, intermediate states, or another design can be used.

Do not shrink a lock region by omitting a step required to protect the invariant. Prioritize correctness first, then measure performance and adjust structure.

## 6. Granularity: Coarse-Grained vs. Fine-Grained Locks

**Lock granularity** describes the scope of resources protected by a single lock.

| Locking Approach | Example | Advantages | Trade-offs |
| --- | --- | --- | --- |
| Coarse-grained | One lock protecting the entire account list. | Easy to understand, low risk of conflicts across multiple locks. | Operations on different accounts still block each other. |
| Fine-grained | Each account has its own lock. | Operations on different accounts can run in parallel. | Managing many locks is complex; multi-account operations need lock ordering rules. |

Coarse-grained locks fit when data is small, load is low, and simplicity is prioritized. When contention is measured and clear, fine-grained locking can improve concurrency. However, adding many locks without ordering rules increases deadlock risk.

Choose granularity based on invariants and access patterns. When transferring money between two accounts, per-account locking lets unrelated transfers run in parallel, though a given transfer still needs to lock both accounts in a consistent order.

## 7. Common Synchronization Mechanisms

No single mechanism fits every resource type. Choose based on sharing scope, conflict frequency, and consistency requirements.

### 7.1. Mutex

A mutex (mutual exclusion) allows one thread or task to own a lock at a time. It is suited to protecting mutable state within a single process or a runtime supporting that locking primitive.

A mutex does not automatically protect data in other processes or other instances. If an application runs multiple containers, each container has its own mutex; those mutexes do not coordinate with one another.

### 7.2. Semaphore

A semaphore limits how many tasks may use a pool of resources simultaneously. For example, a connection pool might permit at most 20 concurrent operations. Semaphores fit when a resource has finite capacity and strict single-task exclusion is unnecessary.

### 7.3. Read-Write Lock

A read-write lock permits multiple concurrent readers when no writer is active, while writers require exclusive access per the mechanism's rules. It helps when reads are frequent and writes are rare. If writers starve waiting for readers—or vice versa—check fairness policies and measure actual wait times.

### 7.4. Atomic Operation

An atomic operation performs an update that cannot be interleaved under platform guarantees. For example, an atomic counter increment prevents two threads from reading and overwriting each other's result.

An atomic counter solves only single-counter updates. It does not automatically protect a complex invariant spanning multiple fields or resources. Multi-step rules require transactions, locks, or a different update model.

### 7.5. Database Transactions and Locks

When state resides in a database, database transactions and concurrency controls are usually the right place to protect updates. For instance, instead of reading a balance into the application before deciding to update, use a conditional statement:

~~~sql
UPDATE accounts
SET balance_minor = balance_minor - :amount
WHERE account_id = :account_id
  AND balance_minor >= :amount;
~~~

The application inspects the affected row count. If zero rows were updated, either the account does not exist or the balance is insufficient under the condition; the system can distinguish the two cases with an appropriate query if business rules require it.

For transfers between two accounts, ensure both updates succeed together or roll back together in one transaction. When using row locks, lock accounts in a stable identifier order to reduce cross-locking risks. Exact syntax and isolation levels depend on the database; check the documentation and behavior of your DBMS.

### 7.6. Optimistic Concurrency Control

Optimistic concurrency control assumes conflicts are infrequent. Each record carries a version or concurrency token. On update, the application writes only if the version still matches what was read:

~~~sql
UPDATE documents
SET content = :new_content,
    version = version + 1
WHERE document_id = :id
  AND version = :expected_version;
~~~

If zero rows are updated, another operation changed the data. The caller can re-read, merge, or report a conflict. This works well for read-heavy, write-light workloads where holding long locks is undesirable.

## 8. Deadlock, Starvation, and Lock Convoys

Synchronization can introduce new problems if lock acquisition and retention are not carefully designed.

### 8.1. Deadlock

A deadlock occurs when tasks wait on each other in a cycle and none can proceed.

Example:

- Transaction A holds the lock on account 1 and waits for the lock on account 2.
- Transaction B holds the lock on account 2 and waits for the lock on account 1.
- Neither A nor B can proceed to release the lock it holds.

One way to reduce this risk is enforcing a uniform lock acquisition order, such as always locking the smaller account ID before the larger account ID. Also add timeouts or rely on database deadlock detection, and design bounded retries when a transaction is safely aborted.

### 8.2. Starvation

Starvation occurs when a task repeatedly fails to acquire a resource because other tasks keep receiving priority or monopolizing the resource. A system with high overall throughput can still leave specific requests waiting indefinitely.

Mitigate starvation with appropriate fairness policies, bounded lock hold times, bounded retries, and high-percentile latency monitoring. Fairness can lower throughput in some cases, so weigh trade-offs against product requirements.

### 8.3. Lock Convoy

A lock convoy appears when many tasks queue behind the same lock. When the lock holder is preempted or runs slowly, the queue lengthens and parallel execution degrades.

Monitor lock wait time, lock hold time, waiting task counts, and timeout rates. If a lock becomes a bottleneck, consider shrinking the critical section, partitioning resources, or switching to a model that avoids sharing mutable state.

## 9. When Should Sharing Mutable State Be Avoided?

Synchronization is not the first solution to every problem. A stronger way to reduce coupling is restricting how many components can mutate the same state.

### 9.1. Immutable Data

Data immutable after creation can be read by multiple components without write locks. When changes are needed, create a new version and publish the new reference using platform-safe publication mechanisms.

### 9.2. Message Passing

Instead of multiple workers mutating one object, send update request messages to a single state-owning component. That component processes messages sequentially or per a defined policy.

For example, an actor owns an account's state and receives deposit, withdrawal, or transfer commands. Callers do not touch the mutable balance directly; they send commands through a mailbox. This clarifies ownership and reduces write conflicts, though backpressure, durable storage, and recovery upon actor failure still need attention.

### 9.3. Partitioning or Sharding

Partition resources by ownership key, such as sharding by account ID. Each partition can be processed independently, reducing the number of tasks competing for the same state region. Cross-partition operations become more complex and may require multi-party coordination.

### 9.4. Single Writer

A single component is responsible for writing a data region while others send requests or read only. Single-writer makes invariant enforcement clear and reduces the need for distributed locking. In exchange, the writer can become a bottleneck without appropriate partitioning or scaling.

## 10. Synchronization in Distributed Systems

When an application runs across multiple processes or machines, an in-process mutex cannot protect resources shared across instances.

### 10.1. Distributed Locks

A distributed lock lets multiple instances coordinate access to a resource via a shared coordination service. For example, a scheduled job must ensure only one worker runs at a time.

A distributed lock must define:

- How ownership is acquired and released.
- A lease or lock expiration to prevent locks from persisting forever if a worker crashes.
- How to handle a lock-holding worker that pauses longer than its lease.
- Network partitions and failures of the lock service itself.
- How to prevent a stale worker from continuing to write after its ownership expired.

Relying on lease duration alone can be insufficient. A worker may pause, its lease expires, another worker acquires the lock, and then the old worker resumes. A **fencing token** is a monotonically increasing number issued with each lock grant; the target storage system can reject operations carrying an older token. This prevents a stale owner from overwriting data after losing authority—provided the target resource actually validates the token.

Distributed locks increase operational complexity. If transactions, unique constraints, compare-and-set, or a platform single-writer mechanism can be used instead, evaluate those options first.

### 10.2. Do Not Confuse Locks with Transactions

A lock coordinates access within a scope; a transaction defines a group of data operations committed or rolled back under storage-system guarantees. A distributed lock does not automatically make writes across multiple independent systems into an atomic transaction.

If a workflow updates a database and then calls a partner API, a lock cannot roll back side effects that already occurred at the partner. Design intermediate states, idempotency, outboxes, sagas, or compensating actions according to business requirements.

### 10.3. Shared Quotas and Rate Limits

If multiple instances call a partner API with a shared quota, per-instance local counters can let aggregate traffic exceed the limit. You need a shared quota coordinator or per-instance budget allocation with safety margins. The choice must account for latency, availability, and behavior when the coordinator is unreachable.

## 11. Measuring Contention and Performance Impact

Do not optimize locks based on guesswork. Collect metrics under representative load:

- **Lock wait time:** time tasks spend waiting to acquire locks.
- **Lock hold time:** duration locks remain held.
- **Queue depth:** number of tasks waiting on a resource.
- **Timeout and retry rate:** frequency of failing to acquire resources or retrying.
- **Throughput:** operations completed per unit of time.
- **Latency percentiles:** p50, p95, and p99 latency to expose tail-slow requests.
- **Conflict rate:** fraction of updates rejected due to version changes or transaction conflicts.

If throughput drops as worker count increases while CPU stays low, workers may be waiting on I/O or locks. If lock hold time climbs, look for slow operations inside critical sections. If wait time grows while hold time stays steady, competing task volume may exceed the resource's capacity.

Measure at both the application layer and storage resources. Low wait time on an application mutex does not prove the database is free of contention; conversely, the database may be locking rows while the application waits on a connection pool.

## 12. Testing Correctness Under Concurrent Access

Sequential tests are insufficient to prove an operation is safe when multiple callers run concurrently. Design tests that intentionally induce conflicts.

### 12.1. Testing Invariants Under Concurrent Load

For an account disallowing negative balances, issue many concurrent withdrawal requests. After all finish, assert:

- The balance is non-negative.
- Total successful withdrawals do not exceed the initial balance.
- Each successful transaction is recorded once.
- Rejected requests report an appropriate reason.

Do not check merely that no exceptions were thrown. Verify final state and business invariants.

### 12.2. Replaying Across Multiple Execution Schedules

Race conditions can be hard to reproduce. Use barriers or latches in tests to align tasks so they read data together before proceeding to write. Repeat runs and raise concurrency to expose schedule-dependent bugs.

Pseudocode example:

~~~ts
const barrier = new Barrier(2);

async function concurrentWithdraw(amount: number) {
  const balance = await repository.readBalance(accountId);
  await barrier.wait(); // Both tasks have read before writing.
  if (balance < amount) return "rejected";
  await repository.writeBalance(accountId, balance - amount);
  return "accepted";
}
~~~

This snippet intentionally creates a race to illustrate testing. The barrier represents a test synchronization tool; do not put this coordination pattern in production logic.

### 12.3. Testing Timeouts, Deadlocks, and Recovery

Test cases where locks are not released on time, transactions abort, workers crash mid-processing, and leases expire. Verify the system recovers without losing or duplicating operations.

### 12.4. Testing at the Right Scope

Unit tests can verify coordination logic using fake mutexes. Integration tests must verify transactions, isolation levels, row locks, and unique constraints on a real database or compatible environment. Distributed system tests must span multiple instances, since single-process tests cannot prove distributed coordination works.

## 13. Evaluation Scenario: Multiple Workers Updating a Shared Quota

Suppose an application runs 5 instances. Each instance runs multiple workers, and all call a partner API. The partner permits at most 1,000 requests per time window. Each instance currently uses a local counter allowing 1,000 requests.

This design can exceed the quota because each instance is unaware of traffic from the other instances. Adding a mutex inside each instance protects only its local counter; it does not enforce a shared limit.

To evaluate the design:

1. Determine whether the quota applies to the whole application or per credential/tenant.
2. Locate every place issuing requests and every place counting quota.
3. Define the time window, reset rule, and how partner 429 responses are handled.
4. Compare options: shared quota coordinator, distributed token bucket, per-instance budget allocation, or gateway rate limiting.
5. Evaluate behavior when the coordinator disconnects: stop sending, fall back to a reserve budget, or accept bounded overrun risk.
6. Test multiple concurrent instances and verify total requests obey the chosen policy.
7. Monitor remaining quota, throttling counts, and wait times to tune parameters.

A shared counter lets instances coordinate, yet it can also become a bottleneck or single point of failure. Define policy when the coordinator is unavailable and measure latency impact. Distributed token buckets or per-instance budget allocation can be used if traffic patterns allow.

## 14. Common Mistakes

**Adding a mutex without protecting the entire invariant.** Locking only the write while leaving read and check outside still allows two callers to act on the same stale data. Identify the full operation sequence requiring consistency.

**Using local mutexes for multi-instance data.** Each process holds its own separate lock. Use synchronization where the resource is shared, or redesign ownership.

**Holding locks during network calls or long I/O.** This lengthens wait times and can cause lock convoys. Shrink critical sections and avoid holding locks across unnecessary work.

**Using coarse locks for everything.** Independent operations are needlessly serialized. Measure contention and consider fine-grained locks or partitioning.

**Acquiring multiple locks without an ordering rule.** Two tasks can lock resources in opposite orders and deadlock. Establish a consistent acquisition order.

**Retrying infinitely on conflict.** Unbounded retries amplify load and cause starvation. Use retry caps, backoff, and clear conflict handling policies.

**Treating distributed locks as absolute guarantees.** A lease can expire while an old worker is still running. Consider fencing tokens and verify the target resource checks ownership.

**Testing only sequentially.** Single-threaded tests do not generate interleaved schedules. Run concurrency tests, multi-instance tests, and invariant checks.

## 15. Process for Choosing a Synchronization Mechanism

When multiple components access a resource, proceed in order:

1. **Identify the owner:** which module, process, database, or service owns the resource?
2. **Identify invariants:** what must always remain true after one or more operations?
3. **Identify access scope:** are callers within one thread, one process, or multiple instances?
4. **Look for mutable-sharing-free options:** consider immutable data, message passing, single writer, or partitioning.
5. **Select the right mechanism:** atomic operations, mutexes, semaphores, read-write locks, transactions, optimistic concurrency, or distributed coordination.
6. **Define the critical section:** include all steps requiring protection and exclude unrelated work from lock duration.
7. **Handle synchronization failures:** define timeouts, lock ordering, retries, cancellation, and recovery.
8. **Test under contention:** generate concurrent operations and verify invariants, not just request success.
9. **Measure performance:** track wait times, hold times, throughput, latency, and conflict rates.
10. **Re-evaluate boundaries:** ensure one module owns the boundary cleanly and callers do not manually coordinate internal locks.

## 16. Review Checklist

- Have the shared resource and all accessing parties been identified?
- Can any race conditions or data races violate invariants?
- Have correctness bugs been distinguished from performance contention?
- Does the critical section cover the entire operation that must be atomic?
- Are locks held during network calls or unnecessary I/O waits?
- Does lock granularity match resource independence?
- Is there a lock ordering rule to prevent deadlocks?
- How are timeouts, cancellation, retries, and starvation handled?
- Does the synchronization mechanism cover the entire deployment scope?
- Can mutable state sharing be reduced with immutable data, message passing, or a single writer?
- Do tests induce concurrent access and verify final invariants?
- Are lock wait, hold time, queue depth, and latency metrics available to assess contention?

Synchronization and shared resource contention must be evaluated together. Appropriate locking mechanisms protect invariants, while clear ownership design shrinks the number of components that must coordinate directly. By measuring contention, bounding critical sections, and testing concurrent execution schedules, teams can preserve correctness while maintaining system scalability and maintainability.
