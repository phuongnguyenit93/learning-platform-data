# Distinguishing Data Encapsulation from Implementation Hiding

*Data encapsulation* and *information hiding* are often mentioned together, yet they solve two different problems. Encapsulation controls how internal state is accessed and modified. Information hiding determines which design decisions should be kept inside a component so the rest of the system does not depend on them.

Encapsulation is an important mechanism for practicing information hiding, but simply marking fields `private` is not enough to create a loosely coupled boundary. An API can still expose data structures, third-party library types, algorithms, or internal rules. To reduce ripple effects when an implementation changes, you must design the public contract around consumer needs and keep change-prone decisions inside.

After this lesson, you will be able to distinguish the two concepts, recognize cases where state is encapsulated yet implementation details still leak, and design a stable collaboration boundary using encapsulation, abstraction, Dependency Inversion, Dependency Injection, and contract testing.

## 1. What Is Data Encapsulation?

Data encapsulation is the practice of grouping state together with the valid operations on that state while controlling external access. An object typically keeps its data private and provides methods to read or modify that data according to its rules.

For example, a bank account has a balance. If every component were allowed to write directly to the `balance` field, a module might accidentally set the balance to a negative value. Encapsulation requires the account object to control operations such as deposits and withdrawals:

```java
import java.math.BigDecimal;

class Account {
    private BigDecimal balance;

    Account(BigDecimal openingBalance) {
        if (openingBalance == null || openingBalance.signum() < 0) {
            throw new IllegalArgumentException("Invalid opening balance");
        }
        this.balance = openingBalance;
    }

    BigDecimal balance() {
        return balance;
    }

    void deposit(BigDecimal amount) {
        requirePositive(amount);
        balance = balance.add(amount);
    }

    void withdraw(BigDecimal amount) {
        requirePositive(amount);
        if (balance.compareTo(amount) < 0) {
            throw new IllegalStateException("Insufficient balance");
        }
        balance = balance.subtract(amount);
    }

    private void requirePositive(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
    }
}
```

The `balance` field cannot be modified directly from outside. The `deposit` and `withdraw` methods enforce the rules that amounts must be positive and the balance cannot become negative. The object controls its own state.

Encapsulation does not mean forbidding all access. External callers can still request behavior and read necessary information through public methods. What matters is that the ability to mutate state is restricted to meaningful operations that preserve invariants.

### 1.1. Getters and Setters Do Not Automatically Create Good Encapsulation

A class with `private` fields that exposes arbitrary setters still lets outsiders break invariants:

```java
class Account {
    private BigDecimal balance;

    public void setBalance(BigDecimal balance) {
        this.balance = balance;
    }
}
```

The field is hidden at the language access level, yet the rules for state transitions remain unprotected. The public API should express valid behaviors, such as `deposit` or `withdraw`, rather than offering an arbitrary value-overwrite command.

Encapsulation must also account for mutable data. If a class directly returns an internal collection, callers can mutate the collection even though the reference field is declared `private`:

```java
import java.util.ArrayList;
import java.util.List;

class Playlist {
    private final List<String> tracks = new ArrayList<>();

    public List<String> tracks() {
        return tracks; // Exposes a mutable collection.
    }
}
```

You can return an unmodifiable copy or provide specific operations:

```java
class Playlist {
    private final List<String> tracks = new ArrayList<>();

    public List<String> tracks() {
        return List.copyOf(tracks);
    }

    public void addTrack(String track) {
        if (track == null || track.isBlank()) {
            throw new IllegalArgumentException("Invalid track name");
        }
        tracks.add(track);
    }
}
```

Thus, encapsulation protects both internal data and the access paths capable of mutating that data.

## 2. What Is Information Hiding?

Information hiding is a design principle in which a component keeps change-prone decisions and details concealed, publishing only the contract needed by other components to collaborate. Consumers know **what to request** and **what results to expect**, without needing to know which algorithm, data structure, or technology the provider uses to do the work.

Information that should typically be hidden includes:

- Internal storage structures: `Map`, list, tree, data table, or cache.
- Processing algorithms and strategies: pricing calculations, sorting, or resource allocation.
- Infrastructure technologies: third-party libraries, database types, HTTP clients, or message brokers.
- Communication details: internal request formats, retry logic, timeouts, or vendor data conversions.
- Volatile rules: rounding policies, promotion application rules, classification thresholds, or processing order.

Information hiding is not meant to keep sensitive data secret in the security sense. In this lesson, "information" refers to design decisions and implementation details that other components do not need to depend on. Data access permissions and security still require their own dedicated mechanisms.

## 3. Differences Between the Two Concepts

| Aspect | Data Encapsulation | Information Hiding |
|---|---|---|
| Core question | Who may read or modify state, and through which operations? | Which design decisions do outsiders need to know in order to collaborate? |
| Focus | Access rights and state validity | Contract boundaries and change-prone decisions |
| Typical scope | Fields, collections, objects, and invariants | APIs, modules, services, adapters, and architecture |
| Common mechanisms | `private`, behavioral methods, immutable values, defensive copies | Interfaces, abstractions, adapters, facades, stable contracts |
| Benefit | Protects state and centralizes update rules | Reduces coupling to implementation details and limits ripple effects |

The two concepts support each other. Encapsulation keeps internal state safe; information hiding helps decide what should appear on the contract surface. A component can encapsulate data well yet still have poor information hiding if its public API forces callers to understand internal structures.

## 4. Example: Good Encapsulation That Still Leaks Implementation

Suppose a sales system needs to calculate order pricing. The following class encapsulates the promotion engine using a `private` field, yet its API still forces callers to pass and understand types from a specific promotion library:

```java
class PricingService {
    private final VendorPromotionEngine engine;

    PricingService(VendorPromotionEngine engine) {
        this.engine = engine;
    }

    VendorPromotionResult calculate(
        VendorPromotionRequest request
    ) {
        return engine.evaluate(request);
    }
}
```

The `engine` field is encapsulated, yet `VendorPromotionRequest` and `VendorPromotionResult` appear in the API. Consumers must know the vendor's data model. If the promotion library is replaced, many consumers may have to change as well.

This is a case of data encapsulation at the class level paired with poor information hiding. The public boundary still leaks the decision to use a specific engine.

## 5. Hiding Implementation Behind a Stable Contract

You can define the contract in the system's business language:

```java
import java.math.BigDecimal;

record PromotionInput(String customerId, BigDecimal subtotal) {}
record PromotionOutcome(BigDecimal discount, String campaignCode) {}

interface PromotionPolicy {
    PromotionOutcome evaluate(PromotionInput input);
}
```

`PricingService` depends only on this contract:

```java
class PricingService {
    private final PromotionPolicy promotionPolicy;

    PricingService(PromotionPolicy promotionPolicy) {
        this.promotionPolicy = promotionPolicy;
    }

    PromotionOutcome promotionFor(
        String customerId,
        BigDecimal subtotal
    ) {
        return promotionPolicy.evaluate(
            new PromotionInput(customerId, subtotal)
        );
    }
}
```

An adapter translates between the internal contract and the vendor library:

```java
class VendorPromotionAdapter implements PromotionPolicy {
    private final VendorPromotionEngine engine;

    VendorPromotionAdapter(VendorPromotionEngine engine) {
        this.engine = engine;
    }

    @Override
    public PromotionOutcome evaluate(PromotionInput input) {
        VendorPromotionRequest request = new VendorPromotionRequest(
            input.customerId(), input.subtotal()
        );
        VendorPromotionResult result = engine.evaluate(request);

        return new PromotionOutcome(
            result.discountAmount(), result.campaignReference()
        );
    }
}
```

If the vendor changes class names, request formats, or internal algorithms, the adapter can be updated to continue fulfilling `PromotionPolicy`. `PricingService` and its consumers keep using a stable business contract.

A contract should not merely be a renamed copy of an external API. It must reflect what the system genuinely needs, carry just enough data types, and clearly describe outcomes, errors, and important guarantees.

## 6. The Right Level of Hiding: Expose What Is Necessary

Information hiding does not mean making everything `private` or creating an interface for every class. If a component does not provide enough information or operations for outsiders to use it properly, callers will find workarounds to access internals or duplicate logic.

A good contract should:

1. **Reflect consumer needs.** Operation names and input data express what the caller wants to accomplish.
2. **Keep change-prone details inside.** Do not require consumers to know collection structures, database tables, or SDK classes.
3. **Describe reliable behavior.** Clarify outcomes, errors, preconditions, and guarantees such as atomicity or ordering where relevant.
4. **Limit the public surface.** Publish only meaningful operations; avoid redundant APIs that cause consumers to depend on unnecessary details.
5. **Allow implementation substitution.** Different implementations can satisfy the same contract without forcing consumer changes.

For example, `Inventory.reserve(sku, quantity)` expresses the need to reserve stock. Consumers do not need to know whether the inventory uses a `HashMap`, a SQL query, or a remote service. However, the contract must specify the outcome when stock is insufficient and any concurrency reservation guarantees if required by the business.

## 7. Encapsulation and Information Hiding at Different Levels

Both concepts apply across multiple levels:

| Level | Encapsulation | Information Hiding |
|---|---|---|
| Object | Keep fields private and control changes through behavior | Prevent consumers from depending on state representation |
| Module | Restrict access to module internals | Expose only the necessary module API |
| Service | Manage internal state and operations behind the service boundary | Publish business protocols; keep databases, queues, and internal algorithms private |
| Adapter | Encapsulate vendor clients and data transformations | Hide SDKs, external schemas, and communication details behind internal ports |

At the object level, access modifiers such as `private` support encapsulation. At the module or service level, interfaces, module exports, API contracts, and adapters help hide implementation decisions. No single language keyword automatically guarantees the full principle of information hiding; it is an architectural and contractual decision.

## 8. Dependency Inversion and Dependency Injection Support Information Hiding

**Dependency Inversion** points both high-level and low-level modules toward an appropriate abstraction. In the promotion example, `PricingService` depends on `PromotionPolicy`, while the adapter depends on the vendor library to implement that contract. Business logic never needs to import SDK-specific data types.

**Dependency Injection** supplies the implementation to the component that uses it. Application configuration can pass `VendorPromotionAdapter` into `PricingService`; in tests, a fake `PromotionPolicy` can be passed in.

These two techniques only support information hiding when the abstraction sits at the right boundary. If the interface exposes `VendorPromotionRequest`, `VendorPromotionResult`, or SDK-specific exceptions, consumers still depend on the vendor despite using an interface.

## 9. Testing to Protect the Public Boundary

Tests should focus on the behavior promised by the public contract while verifying that implementations fulfill that contract correctly.

### 9.1. Testing Consumer Behavior

Use a fake `PromotionPolicy` to verify that `PricingService` handles discount outcomes properly without instantiating the real SDK. This test confirms that the consumer uses the internal contract correctly.

### 9.2. Contract Testing the Adapter

Verify that `VendorPromotionAdapter` accurately translates inputs, outputs, and errors between the SDK and the internal contract. If multiple implementations of `PromotionPolicy` exist, the same contract test suite can be run against each one.

### 9.3. Integration Testing When Infrastructure Is Involved

Test against a sandbox or integration environment to verify real SDK behavior, timeouts, retries, and network errors. These details belong to the adapter and should not force every consumer to test them directly.

### 9.4. Testing Encapsulation

Verify that consumers cannot mutate internal collections or state through the public API. For collection data, verify that returned values do not allow internal state mutation if the contract requires immutability.

## 10. Common Misconceptions

| Misconception | Corrected Understanding |
|---|---|
| `private` fields mean information hiding is done | `private` restricts field access; the API can still leak types or implementation decisions. |
| Having getters/setters means good encapsulation | Arbitrary setters can break invariants; getters can return mutable references. |
| Information hiding means hiding everything | A component must publish a clear enough contract for consumers to use it properly. |
| Every class needs an interface | Abstractions help when they establish a real change or substitution boundary; pointless interfaces add complexity. |
| Using Dependency Injection automatically gives loose coupling | If dependencies remain concrete classes or interfaces that leak SDKs, implementation coupling remains. |
| Information hiding is a security measure | It is a design principle; controlling access to sensitive data requires dedicated security mechanisms. |

## 11. Process for Reviewing a Component

When designing from scratch or refactoring, walk through these steps in order:

1. **Identify state and invariants.** Note which data must be protected and which conditions must always hold true.
2. **Choose the state owner.** Place the data and valid update behaviors in the object or module with the right business responsibility.
3. **List change-prone decisions.** Find data structures, algorithms, SDKs, databases, protocols, or policies that could change independently.
4. **Design the public contract.** Include only the operations, data types, and guarantees consumers actually need.
5. **Place adapters or implementations behind the abstraction.** Translate infrastructure-specific types and errors at the boundary.
6. **Provide implementations via DI.** Select the implementation in the composition root or appropriate configuration.
7. **Test both sides of the boundary.** Test consumers against the contract and test adapters to ensure they implement the contract faithfully.
8. **Exercise an implementation change.** Swap a data structure or adapter within test scope to confirm consumers do not require edits.

## 12. Self-Assessment Checklist

- Is state protected through behaviors with clear business meaning?
- Does the API expose mutable collections, arbitrary setters, or internal data types?
- Do consumers depend on SDKs, schemas, or algorithms they do not own?
- Does the contract sufficiently describe outputs, errors, and necessary guarantees?
- Can the implementation be changed without editing consumer logic?
- Are Dependency Inversion and Dependency Injection centered around a useful abstraction?
- Do tests verify public behavior rather than internal details?

If a component encapsulates state yet still forces consumers to know implementation structures or technologies, revisit the public contract. If the contract hides the implementation yet state still has multiple arbitrary write paths, strengthen encapsulation and data ownership.

## Conclusion

Data encapsulation controls how state is accessed and modified; information hiding keeps implementation decisions behind the contract that consumers need. Encapsulation protects invariants, while information hiding reduces coupling to data structures, algorithms, and technologies that may change. Combining both principles with abstraction, Dependency Inversion, Dependency Injection, and boundary testing allows components to evolve how they work without forcing collaborators to change alongside them.
