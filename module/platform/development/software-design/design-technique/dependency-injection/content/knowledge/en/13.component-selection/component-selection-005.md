# Injecting Lists, Sets, or Lookup Maps of Strategies

## 1. When a dependency has more than one implementation

In **Dependency Injection (DI)**, an object receives its collaborators from outside rather than creating them itself. With **constructor injection**, we commonly see a service accepting one interface and the composition root providing one implementation:

```java
final class CheckoutService {
    private final PaymentProcessor processor;

    CheckoutService(PaymentProcessor processor) {
        this.processor = java.util.Objects.requireNonNull(
                processor, "processor");
    }
}
```

However, many applications need **multiple implementations of the same contract**:

- Calculating a price through a chain of discount and surcharge rules.
- Running multiple independent data validation steps.
- Choosing a payment method by code `card`, `bank`, or user choice.
- Applying multiple converters, formatters, handlers, or filters.

If the business class writes a series of `new CardProcessor()`, `new BankProcessor()`, or `if/else` statements to instantiate concrete adapters, wiring decisions end up scattered inside usage logic. One solution is to **inject an entire collection of strategies**: `List<Strategy>`, `Set<Strategy>`, or `Map<Key, Strategy>`.

The core idea:

1. **The composition root** selects, creates, and puts implementations into the appropriate data structure.
2. **The business class** receives the list, set, or lookup map via constructor.
3. At runtime, the business class executes **orchestration or selection rules** based on business data, without creating implementations itself.

This is still Dependency Injection and **Inversion of Control (IoC)** in plain Java. A DI container can gather beans/implementations automatically later, but you need a clear understanding of **ordering, uniqueness, keys, scope, and configuration errors** before relying on that automation.

## 2. Choosing List, Set, or Map based on semantics

The three structures serve different purposes; do not pick one merely because its API is convenient.

| Injected structure | Primary semantics | Suitable scenarios | What must be specified |
| --- | --- | --- | --- |
| `List<Strategy>` | An **ordered sequence**; may contain the same instance multiple times. | Price adjustment pipelines, middleware, priority-ordered processing chains. | Execution order; error behavior; whether duplicates are allowed. |
| `Set<Strategy>` | A collection of elements **unique by `equals/hashCode`**, with no ordering guaranteed by the `Set` contract. | Independent validations, hooks without priority requirements. | What "duplicate" means; whether order can be relied upon; how errors are aggregated. |
| `Map<Key, Strategy>` | Looks up one strategy by a **unique key**. | Picking a processor by payment method, formatter by format, exporter by job type. | Key origin/normalization; duplicate keys; missing keys; runtime registry updates. |

Two common points of confusion:

- **Set does not mean "each strategy type appears only once."** Two distinct objects of the same class can normally coexist in a `Set` if they are not equal under `equals`. If uniqueness by *business role* is needed, define a role key and check for duplicates at the composition root.
- **Map does not mean "no selection logic remains."** A map makes the lookup explicit, yet the application must still specify where the key comes from in a request, how usage permissions are checked, how invalid choices are handled, and how the chosen strategy is invoked.

**Quick rule:** if *order matters*, prefer `List`; if *all components must run independently of order*, consider `Set`; if *one component is picked by key*, prefer `Map`.

## 3. Comprehensive example: pricing pipeline, validator set, and payment lookup map

Suppose a checkout application has three groups of collaborators:

1. **`PriceRule`** adjusts the total sequentially (10% discount, then add a service fee).
2. **`CheckoutValidator`** validates requests; every validator may run, with no order dependency.
3. **`PaymentProcessor`** processes payment using the method specified by the request.

Object graph:

```text
                         Composition Root
                  (select and create adapters)
                               |
          +--------------------+---------------------+
          |                    |                     |
          v                    v                     v
   List<PriceRule>    Set<CheckoutValidator>   Map<String, PaymentProcessor>
   [discount, fee]     {id, amount check}      {"card": ..., "bank": ...}
          \                    |                     /
           \                   |                    /
            +------------------+-------------------+
                               |
                               v
                        CheckoutService
                               |
                               v
                         checkout(request)
                        - validate request
                        - calculate total
                        - select processor
                        - perform payment
```

**Fixed at wiring time:** which implementations are supported, the ordered list of pricing rules, and which keys map to which processors.

**Decided at runtime from data:** what the request needs validated, what the total after rules is, and whether the request selects `"card"` or `"bank"`. The business class never needs to know concrete adapter classes.

### 3.1. Plain Java: a compilable program

Save the code below as `StrategyCollectionDemo.java`. The example only prints payments to the console and **does not connect to a real payment gateway**.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

final class CheckoutCommand {
    final String orderId;
    final long subtotalVnd;
    final String paymentMethod;

    CheckoutCommand(String orderId, long subtotalVnd,
                    String paymentMethod) {
        this.orderId = orderId;
        this.subtotalVnd = subtotalVnd;
        this.paymentMethod = paymentMethod;
    }
}

// List: the order of PriceRule instances is part of behavior.
interface PriceRule {
    long apply(long currentTotalVnd);
}

final class TenPercentDiscount implements PriceRule {
    @Override
    public long apply(long currentTotalVnd) {
        return currentTotalVnd - currentTotalVnd / 10;
    }
}

final class FlatServiceFee implements PriceRule {
    private final long feeVnd;

    FlatServiceFee(long feeVnd) {
        if (feeVnd < 0) {
            throw new IllegalArgumentException("Fee must not be negative");
        }
        this.feeVnd = feeVnd;
    }

    @Override
    public long apply(long currentTotalVnd) {
        return Math.addExact(currentTotalVnd, feeVnd);
    }
}

// Set: validators must be independent of invocation order.
interface CheckoutValidator {
    void validate(CheckoutCommand command);
}

final class OrderIdValidator implements CheckoutValidator {
    @Override
    public void validate(CheckoutCommand command) {
        if (command.orderId == null
                || command.orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing orderId");
        }
    }
}

final class PositiveSubtotalValidator implements CheckoutValidator {
    @Override
    public void validate(CheckoutCommand command) {
        if (command.subtotalVnd <= 0) {
            throw new IllegalArgumentException(
                    "Subtotal must be positive");
        }
    }
}

// Lookup map: one payment method key -> one processor.
interface PaymentProcessor {
    void pay(String orderId, long totalVnd);
}

final class ConsoleCardProcessor implements PaymentProcessor {
    @Override
    public void pay(String orderId, long totalVnd) {
        System.out.println("CARD | order=" + orderId
                + " | amount=" + totalVnd);
    }
}

final class ConsoleBankProcessor implements PaymentProcessor {
    @Override
    public void pay(String orderId, long totalVnd) {
        System.out.println("BANK | order=" + orderId
                + " | amount=" + totalVnd);
    }
}

final class CheckoutService {
    private final List<PriceRule> rules;
    private final Set<CheckoutValidator> validators;
    private final Map<String, PaymentProcessor> processors;

    CheckoutService(List<PriceRule> rules,
                    Set<CheckoutValidator> validators,
                    Map<String, PaymentProcessor> processors) {
        Objects.requireNonNull(rules, "rules");
        Objects.requireNonNull(validators, "validators");
        Objects.requireNonNull(processors, "processors");

        // Defensive copy: caller cannot mutate collection members
        // via original references after CheckoutService is created.
        List<PriceRule> ruleCopy = new ArrayList<>(rules);
        for (PriceRule rule : ruleCopy) {
            Objects.requireNonNull(rule, "rule");
        }
        this.rules = Collections.unmodifiableList(ruleCopy);

        Set<CheckoutValidator> validatorCopy =
                new LinkedHashSet<>(validators);
        for (CheckoutValidator validator : validatorCopy) {
            Objects.requireNonNull(validator, "validator");
        }
        this.validators = Collections.unmodifiableSet(validatorCopy);

        if (processors.isEmpty()) {
            throw new IllegalArgumentException(
                    "At least one PaymentProcessor must be configured");
        }
        Map<String, PaymentProcessor> processorCopy =
                new LinkedHashMap<>();
        for (Map.Entry<String, PaymentProcessor> entry
                : processors.entrySet()) {
            String key = entry.getKey();
            // Registry keys must be in canonical form.
            if (key == null || !key.equals(normalizeMethod(key))) {
                throw new IllegalArgumentException(
                        "Non-canonical payment method key: " + key);
            }
            processorCopy.put(key, Objects.requireNonNull(
                    entry.getValue(), "processor"));
        }
        this.processors = Collections.unmodifiableMap(processorCopy);
    }

    static String normalizeMethod(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException(
                    "Missing payment method");
        }
        String result = raw.trim().toLowerCase(Locale.ROOT);
        if (result.isEmpty()) {
            throw new IllegalArgumentException(
                    "Payment method is blank");
        }
        return result;
    }

    long checkout(CheckoutCommand command) {
        Objects.requireNonNull(command, "command");

        // With Set, do not rely on validator order.
        for (CheckoutValidator validator : validators) {
            validator.validate(command);
        }

        String method = normalizeMethod(command.paymentMethod);
        PaymentProcessor processor = processors.get(method);
        if (processor == null) {
            throw new IllegalArgumentException(
                    "Unsupported payment method: " + method);
        }

        long total = command.subtotalVnd;
        for (PriceRule rule : rules) {
            total = rule.apply(total);
            if (total < 0) {
                throw new IllegalStateException(
                        "Price rule produced a negative amount");
            }
        }

        processor.pay(command.orderId, total);
        return total;
    }
}

public class StrategyCollectionDemo {
    // Duplicate key registration must fail, not silently overwrite.
    static void register(Map<String, PaymentProcessor> registry,
                         String method, PaymentProcessor processor) {
        Objects.requireNonNull(registry, "registry");
        Objects.requireNonNull(processor, "processor");

        String key = CheckoutService.normalizeMethod(method);
        if (registry.putIfAbsent(key, processor) != null) {
            throw new IllegalArgumentException(
                    "Duplicate payment method: " + key);
        }
    }

    public static void main(String[] args) {
        // Composition root: select and WIRE strategies.
        List<PriceRule> priceRules = Arrays.asList(
                new TenPercentDiscount(),
                new FlatServiceFee(10_000));

        Set<CheckoutValidator> checks = new LinkedHashSet<>();
        checks.add(new OrderIdValidator());
        checks.add(new PositiveSubtotalValidator());

        Map<String, PaymentProcessor> methods = new LinkedHashMap<>();
        register(methods, "CARD", new ConsoleCardProcessor());
        register(methods, "bank", new ConsoleBankProcessor());

        CheckoutService service =
                new CheckoutService(priceRules, checks, methods);

        long total = service.checkout(
                new CheckoutCommand("ORDER-42", 200_000, "card"));
        System.out.println("Total: " + total);
    }
}
```

Run with the JDK:

```bash
javac StrategyCollectionDemo.java
java StrategyCollectionDemo
```

Output:

```text
CARD | order=ORDER-42 | amount=190000
Total: 190000
```

The amount is computed strictly in `List` order:

```text
Subtotal 200,000 VND
    |
    v  TenPercentDiscount: 10% off
180,000 VND
    |
    v  FlatServiceFee: add 10,000
190,000 VND
    |
    v  map lookup by "card"
ConsoleCardProcessor.pay(...)
```

If you reverse the order to **add 10,000 first, then discount 10%**, the result is `189,000 VND`. Therefore, changing the order of `PriceRule` instances **changes business behavior**, not merely collection formatting.

### 3.2. What belongs to the root, and what belongs to the service?

**The composition root** is responsible for:

- Creating `TenPercentDiscount`, `FlatServiceFee`, validators, and processors.
- Deciding the order of pricing rules.
- Binding `"card"` to the card processor and `"bank"` to the bank transfer processor.
- Detecting duplicate keys before the application serves requests.

**`CheckoutService`** is responsible for:

- Validating the passed-in collaborators and running checks per contract.
- Applying rules in the configured order.
- Reading the payment method from the request and looking up the matching processor.
- Failing clearly when no processor matches, instead of creating one itself or silently picking the wrong processor.

Note that using a **directly injected `Map`** does not equal a Service Locator. The map has a clear type and business role (`Map<String, PaymentProcessor>`); dependencies are declared in the constructor. A **Service Locator** is when a business class queries arbitrary services through a global container/registry such as `Container.get(SomeType.class)`, hiding true dependencies.

## 4. List: ordered strategy chains and execution policies

**Use `List<Strategy>` when order is part of the contract.** Other examples include:

- Filters checking permissions before recording audit logs.
- Formatter chains transforming data through sequential stages.
- Middleware processing requests in forward order and responses in reverse order.
- Rules that clean, normalize, and then validate data.

If a group of strategies can run only when preceding strategies succeed, clarify the error policy:

| Policy | Behavior | Suitable when |
| --- | --- | --- |
| **Fail-fast** | Stops the pipeline at the rule that throws an exception. | A failure in one step renders subsequent steps meaningless. |
| **Continue and collect errors** | Records the error and tries remaining independent steps. | Steps are independent and do not rely on mutations from a failed step. |
| **Rollback/compensation** | Undoes effects already performed if a later step fails. | The chain performs I/O or side effects and has a designed consistency mechanism. |

Merely using a `List` does not give you transactions or rollback. If strategies mutate external systems, analyze idempotency, side-effect ordering, and failure recovery.

### 4.1. Where must order be determined?

A straightforward choice is for **the root to construct the list in the exact order**:

```java
List<PriceRule> rules = Arrays.asList(
        new TenPercentDiscount(),
        new FlatServiceFee(10_000));
```

If configuring via `priority`, define clearly:

- Does a lower priority run earlier or later?
- If two rules share the same priority, what happens: reject the configuration or use a tie-breaker?
- Can the same implementation appear twice with different configurations?
- Is the order deterministic across environments and restarts?

Never rely on **`HashSet` or `HashMap` iteration order** to drive a pipeline. When using a DI container, how the container orders an injected `List` (by registration order or annotations) may depend on the framework; verify the framework contract rather than guessing.

### 4.2. Duplicates are not automatically removed

`List` allows the same instance or two instances with the same role to appear multiple times. If adding a fee twice is an error, the root must validate the configuration; `List` will not catch it on its own.

Conversely, repeating the same rule class with different parameters can sometimes be intentional. Therefore, do not enforce "every class may appear only once" unless the business rules require it.

## 5. Set: unordered sets of strategies

**Use `Set<Strategy>` when strategies are independent and need no priority order.** The validators in `CheckoutService` are an example. This works when each validator only reads the data it checks and does not depend on another validator mutating the request.

With `Set`, understand **uniqueness** precisely:

```java
Set<CheckoutValidator> validators = new LinkedHashSet<>();
validators.add(new OrderIdValidator());
validators.add(new OrderIdValidator());
```

If `OrderIdValidator` **does not override `equals/hashCode`**, two distinct instances are unequal by default, so both can coexist in the `Set`. When uniqueness by "validation kind" or a `validatorId` is needed, use a business key and check for duplicates during wiring.

`LinkedHashSet` preserves insertion order when iterating, but the `Set` interface **does not guarantee** it. If order is an actual business rule, declare `List` and pass an explicitly ordered list. Avoid writing tests that assert validator A always runs before validator B when the contract is only `Set`.

### 5.1. Choosing fail-fast vs. error aggregation

The runnable example in Section 3 chooses **fail-fast**: the first validator throwing an exception stops validation. With a `Set`, which validator runs first can vary by implementation or configuration, so **do not attach business meaning to whichever error fires first**.

If the UI needs to show **all input errors**, design the validator contract to return a list of violations instead of throwing exceptions:

```java
// Alternative contract example when collecting all errors.
interface CollectingValidator {
    List<String> validate(CheckoutCommand command);
}
```

The coordinator gathers violations and sorts them by code or field before displaying if deterministic output is needed. Do not assume errors are listed in `Set` iteration order.

### 5.2. Configuration duplicates differ from `equals` duplicates

A rule named `fraud-check` could have two distinct instances serving the same role. If business rules allow only one rule with that name, use a **keyed registry**, or convert a list of identified plugins into a `Map` and reject duplicate keys at the composition root. This is a business-layer constraint, not a default property of `Set`.

## 6. Map: looking up a strategy by key

**Use `Map<Key, Strategy>` when there is a reliable key to choose a single implementation.** A common example is a payment method map:

```java
Map<String, PaymentProcessor> processors = new LinkedHashMap<>();
StrategyCollectionDemo.register(processors,
        "card", new ConsoleCardProcessor());
StrategyCollectionDemo.register(processors,
        "bank", new ConsoleBankProcessor());
```

Inside `checkout`, `processors.get(method)` makes the dispatch step explicit. The business class avoids `if (method.equals("card")) new CardProcessor()`.

### 6.1. Key identity and normalization

For `String` keys, define clear rules:

- Is it case-sensitive? In the example, `"CARD"` and `"card"` normalize to `"card"`.
- Is leading/trailing whitespace trimmed?
- Are blank strings and `null` accepted?
- Must keys be checked against an allowlist?
- Can one implementation be registered under multiple keys (aliases)?

`normalizeMethod` in the example uses `Locale.ROOT` to avoid system-locale dependencies when lowercasing. For a fixed set of payment methods, an **enum** like `PaymentMethod.CARD` and `PaymentMethod.BANK` prevents typos better than `String`:

```java
enum PaymentMethod {
    CARD, BANK
}

// Alternative structure illustration:
// Map<PaymentMethod, PaymentProcessor> processors;
```

If keys arrive from JSON, URLs, or forms, the input boundary layer must parse/validate them into trusted values before dispatching. **Never use user-supplied keys to arbitrarily look up infrastructure services** outside the supported payment contract.

### 6.2. Duplicate keys must be caught early

`Map.put(key, value)` silently overwrites an earlier implementation. If the root registers two processors under `"card"`, the application can pick the wrong adapter without warning.

The `register` helper in the example uses `putIfAbsent` and throws `IllegalArgumentException` if the key already exists. This creates **fail-fast configuration**. It assumes registrations run sequentially at bootstrap and all registered values are non-null; if multiple threads register concurrently using `HashMap` or `LinkedHashMap`, separate synchronization is required.

An **already-constructed `Map`** cannot contain two entries for the same key. Therefore, detecting duplicate keys among **initial candidates** must happen **while building the map**; waiting until an already-built `Map` is injected means overwritten entries may already be lost.

### 6.3. Missing key: no silent default selection

When no `PaymentProcessor` matches, the example throws `IllegalArgumentException`. Never automatically route unrecognized payment methods to `"card"` or `"bank"` unless business rules define such a fallback.

In real use cases, the user-facing response can map to a structured error code like `UNSUPPORTED_PAYMENT_METHOD`; display messages and HTTP status codes belong to the presentation layer. Never let a mis-selected processor turn into an unexpected transaction.

## 7. Testing with fakes: order, sets, and key lookup

We can test service logic independently without a real payment gateway or DI container. Save the code below to `StrategyCollectionTest.java` in the same directory as `StrategyCollectionDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

final class RecordingPaymentProcessor implements PaymentProcessor {
    int calls;
    String lastOrderId;
    long lastAmount;

    @Override
    public void pay(String orderId, long amountVnd) {
        calls++;
        lastOrderId = orderId;
        lastAmount = amountVnd;
    }
}

public class StrategyCollectionTest {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<String> ruleCalls = new ArrayList<>();
        List<PriceRule> rules = new ArrayList<>();
        rules.add(current -> {
            ruleCalls.add("discount");
            return current - current / 10;
        });
        rules.add(current -> {
            ruleCalls.add("fee");
            return Math.addExact(current, 10_000);
        });

        int[] checked = {0, 0};
        Set<CheckoutValidator> validators = new HashSet<>();
        validators.add(command -> {
            checked[0]++;
            if (command.orderId == null
                    || command.orderId.trim().isEmpty()) {
                throw new IllegalArgumentException("Missing orderId");
            }
        });
        validators.add(command -> {
            checked[1]++;
            if (command.subtotalVnd <= 0) {
                throw new IllegalArgumentException("Invalid price");
            }
        });

        RecordingPaymentProcessor card = new RecordingPaymentProcessor();
        RecordingPaymentProcessor bank = new RecordingPaymentProcessor();
        Map<String, PaymentProcessor> processors = new LinkedHashMap<>();
        StrategyCollectionDemo.register(processors, "card", card);
        StrategyCollectionDemo.register(processors, "bank", bank);

        CheckoutService service =
                new CheckoutService(rules, validators, processors);

        // Test defensive collection copies: caller clears sources
        // after injection, yet the object graph keeps original config.
        rules.clear();
        validators.clear();
        processors.clear();

        long total = service.checkout(
                new CheckoutCommand("TEST-1", 200_000, "CARD"));
        check(total == 190_000, "Wrong total amount");
        check(ruleCalls.equals(Arrays.asList("discount", "fee")),
                "Did not follow List order");
        check(checked[0] == 1 && checked[1] == 1,
                "Did not run all validators in Set");
        check(card.calls == 1 && bank.calls == 0,
                "Map selected wrong payment processor");
        check("TEST-1".equals(card.lastOrderId)
                && card.lastAmount == 190_000,
                "Fake received wrong payment data");

        // Picking another key must dispatch to another processor.
        service.checkout(new CheckoutCommand("TEST-2", 100_000, "bank"));
        check(card.calls == 1 && bank.calls == 1,
                "Did not dispatch independently by key");

        // Missing key must fail; no silent fallback allowed.
        boolean unknownRejected = false;
        try {
            service.checkout(
                    new CheckoutCommand("TEST-3", 100_000, "unknown"));
        } catch (IllegalArgumentException expected) {
            unknownRejected = true;
        }
        check(unknownRejected, "Did not reject unsupported key");
        check(card.calls == 1 && bank.calls == 1,
                "Called processor despite invalid key");

        // Reject duplicate keys right at the composition root.
        Map<String, PaymentProcessor> registry = new LinkedHashMap<>();
        StrategyCollectionDemo.register(registry, "card", card);
        boolean duplicateRejected = false;
        try {
            StrategyCollectionDemo.register(registry, " CARD ", bank);
        } catch (IllegalArgumentException expected) {
            duplicateRejected = true;
        }
        check(duplicateRejected, "Did not detect duplicate canonical key");

        System.out.println("PASS");
    }
}
```

Compile and run:

```bash
javac StrategyCollectionDemo.java StrategyCollectionTest.java
java StrategyCollectionTest
```

Expected output: `PASS`.

The test verifies four separate behaviors:

1. Rules in `List` execute in order: `discount` then `fee`.
2. Both validators in `Set` are invoked once on valid input, **without asserting which validator runs first**.
3. The `Map` picks the processor matching the key; missing keys do not invoke any processor by mistake.
4. Duplicate key registration is caught at the root, and collections are defensively copied so callers cannot mutate configuration through input references.

**Limitations:** the test checks only coordination among fake dependencies and in-memory data. It does not verify real payment gateway connectivity, retry/idempotency, rollback, concurrency, or payment method authorization.

## 8. Defensive copying does not make components immutable

In `CheckoutService`'s constructor, we copy the `List`, `Set`, and `Map`, and wrap them with `Collections.unmodifiable...`.

This prevents bugs like:

```java
List<PriceRule> rules = new ArrayList<>();
rules.add(new TenPercentDiscount());
CheckoutService service = new CheckoutService(
        rules, validators, processors);

// If CheckoutService kept the caller's List reference directly,
// this call could alter the pipeline serving live requests:
rules.clear();
```

In the illustration above, `validators` and `processors` represent preconfigured collections. With defensive copying in the constructor, `rules.clear()` **does not** alter the list held by the service.

However, this only provides **structural collection immutability**:

- Individual `PriceRule`, `CheckoutValidator`, or `PaymentProcessor` objects inside can still hold mutable state.
- Unmodifiable wrappers do not make a processor safe for concurrent multi-threaded calls.
- Copying the map does not prove processors obey the same contract; adapters, error handling, and config still need tests.
- Copying also does not solve ownership: who creates and who closes a processor holding clients or thread pools?

If strategies must change while the application runs, do not mutate injected collections directly. Design a **registry/configuration snapshot** with explicit replacement rules (such as swapping an entire snapshot safely across threads) and define how replaced implementations are drained and closed.

## 9. Multiple implementations have different scopes and lifecycles

A list, set, or map **only holds references**; it does not manage strategy lifecycles on its own.

For example:

- `TenPercentDiscount` holds no per-request state and can be shared if the implementation has no other mutable state.
- The demo's `ConsoleCardProcessor` only prints to the console, whereas a real processor may hold an HTTP client or pool. Verify thread safety and define who closes the client.
- A validator depending on a specific `CurrentUser` or `RequestContext` may need to be created in **request scope**; do not put an instance from the first request into an app-wide shared `Map`.
- A factory can create a new processor per task, in which case the factory's caller must understand and take responsibility for closing task-owned resources per contract.

### 9.1. Avoid capturing short-lived dependencies in long-lived registries

```java
// Idea to avoid:
// Application singleton holds a PaymentProcessor referencing
// a requestContext from a request that already finished.
Map<String, PaymentProcessor> appMap =
        createMapUsingOneRequestContext(requestContext);
```

This is pseudocode, not a standalone program. The flaw is **lifecycle mismatch**: a shared map holds a dependency valid only for a single request. If a processor needs current-request data, pass that data as parameters to `pay(...)` or create the graph/processor in the matching scope.

### 9.2. Does the registry own resources?

The composition root creates processors and injects them into `CheckoutService`. The service typically **borrows** those processors without closing them automatically. If a processor owns an HTTP client or connection pool, the root or an appropriate lifecycle manager should close resources after stopping new work and letting active tasks finish.

The same processor instance might be registered under multiple keys. If the root is responsible for closing, avoid closing the same instance twice across both keys. Iterating `map.values()` and calling `close()` on every entry does not automatically guard against aliases or duplicate instances.

### 9.3. Do not query a global container for strategies during requests

If strategies are registered in a DI container, bootstrap/configuration code can collect them and assemble the required collections. Business code should see `List<PriceRule>`, `Set<CheckoutValidator>`, or `Map<PaymentMethod, PaymentProcessor>`, without knowing the container's overall structure.

Frameworks differ on auto-collection, `List` ordering, `Map` keys, and scoping. When moving from plain Java to a container, verify explicitly:

1. Which implementations are included in the collection?
2. Where do `Map` keys come from: bean names, qualifiers, annotations, or configuration?
3. When is the collection built; if multiple implementations exist, what is the order?
4. Is each implementation's scope compatible with where the collection is stored?
5. When and by whom are each implementation's resources closed?

A container can reduce wiring boilerplate, but **cannot automatically determine business selection rules**.

## 10. When not to inject a collection of strategies

Having two implementations does not automatically call for a `List`, `Set`, or `Map`.

- If a feature only ever needs **one** fixed `PaymentProcessor` for the whole application, injecting a single interface directly is simpler.
- If a strategy is selected using **complex rules** (by region, time, limits, permissions, service health), it is often better to inject a `PaymentProcessorSelector`/resolver with a clear contract rather than scattering selection conditions in the service.
- If implementations need **per-task parameters** when created, inject a factory instead of creating all instances at startup.
- If the number of rules is small and never changes independently, a single straightforward implementation is sometimes clearer than introducing many classes/interfaces.
- If a collection turns into a list of every service in the application, that is a **disguised Service Locator**. Narrow it to a single business role like `PriceRule`; never inject `Map<String, Object>` so callers can pull arbitrary services.

**Criterion:** a collection should represent collaborators sharing **the same contract role**, with transparent business semantics for iterating or selecting from it.

## 11. Design process for collection injection

When refactoring a chain of `if/else` statements or inline adapter creation to DI:

1. **Identify the shared role:** every implementation must genuinely satisfy a stable contract (`PriceRule`, `CheckoutValidator`, `PaymentProcessor`).
2. **Define the selection rule:** run all strategies in order, run all strategies unordered, or pick one by key?
3. **Choose the data structure:** `List`, `Set`, or `Map` according to the defined semantics; avoid relying on implicit iteration order of other collections.
4. **Wire at the composition root:** instantiate implementations, assign order/keys, check duplicates and required dependencies; never instantiate adapters in the service.
5. **Validate and freeze configuration:** fail fast on `null`, invalid keys, duplicate roles, or missing required implementations; consider defensive copies.
6. **Verify scope and lifecycle:** ensure strategies are shared within valid scopes, have resource ownership, and are concurrency-safe if needed.
7. **Write tests at multiple levels:** unit-test ordering, dispatch, and filters with fakes; integration-test adapters and root wiring; test concurrency/lifecycle when serving parallel requests.
8. **Adopt a DI container only later:** use auto-collection/qualifiers when they meaningfully cut wiring boilerplate while keeping contracts and selection explicit.

## 12. Practice exercises

**Context:** a file-processing system has these steps:

- Run multiple independent `FileValidator` instances.
- Apply `FileTransformer` instances in order: normalize name, convert encoding, then compress.
- Select a `FileExporter` by target format `"s3"`, `"local"`, `"ftp"`.

Complete the following:

1. Propose three contracts and decide whether to use `List`, `Set`, or `Map` for each group. Explain why.
2. Write the `FileProcessingService(...)` constructor accepting the needed collections, checking for `null`, invalid values, and copying collection structures where appropriate.
3. At the composition root, build the ordered transformer list and an exporter registry. Add duplicate-key detection, including cases like `"S3"` and `" s3 "`.
4. Use fakes to test the order of the three transformers, that all validators run without depending on order, and that only the keyed exporter is called.
5. Propose how to aggregate **all** validation errors for the user without depending on `Set` iteration order.
6. Suppose the FTP exporter holds its own connection and must be closed: who owns it and when is calling `close()` allowed?
7. Suppose two requests export files concurrently: which components must be thread-safe, and should a singleton exporter store file content or request context in fields?
8. If exporter selection rules depend on file type, permissions, and size, consider when an `ExporterSelector` is better than a direct map lookup.

**Self-check hints:** independent validators can be modeled as a `Set`, provided uniqueness and error aggregation are defined; transformers form an ordered pipeline suited for `List`; keyed exporters suit a `Map`. The composition root creates/registers components and catches configuration errors. Fake tests verify coordination, while real exports need integration tests, idempotency, and concrete resource rules.

**Key takeaway:** Injecting `List<Strategy>`, `Set<Strategy>`, or `Map<Key, Strategy>` extends constructor injection to handle **multiple implementations sharing a role**. Choose the collection by **selection semantics**: sequence, independent set, or keyed lookup. Place implementation selection and configuration at the composition root; keep business orchestration explicit, verify it in plain Java, and manage scope, lifecycle, and configuration errors before leaning on a DI container.
