# Controlling the Propagation of Transitive Dependencies

A component rarely depends only on what it calls directly. It can also be affected by libraries, modules, or services sitting behind those dependencies. These are transitive dependencies. When a detail deep in the dependency graph changes, impact can propagate upward through multiple layers if upper components expose data types, behaviors, or contracts from lower components.

In loose coupling design, the goal is not eliminating all transitive dependencies. Any real-world application needs foundational libraries and collaborating components. What must be controlled is the **propagation path of change**: which component truly needs to know which details, which contracts are allowed across boundaries, and where differences must be absorbed.

For example, the Orders module calls the Payments module; Payments uses a payment provider's SDK. If Orders only receives a payment result belonging to the internal model, swapping the SDK can be handled inside Payments. However, if Orders' API directly returns SDK data types, or Orders services call the SDK through a transitive dependency, vendor changes can spread across many parts of the application.

## 1. What Is a Transitive Dependency?

Suppose module A depends directly on module B, and B depends on module C. Then A has an indirect dependency path to C through B:

~~~mermaid
flowchart LR
    A[Module A] --> B[Module B]
    B --> C[Module C]
~~~

A does not necessarily call C directly, yet changing C can still affect A if B forwards C's data types, exposes C's API, relies on C's behavior, or alters the contract A uses.

Transitive dependencies can appear at multiple levels:

- **Source code and data types:** A imports types from C even though it only declares a dependency on B.
- **Builds and libraries:** library B declares C as a dependency, bringing C into the application's dependency graph.
- **Runtime:** B calls C while handling a request, so incidents or behavioral changes in C affect the result A receives.
- **Data and contracts:** B forwards schemas, status codes, exceptions, or formats defined by C.
- **Business assumptions:** A relies on an assumption about how C processes work, even without a direct call from A to C.

Therefore, distinguish the **dependency graph** from **change propagation exposure**. A library can appear in the runtime graph without exposing its API to consumers. Conversely, a small library data type appearing in a public API signature can force many consumers to depend directly on it.

## 2. When Do Transitive Dependencies Become a Problem?

A long dependency path is not automatically bad design. Problems arise when a component must understand or change alongside details it does not own.

Common warning signs:

| Sign | Possible Impact |
| --- | --- |
| B's public API returns data types defined by C | Consumers of B become tied to C and C's type versions |
| B exposes C's exceptions or annotations | Consumers must handle or configure C's details |
| A uses C directly because C happens to be on the classpath via B | A has a hidden dependency that breaks easily when B changes build config |
| B forwards C's entire API | B creates no meaningful boundary and C's changes leak outward |
| Multiple modules interpret C's schemas or status codes | Translation rules are duplicated and easily diverge |
| A change in C forces multiple consumers to change even when business needs are unchanged | Boundaries are exposing unnecessary details |

For example, Payments uses a Provider SDK and returns `ProviderPaymentResponse` to Orders. Orders reads `providerStatus`, `providerReference`, and `providerErrorCode`. When switching providers, the new response model may differ; Orders must change even though its business logic still only needs to know whether payment was approved, pending, or declined.

A good boundary converts that response into a `PaymentOutcome` belonging to the application's contract. Then only the integration adapter needs to know the provider's structure.

## 3. Distinguishing the Dependency Graph from API Exposure

In architectural analysis, examine at least two perspectives:

1. **Dependency graph:** which component needs which component to build or run?
2. **Exposure surface:** which data types, exceptions, configurations, and behaviors from a dependency cross the public API?

~~~mermaid
flowchart TB
    subgraph BAD["Exposing Dependencies"]
        O1[Orders] --> P1[Payments API]
        P1 --> SDK1[Provider SDK]
        O1 -. "uses ProviderResponse" .-> SDK1
    end
    subgraph GOOD["Limiting Exposure"]
        O2[Orders] --> PORT[PaymentPort]
        AD[Provider Adapter] -. "implements" .-> PORT
        AD --> SDK2[Provider SDK]
    end
~~~

In the first diagram, Orders may compile because the SDK is placed on the classpath via Payments, yet using `ProviderResponse` creates a direct source-code dependency even though Orders' build file does not declare it explicitly. This is a hidden dependency. When Payments stops exposing the SDK on the classpath or changes versions, Orders may fail to compile.

In the second diagram, Orders knows only `PaymentPort` and domain data types. The adapter is responsible for using the SDK. The dependency graph still has a relationship between the adapter and the SDK, but Orders' API does not expose the SDK to consumers.

Do not conclude a boundary is good solely because the build succeeds. Check whether consumers must import types, catch exceptions, read fields, or rely on behaviors of indirect dependencies.

## 4. Do Not Use a Transitive Library as an Implicit Direct Dependency

In build systems, a library can appear on the classpath because another dependency declares it. That does not mean the current source code should use that library without declaring it directly.

Example:

~~~text
orders-module
    -> payments-module
        -> provider-sdk
~~~

If Orders imports `ProviderClient` simply because `provider-sdk` happens to leak onto the classpath from Payments, Orders relies on an undeclared detail outside its own dependency specification. When Payments changes scope, swaps SDKs, or no longer needs the SDK, Orders code can fail to compile.

There are two right choices depending on intent:

- If Orders truly needs a library as part of its own responsibility, declare the dependency directly and accept that Orders owns that relationship.
- If Orders only needs the capability provided by Payments, do not use SDK types; call Payments' public contract or a port owned by Orders.

Do not add a direct dependency merely to paper over a poorly designed boundary. First determine whether the consumer genuinely needs to know about that library.

### API Dependencies vs. Implementation Dependencies

Some build tools distinguish libraries exposed in a public API from libraries needed only internally in implementations. For example, with Gradle Java Library:

~~~kotlin
dependencies {
    // Library appears in the module's public API
    api("com.example:public-contract:2.0")

    // Used only in the module's implementation
    implementation("com.example:provider-sdk:5.1")
}
~~~

Declaring `implementation` keeps that dependency off consumers' compile classpaths as part of the published API. However, runtime dependencies can still enter the runtime graph for the application to run. Thus, `implementation` does not mean the library disappears completely at runtime; it limits exposing the dependency in consumers' compile APIs.

If a module's public signatures use types from `provider-sdk`, those types must remain visible to consumers to compile, and the dependency may have to be exposed via `api`. This is a sign to revisit the API design. Keeping an SDK in `implementation` only works when SDK types do not leak across the public surface.

Do not use `api` for every library just to avoid classpath errors. Expose a dependency publicly only when consumers genuinely need it to use the contract.

## 5. Hiding Data Types and Exceptions of Dependencies

A dependency can leak through many parts of an API, not just return types.

### Parameter and Return Types

Poor example:

~~~java
public interface PaymentService {
    ProviderPaymentResponse charge(ProviderPaymentRequest request);
}
~~~

Consumers must know the provider's request/response types. Replace them with application-owned data types:

~~~java
public interface PaymentPort {
    PaymentOutcome collect(
            OrderId orderId,
            Money amount,
            PaymentRequestId requestId
    );
}
~~~

The adapter translates between `PaymentPort` and the SDK. Consumers do not need to know the provider's request or response structures.

### Exceptions

If an API throws `ProviderTimeoutException` or `SqlException`, consumers must depend on the corresponding library to catch errors. Adapters should map known errors into contract errors such as `PaymentUnavailable` or `OrderStorageFailure`, preserving the root cause for internal logs.

Do not catch every exception and turn it into one generic error. Translation must preserve distinctions consumers need for decisions: input errors, business errors, transient errors, or unrecoverable errors.

### Annotations and Framework Types

A public interface carrying framework annotations or library-specific types can force consumers to pull in that dependency. If the framework only serves the implementation, keep annotations inside adapters or integration modules. If the public contract genuinely is a framework extension point, exposing the dependency may be intentional; document compatibility requirements clearly.

### Configuration and Field Names

Do not let multiple consumers read environment variables, property names, or proprietary provider status codes themselves. Keep configuration reading and mapping in the composition root or adapters. Consumers receive validated configuration and data converted into internal models.

## 6. Use Stable Contracts to Cut Propagation Paths

Dependency Inversion keeps business logic depending on abstractions reflecting its needs. Adapters on the infrastructure side implement those abstractions using specific libraries or services.

~~~mermaid
flowchart LR
    subgraph APP["Application"]
        S[CheckoutService] --> P[PaymentPort]
    end
    subgraph INFRA["Infrastructure"]
        A[ProviderPaymentAdapter] --> SDK[Provider SDK]
        A -. "implements" .-> P
    end
~~~

A stable contract should:

- Use module-owned data types or universal types with clear semantics.
- Expose only operations the consumer needs.
- Define statuses, errors, preconditions, and postconditions.
- Avoid exposing SDKs, ORMs, protocols, or internal storage structures.
- Have contract tests so different implementations obey the same behavior.

For example, Payments can replace Provider A with Provider B by swapping adapters. Orders still receives `PaymentOutcome`. However, if two providers have different payment semantics, the adapter must handle that difference or the contract must express statuses more explicitly. Never force two different behaviors into one artificial value just to keep the signature unchanged.

## 7. Limit a Module's Public Surface

Every publicly exported type or function can become a dependency point for consumers. When the public surface is too wide, external components may start using details intended only for internal use.

A module should distinguish:

- **Public API:** contracts necessary for consumers to collaborate.
- **Internal implementation:** classes, helpers, mappers, and data types serving only internal work.
- **Adapters:** parts connecting internal contracts to external SDKs, databases, frameworks, or services.
- **Composition root:** where implementations are instantiated and wired per environment.

Example structure:

~~~text
payments/
  api/
    PaymentPort.java
    PaymentOutcome.java
  application/
    PaymentApplicationService.java
  infrastructure/
    ProviderPaymentAdapter.java
    ProviderRequestMapper.java
    ProviderResponseMapper.java
~~~

Folder names only illustrate organization. What matters is that consumers can depend only on the required API portion. Module systems, package visibility, or architecture rules can help prevent importing internal implementations from outside.

If a consumer needs a new capability, consider extending the contract with clear semantics or creating a dedicated port. Avoid exposing an entire internal package just because one consumer needs access to a utility class.

## 8. Controlling Changes in Transitive Dependencies

Not every change in a dependency produces the same impact. Distinguish:

| Change in Dependency | When Can It Propagate to Consumers? | Control Measures |
| --- | --- | --- |
| Internal implementation change | When observable behavior or performance/reliability changes | Contract tests and integration tests |
| Public data type change | When consumers compile against or process that type | Keep APIs small, versioned, and migrated |
| Public exception change | When consumers catch or branch on error types | Use stable contract errors |
| Data schema change | When consumers read or write that schema | DTOs/mappers, schema versioning, and contract tests |
| Library version change | When API, runtime behavior, or dependency graph changes | Pin versions, lockfiles, compatibility tests |
| Config or default change | When consumers rely on old behavior | Explicit configuration and documented semantics |

Practical measures include:

1. **Keep direct dependencies intentional:** each module explicitly declares libraries used directly by its source code.
2. **Limit API exposure:** export only types needed for collaboration.
3. **Encapsulate adapters:** keep dependency data types and exceptions inside.
4. **Manage versions:** use version constraints, dependency locks, or BOMs appropriately to prevent unexpected upgrades.
5. **Test compatibility:** run contract tests and integration tests when changing libraries or adapters.
6. **Monitor the graph:** inspect the dependency graph and dependency diffs after each upgrade.

Exclusions in build tools can remove a transitive dependency, but must not be used to hide a dependency that runtime actually requires. Before excluding, identify which dependency pulls it in, which modules use it, and test the application with the new runtime graph.

## 9. Checking Propagation Paths with an Example

Suppose a system has three modules:

- Orders uses Payments to request payment collection.
- Payments uses a Provider SDK to communicate with the provider.
- Reporting reads payment statuses to build reports.

Initial design:

~~~mermaid
flowchart TB
    O[Orders] --> P[Payments]
    R[Reporting] --> P
    P --> SDK[Provider SDK]
    O -. "imports ProviderResponse" .-> SDK
    R -. "reads providerStatus" .-> SDK
~~~

Even though Orders and Reporting depend directly on Payments, both still use data types from the Provider SDK. When changing providers, the team must edit three modules and their tests.

After bounding the contract:

~~~mermaid
flowchart TB
    O[Orders] --> API[Payment Contract]
    R[Reporting] --> API
    A[Provider Adapter] -. "implements" .-> API
    A --> SDK[Provider SDK]
~~~

Payments or the integration adapter maps provider statuses to an internal `PaymentStatus`. Orders and Reporting depend only on the contract. If the vendor changes response fields or types while domain meaning stays the same, the mapping can change locally.

However, if the provider changes semantics from "settled" to "authorized," that is a meaningful business change. The adapter cannot merely rename fields to hide the difference. The internal contract may need a new `PAYMENT_AUTHORIZED` status, and consumers must update for that semantic change.

## 10. How to Find Transitive Dependencies in a Project

When auditing a module, follow these steps:

1. **Read dependency declarations:** identify direct dependencies and scopes of each library.
2. **Inspect the dependency graph:** find libraries pulled in transitively and the resolved versions.
3. **Search for API leakage:** review public signatures, DTOs, exceptions, annotations, and return types originating from transitive dependencies.
4. **Search for undeclared usage:** check whether source code imports libraries present solely because another module passed them along.
5. **Trace runtime behavior:** identify which services call indirect dependencies, which errors can propagate upward, and what data is forwarded.
6. **Compare against business contracts:** determine what information consumers actually need and whether they depend on vendor details.
7. **Propose boundaries:** move data types and conversions into adapters; expose only necessary contracts.

With Gradle, dependency insight or dependency reports help show why a version was chosen and which dependency path brought a library into the graph. With Maven, a dependency tree shows direct and transitive relationships. Exact commands depend on project configuration; the goal is finding paths and owners of dependencies, not just generating a long list of libraries.

## 11. Mistakes When Trying to Reduce Transitive Dependencies

**Removing all transitive dependencies:** many libraries are valid runtime dependencies of implementations. Excluding them without understanding their role can crash the application at runtime.

**Creating abstractions for every single library:** unnecessary interfaces increase complexity without creating change boundaries. Prioritize abstractions where there is real volatility, risk, or substitution need.

**Hiding errors by collapsing every error into one generic error:** consumers lose the ability to distinguish data-fix errors, business errors, and transient errors. Contracts should preserve important distinctions.

**Using a transitive dependency without declaring it directly:** source code becomes dependent on another module's build details. If used directly, declare it explicitly; if unneeded, stop using its types.

**Exposing an entire library API for consumer convenience:** makes the dependency part of the long-term contract. Expose only when that is the module's explicit intent.

**Creating a facade that merely renames methods:** if the facade hides no types, behaviors, or decisions, it does not break propagation paths.

**Assuming no import means no dependency:** runtime behavior, event schemas, and business assumptions can still create transitive coupling.

## 12. Propagation Control Checklist

When reviewing a module boundary, ask:

- Do data types, exceptions, or annotations from transitive dependencies appear in the public API?
- Does a consumer import a library only because it is pulled in through another module?
- If the deepest dependency changes, which modules must change and why?
- Do adapters convert data types and errors into internal language?
- Do contracts reflect consumer needs rather than vendor APIs?
- Are direct dependencies explicitly declared and version-managed?
- Is the runtime graph tested after upgrading or removing dependencies?
- Are unnecessary abstractions or exclusions being added just to make the graph look simpler?
- Are semantic changes distinguished from technical structural changes?

A good design allows an internal dependency to change without consumers needing to know, provided the contract and observable behavior remain intact. When the contract must change, the blast radius should be identified and managed intentionally.

## 13. Conclusion

A transitive dependency is an indirect relationship through one or more components. It becomes a source of tight coupling when consumers must know data types, exceptions, configurations, or semantics of dependencies sitting behind a direct contract. The build graph shows only dependency paths; assessing impact requires checking both API exposure and runtime behavior.

To control propagation, declare direct dependencies explicitly, limit public exposure, place adapters at integration boundaries, convert external data types to internal models, and test contracts. Keep just enough abstraction to protect decisions likely to change. That way, changes in a deep dependency can be absorbed where it is owned instead of forcing the entire system to change along with it.
