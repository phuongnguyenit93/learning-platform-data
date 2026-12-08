# Measuring Initialization and Allocation Costs When Real Performance Issues Arise

**Chapter:** Costs and Trade-offs  
**Topic:** `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` — Learning Abstract Factory in Design Patterns.

## Learning objectives

After this lesson, you will be able to:

- Identify the real costs that can arise when using **Abstract Factory**: factory selection, product creation, resource initialization, memory allocation, and garbage collection (GC) impact.
- Distinguish **one-time startup costs** from **repeated costs on a hot path**, avoiding optimization based solely on interface counts or `new` calls.
- Design a measurement with a **baseline**, fair comparison scenarios, and metrics aligned with actual performance symptoms.
- Use a Java example to observe elapsed time and allocated bytes on a single thread while understanding the limits of illustrative measurements.
- Know when to use **JMH**, **Java Flight Recorder (JFR)**, allocation profilers, and realistic load tests; choose optimizations without breaking contracts or product lifecycles.

## 1. Does Abstract Factory slow down an application?

**Abstract Factory** defines an interface for creating a **family of related products**. For instance, a Java application has two UI component types: `Button` and `Checkbox`. The `Light` and `Dark` families each provide both types:

| Family | `Button` | `Checkbox` | Factory |
| --- | --- | --- | --- |
| Light | `LightButton` | `LightCheckbox` | `LightUiFactory` |
| Dark | `DarkButton` | `DarkCheckbox` | `DarkUiFactory` |

A screen receives `UiFactory`, then requests `createButton()` and `createCheckbox()`. The code introduces extra abstraction and interface calls compared to calling `new LightButton()` directly. However, you cannot conclude from a class diagram alone that **runtime cost is high**. The JVM can inline virtual calls, optimize non-escaping objects, and allocate small objects quickly; actual optimizations depend on JIT compilation, program state, and how objects are used.

What usually matters is **instantiation frequency** or **work performed inside creation**:

- Is the factory selected once at application startup or looked up on every request?
- Does each call to `createButton()` merely instantiate a lightweight object, or does it also load fonts, read files, open network connections, or parse configuration?
- Does every render create thousands of new products, or can stateless objects be reused?
- Does the allocation rate trigger frequent GC cycles or increase user-facing latency?

**Principle:** measure when **concrete performance symptoms and requirements exist**, then optimize the identified root cause. Neither abandon Abstract Factory merely because it adds an interface, nor cache every object blindly by intuition.

## 2. Decomposing costs before measuring

Within the initialization flow of a screen, several stages can be distinguished:

```mermaid
flowchart TD
    A["Read config / select theme"] --> B["Select concrete UiFactory"]
    B --> C["createButton() and createCheckbox()"]
    C --> D["Assemble Screen"]
    D --> E["Render / handle interaction"]
    E --> F["Objects lose references and GC runs when needed"]
```

| Cost item | Example | Frequency to determine | How to measure? |
| --- | --- | --- | --- |
| **Selecting factory** | Read `theme`, look up registry, find plugin | At startup, per request, or per render? | Tracing, CPU profiler, per-step measurement |
| **Creating factory** | `new LightUiFactory()`, initialize caches/resources | Once per application or repeatedly? | Initialization time, instance count |
| **Creating products** | `new LightButton()`, `new LightCheckbox()` | Per screen, per request, or per frame? | Allocation profiler, time/op |
| **Heavy resources** | Open connections, load files, build templates, create threads | Once or repeatedly? | Tracing, CPU sampling, I/O metrics |
| **Wiring object graph** | `new PreferencesScreen(button, checkbox)` | Per screen or use case | CPU time, object count |
| **Garbage collection** | Reclaiming short-lived products | Depends on allocation pressure and heap | GC logs/JFR, pause time, allocation rate |

An **analytical expression**, not an exact measurement formula for every situation:

```text
Processing time ≈ factory selection time
                + product creation time
                + wiring time
                + product usage time
                + indirect effects from GC / I/O / CPU scheduling
```

Stage timings can overlap, be optimized away by JIT, or suffer OS noise. Therefore, separate **end-to-end operation latency measurements** from **per-component measurements**.

### Three easily confused memory concepts

- **Allocation rate (bytes/second):** total bytes allocated over a time interval. Objects may be garbage-collected shortly afterward.
- **Allocation per operation (bytes/op):** allocated bytes divided by the number of equivalent operations; useful when comparing two wiring approaches.
- **Live heap / retained size:** memory still held by live references; reducing allocations via caching can **increase** long-lived retained memory.

For example, creating a new `Button` per request may increase bytes/op without substantially increasing live heap if the objects are short-lived. Caching every `Button` can lower bytes/op while retaining more data, or accidentally sharing state across users.

## 3. When should you start measuring?

Measure when verifiable symptoms appear, such as:

1. **Latency exceeds targets:** screen-open time or request p95/p99 climbs as widget/order counts grow.
2. **GC causes impact:** pause times, collection counts, or allocated bytes/second rise with load.
3. **Slow startup or config switching:** choosing a factory triggers repeatedly loading heavy resources.
4. **Profiler reveals an allocation hot spot:** product constructors or `create...()` methods account for a notable share of allocations on a hot path.

Before changing the design, record a **baseline**: JDK version, JVM flags, hardware, workload profile, operation counts, latency, throughput, bytes/op, and GC data if available. For example, a requirement might be "p95 screen-open time under 100 ms with 200 components at a specified concurrency"; thresholds must come from actual application needs, not a universal number across all projects.

If the application shows no symptoms and allocation profiling reveals time is spent mainly in I/O or rendering, replacing Abstract Factory with direct constructors will usually not fix the bottleneck.

## 4. Designing experiments to pinpoint exact costs

Instead of randomly comparing "code with pattern" vs. "code without pattern," vary **one factor per scenario**:

| Scenario | Factory selection decision | Products | Hypothesis to test |
| --- | --- | --- | --- |
| **A — New factory per iteration** | Create `FreshUiFactory` on every iteration | Create new `Button` and `Checkbox` every iteration | Is repeated factory instantiation significant? |
| **B — Shared factory** | Create `FreshUiFactory` once | Still create new products every iteration | Isolate factory selection/lifecycle cost from product cost |
| **C — Reuse stateless products** | Create `CachedUiFactory` once | Return the same pre-created products | Is product allocation significant? |

All three scenarios use the same `Screen` type and identical product-usage work. If one of the products holds **per-user state** (for example, a checkbox with a mutable `checked` field), scenario C is **no longer functionally equivalent**. You cannot use C's faster result to justify sharing objects incorrectly in business logic.

In real applications, you may also need scenario **D — factory returning pooled products** or **E — factory loading resources lazily**, but only when system functionality truly warrants it.

## 5. Java 8 example: observing time and allocated bytes

The example below uses lightweight products with byte arrays **representing style data**. These products hold no user state, do not expose the byte array, and only return read values, so they can be reused within the scope of this illustration.

The program measures:

- **Elapsed time** via `System.nanoTime()`.
- **Bytes allocated by the current thread** via `com.sun.management.ThreadMXBean` if the JVM supports it and permits enabling measurement.
- **Checksum** and a `volatile` reference to keep results observable, reducing the chance that JIT eliminates the entire workload. These anti-optimization mechanisms also have overhead and affect results.

Save all code below into **`FactoryAllocationMeasurementDemo.java`**. The code targets JDK 8 with `com.sun.management.ThreadMXBean` (typically present in HotSpot/OpenJDK builds); if the JVM does not support per-thread allocation tracking, the program still prints elapsed time and `N/A` for memory.

```java
import java.lang.management.ManagementFactory;
import java.util.Locale;
import com.sun.management.ThreadMXBean;

// Two abstract products.
interface Button {
    int renderUnits();
}

interface Checkbox {
    int renderUnits(boolean checked);
}

// Abstract Factory: each concrete factory creates the same product family.
interface UiFactory {
    Button createButton();
    Checkbox createCheckbox();
}

// "Light" products only read style data allocated during construction.
final class LightButton implements Button {
    private final byte[] styleData = new byte[128];

    @Override
    public int renderUnits() {
        return styleData.length;
    }
}

final class LightCheckbox implements Checkbox {
    private final byte[] styleData = new byte[96];

    @Override
    public int renderUnits(boolean checked) {
        return styleData.length + (checked ? 1 : 0);
    }
}

// Factory always creates new products.
final class FreshUiFactory implements UiFactory {
    @Override
    public Button createButton() {
        return new LightButton();
    }

    @Override
    public Checkbox createCheckbox() {
        return new LightCheckbox();
    }
}

// Factory caches products that carry no user state.
final class CachedUiFactory implements UiFactory {
    private final Button button = new LightButton();
    private final Checkbox checkbox = new LightCheckbox();

    @Override
    public Button createButton() {
        return button;
    }

    @Override
    public Checkbox createCheckbox() {
        return checkbox;
    }
}

// Client knows only the abstract products.
final class Screen {
    private final Button button;
    private final Checkbox checkbox;

    Screen(Button button, Checkbox checkbox) {
        this.button = button;
        this.checkbox = checkbox;
    }

    int renderUnits() {
        return button.renderUnits() + checkbox.renderUnits(true);
    }
}

public final class FactoryAllocationMeasurementDemo {
    private static volatile Screen lastScreen;
    private static volatile long lastChecksum;

    enum Mode {
        FACTORY_EACH_SCREEN,
        SHARED_FACTORY_FRESH_PRODUCTS,
        SHARED_FACTORY_CACHED_PRODUCTS
    }

    private static ThreadMXBean allocationBean() {
        java.lang.management.ThreadMXBean raw =
                ManagementFactory.getThreadMXBean();
        if (!(raw instanceof ThreadMXBean)) {
            return null;
        }

        ThreadMXBean bean = (ThreadMXBean) raw;
        if (!bean.isThreadAllocatedMemorySupported()) {
            return null;
        }

        try {
            if (!bean.isThreadAllocatedMemoryEnabled()) {
                bean.setThreadAllocatedMemoryEnabled(true);
            }
            return bean.isThreadAllocatedMemoryEnabled() ? bean : null;
        } catch (SecurityException | UnsupportedOperationException error) {
            return null;
        }
    }

    private static long runScenario(Mode mode, int iterations) {
        UiFactory shared = null;
        if (mode == Mode.SHARED_FACTORY_FRESH_PRODUCTS) {
            shared = new FreshUiFactory();
        } else if (mode == Mode.SHARED_FACTORY_CACHED_PRODUCTS) {
            shared = new CachedUiFactory();
        }

        long checksum = 0;
        for (int i = 0; i < iterations; i++) {
            UiFactory factory = mode == Mode.FACTORY_EACH_SCREEN
                    ? new FreshUiFactory() : shared;

            Screen screen = new Screen(
                    factory.createButton(), factory.createCheckbox());
            checksum += screen.renderUnits();
            lastScreen = screen;
        }
        lastChecksum = checksum;
        return checksum;
    }

    private static long allocated(ThreadMXBean bean, long threadId) {
        return bean == null ? -1 : bean.getThreadAllocatedBytes(threadId);
    }

    private static void measure(
            Mode mode, int iterations, ThreadMXBean bean, long threadId) {
        long beforeBytes = allocated(bean, threadId);
        long begin = System.nanoTime();
        long sum = runScenario(mode, iterations);
        long elapsed = System.nanoTime() - begin;
        long afterBytes = allocated(bean, threadId);

        System.out.printf(Locale.ROOT,
                "%s: %.1f ns/op",
                mode, (double) elapsed / iterations);

        if (beforeBytes >= 0 && afterBytes >= beforeBytes) {
            System.out.printf(Locale.ROOT,
                    ", %.1f bytes/op",
                    (double) (afterBytes - beforeBytes) / iterations);
        } else {
            System.out.print(", bytes/op=N/A");
        }
        System.out.println(", checksum=" + sum);
    }

    public static void main(String[] args) {
        int iterations = args.length == 0
                ? 100_000 : Integer.parseInt(args[0]);
        if (iterations <= 0) {
            throw new IllegalArgumentException("Iterations must be positive");
        }

        ThreadMXBean bean = allocationBean();
        long threadId = Thread.currentThread().getId();

        // Simple warm-up: helps load classes and trigger partial JIT optimization.
        for (Mode mode : Mode.values()) {
            runScenario(mode, 20_000);
        }

        for (Mode mode : Mode.values()) {
            measure(mode, iterations, bean, threadId);
        }
        // Keep observable results; do not depend on a fixed result.
        if (lastScreen == null || lastChecksum <= 0) {
            throw new AssertionError("Invalid result");
        }
    }
}
```

### How to run

```bash
javac -encoding UTF-8 FactoryAllocationMeasurementDemo.java
java FactoryAllocationMeasurementDemo
java FactoryAllocationMeasurementDemo 200000
```

Output will have the following **format**; `...` denotes values measured on your machine, **not standard reference numbers**:

```text
FACTORY_EACH_SCREEN: ... ns/op, ... bytes/op, checksum=...
SHARED_FACTORY_FRESH_PRODUCTS: ... ns/op, ... bytes/op, checksum=...
SHARED_FACTORY_CACHED_PRODUCTS: ... ns/op, ... bytes/op, checksum=...
```

Specific results depend on JDK version, JIT, OS, CPU, heap, GC, and background load. A single run or fixed execution order is **not enough** to claim which scenario is faster in production.

### Interpreting the measurements properly

**A and B:** both create a new `Button`, `Checkbox`, and `Screen` per iteration; they differ only in how `UiFactory` is created and held. On a JVM capable of escape analysis optimization, allocating a tiny factory may even be eliminated entirely, so bytes/op for the two scenarios can be very close.

**B and C:** both select the factory once, yet C returns the same two pre-created products. For products **permitted to be shared**, C can reduce per-iteration allocation. However, `Screen` is still newly allocated, and C's two products occupy memory retained longer. Do not apply C to widgets or objects holding per-user state.

**This measurement only illustrates observation techniques:** it has a short warm-up, one sample per scenario, a fixed measurement order, and `volatile` accesses. It is **not a reliable microbenchmark** for drawing nanosecond-level performance conclusions, nor does it measure p95/p99 latency of a real system.

Additionally, `ThreadMXBean.getThreadAllocatedBytes(...)` counts allocations **only on the specified thread** (when supported by the JVM); it does not include allocations on other worker threads, does not reflect live heap remaining after GC, and does not replace process-wide GC pressure measurements.

## 6. For serious microbenchmarks: use JMH

When a profiler shows it is genuinely necessary to isolate the cost of factory calls, product initialization, or caching, use the **Java Microbenchmark Harness (JMH)**. JMH supports multiple warm-ups, multiple measurement iterations, separate JVM forks, and result consumption to avoid common benchmarking pitfalls.

Conceptual example (requires JMH dependencies and benchmark runner configuration; **the snippet below is not part of the self-contained Java 8 file in Section 5**):

```java
// Abbreviated JMH example; requires appropriate JMH imports and setup.
@State(Scope.Thread)
public class ScreenFactoryBenchmark {
    private UiFactory factory;

    @Setup(Level.Trial)
    public void setup() {
        factory = new FreshUiFactory();
    }

    @Benchmark
    public void createScreen(Blackhole blackhole) {
        Screen screen = new Screen(
                factory.createButton(), factory.createCheckbox());
        blackhole.consume(screen);
    }
}
```

When porting this example into a benchmark project, add `org.openjdk.jmh.annotations.*` and `org.openjdk.jmh.infra.Blackhole` imports along with the JMH plugin/dependencies. This is a **structural illustration template**, not a rigid measurement recipe for every application.

Key points to preserve when designing benchmarks:

1. **Same functionality and outputs:** when comparing old/new factories, keep products and usage work equivalent.
2. **Do not place setup outside the scope being measured:** if measuring `new UiFactory()`, place it inside the benchmark method; if measuring product allocation alone, prepare the factory in `@Setup`.
3. **Keep results observable:** use `Blackhole` or JMH-supported mechanisms so JIT does not eliminate dead calculations.
4. **Sufficient warm-up, measurement, and forks:** observe variance across runs; do not conclude from a single `ns/op` number.
5. **Check allocations too:** examine bytes/op, GC activity, and costly allocation sites rather than focusing solely on call speed.
6. **Do not extrapolate single-threaded benchmarks to all production latency:** real execution paths involve resource contention, locks, network, GC, and concurrent load.

If microbenchmark numbers do not meaningfully change p95/p99 or throughput under real load, it may just be a local optimization that delivers no value to users.

## 7. Measuring in real applications: profilers and operational metrics

For repeated allocation or object-creation issues, observe from the **end-to-end operation** down to the specific code path.

| Symptom | What to measure | Reference tools/techniques |
| --- | --- | --- |
| Slow screen opening | Time from open request to screen ready, broken down by stage | Tracing, application timestamps, CPU profiler |
| High product creation rate | Allocation rate and bytes/op by call stack | JFR, allocation profiler, JMH for small parts |
| Frequent GC or long pauses | GC count, pause duration, live heap, promotion | GC logs, JFR/JMC, JVM metrics |
| Factory creates heavy resources | Connect/load/parse durations and execution counts | Tracing, structured logs, I/O profiler |
| P99 rises under load | Latency percentiles, throughput, concurrency, queueing | Load test with representative workload |
| Memory grows after adding cache | Heap dump, retained size, live instance counts | Heap profiler, heap dump analyzer |

**JFR** (Java Flight Recorder) and **JMC** (Java Mission Control) are useful for analyzing CPU, GC, and allocation events on supported JVMs. How they are enabled or integrated depends on the JDK version and distribution; on modern JDKs, `jcmd`/JVM flags or environment-specific tools can be used. Do not assume every JDK 8 distribution provides JFR via the exact same mechanism as newer JDKs.

When reading a flame graph or allocation profile, distinguish:

- **A factory appearing in a call stack** does not mean the factory is the primary culprit: heavy allocations may happen inside the product constructor it calls.
- **Object count** is not equivalent to **byte count**: one object holding a large array matters more than many tiny objects.
- **Long GC pauses** are not always caused by Abstract Factory; heap sizing, long-lived references, workload, and the collector all contribute.

Ideally, measure the same workload before and after a controlled change, checking both the **target improvement** and **side effects** such as increased live heap or state bugs.

## 8. Optimization directions and trade-off costs

### 8.1. Select the factory once at the composition root

If the theme only changes when opening the application or when the user switches themes, the composition root can create the factory and pass it into screens:

```java
UiFactory factory = chooseFactory(configuredTheme);
PreferencesScreen screen = new PreferencesScreen(factory);
```

If JSON configuration is parsed, plugins are scanned, or connections are opened on **every render**, moving that work off the hot path is usually far more impactful than eliminating an interface. However, when selection must vary per request or per tenant, never cache a global factory that mixes configuration across users.

### 8.2. Reuse **genuinely stateless objects**

Color palettes, immutable design tokens, stateless codecs, or pre-parsed configurations can be shared when the sharing scope is appropriate. This avoids repeated allocations and computations.

Yet a `Checkbox` in a real UI usually has **its own checked state, focus, and lifecycle**. Sharing a single instance between two screens allows interaction in one place to mutate the other. Caching is only valid when the object has an immutable/thread-safe contract or is explicitly designed for that sharing scope.

### 8.3. Lazy initialization for heavy resources

If a factory must create resources used only in a rare feature, initialization can be deferred until first use. For example, a factory managing a specialized rendering plugin connection can load the resource when that screen opens.

In return, you must handle thread safety, usage-time failures, first-initialization contention, and retry/cleanup policies. **Lazy** loading usually shifts when the cost is paid; it does not make the cost vanish on its own.

### 8.4. Pooling is not the default choice

For network connections or expensively initialized resources, an appropriate pool can reduce recreation costs. For small, short-lived Java objects, building a custom pool usually adds locking, lifecycle management, longer heap retention, and state-leak risks. Do not pool `Button` merely because you see many `new` calls.

### 8.5. Keep the design replaceable during optimization

If you replace `UiFactory` with scattered `new DarkButton()` calls just because a microbenchmark shows a tiny difference, you risk losing:

- The ability to swap an entire product family consistently.
- Clarity of dependency relationships and product creation scope.
- Replaceability of products in tests and support for new themes.

Evaluate whether the improvement **under real workload** is large enough to offset maintenance costs, compatibility risks, and lost flexibility. The compiler/JIT sometimes optimizes away dispatch overhead already; a profiler will tell you whether there is a real reason to make that trade-off.

## 9. Post-measurement decision matrix

| Verified observation | What to do first | What to verify after the change |
| --- | --- | --- |
| Factory is unnecessarily re-parsed/re-resolved per request | Hoist factory selection to the appropriate config scope | P95, resolve count, correct per-tenant config |
| Very lightweight product created repeatedly | Measure bytes/op and allocation stack before caching | Allocation rate, GC, and state isolation |
| Product allocation negligible; I/O dominates | Optimize I/O or resources inside the factory | End-to-end latency and correctness |
| Cache reduces bytes/op yet live heap spikes | Bound lifecycle or shrink the cache | Retained heap, GC pauses, memory footprint |
| Measurement improves only a few ns/op; p95 unchanged | Keep the readable implementation; avoid premature optimization | Re-evaluate if workload changes |
| Slow plugin initialization only at startup | Evaluate lazy vs. eager based on startup and first-use needs | Startup time and first-use latency |

There is no universal threshold such as "`X ns/op` is too slow" or "`Y bytes/op` must be cached." Worth depends on **actual frequency**, system SLOs, memory budget, and maintainability.

## 10. Common pitfalls when measuring Abstract Factory performance

| Measurement mistake | Why is it misleading? | How to fix |
| --- | --- | --- |
| Measuring once with `System.nanoTime()` | Skewed by JIT, GC, scheduling, measurement order | Use JMH for microbenchmarks; repeated runs with warm-up/forks |
| Comparing a cached factory to direct `new` doing different work | Two scenarios are not equivalent | Hold workload and product initialization points constant |
| Ignoring produced results | JIT may eliminate allocation/work | Use `Blackhole` or an appropriate observation sink |
| Using `Runtime.totalMemory() - freeMemory()` as allocated bytes | Reflects only point-in-time heap, skewed by GC | Use an allocation profiler or proper allocation counter |
| Equating allocated bytes with live heap | Dead products still count toward allocation; caches hold live heap | Measure allocation rate and retained heap separately |
| Measuring single-threaded when requests run across threads | Misses allocations on other worker threads | Use process-wide profilers or metrics |
| Ignoring GC and user-facing latency | Can look fast in microbenchmarks yet perform poorly under real load | Track end-to-end p95/p99, throughput, and GC |
| Caching products with screen-specific state | Functional bugs, race conditions, or state leaks | Reuse only when the sharing contract permits |
| Equating implementation cost with pattern cost | I/O-heavy constructors make the factory look slow | Separate factory dispatch, product init, and I/O measurements |

## 11. Practice exercises and self-check

**Question 1.** An application takes 300 ms to open a screen; a profiler shows 250 ms is spent downloading fonts over the network inside `DarkButton`. Should `UiFactory` be removed to improve performance?

**Suggested answer:** There is no evidence that interface calls are the bottleneck. Review how fonts are loaded/cached and when I/O executes; re-measure the full operation before deciding to change the pattern.

**Question 2.** Two versions have the same throughput, yet version B allocates 40 fewer bytes/op. Can B be declared better?

**Suggested answer:** Not enough evidence. Consider GC, p95/p99, live heap, complexity, thread safety, and functionality. A difference in bytes/op is only significant when multiplied by a sufficiently high operation rate and backed by observable impact.

**Question 3.** Why was `CachedUiFactory` in the example allowed to share `LightCheckbox`, whereas a real checkbox with `checked` state should not be shared arbitrarily?

**Suggested answer:** The demo checkbox only uses style data and the call's `checked` parameter without storing internal state. A stateful checkbox can leak one screen's or user's selection to another; caching changes its semantics.

**Question 4.** Why is measuring `System.nanoTime()` inside a `for` loop insufficient to conclude "Abstract Factory is 5 ns slower than a direct constructor"?

**Suggested answer:** The JVM has JIT, inlining, escape analysis, warm-up, GC, and noise factors. Benchmarks that do not control for these may measure environmental variance rather than the cost of the pattern itself. JMH and real-load measurements are more appropriate.

**Hands-on Exercise A.** Run `FactoryAllocationMeasurementDemo` with multiple iteration counts (e.g., 100,000 and 200,000) and repeat in fresh JVM processes. Record time and bytes/op. Explain why results are not constant and why a single run should not be used to claim an optimization.

**Hands-on Exercise B.** Modify `LightCheckbox` to have a mutable `boolean checked` field. Describe a scenario where two screens receive the same instance via `CachedUiFactory`. Identify the shared-state bug and propose caching only the immutable style data while still creating a separate checkbox per screen.

**Hands-on Exercise C.** Suppose a profiler measures 5 MB/second allocated in `createButton()`, yet GC is negligible and latency lies in the database. Which change will you prioritize, and which metrics will you measure to justify the decision?

**Suggested answer:** Prioritize the bottleneck affecting latency targets, likely database queries or I/O mechanisms. Measure end-to-end latency and throughput before/after; revisit `createButton()` only if there is evidence it materially impacts SLOs or memory.

## Conclusion

The cost of **Abstract Factory** is only meaningful when framed by **object-creation frequency, allocation levels, resource initialization work, and real performance requirements**. First identify the problem using a baseline and profiler; only then use smaller measurements to separate factory selection cost from product creation cost. A shared factory can avoid repeated configuration work; caching immutable products can cut allocations yet increases live heap and risks bugs if misapplied to stateful objects. Use JMH when microbenchmark conclusions are needed, and use real-application metrics to decide whether to trade design clarity, product-family replaceability, and maintenance cost.
