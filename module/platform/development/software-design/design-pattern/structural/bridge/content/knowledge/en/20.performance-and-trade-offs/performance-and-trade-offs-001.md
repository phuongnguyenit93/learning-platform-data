# Evaluating Delegation and Object Allocation Costs in Real-World Usage

Bridge adds a layer of indirection and a delegation step: the Abstraction holds an Implementor via composition and invokes operations on the interface. This can introduce an extra indirection and an additional object in the object graph. However, you cannot conclude that Bridge is slow merely from the number of method calls or classes in a diagram. The JVM can optimize polymorphic calls, while allocation cost depends on how the application creates and manages objects.

Performance evaluation should separate three questions:

1. **Hot-path cost:** How much extra does a call through Abstraction/Implementor cost compared to a direct implementation?
2. **Object creation and retention cost:** How much larger does Bridge make the object graph, how long do the objects live, and what GC pressure do they create?
3. **Actual work cost:** Is the work of formatting, I/O, computation, locking, or device communication significantly larger than the delegation step?

Only measuring under a representative workload tells you whether the trade-off matters for your application.

## Costs Bridge Can Introduce

Suppose `RemoteControl` holds a `Device` and delegates the power-on operation:

```java
interface Device {
    void powerOn();
}

class Tv implements Device {
    @Override
    public void powerOn() {
        // Send power-on command to the device.
    }
}

class RemoteControl {
    private final Device device;

    RemoteControl(Device device) {
        this.device = java.util.Objects.requireNonNull(device);
    }

    void turnOn() {
        device.powerOn();
    }
}
```

Compared to a direct call `tv.powerOn()`, the Bridge call path adds the `RemoteControl.turnOn()` call and the `Device.powerOn()` interface call. The Abstraction also holds an extra reference to the implementor. These are potential sources of overhead, though the actual impact depends on the JVM, the runtime types of the objects, and the work performed by the method.

| Source of cost | What actually happens | When to care |
|---|---|---|
| Extra reference | The abstraction holds a field pointing to the Implementor. | When a very large number of abstractions exist simultaneously and memory is constrained. |
| Indirection / delegation | The call goes through the abstraction and then to the implementor interface. | When the operation is tiny and called extremely frequently in a hot loop. |
| Dynamic dispatch | The JVM selects the method based on the implementor's runtime class. | When the call site sees many runtime types and JIT optimization becomes harder. |
| Object graph creation | The application creates the abstraction and concrete implementor separately. | When creating pairs of objects per element or per request at a high rate. |
| Temporary allocations | Code may allocate a request, wrapper, lambda, or collection on every delegation. | When a profiler shows significant allocation rate and GC pauses. |
| Lifecycle management | Objects may hold references to a device, session, or resource. | When objects live longer than expected or hold unreleased resources. |

It is important to distinguish **a reference field** from **an allocation**. Calling `device.powerOn()` does not by itself allocate a new `Device`. Allocation happens when code constructs objects, such as `new Tv()` or `new Command(...)`, not simply because delegation occurs.

## Runtime Cost Is Not the Same as Class Count

Bridge can reduce the number of combinatorial classes you need to write, but class count and instance count are two different quantities. An application might have only two concrete implementor classes yet allocate millions of instances if every request constructs a new simulated device. Conversely, an application can have many classes while creating only a few instances over its lifetime.

With one remote and one device, the object graph typically has at least two objects:

```mermaid
flowchart LR
    C[Client] --> R[RemoteControl]
    R -->|Device field| D[Tv]
    D --> S[Device state]
```

If the legacy system had a single `RemoteForTv` class combining both roles in one instance, switching to Bridge can increase the number of instances created from one to two. However, if the device already exists independently and is shared by multiple remotes, Bridge only adds the abstraction instance and one reference. Therefore, measure the actual object graph rather than inferring cost from a UML diagram.

## Delegation and Dynamic Dispatch on the JVM

An interface call can carry dispatch overhead, but the JVM's JIT compiler can optimize many cases. When a call site consistently sees only one implementor type (a monomorphic call site), the JVM can determine the concrete type, inline the method, or apply other optimizations. When a call site sees multiple types (polymorphic or megamorphic), optimization can be harder, though the outcome depends on the runtime profile and the JVM.

Therefore:

- Do not assume every interface call is significantly slower than a concrete call.
- Do not assume the JIT will always inline every call. Check benchmark results and profiles of the real application.
- Do not add `instanceof`, casts, or a `switch` over concrete classes just to avoid a small interface call; type branching can complicate code and limit extensibility.
- Do not mark every class and method `final` purely in hopes of a speedup. Use `final` when it is the right decision for contracts and extensibility; let the JIT optimize based on the real runtime profile.

If each delegation performs I/O, a database query, or a device API call, that cost usually dwarfs an in-process method call. In such cases, optimizing the dispatch step rarely produces a noticeable change in end-to-end latency.

## Object Allocation: When to Create and How Long to Live?

Bridge does not force creating a new implementor on every call. Creation timing should follow the lifecycle and state of the implementation:

| Implementor kind | Typical appropriate management | Notes |
|---|---|---|
| Stateless, thread-safe | Can be shared at application scope or as a container singleton. | Do not store per-request data in mutable fields. |
| Per-request stateful | Create per request or use case. | Ensure state does not leak across requests. |
| Holds resources like socket/session | Create per resource scope and close promptly. | Define clear ownership and release responsibilities. |
| Lightweight, cheap to create, short-lived | Allocate normally when needed. | No need for an object pool unless allocation pressure is measured. |

An inefficient pattern is creating the entire abstraction/implementor pair on every call:

```java
byte[] render(Request request) {
    ReportRenderer renderer = new HtmlReportRenderer();
    ReportView report = new SalesReport(renderer, request.getRevenue());
    return report.generate();
}
```

This snippet can make sense if each renderer/report carries per-request state. But if `HtmlReportRenderer` is stateless and thread-safe, it can be created once at the composition root and shared. `SalesReport` can still be created per request because it holds the specific report data.

```java
final class ReportService {
    private final ReportRenderer renderer;

    ReportService(ReportRenderer renderer) {
        this.renderer = java.util.Objects.requireNonNull(renderer);
    }

    byte[] render(Request request) {
        ReportView report =
                new SalesReport(renderer, request.getRevenue());
        return report.generate();
    }
}
```

Here the renderer is created and injected once; each report still carries its own data. Only share an implementor when its contract and implementation are genuinely safe for sharing. If a backend holds mutable state per document, use an appropriate scope or separate the state into its own object.

## Avoiding Unnecessary Allocations on the Hot Path

An interface method does not allocate objects on its own. Allocations typically come from the design around the call, such as constructing a wrapper or request object on every invocation:

```java
void draw(Point point) {
    backend.draw(new DrawRequest(point.x(), point.y(), "red"));
}
```

If `DrawRequest` merely bundles a few values and is created millions of times in a hot loop, measure the allocation rate first. You can pass the values directly if the contract remains clear:

```java
void draw(Point point) {
    backend.draw(point.x(), point.y(), "red");
}
```

However, do not eliminate value objects solely to save a hypothetical allocation. A request object can make the contract clearer and easier to evolve, and in some cases the JIT can optimize it away via escape analysis or scalar replacement. Keep the maintainable structure until a profiler shows that the allocation is actually a problem.

Ways to reduce allocation to consider when backed by evidence:

- Reuse stateless, thread-safe implementors instead of recreating them on every operation.
- Create wrappers or converters at the right scope rather than repeatedly inside a hot loop when safe reuse is possible.
- Avoid allocating temporary collections just to forward one or two values.
- Avoid creating lambdas, streams, or formatted strings on the hot path if they cause significant allocations and a simpler alternative exists.
- Do not retain object graphs longer than needed; release references to resources once done.

Object pooling is not the default choice. Pooling can introduce synchronization, state management overhead, and the risk of reusing an object while references to it still exist. For many small Java objects, allocation and collection in the young generation are already well optimized. Only use a pool when representative benchmarks prove it helps.

## Designing a Benchmark to Measure Delegation

Do not use a hand-rolled `System.nanoTime()` loop to conclude how many nanoseconds an interface call takes. Results are easily skewed by JIT warmup, dead-code elimination, constant folding, GC, and how the JVM executes the benchmark.

For Java, JMH (Java Microbenchmark Harness) is the right tool for microbenchmarks. A small benchmark can compare a direct operation with an operation through Bridge:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

interface VolumeDevice {
    int getVolume();
    void setVolume(int volume);
}

class VolumeTv implements VolumeDevice {
    private int volume = 20;

    public int getVolume() {
        return volume;
    }

    public void setVolume(int volume) {
        this.volume = volume;
    }
}

class VolumeRemoteControl {
    private final VolumeDevice device;

    VolumeRemoteControl(VolumeDevice device) {
        this.device = device;
    }

    int volumeUpByOne() {
        int nextVolume = device.getVolume() + 1;
        device.setVolume(nextVolume);
        return nextVolume;
    }
}

@State(Scope.Thread)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class BridgeCallBenchmark {
    private VolumeTv tv;
    private VolumeRemoteControl remote;

    @Setup
    public void setup() {
        tv = new VolumeTv();
        remote = new VolumeRemoteControl(tv);
    }

    @Benchmark
    public int directCall() {
        int nextVolume = tv.getVolume() + 1;
        tv.setVolume(nextVolume);
        return nextVolume;
    }

    @Benchmark
    public int bridgeCall() {
        return remote.volumeUpByOne();
    }
}
```

In this benchmark, `VolumeRemoteControl.volumeUpByOne()` performs the same volume read and update through `VolumeDevice`. Both methods read once, update once, and return the new value for JMH to consume, preventing the JVM from eliminating the work. `@Setup` constructs the object graph outside the hot-path measurement.

Benchmark construction separately if you want to measure object graph creation cost:

```java
@Benchmark
public RemoteControl createBridgeGraph() {
    return new RemoteControl(new Tv());
}
```

JMH consumes the benchmark's return value, ensuring the measurement reflects creating and returning the object graph. Do not mix construction into a delegation benchmark if the goal is to isolate per-call cost.

When running JMH, you can enable the GC profiler:

```bash
java -jar target/benchmarks.jar BridgeCallBenchmark -prof gc
```

Useful metrics include:

- **Score / time per operation:** average time or distribution depending on benchmark mode.
- **`gc.alloc.rate.norm`:** average bytes allocated per operation.
- **`gc.alloc.rate`:** allocation rate over time.
- **GC count and GC time:** garbage collector frequency and duration.

Do not interpret a single run as a final conclusion. Run sufficient warmup, measurement iterations, and multiple forks; verify that the benchmark performs equivalent work on equivalent data. Record the JDK, JVM flags, CPU, operating system, and library versions for comparability.

## Measuring Real Workloads, Not Just a Tiny Call

Microbenchmarks answer a narrow question about the cost of a single operation. They do not tell you system-wide performance. For a real application, measure:

- Throughput: requests or tasks completed per unit of time.
- Latency: p50, p95, and p99 to observe tail latency across the distribution.
- Allocation rate and heap occupancy under realistic load.
- GC pauses and GC frequency.
- CPU profile to determine whether delegation actually accounts for a meaningful share.
- Time spent in I/O, serialization, rendering, or device calls, which can dominate the entire operation.

Java Flight Recorder (JFR), Java Mission Control, or an appropriate profiler can help identify allocations and call paths in a production-like environment. Compare before and after refactoring using the same data, configuration, load, and environment. If the system handles concurrent requests, the benchmark must simulate concurrency and contention rather than running single-threaded.

## Avoiding Biased Benchmarks

The following mistakes commonly lead to false conclusions about Bridge overhead:

- **No warmup:** initial runs include class loading, JIT compilation, and runtime initialization.
- **Dead-code elimination:** unused results allow the JVM to optimize away the work.
- **Constant folding:** inputs and results are too fixed, allowing the JIT to precompute instead of doing representative work.
- **Comparing unequal workloads:** one side performs more validation or formatting than the other.
- **Including setup inside a hot-path measurement:** the benchmark measures object creation rather than delegation.
- **Running only one fork:** results may depend on the profile or JVM state of that single run.
- **Using synthetic benchmarks to draw conclusions about I/O:** microbenchmarks do not represent network, database, or hardware behavior.
- **Looking only at average time:** p95/p99 and GC pauses can matter much more for interactive systems.

Inspect bytecode or JIT compilation logs when you need to understand optimizations, though you do not need to do so for every measurement. Start with standard benchmarks and profilers; dig deeper when results look anomalous.

## Trade-offs Between Performance and Maintainability

Bridge can add a reference, a delegation layer, and additional instances. In return, it reduces tight coupling between two dimensions of variation, making it easier to add new backends or abstractions with minimal impact on the rest of the codebase. In many applications, the benefits of maintainability and substitutability outweigh a small dispatch cost.

| Situation | Assessment | Recommended action |
|---|---|---|
| Each operation performs I/O or calls an external service | Dispatch is usually a tiny fraction of total time. | Prioritize timeouts, batching, caching, and I/O efficiency. |
| Method is called millions of times in a very tight loop | Indirection may be measurable. | Benchmark with JMH; keep the interface if cost is negligible. |
| Millions of short-lived abstraction/implementor pairs are created | Allocation and GC can be significant. | Check scoping, reuse implementors safely, and measure allocation. |
| Implementor is stateless and thread-safe | Can be shared to avoid recreation. | Manage at the composition root or dependency container. |
| Implementor holds per-request state | Sharing can cause data corruption or race conditions. | Use request scope or separate state from the shared implementation. |
| Contract is too fine-grained, causing one business action to make hundreds of primitive calls | Overhead and complexity can rise. | Raise implementor operations to the right semantic level rather than exposing every tiny step. |

Do not sacrifice abstraction boundaries just to eliminate an unmeasured indirection. Conversely, do not keep an overly complex Bridge if the two dimensions of variation do not actually need to vary independently and the design overhead outweighs its benefits.

## Evaluation Workflow Before and After Applying Bridge

1. **Establish a baseline.** Measure throughput, latency, allocation, and memory of the current processing path under a representative workload.
2. **Describe the structural change.** Record the number of abstraction types, implementors, created instances, and the lifecycle of each.
3. **Measure the hot path separately.** Use JMH to compare direct calls and Bridge calls performing the same operation.
4. **Measure construction separately.** Benchmark abstraction/implementor creation and compare it with the previous initialization approach.
5. **Profile the application under load.** Determine how much of the total cost comes from delegation, allocation, and GC.
6. **Optimize the real bottleneck.** Adjust scopes, reuse objects, reduce allocations, or batch operations if data points to a problem.
7. **Re-measure under the same conditions.** Confirm that improvements do not break behavior, thread safety, or extensibility.

## Decision Checklist

- Is there evidence that delegation takes a significant share of the CPU profile or latency?
- Do allocations come from the Bridge object graph or from requests/wrappers/collections created per call?
- Can the implementor be safely shared, or does it need its own scope?
- Is the call site monomorphic, polymorphic, or megamorphic under the real workload?
- Does the benchmark include warmup, multiple forks, consumed results, and equivalent workloads?
- Have allocation and GC been measured rather than average time alone?
- Are the benefits of independent extensibility worth the object graph cost and added complexity?

Bridge carries real structural costs: an extra reference, a delegation step, and potentially extra instances. However, the actual cost cannot be deduced from the pattern diagram alone; it must be measured on the target JVM and workload. Keeping contracts clear, managing lifecycles in the right scope, and optimizing based on data is how you balance performance with Bridge's extensibility.