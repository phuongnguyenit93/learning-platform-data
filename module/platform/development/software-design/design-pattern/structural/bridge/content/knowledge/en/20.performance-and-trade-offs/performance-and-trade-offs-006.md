# Measuring Performance With Representative Scenarios Before Optimizing Bridge Structure

## Learning Objectives

After this lesson, you will be able to:

- Identify runtime costs that can arise when the Abstraction delegates through the Implementor.
- Distinguish dispatch cost from real backend costs such as I/O, network, or hardware.
- Design fair benchmarks to compare direct call paths and Bridge call paths.
- Use JMH to measure execution time, throughput, and initialization cost.
- Weigh performance alongside extensibility, testability, and maintainability before optimizing.

## What Costs Can Bridge Introduce?

Bridge connects the Abstraction to the Implementor through composition. A business call typically flows from the client to the Abstraction, and the Abstraction then invokes a method through the Implementor reference. Compared to performing every operation directly in a single class, this structure can add a delegation step or a virtual method call.

For example, when a client calls `remote.volumeUp()`, the flow might be:

1. The client calls a method on `RemoteControl`.
2. `RemoteControl` reads the volume level via `Device.volume()`.
3. `RemoteControl` computes the new level.
4. `RemoteControl` calls `Device.setVolume(level)`.
5. The Concrete Implementor executes the device operation.

Potential costs include:

- **Indirect calls:** the Abstraction invokes through an interface or abstract class rather than calling a concrete method directly.
- **Extra reference:** each Abstraction typically holds an Implementor reference.
- **Object graph initialization:** the composition root may construct separate Abstraction and Concrete Implementor objects.
- **Coordination overhead:** a high-level behavior may invoke multiple Implementor operations or transform data between both sides.

These are possibilities to measure, not proof that Bridge is inherently slow. On the JVM, the JIT compiler can inline methods and optimize interface calls when call sites have stable runtime types. A small, monomorphic, easily inlined Bridge can have very low runtime overhead. Call sites encountering many implementation types, allocating many objects, or performing heavy coordination logic can incur more noticeable costs.

## Separating Bridge Cost From Backend Cost

In real systems, the time spent doing actual work usually far exceeds the time spent delegating between classes. A renderer may construct SVG strings in memory or send commands to a remote service. A repository may write files, call the network, or wait on a database.

If an Implementor operation takes several milliseconds due to I/O, one extra interface call usually accounts for a tiny fraction of total time. If the operation is only a tiny arithmetic calculation called millions of times, dispatch and allocation costs may matter more.

| Component | Example | How to inspect |
|---|---|---|
| Dispatch and delegation | Calling `Device.setVolume()` via an interface | Compare against a direct call path doing the same work |
| Abstraction logic | Computing `Math.min(100, volume + 10)` | Measure separately if this is on the hot path |
| Concrete Implementor logic | Transforming data or building device commands | Benchmark separately and profile |
| I/O or hardware | Writing files, sending HTTP, controlling a device | Measure latency and throughput at the integration level |
| Object graph creation | Constructing Remote and Device | Measure separately if creation frequency is significant |
| Memory | Objects, buffers, and intermediate data | Observe allocation rate, heap, and GC |

Do not conclude that Bridge is the cause of latency merely because a request passes through multiple classes. Profile to find what actually consumes CPU, allocates memory, or waits on I/O.

## Defining Benchmark Questions Before Writing Code

A useful benchmark starts with a testable hypothesis:

- Does calling through `Device` differ significantly from calling the device class directly?
- Does a call site seeing a single Concrete Implementor behave differently from one seeing multiple implementations?
- Is constructing Remote and Device per request substantially more expensive than reusing the object graph?
- Does an Abstraction coordinating multiple operations increase allocations or processing time in a real workload?

Explicitly define the metrics to observe:

- **Latency:** time to complete an operation or sequence of operations.
- **Throughput:** operations completed per unit of time.
- **Allocation rate:** memory allocated over time or per operation.
- **GC behavior:** frequency and duration of garbage-collection pauses.
- **CPU utilization:** share of CPU used for the work.
- **Tail latency:** percentiles such as p95 or p99 in systems under load with variable latency.

Not every benchmark needs to measure every metric. For a small dispatch measurement, average time and allocation may suffice for an initial hypothesis. For services under concurrent load, throughput and tail latency are also crucial.

## Designing a Fair Comparison

To compare Bridge with a direct call path, both sides must perform the exact same work. If the direct version only reads a field while the Bridge version adds validation, logging, and data conversion, the results cannot be used to draw conclusions about Bridge overhead.

A dispatch benchmark should hold the following equivalent:

1. Same input data and initial state.
2. Same algorithm and number of business operations.
3. Same Concrete Implementor type if the goal is to isolate interface-call overhead.
4. Same result consumption so the compiler does not eliminate unobservable work.
5. Same JVM, runtime flags, machine, and background load.
6. Separate initialization from operation measurements if the application reuses objects over long periods.

You should also measure a polymorphic scenario if production uses multiple Concrete Implementors at the same call site. A benchmark using only one implementation represents the monomorphic case; it cannot fully answer questions about call sites with multiple runtime types.

## Using JMH Instead of Manual Timing

JMH (Java Microbenchmark Harness) is the dedicated tool for writing JVM microbenchmarks. JMH manages warmup, measurement iterations, forks, and result collection. These mechanisms help avoid common distortions caused by JIT compilation, dead-code elimination, constant folding, and JVM state.

Do not measure by wrapping a short loop in `System.nanoTime()` and taking an average. Results can be skewed by warmup, JIT compilation, scheduling, GC, and the cost of measurement itself.

The example below compares two paths executing the same sequence of operations: setting volume to 40, increasing by 10, and reading the result. One path holds the concrete device type; the other holds the Implementor through the `Device` interface. Objects are created in setup so the benchmark focuses on runtime operations.

### JMH Benchmark Code

The example requires JMH dependencies in your benchmark module, including `jmh-core` and the `jmh-generator-annprocess` annotation processor.

```java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(2)
@State(Scope.Thread)
public class BridgeDispatchBenchmark {

    private InMemoryDevice directDevice;
    private InMemoryDevice bridgeDevice;
    private DirectControl direct;
    private BridgeControl bridge;

    @Setup(Level.Trial)
    public void setUp() {
        directDevice = new InMemoryDevice();
        bridgeDevice = new InMemoryDevice();
        direct = new DirectControl(directDevice);
        bridge = new BridgeControl(bridgeDevice);
    }

    @Benchmark
    public int directConcreteDispatch() {
        direct.setVolume(40);
        direct.volumeUp();
        return direct.volume();
    }

    @Benchmark
    public int bridgeInterfaceDispatch() {
        bridge.setVolume(40);
        bridge.volumeUp();
        return bridge.volume();
    }

    interface Device {
        int volume();
        void setVolume(int level);
    }

    static final class InMemoryDevice implements Device {
        private int volume;

        @Override
        public int volume() {
            return volume;
        }

        @Override
        public void setVolume(int level) {
            volume = level;
        }
    }

    // Baseline: concrete-typed reference.
    static final class DirectControl {
        private final InMemoryDevice device;

        DirectControl(InMemoryDevice device) {
            this.device = device;
        }

        void setVolume(int level) {
            device.setVolume(level);
        }

        void volumeUp() {
            device.setVolume(Math.min(100, device.volume() + 10));
        }

        int volume() {
            return device.volume();
        }
    }

    // Bridge-like path: Abstraction depends on the Implementor contract.
    static final class BridgeControl {
        private final Device device;

        BridgeControl(Device device) {
            this.device = device;
        }

        void setVolume(int level) {
            device.setVolume(level);
        }

        void volumeUp() {
            device.setVolume(Math.min(100, device.volume() + 10));
        }

        int volume() {
            return device.volume();
        }
    }
}
```

Both benchmark methods return the volume value so JMH consumes the result. Each invocation performs the same sequence of operations and ends at level 50. `@Setup(Level.Trial)` constructs the object graph before measurement iterations, so initialization cost is not folded into per-invocation time.

This is a monomorphic dispatch benchmark: each `Device` field points only to `InMemoryDevice`. The JVM can recognize the stable runtime type and inline the interface calls. The result answers the question for an Abstraction paired with one stable implementation; it does not represent every Bridge system.

The direct path is a minimal baseline for comparing calls to the same device class. It is not a full business design replacement for Bridge. Its purpose is to isolate differences related to reference types and delegation structure.

### Running the Benchmark and Reading Results

When JMH is configured in a Maven project, you can package the benchmark into an executable jar and run the benchmark class. Artifact names and jar paths depend on project configuration:

```bash
java -jar target/benchmarks.jar BridgeDispatchBenchmark
```

JMH executes warmup and measurement according to the annotations. The AverageTime summary table typically reports mean time per operation; lower values indicate faster completion under the measured conditions.

Do not look at a single number alone. Check:

- Are results consistent across forks?
- Is error or variance large relative to the observed difference?
- Were there background processes, CPU throttling, or unusual GC activity?
- Does the difference reproduce on the target machine and JVM version?
- Does the result affect latency or throughput that users actually observe?

If both paths fall within measurement error of each other, there is no compelling evidence that Bridge dispatch makes a meaningful difference in this scenario. If there is a reproducible difference, profile to determine whether it comes from dispatch, allocations, differing logic, or benchmark conditions.

## Also Measuring the Polymorphic Case

In production, a `RemoteControl` may be constructed with a TV or a Radio. If the same call site inside `RemoteControl` frequently encounters multiple Concrete Implementor classes, the call site may become polymorphic or megamorphic depending on type count and runtime profile.

To evaluate that scenario:

- Create at least two Concrete Implementors with equivalent operation cost.
- Use a call distribution close to production, such as 80% TV and 20% Radio if that matches real traffic.
- Keep the same data distribution across runs.
- Do not place extra `if` branches or device-selection logic on only one side of the benchmark.
- Profile to check whether the JIT inlines or uses an inline cache at the call site.

Polymorphic benchmarks must be designed carefully because choosing the implementation itself can introduce branches and array accesses. Measure a matching baseline that performs the same element selection if you need to isolate selection overhead from dispatch. Do not treat a synthetic benchmark with an arbitrary type distribution as representative of production.

## Measuring Initialization Separately From Operation Cost

Bridge typically creates one Abstraction object and one Implementor object. However, these objects are often instantiated once at the composition root and reused across many requests. If a benchmark constructs the entire object graph on every invocation while production reuses instances, results will exaggerate steady-state cost.

If the application genuinely creates a Bridge per request or per session, measure initialization separately. For example, add benchmark methods that return newly constructed objects:

```java
@Benchmark
public BridgeControl createBridgeGraph() {
    return new BridgeControl(new InMemoryDevice());
}

@Benchmark
public DirectControl createDirectGraph() {
    return new DirectControl(new InMemoryDevice());
}
```

Place these methods in the benchmark class with visibility matching the nested classes. Return the objects so JMH observes the allocation. This measurement answers questions about allocation and wiring, not the time to call `volumeUp()` once objects already exist.

If the backend opens connections or initializes an SDK, measure startup time in a separate benchmark or integration performance test. Do not bundle network, DNS, TLS, or driver initialization into a microbenchmark aimed at comparing dispatch.

## Measuring Allocation and Garbage Collection

A simple Bridge usually adds only one reference to an Implementor; holding a reference does not itself allocate on every call. Allocation increases when code constructs new objects on the hot path, such as wrappers, collections, buffers, or conversion objects per operation.

Use JMH's built-in profilers or tools like Java Flight Recorder to observe allocation and GC. Check:

- Bytes allocated per operation.
- Object creation rate per request.
- GC frequency and pause time.
- Which objects account for the bulk of allocations.
- Whether buffers or objects can be safely reused.

Do not optimize by sharing a stateful object across threads if doing so violates semantics or introduces race conditions. Implementor lifecycle and thread safety must obey the application contract.

## Measuring Representative System-Level Workloads

Microbenchmarks answer narrow questions about small pieces of code. They do not replace use-case-level benchmarks. An application using Bridge to export reports should be measured with workloads reflecting real behavior:

- Small, medium, and large report sizes.
- Concurrent export rates.
- Real renderers or backends.
- Realistic input data and formatting complexity.
- Time to generate content, write files, or transmit data.
- Errors, retries, and timeouts if the backend can fail.

For a device-control service, measure both command dispatch time and device response time. If a device responds in 40 ms, a few nanoseconds of dispatch difference between two code layouts is not where optimization will have the biggest impact.

| Goal | Appropriate metric |
|---|---|
| Reduce processing time of an internal command | Average time or latency distribution |
| Increase requests processed per second | Throughput |
| Reduce memory under high load | Allocation rate, heap, and GC |
| Meet p99 requirements | Tail latency under production-like load |
| Reduce startup time | Startup time and dependency initialization time |

## Non-Runtime Trade-offs of Bridge

Performance is not the only criterion. Bridge can increase type count and object-graph relationships, but in return it isolates change and allows both dimensions to be tested independently.

| Aspect | Benefit | Cost or risk |
|---|---|---|
| Extensibility | Add abstractions or implementations with minimal impact on the other side | Must maintain a stable Implementor contract |
| Testing | Can inject fakes or stubs to test the Abstraction | Needs contract tests for each Concrete Implementor |
| Maintainability | Business logic and backend details have clear boundaries | Readers must understand the roles and delegation flow |
| Class count | Avoids combinatorial class growth across both dimensions | Adds interfaces, base classes, and factories |
| Runtime | JIT may optimize interface calls; backends are swappable | May add dispatch, allocation, and indirection overhead |
| Lifecycle | Composition root manages implementations centrally | Must define scope, ownership, and thread safety |

If there is only one abstraction, one implementation, and no plan to expand, Bridge may introduce unnecessary structure. When two dimensions change independently and combinations multiply, structural overhead can be paid back through maintainability and evolution speed.

## Avoiding Common Benchmarking Pitfalls

Several mistakes make conclusions about Bridge unreliable:

- **Measuring before warmup:** initial calls can include class loading, JIT compilation, and runtime initialization.
- **Putting too little work in a manual loop:** timer overhead and compiler optimizations can dominate the work being measured.
- **Comparing non-equivalent code:** differing algorithms, data, or call counts mean the benchmark no longer isolates Bridge.
- **Letting the compiler eliminate results:** if results are not consumed, the JIT may optimize away part or all of the computation.
- **Running only once:** scheduling, CPU thermals, GC, and background processes can skew results.
- **Mixing startup with steady state:** constructing the object graph in an operation benchmark even though production reuses objects.
- **Using a single runtime type to generalize across all call sites:** monomorphic benchmarks do not represent polymorphic call sites.
- **Optimizing for meaningless numbers:** tiny microbenchmark differences may have no impact on user-observed latency or throughput.

## Decision Workflow: Should You Optimize Bridge?

You can apply the following sequence before altering your design:

1. **Identify the slow use case.** Use metrics or profiling to locate the execution path that actually has an issue.
2. **Form a concrete hypothesis.** For example, allocating wrappers per request may be increasing GC pressure.
3. **Create a baseline.** Measure the current version with documented workload, JVM, and environment settings.
4. **Design an isolated measurement.** Compare two paths doing equivalent work, separating startup from steady state.
5. **Measure repeatedly.** Use warmup, measurement iterations, and multiple forks; inspect variance and stability.
6. **Profile when differences appear.** Determine whether cost comes from dispatch, allocations, backend logic, or I/O.
7. **Try small optimizations.** Change only the identified bottleneck while preserving the Bridge contract.
8. **Re-measure a representative workload.** Verify that microbenchmark gains translate into system-level benefits.
9. **Evaluate trade-offs.** Weigh performance gains against complexity, substitutability, and maintenance cost.

Optimizations such as cutting hot-path allocations, safely reusing objects, or consolidating tiny operations can be worthwhile when profiles prove they matter. Do not remove interfaces or merge both dimensions back together merely out of an assumption that an interface call must be slow.

## Key Takeaways

Bridge can add a delegation layer, a reference, and initialization overhead, yet the JIT can optimize many interface calls when runtime types are stable. Use JMH for microbenchmark questions and representative workloads for system-level performance. Separate dispatch, business logic, allocations, startup, and I/O into appropriate measurements. Only optimize when there is evidence of a bottleneck and measurable benefit, while accounting for the extensibility, testability, and maintainability Bridge provides.