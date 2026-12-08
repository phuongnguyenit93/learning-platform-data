# Polymorphism and Component Substitutability Through Contracts

In the **Related Principles** chapter of the **Dependency Injection (DI)** module, *polymorphism* explains why an object can invoke the same behavior through a shared type even though multiple implementations exist underneath. However, **implementing the same interface is not enough for two components to be substitutable for each other**: both must also honor the **behavioral contract** that the consumer relies on.

This is the foundation for using **constructor injection** meaningfully, organizing a clear **composition root**, testing with **plain Java**, and later choosing an appropriate DI container. This lesson focuses on the relationship among polymorphism, contracts, the Liskov Substitution Principle (LSP), Dependency Inversion (DIP), Inversion of Control (IoC), and object lifecycles.

After this lesson, you will be able to:

- Explain interface-based polymorphism and how calls are dispatched to the actual implementation.
- Distinguish a **type contract** (having methods with matching signatures) from a **behavioral contract** (fulfilling promises about inputs, outputs, errors, and side effects).
- Spot an implementation that violates LSP substitutability even though the code compiles.
- Wire multiple implementations using DI at the composition root and check their shared contract uniformly.
- Understand when to introduce an abstraction and when a concrete class is sufficient.

## 1. Polymorphism: one call site, multiple implementations

Suppose a car rental booking system needs to calculate discounts under different policies. The orchestration code only needs to know the behavior **calculate discount amount**, without knowing the specific policy:

```java
interface DiscountPolicy {
    long discount(long grossPrice, int rentalDays);
}
```

Two classes can implement the same contract:

```java
class NoDiscountPolicy implements DiscountPolicy {
    @Override
    public long discount(long grossPrice, int rentalDays) {
        return 0L;
    }
}

class WeeklyDiscountPolicy implements DiscountPolicy {
    @Override
    public long discount(long grossPrice, int rentalDays) {
        return rentalDays >= 7 ? grossPrice / 10 : 0L;
    }
}
```

When a variable of type `DiscountPolicy` references a `WeeklyDiscountPolicy` object, the statement `policy.discount(...)` invokes the version in `WeeklyDiscountPolicy`. If the variable references a `NoDiscountPolicy`, that same statement invokes the other version. This is **subtype polymorphism** via Java's **dynamic dispatch** mechanism.

| Question | Answer |
| --- | --- |
| What does the calling code know? | The `DiscountPolicy` interface and the contract of `discount(...)` |
| What determines which method executes? | The actual runtime type of the object assigned to the reference |
| Who chooses which object is supplied? | Wiring code, typically the composition root |
| Must two implementations return the exact same amount? | No; results can differ by policy, as long as shared contract guarantees hold |

**Note:** The example above only illustrates polymorphism syntax. It does not yet validate inputs and is therefore incomplete as a reliable contract. The next section adds the guarantees required for implementations to be genuinely substitutable.

## 2. Substitutability is more than sharing an interface

The **Liskov Substitution Principle (LSP)** can be stated pragmatically as follows:

> If a program uses an abstraction `T` and a concrete object `S` is declared to implement `T`, using `S` in place of `T` must not invalidate the correctness properties that the consumer has the right to expect from `T`'s contract.

This demands more than Java accepting the assignment `DiscountPolicy policy = new WeeklyDiscountPolicy()`. At a call site, the consumer needs to know the following conditions:

| Contract element | Question to answer | Consequence when violated |
| --- | --- | --- |
| **Precondition** | Which inputs are valid? | A new implementation demands extra conditions the client cannot anticipate |
| **Postcondition** | Upon success, what does the result guarantee? | The client receives out-of-range data or lacks required guarantees |
| **Invariant** | What must always hold true for related state? | The object enters a state where subsequent operations are no longer safe |
| **Errors and side effects** | What happens on failure; which data or resources are modified? | The client handles errors incorrectly, suffers silent bugs, or incurs unexpected side effects |

A common phrasing of LSP is: **do not strengthen preconditions, do not weaken postconditions**, and preserve invariants and behavioral guarantees promised by the contract. LSP does not require classes to share an algorithm or always return the same output. Contracts must be specified at an appropriate level of abstraction to allow valid variants.

### 2.1. A concrete contract for discount policies

We specify `DiscountPolicy.discount(grossPrice, rentalDays)` as follows:

1. **Valid input:** `grossPrice >= 0` and `rentalDays >= 1`.
2. **Output on success:** a discount amount in the range `0 <= discount <= grossPrice`, in VND.
3. **Invalid input:** throw `IllegalArgumentException`, do not silently fabricate a fake result.
4. **Side effects:** do not write to a database, send notifications, or mutate shared state; for the same arguments, return the same result in this example.

Both the **no discount** and **10% off starting at 7 days** policies satisfy this contract: their results may differ, yet neither is negative, neither exceeds gross price, and both accept the same valid input domain.

Real-world contracts also need to specify currency units, rounding rules, pricing timestamp semantics, and overflow handling. Omitting details that affect business decisions can leave an interface syntactically valid yet lacking the guarantees needed for safe substitution.

## 3. Plain Java: swapping implementations with constructor injection

The example below uses a single file `PolymorphismContractsDemo.java`, compatible with **Java 11 or later**. No Spring, CDI, or DI container needed. Compile and run:

```bash
javac PolymorphismContractsDemo.java
java PolymorphismContractsDemo
```

```java
import java.util.Objects;

public final class PolymorphismContractsDemo {
    /**
     * Contract:
     * - grossPrice >= 0, rentalDays >= 1.
     * - Return discount in [0, grossPrice].
     * - Invalid input throws IllegalArgumentException.
     * - No external side effects.
     */
    interface DiscountPolicy {
        long discount(long grossPrice, int rentalDays);
    }

    // Implementations share the same input validation step.
    private static void validateInput(long grossPrice, int rentalDays) {
        if (grossPrice < 0 || rentalDays < 1) {
            throw new IllegalArgumentException("Invalid discount input");
        }
    }

    static final class NoDiscountPolicy implements DiscountPolicy {
        @Override
        public long discount(long grossPrice, int rentalDays) {
            validateInput(grossPrice, rentalDays);
            return 0L;
        }
    }

    static final class WeeklyDiscountPolicy implements DiscountPolicy {
        @Override
        public long discount(long grossPrice, int rentalDays) {
            validateInput(grossPrice, rentalDays);
            return rentalDays >= 7 ? grossPrice / 10 : 0L;
        }
    }

    // Configuration validated once at creation time.
    static final class RentalSettings {
        final long dailyPrice;

        RentalSettings(long dailyPrice) {
            if (dailyPrice <= 0) {
                throw new IllegalArgumentException("dailyPrice must be positive");
            }
            this.dailyPrice = dailyPrice;
        }
    }

    // Service depends on the contract, does not instantiate policies.
    static final class QuoteService {
        private final DiscountPolicy discountPolicy;
        private final RentalSettings settings;

        QuoteService(DiscountPolicy discountPolicy, RentalSettings settings) {
            this.discountPolicy = Objects.requireNonNull(discountPolicy);
            this.settings = Objects.requireNonNull(settings);
        }

        long totalPrice(int rentalDays) {
            if (rentalDays < 1) {
                throw new IllegalArgumentException("rentalDays must be positive");
            }
            long gross = Math.multiplyExact(settings.dailyPrice, rentalDays);
            long discount = discountPolicy.discount(gross, rentalDays);

            // Boundary defense when accepting untrusted plugins/adapters.
            if (discount < 0 || discount > gross) {
                throw new IllegalStateException("Discount policy broke its contract");
            }
            return gross - discount;
        }
    }

    // Shared contract check suite for every implementation.
    static void checkContract(DiscountPolicy policy) {
        for (int days : new int[] {1, 6, 7, 30}) {
            long gross = 350_000L * days;
            long saving = policy.discount(gross, days);
            if (saving < 0 || saving > gross) {
                throw new AssertionError("Invalid discount: " + saving);
            }
            if (policy.discount(gross, days) != saving) {
                throw new AssertionError("Result must be stable");
            }
        }
        expectInvalid(() -> policy.discount(-1L, 7));
        expectInvalid(() -> policy.discount(1_000L, 0));
    }

    private static void expectInvalid(Runnable operation) {
        try {
            operation.run();
        } catch (IllegalArgumentException expected) {
            return;
        }
        throw new AssertionError("Expected IllegalArgumentException");
    }

    public static void main(String[] args) {
        // Composition root: decides selection and wires objects.
        RentalSettings settings = new RentalSettings(350_000L);
        DiscountPolicy noDiscount = new NoDiscountPolicy();
        DiscountPolicy weeklyDiscount = new WeeklyDiscountPolicy();

        checkContract(noDiscount);
        checkContract(weeklyDiscount);

        QuoteService normalQuote = new QuoteService(noDiscount, settings);
        QuoteService weeklyQuote = new QuoteService(weeklyDiscount, settings);

        if (normalQuote.totalPrice(7) != 2_450_000L
                || weeklyQuote.totalPrice(7) != 2_205_000L) {
            throw new AssertionError("Unexpected price");
        }
        System.out.println("7 days - no discount: "
                + normalQuote.totalPrice(7) + " VND");
        System.out.println("7 days - weekly discount: "
                + weeklyQuote.totalPrice(7) + " VND");
        System.out.println("Contract checks: PASS");
    }
}
```

Expected output:

```text
7 days - no discount: 2450000 VND
7 days - weekly discount: 2205000 VND
Contract checks: PASS
```

Flow analysis:

1. `QuoteService` declares its `DiscountPolicy` dependency via **constructor**, so no code changes are needed when switching from `NoDiscountPolicy` to `WeeklyDiscountPolicy`.
2. `main` acts as the **composition root**: deciding which objects to instantiate and pass into the consumer. In larger programs, the composition root may sit in bootstrap code rather than always in `main`.
3. `RentalSettings` is an immutable **configuration** value; the discount policy is a **business** dependency. Both have different roles even though both are supplied via the constructor.
4. `Math.multiplyExact` prevents silent `long` multiplication overflow by throwing `ArithmeticException`. Production systems also need consistent choices for currency representation and rounding rules.
5. `checkContract` runs the same criteria across every implementation and `QuoteService` checks the result range at a sensitive boundary. These checks help detect bugs, yet **do not exhaustively prove LSP** for all inputs or all side effects.

The diagram below distinguishes the **calling code's** dependencies from implementation selection at the **composition root**:

```mermaid
flowchart TD
    Root["main / composition root"]
    Service["QuoteService"]
    Port["DiscountPolicy (contract)"]
    No["NoDiscountPolicy"]
    Weekly["WeeklyDiscountPolicy"]
    Config["RentalSettings"]

    Root -->|"new + inject"| Service
    Root -->|"select implementation"| No
    Root -->|"select implementation"| Weekly
    Root -->|"create value"| Config
    Service -->|"uses contract only"| Port
    Service --> Config
    No -. "implements" .-> Port
    Weekly -. "implements" .-> Port
```

## 4. Types of substitutability violations

### 4.1. Arbitrarily narrowing the input domain

The contract allows `rentalDays >= 1`, yet one implementation only accepts 7 or more days:

```java
class BrokenWeeklyPolicy implements DiscountPolicy {
    @Override
    public long discount(long grossPrice, int rentalDays) {
        if (rentalDays < 7) {
            throw new UnsupportedOperationException("Only weekly rentals");
        }
        return grossPrice / 10;
    }
}
```

When `QuoteService.totalPrice(3)` calls this policy, a case valid under the interface turns into an error. **The method signature matches, yet the contract is broken.** The fix is to return `0` for rentals under 7 days and throw only when the input is genuinely invalid under the shared contract.

### 4.2. Weakening postconditions

Suppose an implementation returns `grossPrice + 1` to represent a "surcharge," or returns `-20_000`. That amount is no longer a **discount**; the result falls outside the promised bounds. If the system needs surcharges too, create a pricing model clearly representing components or a suitable new contract rather than forcing an opposite behavior into `DiscountPolicy`.

### 4.3. Changing error semantics or introducing unexpected side effects

For instance, an implementation silently returns `0` on negative input while the contract requires `IllegalArgumentException`. Or an implementation reads/writes a database on every discount calculation even though the contract requires computation free of external side effects. Such changes can break tests, error handling, or caller consistency.

If the business genuinely requires looking up policies remotely, **redesign the contract transparently**: for example `RemotePricingService` with timeouts, access failures, and unavailability handling. Then callers know which cases to handle, instead of pretending an I/O service is a simple pure function.

### 4.4. Unexpected state and lifecycle

An implementation holding a counter, mutable cache, or customer state in a shared field can return different results across calls, or cause data races when the same instance is used by multiple threads. If the contract assumes stability and no shared mutable state, replacing a stateless policy with such an implementation can break substitutability.

Compatibility also depends on usage scope: an adapter only safe within a single request cannot arbitrarily become a singleton. **A DI container can manage scopes, yet does not automatically guarantee thread safety or preserve contracts.**

## 5. Relating polymorphism, LSP, DIP, DI, and IoC

These concepts support one another yet answer different questions:

| Concept | Core question | Role in the example |
| --- | --- | --- |
| **Polymorphism** | How can one call site work with multiple implementations? | `QuoteService` calls `DiscountPolicy.discount(...)` |
| **LSP** | Which implementations can substitute while preserving client guarantees? | Every `DiscountPolicy` accepts the same input domain and guarantees valid output |
| **DIP (Dependency Inversion Principle)** | What should source code depend on? | `QuoteService` depends on the `DiscountPolicy` contract, not concrete discount classes |
| **DI (Dependency Injection)** | How does an object receive its dependencies? | `DiscountPolicy` is passed through `QuoteService`'s constructor |
| **IoC (Inversion of Control)** | Who holds authority to choose and create dependencies? | The composition root decides which policy to supply to the service |
| **OCP (Open/Closed Principle)** | Can behavior be extended with minimal edits to consumers? | Add a new valid policy and swap wiring |
| **ISP (Interface Segregation Principle)** | Does the contract force clients to depend on behaviors they do not use? | `DiscountPolicy` exposes only the behavior needed for quoting |

Looking at source-code dependency direction:

```text
QuoteService --> DiscountPolicy <-- NoDiscountPolicy
                              <-- WeeklyDiscountPolicy

main / composition root --> creates and connects instances
```

Inverting dependency direction does not mean inverting execution order. At runtime, `QuoteService` still invokes the policy's actual code. Reversing direction changes **what source code must know**: the consumer knows the interface, while implementations satisfy that interface.

DI does not require an interface: we can still constructor-inject a concrete class like `RentalSettings`. Polymorphism can also exist without DI, such as a consumer writing `new WeeklyDiscountPolicy()` itself. However, when combining **polymorphism + clear contracts + DI**, swapping implementations becomes intentional, testable, and minimally disruptive.

## 6. Contracts should reflect consumer needs

Do not design an interface simply because two classes share a method name. Start from the task the consumer actually needs:

- `QuoteService` needs to **obtain a valid discount amount**, so it depends only on `DiscountPolicy.discount(...)`.
- If an implementation also generates reports and prints invoices, those functions belong in separate interfaces, because `QuoteService` does not use them.
- A business-oriented contract should be expressed in business types and concepts; avoid leaking details like `ResultSet`, `HttpResponse`, or `Socket` when the consumer does not need to know them.
- Failure cases, repeated calls, idempotency, and thread safety must be specified if they affect how the consumer uses the contract.

Example with booking persistence infrastructure:

```java
interface BookingRepository {
    // Persist successfully or signal an explicit error; never silently ignore.
    void save(Booking booking);
}
```

An in-memory implementation and a JDBC implementation can both implement `BookingRepository`, yet **intent** defines the contract of `save`: are duplicate saves allowed, what is thrown on failure, is a transaction required, and is saved data guaranteed to be visible afterward? If an adapter merely logs to the console without persisting anything, it cannot claim to be a valid substitutable repository just because it has a `save` method.

To keep contracts aligned with needs, designers should ask: *If we swap the implementation tomorrow, what is the client relying on beyond the method signature?*

## 7. Contract testing across multiple implementations

In the Java example, `checkContract` is a **reusable verification suite**. The same list of rules is applied to `NoDiscountPolicy`, `WeeklyDiscountPolicy`, and any new implementation.

When moving to JUnit, a shared test suite for all implementations can be organized via a *factory* method, alongside targeted tests for each policy's specific formula:

| Testing layer | What does it verify? | Example |
| --- | --- | --- |
| **Shared contract tests** | All implementations honor preconditions, postconditions, errors, and shared guarantees | Output always in `[0, gross]`, negative inputs rejected |
| **Implementation-specific tests** | Specific rules are computed accurately | `WeeklyDiscountPolicy` discounts 10% at 7 days; `NoDiscountPolicy` always returns 0 |
| **Consumer tests** | Consumer coordinates properly with the contract without real infrastructure | Instantiate `QuoteService` with a fake policy recording args to verify call flow |
| **Integration tests** | Real infrastructure adapter honors the contract when talking to external systems | JDBC repository actually writes and reads data; handles connection errors |

A fake example for consumer testing can record inputs:

```java
class RecordingDiscountPolicy implements DiscountPolicy {
    long lastGross;
    int lastDays;

    @Override
    public long discount(long grossPrice, int rentalDays) {
        if (grossPrice < 0 || rentalDays < 1) {
            throw new IllegalArgumentException("Invalid discount input");
        }
        lastGross = grossPrice;
        lastDays = rentalDays;
        return 0L;
    }
}
```

In a plain Java test, pass the fake into `new QuoteService(fake, settings)` and assert `lastGross` and `lastDays` to verify the consumer calls the contract properly. The fake in this example holds state for testing and therefore **must not be shared across concurrently running tests**. Tests using fakes do not replace tests for real policies.

**Limits of testing:** a few representative cases cannot prove two implementations are equivalent. For complex rules, add boundary tests, *property-based tests*, tests against external systems, and manual contract reviews against business workflows.

## 8. Implementation selection and lifecycle management

Polymorphism enables a consumer to use multiple implementations; the **composition root** decides which implementation will be supplied. A policy can be selected from startup configuration:

```java
// Bootstrap code illustration, not placed inside QuoteService.
String mode = System.getenv().getOrDefault("DISCOUNT_MODE", "NONE");
DiscountPolicy policy;
switch (mode) {
    case "NONE":
        policy = new NoDiscountPolicy();
        break;
    case "WEEKLY":
        policy = new WeeklyDiscountPolicy();
        break;
    default:
        throw new IllegalArgumentException("Unknown discount mode: " + mode);
}
QuoteService service = new QuoteService(policy, new RentalSettings(350_000L));
```

Notably, `QuoteService` does not need a `switch` on `DISCOUNT_MODE`. When policy selection varies per rental booking, choosing the policy can become the decision of an explicit **policy selector** or dedicated business component, rather than forcing per-request runtime selection into the startup composition root.

Regarding lifecycles:

| Component | Typically reasonable choice | Accompanying conditions |
| --- | --- | --- |
| Stateless `NoDiscountPolicy`, `WeeklyDiscountPolicy` | Can share a single instance | Must truly hold no request state and be safe for multiple threads |
| Immutable `RentalSettings` | Create at startup, share | Only valid if configuration does not need runtime changes |
| `QuoteService` holding no request state | Can share | Injected policies and dependencies must also be safe |
| Fake recording arguments | Create fresh per test | Avoid sharing so tests do not interfere with one another |
| Repository with transactions/connections | Design per resource, request, or transaction | Ensure resource cleanup and avoid improperly sharing connections |

**Do not equate behavioral substitutability with lifecycle substitutability.** A class can compute accurately on a single thread yet fail expectations when used as a singleton in a multi-threaded environment.

## 9. When should and shouldn't you abstract?

Creating an interface is useful when there is a **clear point of variation** or a **boundary between the consumer and an external mechanism**. For example, genuinely different pricing policies exist, or an email/JDBC adapter must be swapped with a fake during testing.

No interface is needed for every class. An immutable `RentalSettings` or a small algorithm with a single stable implementation can be passed directly via constructor. Adding an interface for every class increases structural overhead without automatically increasing substitutability.

Before creating an abstraction, ask yourself:

1. **Which concrete guarantees does the consumer need** regarding inputs, outputs, errors, and side effects?
2. Are there at least two meaningful implementations or an I/O boundary to isolate?
3. Will a new implementation honor **that entire contract**, or require special-case exceptions?
4. Where do implementation selection and lifecycle ownership live: composition root, intentional factory, or a business component?
5. Can **the same contract test suite** detect incompatible implementations?

If question 3 forces the client to check `instanceof` and handle each subtype specially, the contract is likely mixing capabilities or implementations are not truly substitutable. In that case, revise the contract or split into appropriate roles instead of pushing special cases onto the consumer.

## 10. Self-assessment exercises

**Exercise 1 — Preconditions.** Interface `FileStorage.save(byte[])` promises to accept any non-null byte array up to 10 MB. An S3 adapter accepts at most 1 MB and throws `UnsupportedOperationException` on larger payloads. Is it safely substitutable?

*Hint:* No, because the adapter narrows the valid input domain. Either change the upload strategy (e.g., multipart) to satisfy the contract, or if the whole system truly supports only 1 MB, update the public shared contract and adjust consumers accordingly.

**Exercise 2 — Postconditions.** `DiscountPolicy` promises the discount amount does not exceed gross price. One implementation returns `-20_000` to represent a surcharge. What should be fixed?

*Hint:* Do not use negative values to covertly invert the meaning of "discount." Separate surcharges into an appropriate policy, or create a quote result type describing individual line items.

**Exercise 3 — DI and polymorphism.** `QuoteService` instantiates `new WeeklyDiscountPolicy()` inside its own constructor. The code still calls through an interface, yet swapping policies in tests is hard. Fix the design.

*Hint:* Accept `DiscountPolicy` via constructor; at the composition root, instantiate the policy and pass it into `QuoteService`. If multiple policies exist, ensure they satisfy the same contract.

**Exercise 4 — Scope.** A policy contains a `lastCustomerId` field and updates it on each call. The DI container registers the policy as a singleton. What can go wrong?

*Hint:* Request data can overwrite one another or leak across customers; remove per-request state from the shared policy, or manage scope and synchronization appropriately.

**Exercise 5 — Contract design.** Two `BookingRepository` adapters both have `save`, yet one actually persists data while the other only prints a log and drops the request. Does the interface make the two adapters equivalent?

*Hint:* No. Substitutability depends on the promise to **persist successfully or report an error**, not just the signature. If you only want auditing/logging, that is a separate role.

---

Polymorphism allows calling through a shared type; **LSP and behavioral contracts** determine which implementations can genuinely stand behind that type. Combining clear contracts with **DIP, constructor injection, and a composition root** keeps calling code independent of object creation. Contract testing in plain Java is an important practical step before expanding to a DI container, which only assists with wiring and lifecycle management rather than replacing contract design responsibility.
