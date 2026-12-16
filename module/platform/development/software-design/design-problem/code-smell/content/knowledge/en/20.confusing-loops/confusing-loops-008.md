# Avoid Replacing Every Loop with a Stream or Unreadable Expression

When seeing a long **for** loop with many **if** branches, counters, and **break** calls, developers may suspect the **Confusing Loops** code smell. A common reaction is replacing the entire loop with a **Stream API** chain: **filter()**, **map()**, **reduce()**, **collect()**. Yet shorter code is not automatically clearer, and the conversion can unintentionally alter processing order, errors, state, or performance.

**A loop is not a code smell by itself.** A **for** loop with clear names, one concrete goal, and obvious exit points can be the best expression. Streams shine for data transformations describable as pure steps, whereas algorithms with accumulated state, complex stopping rules, or side effects are often easier to follow in a well-structured loop.

This lesson belongs to the **Confusing Loops** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The goal is identifying responsibility and maintainability risks using context, tests, and metrics, then choosing suitable refactorings. We focus on the **Java Stream API** (Java 17 for examples), rather than using “stream” as a blanket label for every asynchronous data-streaming mechanism. The lesson also connects to **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**.

## 1. What Actually Makes a Loop Confusing?

A loop worth investigating typically makes it hard for readers to answer three questions: **what is being iterated**, **what role each element plays**, and **where results or state change**.

~~~java
for (int i = 0; i < records.size(); i++) {
    var x = records.get(i);
    if (x != null && x.valid()) {
        // ... updates multiple variables, calls services, checks flags ...
    }
}
~~~

The issue is not **for** syntax itself, but names like **x**, obscure conditions, logic buried inside the loop body, multiple tasks, and interleaved side effects. Simply converting to:

~~~java
records.stream()
    .filter(x -> x != null && x.valid())
    .forEach(x -> {
        // ... still updates multiple variables, calls services, checks flags ...
    });
~~~

does not necessarily improve the code. You merely moved a complex block into a lambda while leaving responsibilities and state ownership unchanged.

| Sign | Hypothesis to Verify | Do Not Jump to Conclusions |
| --- | --- | --- |
| Multiple accumulators and flags in one loop | May carry multiple tasks or hard-to-trace state | Every accumulator is bad |
| Multiple **break/continue/return** | Exit conditions may lack names or clear targets | Must replace with **findFirst()** in every case |
| Nested loops | May involve algorithmic complexity or inefficient lookup | **flatMap()** is always clearer and faster |
| Filtering, DB updates, and summing mixed | Responsibilities and side effects may be entangled | A Stream pipeline automatically makes them pure |
| Same loop condition repeated in many places | Business rules may be duplicated | Two similar-looking loops must always be merged |
| Single **Stream** expression with nested lambdas | May be too hard to read and debug | Short syntax equals easy maintenance |
| Flaky or order-sensitive tests | State or behavior may be underspecified | Changing traversal alone fixes every bug |

Key point: **diagnose responsibilities, state boundaries, and ordering requirements before choosing syntax**.

## 2. Distinguishing Data Traversal Purposes

Before changing structure, identify the loop's primary purpose:

| Purpose | Example | Usually Suitable Form |
| --- | --- | --- |
| **Filter** | Get active products | Simple **for** or **filter()** |
| **Transform** | Extract SKU from each product | **map()**, or loop assigning results |
| **Filter then transform** | Get SKUs of active products | Linear Stream, if input and contract fit |
| **Sum / combine** | Total amount of valid lines | **sum()**, **reduce()** with valid associative op, or **for** |
| **Find first element** | Find the first failing order | **for + return/break** or **findFirst()**, depending on behavior |
| **Check existential condition** | Is any item locked? | **anyMatch()** or **for** with early exit |
| **Orchestrate side-effecting steps** | Send events sequentially, retry and stop on error | Explicit loop is often easier to control |
| **Order-dependent state updates** | Allocate stock across duplicate-SKU requests | Loop / coordinator preserving invariants can be clearer |
| **Multi-phase protocol handling** | Read until marker, roll back, or close resources | Loop expressing state and cleanup clearly |

Multiple techniques can be valid. For instance, a pure **filter + map** is a strong Stream candidate; however, if the old API returned a **mutable** list, replacing **ArrayList** with **Stream.toList()** changes the contract because the list returned by **toList()** is **unmodifiable**.

**Do not choose a technique by line count.** Evaluate whether a maintainer can predict outputs and boundary failures without tracing hidden state.

## 3. When Is a `for` Loop Already Clear Enough?

Consider finding the first order needing verification:

~~~java
Order findFirstUnverified(List<Order> orders) {
    for (Order order : orders) {
        if (!order.isVerified()) {
            return order;
        }
    }
    return null;
}
~~~

This snippet has one purpose, one condition, and one exit point. Readers do not need to understand frameworks or pipelines. Rewriting with Stream:

~~~java
Order findFirstUnverified(List<Order> orders) {
    return orders.stream()
        .filter(order -> !order.isVerified())
        .findFirst()
        .orElse(null);
}
~~~

can also be clear. Either one works depending on project conventions, team experience, element behavior, and maintenance needs. There is no automatic benefit in turning a 5-line loop into a 4-line pipeline.

Here **Order** represents an object with an **isVerified()** method; both snippets are structural illustrations, not standalone programs. If the list or elements can be **null**, or **isVerified()** has side effects, define and test the contract rather than assuming equivalence on all inputs.

### A Loop with `break` Can Clearly State Stopping Rules

~~~java
for (Event event : events) {
    if (event.isEndMarker()) {
        break;
    }
    consume(event);
}
~~~

If **consume()** performs I/O and processing order matters, a loop clearly expresses **stopping before the marker** and **calling consume in order**. Switching to **takeWhile()** then **forEach()** can work for sequential data, yet should not be done just to use a newer API; check ordering, error paths, resource closing, and whether someone might accidentally switch to **parallelStream()**.

## 4. Distinguishing Stream API from a Cramped “Functional” One-Liner

Java Stream models operations over a sequence of elements. It typically builds a pipeline of **source → intermediate operations → terminal operation**:

~~~text
List<Product>
     |
   stream()
     |
 filter(Product::active)
     |
  map(Product::sku)
     |
 collect(...)
     |
List<String>
~~~

Intermediate operations like **filter**, **map**, and **sorted** are generally **lazy**: the pipeline actually executes when a terminal operation like **collect**, **count**, **findFirst**, or **forEach** runs. A standard Stream **cannot be reused** after being consumed by a terminal operation.

~~~java
Stream<String> stream = names.stream().filter(name -> !name.isBlank());
long count = stream.count();

// Cannot continue using an already-consumed stream:
// List<String> again = stream.toList();
~~~

A pipeline should not become so convoluted that business logic hides behind nested lambdas, side-effecting **peek()**, nested **Optional** unwrapping, and casts. If readers must reconstruct side-effect order across 10 steps just to understand a condition, **the expression no longer serves readability**.

### Practical Principles When Using Streams

- Prefer **stateless** transformations, named for intent, that do not mutate the source.
- Keep **source**, **filter condition**, **transformation**, and **result** visible.
- Name domain helpers if a lambda grows long; do not cram logic into a 40-line lambda.
- Avoid mutating variables outside lambdas to simulate loop state.
- Use **parallel()** only with evidence of associative correctness, independence, source splittability, and measured performance gain.
- Clearly specify the output contract: ordering, mutability, collection type, null handling, and empty results.

## 5. Main Example: Order-Dependent Inventory Allocation

A warehouse picking-plan service receives a list of **PickRequest** items. A SKU can appear multiple times; remaining stock for that SKU must be decremented after each request. If a later request exceeds remaining stock, the system must stop at that exact element.

This is a case of **order-dependent stateful traversal**, not independent per-element filtering and mapping. A clearly written **for** loop can be a better choice than a Stream stuffed with external mutable state.

### 5.1. Document the Contract Before Editing

Suppose the module has these rules:

1. Public method **PickingPlanner.plan(requests, stock)** takes a list of **PickRequest** in business order and a map of initial stock by SKU. Both container parameters are non-**null**. They are ordinary, stable collections during iteration, without **get()**, **iterator()**, or custom lookup operations causing observable side effects.
2. Each **PickRequest** must be non-**null**, **sku** non-**null** and non-blank, and **quantity** a positive integer. An invalid request throws **IllegalArgumentException("INVALID_REQUEST")** when traversal reaches it.
3. **stock** is a valid map with non-empty SKU keys and non-negative integer stock values. A SKU absent from the map has remaining quantity **0**. The example omits map-validation logic because that is not the refactoring target.
4. Requests are processed **sequentially in list order**. Requests sharing a SKU share remaining stock in a **local working copy**, never reusing the initial stock count.
5. When stock is insufficient, throw **IllegalStateException("INSUFFICIENT_STOCK:" + sku)** at the first failing request. Do not process subsequent requests.
6. On success, return a **PickPlan** containing **PickLine** items in input order and **totalUnits** as the sum of quantities. The result list is an **unmodifiable snapshot**.
7. Do not mutate **requests**, **stock**, or external data; perform no I/O and emit no events. The local working copy is discarded after the call, even when an exception occurs.
8. Quantities/totals are assumed small enough not to overflow **long** sums; changing arithmetic/overflow checks would be a separate business change.

These rules are a **hypothetical specification for learning**. In real inventory systems, allocating and reserving stock may require database transactions or atomic updates; the pure planning function below does not prevent overselling across concurrent processes.

### 5.2. Java 17 Types Used in Both Versions

~~~java
import java.util.List;

public record PickRequest(String sku, int quantity) {}

public record PickLine(String sku, int quantity) {}

public record PickPlan(List<PickLine> lines, long totalUnits) {}
~~~

When trying real code, each Java **public record** must live in a file matching its type name or be organized as nested types per project layout. Code blocks here illustrate **PickingPlanner.java** and related records; before/after versions are **two mutually exclusive alternatives**, not compiled with duplicate class names simultaneously.

### 5.3. Before: Deeply Nested `if` Levels Inside `for`

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class PickingPlanner {
    public static PickPlan plan(
            List<PickRequest> requests,
            Map<String, Integer> stock) {
        Objects.requireNonNull(requests, "requests");
        Objects.requireNonNull(stock, "stock");

        Map<String, Integer> remaining = new HashMap<>(stock);
        List<PickLine> picked = new ArrayList<>();
        long totalUnits = 0L;

        for (int i = 0; i < requests.size(); i++) {
            PickRequest request = requests.get(i);
            if (request != null) {
                if (request.sku() != null
                        && !request.sku().isBlank()
                        && request.quantity() > 0) {
                    int available =
                            remaining.getOrDefault(request.sku(), 0);
                    if (available >= request.quantity()) {
                        remaining.put(
                                request.sku(),
                                available - request.quantity());
                        picked.add(new PickLine(
                                request.sku(), request.quantity()));
                        totalUnits += request.quantity();
                    } else {
                        throw new IllegalStateException(
                                "INSUFFICIENT_STOCK:" + request.sku());
                    }
                } else {
                    throw new IllegalArgumentException("INVALID_REQUEST");
                }
            } else {
                throw new IllegalArgumentException("INVALID_REQUEST");
            }
        }

        return new PickPlan(List.copyOf(picked), totalUnits);
    }
}
~~~

The before algorithm **matches the assumed contract**, yet is hard to read because validation checks, stock checks, and state updates sit inside nested **if** blocks. Index **i** serves no business purpose beyond fetching elements. This is a clear opportunity for **guard clauses** and an **enhanced for** loop, not a reason to force Streams.

### 5.4. After: Explicit Loop with Guard Clauses

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class PickingPlanner {
    public static PickPlan plan(
            List<PickRequest> requests,
            Map<String, Integer> stock) {
        Objects.requireNonNull(requests, "requests");
        Objects.requireNonNull(stock, "stock");

        Map<String, Integer> remaining = new HashMap<>(stock);
        List<PickLine> picked = new ArrayList<>();
        long totalUnits = 0L;

        for (PickRequest request : requests) {
            requireValidRequest(request);

            int available = remaining.getOrDefault(request.sku(), 0);
            if (available < request.quantity()) {
                throw new IllegalStateException(
                        "INSUFFICIENT_STOCK:" + request.sku());
            }

            remaining.put(
                    request.sku(),
                    available - request.quantity());
            picked.add(new PickLine(request.sku(), request.quantity()));
            totalUnits += request.quantity();
        }

        return new PickPlan(List.copyOf(picked), totalUnits);
    }

    private static void requireValidRequest(PickRequest request) {
        if (request == null
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException("INVALID_REQUEST");
        }
    }
}
~~~

The after version:

- Keeps **one sequential traversal loop** because each request updates remaining stock for the next request.
- Turns validity checks into a named **guard clause**, reducing nesting.
- Preserves stopping at the first request lacking sufficient stock.
- Preserves creating a **HashMap** copy and **List.copyOf**, without writing to the caller's map.
- Preserves the public signature, types, errors, element order, and total units.

Not every variable assignment inside a loop is a code smell. **remaining** is the state of *the plan being constructed*, and **totalUnits** is an accumulator with a clear role. Here, they are scoped to a single call and never shared across requests.

### 5.5. Why Forcing a Stream Can Be Harder to Maintain?

A tempting rewrite puts all validation and stock deduction inside **map()**:

~~~java
// Counterexample: not recommended as a replacement for the for loop in Section 5.4.
Map<String, Integer> remaining = new HashMap<>(stock);
var totalUnits = new java.util.concurrent.atomic.AtomicLong();

List<PickLine> picked = requests.stream()
    .map(request -> {
        requireValidRequest(request);
        int available = remaining.getOrDefault(request.sku(), 0);
        if (available < request.quantity()) {
            throw new IllegalStateException(
                    "INSUFFICIENT_STOCK:" + request.sku());
        }
        remaining.put(
                request.sku(), available - request.quantity());
        totalUnits.addAndGet(request.quantity());
        return new PickLine(request.sku(), request.quantity());
    })
    .toList();
~~~

This snippet is not presented as a complete **plan()** implementation. It illustrates a **pipeline with side effects**: the lambda mutates **remaining** and **totalUnits**, whereas readers ordinarily expect **map()** to be an element transformation. **AtomicLong** does not make **HashMap** safe for parallel execution, nor does it solve each element depending on the previous element's result.

With a **sequential** Stream and the example's assumptions, this code can produce the expected output, yet switching to **parallelStream()**, swapping collectors, or reusing the pipeline can expose subtle assumptions. Hiding accumulated state inside a lambda defeats the goal of “clarifying the loop.”

Do not use **reduce()** to force-simulate a state machine with a complex accumulator just to eliminate the **for** keyword. When you must carry an inventory map, picked list, errors, and order across steps, an explicit loop may be the cleanest abstraction available.

## 6. Testing Before-and-After Contracts

The following **JUnit 5** test suite is designed to run against **each alternative version** of **PickingPlanner**. Expectations are written from the contract in Section 5.1, rather than merely comparing two versions against each other.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class PickingPlannerTest {
    @Test
    void preservesRequestOrderAndCountsRepeatedSku() {
        List<PickRequest> requests = List.of(
                new PickRequest("A", 2),
                new PickRequest("B", 1),
                new PickRequest("A", 1));

        PickPlan result = PickingPlanner.plan(
                requests, Map.of("A", 3, "B", 5));

        assertEquals(List.of(
                new PickLine("A", 2),
                new PickLine("B", 1),
                new PickLine("A", 1)), result.lines());
        assertEquals(4L, result.totalUnits());
    }

    @Test
    void failsOnTheFirstInsufficientRequest() {
        List<PickRequest> requests = List.of(
                new PickRequest("A", 4),
                new PickRequest("", 1));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> PickingPlanner.plan(requests, Map.of("A", 3)));

        assertEquals("INSUFFICIENT_STOCK:A", error.getMessage());
    }

    @Test
    void repeatedSkuConsumesTheRemainingQuantity() {
        List<PickRequest> requests = List.of(
                new PickRequest("A", 2),
                new PickRequest("A", 2));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> PickingPlanner.plan(requests, Map.of("A", 3)));

        assertEquals("INSUFFICIENT_STOCK:A", error.getMessage());
    }

    @Test
    void rejectsInvalidRequestAtItsTurn() {
        List<PickRequest> requests = new ArrayList<>();
        requests.add(new PickRequest("A", 1));
        requests.add(null);

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> PickingPlanner.plan(requests, Map.of("A", 2)));

        assertEquals("INVALID_REQUEST", error.getMessage());
    }

    @Test
    void doesNotMutateInputStock() {
        Map<String, Integer> stock = new HashMap<>();
        stock.put("A", 3);

        PickPlan plan = PickingPlanner.plan(
                List.of(new PickRequest("A", 2)), stock);

        assertEquals(Map.of("A", 3), stock);
        assertEquals(2L, plan.totalUnits());
        assertThrows(UnsupportedOperationException.class,
                () -> plan.lines().add(new PickLine("B", 1)));
    }

    @Test
    void emptyRequestListProducesEmptyPlan() {
        PickPlan plan = PickingPlanner.plan(
                List.of(), Map.of("A", 4));

        assertEquals(List.of(), plan.lines());
        assertEquals(0L, plan.totalUnits());
    }
}
~~~

These tests protect **ordering, repeated SKU consumption, stopping on the first error, input immutability, and unmodifiable result lists**. When refactoring real code with databases or events, also test side-effect counts/order, errors, and transaction boundaries. These examples **were not executed** as part of writing this article.

**Contract note:** Both versions use **Objects.requireNonNull** for containers, while request elements are checked when their turn arrives. If refactored into a pre-validation pass over the entire list first, exception order can change: an invalid element at the end of the list would be caught before an insufficient-stock error at the start. In systems requiring *ordered fail-fast* behavior, that is an observable behavioral change.

## 7. When Streams Truly Clarify Intent

For **independent, per-element** filtering and mapping, Streams can express the goal directly and avoid manual result-list management.

Suppose the input is a non-null **List<Product>** with non-null elements; we need the SKUs of active products, preserving order and returning a **mutable ArrayList** per the legacy contract.

### 7.1. Clear `for` Version

~~~java
import java.util.ArrayList;
import java.util.List;

record Product(String sku, boolean active) {}

static List<String> activeSkus(List<Product> products) {
    List<String> result = new ArrayList<>();
    for (Product product : products) {
        if (product.active()) {
            result.add(product.sku());
        }
    }
    return result;
}
~~~

### 7.2. Equally Clear Stream Version

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

record Product(String sku, boolean active) {}

static List<String> activeSkus(List<Product> products) {
    return products.stream()
            .filter(Product::active)
            .map(Product::sku)
            .collect(Collectors.toCollection(ArrayList::new));
}
~~~

These are **two alternative implementations**—do not place methods with identical signatures in the same class. The pipeline clearly expresses **filter active products → extract SKU → collect into list**. With an ordered **List** source and sequential Stream, results preserve **encounter order** as specified by these operations.

We use **Collectors.toCollection(ArrayList::new)** to explicitly keep a mutable list type. If the contract forbids callers from modifying the result, Java 17 provides **Stream.toList()**, yet that list is **unmodifiable**; switching from **ArrayList** to **toList()** without checking the contract is an observable change. **Collectors.toList()** makes no guarantees on list type, mutability, or thread safety, so do not use it to promise a specific **ArrayList**.

**Takeaway from the example:** both styles are reasonable. Teams can agree on using Streams for pure filter–map operations and keeping **for** for order-dependent state updates. Conventions should serve readability, not act as syntax bans.

## 8. Contracts Easily Broken When Converting `for` to Stream

### 8.1. Element Order and Stopping Points

In a loop, **break** or **return** typically pinpoints the stopping moment. With Streams, pick the right terminal operation:

- **findFirst()** prefers the first element in *encounter order* when the source is ordered.
- **findAny()** may pick any matching element, especially in parallel; do not substitute it for **findFirst()** if the contract requires the first element.
- **anyMatch() / allMatch() / noneMatch()** are short-circuiting operations suitable when only a boolean is needed, yet predicates with side effects behave differently if every element was expected to be processed.
- **limit(n)** and **takeWhile()** express specific stopping rules; they are not automatically equivalent to a state machine with multiple termination rules.
- **forEach()** does not guarantee encounter order on a parallel stream; **forEachOrdered()** preserves encounter order when the stream is ordered, yet does not make state-dependent tasks safe for parallelism.

With a **HashSet** source lacking a guaranteed encounter order, neither a loop nor a Stream guarantees stable order. Never claim a conversion creates or preserves an order the source does not promise.

### 8.2. Exceptions and Validation Timing

~~~java
for (PickRequest request : requests) {
    validate(request);
    reserveLocally(request);
}
~~~

If converted to:

~~~java
requests.forEach(this::validate);
requests.forEach(this::reserveLocally);
~~~

**all validation** runs before any update. That may be a valid new contract, yet **is not equivalent** to the old approach that validated and updated request by request. The first observed error, side effects executed before an error, and intermediate state can all change.

A Stream with **filter/map** stages can also differ when reordering stages or adding operations dependent on prior results. Exception changes must be treated as behavioral changes if callers depend on them.

### 8.3. Mutability and Aliasing

A loop may return a **mutable ArrayList**, **LinkedHashSet**, a live cached collection, or a deterministically ordered copy. A different collector can produce a different collection type, altering mutability or ordering.

**Stream.toList()** returns an unmodifiable list. **List.copyOf()** creates an unmodifiable snapshot disallowing null elements. **Collectors.toCollection(ArrayList::new)** creates a mutable ArrayList. These differences can matter even when elements match.

### 8.4. Nulls and Out-of-Range Data

Do not treat type annotations or generics as runtime proof of validated data. A pipeline **map(Product::sku)** throws **NullPointerException** if a product element is null, just like a loop calling **product.sku()**. Yet inserting **filter(Objects::nonNull)** **skips invalid elements** instead of preserving the throw behavior—a change requiring a specification.

When collecting into maps or collections, check whether the collector permits nulls and duplicate keys. For example, **Collectors.toMap()** throws on duplicate keys unless a merge function is supplied; it is not equivalent to a **map.put()** loop that overwrites earlier entries.

### 8.5. Side Effects and Single vs. Multiple Passes

~~~java
List<Event> events = loadEvents();
long urgentCount = events.stream()
        .filter(Event::urgent)
        .count();

events.stream()
        .filter(Event::urgent)
        .forEach(this::publish);
~~~

This example traverses twice. If the source is a stable collection, results may align; if **loadEvents()** returns a fresh snapshot or elements mutate between passes, verify the contract. Furthermore, calling **publish** via Stream can differ from a loop with stop/rollback handling if publishing fails.

In particular, **peek()** should never implement mandatory business side effects: Streams can optimize away or short-circuit stages so not every element passes through intermediate operations. Use **peek** for scoped observation/debugging, not to hide DB updates or audits.

## 9. Do Not Use `parallelStream` as a “Free Optimization”

A sequential loop with order-dependent updates cannot simply become:

~~~java
requests.parallelStream().forEach(request -> {
    // Shared updates to remaining, totalUnits, result list...
});
~~~

Callbacks can run on different worker threads; mutating a shared **HashMap**, **ArrayList**, or counter risks races and corrupted data. Even replacing the counter with **AtomicLong** leaves the **SKU priority-ordering business rule** unsolved.

Parallel streams fit better when:

- Per-element computations are **independent** and do not rely on ordered updates to shared state.
- Result combination satisfies correctness rules, typically requiring an **associative** operation and proper identity for *reduction*.
- Data source, workload size, CPU count, coordination overhead, and ordering constraints have been measured with proper benchmarks.
- Results, errors, and side effects under parallel execution are tested, not merely timed on a tiny input.

Never claim **Stream is always slower than `for`** or **parallelStream is always faster**. Java JIT, data types, boxing/unboxing, allocations, input scale, and CPU characteristics produce very different outcomes. When performance matters, measure with representative tools and datasets; in Java, **JMH** is a solid microbenchmarking option when configured properly.

## 10. Nested Loops: When Does `flatMap` Help?

A loop iterating every order and every line item:

~~~java
List<String> skuList = new ArrayList<>();
for (Order order : orders) {
    for (OrderLine line : order.lines()) {
        if (line.quantity() > 0) {
            skuList.add(line.sku());
        }
    }
}
~~~

If all you need is **flatten → filter → map** over valid collections, a pipeline can be clear:

~~~java
List<String> skuList = orders.stream()
        .flatMap(order -> order.lines().stream())
        .filter(line -> line.quantity() > 0)
        .map(OrderLine::sku)
        .collect(Collectors.toCollection(ArrayList::new));
~~~

**Order** and **OrderLine** here are illustrative domain models; assume **orders** and **order.lines()** are ordered collections without null elements. Things to verify before converting:

1. Does **order → line** ordering matter, and do sources guarantee encounter order?
2. Do **line.quantity()** or **sku()** have side effects, or are they pure data reads?
3. How are null elements and null collections handled?
4. Must the result be a **mutable ArrayList** or another collection type?
5. Did the old loop have **break/continue** or per-order early termination?

When nested loops implement a state machine, multi-level early-exit matching, DB calls, or index-based algorithms, **flatMap** can obscure intent. Do not treat every nested loop as something that must be replaced.

## 11. Reducing Confusion Without Changing Traversal Style

Many refactorings keep **for** while greatly improving design:

| Practical Difficulty | Technique to Consider | What to Preserve |
| --- | --- | --- |
| Deeply nested **if**s | **Guard Clauses**, inverting conditions appropriately | Error order and side effects |
| **temp** variable reused for multiple meanings | **Split Variable** | Results and computation order |
| Long logic block inside loop | **Extract Function/Method** | Inputs, outputs, and state mutation sites |
| Same check repeated across loops | **Extract Predicate** if same policy | Semantics, inputs, and thresholds |
| Loop deeply reads/mutates another object's data | **Move Method** when matching invariant owner | Encapsulation and caller contract |
| Loop performs multiple independent jobs | Split into clear phases **if** contract permits | Pass count, state, and side-effect order |
| Multiple maps/sets updated together | Group logic into an API with clear invariants | Avoid confusing GodContext/accumulators |
| Loop cluttered by many data fields | Use meaningful Value Object / Parameter Object when needed | Avoid mechanical primitive wrapping |

**Do not split into multiple passes when doing so changes behavior.** If each request previously was validated and written sequentially, splitting into a validate pass and a write pass alters exception order, observable state, and performance. Separating tasks is safe only when verified.

### Naming Complex Conditions

~~~java
if (order.isPaid()
        && !order.isOnHold()
        && order.remainingDays() > 0) {
    sendReminder(order);
}
~~~

You can extract a predicate **isEligibleForReminder(order)** when it truly represents a reusable domain concept or clarifies intent. Avoid generic names like **check()** or **isValid()**. And if the predicate reads mutable data or has side effects, examine evaluation order when moving logic.

## 12. Do Not Optimize by Line Count or Stream Operation Count

A long chained statement:

~~~java
return data.stream().filter(x -> x != null).map(x -> transform(x))
        .filter(y -> conditionA(y) && (conditionB(y) || conditionC(y)))
        .collect(Collectors.groupingBy(y -> category(y)))
        .entrySet().stream().sorted(comparingSomething())
        .map(entry -> buildOutput(entry)).toList();
~~~

may be valid, yet is not automatically easier to read than an algorithm broken into named steps. When transformation intent is complex, extracting clear helpers or stages with **intermediate types** helps review, debugging, and testing. Sometimes keeping a few **for** loops is easier to follow.

**Brevity is a very weak proxy for maintainability.** Better things to measure/observe:

| Metric or Evidence | Helps Answer | Limitations |
| --- | --- | --- |
| Number of mixed purposes in one loop | Is the loop carrying multiple responsibilities? | A loop with two independent counters can still be clear |
| Nesting depth and exit condition count | Is control flow hard to trace? | A complex protocol state may legitimately need branches |
| External state mutation sites | Are there confusing side effects or aliases? | Logging and metrics may be valid behavior |
| Bugs triggered only when reordering | Are there order-dependent states or dependencies? | Not every bug is caused by the loop |
| Tests needing internal state knowledge | Is encapsulation weak? | Business rules may demand integration tests |
| Review/debug time for a typical change | Is the new code easier to maintain? | Influenced by reviewer familiarity and requirement difficulty |
| Performance and memory allocations | Did traversal/memory cost change? | Must measure under the same workload; never infer from syntax |

The goal is **code that accurately expresses the algorithm and risks**, not maximizing Stream usage or eliminating the **for** keyword.

## 13. A Concrete Decision Process

1. **Describe the problem:** Which loop is confusing, and why? Variable names, nesting, side effects, order dependency, or excessive block length?
2. **Write the contract:** Element order, thresholds, null handling, error types, stopping point, result type/mutability, side effects, and API.
3. **Classify traversal:** Pure filter/map, associative aggregation, early-exit search, or state depending on previous elements?
4. **Form a hypothesis:** Would a Stream reduce responsibilities and clarify the goal? Or would a simple **for + guard clause** be clearer?
5. **Write baseline tests:** Test empty input, boundaries, duplicate elements, invalid values, error order, outputs, and critical side effects.
6. **Try the smallest change:** Rename, Extract Function, guard clauses, split variables; use Streams when a pipeline is the natural model.
7. **Compare behavior:** Check error cases, empty results, collection types, encounter order, and resource handling.
8. **Review readability:** Can someone who did not write the code describe the steps and locate bugs quickly?
9. **Measure if performance-sensitive:** Do not guess the cost of Streams, boxing, collectors, or parallelism.
10. **Separate business changes:** If broken validation or race conditions are uncovered, handle them as bug fixes with dedicated tests and specs.

Suggested diagram:

~~~text
           Confusing loop?
                   |
                   v
       Identify purpose and contract
                   |
          +--------+--------+
          |                 |
    Pure filter/map    Order-dependent state /
          |             side effects
          v                 |
     Compare for            v
     vs. Stream        Clarify for, guards,
          |            helpers, and ownership
          +--------+--------+
                   |
                   v
            Before/after tests
                   |
                   v
       Review readability and measure
~~~

A clear **for** loop is a valid refactoring outcome. You do not need to introduce a Stream to prove a code smell was fixed.

## 14. Relationship to Other Code Smells

| Code Smell | How Confusing Loops Relate | What to Avoid |
| --- | --- | --- |
| **Long Method** | Many calculations and I/O stuffed into one long loop | Replacing with an equally long lambda without separating responsibilities |
| **Large Class** | One class holds many loops for pricing, reports, notifications | Converting all to Streams while still leaving one class owning too much |
| **Duplicate Code** | Loops repeating the same checks or algorithms | Merging two independent policies just because traversal structure looks similar |
| **Feature Envy** | Loop repeatedly reads/mutates another object's fields | Using **map()** while still violating external object invariants |
| **Shotgun Surgery** | One rule change forces editing many loops scattered across modules | Changing syntax instead of centralizing the policy source |

For example, two `for` loops may both iterate over orders—one performing legal compliance audits, the other building UI labels. They likely have different owners and reasons to change. Do not merge them solely because both iterate **orders**.

## 15. Common Mistakes When “Modernizing” Loops

**Using Streams despite order-dependent state.** A lambda is written to update **remainingStock** from earlier elements, and a later maintainer assumes elements are independent and switches to parallel.

**Using `AtomicInteger`/`AtomicLong` to bypass effectively-final local variable rules.** Atomic types only address part of counter atomicity; they do not protect the overall algorithm, ordering, or concurrent map updates.

**Adding `peek()` for business I/O.** **peek** does not guarantee every element is visited under optimizations or short-circuiting; mandatory side effects belong at clear orchestration boundaries.

**Replacing `findFirst` with `findAny`.** If the contract selects the first element in an ordered list, **findAny()** does not guarantee returning the first element.

**Changing return collection type without checking the contract.** Unmodifiable **Stream.toList()** differs from mutable **ArrayList**, and **Collectors.toMap()** behaves differently from **put()** on duplicate keys.

**Silently skipping nulls or bad data.** Adding **filter(Objects::nonNull)** is not a harmless refactor if invalid data previously caused an exception.

**Splitting one pass into multiple passes.** Can alter validation/exception order, side-effect timing, and memory consumption.

**Using `parallelStream` to optimize without measuring.** With shared state, side effects, encounter order, or small tasks, results can be wrong or slower.

**Packing everything into one hard-to-debug expression.** A shorter pipeline with 8 nested lambdas sometimes just hides a Long Method inside an expression.

**Ignoring source resources.** Streams backed by files or I/O need lifecycle management; Streams from **Files.lines(path)** must be closed, typically via **try-with-resources**. Streams from ordinary collections do not share that closing obligation.

## 16. Scenario Exercises

### Scenario A — Finding the First Locked Order

A method uses **for** to iterate an ordered list of orders and returns the first one with **locked == true**. A reviewer asks to change it to **parallelStream().filter(...).findAny()**.

**Question:** Does this preserve the contract?

**Hint:** No, if the contract picks the first order in order. **findAny()** may return any matching element. Keep **for + return** or use **stream().filter(...).findFirst()** if it clarifies intent, with proper data and error handling.

### Scenario B — Mutable SKU List

An old API returns **ArrayList<String>** and callers append items to the result. A PR replaces the **for** loop with **stream().filter(...).map(...).toList()**.

**Question:** What needs checking?

**Hint:** In Java 17, **Stream.toList()** returns an unmodifiable list. If mutability is part of the public contract, use a collector creating an **ArrayList** or manage a contract migration. Do not compare elements alone.

### Scenario C — Inventory Allocation

A loop processes SKU requests in order, decrements remaining stock per SKU, and stops immediately when stock runs out. The team wants **parallelStream()** because data is large.

**Question:** Why is high request volume insufficient reason to parallelize?

**Hint:** Requests sharing a SKU depend on remaining stock left by prior elements. Parallelizing can alter priority order and sufficiency outcomes, and a mutable `HashMap` is not thread-safe. If parallelism is truly needed, change the algorithm/contract intentionally and verify it.

### Scenario D — Sending Emails and Checking Errors

A **for** loop sends each email, stops when a send fails, and writes a failure audit for that exact address. Someone writes **emails.stream().map(this::send).toList()**.

**Question:** Besides the count of emails sent, what must be checked?

**Hint:** Send order, thrown exceptions, stopping point, side effects, retries, auditing, and transactions if any. Avoid using **map()** primarily to run I/O tasks; an explicit orchestration loop can fit better.

### Scenario E — Filtering Products

A `for` loop iterates products, filters **active**, and adds SKUs to an **ArrayList**. There is no shared state or side effects in getters.

**Question:** Is a Stream appropriate?

**Hint:** Possibly. **filter(Product::active).map(Product::sku)** is clear, and **Collectors.toCollection(ArrayList::new)** preserves mutability when needed. The original short `for` loop may also be kept if the team finds it easier to read.

### Scenario F — Stream from a File

A method uses **Files.lines(path)** to filter and read log lines, without closing the Stream after the terminal operation finishes.

**Question:** Why is replacing the file-reading loop with a Stream not automatically safe?

**Hint:** Streams backed by I/O resources must be closed. Use **try-with-resources** and check encoding, exceptions, read timing, memory bounds, and behavior when the file changes. Never swap syntax and assume lifecycle is handled.

## 17. Review Checklist Before Replacing a Loop with a Stream

1. **Purpose:** Is the loop filtering, mapping, searching, aggregating, or coordinating state?
2. **Actual pain point:** Is code hard to read because of `for` syntax, nesting, variable names, side effects, or too many responsibilities?
3. **Ordering:** Does the source have an encounter order, and do callers depend on order/stop points?
4. **State:** Does the current element depend on updated results from earlier elements?
5. **Short-circuiting:** Are **break**, **return**, **findFirst**, **anyMatch**, and **takeWhile** equivalent over the valid domain?
6. **Errors:** Are validation order, first exception, and post-error behavior preserved?
7. **Side effects:** Do lambdas/collectors write I/O, caches, events, audits, or external state?
8. **Result contract:** Do collection type, mutability, ordering, nulls, and duplicate keys preserve the contract?
9. **Laziness:** Is the pipeline consumed once? Does any logic assume a stage always runs?
10. **Concurrency:** Did anyone use **parallelStream()**? Are the algorithm and data safe?
11. **Resources:** If the source is a file/network resource, is it closed properly and error-guarded?
12. **Smallest fix:** Would guard clauses, Extract Function, Split Variable, or keeping `for` be clearer?
13. **Tests:** Are there tests for empty input, boundaries, duplicate elements, ordering, errors, and side effects?
14. **Evidence of benefit:** Is the resulting code easier to read/review/test, or merely shorter and “more modern”?

## Key Takeaways

- **Confusing Loops signals confusion in intent, state, and control**, not a mandate to delete every **for** loop.
- **Streams fit clear, independent data transformations with minimal side effects**; explicit loops are often better for order-dependent state, fail-fast errors, or complex resource cleanup.
- **Guard clauses, renaming, and extracting helpers can resolve the smell without changing traversal style.** A long lambda holding the old logic is not a real improvement.
- **Contract preservation covers more than element contents:** ordering, stopping branches, exceptions, mutability, nulls, duplicate keys, side effects, and resources.
- **Do not infer performance from syntax**, especially with **parallelStream()**. Choose an approach using context, tests, maintainability, and representative measurements, avoiding turning every loop into an unreadable expression.
