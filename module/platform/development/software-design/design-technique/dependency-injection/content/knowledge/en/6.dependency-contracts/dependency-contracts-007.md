# Substitutability Across Implementations and Limits of Type Checking

> **Chapter:** Dependency Contracts  
> **Context:** Dependency Injection (DI) and Inversion of Control (IoC) in Java: separating dependency usage from object creation and wiring, testable in pure Java before adopting a DI container.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **type compatibility** from **behavioral substitutability** across implementations of the same interface.
2. Explain the Liskov Substitution Principle (LSP) through preconditions, postconditions, and invariants.
3. Identify what the Java compiler can verify versus commitments that must be documented and tested at the business level.
4. Design a **dependency contract** clear enough to swap adapters without editing the consuming service.
5. Write and run **contract tests** across multiple implementations in pure Java, and identify the limits of that test suite.
6. Assess the impact of scope, lifecycle, side effects, and concurrency when swapping implementations at the composition root.

## 2. Same Type Does Not Guarantee Interchangeability

Suppose a service only knows the `CapacityLimiter` interface to reserve capacity by unit count:

```java
interface CapacityLimiter {
    boolean tryReserve(int units);
    int remaining();
}
```

Any class implementing matching method signatures can be passed into a constructor taking a `CapacityLimiter` parameter:

```java
final class BookingService {
    private final CapacityLimiter limiter;

    BookingService(CapacityLimiter limiter) {
        this.limiter = java.util.Objects.requireNonNull(limiter);
    }
}
```

This is **compile-time type compatibility**. However, looking solely at the signature `boolean tryReserve(int units)`, you cannot tell:

- whether `true` means **the exact requested number of units** was reserved;
- whether `false` leaves the remaining capacity unchanged;
- how `0` or negative arguments are handled;
- whether `remaining()` merely reads state or accidentally mutates it;
- whether two concurrent calls can overbook beyond total capacity;
- whether the method has side effects such as logging, network calls, or starting transactions.

The Java compiler can confirm calls are **type-safe**. It does not automatically infer the **business rules** behind a signature. Therefore, using Dependency Injection to swap implementations safely requires an explicit **behavioral contract**.

## 3. What Must a Dependency Contract Describe?

A contract is not just a list of methods. It also encompasses assumptions and commitments that **every implementation** must honor.

| Contract component | Design question | Example with `CapacityLimiter` |
| --- | --- | --- |
| **Preconditions** | What valid input must the caller supply? | `units > 0`. |
| **Postconditions** | After the call, what must the result and state be? | Returning `true` reserves exactly `units`; returning `false` leaves remaining capacity unchanged. |
| **Invariants** | What always holds true of observable state? | Remaining capacity is non-negative. |
| **Errors and exceptions** | How are invalid inputs and operational errors reported? | `units <= 0` throws `IllegalArgumentException`, without mutating state. |
| **Side effects** | What is permitted to change outside or inside state? | Reserving may mutate state; `remaining()` is read-only. |
| **Ordering and consistency** | How must consecutive operations relate? | After a successful reservation, calling `remaining()` reflects the deducted count in sequential execution. |
| **Scope and concurrency** | Can the object be shared across threads or requests? | In this introductory contract, only **sequential** behavior is promised; thread safety is not promised. |

A contract is valuable only if the **consumer relies strictly on published commitments**. If an implementation happens to support an extra property that the interface never promised, the service should not silently require every other implementation to have that property.

### 3.1. Liskov Substitution Principle (LSP)

Practically speaking, **LSP** requires that an object of a subtype/implementation can be used wherever a program expects a supertype/interface **without breaking behaviors promised by the contract**.

When implementing a contract, watch out for these rules:

- **Do not strengthen preconditions:** if the contract accepts any positive integer, an implementation must not secretly require `units >= 5` without the caller knowing.
- **Do not weaken postconditions:** if `false` means **no units were reserved**, an implementation must not reserve a partial amount and return `false`.
- **Preserve invariants:** never allow `remaining()` to return a negative number or report an impossible state after valid calls.
- **Honor error and side-effect commitments:** never silently return `null` when the contract promises a value, or trigger behavior violating consumer assumptions.

LSP is often discussed alongside class inheritance, yet the mindset of **behavioral substitutability** applies directly to multiple implementations of an interface supplied via DI.

### 3.2. A Clearer Contract Note Beyond Signatures

This style of specification can sit right next to the Java interface:

```java
/**
 * Reserves capacity with sequential usage semantics.
 *
 * - units must be positive. Otherwise, throws IllegalArgumentException
 *   without modifying state.
 * - tryReserve(units) returns true if exactly units were reserved;
 *   remaining() then decreases by units.
 * - Returns false when capacity is insufficient; state stays unchanged.
 * - remaining() is a query with no state mutation
 *   and always returns a value >= 0.
 * - This interface does not yet promise safety under concurrent calls.
 */
interface CapacityLimiter {
    boolean tryReserve(int units);
    int remaining();
}
```

This contract gives both adapter authors and test authors a shared reference. If requirements evolve over time, update both the contract and the tests together.

## 4. Pure Java Example: Two Substitutable Implementations

The example below has one implementation storing **remaining capacity** and another storing **reserved capacity**. Their internal state representations differ, yet both obey the same sequential contract.

Create `Main.java`:

```java
import java.util.Objects;

/**
 * Sequential usage contract:
 * units > 0; success deducts exact units; failure leaves state
 * unchanged; remaining() is non-negative and side-effect free.
 */
interface CapacityLimiter {
    boolean tryReserve(int units);
    int remaining();
}

// Approach 1: directly stores remaining capacity.
final class DirectCapacityLimiter implements CapacityLimiter {
    private int available;

    DirectCapacityLimiter(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("initialCapacity < 0");
        }
        this.available = initialCapacity;
    }

    @Override
    public boolean tryReserve(int units) {
        if (units <= 0) {
            throw new IllegalArgumentException("units must be positive");
        }
        if (units > available) {
            return false;
        }
        available -= units;
        return true;
    }

    @Override
    public int remaining() {
        return available;
    }
}

// Approach 2: stores total capacity and reserved count.
final class AccountingCapacityLimiter implements CapacityLimiter {
    private final int capacity;
    private int reserved;

    AccountingCapacityLimiter(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("initialCapacity < 0");
        }
        this.capacity = initialCapacity;
    }

    @Override
    public boolean tryReserve(int units) {
        if (units <= 0) {
            throw new IllegalArgumentException("units must be positive");
        }
        if (units > capacity - reserved) {
            return false;
        }
        reserved += units;
        return true;
    }

    @Override
    public int remaining() {
        return capacity - reserved;
    }
}

// Consumer depends on the contract, does not instantiate adapters internally.
final class BookingService {
    private final CapacityLimiter limiter;

    BookingService(CapacityLimiter limiter) {
        this.limiter = Objects.requireNonNull(limiter, "limiter");
    }

    String book(int units) {
        return limiter.tryReserve(units) ? "CONFIRMED" : "REJECTED";
    }

    int remaining() {
        return limiter.remaining();
    }
}

public class Main {
    public static void main(String[] args) {
        // Composition root: swap this constructor to switch adapters.
        CapacityLimiter limiter = new DirectCapacityLimiter(5);
        // CapacityLimiter limiter = new AccountingCapacityLimiter(5);

        BookingService bookingService = new BookingService(limiter);
        System.out.println(bookingService.book(3));
        System.out.println(bookingService.book(4));
        System.out.println(bookingService.remaining());
    }
}
```

Compile and run with the JDK:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Output for **both** implementations:

```text
CONFIRMED
REJECTED
2
```

`BookingService` contains neither `new DirectCapacityLimiter(...)` nor `new AccountingCapacityLimiter(...)`. It simply receives `CapacityLimiter` via **constructor injection**. Implementation selection lives in the **composition root** (`Main.main`). That is how DI and IoC separate usage from object creation and wiring. No DI container is needed to gain this benefit.

```mermaid
flowchart TB
    Root["Main.main (composition root)"]
    Contract["CapacityLimiter (behavioral contract)"]
    Service["BookingService (consumer)"]
    Impl1["DirectCapacityLimiter"]
    Impl2["AccountingCapacityLimiter"]
    Root -->|"chooses and creates one implementation"| Impl1
    Root -.->|"can swap instead"| Impl2
    Root -->|"constructor injection"| Service
    Service -->|"calls through interface"| Contract
    Impl1 -.->|"implements"| Contract
    Impl2 -.->|"implements"| Contract
```

Key point: the compiler ensures both classes have the methods required by `CapacityLimiter`, yet **the implementation code and contract tests** provide the actual basis for trusting that results, state, and exceptions obey the rules.

## 5. An Implementation That Compiles Yet Cannot Be Substituted

Consider the following adapter. It has matching method signatures and is therefore **type-compatible**:

```java
// COUNTEREXAMPLE: do not add to Main.java in section 4.
final class DrainingCapacityLimiter implements CapacityLimiter {
    private int available;

    DrainingCapacityLimiter(int initialCapacity) {
        if (initialCapacity < 0) {
            throw new IllegalArgumentException("initialCapacity < 0");
        }
        this.available = initialCapacity;
    }

    @Override
    public boolean tryReserve(int units) {
        if (units <= 0) {
            throw new IllegalArgumentException("units must be positive");
        }
        if (units > available) {
            available = 0; // Contract violation: destroys capacity despite returning false.
            return false;
        }
        available -= units;
        return true;
    }

    @Override
    public int remaining() {
        return available;
    }
}
```

With an initial capacity of 5:

1. `tryReserve(3)` returns `true`; `remaining() == 2`.
2. `tryReserve(4)` returns `false`, yet the buggy implementation sets `available = 0`.
3. The caller expects **2 units** to remain because a failed reservation must not mutate state; in reality, 2 units were lost.

There is no compilation error: `boolean` and `int` types are still correct. The flaw lies in the **postcondition** and **state consistency**. If you wire this class into `BookingService`, the program runs, yet business behavior silently diverges.

Another bug is **strengthening preconditions**: the interface accepts `units = 1`, yet a new implementation rejects any request below 5. It also compiles cleanly, yet fails to uphold the published contract.

## 6. Contract Tests: Running the Same Rules Against Multiple Implementations

Each adapter should not invent its own definition of "correct." We can write **one contract test suite** and run it across multiple factories. In pure Java, `java.util.function.IntFunction` suffices to instantiate implementations with an initial capacity.

Keep `Main.java` from section 4 and create `CapacityContractTest.java` in the same directory:

```java
import java.util.function.IntFunction;

public class CapacityContractTest {
    public static void main(String[] args) {
        verifyContract("Direct", DirectCapacityLimiter::new);
        verifyContract("Accounting", AccountingCapacityLimiter::new);

        // Uncomment and add DrainingCapacityLimiter to Main.java
        // to see the contract test catch the violation:
        // verifyContract("Draining", DrainingCapacityLimiter::new);

        System.out.println("ALL CONTRACT TESTS PASSED");
    }

    private static void verifyContract(
            String name,
            IntFunction<CapacityLimiter> factory) {

        CapacityLimiter limiter = factory.apply(5);
        check(limiter.remaining() == 5, name + ": initial state");
        check(limiter.remaining() == 5, name + ": query must be pure");

        check(limiter.tryReserve(3), name + ": should accept 3");
        check(limiter.remaining() == 2, name + ": should have 2 left");

        check(!limiter.tryReserve(4), name + ": should reject 4");
        check(limiter.remaining() == 2,
                name + ": rejection must not change state");

        check(limiter.tryReserve(2), name + ": should accept exact fit");
        check(limiter.remaining() == 0, name + ": should be empty");
        check(!limiter.tryReserve(1), name + ": should reject when empty");
        check(limiter.remaining() == 0,
                name + ": empty rejection must not change state");

        boolean rejectedInvalidInput = false;
        try {
            limiter.tryReserve(0);
        } catch (IllegalArgumentException expected) {
            rejectedInvalidInput = true;
        }
        check(rejectedInvalidInput, name + ": invalid input must throw");
        check(limiter.remaining() == 0,
                name + ": invalid input must not change state");

        CapacityLimiter empty = factory.apply(0);
        check(empty.remaining() == 0, name + ": zero capacity");
        check(!empty.tryReserve(1), name + ": zero capacity rejects");

        System.out.println("PASS " + name);
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java CapacityContractTest.java
java CapacityContractTest
```

Expected output:

```text
PASS Direct
PASS Accounting
ALL CONTRACT TESTS PASSED
```

If you add `DrainingCapacityLimiter` into the test suite and uncomment `verifyContract("Draining", ...)`, the `rejection must not change state` check fails. That provides concrete proof that "implements the interface" and "obeys the contract" are two distinct levels of assurance.

### 6.1. What the Contract Test Just Verified

The test suite above checks **sequential** operation sequences and several edge cases: zero capacity, exact-fit reservation, exceeding capacity, invalid inputs, and side-effect-free queries.

A contract test **is not a mathematical proof** that an implementation works for every input and execution schedule. It has not tested:

- thousands of random operation sequences, extreme integer values, or bugs appearing only over long runs;
- multiple threads reserving concurrently;
- network failures, timeouts, retries, transaction rollbacks, or data durability when an adapter uses a real database;
- non-functional requirements such as latency bounds or resource consumption.

When corresponding requirements exist, add **property-based tests**, **concurrency tests**, **integration tests**, or load tests. In some systems, code reviews, static analysis, and formal specifications also help increase confidence.

### 6.2. Fakes and Mocks Must Respect the Contract Too

When testing `BookingService`, we can inject a fake via constructor without a database or DI container. However, a fake **must not invent different rules** merely to make a test pass. For example, a fake returning `false` while still deducting capacity can cause consumer tests to miss design bugs. Running the same contract tests against fakes (where applicable) is one way to keep test doubles faithful to the interface.

Contract tests are especially helpful when a module has multiple adapters: in-memory for tests, JDBC for production, an external API adapter, or a cached version. They must satisfy shared commitments despite differences in storage and optimization details.

## 7. Specific Limits of Java Type Checking

Java checks part of the **program structure**:

| What the Java compiler checks | What the standard Java compiler does not verify |
| --- | --- |
| The class implements all abstract methods of the interface. | Whether methods actually execute the described business logic. |
| Parameters and return types are compatible per override rules. | Whether `false` leaves state untouched. |
| Compile-time generic constraints under Java's type system. | Whether returned data has the right meaning, order, units, or origin. |
| Overriding methods do not add broader checked exceptions than declared. | Which runtime exceptions can arise in any context. |
| `final` prevents reassigning an initialized field reference. | Whether the referenced object is internally immutable, thread-safe, or constant over time. |
| Access rules for types, methods, fields, and syntax. | Absence of resource leaks, race conditions, data loss, or transaction violations. |

Example with `Optional`:

```java
interface DisplayNameLookup {
    java.util.Optional<String> find(String accountId);
}

// Violates contract if contract requires never returning null:
final class BrokenNameLookup implements DisplayNameLookup {
    @Override
    public java.util.Optional<String> find(String accountId) {
        return null; // Still compiles in standard Java.
    }
}
```

A consumer calling `find(id).orElse("Unknown")` can hit a `NullPointerException`. The `Optional<String>` return type by itself does not make the compiler reject `return null`. Nullness analysis tools can help when configured, but they do not replace defining and testing behavior.

A `final DeliveryChannel channel` field only prevents reassigning the **`channel` reference**; it does not make the implementation thread-safe, prevent internal state from mutating, or decide who closes inner connections.

### 7.1. Limits That Still Appear Even When Methods "Work Properly"

Two implementations can both return valid data yet differ along dimensions critical to the application:

- **Ordering:** one repository returns a chronologically sorted list, while another returns items in arbitrary order.
- **Consistency:** one adapter reads live data, while a cached adapter may return stale data.
- **Atomicity:** one adapter writes a transaction atomically, while another may write partially.
- **Idempotency:** does repeating a call during a retry produce duplicate side effects?
- **Errors and retries:** are connection errors thrown, wrapped, or swallowed?
- **Resources:** which adapter needs `close()`, uses a connection pool, or owns threads?

These differences are **substitutability violations** only if they break a commitment stated in the contract or a valid consumer assumption. If the contract does not promise ordering, the consumer should not rely on ordering. If business requirements demand consistent reads, state that consistency level in the contract.

## 8. Scope, Lifecycle, and Concurrency Are Part of Substitutability

In section 4's example, both implementations are valid for **sequential calls**. However, they use mutable integer fields without synchronization; if a single instance is shared across multiple threads, two `tryReserve` calls can interleave and overbook beyond capacity.

When applying Dependency Injection:

1. **Define the usage context:** does the consumer call sequentially, per isolated request, or concurrently on a shared instance?
2. **Choose the appropriate scope:** transient, per-request, or application-wide shared object depending on responsibility; never assume injectable implies shareable.
3. **State thread-safety requirements if needed:** the sequential contract in this example does not permit assuming `tryReserve` is atomic under concurrent calls.
4. **Manage lifecycles:** whichever component creates an adapter owning resources must know when and how to close streams, HTTP clients, connection pools, or executors.

If the application must support simultaneous requests on **one** limiter, expand the contract to state that reservation operations must be atomic under concurrency. Then every implementation used in that context must meet the new requirement, such as via proper synchronization, CAS, or an appropriate backend transaction. Making just one implementation thread-safe **does not automatically make** the remaining implementations satisfy the expanded contract.

An adapter can obey the business contract yet be mismatched in scope: for example, an object holding per-request data injected into a singleton service. Correctness when swapping dependencies therefore depends on the **actual runtime usage context**, not just the interface.

## 9. Process for Evaluating a New Implementation

When adding a new `CapacityLimiter` backed by a database or cache, proceed step by step:

1. **Read and clarify the contract:** valid inputs, state, exceptions, side effects, consistency, concurrency, lifecycle.
2. **Compare behavior against the contract:** verify the adapter does not tighten preconditions, return wrong-meaning results, or mutate state improperly.
3. **Run the same contract tests:** use the new adapter's factory; test edge cases and stateful sequences.
4. **Add integration tests:** verify transactions, timeouts, retries, durability, and resources in an environment close to the real adapter.
5. **Wire in the composition root:** swap the implementation injected into the consumer while keeping business code unchanged when the contract has not changed.
6. **Check scope:** confirm instances are shared and closed properly, aligned with the system's concurrency policy.

If an adapter cannot uphold the old contract because the external system's nature differs, **design a proper adapting layer or intentionally evolve the contract**. Never hide incompatibilities behind a new class created solely to satisfy the compiler.

## 10. Practice Exercises

**Exercise 1 — Postconditions:** `tryReserve(4)` on a limiter with 2 remaining units returns `false` yet deducts 1 unit. Identify the violated commitment and describe an assertion that detects this bug.

**Exercise 2 — Preconditions:** A contract accepts any `units > 0`. An adapter only accepts `units >= 3`. Why does this class still compile yet fail to be substitutable?

**Exercise 3 — Nullability:** An interface promises `Optional<String>`, and an implementation returns `null` when not found. Can the Java compiler prevent this? Describe how to fix the behavior and write one test case.

**Exercise 4 — Scope:** A single `CapacityLimiter` instance is held inside a singleton serving 200 concurrent requests. The current contract specifies sequential execution only. Before deploying to production, what commitments and tests must be added?

**Exercise 5 — Extending in Pure Java:** Add a third implementation using a different state representation, pass it into `BookingService` via constructor injection, and re-run `CapacityContractTest`. Explain why simply changing the wiring line is not enough to prove behavioral substitutability.

**Answer Hints:** (1) Violates the postcondition "failure leaves state unchanged"; assert `remaining()` before and after a failed call are equal. (2) The implementation tightens valid caller preconditions. (3) Standard Java still compiles; return `Optional.empty()` and test that it never returns `null`. (4) Specify atomicity/linearizability or desired consistency model, run concurrency tests, and manage instance scope/lifecycle properly. (5) The compiler only checks signatures; contract tests verify a finite set of behaviors, while properties outside that test set require additional verification.

## 11. Key Takeaways

**Type compatibility is necessary, yet insufficient for substitutability.** A dependency contract covers rules for inputs, outputs, state, errors, and usage conditions that callers are permitted to rely on. DI enables swapping implementations at the composition root without modifying consumers; **LSP and contract tests** verify whether that swap preserves promised behavior. In Java, the compiler protects many type and signature rules, while business commitments, side effects, concurrency, scope, and lifecycle still require explicit specification, design, and verification.
