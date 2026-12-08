# Wiring Decorators and Strategy Lists with Explicit Order

In **Dependency Injection (DI)**, passing dependencies through a constructor separates usage from object creation. However, when a use case has **multiple strategies** and needs to **wrap additional behavior with decorators**, the critical questions are not only "which interface do I inject?" but also:

- In **what order** are strategies evaluated?
- Do we **pick the first matching strategy**, or run **all strategies**?
- Does a decorator sit **outside or inside** another layer?
- Who decides the order, and how can it be tested?
- Does the wiring retain the same meaning when moving from **plain Java** to a **DI container**?

This practice exercise focuses on **explicit and observable ordered wiring**. We will use Java 17, constructor injection, and a **composition root** to build a decorator chain wrapping an ordered strategy selector. Then we will write tests with fakes, intentionally change the order to observe behavior differences, and analyze trade-offs around scope, determinism, and lifecycle.

> **Goal:** never let accidental classpath scanning order, bean registration order, or map iteration order decide business behavior. Ordering must live in an explicit configuration or structure, be validated, and be protected by tests.

## 1. Distinguishing Two Kinds of Order

We have a shipping quote system with three policies:

1. **EXPRESS:** used for shipments requesting express delivery.
2. **REMOTE:** used for shipments to remote zones when no higher-priority rule applies.
3. **STANDARD:** default fallback rule for all remaining shipments.

A shipment that is both remote and express **matches both EXPRESS and REMOTE**. If we select the *first matching strategy* (*first match wins*), the order is a **business rule**:

```text
Strategy list, from highest priority to lowest:

  [0] EXPRESS  ─ supports(express == true)
  [1] REMOTE   ─ supports(zone == REMOTE)
  [2] STANDARD ─ supports(any shipment)

             Shipment
                │
                ▼
         EXPRESS supports?
             │     │
          yes│     └─no──► REMOTE supports?
             ▼                     │       │
       compute EXPRESS            yes      └─no──► STANDARD
                                   ▼                  │
                              compute REMOTE          ▼
                                                   compute
                                                   STANDARD
```

Here, **STANDARD is a catch-all and must be last**. Placing it first causes every shipment to use STANDARD; the two strategies after it become dead code.

The second kind of order lives in the **decorator chain**. Suppose we want to add a fixed 2,000 VND handling fee and log the amount the customer actually sees.

```text
Trace(HandlingFee(FirstMatchEngine(strategies)))
  │          │
  │          └── adds 2,000 VND to the quote
  └── records the amount including the handling fee
```

If switched to `HandlingFee(Trace(FirstMatchEngine(...)))`, the **returned total can still be the same**, but the Trace decorator's log **excludes the handling fee**. That is an observable behavioral difference.

| Kind of Order | What It Decides | Consequence if Changed |
|---|---|---|
| Strategy list | Which rule is tried first? | Can select a different implementation and compute a different price |
| Decorator nesting | At which layer does wrapping occur? | Logs, metrics, retries, validation, and results can change |
| Lifecycle order | Which consumer stops before its dependency? | Can use an already-closed resource if shutdown order is wrong |

This lesson practices mainly the **first two**; the third arises when examining the composition root's responsibilities.

## 2. Defining Contracts Before Wiring the Graph

We separate **choosing an algorithm** from **wrapping behavior**.

Strategy contract:

```java
interface RateStrategy {
    String id();
    boolean supports(Shipment shipment);
    long calculate(Shipment shipment);
}
```

`supports(...)` decides whether the strategy applies; `calculate(...)` returns the fee for the chosen strategy. `id()` helps with logging, testing, and detecting duplicate registrations.

Use-case contract for quoting:

```java
interface QuoteService {
    Quote quote(Shipment shipment);
}
```

The strategy selector `FirstMatchQuoteService` **implements `QuoteService`**. Decorators also **implement `QuoteService`**, so one service can wrap another without changing the caller's API.

```text
                  QuoteService
                       ▲
       ┌───────────────┼─────────────────┐
       │               │                 │
FirstMatchQuoteService │            TraceDecorator
                       │                 │
                 HandlingFeeDecorator ───┘
                       │            each decorator
                       │            holds a delegate:
                       └──────────► QuoteService
```

Key insight: **A decorator shares the same contract as the object it wraps.** A strategy is the contract of a **selectable algorithm**. The two patterns solve different problems; both use constructor injection, but they do not substitute for each other.

### Setting Invariants for the Exercise

| Invariant | Verification Rule |
|---|---|
| Ordered strategy list | Built via `List.of(...)` in explicit priority order |
| Non-empty list | Selector constructor rejects an empty list |
| Unique strategy IDs | Constructor rejects blank/duplicate IDs |
| Only one strategy calculates | Stops immediately after the first `supports(...)` returning `true` |
| No matching rule | Throws an explicit error instead of picking a silent default |
| Non-negative price | `Quote` contract enforces invariant |
| Non-negative handling fee | Decorator constructor validates value |
| Trace observes final amount | Trace is placed **outside** HandlingFee |
| Request data not in singleton | `Shipment` is passed per `quote(...)` call |
| Composition root decides order | No arbitrary `new` or registry lookups inside business callers |

These are acceptance criteria convertible into tests, not just a neat diagram.

## 3. Why Use `List` Instead of an Unordered Collection?

The selector's constructor signature is:

```java
FirstMatchQuoteService(List<RateStrategy> strategies)
```

Here `List` serves to **carry priority order**. Order is part of the contract.

- `List.of(express, remote, standard)` expresses order clearly and cannot be mutated after creation.
- `List.copyOf(input)` captures a snapshot so callers cannot alter order behind the service's back.
- Do not pull a priority-sensitive collection from a `HashSet` or `HashMap.values()` and assume stable ordering.
- `LinkedHashMap` preserves insertion order, but when the domain rule is *try sequentially*, `List` expresses the intent more clearly; a map fits better for **exact-key lookup** rather than priority fallback.
- If configuration comes from YAML/JSON/database, the composition root must **parse, sort by an explicit priority field, check for conflicts**, and then construct the `List`.

A DI container can inject a collection of beans, yet **default ordering should not be treated as a business rule**. When relying on framework ordering (priority/order/qualifier), verify the version, sorting contract, and tie-handling; add a composition test proving the final order.

## 4. Complete Java 17 Example

We will assemble the following graph:

```text
Composition root
   │
   ├── new ExpressRate()
   ├── new RemoteRate()
   ├── new StandardRate()
   │
   └── new FirstMatchQuoteService(
              List.of(express, remote, standard)
          )
                   │
                   ▼
          HandlingFeeDecorator(+2,000 VND)
                   │
                   ▼
             TraceDecorator(events)
                   │
                   ▼
              Caller / main
```

To read this diagram accurately, the decorator arrows show **inside-out assembly order**: the root creates the engine first, wraps with fee, then wraps with trace. At runtime, calls enter trace first, then fee, then engine.

Save **all** of the code below as `OrderedCompositionDemo.java`, running on JDK 17 or later.

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class OrderedCompositionDemo {

    enum Zone {
        LOCAL, REMOTE
    }

    // Per-request data: never stored in a shared service.
    record Shipment(
            String orderId, Zone zone,
            int weightKg, boolean express) {
        Shipment {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException(
                    "orderId must not be blank");
            }
            Objects.requireNonNull(zone, "zone");
            if (weightKg <= 0) {
                throw new IllegalArgumentException(
                    "weightKg must be positive");
            }
        }
    }

    // Keeps the winning strategy ID to make selection easy to verify.
    record Quote(String selectedStrategy, long amountVnd) {
        Quote {
            if (selectedStrategy == null
                    || selectedStrategy.isBlank()) {
                throw new IllegalArgumentException(
                    "selectedStrategy must not be blank");
            }
            if (amountVnd < 0) {
                throw new IllegalArgumentException(
                    "amountVnd must not be negative");
            }
        }
    }

    interface RateStrategy {
        String id();
        boolean supports(Shipment shipment);
        long calculate(Shipment shipment);
    }

    static final class ExpressRate implements RateStrategy {
        @Override
        public String id() {
            return "EXPRESS";
        }

        @Override
        public boolean supports(Shipment shipment) {
            return shipment.express();
        }

        @Override
        public long calculate(Shipment shipment) {
            return Math.addExact(
                30_000L,
                Math.multiplyExact(
                    shipment.weightKg(), 7_000L));
        }
    }

    static final class RemoteRate implements RateStrategy {
        @Override
        public String id() {
            return "REMOTE";
        }

        @Override
        public boolean supports(Shipment shipment) {
            return shipment.zone() == Zone.REMOTE;
        }

        @Override
        public long calculate(Shipment shipment) {
            return Math.addExact(
                20_000L,
                Math.multiplyExact(
                    shipment.weightKg(), 4_000L));
        }
    }

    static final class StandardRate implements RateStrategy {
        @Override
        public String id() {
            return "STANDARD";
        }

        @Override
        public boolean supports(Shipment shipment) {
            return true; // catch-all: composition root must place last.
        }

        @Override
        public long calculate(Shipment shipment) {
            return Math.addExact(
                10_000L,
                Math.multiplyExact(
                    shipment.weightKg(), 2_000L));
        }
    }

    interface QuoteService {
        Quote quote(Shipment shipment);
    }

    // Picks strictly the first matching strategy, does not run all.
    static final class FirstMatchQuoteService implements QuoteService {
        private final List<RateStrategy> strategies;

        FirstMatchQuoteService(List<RateStrategy> strategies) {
            Objects.requireNonNull(strategies, "strategies");
            if (strategies.isEmpty()) {
                throw new IllegalArgumentException(
                    "At least one strategy is required");
            }

            // Immutable snapshot so callers cannot change ordering.
            this.strategies = List.copyOf(strategies);

            Set<String> ids = new HashSet<>();
            for (RateStrategy strategy : this.strategies) {
                String id = strategy.id();
                if (id == null || id.isBlank()) {
                    throw new IllegalArgumentException(
                        "Strategy id must not be blank");
                }
                if (!ids.add(id)) {
                    throw new IllegalArgumentException(
                        "Duplicate strategy id: " + id);
                }
            }
        }

        @Override
        public Quote quote(Shipment shipment) {
            Objects.requireNonNull(shipment, "shipment");

            for (RateStrategy strategy : strategies) {
                if (strategy.supports(shipment)) {
                    long amount = strategy.calculate(shipment);
                    return new Quote(strategy.id(), amount);
                }
            }

            throw new IllegalStateException(
                "No rate strategy matches " + shipment.orderId());
        }
    }

    // Decorator 1: adds a fixed handling fee.
    static final class HandlingFeeDecorator implements QuoteService {
        private final QuoteService delegate;
        private final long feeVnd;

        HandlingFeeDecorator(QuoteService delegate, long feeVnd) {
            this.delegate = Objects.requireNonNull(
                delegate, "delegate");
            if (feeVnd < 0) {
                throw new IllegalArgumentException(
                    "feeVnd must not be negative");
            }
            this.feeVnd = feeVnd;
        }

        @Override
        public Quote quote(Shipment shipment) {
            Quote base = delegate.quote(shipment);
            return new Quote(
                base.selectedStrategy(),
                Math.addExact(base.amountVnd(), feeVnd));
        }
    }

    // Decorator 2: records the execution trace without changing price.
    static final class TraceDecorator implements QuoteService {
        private final QuoteService delegate;
        private final List<String> events;

        TraceDecorator(
                QuoteService delegate, List<String> events) {
            this.delegate = Objects.requireNonNull(
                delegate, "delegate");
            this.events = Objects.requireNonNull(
                events, "events");
        }

        @Override
        public Quote quote(Shipment shipment) {
            Objects.requireNonNull(shipment, "shipment");
            events.add("enter " + shipment.orderId());

            try {
                Quote result = delegate.quote(shipment);
                events.add("success "
                    + result.selectedStrategy() + " "
                    + result.amountVnd());
                return result;

            } catch (RuntimeException failure) {
                events.add(
                    "failure " + failure.getClass().getSimpleName());
                throw failure; // Do not turn errors into fake quotes.
            }
        }
    }

    // Composition root: decides both the list and wrapping order.
    static QuoteService compose(List<String> events) {
        List<RateStrategy> strategies = List.of(
            new ExpressRate(),
            new RemoteRate(),
            new StandardRate()
        );

        QuoteService firstMatch =
            new FirstMatchQuoteService(strategies);

        QuoteService withFee =
            new HandlingFeeDecorator(firstMatch, 2_000L);

        return new TraceDecorator(withFee, events);
    }

    public static void main(String[] args) {
        List<String> events = new ArrayList<>();
        QuoteService quotes = compose(events);

        System.out.println(quotes.quote(
            new Shipment("A", Zone.REMOTE, 2, true)));

        System.out.println(quotes.quote(
            new Shipment("B", Zone.REMOTE, 2, false)));

        System.out.println(quotes.quote(
            new Shipment("C", Zone.LOCAL, 2, false)));

        events.forEach(System.out::println);
    }
}
```

Compile and run:

```bash
javac OrderedCompositionDemo.java
java OrderedCompositionDemo
```

Expected output:

```text
Quote[selectedStrategy=EXPRESS, amountVnd=46000]
Quote[selectedStrategy=REMOTE, amountVnd=30000]
Quote[selectedStrategy=STANDARD, amountVnd=16000]
enter A
success EXPRESS 46000
enter B
success REMOTE 30000
enter C
success STANDARD 16000
```

Calculations:

| Order | Condition | Winning Strategy | Base Rate | Handling Fee | Result |
|---|---|---|---:|---:|---:|
| A | REMOTE and express | EXPRESS due to higher priority | 44,000 | 2,000 | 46,000 VND |
| B | REMOTE, not express | REMOTE | 28,000 | 2,000 | 30,000 VND |
| C | LOCAL, not express | STANDARD | 14,000 | 2,000 | 16,000 VND |

In the example, money uses integer VND `long`s, with `Math.addExact` and `Math.multiplyExact` to catch overflow. Real monetary systems need appropriate rounding, tax, and limit policies.

## 5. Reading the Graph and Calls in the Right Direction

When **building the graph**, the composition root works from the innermost component outward:

```text
Construction steps:

  strategies
      ↓
  FirstMatchQuoteService
      ↓
  HandlingFeeDecorator
      ↓
  TraceDecorator  ← object given to caller
```

When **processing a request**, calls travel from the outside in and return results in the reverse direction:

```text
                       quote(shipment)
                            │
                            ▼
                 TraceDecorator.enter
                            │
                            ▼
                 HandlingFeeDecorator
                            │
                            ▼
                  FirstMatchQuoteService
                            │
                            ▼
                  first supporting strategy
                            │
                      compute base rate
                            │
                            ▼
                     add handling fee
                            │
                            ▼
               TraceDecorator.success
                            │
                            ▼
                   return final Quote
```

That is why writing:

```java
QuoteService quoteService = new TraceDecorator(
    new HandlingFeeDecorator(
        new FirstMatchQuoteService(strategies),
        2_000L
    ),
    events
);
```

can become hard to read as the number of decorators grows. Creating local variables `firstMatch`, `withFee`, and `traced` as in `compose(...)` is usually easier to review.

An important point: decorators are **not a list of independent handlers**. They **nest** around a delegate, whereas the `RateStrategy` list is a **selection set** inside. Confusing the two structures often leads learners to assume each strategy is a decorator or that all strategies add to the fee.

## 6. What Does Changing the Order of Strategies Do?

Try changing `compose(...)` to:

```java
List<RateStrategy> strategies = List.of(
    new StandardRate(),
    new ExpressRate(),
    new RemoteRate()
);
```

Because `StandardRate.supports(...)` always returns `true`, **every request is matched by STANDARD**. EXPRESS and REMOTE never get a chance to run.

If you only swap EXPRESS and REMOTE:

```java
List<RateStrategy> strategies = List.of(
    new RemoteRate(),
    new ExpressRate(),
    new StandardRate()
);
```

Order A, which is both express and REMOTE, will pick **REMOTE** instead of EXPRESS. The rate before the handling fee drops from 44,000 to 28,000 VND.

This is neither a syntax error nor a compiler error. Both wirings produce a type-valid Java graph, yet **different business semantics**. Therefore, ordering must be declared visibly in the composition root and protected by tests.

### Should You Automatically Sort by a Priority Number?

You can, if there are many strategies or they come from plugins:

```java
record RuleRegistration(
    int priority,
    RateStrategy strategy
) {}
```

The composition root can sort `List<RuleRegistration>` by `priority` and then build the strategy list. When doing so, specify clearly:

- Does a **smaller or larger** number mean higher priority?
- Are **two rules with the same priority** allowed? If so, what is the tie-breaker?
- How is the catch-all guaranteed to be last?
- Are strategy IDs unique?
- Are there tests covering configuration edits or plugin additions?

For the three strategies in this exercise, declaring the order directly with `List.of(...)` is **simpler** than a registry or ordering annotation. Do not build a dynamic priority system before requirements demand it.

## 7. What Does Changing Decorator Order Do?

Current graph:

```java
QuoteService service = new TraceDecorator(
    new HandlingFeeDecorator(firstMatch, 2_000L),
    events
);
```

Trace is the **outermost** layer. Therefore, the success log records the amount after adding the handling fee.

If changed to:

```java
QuoteService service = new HandlingFeeDecorator(
    new TraceDecorator(firstMatch, events),
    2_000L
);
```

The price returned to the caller is still base price + 2,000 VND, but Trace sits **inside** the fee decorator. It logs the base rate before the fee:

| Wiring | Price Returned to Caller for C | Trace Entry |
|---|---:|---|
| `Trace(Fee(Core))` | 16,000 VND | `success STANDARD 16000` |
| `Fee(Trace(Core))` | 16,000 VND | `success STANDARD 14000` |

In our business problem, the log is designed to capture the **final amount the customer sees**, so `Trace(Fee(Core))` is the right placement. If the goal were recording base rates for rule analysis, the other order could make sense — provided metrics/log names and contracts match.

Other wrapper chains have bigger consequences:

```text
Metrics(Retry(RemoteClient))
Retry(Metrics(RemoteClient))
```

The first typically counts **one logical operation** (across multiple attempts); the second can count **every remote call**. When retrying operations with side effects, you must define time bounds, idempotency, and error policies. **Do not reorder wrappers just to make code look neater.**

### Return Order and Error-Handling Order

A decorator can execute logic **before**, **after**, or **in `finally`** around calling its delegate. Consequently:

- On entry, the outermost decorator runs its *before* logic first.
- On normal return, the innermost decorator runs its *after* logic first.
- On exceptions, `catch` and `finally` blocks unwind according to nesting.
- A decorator that catches an error and returns a fallback can change whether outer decorators observe "success" or "failure."

In this lesson, `TraceDecorator` only catches `RuntimeException` to log a failure entry and **rethrows the exact same exception**. It does not invent a fallback price. `HandlingFeeDecorator` only adds its fee if the delegate returned a valid `Quote`. Responsibilities stay clean and testable.

## 8. Testing with Fakes: Verifying Order and Short-Circuiting

Do not test only the final price. Two different strategies could accidentally compute the same price, or both could be invoked while only one result is kept. We must verify **probe order**, **calculation count**, **short-circuiting**, and **the trace decorator**.

Save `OrderedCompositionCheck.java` next to the demo file:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

public final class OrderedCompositionCheck {

    // Fake strategy that records both supports() and calculate().
    static final class RecordingStrategy
            implements OrderedCompositionDemo.RateStrategy {

        private final String id;
        private final Predicate<OrderedCompositionDemo.Shipment> matcher;
        private final long amount;
        private final List<String> events;

        RecordingStrategy(
                String id,
                Predicate<OrderedCompositionDemo.Shipment> matcher,
                long amount,
                List<String> events) {
            this.id = id;
            this.matcher = matcher;
            this.amount = amount;
            this.events = events;
        }

        @Override
        public String id() {
            return id;
        }

        @Override
        public boolean supports(OrderedCompositionDemo.Shipment s) {
            events.add("supports:" + id);
            return matcher.test(s);
        }

        @Override
        public long calculate(OrderedCompositionDemo.Shipment s) {
            events.add("calculate:" + id);
            return amount;
        }
    }

    private static void expect(
            List<String> actual, List<String> expected) {
        if (!actual.equals(expected)) {
            throw new AssertionError(
                "Expected " + expected + ", got " + actual);
        }
    }

    public static void main(String[] args) {
        List<String> checks = new ArrayList<>();

        var express = new RecordingStrategy(
            "EXPRESS", OrderedCompositionDemo.Shipment::express,
            100L, checks);

        var remote = new RecordingStrategy(
            "REMOTE",
            s -> s.zone() == OrderedCompositionDemo.Zone.REMOTE,
            200L, checks);

        var standard = new RecordingStrategy(
            "STANDARD", s -> true, 300L, checks);

        var engine = new OrderedCompositionDemo.FirstMatchQuoteService(
            List.of(express, remote, standard));

        var both = new OrderedCompositionDemo.Shipment(
            "A", OrderedCompositionDemo.Zone.REMOTE, 2, true);

        // 1. Matches both EXPRESS and REMOTE: first rule wins.
        var first = engine.quote(both);

        if (!"EXPRESS".equals(first.selectedStrategy())
                || first.amountVnd() != 100L) {
            throw new AssertionError("Wrong first-match selection");
        }
        expect(checks, List.of(
            "supports:EXPRESS", "calculate:EXPRESS"));

        // 2. EXPRESS does not match; REMOTE is tried next.
        checks.clear();
        engine.quote(new OrderedCompositionDemo.Shipment(
            "B", OrderedCompositionDemo.Zone.REMOTE, 2, false));

        expect(checks, List.of(
            "supports:EXPRESS",
            "supports:REMOTE",
            "calculate:REMOTE"));

        // 3. Only STANDARD matches.
        checks.clear();
        engine.quote(new OrderedCompositionDemo.Shipment(
            "C", OrderedCompositionDemo.Zone.LOCAL, 2, false));

        expect(checks, List.of(
            "supports:EXPRESS",
            "supports:REMOTE",
            "supports:STANDARD",
            "calculate:STANDARD"));

        // 4. Verify real composition and post-decorator price.
        List<String> trace = new ArrayList<>();
        var app = OrderedCompositionDemo.compose(trace);

        var quote = app.quote(both);
        if (!"EXPRESS".equals(quote.selectedStrategy())
                || quote.amountVnd() != 46_000L) {
            throw new AssertionError("Wrong composed result");
        }
        expect(trace, List.of(
            "enter A", "success EXPRESS 46000"));

        // 5. Swap decorator order: same price, different trace.
        List<String> insideTrace = new ArrayList<>();
        var traceInsideFee =
            new OrderedCompositionDemo.HandlingFeeDecorator(
                new OrderedCompositionDemo.TraceDecorator(
                    new OrderedCompositionDemo.FirstMatchQuoteService(
                        List.of(new RecordingStrategy(
                            "ONLY", s -> true, 100L,
                            new ArrayList<>()))),
                    insideTrace),
                2_000L);

        var finalQuote = traceInsideFee.quote(both);

        if (finalQuote.amountVnd() != 2_100L) {
            throw new AssertionError("Fee was not added");
        }
        expect(insideTrace, List.of(
            "enter A", "success ONLY 100"));

        // 6. No matching rule: fail explicitly, log failure.
        List<String> noMatchTrace = new ArrayList<>();
        var noMatch = new OrderedCompositionDemo.TraceDecorator(
            new OrderedCompositionDemo.FirstMatchQuoteService(
                List.of(new RecordingStrategy(
                    "NEVER", s -> false, 1L,
                    new ArrayList<>()))),
            noMatchTrace);

        boolean rejected = false;
        try {
            noMatch.quote(both);
        } catch (IllegalStateException expected) {
            rejected = expected.getMessage()
                .contains("No rate strategy");
        }

        if (!rejected) {
            throw new AssertionError("No-match was not rejected");
        }
        expect(noMatchTrace, List.of(
            "enter A", "failure IllegalStateException"));

        // 7. Duplicate IDs in config must be caught at wiring time.
        boolean duplicatesRejected = false;
        try {
            new OrderedCompositionDemo.FirstMatchQuoteService(
                List.of(
                    new RecordingStrategy(
                        "SAME", s -> true, 1L, new ArrayList<>()),
                    new RecordingStrategy(
                        "SAME", s -> false, 2L, new ArrayList<>())
                ));
        } catch (IllegalArgumentException expected) {
            duplicatesRejected = true;
        }
        if (!duplicatesRejected) {
            throw new AssertionError(
                "Duplicate strategy IDs were accepted");
        }

        System.out.println("PASS");
    }
}
```

Run:

```bash
javac OrderedCompositionDemo.java OrderedCompositionCheck.java
java OrderedCompositionCheck
```

Expected output:

```text
PASS
```

### What the Tests Actually Prove

| Test Branch | Verified Behavior |
|---|---|
| A matches two rules | EXPRESS is tried first; REMOTE is not called |
| B matches only REMOTE | Engine tries EXPRESS, then REMOTE, and stops |
| C matches only STANDARD | STANDARD is evaluated after the two higher-priority strategies |
| Real composition | 2,000 fee is added; Trace sees the final amount |
| Swapped wrapper order | Final price matches, yet observed log differs |
| No rule matches | Throws error rather than silently picking a default |
| Duplicate ID | Config mistake is caught in the engine constructor |

These are **unit tests for orchestration policy and composition**. In applications with HTTP clients or databases, add integration tests for the corresponding strategies and verify resource lifecycles. Fakes prove call ordering, not that actual shipping policies match customer contracts.

## 9. "Pick One" vs. "Run All"

The same `List<Strategy>` can carry different semantics. Before writing the loop, state explicitly:

| Model | Meaning | When to Stop? | Example |
|---|---|---|---|
| **First match wins** | Select the highest-priority matching strategy | As soon as a matching rule is found | Shipping rate calculation |
| **All applicable** | Run every applicable rule | After checking all, or fail-fast policy | Multiple independent checks |
| **Pipeline** | Each step receives the previous step's output | End of pipeline or on step failure | Normalize → validate → transform |
| **Chain of Responsibility** | Each handler can handle or forward | When a handler handles or chain ends | Request routing |
| **Best score** | Score candidates and pick the best option | After evaluating all candidates | Optimization algorithm choice |

In our main example, **never call `calculate(...)` on every strategy and then pick the last result**. We must stop as soon as a `supports(...)` returns `true`.

For a validation system, the requirement may differ: run all validators to return a **full list of errors**. The list is still ordered, yet the engine must aggregate results; **do not reuse a first-match engine just because it accepts a `List`**.

## 10. What Is the Composition Root Responsible For?

Order and ownership belong at the **composition root**:

```java
List<RateStrategy> strategies = List.of(
    new ExpressRate(),
    new RemoteRate(),
    new StandardRate()
);

QuoteService core = new FirstMatchQuoteService(strategies);
QuoteService withFee = new HandlingFeeDecorator(core, 2_000L);
QuoteService traced = new TraceDecorator(withFee, events);
```

This code is the "map" of the graph. Changing order, adding a strategy, or wrapping a new decorator are changes reviewable at one boundary.

Key principles:

1. **The service does not instantiate strategies.** It receives the list via its constructor.
2. **Decorators do not look up delegates from a global container.** They receive a concrete `QuoteService`.
3. **Callers do not configure steps inside the graph.** They just call `quote(shipment)`.
4. **The list is snapshotted** when creating the engine, preventing callers from mutating priority between requests.
5. **Do not add a generic Registry** just to wire three strategies.
6. **Keep appropriate scopes:** stateless strategies can be shared, while per-request data travels through method arguments.

Ordering rules can be verified with **composition tests** as in Section 8 and, for complex configurations, validated before opening a listener for work.

### When Does a Container Fit?

If a large application has dozens of strategies registered across modules, a DI container can help discover, instantiate, and inject collections. Still, you must **explicitly** define how implementations are ordered and chosen:

- Which registrations/qualifiers are selected?
- Do ordering annotations/fields have clear comparison rules?
- Are duplicate priorities possible?
- Can profiles or modules omit a strategy?
- In what order are decorators assembled?
- Which beans are singleton, request-scoped, or transient?
- Which beans does the container close on shutdown, and under what contract?

"The container started" does not guarantee plugin/registration order matches business priority. **Tests on the composed graph** remain necessary.

## 11. Scope, Thread Safety, and Lifecycle in a Wrapper Chain

In the example, `ExpressRate`, `RemoteRate`, and `StandardRate` hold no mutable state. `FirstMatchQuoteService` stores an immutable list, and `HandlingFeeDecorator` stores a fixed number. These components can be shared across the demo graph.

`TraceDecorator`, however, writes to a caller-created `ArrayList`. That choice is **strictly for sequential demos**. If multiple threads call the service concurrently, appending to an unsynchronized `ArrayList` can corrupt state and drop events. Production should use a concurrency-safe logger/metrics sink while avoiding sensitive data or unnecessary IDs in logs.

If a decorator opens a closeable resource, distinguish:

| Situation | Who Owns It? | When to Close? |
|---|---|---|
| Pure computation policy | No close needed | JVM reclaims memory |
| Shared HTTP client inside a strategy | Application root/container per registration | After consumers stop using it |
| Per-request session opened by a strategy | Request scope or caller given factory | At end of request/transaction |
| Shared metrics sink | Root or lifecycle manager | After dependent components stop |
| Executor running decorator callbacks | Owner that created the executor | On shutdown with proper stop/drain |

**Injecting an `AutoCloseable` into a decorator does not grant permission to close it.** If a shared client is injected into three strategies, one strategy must not call `close()` on it after every calculation. Conversely, a short-lived session opened from a factory per call should be closed with `try-with-resources` per the factory's contract.

For a graph with resources:

```text
Create: ClientPool → RateStrategy → FirstMatchEngine → Decorators
Close:  Decorators/consumers stop → RateStrategy stops → ClientPool.close()
```

In asynchronous systems, you must also stop admitting new requests and await in-flight work before closing the pool. Close order cannot be deduced solely from wrapper counts; it depends on **usage and ownership relationships**.

## 12. Common Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Putting catch-all strategy first | Remaining rules are never chosen | Put catch-all last, add overlap tests |
| Iterating `HashMap.values()` as priority order | Contract order is not guaranteed | Use `List` or sort by priority with tie-breaker |
| Testing only final price, not call counts | Extra strategies may be called silently | Use fakes recording `supports` and `calculate` |
| Running every strategy and picking the last result | Violates first-match semantics | Stop at the first match |
| Putting Trace inside Fee while calling log "final price" | Misleading metrics/logs | Wrap Trace outside Fee or rename metric |
| Relying on class/bean names for order | Hidden configuration dependency, fragile | Business order must be declared explicitly |
| Strategy calls `new` HTTP client per quote without ownership | Wastes connections, leaks | Inject appropriate client or factory |
| Singleton decorator holds `currentShipment` | Cross-request data leakage | Pass `Shipment` via method parameter |
| Decorator catches all exceptions and returns 0 | Hides business and integration failures | Handle only governed errors; rethrow failures |
| Container auto-discovers rules without validation | Missing or duplicate rules | Validate IDs, coverage, priorities, and graph |
| Using decorators to perform algorithm selection | Mixes two distinct responsibilities | Selector/engine picks; decorator wraps |
| Stacking wrappers without knowing which layer emits metrics | Hard to interpret numbers | Draw chain outside-in and test it |

## 13. Extension Exercises with Acceptance Criteria

### Exercise 1 — Change Priority and Predict the Price

Change the order in `compose(...)` to REMOTE, EXPRESS, STANDARD. For Order A (both remote and express), predict `selectedStrategy` and `amountVnd` after the handling fee.

**Answer:** REMOTE; 28,000 + 2,000 = **30,000 VND**. Explanation rests on which `supports(...)` returns `true` first, not whether the resulting price is higher or lower.

### Exercise 2 — Add a New Rule Without Being Shadowed

Add `HeavyRate` applying to shipments of 10 kg or more, costing 50,000 VND + 1,000 VND/kg.

Before wiring, answer: for a shipment that is both express and heavy, should EXPRESS or HEAVY win? Place `HeavyRate` where it expresses your answer and write tests for that overlap.

**Acceptance criterion:** priority rule is stated in a sentence, with at least two tests covering heavy and heavy+express, not accidental ordering.

### Exercise 3 — Write a Discount Decorator

Write `DiscountDecorator` implementing `QuoteService` that applies a 10% discount. Test both arrangements:

```text
Discount(HandlingFee(Core))
HandlingFee(Discount(Core))
```

With base rate 10,000 and fee 2,000 VND, do both yield the same result? **Answer:** 10,800 VND vs. 11,000 VND depending on whether the discount applies to the total or only the base rate using truncating integer division. In real business logic, clarify which fee components are discountable.

### Exercise 4 — Observe Failures Through a Decorator

Create a fake strategy whose `supports(...)` is `true` while `calculate(...)` throws `IllegalStateException("provider failed")`. Wrap it with `TraceDecorator`. Tests must confirm:

- `enter ...` is recorded.
- `failure IllegalStateException` is recorded.
- The exception reaches the caller rather than returning a fake `Quote`.
- Subsequent strategies are **not** tried after the selected strategy throws, unless the domain defines explicit fallback/routing.

### Exercise 5 — Protect Against List Mutation After Wiring

Create an `ArrayList<RateStrategy>`, pass it to `FirstMatchQuoteService`, and then call `clear()` on the original list. With a test, prove the engine still uses its captured snapshot. Without `List.copyOf(...)`, what could happen?

### Exercise 6 — Write "Must Not Be Called" Tests

Write three fake strategies recording their ID into one list whenever `supports()` runs and another list whenever `calculate()` runs. When EXPRESS matches first, assert both lists **do not contain REMOTE or STANDARD**. This checks short-circuiting better than comparing prices alone.

### Exercise 7 — Move Order Into Configuration

Accept a list of IDs, e.g. `["EXPRESS", "REMOTE", "STANDARD"]`, from startup config. The composition root maps IDs to known strategies, rejecting unsupported IDs and duplicate IDs. Then verify that catch-all is last.

Do not write `ServiceLocator.get(Class<?>)` inside `FirstMatchQuoteService`; ID resolution and list assembly belong in composition.

### Exercise 8 — Distinguish a Pipeline From First-Match

Change the requirement to: "must run all validation rules and return a list of errors." Design a dedicated `ValidationRule` interface with `validate(Shipment)` instead of reusing `RateStrategy.calculate(...)`. Write tests proving every required rule runs per policy, and specify whether to stop on the first error.

### Exercise 9 — Experiment with Resource Management

Give `RemoteRate` a `RateClientFactory` that opens a session per call. Write a fake session counting `open`/`close`; verify the session closes even if `calculate` throws. If a client pool is shared across strategies, who must close the pool when the app shuts down?

**Hint:** the per-operation scope closes the session; the root/container owns the shared pool. Never let a strategy close a shared pool after one request.

## 14. Checklist for Reviewing an Ordered Composition

Before opening a PR or moving to a DI container, check:

- [ ] Strategy contract separates **applicability condition** from **selected calculation**.
- [ ] Whether policy is **first-match**, **run-all**, or **pipeline** is stated explicitly.
- [ ] List has **explicit ordering**; never relies on unordered maps/sets.
- [ ] Catch-all, if any, is placed last and tested with overlapping cases.
- [ ] Strategy IDs are non-blank and unique; invalid config fails fast.
- [ ] **Short-circuiting** is verified with fakes, not just final outputs.
- [ ] Decorator diagram shows **outer/inner layers** and call/return order.
- [ ] Logs/metrics measure what the domain intends (base vs. final price, attempts vs. logical operations).
- [ ] Decorators do not swallow unexpected errors or invent fake success values.
- [ ] Request data passes through parameters rather than mutable singleton state.
- [ ] Every resource has a clear owner; shared clients are not mistakenly closed by consumers.
- [ ] Composition root chooses implementations, sets order, and wires the chain; the composed graph is tested.

## Key Takeaways

- **An ordered strategy list** expresses selection priority; with first-match, the first matching rule wins and later rules are not invoked.
- **Decorators have a wrapping order**, not an arbitrary execution list; swapping outer/inner layers can alter metrics, logs, errors, or calculations.
- **The composition root** explicitly picks strategy and decorator order in plain Java. A DI container can help assemble larger graphs, but does not replace business priority rules.
- **Test ordering with event-recording fakes**, covering `supports`, `calculate`, results, short-circuiting, and failure paths.
- **Match the technique to the responsibility:** Strategy models a selectable algorithm, Decorator wraps behavior, Factory supplies scoped resources, and scope/ownership defines lifecycle.
- **Make intent clear before optimizing:** correct ordering and tests matter more than shaving a few lines of wiring or adding unnecessary patterns.
