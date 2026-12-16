# Distinguishing Source, Binary, and Behavioral Compatibility

When upgrading a library, the fact that an application compiles successfully does not prove the new version is safe to use. A change can allow old source code to compile while breaking previously compiled binaries, or preserve both API and binary linkage while altering the behavior the program relies on. Three aspects that must be evaluated separately are **source compatibility**, **binary compatibility (ABI compatibility)**, and **behavioral compatibility**.

Distinguishing these aspects helps development teams pick the right checks when changing a library, framework, or dependency version. It also avoids overly optimistic assessments based on a single build: source compatibility protects recompilation, binary compatibility protects pre-compiled artifacts, and behavioral compatibility protects the guarantees callers observe at runtime.

In loose-coupling design, a library contract is the boundary between the providing module and the consuming module. A good contract limits the details consumers need to know, keeps important signatures and semantics stable, and allows internal implementations to evolve. After this lesson, you can:

- Distinguish source compatibility, binary compatibility, and behavioral compatibility.
- Predict the impact of Java API changes on source code and compiled bytecode.
- Identify changes that preserve signatures yet alter behavior.
- Evaluate ABI, transitive dependencies, and library upgrade impacts.
- Use versioning and SemVer as change-management signals rather than absolute proof of compatibility.
- Design appropriate compile-time, binary compatibility, and contract/behavior tests.

## 1. Three Different Questions When Upgrading a Library

Suppose an application uses a `PaymentClient` library. Version 1 provides:

```java
public interface PaymentClient {
    PaymentResult charge(PaymentRequest request);
}
```

The consumer compiles its code against version 1, producing `.class` files and deploying the application. When version 2 of the library arrives, three questions must be answered:

1. **Source compatibility:** if we take the old consumer source code and recompile it against version 2 of the library, does the code continue to compile without edits?
2. **Binary compatibility:** if we keep the `.class` files already compiled against version 1 and only swap the library for version 2, can the JVM link and run the program?
3. **Behavioral compatibility:** when the program runs with version 2, do the results, errors, side effects, and guarantees the consumer relies on still hold?

```mermaid
flowchart TD
    Change[Library change] --> Source[Source compatibility\nRecompile old code?]
    Change --> Binary[Binary compatibility\nRun old binaries?]
    Change --> Behavior[Behavioral compatibility\nObservable behavior preserved?]
    Source --> Decision[Upgrade evaluation]
    Binary --> Decision
    Behavior --> Decision
```

The three questions are related but not interchangeable. A library can be source-compatible yet binary-incompatible; or compatible in both yet change semantics, causing the application to malfunction.

## 2. Source Compatibility

A library version is source-compatible when consumer source code valid under the old version can still compile against the new version without modifications to adapt to the new API.

For example, the old version has:

```java
public class PriceFormatter {
    public String format(Money amount) {
        return amount.toString();
    }
}
```

The consumer uses:

```java
String label = formatter.format(total);
```

If the new library version removes `format(Money)` or renames it to `render(Money)`, the old consumer will fail to compile when recompiled. This is a source-incompatible change.

Source compatibility is commonly affected by:

- Removing or renaming public classes, methods, constructors, fields, or packages.
- Changing parameter types or return types so old code can no longer call them.
- Adding a checked exception to a signature, forcing callers to catch or declare the exception.
- Changing generic bounds or overloads such that old calls become ambiguous.
- Narrowing visibility so consumers can no longer access the API.
- Changing annotations or code-generation rules that consumers depend on at compile time.

Not every API change breaks source compatibility. Adding a method overload may let old code compile, yet could also make a previously valid call ambiguous or select a different overload upon recompilation. Therefore, verify using real consumer source code rather than looking only at signature diffs.

## 3. Binary Compatibility and ABI

Binary compatibility describes the ability of artifacts compiled against an old version to continue linking and running with a new library version without recompiling the consumer. In Java, bytecode references classes, methods, and fields using linkage metadata such as class names, member names, and descriptors.

For instance, old bytecode may reference the method `format(Money): String`. If the new library deletes that method or alters its descriptor, the JVM may fail to find the member required by the binary and throw a linkage error such as `NoSuchMethodError` when that code path executes.

Changes that risk breaking binary compatibility:

- Removing a method or field referenced by old binaries.
- Renaming a class, method, or field.
- Changing parameter types or return types such that the method descriptor changes.
- Changing a class to an interface or vice versa.
- Reducing visibility of a required member.
- Changing inheritance or interface relationships in ways that invalidate old linkage.
- Removing a constructor called by old binaries.

For example, version 1:

```java
public class TaxCalculator {
    public Money calculate(Money netAmount) {
        return ...;
    }
}
```

If version 2 changes the return type to `TaxBreakdown`, consumer source code can be updated to recompile, yet old binaries still expect a method descriptor returning `Money`. The JVM fails to find a member with the matching descriptor and can throw `NoSuchMethodError`.

Java does not allow overloading two methods differing only by return type within the same class, yet the return type is still part of the method descriptor at the JVM level. Thus, changing the return type is a meaningful change for binary linkage.

ABI (Application Binary Interface) is a broader concept describing binary-level rules between components such as calling conventions, layouts, symbols, and data types. For Java/JVM, binary compatibility is usually analyzed via bytecode and linkage; for native libraries, ABI can also cover struct layouts, exported symbols, calling conventions, and memory management rules.

## 4. Behavioral Compatibility

A library is behaviorally compatible when valid programs using the API continue to observe outcomes and guarantees consistent with the prior contract. Behavior encompasses much more than return values:

- Business results and calculation rules.
- Error/exception types and trigger conditions.
- Side effects, operation ordering, and atomicity.
- Null rules, default values, and boundary-data handling.
- Consistency, idempotency, and thread-safety if promised.
- Precision, units, rounding rules, and time interpretation.
- Performance or resource limits if they are part of the contract/SLO.

For example, `TaxCalculator.calculate()` keeps the same name, parameters, and return type. The new version compiles and links normally, yet changes rounding from per-invoice-line rounding to final-total rounding. Results may differ by one minor currency unit. This is a behavioral change even though source and binary compatibility are preserved.

Another example: `findCustomer(id)` previously returned `Optional.empty()` when no customer existed; the new version throws `CustomerNotFoundException`. The Java signature may not change, yet callers relying on the old representation of absence will behave differently.

Behavioral changes can break consumers without compile or linkage errors. Hence, reading an API diff or running the compiler is insufficient to evaluate an upgrade.

## 5. Comparison Table of the Three Compatibility Types

| Aspect | Verification question | What is protected | Example failure |
|---|---|---|---|
| Source compatibility | Does old source code recompile? | Developers and consumer source | Removed method causes compile error |
| Binary compatibility | Do old binaries link/run with the new library? | Compiled artifacts and runtime linkage | `NoSuchMethodError`, `NoSuchFieldError`, `AbstractMethodError` |
| Behavioral compatibility | Does the program preserve observable outputs and promises? | Consumer runtime logic and expectations | Rounding rules, exceptions, or side effects change |

A single change can span multiple categories. Removing a method typically breaks both source and binary compatibility. Changing null handling may preserve both source and binary compatibility while breaking behavioral compatibility.

## 6. Example: Adding an Overload Can Affect Source Without Necessarily Affecting Old Binaries

Suppose version 1 has:

```java
public class MessageSender {
    public void send(String message) {
        // Send message.
    }
}
```

The consumer compiles:

```java
sender.send(null);
```

Version 2 adds an overload:

```java
public void send(String message) { ... }
public void send(URI destination) { ... }
```

When recompiled, the call `send(null)` becomes ambiguous because `null` matches both `String` and `URI`. Source compatibility is affected even though the old method remains.

Previously compiled binaries still contain a call to the `send(String)` descriptor, so they can continue linking as long as that method stays intact. This example shows a change can break source compatibility without breaking binary compatibility.

When designing APIs, avoid adding overloads that render common calls ambiguous. Use distinct method names like `sendText()` and `sendTo()`, or explicit wrapper types.

## 7. Interface Changes and Default Methods

Public interface changes require evaluating both consumer source and binaries. Adding an abstract method to an interface forces existing implementing classes to supply the new implementation upon recompilation; if an old binary runs against the new interface and invokes that method on an implementation lacking it, runtime can throw `AbstractMethodError`.

Java 8 introduced default methods so interfaces can provide default behavior:

```java
public interface Auditable {
    default String auditCategory() {
        return "GENERAL";
    }
}
```

Default methods often help add capabilities without forcing all old implementations to declare the method immediately. However, they do not guarantee safety in every case:

- An implementing class might already have a method with the same signature and a different meaning.
- Two parent interfaces might supply conflicting default methods.
- The default behavior might be inappropriate for all implementations.
- Consumer source might encounter issues upon recompilation due to inheritance or overload rules.

Add a default method only when a sensible default behavior applies to all implementations under the contract. Otherwise, consider a separate capability interface or another adapter/extension point.

## 8. Changes to Exceptions and Errors

In Java, checked exceptions are declared in source signatures but are not encoded in JVM method descriptors the way parameter/return types are. Consequently, adding a checked exception can prevent consumer source from recompiling, even while old binaries still link. At runtime, the new exception can still be thrown and alter behavior.

For example, old version:

```java
public Receipt issue(Invoice invoice) {
    ...
}
```

New version declares:

```java
public Receipt issue(Invoice invoice) throws TaxServiceUnavailableException {
    ...
}
```

Old consumer source may have to add `try/catch` or `throws`. Old binaries may link, yet if the new exception is actually thrown, callers may not handle it as expected.

Changing runtime exception types, status codes, or error conditions can also be a behavioral breaking change even without altering descriptors. Document errors in the contract, preserve published error classifications, or provide clear migration.

## 9. Changes to Collection Behavior, Ordering, and Null

Small implementation changes can break consumers relying on old behavior:

- A collection previously preserved insertion order, while the new version returns an unspecified order.
- An API previously accepted `null` to mean "no filter", while the new version rejects null.
- A method previously returned a mutable copy, and now returns an immutable collection so callers cannot modify it.
- A cache previously returned fresh data after writes, and now has eventual consistency.
- A method previously was thread-safe, and now uses unsynchronized shared mutable state.
- An operation previously was atomic, and now performs partial updates before throwing an exception.

If the contract never promised ordering or mutability, the change may not formally be a breaking change; yet consumers may have relied on the observed behavior. Contract tests and documentation must clarify which parts are supported guarantees and which are unguaranteed implementation details.

To reduce coupling, publish necessary semantics and avoid letting consumers depend on internal structures like concrete collection types, accidental ordering, or unpromised cache states.

## 10. Source Compatibility Does Not Imply Behavioral Compatibility

A change can recompile cleanly yet produce different outputs:

```java
public Money calculateFee(Shipment shipment) {
    // Version 1: calculate fee based on actual weight.
    return rate.multiply(shipment.actualWeight());
}
```

Version 2 keeps the same method but switches to volumetric weight when greater:

```java
public Money calculateFee(Shipment shipment) {
    Weight billable = max(shipment.actualWeight(), shipment.volumetricWeight());
    return rate.multiply(billable);
}
```

Consumer source still compiles and binaries still link, yet invoices may increase. If the prior contract promised calculation by actual weight, this is a behavioral breaking change.

This change may be a valid business requirement, but it must be released as a contract change with notice, configuration, or proper versioning. Do not treat it as an internal refactor simply because the signature is unchanged.

## 11. Semantic Versioning Is a Signal, Not Proof

Semantic Versioning (SemVer) uses the `MAJOR.MINOR.PATCH` structure to communicate change magnitude against the public contract:

- **PATCH:** bug fixes compatible with the published API, introducing no breaking changes.
- **MINOR:** adding functionality in a backward-compatible manner.
- **MAJOR:** incompatible changes requiring consumer adjustments.

For example, `2.4.1` to `2.5.0` typically denotes compatible feature additions; `2.5.0` to `3.0.0` signals a major change that may require migration.

However, SemVer is only helpful when the publisher clearly defines the public API and follows the rules. A library may bump PATCH yet accidentally alter behavior; an internal library may not use SemVer; a transitive dependency may change without the application's direct version changing. Use version numbers as initial input, then inspect release notes, API diffs, binary compatibility, and behavior.

For libraries below 1.0.0, SemVer conventions may allow more frequent changes depending on project policy. Read the library's own versioning policy rather than assuming every minor release is compatible.

## 12. Transitive Dependencies Alter the Compatibility Surface

A direct library may upgrade a transitive dependency. For example, the application depends on `reporting-sdk`, while the SDK depends on `json-parser`. Upgrading `reporting-sdk` can change the resolved version of `json-parser` even though the application does not declare it directly.

```mermaid
flowchart TD
    App[Application] --> SDK[reporting-sdk]
    SDK --> Parser[json-parser]
    SDK --> Http[http-client]
    App --> Domain[domain-model]
```

Transitive dependency changes can cause:

- Version or classpath conflicts.
- `NoSuchMethodError`/`ClassNotFoundException` because runtime uses a different version than compile time.
- Changes in default TLS, timeouts, serialization, or retries.
- Changes in a transitive API that consumers inadvertently used directly.
- Discrepancies across local, CI, and production environments due to unlocked dependency resolution.

Do not directly use classes from a transitive dependency if the primary library does not publish them as part of its public API. If a consumer needs that dependency, declare it directly and manage its version explicitly or wrap it behind an internal adapter.

## 13. Compile Classpath and Runtime Classpath

An application can compile successfully yet fail at runtime if the runtime classpath differs from the compile classpath. For example, a consumer compiles against a library version with a new method, while production loads an older version pulled by another dependency.

Common errors:

- `NoClassDefFoundError`: a required class is unavailable when runtime loads or initializes it.
- `ClassNotFoundException`: the class-loading mechanism cannot find the requested class name.
- `NoSuchMethodError`: bytecode references a method descriptor absent in the loaded class.
- `NoSuchFieldError`: bytecode references a nonexistent field.
- `AbstractMethodError`: runtime encounters a method call needing an implementation and finds none.
- `IncompatibleClassChangeError`: class/interface structure or binary relationships changed incompatibly.

These errors are usually linkage/runtime errors, not source compiler errors. Inspect the dependency tree, resolved runtime artifacts, classloaders, and application packaging. For Java applications, Gradle/Maven dependency insight or dependency tree helps identify the actual selected version.

## 14. Controlling Dependencies and Versions in an Application

To reduce upgrade risk:

- Declare direct dependencies that the application actually uses.
- Use dependency constraints, BOMs, or version catalogs to manage related library groups.
- Lock or record resolved dependency versions in the build/release pipeline where appropriate.
- Inspect the dependency tree and conflicts during upgrades.
- Avoid forcing versions with arbitrary resolution rules without verifying compatibility.
- Update related libraries against a tested matrix.
- Track security updates while running compatibility test suites before releasing.

Do not keep old dependencies indefinitely out of fear of change. Outdated versions may contain security vulnerabilities or already-fixed bugs. The goal is controlled upgrades backed by contracts, tests, and rollback plans.

## 15. Designing Facades/Adapters to Reduce External Library Impact

If multiple business modules directly use a vendor library's API, replacing the library can cause widespread changes. An internal facade or adapter can provide a more stable contract:

```java
public interface DocumentRenderer {
    RenderedDocument render(Document document, RenderOptions options);
}
```

The adapter depends on the specific library:

```java
final class VendorDocumentRenderer implements DocumentRenderer {
    private final VendorPdfEngine engine;

    VendorDocumentRenderer(VendorPdfEngine engine) {
        this.engine = engine;
    }

    @Override
    public RenderedDocument render(Document document, RenderOptions options) {
        VendorResult result = engine.createPdf(
            mapDocument(document),
            mapOptions(options)
        );
        return mapResult(result);
    }
}
```

Business modules depend only on `DocumentRenderer`. When upgrading or swapping vendors, translation is localized within the adapter. This applies encapsulation and Dependency Inversion: library details sit behind an application-owned contract.

Do not build wrappers just to rename every method without hiding semantics or narrowing the scope of change. Adapters are valuable when they isolate vendor types, exceptions, lifecycles, configuration, or volatile behavior.

## 16. Testing Source Compatibility

To verify whether consumer source code compiles against a new library version, maintain a consumer fixture suite representing how the API is used:

1. Take sample source code written against the supported public API.
2. Compile the fixture against the new library version.
3. Do not edit the fixture just to make the build green; if edits are required, record the potential source-compatibility break.
4. Include overloads, generics, lambdas, method references, and null literals prone to ambiguity.
5. Also test consumers using annotation processors or code generation if the library supplies those tools.

A source compatibility test does not need to test the entire application. It should represent the public API usage patterns the publisher commits to supporting.

## 17. Testing Binary Compatibility

Binary compatibility tests must compare public/protected APIs or run pre-compiled artifacts against the new library.

Approaches:

- Use API/ABI checker tools to compare public classes, methods, fields, constructors, and hierarchies between two versions.
- Compile a consumer fixture against the old version, save the `.class` files, then run the fixture against the new library version without recompiling.
- Test plugins or independently deployed application modules that cannot upgrade simultaneously.
- Run on the exact runtime/JDK and classloader close to the release environment.

Do not merely run `mvn test` or `gradle test` after upgrading a dependency if the build automatically recompiles all modules. That build checks source compatibility of current code, yet can miss binary compatibility with old consumer artifacts.

## 18. Testing Behavioral Compatibility

Behavioral compatibility must verify the guarantees consumers observe. A contract test suite can capture:

- Outputs for representative and boundary inputs.
- Null/absence and default rules.
- Exceptions or business errors.
- Ordering, mutability, and side effects.
- Rounding rules, timezones, locales, and units.
- Idempotency, consistency, and thread-safety if promised.

Example contract test for a formatter:

```java
abstract class PriceFormatterContractTest {
    protected abstract PriceFormatter createFormatter();

    @Test
    void formatsZeroAmountWithCurrency() {
        assertEquals("0 VND", createFormatter().format(Money.zero("VND")));
    }

    @Test
    void doesNotChangeTheInputAmount() {
        Money amount = money("125.50", "USD");
        createFormatter().format(amount);
        assertEquals(money("125.50", "USD"), amount);
    }
}
```

Running the same contract test suite against a new implementation catches altered behavior. However, tests should derive from the published contract rather than freezing every accidental detail of the old implementation.

## 19. Pre-Upgrade Verification Matrix

| Check | How to verify | Question to answer |
|---|---|---|
| Source compatibility | Compile consumer fixtures against the new version | Does old valid source need edits? |
| Binary compatibility | Run old binaries with the new version; API/ABI diff | Do old artifacts still link? |
| Behavioral compatibility | Contract, regression, and integration tests | Do outputs/errors/side effects keep promises? |
| Dependency resolution | Dependency tree and runtime classpath | Did any transitive versions or conflicts change? |
| Runtime compatibility | Run on the target JDK/container | Are there linkage, reflection, serialization, or classloader issues? |
| Operational compatibility | Load, latency, and resource tests | Did timeout, retry, memory, or connection behaviors change? |

A library can pass all three primary compatibility checks yet still cause operational issues if memory footprint, thread usage, or latency shifts significantly. Include critical operational characteristics in SLOs and dedicated tests.

## 20. Versioning and Communicating Changes

When releasing a library, release notes should clearly state the type of change:

- Newly added APIs.
- Deprecated old APIs and removal plans.
- Whether source/binary compatibility changed.
- Whether semantics, defaults, exceptions, or side effects changed.
- Whether transitive dependencies and JDK/runtime requirements changed.
- Migration guides and replacement examples.

Under SemVer, breaking changes in the public API or behavioral contract should be considered for a MAJOR version per the library's policy. However, behavioral changes can be missed if relying solely on API diff tools; review release notes and contract tests.

Deprecations should include notice and a reasonable transition period. Do not delete a public method immediately upon introducing a new one if consumers need migration time. If semantics must be fixed, provide a new method with a clear name, retain the old method during the transition window, and mark it deprecated.

## 21. Process for Evaluating a New Library Version

Before upgrading a dependency, perform these steps:

1. **Determine usage scope.** Locate modules, classes, and public APIs called by the application; distinguish direct APIs from transitive dependencies.
2. **Read release notes and migration guides.** Record API, JDK, dependency, configuration, and behavioral changes.
3. **Check source compatibility.** Compile consumer fixtures or representative modules against the new version.
4. **Check binary compatibility.** Compare API/ABI and run old artifacts without recompiling.
5. **Check behavioral compatibility.** Run contract, regression, and integration tests with critical inputs/errors.
6. **Check dependency resolution.** Inspect the dependency tree, runtime classpath, and version conflicts.
7. **Assess operations.** Measure latency, memory, thread/connection usage, and retry/timeout behavior if relevant.
8. **Plan rollout.** Use canary, staged rollout, or a rollback plan when risk is high.
9. **Update adapters if needed.** Isolate vendor changes within the boundary rather than editing many business modules.
10. **Record decisions.** State which compatibility aspects were checked, remaining limitations, and consumers needing migration.

## 22. Common Assessment Mistakes

| Misconception | Why it is wrong | Correct evaluation |
|---|---|---|
| "The build is green so old binaries work" | Builds usually recompile consumers | Run old artifacts against the new library |
| "Method signature didn't change so behavior didn't change" | Semantics, errors, ordering, or side effects may change | Run behavioral contract tests |
| "No compile errors means the API is compatible" | Binaries can still hit linkage errors at runtime | Check ABI and actual classpath |
| "PATCH is always safe" | Publishers may misclassify or miss behavior breaks | Read release notes and test consumers |
| "Transitive dependencies aren't the app's responsibility" | They still resolve onto the runtime classpath | Inspect dependency tree and manage versions |
| "Adding an overload is always additive" | Source calls can become ambiguous or switch overloads | Compile consumer fixtures with edge cases |
| "Adding a default method is always safe" | Can conflict or violate semantics | Check old implementations and contracts |

## Key Takeaways

Source compatibility asks whether old consumer source code can recompile; binary compatibility asks whether already-compiled artifacts continue to link and run; behavioral compatibility asks whether observable results, errors, and promises still hold. In Java, changing method descriptors, class hierarchies, or public members can cause linkage errors for old binaries; changing checked exceptions or overloads can affect source; changing calculation rules, nulls, ordering, side effects, or consistency can break behavior even with unchanged signatures. When upgrading a library, check all three layers, transitive dependencies, and the runtime classpath. SemVer and API diffs are useful signals, but must be combined with consumer compile tests, binary compatibility tests, and behavioral contract tests. Place external libraries behind facades/adapters with application-owned contracts to bound impact as dependencies evolve.
