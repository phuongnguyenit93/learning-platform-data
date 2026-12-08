# Contract Scope, Responsibilities, and Behavioral Guarantees

When learning **Dependency Injection (DI)**, we often start by passing an interface into a constructor. However, an interface only decouples calling code from implementation code when **the consumer and provider share the same understanding of the promise**: what the method does, what input it accepts, what result it returns, what side effects it causes, and what happens when it fails.

For example, both an in-memory order store and a JDBC-backed store can implement `OrderStore`. Yet if one implementation rejects duplicate order IDs while the other silently overwrites them, the program still compiles, but business behavior changes when swapping the dependency. A **dependency contract** must therefore describe both the *API structure* and the *behavior callers can rely on*.

Within the **Dependency Contracts** chapter of the Dependency Injection module, this lesson explains how to define the scope of responsibility, divide obligations among parties, and write behavioral guarantees clear enough to swap adapters, test with pure Java, and later wire via a DI container.

After this lesson, you will be able to:

- Determine what belongs inside a dependency contract and what lies outside it.
- Distinguish the responsibilities of the consumer, abstraction, provider, and composition root.
- Specify input conditions, postconditions, errors, side effects, state, and operational limits.
- Recognize "matching Java signature but broken behavior" and write contract tests applicable across multiple implementations.
- Separate the **functional scope of a contract** from the **object scope/lifecycle** in DI.

## 1. An Interface Is the Starting Point, Not the Whole Contract

Consider an order registration feature. The business logic needs to create a new order and look up an order by ID:

~~~java
interface OrderStore {
    void add(Order order);
    java.util.Optional<Order> findById(String orderId);
}
~~~

The signature above tells the compiler:

- The `add` method takes an `Order` and returns no value.
- The `findById` method takes a `String` and returns `Optional<Order>`.
- Any class wanting to act as an `OrderStore` must provide compatible methods.

However, the signature **does not answer** the questions the use case actually needs to know:

1. Is `add` strictly **insert-only**, or is it allowed to overwrite an existing order?
2. Are `null`, blank order IDs, or negative amounts valid?
3. After `add` returns successfully, will calling `findById` immediately on the same `OrderStore` instance find that order?
4. Does not finding an order mean `Optional.empty()`, and how are connection errors reported?
5. Can the call send emails, process payments, or write business logs, or is it solely responsible for storing the order?
6. Does the contract promise thread safety under concurrent calls, durability across application restarts, or atomicity across multiple systems?

If those questions go unanswered, each adapter may adopt a different interpretation. **A reliable contract must be clear enough that the use case author knows what they may depend on, and the adapter author knows what they must guarantee.**

### Three Layers to Read in a Contract

| Layer | Description | Example with `OrderStore` |
| --- | --- | --- |
| **Structure** | Types, methods, visibility, parameters, return types | `add(Order)`, `findById(String): Optional<Order>` |
| **Semantics** | Preconditions, postconditions, errors, consistency, side effects | Do not overwrite duplicate order IDs; after successful add, the order can be read back |
| **Operational** | Concurrency, lifecycle, durability, timeouts, retries, resources | The in-memory adapter only retains data while the instance lives; not thread-safe |

The structural layer is normally checked by the Java compiler. The remaining two layers require **documentation, design conventions, and appropriate tests**. Neither annotations nor a DI container automatically supply missing guarantees.

## 2. Contract Scope: Promise the Exact Capability the Business Needs

An abstraction should represent a **capability meaningful to the consumer**, avoiding being overly broad or leaking infrastructure details.

For example, the order registration use case needs to save a new order and look up an order by ID. The contract can be limited to those exact two operations. Adding JDBC connection methods, arbitrary SQL execution, email sending, or invoice creation into `OrderStore` forces the calling class to depend on things it does not need.

| Item | In scope for `OrderStore` in this example? | Reason |
| --- | --- | --- |
| Add a new order with a unique ID | **Yes** | This is the capability the use case needs |
| Find an order by ID and distinguish not found | **Yes** | Lookup result required by the use case |
| Do not silently overwrite a duplicate order | **Yes** | Data preservation rule that implementations must agree on |
| Calculate total price, discounts, or taxes | **No** | Belongs to other business rules; `Order` receives the computed total |
| Send confirmation email after saving | **No** | Belongs to another collaborator or orchestration step |
| Expose `Connection`, SQL statements, or table names | **No** | Storage adapter details, not a business contract |
| Guarantee atomic transaction across order storage and email sending | **No** | Requires a dedicated transaction/coordination mechanism; `OrderStore` alone cannot enforce this |
| Guarantee data survives process shutdown | **Not promised** | In-memory and persistent adapters have different capabilities |

**"Contract scope" here means the boundary of functional and behavioral promises.** Do not confuse it with **DI scope**, which governs the number and lifetime of dependency instances (application-wide, request-scoped, per-operation). An interface can be used across different scopes while still preserving the behaviors it committed to.

### When Is a Narrow Contract Useful?

A small contract helps ensure:

- Callers do not need to understand technical provider APIs.
- New adapters only need to implement capabilities that are actually used.
- Fakes in unit tests can easily simulate core behavior.
- Changes in libraries or databases are less likely to leak into the business layer.

However, splitting every single method into its own interface is not automatically better. Group operations that form **one meaningful responsibility with shared guarantees**, rather than splitting mechanically.

## 3. Who Is Responsible for What?

Clear separation of responsibilities prevents situations where "the service assumes the adapter validated it" while "the adapter assumes the service validated it."

~~~mermaid
flowchart TB
    Root["Composition root: create & wire"] -->|"constructor injection"| Service["OrderRegistrationService: use case"]
    Service -->|"uses contract"| Port["OrderStore: capabilities & promises"]
    Adapter["InMemoryOrderStore / JdbcOrderStore: implementation"] -->|"implements"| Port
    Root -->|"selects & creates"| Adapter
~~~

The `implements` arrow represents the source-code relationship between the adapter and the contract. At runtime, the service invokes methods on the adapter object passed into it.

| Component | Primary responsibility | What it should not do on its own |
| --- | --- | --- |
| **Consumer / use case** | Validate business input rules; orchestrate work; handle results and errors per contract | Choose JDBC/HTTP/SMTP, construct network clients, or implicitly guess adapter behavior |
| **Contract (port/interface + spec)** | Express capabilities, preconditions, postconditions, error types, and minimum guarantees | Contain details specific to a database or service vendor |
| **Provider (adapter/implementation)** | Implement methods and uphold promises, including on error paths | Silently change semantics for technical convenience: overwrite, swallow errors, return `null` instead of `Optional` |
| **Composition root / DI container** | Select adapters, create/configure, pass dependencies, establish scope, and manage resource lifecycles | Embed business rules into the wiring process |

This division aligns with the **Dependency Inversion Principle (DIP)**: business logic depends on stable contracts; adapters depend on contracts to fulfill them. **Dependency Injection (DI)** supplies adapter instances via constructors or other injection mechanisms. **Inversion of Control (IoC)** is reflected in the consumer not deciding how dependencies are created and wired.

**Worth noting:** An adapter cannot truly be substituted merely by implementing the same interface. The replacement adapter must also uphold the **behavioral guarantees** the use case relies on.

## 4. How to Write a Testable Behavioral Specification

Let's choose an illustrative specification for `OrderStore`:

| Topic | Commitment in this lesson |
| --- | --- |
| **`add` input** | Requires a non-null `Order`; a valid `Order` has a non-blank ID and positive amount |
| **`findById` input** | Non-null order ID, not empty or whitespace-only |
| **Insert new** | If the ID does not exist, store the order under that ID; if it already exists, throw `DuplicateOrderException` and leave the existing order intact |
| **Read-after-write** | Within the same `OrderStore` instance, with no intervening mutating operations, a successful `add` followed immediately by `findById` returns the newly stored order |
| **Not found** | `findById` returns `Optional.empty()`, never `null` |
| **Invalid input** | `add(null)` throws `NullPointerException`; `findById` with an invalid ID throws `IllegalArgumentException` |
| **Infrastructure failure** | Do not turn storage errors into "not found"; real adapters must report failures clearly per API policy |
| **Side effects** | Only updates order data within store scope; does not send emails, charge payments, or invoke other business workflows |
| **Not promised** | Durability after process shutdown, thread safety, distributed transactions, maximum latency, or automatic retries |

The specification above intentionally **avoids overpromising**. An in-memory adapter can satisfy uniqueness, lookup, and read-after-write within the same instance; it cannot guarantee data survives an application restart. If the application requires durability, you need **clearer implementation/operational requirements** and must exclude adapters that do not meet them, rather than silently assuming every `OrderStore` is durable.

### Preconditions, Postconditions, and Errors

An operation can be read in terms of:

- **Preconditions:** What input must the caller provide for the method to execute properly?
- **Postconditions on success:** What state/result is guaranteed after the method returns?
- **Postconditions on failure:** Can data be partially modified? Which error type expresses the cause?
- **Side effects:** Beyond the return value, what observable changes are permitted?

For `add`, this example promises not to overwrite **when a duplicate order is detected**. You should not extrapolate from this an atomic transaction guarantee across all kinds of infrastructure failures. To rely on atomicity across network failures, power loss, or distributed transactions, that guarantee must be specified and tested explicitly.

## 5. Complete Pure Java Example: Interface, Adapter, and Use Case

This is a standalone **Java 17+** program. It implements the basic commitments above, clarifying where business rules are validated and where data is protected. The in-memory store helps you learn DI before extending to a DI container or a real database.

Save all the following code to `Main.java`:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

// Business value valid immediately upon creation.
record Order(String id, long amountInCents) {
    Order {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        if (amountInCents <= 0) {
            throw new IllegalArgumentException("Amount must be greater than 0");
        }
    }
}

// Meaningful business error: duplicate order ID.
final class DuplicateOrderException extends RuntimeException {
    DuplicateOrderException(String orderId) {
        super("Order ID already exists: " + orderId);
    }
}

// Port: decouples operation semantics from specific storage mechanism.
interface OrderStore {
    // add: inserts new order, does not overwrite existing IDs.
    // Fails on duplicate ID: DuplicateOrderException.
    // Null input: NullPointerException.
    void add(Order order);

    // Not found: Optional.empty().
    // Null/blank ID: IllegalArgumentException.
    Optional<Order> findById(String orderId);
}

// In-memory adapter: suitable for single-threaded examples, not durable across shutdown.
final class InMemoryOrderStore implements OrderStore {
    private final Map<String, Order> orders = new HashMap<>();

    @Override
    public void add(Order order) {
        Objects.requireNonNull(order, "order");

        Order previous = orders.putIfAbsent(order.id(), order);
        if (previous != null) {
            throw new DuplicateOrderException(order.id());
        }
    }

    @Override
    public Optional<Order> findById(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        return Optional.ofNullable(orders.get(orderId));
    }
}

// Consumer: constructs business value and coordinates via the port.
final class OrderRegistrationService {
    private final OrderStore store;

    OrderRegistrationService(OrderStore store) {
        this.store = Objects.requireNonNull(store, "store");
    }

    Order register(String orderId, long amountInCents) {
        Order order = new Order(orderId, amountInCents);
        store.add(order);
        return order;
    }
}

// Composition root: chooses adapters, creates and wires the object graph.
public class Main {
    public static void main(String[] args) {
        InMemoryOrderStore store = new InMemoryOrderStore();
        OrderRegistrationService service =
                new OrderRegistrationService(store);

        service.register("ORD-01", 99_000);
        System.out.println(store.findById("ORD-01").orElseThrow());

        try {
            service.register("ORD-01", 120_000);
        } catch (DuplicateOrderException expected) {
            System.out.println("Duplicate ID rejected: ORD-01");
        }
    }
}
~~~

Compile and run:

~~~bash
javac Main.java
java Main
~~~

Expected output:

~~~text
Order[id=ORD-01, amountInCents=99000]
Duplicate ID rejected: ORD-01
~~~

### What Is Being Guaranteed?

1. **`Order` enforces business value invariants.** A new `Order` cannot be constructed with a blank ID or non-positive amount through its standard constructor.
2. **`OrderStore` defines the capability and meaning of operations.** The use case knows `add` inserts a new order and duplicate ID errors have a dedicated meaning.
3. **`InMemoryOrderStore` executes storage and protects data.** `putIfAbsent` produces the right behavior in a single-threaded example: the old order is not overwritten on duplicate IDs.
4. **`OrderRegistrationService` knows nothing about `HashMap` or JDBC.** It receives `OrderStore` via its constructor; switching to another adapter requires no change to registration logic as long as the adapter honors the contract.
5. **`Main` is responsible for wiring.** This is the composition root. Later, a container can automate selecting and passing dependencies, but it does not replace contract design.

**Practical limitation:** `HashMap` in this adapter does not guarantee thread safety. Handling concurrent requests requires an appropriate implementation and concurrency specification; `HashMap.putIfAbsent` does not become safe across threads merely because of its method name.

## 6. Contract Testing: One Test Suite for Multiple Adapters

Use case unit tests can use a fake `OrderStore` to verify orchestration. However, another question remains: **do all adapters supplied to the use case actually obey the same contract?** That is the goal of a *contract test*.

The test suite below runs against an `OrderStore` provided by a factory. We run it with `InMemoryOrderStore`, and can later run **the exact same checks** against a JDBC/HTTP adapter once an implementation and test environment are available.

Save this as `OrderStoreContractTest.java` alongside `Main.java`:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

public class OrderStoreContractTest {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void verifyContract(
            String adapterName,
            Supplier<OrderStore> createFreshStore) {

        OrderStore store = createFreshStore.get();
        Order first = new Order("CONTRACT-001", 50_000);

        // A fresh store does not contain this order yet.
        check(store.findById(first.id()).isEmpty(),
                "Must return Optional.empty when not found");

        store.add(first);

        // Read-after-write within the same instance.
        check(Objects.equals(
                    store.findById(first.id()).orElseThrow(), first),
                "Successfully added order must be readable");

        // Duplicate ID must be rejected without overwriting existing data.
        boolean duplicateRejected = false;
        try {
            store.add(new Order(first.id(), 70_000));
        } catch (DuplicateOrderException expected) {
            duplicateRejected = true;
        }
        check(duplicateRejected, "Duplicate order ID must be rejected");
        check(store.findById(first.id()).orElseThrow().equals(first),
                "Existing order must not be overwritten");

        // Error types for invalid inputs are part of the contract.
        boolean invalidIdRejected = false;
        try {
            store.findById(" ");
        } catch (IllegalArgumentException expected) {
            invalidIdRejected = true;
        }
        check(invalidIdRejected, "Blank order ID must be rejected");

        boolean nullRejected = false;
        try {
            store.add(null);
        } catch (NullPointerException expected) {
            nullRejected = true;
        }
        check(nullRejected, "add(null) must be rejected");

        System.out.println("PASS: " + adapterName);
    }

    public static void main(String[] args) {
        verifyContract("InMemoryOrderStore", InMemoryOrderStore::new);

        // Real adapters can join the same test suite:
        // verifyContract("JdbcOrderStore", () -> createTestJdbcStore());
    }
}
~~~

Run:

~~~bash
javac Main.java OrderStoreContractTest.java
java OrderStoreContractTest
~~~

Expected output: `PASS: InMemoryOrderStore`.

**The key idea of a contract test** is verifying observations the consumer is entitled to expect, rather than checking whether the adapter used a `HashMap`, SQL, or HTTP. When running against another adapter, the test factory must supply a clean data environment or distinct order IDs to avoid cross-run interference.

This suite is a **minimal illustrative sample**; it does not test durability, concurrency, or network failures because the shared specification does not promise those properties. If the application requires such guarantees, corresponding specifications and tests must be added instead of claiming quality beyond what has been verified.

## 7. "Matching the Interface" Yet Still Violating the Contract

A class may compile because it correctly declares `implements OrderStore`, while the following choices break semantics:

| Adapter behavior | Why it violates the contract | Consequence for the use case |
| --- | --- | --- |
| `add` silently overwrites on duplicate ID | Breaks the promise "insert new and reject duplicates" | Existing order data can be altered |
| `findById` returns `null` when not found | Breaks the promise to return a non-null `Optional` | Caller encounters unexpected `NullPointerException` |
| Catch connection error and return `Optional.empty()` | Conflates "does not exist" with "cannot query" | Use case may falsely conclude it needs to create a new record |
| `add` returns normally, yet calling `findById` right after does not find it | Fails the example's read-after-write promise | Orchestration code may behave inconsistently |
| `add` sends an email or charges a card on its own | Introduces out-of-scope side effects | Retrying order storage can trigger unwanted actions |
| Duplicate ID throws `NullPointerException` | Changes the error type the consumer relies on | Consumer cannot distinguish data errors from configuration bugs |

This illustrates **behavioral substitutability**, associated with the Liskov Substitution Principle (LSP). Replacing an object with another implementation of the same interface **must not break valid assumptions** that the consumer relies on. Thus, DIP for dependency direction and DI for passing dependencies are truly useful only when the contract has stable semantics.

### Should Contracts Be Documented in Comments/Javadoc?

Yes, especially at critical boundaries. For example:

~~~java
/**
 * Adds a new order.
 *
 * @param order valid, non-null order
 * @throws NullPointerException if order is null
 * @throws DuplicateOrderException if the order ID already exists;
 *         the existing order must remain unchanged
 */
void add(Order order);
~~~

Javadoc does not replace tests, and tests do not replace complete descriptions. They complement each other: the specification states the intent, and tests detect adapters drifting from that intent.

## 8. Hard Behavioral Guarantees: Errors, Concurrency, Idempotency, and Transactions

In real systems, these aspects often determine whether an abstraction is trustworthy.

### 8.1. Not Found Differs from Unreachable

`Optional.empty()` should mean **a valid query confirmed no order exists**. If the database times out or HTTP returns an error, the adapter must not turn that into "not found" unless the contract explicitly permits it. Depending on requirements, the contract can choose a stable exception (such as `StoreUnavailableException`) or a result type clearly distinguishing `FOUND`, `NOT_FOUND`, and `UNAVAILABLE`.

You do not need to prescribe every internal JDBC exception, but you must define **the outcome categories the consumer can rely on to make decisions**.

### 8.2. Idempotency Must Be Stated Explicitly

Idempotency means repeating an operation with the same intent produces no unintended extra effects. In the example contract, calling `add` a second time with the same order ID **is not treated as a success**, but throws `DuplicateOrderException`. Thus `add` **is not an API guaranteeing "retries always succeed"**, even though rejecting duplicates protects data.

If a problem requires safe retries after network timeouts, you can design an operation with an **idempotency key** and explicit rules for repeated calls. Do not assume an insert or payment operation is idempotent by default.

### 8.3. Concurrency Is Part of the Guarantee Scope

Uniqueness by order ID is a strong business commitment when multiple requests arrive simultaneously. The in-memory example only demonstrates sequential cases. If the contract is used concurrently, real implementations must enforce the corresponding behavior: for example, using proper synchronization or a database unique constraint combined with conflict handling.

A plain `HashMap` is **not** sufficient for concurrent access. Simply switching to `ConcurrentHashMap` also does not automatically solve multi-step transactions. Determine whether the object may be called from multiple threads, which parts are guaranteed atomic, and whether those limits suit the consumer.

### 8.4. Transaction Scope Does Not Automatically Span Multiple Dependencies

Suppose `OrderRegistrationService` calls `OrderStore.add` and then `ConfirmationSender.send`. Each individual contract can work properly, yet sending the notification can still fail after saving the order. Preventing lost notifications or limiting duplicate sends requires workflow-level design such as an outbox pattern, conditional retries, or appropriate coordination mechanisms.

**DI does not provide transactions**; it only passes collaborators. Consistency and compensation policies belong to use case design and accompanying infrastructure mechanisms.

## 9. Scope, Lifecycle, and Dependency Ownership

A contract can describe object sharing capability and resource requirements, but the **composition root** or DI container decides how instances are created, provided, and released.

| Aspect | Question to answer |
| --- | --- |
| **Scope** | Is one `OrderStore` instance shared across the application, per request, or per operation? |
| **State** | Is state inside the adapter shared across use cases? Is isolation needed? |
| **Concurrency** | Can a shared instance be called concurrently by multiple threads? |
| **Lifecycle** | Who creates and who closes connections, clients, or thread pools owned by the adapter? |
| **Data after restart** | Does the contract require persistence, or can the application use a temporary in-memory adapter? |

For example, `InMemoryOrderStore` holds state inside an object. Two different instances have two independent `Map`s; the read-after-write test only promises results on **the same instance**. If an application has multiple nodes that all need to see the same data, that is a stronger requirement demanding an appropriate adapter and infrastructure.

When a dependency owns `AutoCloseable` resources, whichever component owns its lifecycle must ensure it is closed at the appropriate time. A consumer injected with a shared dependency should not close it after each call. Constructor injection makes usage boundaries clearer, yet **constructor injection does not automatically decide scope or resource ownership**.

## 10. Right-Sized Contracts and Controlled Evolution

A contract that is too loose allows adapters to misbehave easily; a contract that is too strict may be impossible to implement on allowed systems. For example:

- Promising sub-1 ms latency for every adapter is unrealistic when network-backed adapters are allowed.
- Omitting error types, retry behavior, and read-after-write characteristics forces callers to guess.
- Putting JDBC objects or ORM entities into contract signatures couples the core to low-level technology.
- Adding a method to an interface already implemented by many adapters can force every implementation to change.
- Changing `add` from "reject duplicates" to "overwrite if duplicate" is a behavioral change that breaks expectations, even though the Java signature is unchanged.

When evolving an API, keep asking: **What behaviors are current consumers entitled to rely on?** Changing those behaviors must be treated as a contract change requiring updates to documentation, tests, and a migration plan for adapters/callers; the fact that Java still compiles does not prove compatibility.

## 11. Dependency Contract Design Checklist

Before passing an interface into a constructor, check in order:

1. **Need:** What capability does the use case need, at what business concept level?
2. **Boundary:** Which methods belong in the contract; what is intentionally left outside?
3. **Inputs:** Valid values, `null`, empty values, value ranges, and validation rules?
4. **Outputs:** Result on success, on not found, on empty data?
5. **Errors:** Which business and infrastructure error categories may callers distinguish?
6. **Side effects:** Which state may change; is sending notifications or causing external effects allowed?
7. **Timing and concurrency:** Are read-after-write, timeouts, idempotency, ordering, or thread safety required?
8. **Scope and lifecycle:** Which requirements belong to the contract, and which instantiation decisions belong to the composition root?
9. **Testing:** Do shared contract tests catch adapters drifting from their promises?
10. **Evolvability:** Will swapping adapters or changing the API break guarantees the consumer relies on?

### Self-Check

**Scenario A:** Both `InMemoryOrderStore` and `JdbcOrderStore` implement `findById`. The JDBC adapter catches connection errors and returns `Optional.empty()`. Is this okay?

**No.** The contract uses `Optional.empty()` to mean "no order exists," not "unable to check." The adapter turned an error semantic into an incorrect business result.

**Scenario B:** One adapter uses `Map.put(order.id(), order)`; another uses `putIfAbsent` and rejects duplicates. Both declare `implements OrderStore`. Are they substitutable?

**Not under the current contract.** The first adapter overwrites existing orders, violating the insert-only and duplicate-preservation guarantees.

**Scenario C:** `OrderRegistrationService`'s constructor accepts `OrderStore`. Does that already guarantee data is not lost when the application stops?

**Not yet.** Constructor injection only passes the dependency into the service. Durability depends on the required specification and the specific adapter/operational setup selected at the composition root.

**Scenario D:** Unit tests with a fake `OrderStore` pass. Can we skip testing the real adapter?

**No.** Unit tests verify consumer logic under the conditions supplied by the fake; contract tests and integration tests verify that the real adapter upholds the relevant promises.

**Remember:** **A dependency contract defines what the consumer is allowed to trust; the adapter is responsible for turning those promises into real behavior; the composition root is responsible for supplying the right adapter with the appropriate scope and lifecycle.** DIP directs source code toward contracts, while DI supplies dependencies without forcing business logic to know how to construct them. Interface signatures are the foundation, but responsibility scope and behavioral guarantees determine whether a dependency is genuinely substitutable and testable.
