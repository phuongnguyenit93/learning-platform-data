# Maintaining API Compatibility During Transition

> **Chapter:** Refactoring to DI  
> **Scope:** Dependency Injection (DI), Inversion of Control (IoC), constructor injection, composition root, scope, and lifecycle in plain Java. The focus is on **gradually shifting how dependencies are created without accidentally breaking code relying on legacy APIs**, before considering a DI container.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **source compatibility**, **binary compatibility**, and **behavioral compatibility** when refactoring a Java API to DI.
2. Recognize why replacing a no-arg constructor with a dependency-accepting constructor breaks compilation for old callers and triggers `NoSuchMethodError` for precompiled callers.
3. Build a **transition path** using constructor overloading or an adapter so old callers keep running while new callers use constructor injection.
4. Move concrete implementation selection to the **composition root**, avoiding turning the compatibility path into a Service Locator or new global dependency.
5. Test both the **legacy API** and the **new DI path** in plain Java, including running a precompiled legacy binary client without recompiling it.
6. Assess compatibility limits when closeable resources, scope, errors, concurrency, and DI containers are involved.
7. Design an incremental migration plan that is measurable and reversible when needed.

## 2. Why can refactoring to DI break caller contracts?

Suppose an `OrderNotifier` class is used across many applications. Previously, callers only wrote:

```java
OrderNotifier notifier = new OrderNotifier();
String result = notifier.confirm("ORD-101");
```

After learning DI, a developer replaces the class with a version having only this constructor:

```java
// COUNTEREXAMPLE: directly replacing the old constructor with the new one.
public OrderNotifier(NotificationGateway gateway) {
    this.gateway = gateway;
}
```

The new design is **beneficial** because the `NotificationGateway` dependency is explicitly declared. Yet existing callers invoking `new OrderNotifier()` fail to compile, while binaries compiled against the old constructor fail to run against the new class.

The issue is not DI itself. The issue is changing the **public API** at the exact same time as changing **internal wiring**.

**A sensible incremental migration goal:** Keep existing commitments to legacy callers during a transition period while opening a clean DI-based API path. Then migrate callers gradually to the new path and remove the old path only per an announced versioning policy.

## 3. Three levels of compatibility to evaluate separately

| Compatibility form | Core question | Typical failure |
| --- | --- | --- |
| **Source compatibility** | Can legacy Java caller source code still recompile against the new API? | `new OrderNotifier()` no longer has a matching constructor. |
| **Binary compatibility** | Do previously compiled caller classes/JARs link and run against the new library **without recompilation**? | The JVM cannot find constructor `OrderNotifier.<init>()` and throws `NoSuchMethodError`. |
| **Behavioral compatibility** | Do identical valid calls preserve promised outputs, side effects, and error rules? | Callers still run, yet notifications fire twice or validation rules shift. |

A change can preserve **source compatibility** without preserving behavior, or run on the JVM while violating caller assumptions. Checking signatures alone or running only new unit tests is therefore insufficient.

### 3.1. Binary compatibility in Java is more than class names

At the JVM level, constructors and methods are linked by **name, parameter types, and corresponding binary descriptor details**. A no-arg constructor `OrderNotifier()` differs from `OrderNotifier(NotificationGateway)`. The new constructor cannot satisfy precompiled bytecode expecting the old one.

For methods, changing parameter types, return types, `static`/instance modifiers, or access levels can prevent old callers from linking or executing as intended. Never treat "the new class looks similar" as proof of binary compatibility.

### 3.2. Behavioral compatibility covers more than return values

Suppose `confirm(orderId)` promised to:

- Reject `null` and blank strings with `IllegalArgumentException`.
- For a valid order ID, send **one** notification containing that exact order ID.
- Return a confirmation string in a documented format.

After refactoring, if the legacy constructor delegates to a real adapter that retries or sends duplicate notices, the returned `String` may look identical while **behavior has changed**. Always check side effects, exceptions, relative ordering when required by contract, and resource ownership.

> **Principle:** Separate two questions: "**Does the old API still exist?**" and "**Does the old API still mean the same thing?**" They require different tests.

## 4. Before refactoring: a class selecting its own infrastructure

Here is a simple legacy API for illustration. Create `legacy/OrderNotifier.java`:

```java
public final class OrderNotifier {
    public OrderNotifier() {
        // Callers do not provide dependencies.
    }

    public String confirm(String orderId) {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("orderId is required");
        }
        System.out.println("SEND " + orderId + ": confirmed");
        return "CONFIRMED:" + orderId;
    }
}
```

Create a legacy caller in `legacy-client/LegacyClient.java`:

```java
public class LegacyClient {
    public static void main(String[] args) {
        OrderNotifier notifier = new OrderNotifier();
        System.out.println(notifier.confirm("ORD-LEGACY"));
    }
}
```

The example uses the **default package** to keep focus on signature compatibility. In real projects, preserve package names, class and method visibility, JAR packaging, and any contracts callers rely on.

The legacy API works, yet swapping how notifications are sent in tests is difficult because `System.out.println(...)` sits directly inside business logic. If sending later needs an HTTP client, hardcoding a concrete adapter inside the service increases coupling. We want to separate notification sending behind an interface **without forcing legacy callers to change immediately**.

## 5. Safer refactoring: add the DI path while keeping the old path

A standard transition pattern:

1. Introduce a `NotificationGateway` **contract** so the service only needs the sending capability.
2. Add constructor `OrderNotifier(NotificationGateway)` for new callers and unit tests.
3. **Retain** the public `OrderNotifier()` constructor, delegating to the new constructor with a default adapter matching **exact prior behavior**.
4. Annotate the legacy path `@Deprecated` and guide callers toward the composition root.
5. Never introduce a global registry just to solve compatibility.

### 5.1. `NotificationGateway.java`

```java
// Contract used by the service and tests.
public interface NotificationGateway {
    void send(String orderId, String message);
}

// Default adapter for the compatibility phase.
// Not a network client; holds no closeable resources.
final class ConsoleNotificationGateway implements NotificationGateway {
    @Override
    public void send(String orderId, String message) {
        System.out.println("SEND " + orderId + ": " + message);
    }
}
```

### 5.2. Updated `OrderNotifier.java`

```java
import java.util.Objects;

public final class OrderNotifier {
    private final NotificationGateway gateway;

    /**
     * @deprecated New callers should pass NotificationGateway via
     * constructor injection at the composition root.
     */
    @Deprecated
    public OrderNotifier() {
        // Compatibility bridge: creates the exact prior default adapter.
        this(new ConsoleNotificationGateway());
    }

    public OrderNotifier(NotificationGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
    }

    public String confirm(String orderId) {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("orderId is required");
        }
        gateway.send(orderId, "confirmed");
        return "CONFIRMED:" + orderId;
    }
}
```

The new path uses **constructor injection**: `OrderNotifier(NotificationGateway)` requires callers to provide the dependency. `OrderNotifier` keeps a `final` reference and depends on no DI container API.

The old path `OrderNotifier()` remains and calls `this(new ConsoleNotificationGateway())`. This technique is commonly called a **delegating constructor** or **compatibility bridge**. It ensures every call ultimately executes **the same business logic** inside `confirm(...)`, avoiding two duplicate algorithm copies that can drift apart.

**Why does `new` still appear inside this class?** During transition, it is an **intentional exception to preserve the old API**, not a pattern new callers should emulate. Once all callers migrate to DI and versioning policy permits, the legacy path can be deleted. Never use the legacy constructor as a dumping ground for additional infrastructure dependencies.

### 5.3. `Main.java`: new usage path at the composition root

```java
public class Main {
    public static void main(String[] args) {
        // New path: root selects the concrete implementation.
        NotificationGateway gateway = new ConsoleNotificationGateway();
        OrderNotifier modern = new OrderNotifier(gateway);
        System.out.println(modern.confirm("ORD-NEW"));

        // Legacy path: still functional during transition.
        OrderNotifier legacy = new OrderNotifier();
        System.out.println(legacy.confirm("ORD-OLD"));
    }
}
```

Compile and run the **new version** with JDK:

```bash
javac -encoding UTF-8 NotificationGateway.java OrderNotifier.java Main.java
java Main
```

Expected output:

```text
SEND ORD-NEW: confirmed
CONFIRMED:ORD-NEW
SEND ORD-OLD: confirmed
CONFIRMED:ORD-OLD
```

Both call paths share `confirm(...)` and identical validation rules. For new callers, `Main` (the composition root) can swap the gateway for a fake, an HTTP adapter, or a decorator without editing business code.

```mermaid
flowchart TD
    NewCaller["New caller / composition root"] -->|"new OrderNotifier(gateway)"| Service["OrderNotifier"]
    OldCaller["Legacy caller"] -->|"new OrderNotifier()"| Bridge["Legacy constructor<br/>@Deprecated"]
    Bridge -->|"this(new ConsoleNotificationGateway())"| Service
    RootGateway["Concrete NotificationGateway"] -->|"injects"| Service
    Service -->|"send()"| Contract["NotificationGateway"]
```

The diagram highlights **two creation paths** feeding **one business execution path**. A good bridge should stay small, simple, and scheduled for removal rather than growing into a general dependency lookup facility.

## 6. Testing in plain Java: legacy callers and new callers

We need neither Spring, Guice, nor mocking frameworks to test `OrderNotifier`'s logic. Create a fake implementing the interface and inspect observed calls.

Keep the three updated files from section 5, then create `OrderNotifierTest.java`:

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingGateway implements NotificationGateway {
    final List<String> calls = new ArrayList<>();

    @Override
    public void send(String orderId, String message) {
        calls.add(orderId + "|" + message);
    }
}

public class OrderNotifierTest {
    public static void main(String[] args) {
        // Constructor injection path: tests touch no infrastructure at all.
        RecordingGateway fake = new RecordingGateway();
        OrderNotifier modern = new OrderNotifier(fake);

        String result = modern.confirm("ORD-TEST");
        check("CONFIRMED:ORD-TEST".equals(result), "Wrong return value");
        check(fake.calls.size() == 1, "Must send exactly once");
        check("ORD-TEST|confirmed".equals(fake.calls.get(0)),
                "Wrong gateway arguments");

        boolean invalidRejected = false;
        try {
            modern.confirm("  ");
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }
        check(invalidRejected, "Blank orderId must be rejected");
        check(fake.calls.size() == 1,
                "Invalid input must not cause an extra send");

        boolean nullDependencyRejected = false;
        try {
            new OrderNotifier(null);
        } catch (NullPointerException expected) {
            nullDependencyRejected = true;
        }
        check(nullDependencyRejected,
                "DI constructor must reject missing dependency");

        // Legacy API path: no-arg constructor still exists.
        OrderNotifier legacy = new OrderNotifier();
        check("CONFIRMED:ORD-LEGACY".equals(
                legacy.confirm("ORD-LEGACY")),
                "Legacy behavior must be preserved");

        System.out.println("PASS");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

```bash
javac -encoding UTF-8 NotificationGateway.java OrderNotifier.java OrderNotifierTest.java
java OrderNotifierTest
```

Output includes one demo line from the legacy constructor followed by `PASS`:

```text
SEND ORD-LEGACY: confirmed
PASS
```

This test catches behavioral bugs on the **new DI path** and basic compilation failures if the **legacy constructor is deleted**. However, **it does not prove binary compatibility**, because we just compiled the test alongside the new API.

### 6.1. Properly testing the difference between source and binary compatibility

To verify binary compatibility, keep a **caller compiled against the old API** and run that caller against the **new library version** without recompiling the caller.

Assume your workspace has `legacy/OrderNotifier.java` and `legacy-client/LegacyClient.java` from section 4, plus the new `NotificationGateway.java` and `OrderNotifier.java` in the current working directory.

On Linux/macOS or shells supporting equivalent syntax:

```bash
mkdir -p build/old-api build/client build/new-api

# 1. Compile the old API version.
javac -encoding UTF-8 -d build/old-api legacy/OrderNotifier.java

# 2. Compile the caller against the old API; keep the generated class.
javac -encoding UTF-8 -cp build/old-api -d build/client \
  legacy-client/LegacyClient.java

# 3. Compile the new library WITHOUT recompiling LegacyClient.
javac -encoding UTF-8 -d build/new-api \
  NotificationGateway.java OrderNotifier.java

# 4. Run the old LegacyClient against the new OrderNotifier.
java -cp build/new-api:build/client LegacyClient
```

On Windows, the classpath separator is `;` instead of `:`. In PowerShell, run the final command as:

```powershell
java -cp "build/new-api;build/client" LegacyClient
```

Expected output:

```text
SEND ORD-LEGACY: confirmed
CONFIRMED:ORD-LEGACY
```

This test matters because it preserves **`LegacyClient`'s bytecode**, directly testing linking of published constructors and methods. If the old constructor were deleted from the new `OrderNotifier`, the binary caller would fail to find `<init>()` and throw `NoSuchMethodError`.

To check **source compatibility**, recompile `LegacyClient.java` against the new API. To check **behavioral compatibility**, add assertions or golden tests for outputs, exceptions, side effects, and edge cases promised by the API.

> **Example limitation:** This example uses no packages and no external dependencies. For real JARs, check package names, classloaders, transitive dependencies, module boundaries, and the actual runtime environment.

## 7. Map of API changes likely to cause breakage

| Change during DI refactoring | Risk to existing callers | Transition approach |
| --- | --- | --- |
| Removing `public Service()` and leaving only `Service(Dependency)` | Source fails; binary may throw `NoSuchMethodError` | **Keep old constructor**, delegate to new path, mark deprecated. |
| Changing `public void process(...)` to require a dependency parameter | Callers must edit code; binary descriptor changes | Keep old overload forwarding to new method if behavior stays intact. |
| Changing return type or method name | Can break source/binary compatibility and behavior | Add new API; keep old API as an adapter during transition. |
| Changing a `static` method to instance or vice versa | Old bytecode uses a different invocation instruction | Keep old call path via temporary facade or plan a major change. |
| Narrowing visibility from `public` to package-private/private | Callers outside package lose access | Maintain original visibility during compatibility period. |
| Changing thrown exceptions | Callers may mishandle errors; changing checked exceptions breaks source | Keep old error contract or translate errors in an adapter. |
| Changing default adapter in legacy constructor | Can alter side effects, latency, retries, or resources | Preserve old default and test behavior; swap default only per plan. |
| Adding constructor overloads with the same arity | Calls passing `null` or method references can become ambiguous | Review signatures/add clearly named factories; compile real callers. |
| Turning a stateless service into a stateful per-request singleton | Concurrency/tenant isolation bugs despite unchanged API | Keep shared dependencies thread-safe; pass request data per call. |
| Turning internal `new` into a resource needing `close()` | Unclear owner; risk of leaks or premature close | Design ownership/lifecycle first; avoid bridges creating unowned resources. |

**Not every change breaks all three compatibility types.** Adding a new overload typically preserves old callers, yet can introduce ambiguity for `null` arguments or method references in certain cases. Test against real caller codebases rather than guessing from a toy example.

## 8. Three common API migration strategies

### 8.1. Add DI constructor and keep compatibility constructor

This is the approach used above:

```java
@Deprecated
public OrderNotifier() {
    this(new ConsoleNotificationGateway());
}

public OrderNotifier(NotificationGateway gateway) {
    this.gateway = java.util.Objects.requireNonNull(gateway);
}
```

Fits well when:

- The old API has a clear default behavior.
- The default adapter can be instantiated safely without secrets, connections, or unowned resources.
- Legacy callers need to keep working without depending on a container.

Weakness: the class retains knowledge of the default adapter during transition. Never let this bridge become a place where new infrastructure logic grows.

### 8.2. Keep public facade, delegate processing to injected core

When an old API has many constructors, many methods, or legacy data formats to maintain, keep a **facade/adapter** with the old signatures; the facade delegates to a dependency-injected core component.

```text
Legacy caller
    |
    v
LegacyOrderFacade --(delegates)--> OrderUseCase --> NotificationGateway
                                       ^
                                       |
                       Composition root/DI wiring
```

The facade owns **API compatibility**; the core executes business logic. This is often cleaner than stuffing legacy paths directly into the new class.

Limitation: the facade needs a way to construct a valid delegate with a clear lifecycle. If external callers `new` the facade themselves, a container cannot automatically inject it. Design its creation path or help callers migrate gradually to an application-provided factory.

### 8.3. Keep old API, offer clearly named static factories

When overloading causes ambiguity or needs clearer intent:

```java
// Conceptual example inside class OrderNotifier.
public static OrderNotifier withGateway(NotificationGateway gateway) {
    return new OrderNotifier(gateway);
}
```

A static factory like `withGateway(...)` reads expressively without colliding with other constructor signatures. However, it **does not replace** retaining the legacy constructor for precompiled callers. Adding a factory still requires keeping legacy entry points throughout your compatibility commitment.

## 9. When a compatibility path begins causing harm

A constructor bridge looks harmless when the default adapter only prints to the console. Once the legacy default must instantiate an HTTP client, executor, or connection pool, **who closes it** becomes critical:

```java
// COUNTEREXAMPLE on ownership: hypothetical client requiring shutdown.
@Deprecated
public OrderService() {
    this(new HttpGateway(new PooledHttpClient()));
}
```

If legacy callers have no close method or lifecycle hook, the new resource may open and never be released. Conversely, if the service closes the client after every call, it breaks designs where a shared client is injected.

Before maintaining a bridge like this, decide:

1. **Does the legacy default truly require a closeable resource?** If not, keeping a lightweight default adapter is safer.
2. **Who owns the legacy path's resource?** An `AutoCloseable` facade might be needed, though adding a new close method does not guarantee old callers will invoke it.
3. **Will the new DI path inject a shared resource?** If yes, the service is normally a borrower and must not close it.
4. **Should old callers migrate earlier to an application-level factory/entry point?** That is usually far better than spawning a fresh pool on every `new`.
5. **If legacy semantics cannot be preserved safely, should this be a planned breaking change?** Never promise full compatibility while silently altering ownership.

### 9.1. Scope and concurrency are part of behavior to preserve

A refactoring might change "each caller owns a dedicated instance" into "one singleton injected by the container." If the class stores `currentUser`, an unsynchronized counter, or a mutable session, that shift causes cross-request data corruption even though every API signature stays identical.

The fix is not slapping `synchronized` onto every method. Separate cleanly:

- **Shared collaborators** have suitable thread-safe contracts.
- **Request/user data** flows via parameters or properly scoped contexts.
- **Per-operation resources** open and close within the unit of work.
- **Application-scoped resources** have one owner responsible for shutdown after all consumers stop.

### 9.2. Tying the legacy API to a global Service Locator is a dead end

To keep a no-arg constructor "smart," code sometimes does:

```java
// COUNTEREXAMPLE: global Service Locator smell.
public OrderNotifier() {
    this(GlobalContainer.resolve(NotificationGateway.class));
}
```

It preserves the signature yet creates a **hidden dependency** on whether the global container has initialized, startup ordering, and test state. Tests may pass individually while failing in parallel or when the class is used outside the main application.

If you must bridge to a framework, place it at a **dedicated boundary/facade**, documenting the contract and configuration timing. For new callers, prefer explicit gateway injection or a narrowly typed factory over forcing services to look up globals.

## 10. Does a DI container maintain API compatibility automatically?

**No.** A container can instantiate `OrderNotifier` via a chosen constructor and inject `NotificationGateway`, yet it cannot magically restore a deleted constructor inside a JAR. Callers running `new OrderNotifier()` bypass the container; if that constructor is gone, source and binary compatibility still break.

In Spring, you can define an `OrderNotifier` bean using Java configuration:

```java
// Illustrative; requires Spring and the classes defined in the example.
@Bean
OrderNotifier orderNotifier(NotificationGateway gateway) {
    return new OrderNotifier(gateway);
}
```

That helps **container-managed callers**. It does not rewrite external library code calling `new OrderNotifier()`, automatically register manually `new`ed instances, or resolve ownership of resources outside the container.

**Safe sequence:** Make the class support constructor injection and pass plain Java tests first; afterward replace **composition root/wiring** with container configuration if the system truly needs one. Public contracts and lifecycle rules remain application decisions.

## 11. An incremental migration plan

A realistic plan has verifiable milestones instead of changing an entire module in one commit:

| Phase | Change | Gate to proceed |
| --- | --- | --- |
| **0. Record baseline** | Inventory callers using old constructors/methods and promised behaviors. | Tests cover old API and observable outcomes. |
| **1. Extract contract** | Introduce a small interface for the dependency without deleting public API. | Old code compiles/runs; behavior preserved. |
| **2. Add DI path** | Add dependency-accepting constructor; business logic uses one shared implementation. | Unit tests with fakes and validation pass. |
| **3. Keep legacy bridge** | Old constructor/methods delegate, marked `@Deprecated` with migration docs. | Source tests and binary tests against old callers pass. |
| **4. Shift wiring** | Composition root chooses implementation, scope, and owner. | Wiring/lifecycle smoke/integration tests pass. |
| **5. Migrate callers** | Migrate internal callers gradually; upgrade external callers across releases. | Usage telemetry or code audits confirm deprecated API status. |
| **6. Decide removal** | Delete old API only when version/compatibility policy allows. | Release notes, migration guide, and relevant tests ready. |

For applications with strictly internal callers deployed atomically, migration can move faster. For public libraries or multi-version coexisting services, **the bridge phase and binary tests** are much more important.

### 11.1. Tracking whether legacy paths are still used

`@Deprecated` only emits compiler warnings and signals to readers/tools; it does not measure production calls to a constructor. To gauge usage, rely on source analysis, reference searches, caller testing, or telemetry **consistent with privacy and performance policies**.

Never log sensitive data or introduce new side effects inside constructors merely to track migration. If a library API is consumed in uncontrolled environments, you may never know for sure whether every caller left the old path; deletion decisions must then follow versioning policy.

### 11.2. Keeping rollbacks simple

Safe refactoring rolls out in small, separate steps:

- Changes to **dependency structure** (interfaces, constructor overloads).
- Changes to **the composition root**.
- Changes to **adapter behavior** (HTTP, retries, caching).

Bundling all three together makes it hard to tell whether a failure came from the API, wiring, or the new adapter. Keeping the default adapter faithful to legacy behavior early on isolates risk.

## 12. Pre-release testing checklist

### 12.1. API and bytecode

- Do old public constructors/methods retain promised signatures, visibility, and packages?
- Do legacy callers recompile against the new library?
- Do precompiled legacy binary callers run against the new library **without recompilation**?
- Are there overload conflicts, `null` ambiguities, generic erasure changes, or return-type changes?
- If reflection, `ServiceLoader`, serialization, or framework integration is used, were those boundaries tested appropriately?

### 12.2. Behavior and contract

- Do valid/invalid inputs preserve exact semantics?
- Are dependency call counts, return values, side effects, and exceptions identical to before?
- Does the legacy path's default adapter behave equivalently?
- Do new implementations honor the same business contract, not merely the same Java type?

### 12.3. DI, scope, and resources

- Are required dependencies validated at construction without relying on hidden registries?
- Does the composition root select concrete implementations and configuration?
- Do shared singletons avoid holding request data; are dependencies thread-safe?
- Who owns closeable resources; who closes them last; are error paths and async work cleaned up?
- Do tests separate **plain Java unit tests** from **container wiring/integration tests**?

## 13. Common mistakes when maintaining compatibility

**Mistake 1 — Deleting old constructors because "we use DI now."** DI does not compensate for deleted APIs. If compatibility is promised, keep old constructors during a bridge period.

**Mistake 2 — Keeping the constructor while changing semantics.** Old callers still instantiate the object, yet the default adapter or exceptions changed. Always verify behavioral compatibility.

**Mistake 3 — Maintaining two parallel business branches.** The old constructor runs algorithm A while the DI constructor runs algorithm B. Over a few edits, they diverge. Delegate to one shared implementation.

**Mistake 4 — Turning the bridge into a container locator.** The old constructor resolves from a global container; tests and callers outside the framework become tied to global state. Prefer small bridges and explicit wiring.

**Mistake 5 — Changing scope without auditing state.** Making a singleton out of an old class holding mutable per-user state triggers races and data leaks.

**Mistake 6 — Forgetting who closes dependencies.** A DI constructor receives a shared client yet still calls `close()` after every call as if it owned the client. Distinguish owner from borrower.

**Mistake 7 — Believing fresh test compiles prove binary compatibility.** Recompiling everything from scratch checks only part of source compatibility. Run old caller bytecode against the new library binary.

**Mistake 8 — Skipping `@Deprecated` without a retirement plan.** Old APIs linger indefinitely, new callers keep adopting them, and no migration schedule exists. Provide clear documentation and versioning policy.

**Mistake 9 — Passing a generic provider to hide too many dependencies.** Injecting `ServiceProvider.get(Class<T>)` just moves coupling to a hidden Service Locator instead of fixing the design.

## 14. Practice exercises

**Exercise 1 — Binary compatibility:** A library previously exposed `public ReportService()`. The new version only has `public ReportService(ReportRepository)`. What error can callers compiled against the old version hit when running against the new library? Why doesn't recompiling new tests catch this completely?

**Exercise 2 — Designing a bridge:** Sketch `@Deprecated public ReportService()` delegating to `ReportService(ReportRepository repo)`. State the conditions required so the bridge causes neither resource leaks nor global dependencies.

**Exercise 3 — Behavioral compatibility:** The legacy API sent one email and returned `"OK"`. After refactoring, the new gateway automatically retries up to three times on timeout. Is checking the `"OK"` return value sufficient? What must you verify regarding duplicate sends, exceptions, and side effects?

**Exercise 4 — Source vs. binary tests:** Explain why **two separate build outputs** are required for the old caller and the new library in section 6.1's procedure. What happens if you accidentally recompile the caller before running the test?

**Exercise 5 — Scope:** A service previously constructed fresh per request becomes a container singleton. The service stores `currentUserId` in a field. The API stays identical; what bug can appear and what is the right fix?

**Exercise 6 — Should we drop the legacy API now?** A team migrated all callers inside one repository, while two external apps still use an older JAR. What should be checked before deleting the deprecated constructor?

**Exercise 7 — The DI path:** In `OrderNotifierTest`, why is testing with `RecordingGateway` faster and more isolated than depending on a real adapter? What does it prove, and what does it fail to prove?

**Self-check hints:**

1. `NoSuchMethodError` when the JVM searches for the removed no-arg constructor; compiling fresh tests does not exercise precompiled caller bytecode.
2. Old constructor calls `this(new LegacyRepository())` if the default adapter is safe and preserves behavior; never create unowned connections/pools or resolve from a global locator.
3. Not sufficient: verify send counts, idempotency/deduplication, error propagation, and promised side effects.
4. The caller must be compiled against the **old API** while runtime uses the **new library**. Recompiling the caller invalidates the binary linking check.
5. Shared mutable state causes data mixing/races; make the service stateless per request, passing user context via parameters or an appropriate scope.
6. Check compatibility commitments, usage by those two apps, upgrade schedules, release versioning, and migration notices.
7. Fakes record calls without network, containers, or credentials; unit tests verify consumer logic, while real adapters and wiring require integration tests.

## 15. Key takeaways

**Migrating to Dependency Injection does not require breaking public APIs immediately.** Instead of deleting legacy constructors, you can **add constructor injection** for new callers, retain a small **compatibility bridge** for old callers, and consolidate business logic into one implementation. The composition root gradually takes over selecting, instantiating, and wiring dependencies.

To claim "compatibility preserved," verify **source code, compiled bytecode, and behavior**; simultaneously audit scopes, owner/borrower roles, and lifecycles. Plain Java suffices to prove these foundational principles before adopting a DI container. Only once callers migrate and versioning policy allows should you remove the legacy path.
