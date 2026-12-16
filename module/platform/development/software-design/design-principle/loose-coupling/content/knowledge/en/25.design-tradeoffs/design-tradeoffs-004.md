# Evaluating Data Copying vs. Sharing References

When two components need the same data, there are two common ways to share it: create a dedicated copy for the consumer or pass a reference to the same object. This choice directly affects data ownership, independent modifiability, consistency, thread safety, and memory overhead.

For example, a notification service needs order details. It can receive an immutable snapshot containing the order ID, recipient, and total amount; or it can receive a reference to the `Order` object managed by the order module. The first approach establishes a clear data boundary and lets the notification service operate independently. The second avoids copying and allows reading the same in-process state, but the consumer might inadvertently depend on the lifecycle or mutable state of an object owned by another module.

There is no single right choice for every situation. **Data copying** fits when snapshots, independent ownership, or stable communication boundaries are needed. **Sharing references** can fit when components genuinely share ownership of an object within a controlled scope, need continuous identity, or when copying costs are prohibitive. What matters is determining who is allowed to modify the data, who is responsible for its lifecycle, what point-in-time state the consumer needs, and whether the contract permits those changes.

In loosely coupled design, avoid sharing mutable references across boundaries simply out of convenience. Choose the mechanism based on semantics and ownership, then verify performance costs with real measurements.

## 1. Distinguishing Values, Objects, and References

A variable can hold a value directly or a reference to an object. When assigning one reference variable to another, both variables can point to the same object:

~~~java
Order order = new Order("ORD-100", OrderStatus.PENDING);
Order shared = order;

shared.markPaid();

System.out.println(order.status()); // PAID
~~~

No copy of `Order` is created. Both variables observe the same object; mutations made through one reference are visible through the other. This is **aliasing**.

If a new snapshot is created:

~~~java
OrderSnapshot snapshot = new OrderSnapshot(
        order.id(),
        order.status());

order.markCancelled();

System.out.println(snapshot.status()); // PAID
System.out.println(order.status());    // CANCELLED
~~~

The snapshot preserves the values at the time of creation. Modifying the source object does not automatically update the copy.

These two approaches express two different contracts:

- Shared reference: the consumer looks at the same object with identity and can observe subsequent changes.
- Copy: the consumer receives independent data as of creation time; the source object and the copy have separate lifecycles.

Distinguish copying from serialization. Serialization typically produces a data representation for transmission or storage; deserialization creates a new object on the receiving side. However, if two objects are wired back to the same cache or store, they can still observe shared data through a different mechanism.

## 2. Copying Data Creates Clearer Ownership

When a provider creates an immutable DTO for a consumer, the provider decides which data is published. The consumer receives a value it can store, forward, or process without accessing internal entities.

For example:

~~~java
public record OrderNotification(
        OrderId orderId,
        String recipientName,
        EmailAddress recipientEmail,
        Money total,
        Instant confirmedAt) {
}

interface NotificationPort {
    void sendOrderConfirmation(OrderNotification notification);
}
~~~

The application service creates a snapshot at the boundary:

~~~java
Order order = orders.get(orderId);

OrderNotification notification =
        new OrderNotification(
                order.id(),
                order.customerName(),
                order.customerEmail(),
                order.total(),
                clock.instant());

notificationPort.sendOrderConfirmation(notification);
~~~

The notification adapter only receives the fields it needs. It cannot call setters on `Order`, load additional relations, or mutate order status. If the aggregate is refactored, mapping at the boundary absorbs the change.

Copying at contracts also helps:

- Limit sensitive data being shared.
- Prevent consumers from holding references to short-lived objects.
- Reduce dependencies on internal classes or ORM entities.
- Test using small, deterministic fixtures.
- Produce snapshots that can be logged or stored for reconciliation per policy.
- Pass data across threads, queues, or other processes more easily.

Copies are valuable when data needs independent ownership. However, copies also introduce the responsibility of updating or accepting stale data; that must be reflected in the semantics.

## 3. Sharing References Preserves Identity and Continuous State

There are cases where multiple components within the same boundary need to operate on the same object. For example, entities within an aggregate may hold references to the same value object or child entity inside a managed domain model.

~~~java
final class ShoppingCart {
    private final List<CartLine> lines = new ArrayList<>();

    void add(Product product, Quantity quantity) {
        lines.add(new CartLine(product.id(), quantity));
    }

    Money total(PriceCatalog catalog) {
        return lines.stream()
                .map(line -> catalog.priceOf(line.productId())
                        .multiply(line.quantity()))
                .reduce(Money.zero(), Money::add);
    }
}
~~~

Inside an aggregate, methods can operate on the same state to protect invariants. There is no need to copy the entire aggregate on every internal method call. Entity identity also matters: two references to the same `Customer` entity represent the same customer within a persistence context.

Shared references can be useful when:

- Objects belong to the same aggregate or a boundary with clear ownership.
- A single identity must be preserved within a unit of work.
- Multiple operations must coordinate on the same mutable state.
- Data is very large and repeated copying incurs significant cost.
- A cache or object registry has a clear owner and synchronization policy.
- A framework requires an identity map or object lifecycle management.

However, a shared reference does not automatically create a good contract. If another module receives a mutable entity and calls setters directly, it can break aggregate invariants. Therefore, even when sharing identity, restrict access via meaningful methods, small interfaces, and encapsulation.

## 4. Aliasing and Shared Mutable State Are Sources of Risk

Aliasing becomes dangerous when multiple components can modify the same object without knowing about each other. For example:

~~~java
final class OrderService {
    private final List<OrderLine> lines;

    OrderService(List<OrderLine> lines) {
        this.lines = lines;
    }

    List<OrderLine> lines() {
        return lines;
    }
}
~~~

The caller retains the list passed into the constructor and can mutate it after `OrderService` is constructed:

~~~java
List<OrderLine> source = new ArrayList<>();
source.add(new OrderLine("SKU-1", 1));

OrderService service = new OrderService(source);

source.clear(); // Mutates the state the service is using.
~~~

A consumer calling `lines()` can also mutate the internal collection directly. The service's state thus depends on external actions.

This is shared mutable state: multiple places can read and write the same state. Risks include:

- Unexpected mutations from callers or consumers.
- Invariants broken outside controlling methods.
- Race conditions when multiple threads access concurrently.
- Tests affecting one another by sharing mutable fixtures.
- Hard-to-reproduce bugs dependent on operation order.
- Unclear responsibility for updates and cleanup.

If shared mutation is not needed, copy inputs and expose unmodifiable views:

~~~java
final class OrderService {
    private final List<OrderLine> lines;

    OrderService(List<OrderLine> lines) {
        this.lines = List.copyOf(lines);
    }

    List<OrderLine> lines() {
        return lines;
    }
}
~~~

`List.copyOf` creates an unmodifiable collection over the returned reference. However, this is a **shallow copy**: if `OrderLine` elements are mutable, the caller can still mutate element objects referenced by both sides. Choose immutable elements or perform deep copying when semantics require it.

## 5. Distinguishing Shallow Copy and Deep Copy

Copying does not always produce a completely independent object graph.

### Shallow copy

A shallow copy creates a new outer object, while inner reference fields still point to the old objects:

~~~java
final class CustomerProfile {
    String name;
    Address address;

    CustomerProfile shallowCopy() {
        CustomerProfile copy = new CustomerProfile();
        copy.name = this.name;
        copy.address = this.address;
        return copy;
    }
}
~~~

After copying, the two profiles are distinct outer objects but share the same `Address` reference. Modifying the address through one profile can be observed in the other.

Shallow copy fits when inner fields are immutable or when sharing child object identity is intentional.

### Deep copy

A deep copy creates independent child objects according to defined rules:

~~~java
final class CustomerProfile {
    String name;
    Address address;

    CustomerProfile deepCopy() {
        CustomerProfile copy = new CustomerProfile();
        copy.name = this.name;
        copy.address = this.address == null
                ? null
                : this.address.copy();
        return copy;
    }
}
~~~

Deep copy fits when consumers need to modify an object graph independently. However, it can cost CPU, memory, and complexity if the graph has cycles, shared identities, lazy relations, or non-copyable external objects.

Do not implement deep copy by arbitrarily serializing and deserializing. That can drop transient state, alter identity, require every object to be serializable, and complicate version handling. Explicitly define which objects must be copied, which fields are shared, and which must be recreated.

## 6. Immutable Objects Make Sharing Safer

If an object cannot change after creation, multiple consumers can hold the same reference without worrying that one side will alter the state observed by another.

~~~java
public record Address(
        String street,
        String city,
        String postalCode,
        String countryCode) {
}
~~~

`Address` contains only immutable values, so references can be shared safely within an appropriate scope. There is no need to copy an immutable value object merely to prevent aliasing because there is no mutation to propagate.

However, Java `record`s only provide shallow immutability at the component reference level. If a record holds a mutable `List`, the list can still be mutated:

~~~java
public record OrderSnapshot(List<OrderLine> lines) {
}
~~~

Both the collection and its elements must be protected:

~~~java
public record OrderSnapshot(List<OrderLineSnapshot> lines) {
    public OrderSnapshot {
        lines = List.copyOf(lines);
    }
}
~~~

This example is safer if `OrderLineSnapshot` is also immutable. If elements are mutable, map them to immutable snapshots or copy elements according to semantics.

Immutable objects can be shared across threads and modules more easily, reducing the need for locks and defensive copies. Yet immutability does not mean the data is always fresh; an immutable snapshot can still become stale relative to the source.

## 7. Defensive Copying Protects Encapsulation

Defensive copying is the technique of copying data at boundaries so the receiver cannot mutate the owner's internal state.

When receiving a collection:

~~~java
final class PricingRules {
    private final List<DiscountRule> rules;

    PricingRules(List<DiscountRule> rules) {
        this.rules = List.copyOf(rules);
    }
}
~~~

When returning an array:

~~~java
final class SecretBytes {
    private final byte[] value;

    SecretBytes(byte[] value) {
        this.value = value.clone();
    }

    byte[] copyValue() {
        return value.clone();
    }
}
~~~

Arrays are mutable, so returning `value` directly would allow callers to mutate internal contents. `clone()` creates a new copy on both input and output.

Defensive copying is useful for:

- Byte arrays containing binary data.
- Privately owned collections.
- Mutable configuration structures.
- Legacy mutable dates or objects.
- Request objects received from callers.
- Data requiring a snapshot before being handed to a background task.

Do not copy every object unconditionally. For large, immutable objects, copying may increase cost without increasing safety. Determine whether the caller can mutate the object and whether ownership needs to be transferred.

## 8. Ownership and Lifecycle Matter More Than Copy Count

Before choosing between copying and sharing a reference, answer three questions:

1. **Who owns the data?** Which component has permission to modify it and responsibility for protecting invariants?
2. **Who manages the lifecycle?** How long does the object live, who may hold references, and when is it released?
3. **Which semantics does the consumer need?** A point-in-time snapshot, the latest state, or continuous identity?

For example, a repository returns a domain entity managed within a transaction. The application service can use that entity within the unit of work to update state and save it. However, a notification adapter should receive a snapshot of the data to send rather than holding onto the entity after the transaction finishes.

A practical rule of thumb:

- Same owner, same lifecycle, same invariants: controlled reference sharing can work.
- Different owners or different lifecycles: prefer separate contracts/values.
- Read-only consumers and immutable objects: sharing references can be safe.
- Consumers needing independent edits: copy or issue new commands.
- Consumers needing historical snapshots: copy data at the time of the event.
- Consumers needing current state: use explicit query/read ports.

Clear ownership prevents two modules from both assuming they have the right to modify or delete an object.

## 9. Snapshots and Shared References Have Different Time Semantics

A snapshot answers the question: "What was the data at the moment it was captured?"

A mutable shared reference answers the question: "What state does this object have right now when I read it?" State can change between two reads.

For example:

~~~java
OrderSnapshot snapshot = order.toSnapshot();
OrderReference reference = new OrderReference(order);

order.markShipped();

snapshot.status();   // May still be PAID.
reference.status();  // May be SHIPPED.
~~~

This is not only a technical difference. It is a business difference.

Snapshots fit:

- Historical events.
- Audit records.
- Point-in-time reports.
- Emails or documents that must preserve issued content.
- Background jobs needing stable inputs.
- Data sent to another process or system.

Queries or shared references fit:

- Screens needing the latest state.
- A use case within the same unit of work.
- Caches with explicit invalidation policies.
- Components operating together on an aggregate inside one boundary.

If a consumer needs a snapshot but only receives an ID to query later, the data may already have changed. If a consumer needs the latest state but only holds a snapshot, it may display stale data. Contracts must specify timing and semantics clearly.

## 10. Copying Across Process and Module Boundaries

In communication over a network or message broker, in-memory object references cannot normally be shared directly between two processes. Data must be represented as a payload, transmitted, and reconstructed into objects on the receiving side.

Example event:

~~~java
public record OrderShippedEvent(
        EventId eventId,
        OrderId orderId,
        ShipmentId shipmentId,
        Instant shippedAt,
        List<ShippedLine> lines) {
}
~~~

The producer creates an event snapshot and serializes it. The consumer receives a representation and constructs its own object. This is copying across a distributed boundary.

Benefits:

- Producers and consumers do not need the same runtime objects.
- Contracts can be versioned and verified independently.
- Consumers can process asynchronously.
- Payloads can be stored for replay or audit.
- Consumers cannot mutate objects sitting in the producer's memory.

Costs and risks:

- Serialization/deserialization consumes CPU.
- Large payloads increase network and storage usage.
- Snapshot data may be stale by the time the consumer processes it.
- Schema changes require compatibility policies.
- Multiple copies can cause personal data to exist in many places.

Do not try to build distributed "shared references" by passing pointers, object IDs, or remote proxies and assuming they behave like references inside the same JVM. Remote references have completely different latency, network errors, timeouts, availability, and consistency from local objects. Treat them as network communication contracts.

## 11. Performance Considerations: Memory, CPU, and Latency

Copying has costs. A copy may require allocating objects, copying collections, converting types, or serializing payloads. If data is large and copied repeatedly on a hot path, garbage collection and memory pressure can rise.

Shared references avoid some allocations and let multiple consumers read the same object. Yet they also carry costs:

- Synchronization if mutable objects are shared across threads.
- Cache invalidation if objects are retained long term.
- Lock contention if multiple consumers mutate concurrently.
- Harder data partitioning and scale-out.
- Consumers holding references longer than the intended lifecycle.
- Changes in one place causing side effects elsewhere.

Criteria to measure:

| Metric | When copying | When sharing references |
|---|---|---|
| Allocation rate | May increase | May decrease |
| Heap retention | Many snapshots may retain data longer | Long-lived references may retain object graphs |
| CPU | Copying/mapping/serializing has cost | May reduce copying but increase synchronization |
| Latency | May increase for large payloads | May reduce local copy overhead |
| Contention | Usually lower if snapshots are immutable | May increase with shared mutable objects |
| Debugging | Easy to trace point-in-time snapshots | Hard to trace mutations from multiple aliases |

Do not optimize based on intuition. Measure allocations, heap profiles, throughput, latency, and contention under representative workloads. If copying is a bottleneck, consider immutable structures, structural sharing, copy-on-write, or passing smaller projections instead of sharing entire mutable objects.

## 12. Structural Sharing and Copy-on-Write

There are intermediate techniques between full deep copying and shared mutable references.

**Structural sharing** allows immutable versions of data to share unchanged parts. When creating a new version, only the nodes needing modification are recreated. Persistent collection structures commonly use this technique.

**Copy-on-write** keeps data shared while read-only; when one side needs to modify it, it makes a copy first and mutates the copy. This is useful for read-heavy, write-rare workloads, though you must check copy costs at write time and semantics under concurrent writers.

Conceptual example:

~~~java
List<String> original = List.of("A", "B", "C");
List<String> updated = new ArrayList<>(original);
updated.add("D");
~~~

A new list is created before modification, while the old list remains unchanged. This is a simple way to create a snapshot, not a persistent collection with structural sharing.

Copy-on-write does not automatically solve all concurrency issues. If multiple threads replace a reference concurrently, atomic updates or proper synchronization are still required. If the copy holds mutable elements, internal aliasing still exists.

Choose these techniques when profiling shows copying is a significant cost and the workload fits; do not add complexity before having a measured need.

## 13. Synchronizing When Sharing Mutable References Across Threads

A mutable object shared by multiple threads needs thread-safety rules. Otherwise, two operations can interleave and produce invalid state.

~~~java
final class SharedCounter {
    private int value;

    void increment() {
        value++;
    }

    int value() {
        return value;
    }
}
~~~

`value++` is not an atomic operation. Multiple threads can overwrite each other's updates. You can use `AtomicInteger`, locks, or a design that does not share mutation.

~~~java
final class SharedCounter {
    private final AtomicInteger value = new AtomicInteger();

    void increment() {
        value.incrementAndGet();
    }

    int value() {
        return value.get();
    }
}
~~~

However, atomic fields do not make an entire object graph thread-safe. If invariants span multiple fields that must change together, locks or state-level atomic operations are needed.

Another approach is passing immutable snapshots between threads:

~~~java
record PricingSnapshot(
        Money total,
        Instant calculatedAt,
        long version) {}
~~~

Receiving threads only read snapshots and do not contend over mutations. If an update is needed, they send a command to the owner instead of mutating the owner's object directly.

## 14. Caches and Shared References

Caches often share objects to avoid reloading or recomputing. This can be effective, but you must define:

- Does the cache hold mutable or immutable objects?
- Who is allowed to mutate an object after retrieving it from the cache?
- Does the cache return references directly or defensive copies?
- When data changes, how does cache invalidation or refresh occur?
- Can references be held after an entry expires?
- Are concurrent reads/writes across threads safe?

Example of a cache returning a mutable object:

~~~java
CustomerProfile profile = cache.get(customerId);
profile.setDisplayName("New Name");
~~~

If the cache returns the stored instance directly, the caller mutates cached data without going through an update API. Other consumers may observe unintended changes.

You can store immutable values instead:

~~~java
record CustomerProfileSnapshot(
        CustomerId id,
        DisplayName displayName,
        long version) {}
~~~

The cache can safely share the same immutable snapshot. On update, the owner creates a new snapshot and replaces the entry. Consumers holding an old snapshot still see old data, so versions or TTLs may be needed when freshness matters.

Do not return references to the cache's internal mutable map/list. Expose explicit lookup, update, invalidate, and version APIs.

## 15. Persistence Contexts and Identity Maps

ORMs such as JPA commonly use a persistence context to manage entity identity within a transaction. When the same entity is queried multiple times by the same key inside the same persistence context, the ORM typically returns the same managed instance.

This helps:

- Maintain identity within a unit of work.
- Track changes for flushing.
- Avoid loading multiple objects representing the same row in the same context.
- Ensure operations within the transaction see the same managed state per ORM rules.

However, managed entities should not be held arbitrarily after the transaction or handed to other modules for direct mutation. Once detached, lazy relations may fail to load; while still managed, unintended changes might be flushed.

At the application boundary, map entities to snapshot DTOs before returning them outward:

~~~java
OrderDetailsResponse response =
        orderMapper.toDetailsResponse(order);
~~~

Do not use ORM entities as API DTOs. The identity map is an internal persistence context mechanism, not a reason to share mutable entities throughout the application.

## 16. Evaluating by Use Case

The following table helps choose an appropriate approach:

| Scenario | Typically suitable choice | Reason |
|---|---|---|
| Passing info from domain to email adapter | Immutable snapshot DTO | Consumer only needs a stable subset of fields |
| Multiple entities in the same aggregate | Controlled shared reference | Same owner and invariants |
| Returning API results to callers | DTO/serialization copy | Decouples API contract from internal entities |
| Historical events | Snapshot event | Preserves data at occurrence time |
| Screens needing the latest state | Query/read port | Freshness is determined at read time |
| Shared configuration | Immutable configuration | Many consumers read safely |
| Caching mutable objects | Avoid returning direct references; use immutable values or controlled APIs | Protects ownership and consistency |
| Large data in internal algorithms | Can share references if lifecycle and thread safety are clear | Avoids unnecessary expensive copies |
| Background jobs | Immutable snapshots or commands | Avoids depending on mutable request-thread objects |
| ORM entities in a transaction | Shared managed reference inside persistence boundary | Identity map and dirty tracking |

These are initial guidelines, not rigid rules. Evaluate semantics, lifecycle, ownership, and real profiles before choosing.

## 17. Common Mistakes

- **Sharing mutable objects across modules:** consumers can mutate state outside their ownership.
- **Assuming passing a reference means passing a snapshot:** both sides can observe new mutations.
- **Using shallow copy when elements remain mutable:** the object graph still has aliasing.
- **Deep copying entire graphs unnecessarily:** increases CPU, allocations, and complexity.
- **Returning internal collections directly:** callers can mutate the owner's data structures.
- **Assuming `record` is automatically deeply immutable:** components such as `List` or mutable objects can still be mutated.
- **Copying data solely to avoid sharing immutable objects:** adds cost without increasing safety.
- **Retaining references after a transaction or request ends:** objects may become detached or retain resources too long.
- **Treating remote proxies like local shared references:** ignores latency, timeouts, and network failures.
- **Not specifying snapshot time:** consumers do not know what point in time the data reflects.
- **Returning mutable objects from caches:** unintended mutations leak to other consumers.
- **Adding locks to fix every shared-state problem:** can cause contention and deadlocks while ownership remains vague.
- **Optimizing copies before measuring:** increases complexity without improving real bottlenecks.

## 18. Process for Choosing Copy vs. Shared Reference

When two components need to share data, evaluate in order:

1. **Identify owner:** which module is responsible for the data and its invariants?
2. **Identify lifecycle:** does the object live for a request, transaction, process, or longer?
3. **Identify time semantics:** does the consumer need a snapshot or the latest state?
4. **Check mutation:** who can mutate the object or its inner elements?
5. **Check identity:** does the consumer need the same identity or just the same values?
6. **Choose contract:** immutable value/DTO, command/query, managed reference, or controlled access API.
7. **Determine copy depth:** is shallow enough, or are there mutable elements, cycles, or shared identities?
8. **Assess thread safety:** is it shared across threads or async tasks?
9. **Measure performance:** allocations, heap retention, latency, throughput, and contention.
10. **Test boundaries:** disallowed mutations, snapshot semantics, consistency, and serialization.
11. **Document policy:** ownership, versions, freshness, invalidation, and update procedures.

If you cannot yet answer who owns the object or what point-in-time snapshot the consumer needs, do not expose a shared mutable reference across the boundary.

## 19. Checklist

- [ ] Data owner and lifecycle are defined.
- [ ] Consumers know whether they receive a snapshot or mutable state.
- [ ] Shared mutable references stay strictly inside boundaries with clear ownership.
- [ ] APIs do not directly return internal mutable collections or arrays.
- [ ] Constructors protect input data with copies when needed.
- [ ] Shallow copy and deep copy are distinguished by object graph structure.
- [ ] Immutable objects can be shared without redundant copying.
- [ ] Records do not contain unprotected mutable components.
- [ ] Snapshot events/reports/audits reflect the exact time to be preserved.
- [ ] Consumers needing the latest state use explicit query contracts.
- [ ] References shared across threads have a thread-safety strategy.
- [ ] Caches have ownership, freshness, and invalidation policies.
- [ ] ORM managed entities are not retained or shared arbitrarily outside transactions.
- [ ] Copying/serialization does not leak sensitive data.
- [ ] Copy and sharing costs are evaluated with real profiling.
- [ ] Tests verify aliasing, mutation, snapshots, and consistency.

Evaluating data copying vs. sharing references is a decision about ownership and semantics before it is a performance decision. Copying creates independent snapshots and clarifies consumer boundaries; sharing references preserves identity and can avoid allocations when components share ownership within a controlled scope. Immutable objects generally allow safe sharing, while mutable references require rules on modification rights, lifecycles, and synchronization. When choosing based on data timing, ownership, and measured costs, the system maintains loose coupling without introducing unnecessary copies or complex sharing mechanisms.
