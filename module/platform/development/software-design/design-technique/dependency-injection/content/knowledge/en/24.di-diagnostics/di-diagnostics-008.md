# Tests Pass Yet Application Composition Configuration Is Missing

## 1. Phenomenon: Unit Tests Are Green, Yet the App Still Fails to Start or Serve

In **Dependency Injection (DI)**, business classes receive collaborators through constructors or an explicit injection mechanism; the **composition root** decides which implementations are created, how they are connected, and what lifecycles they have. This is one way to realize **Inversion of Control (IoC)**: the consumer of a dependency does not decide how to create or wire it.

DI makes testing easier, yet also introduces a distinction that must be understood: **the object graph in tests is not necessarily the graph running in production**.

A development team may encounter this situation:

- Dozens of unit tests for `CheckoutService` PASS because the tests pass in `FakeOrderRepository` and `RecordingReceiptSender`.
- In one deployment configuration, the application chooses to send receipts via email, yet the composition root **forgot to register** a `ReceiptSender` implementation for the `EMAIL` channel.
- Unit tests do not assemble the composition root, so they never detect the missing configuration.
- The real application fails at startup, or worse, fails only when the first request traverses the branch missing the dependency.

This is a **composition/wiring verification gap**, not necessarily a bug in business algorithms.

```text
UNIT TEST
  FakeOrderRepository -----+
                           +--> CheckoutService --> PASS
  RecordingReceiptSender --+

REAL APPLICATION
  Application composition root
    +--> ConcreteOrderRepository ------+
    +--> ReceiptSender for EMAIL: ???  +--> CheckoutService
                                         ^
                                         |
                               MISSING BINDING / MISCONFIGURATION
```

**Lesson objectives:**

1. Distinguish testing a single class's logic from testing the **actually wired dependency graph**.
2. Diagnose missing bindings, wrong bindings, missing config, uninitialized branches, and wrong scopes/lifecycles.
3. Understand why constructor injection improves early detection yet **does not automatically verify every configuration profile**.
4. Build a plain Java example containing passing unit tests alongside a composition root failing due to a missing registration.
5. Add **composition smoke tests** and appropriate startup/readiness checks.
6. Understand the boundaries between building the graph, connecting to real infrastructure, and end-to-end testing before moving to a DI container.

## 2. Different Layers of Responsibility Require Verification

A test proves only what is **actually executed** within its scope. Do not infer from `UNIT PASS` that "the production app is configured properly."

| Verification Type | Graph Used | Good at Catching | Insufficient to Prove |
| --- | --- | --- | --- |
| **Unit test** | Small manually assembled graph with fakes/stubs or plain Java implementations. | Business rules, validation, port coordination, handling fake-injected errors. | Whether production root registered all implementations. |
| **Composition/root smoke test** | Traverses **the executable's graph construction** with representative config. | Missing bindings, invalid config, ambiguous selections, inability to build entry points. | Real HTTP/database/email protocols work, if adapters construct lazily. |
| **Component test** | A group of real components interacting with replaced external boundaries. | Wiring between classes inside component, mapping/orchestration, internal lifecycles. | Full deployment path or external systems outside scope. |
| **Contract test** | Runs the same behavior suite across multiple implementations of a port. | Whether fakes and real adapters stay consistent with a specific contract. | Whether production config selects the right implementation. |
| **Integration test** | Real adapters against test databases, files, HTTP test servers, queues, or sandboxes. | Connectivity, queries, mapping, transactions, client config, cleanup. | Untested routes/profiles. |
| **End-to-end test** | Path from entry point through deployed components. | A complete user flow/use case in a test environment. | All feature combinations or all error cases. |

These test levels **complement one another**. A great unit test can still miss configuration errors because it deliberately supplies complete dependencies. Conversely, a smoke test that merely instantiates the graph does not prove order-processing logic is right.

### 2.1. "The App Can Instantiate Objects" Differs from "The App Can Serve"

Distinguish at least three milestones:

1. **Constructed:** objects are created and mandatory references are connected per composition rules.
2. **Ready:** conditions the app considers necessary to accept work have been verified, such as mandatory config, endpoints, critical connections, or listener registrations.
3. **Serving:** a request/job entering through an entry point can execute and produce the expected outcome.

If an HTTP adapter only stores a URL in its constructor and connects during `send()`, the root building the adapter successfully **does not prove the endpoint is reachable**. Similarly, an unregistered route may remain hidden at startup without a routing-table check.

## 3. Why Tests Pass While Wiring Is Missing

### 3.1. Tests Do Not Invoke the Composition Root

```java
// Unit test constructs its own graph:
CheckoutService service =
        new CheckoutService(new FakeOrderRepository(),
                            new RecordingReceiptSender());
```

This is **completely right** for a unit test. Yet it never touches `ApplicationComposition.build(...)`, so it has no idea whether the application graph lacks `ReceiptSender` or uses different config.

### 3.2. A Profile or Conditional Branch Lacks a Binding

For example, only `CONSOLE` is registered while `production` configuration selects `EMAIL`. The `local` config works; the production branch remains untested.

This also applies across `local`, `staging`, `production` modes, regions, tenants, feature flags, or separate executables such as API servers, CLIs, and workers.

### 3.3. Right Interface Registered, Wrong Implementation

There is technically no missing binding, yet the app accidentally receives `NoOpReceiptSender` instead of the real sender. A smoke test checking only `!= null` can PASS, even though receipt delivery is silently skipped.

**Missing binding**, **wrong binding**, and **environment-incomplete binding** are related yet distinct errors.

### 3.4. Lazy Branch Never Initialized in Tests

A factory/provider might construct a client only when a request hits a rare feature. The root boots because only the provider was injected, while the factory was never called; missing config or binding errors appear only on first access.

This is a consequence of **lazy initialization** and startup checks, not a sign that DI itself is broken.

### 3.5. Tests Override Real Beans/Adapters Without Testing the Real Root

Some frameworks allow test configs or annotations to **override** production bindings with mocks. That is helpful when testing services, yet if every test overrides the missing bean, the entire suite stays green even though real config is broken.

### 3.6. Another Executable's Root Was Never Checked

A healthy Web API boot does not guarantee the batch worker has all listeners, senders, or repositories. With multiple entry points or executables, each real graph must be verified within its appropriate scope.

## 4. Plain Java Example: Missing Binding Lives at the Composition Root

We model a checkout system:

- `CheckoutService` needs `OrderRepository` and `ReceiptSender`.
- `CheckoutController` is the entry point.
- Configuration selects `CONSOLE` or `EMAIL`.
- The composition root maintains a **domain-typed registry** `Map<ReceiptChannel, ReceiptSender>`.
- We intentionally set up a case **selecting `EMAIL` without registering an email sender** to observe the failure.

The `Map` belongs strictly to the **composition area**; `CheckoutService` does not query a general service locator. Adapters use memory and print to console so no real database or email is touched.

Save the following in `WiringDiagnosticsDemo.java`:

```java
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

enum ReceiptChannel {
    CONSOLE, EMAIL
}

interface OrderRepository {
    void save(String orderId);
}

interface ReceiptSender {
    void send(String orderId);
}

// Logic nghiệp vụ chỉ nhận những port cần thiết.
final class CheckoutService {
    private final OrderRepository repository;
    private final ReceiptSender sender;

    CheckoutService(OrderRepository repository, ReceiptSender sender) {
        this.repository = Objects.requireNonNull(
                repository, "repository");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void confirm(String orderId) {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("INVALID_ORDER_ID");
        }

        repository.save(orderId);
        sender.send(orderId);
    }
}

final class InMemoryOrderRepository implements OrderRepository {
    private final List<String> saved = new ArrayList<>();

    @Override
    public void save(String orderId) {
        saved.add(orderId);
    }
}

final class ConsoleReceiptSender implements ReceiptSender {
    @Override
    public void send(String orderId) {
        System.out.println("CONSOLE_SENT:" + orderId);
    }
}

// Adapter demo, chỉ in ra stdout, KHÔNG gửi email thực tế.
final class DemoEmailReceiptSender implements ReceiptSender {
    @Override
    public void send(String orderId) {
        System.out.println("EMAIL_SENT:" + orderId);
    }
}

final class CheckoutController {
    private final CheckoutService service;

    CheckoutController(CheckoutService service) {
        this.service = Objects.requireNonNull(service, "service");
    }

    void handle(String orderId) {
        service.confirm(orderId);
        System.out.println("CONFIRMED:" + orderId);
    }
}

final class ApplicationGraph {
    private final CheckoutController controller;

    ApplicationGraph(CheckoutController controller) {
        this.controller = Objects.requireNonNull(
                controller, "controller");
    }

    void handle(String orderId) {
        controller.handle(orderId);
    }
}

// Hai cấu hình ở đây mô phỏng hai trạng thái đăng ký.
// registerEmailAdapter=false cố tình minh họa graph bị thiếu.
final class RuntimeOptions {
    final ReceiptChannel selectedChannel;
    final boolean registerEmailAdapter;

    RuntimeOptions(ReceiptChannel selectedChannel,
                   boolean registerEmailAdapter) {
        this.selectedChannel = Objects.requireNonNull(
                selectedChannel, "selectedChannel");
        this.registerEmailAdapter = registerEmailAdapter;
    }
}

final class ApplicationComposition {
    static ApplicationGraph build(RuntimeOptions options) {
        Objects.requireNonNull(options, "options");

        // Composition root: chọn và đăng ký các adapter cụ thể.
        Map<ReceiptChannel, ReceiptSender> senders =
                new EnumMap<>(ReceiptChannel.class);

        senders.put(ReceiptChannel.CONSOLE,
                new ConsoleReceiptSender());

        if (options.registerEmailAdapter) {
            senders.put(ReceiptChannel.EMAIL,
                    new DemoEmailReceiptSender());
        }

        ReceiptSender chosen = senders.get(options.selectedChannel);
        if (chosen == null) {
            // Fail-fast: báo tên vai trò thiếu, không dùng fallback ngầm.
            throw new IllegalStateException(
                    "WIRING_MISSING_SENDER:" + options.selectedChannel);
        }

        OrderRepository repository = new InMemoryOrderRepository();
        CheckoutService checkout = new CheckoutService(
                repository, chosen);
        CheckoutController controller =
                new CheckoutController(checkout);

        return new ApplicationGraph(controller);
    }
}

public class WiringDiagnosticsDemo {
    public static void main(String[] args) {
        System.out.println("Boot with missing EMAIL binding:");

        try {
            ApplicationComposition.build(
                    new RuntimeOptions(ReceiptChannel.EMAIL, false));
        } catch (IllegalStateException expected) {
            System.out.println(expected.getMessage());
        }

        System.out.println("Boot with fixed EMAIL binding:");

        ApplicationGraph app = ApplicationComposition.build(
                new RuntimeOptions(ReceiptChannel.EMAIL, true));

        app.handle("ORD-100");
    }
}
```

Run:

```bash
javac WiringDiagnosticsDemo.java
java WiringDiagnosticsDemo
```

Expected output:

```text
Boot with missing EMAIL binding:
WIRING_MISSING_SENDER:EMAIL
Boot with fixed EMAIL binding:
EMAIL_SENT:ORD-100
CONFIRMED:ORD-100
```

### 4.1. Where Is the Binding Actually Missing?

During the first bootstrap attempt:

```text
RuntimeOptions(EMAIL, false)
           |
           v
Sender map contains only CONSOLE key
           |
           v
senders.get(EMAIL) == null
           |
           v
WIRING_MISSING_SENDER:EMAIL
```

`CheckoutService` remains a well-designed DI class: both required dependencies appear in its constructor. **The bug lives in the composition root**: selecting `EMAIL` without a corresponding implementation.

The code deliberately has the `registerEmailAdapter` flag to reproduce missing configuration deterministically. In a real application, the cause might be an unloaded module, a profile-disabled binding, an uninvoked factory, or missing deployment config.

### 4.2. Why Is Checking Missing Bindings at the Root Better Than Ignoring Them?

A dangerous alternative is:

```java
// Anti-pattern: silent fallback when an EMAIL sender is required.
ReceiptSender chosen = senders.get(selectedChannel);
if (chosen == null) {
    chosen = orderId -> { /* skip sending */ };
}
```

The snippet above is a short illustration assuming `senders` and `selectedChannel` exist. The system can boot, orders get saved, yet **no receipt is ever sent**. If sending receipts is a mandatory requirement, silent fallback causes worse functional loss than a clear startup failure.

If there is a **business-valid** demo mode or receipt-disabled mode, the root must select that mode **explicitly**, with its own name and tests; never use it to paper over missing configuration.

### 4.3. What Constructor Injection Catches vs. Does Not Catch

`Objects.requireNonNull` in `CheckoutService` helps fail fast if anyone passes `null`. However:

- It cannot choose `EMAIL` vs. `CONSOLE` itself.
- It does not ensure senders are properly registered across all configs.
- It does not ensure the sender can make real network/email calls.
- It does not ensure adapter lifecycle and thread safety.

**Constructor injection makes dependencies explicit; composition tests verify whether dependencies are supplied properly.** These are two complementary layers of protection.

## 5. Unit Tests PASS Even While the Production Root Is Missing

Now we write a unit test that is **right for its scope**. It knows nothing about the root, because it only needs to verify `CheckoutService` coordinates the passed repository and sender properly.

Save `CheckoutServiceUnitTest.java` beside the demo file:

```java
final class RecordingOrderRepository implements OrderRepository {
    int calls;
    String lastOrderId;

    @Override
    public void save(String orderId) {
        calls++;
        lastOrderId = orderId;
    }
}

final class RecordingReceiptSender implements ReceiptSender {
    int calls;
    String lastOrderId;

    @Override
    public void send(String orderId) {
        calls++;
        lastOrderId = orderId;
    }
}

public class CheckoutServiceUnitTest {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        RecordingOrderRepository repository =
                new RecordingOrderRepository();
        RecordingReceiptSender sender =
                new RecordingReceiptSender();

        // Unit composition: cung cấp đủ fake bằng tay.
        CheckoutService service = new CheckoutService(
                repository, sender);

        service.confirm("UNIT-1");

        check(repository.calls == 1
                        && "UNIT-1".equals(repository.lastOrderId),
                "Không lưu đúng đơn");
        check(sender.calls == 1
                        && "UNIT-1".equals(sender.lastOrderId),
                "Không gửi thông báo đúng đơn");

        boolean invalidRejected = false;
        try {
            service.confirm(" ");
        } catch (IllegalArgumentException expected) {
            invalidRejected = true;
        }

        check(invalidRejected, "Không từ chối mã đơn rỗng");
        check(repository.calls == 1 && sender.calls == 1,
                "Dữ liệu sai vẫn phát sinh side effect");

        boolean missingRejected = false;
        try {
            new CheckoutService(repository, null);
        } catch (NullPointerException expected) {
            missingRejected = true;
        }

        check(missingRejected,
                "Constructor không từ chối dependency bắt buộc thiếu");
        System.out.println("UNIT PASS");
    }
}
```

Compile and run:

```bash
javac WiringDiagnosticsDemo.java CheckoutServiceUnitTest.java
java CheckoutServiceUnitTest
```

Output:

```text
UNIT PASS
```

This is **not a bad unit test**. It proves the service uses its supplied ports properly and handles invalid input; it has **no responsibility** to prove `ApplicationComposition.build(...)` registers every sender. The gap in the test suite is **missing a configuration verification layer**, not that all unit tests must be turned into integration tests.

## 6. Adding a Composition Smoke Test Going Through the Real Root

We need a test invoking **the exact assembly method the application uses** (here `ApplicationComposition.build`), across supported configurations.

Save `ApplicationCompositionSmokeTest.java` next to the other two files:

```java
public class ApplicationCompositionSmokeTest {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void missingBindingMustFailClearly() {
        boolean detected = false;

        try {
            ApplicationComposition.build(
                    new RuntimeOptions(ReceiptChannel.EMAIL, false));
        } catch (IllegalStateException expected) {
            detected = "WIRING_MISSING_SENDER:EMAIL"
                    .equals(expected.getMessage());
        }

        check(detected,
                "Root không phát hiện thiếu sender cho EMAIL");
        System.out.println("MISSING BINDING DETECTED");
    }

    static void supportedModesMustBoot() {
        // Chế độ console được hỗ trợ dù không đăng ký email.
        ApplicationGraph console = ApplicationComposition.build(
                new RuntimeOptions(ReceiptChannel.CONSOLE, false));
        console.handle("SMOKE-C");

        // Chế độ email phải có adapter email tương ứng.
        ApplicationGraph email = ApplicationComposition.build(
                new RuntimeOptions(ReceiptChannel.EMAIL, true));
        email.handle("SMOKE-E");
    }

    public static void main(String[] args) {
        missingBindingMustFailClearly();
        supportedModesMustBoot();
        System.out.println("GRAPH SMOKE PASS");
    }
}
```

Run:

```bash
javac WiringDiagnosticsDemo.java ApplicationCompositionSmokeTest.java
java ApplicationCompositionSmokeTest
```

Expected output:

```text
MISSING BINDING DETECTED
CONSOLE_SENT:SMOKE-C
CONFIRMED:SMOKE-C
EMAIL_SENT:SMOKE-E
CONFIRMED:SMOKE-E
GRAPH SMOKE PASS
```

### 6.1. Two Assertion Groups Serving Two Different Purposes

- **Negative test** `missingBindingMustFailClearly()`: supplies an **intentionally broken** configuration to prove the root detects the error and reports an actionable diagnostic code. This test passing does **not** mean the missing config is deployable.
- **Positive smoke test** `supportedModesMustBoot()`: builds graphs for modes **declared as supported** and invokes the entry point. If a supposedly valid config cannot be built by the root, the test must FAIL.

In real CI, supported production configurations must appear in the **positive** group using accurate bindings matching the test environment. Never call a missing configuration "verified" merely because a negative test expects it to fail.

### 6.2. Smoke Tests May Need Dedicated Verification Setup

Some adapters have constructors that are resource-heavy, require networking, or need secrets. To avoid hitting production from CI, you can:

1. Separate **binding/selection definitions** from side-effecting connection creation.
2. Use an authorized test environment or test doubles **strictly at the external system boundary**.
3. Keep enough real configuration and wiring paths under test to avoid replacing the entire root with a separate fake root.
4. Add separate integration tests for real adapters against test databases/test servers/sandboxes.

If a smoke test manually builds `new CheckoutService(fake, fake)` like a unit test, it **is not testing the root**. Naming the test `ApplicationSmokeTest` does not change that.

## 7. Repeatable Sequence for Diagnosing Missing Wiring

When receiving a report "all tests are green yet deploy failed," do not begin by tweaking annotations randomly or inserting `new` inside services. Use the following sequence.

### Step 1: Identify Which Phase Failed

- **Compile:** program lacks a matching constructor, type mismatch, or module missing a class at build.
- **Startup/bootstrap:** root missing binding, required config, or adapter construction fails.
- **READY yet first request fails:** dependency created lazily, route/handler uncreated, or a rare branch untouched.
- **Runtime after some time:** expired credentials, closed connection, captured request scope, or external dependency lost connectivity.

Different phases lead to **different test types**; do not lump everything under "DI is broken."

### Step 2: Record a Reproducible Configuration

Focus on **non-secret** details:

- Which executable and entry point are running?
- Which profile/mode is selected?
- Which feature/route failed?
- Which binding type is missing or wrong?
- Which root ran; is the factory lazy?
- Did failure happen before READY or inside a request/job?

Do not dump all environment variables, connection strings, tokens, or exception causes containing sensitive URLs just to find a DI bug. Log **missing key names** and standardized error codes instead of secret values.

### Step 3: Draw the Intended Graph and Actual Graph

```text
Intended graph:
  CheckoutController
      -> CheckoutService
           -> OrderRepository (SQL adapter)
           -> ReceiptSender (EMAIL adapter)

Actual graph in EMAIL mode:
  CheckoutController
      -> CheckoutService
           -> OrderRepository (SQL adapter)
           -> ReceiptSender (MISSING)
```

Listing classes alone is insufficient; identify **instances selected by profile**, scopes, and config sources. Two instances of the same interface can have different lifetimes and access permissions.

### Step 4: Compare Graph Assembly in Unit Tests vs. Executable

If unit tests wire `RecordingReceiptSender` while the application root needs `DemoEmailReceiptSender`, verify that the production root actually instantiates and passes `DemoEmailReceiptSender`. Do not edit the fake because unit tests have no fault within their scope.

### Step 5: Rebuild the Root with the Failing Configuration

If the error is a missing binding, prioritize adding a **composition smoke test** for that profile/mode. If lazy, add a step triggering the needed factory or contract-aligned readiness check. If real connectivity failed, add integration tests with a controlled test environment.

### Step 6: Fix at the Exact Boundary

- Missing registration: add the binding/adapter to the composition root or proper config module.
- Wrong implementation: fix selector/qualifier/binding name and test needed behavior.
- Missing config: add fail-fast validation and handle secrets safely.
- Wrong scope: fix dependency supply mechanism; never hold request-scoped instances in singletons.
- Wrong resource lifetime: fix ownership, start/stop, drain, and cleanup.
- Missing route/handler: register the real entry point and test routing, not just service construction.

### Step 7: Re-run Tests at Matching Scopes

Run unit tests to guard logic, composition smoke tests for graphs, integration tests for involved adapters, and regression tests through the failing entry point. With multi-mode configs, ensure the failing case is included in the **test matrix**.

## 8. Configuration Matrix: Do Not Test Only the "Default Environment"

A root may assemble cleanly with `CONSOLE` yet miss `EMAIL`. The more profiles, features, and executables exist, the greater the risk of missed branches.

| Executable | Configuration | Condition to Verify | Test Scope |
| --- | --- | --- | --- |
| CLI demo | CONSOLE | Console sender exists; command wired. | Positive composition smoke. |
| HTTP server | EMAIL | Email sender registered; real controller/route built. | Composition smoke + integration/sandbox. |
| Worker | EMAIL | Full consumer/handler/job graph; lifecycle managed. | Worker bootstrap smoke + message processing test. |
| Test profile | EMAIL *intentionally* missing binding | Root refuses before serving, clear error code. | Negative configuration test. |
| Optional feature off | No sender needed in non-receipt use case | Does not mistakenly require dependency or silent fallback. | Unused-path test + valid config. |

You do not need to test the **Cartesian product of every feature flag** if combinations explode. Select by risk: each executable, each profile with distinct wiring, each implementation group, key lazy branches, and previously broken combinations.

**Principle:** deployable modes/profiles must be explicitly listed; CI should not default to checking only whichever configuration is most convenient on a developer's laptop.

### 8.1. When Feature Flags Decide Whether a Dependency Is Required

There are two different models:

- **Mandatory feature:** if `EMAIL` is chosen, a matching `ReceiptSender` must exist and the root must error if missing.
- **Truly optional feature:** if email is disabled per product spec, the email sender need not be created; the controller/use case must reflect the non-sent status per contract, never pretending it sent.

Avoid ambiguous `null` in constructors to silently represent both "missing config" and "intentionally disabled feature." Represent them via explicit configuration/strategies and test every branch.

## 9. Early Detection: Validation at the Composition Root

A good root clearly separates:

```text
1. Parse configuration
2. Validate required settings and selection combinations
3. Resolve/register adapters for mandatory roles
4. Construct object graph
5. Start required adapters/lifecycle components
6. Validate readiness when contract requires
7. Expose entry point / accept work
```

In the example, `WIRING_MISSING_SENDER:EMAIL` surfaces at the selection step, before the root constructs `CheckoutService`. Reporting an error **naming the exact role** is far easier to diagnose than a `NullPointerException` on the first request.

### 9.1. Three Distinct Levels of Validation

| Level | Example | What Is Guaranteed |
| --- | --- | --- |
| **Type/constructor validation** | `Objects.requireNonNull(sender)`. | Constructor does not accept `null` for mandatory dependencies. |
| **Composition validation** | EMAIL mode must have exactly one valid `ReceiptSender`. | The root can assemble the graph under that choice. |
| **Readiness/integration validation** | Client can connect to test server or required service. | Connectivity condition held at check time; does not guarantee zero future errors. |

None of these levels fully replaces another. Notably, succeeding readiness at startup still does not guarantee a backend will never time out or expire tokens while serving.

### 9.2. Config Errors Should Be Clear Without Exposing Sensitive Data

Good messages:

```text
WIRING_MISSING_SENDER:EMAIL
CONFIG_MISSING:RECEIPT_ENDPOINT
INVALID_RECEIPT_TIMEOUT
```

Unsafe messages might dump the entire `RuntimeOptions`, URIs containing credentials, `Authorization` headers, or objects holding secrets. Log **role/key names and error codes**, never secret values. When external libraries throw exceptions possibly embedding sensitive input, sanitize causes/messages before sending them to centralized logs.

### 9.3. Constructor Injection Does Not Check Registration Policies

Even when every constructor checks `null`, bugs still happen when:

- Two implementations compete for one role with an unclear selector.
- Root picks `NoOp` instead of the real adapter.
- A handler is never wired to a router or queue consumer.
- A provider creates the wrong dependency on first request call.
- A per-request scope gets retained inside a singleton.
- Config is parsed yet never passed to the adapter needing it.

You must test **graph invariants**, not just `instanceof` or `!= null`.

## 10. Other Diagnostic Scenarios Beyond "No Binding"

### 10.1. Multiple Candidates, Unclear Which to Choose

If there are two `PaymentGateway` or two `ReceiptSender` beans for the same role, a container may report an ambiguous configuration, or a manual root may pick the wrong one.

**Diagnosis:** inspect selection conditions, names/qualifiers/keys, and test every supported mode. Never rely on `HashMap` iteration order or unspecified registration order.

### 10.2. Assembly Configuration Contains a Dependency Cycle

`ServiceA` requires `ServiceB` via constructor while `ServiceB` also requires `ServiceA`. A manual root cannot construct a pure constructor graph simply by reordering `new` calls. Containers may also detect and reject this depending on mechanism.

**Diagnosis:** review responsibility boundaries, split contracts, or move to a proper orchestration mechanism. Do not hide cycles with Service Locator or arbitrary providers merely to make startup tests pass.

### 10.3. Service Constructed Yet Entry Point Unused

A smoke test calling `new CheckoutService(...)` may PASS, while the router never registered `/checkout`, the CLI never registered the command, or the worker never registered the message handler.

**Diagnosis:** have at least one test at the **entry-point boundary** matching the executable. If the framework auto-discovers handlers, verify the handler actually exists and has its dependencies wired.

### 10.4. Startup Succeeds Yet Lazy Provider Fails on First Use

```java
// Pseudocode: root injects factory without invoking factory at startup.
CheckoutService service = new CheckoutService(
        repository,
        new LazyReceiptSender(() -> createEmailSender(config)));
```

This snippet uses a hypothetical decorator/factory not defined in the runnable example. If `createEmailSender` reads configuration or opens a connection on the first send, the root can report READY before discovering a missing secret.

**Diagnosis:** classify which dependencies must **fail fast before READY**, and which may be lazy per policy. If mandatory, use meaningful warm-up/readiness and test the real creation path; if optional, design explicit first-use failure handling and fallbacks.

### 10.5. Right Object, Wrong Lifecycle

A root may inject the right interface yet keep `RequestContext` from the first request inside a singleton, or close the connection pool before in-flight requests finish.

**Diagnosis:** test identity per scope, ownership, cleanup on exceptions, and shutdown. "Complete wiring" is only a necessary condition; **reference lifetimes must be compatible**.

## 11. Do Not Fix Wiring Bugs with Error-Hiding Hacks

| Hasty Fix | Why It Is Dangerous | Better Direction |
| --- | --- | --- |
| Instantiate adapter via `new` inside service when locator returns `null`. | Creates hidden dependency, mixes config with business logic. | Fix registration/selection at root; inject via constructor. |
| Attach `NoOpReceiptSender` as an unintended default. | Tests/health stay green while mandatory feature vanishes. | Demo/disabled modes must be explicit and tested. |
| Test only with fakes and skip bootstrap. | Fails to catch missing production graph wiring. | Keep unit tests, add real composition smoke tests. |
| Boot full framework/context for every unit test. | Tests slow down, causes blur, and overrides can still mask bindings. | Layer tests: fast units, selective root/integration tests. |
| Catch all startup errors and still report READY. | Shifts config errors into hard-to-spot request failures. | Fail fast for mandatory dependencies and log safe error codes. |
| Enable all profiles/bindings in CI to "make sure enough exist." | Creates combinations unlike production, hiding missing bindings in real profiles. | Build each valid config using the exact same selection mechanism. |
| Log full configuration/exceptions. | Can leak passwords, tokens, endpoints with credentials. | Log permitted fields and cross-referenceable error codes. |

## 12. When Using a DI Container, What Still Needs Checking?

Once you understand wiring in plain Java, a DI container can automate selecting, creating, and injecting. However, **the container does not guarantee all profiles and entry points have been verified**.

Common container configuration bugs:

- Bean/implementation unregistered or outside module scan range.
- Binding excluded by profile, condition, feature flag, or environment config.
- Multiple beans of the same type, with unclear or wrong qualifier/selection.
- A bean replaced by a mock/test override, making tests pass differently from production.
- Singleton/request/task scopes combined incorrectly.
- Circular dependencies or incompatible initialization lifecycles.
- Lazy bean exploding only on first access.
- Controller/listener unregistered even though the service exists in the container.
- Startup/shutdown hooks failing to manage application-created resources properly.

### 12.1. Testing the Container with Production-Like Configurations

A container smoke test should:

1. Load the **actual configuration modules of the executable** under test.
2. Select profiles/feature flags representative of real deployment states.
3. Avoid overriding the very bindings **you want to verify** with mocks.
4. Confirm the graph builds and critical entry points/handlers are present.
5. If readiness is required, trigger lazy initialization paths or appropriate integration checks.
6. Clean up the container and resources following framework lifecycle rules.

Annotation names, scan policies, qualifiers, laziness, and destroy callbacks **depend on the framework**. Never conclude from generic DI container syntax that all implementations loaded properly; read the framework contract and test using that exact bootstrap path.

### 12.2. The Root Need Not Live in a Single File

An application may organize wiring into multiple factories/modules coordinated by a composition root. Tests do not need to assert every `new` call sits inside `main`; they must verify the **actual bootstrap path** created and connected the graph right.

Conversely, if tests call an auxiliary factory that the executable never invokes, tests still stay green. Diagnostics must trace the **path from the startup entry point**, not just test a standalone wiring module.

## 13. What Checkpoints Should CI/CD Have?

A sensible pipeline for wiring can be split into groups:

```text
Compile / static checks
          |
          v
Fast unit tests (fakes, Clock.fixed, no network)
          |
          v
Composition smoke tests
  - executable A / profile X
  - executable A / profile Y
  - worker B / profile Z
          |
          v
Selected integration tests
  - database/test server/queue/sandbox
          |
          v
Deployment smoke/readiness checks
  - routes/handlers registered
  - mandatory config valid
  - critical resources ready
```

Checkpoints can run at different stages; not all tests must run on the same machine or environment. What matters is that **each checkpoint has a clear scope and PASS criterion**.

### 13.1. Do Not Open Production Connections Just to Check Wiring

Root smoke tests in CI must not cause side effects like charging money, emailing customers, or writing production data. For real adapters, use sandbox/test-server configs or structural-validation-only modes where appropriate. Checks involving I/O must have explicit access permissions, cleanup, and impact boundaries.

One design option is separating **config/binding validation** from **connection warm-up**, yet adding supplementary tests verifying real warm-up. Splitting phases speeds checks up—it is not an excuse to ignore connectivity errors.

### 13.2. Do Not Turn Health Checks into Fake Tests

A `/health` endpoint returning HTTP 200 merely because the process is running does not prove mandatory dependencies are wired properly. `Liveness` and `readiness` have different goals.

If readiness requires the email sender or database to be usable, define checks matching the operational contract. At the same time, ensure health checks avoid dangerous side effects or triggering costly uncontrolled requests.

### 13.3. Record Actionable Causes

An error such as `WIRING_MISSING_SENDER:EMAIL` identifies the missing **role** and **config choice**, guiding fixes at the composition root. Including correlation IDs or permitted module names can help. Avoid dumping secrets, raw request bodies, tokens, or unreviewed library causes into telemetry.

## 14. Practice Exercise: A Worker Using Different Config from the API

**Context:** an ordering system has two executables:

- **API server:** creates orders and writes them to the repository.
- **Worker:** reads `ORDER_CREATED` events, selects `NotificationSender` by `EMAIL` or `SMS` channel, and sends notifications.

Unit tests for `NotificationService` use `FakeMessageRepository` and `RecordingNotificationSender`; all PASS. The API also starts cleanly. However, the production worker selects `SMS` while the wiring module registered only the `EMAIL` sender.

Perform the following:

1. **Draw the two object graphs** for the API and worker. Distinguish shared bindings from worker-only bindings.
2. **Explain why unit tests PASS:** what did fakes in unit tests prove, and why did they never hit the missing `SMS` error?
3. **Design error codes:** if the worker chooses `SMS` with no sender available, what error should the composition root report and in which phase?
4. **Write root smoke tests:** build the worker graph in `EMAIL` and `SMS` modes, verify both supported modes build the entry point and invoke the handler in a safe environment.
5. **Write negative tests:** intentionally omit the `SMS` sender and assert the root fails fast without falling back to `EMAIL` or `NoOp`.
6. **Distinguish config check from I/O:** does the root creating `SmsSender` prove the real SMS API will accept tokens and requests? Which integration test is needed?
7. **Handle laziness:** if the SMS client is constructed when the first message arrives, what readiness check or first-use failure policy must be added?
8. **Handle lifecycle:** who owns the SMS client and message consumer? When the worker shuts down, in what order must it stop receiving messages, process in-flight work, and close resources?
9. **Multi-environment config:** build a local/staging/production matrix. In which profile is the SMS sender registered, and in which may it be disabled? Write out the binding selection rule.
10. **Protect data:** a missing token error may log the key name without logging the value. Propose two safe error codes and two permitted metadata fields.

**Reference hints:** fake-based unit tests rightly verify `NotificationService` logic; the bug is in the **worker composition root** and `SMS` config. Separate graphs by executable, add smoke tests for supported modes, and integration tests for the SMS sandbox. If `SMS` is mandatory, reject startup on missing bindings; if optional, represent the disabled mode explicitly. With lazy clients, check readiness at the right time. Never assume a healthy API server boot means the worker has all its dependencies.

## 15. Quick Diagnostic Checklist

| Question | Sign to Look For |
| --- | --- |
| Do unit tests use the application's root? | Clearly know unit tests use their own graph and another test layer verifies the root. |
| Are supported modes/profiles listed? | Have a minimal configuration matrix per executable. |
| Does the root reject missing mandatory dependencies? | Fail-fast error codes exist, no silent `null` or No-Op fallbacks. |
| Does the binding supply the right implementation, not just right interface? | Tests verify key/profile selection and entry-point behavior. |
| Are critical lazy branches tested? | Readiness/warm-up or contract-aligned first-use tests exist. |
| Is the entry point actually registered and called in tests? | Do not merely assert the service constructor succeeds. |
| Are scope and ownership verified? | No request context kept in singletons; close properly after stop/drain. |
| Do tests mask production config via mock overrides? | Root smoke tests do not replace the very bindings being proven. |
| Do real adapters have integration tests in a safe environment? | I/O, protocols, and critical boundary error handling are tested. |
| Do diagnostic logs expose secrets? | Only permitted error codes and metadata fields are emitted. |
| When adding a new implementation/route, which tests must change? | Have a process to update the config matrix and relevant graph smoke tests. |

**Key point to remember:** **Passing unit tests do not mean the application composition root has been verified.** Constructor injection makes each class's dependencies clear, yet only tests that **actually assemble the executable's graph with matching configurations** can catch missing/wrong bindings at the wiring boundary. Combine unit tests with composition smoke tests, readiness, and targeted integration tests; report missing mandatory config early, avoid silent fallbacks, and verify scopes and lifecycles before delegating wiring to a DI container.
