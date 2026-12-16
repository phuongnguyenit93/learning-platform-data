# Checking Reflection, Configuration, and Dynamic Loading Before Deleting Code

## Learning Objectives

After this lesson, you can:

- Distinguish **code without static references** from **code genuinely no longer used** in the system.
- Recognize paths not directly visible in the call tree: **reflection, string-based configuration, dependency injection, ServiceLoader/SPI, plugins, serialization, jobs, and dynamic loading mechanisms**.
- Plan verification using **source code, configuration, tests, deployment artifacts, change history, and runtime observation** before deleting.
- Know the limits of IDE "Find Usages," static analysis, coverage, and logs: **finding no evidence of usage does not prove there are no users**.
- Choose an appropriate removal strategy: delete code once evidence is sufficient, unregister a feature along a rollout path, keep a compatibility contract, or pause investigation when unclarified risks remain.

## 1. The Problem: "No Callers Found" Does Not Mean "Dead Code"

**Dead Code** usually refers to code that is no longer executed or no longer contributes to required behavior. **Redundant Code** is superfluous code where the same behavior or information is already provided elsewhere, and the added code brings no commensurate unique value. Both are code-smell categories worth checking because they increase reading, testing, modification, and maintenance costs.

However, in modern applications, a method or class can be **invoked without appearing as a direct call** such as:

```java
new CsvExporter();
```

Another example: the system stores a class name in a configuration file and loads it by name at startup:

```java
String className = settings.getProperty("exporter.class");
Class<?> type = Class.forName(className);
Object instance = type.getDeclaredConstructor().newInstance();
```

The IDE may not find any `new CsvExporter()` calls; static analyzers cannot always determine the true runtime value of `className`. Yet at runtime, `CsvExporter` may still be a required component for exporting reports.

**Core lesson:** before deleting code because it is "uncalled," check **how the code is wired and activated in the runtime environment**, rather than looking solely at imports or the call graph.

### Distinguishing Three Statements

| Statement | What Is Actually Known | Safe to Delete Immediately? |
| --- | --- | --- |
| "No direct calls in the open source code" | No calls found using standard syntax | **No**; dynamic loading paths and external consumers remain |
| "No calls in the inspected build" | Broader inspection scope, yet still limited | **Not yet**; configs, tests, and other environments may use it |
| "Verified no contracts, activation paths, or consumers remain within confirmed scope" | Technical and business evidence supports removal | **Can consider deleting**, after preparing tests and recovery |

Concluding a component is no longer needed must explicitly state the **verification scope**: which modules, versions, environments, and consumers were surveyed.

## 2. Why Can a Static Call Graph Miss Code That Still Runs?

A static call graph is typically built from explicit references in source code or bytecode:

```mermaid
flowchart TD
    A["Controller calls ExportService"] --> B["ExportService calls Exporter"]
    B --> C["Direct calls easy to detect"]
    A --> D["Reads config / registry / metadata"]
    D --> E["Reflection / ServiceLoader / DI / plugin loader"]
    E --> F["Class selected at runtime"]
    F --> G["Real behavior being executed"]
```

The left path is easily recognized by usage-finding tools. The right path may depend on:

- **Configuration values** varying by environment or tenant.
- **Class/bean/method name strings** looked up at runtime.
- **Annotations, service registries, metadata, or resource files** read by a framework.
- **Extensions (plugins)** placed into a directory or loaded at deployment time.
- **Messages, events, CLI commands, or jobs** acting as entry points instead of direct Java calls.
- **Out-of-repository consumers** using a library or public API.

Therefore, "IDE reports 0 usages" should be treated strictly as **the start of an investigation**, not a license to delete code.

## 3. Mechanism 1: Reflection Loading a Class by Name

Reflection allows a program to locate or invoke classes, constructors, methods, and fields using runtime information.

### 3.1. Example Configuring an Implementation by Fully Qualified Name

Suppose an application defines a data-export contract:

```java
package example.export;

public interface Exporter {
    String format(String raw);
}
```

A concrete implementation may reside in `CsvExporter.java`:

```java
package example.export;

public final class CsvExporter implements Exporter {
    public CsvExporter() {}

    @Override
    public String format(String raw) {
        return "csv:" + raw;
    }
}
```

Configuration file `application.properties` for this **illustrative example**:

```properties
exporter.class=example.export.CsvExporter
```

A factory can instantiate the implementation from the name in configuration:

```java
package example.export;

import java.util.Objects;
import java.util.Properties;

public final class ExporterFactory {
    public static Exporter fromConfig(Properties settings)
            throws ReflectiveOperationException {
        String className = Objects.requireNonNull(
            settings.getProperty("exporter.class"),
            "Missing exporter.class"
        );

        Class<? extends Exporter> type =
            Class.forName(className).asSubclass(Exporter.class);

        return type.getDeclaredConstructor().newInstance();
    }
}
```

`ExporterFactory` contains no `new CsvExporter()` statement and does not even mention that class name directly. Yet if `application.properties` contains its name, **deleting the class will break exporter loading when executed**.

With the configuration above, the factory expects:

1. The class can be found on the appropriate **classpath/module path**.
2. The class and package names remain exact.
3. The class implements `Exporter`.
4. A no-argument constructor is accessible in the runtime context.
5. The runtime environment permits reflective access under current module and security restrictions.

If any condition is missing, the system may throw `ClassNotFoundException`, `NoSuchMethodException`, `IllegalAccessException`, or related errors depending on the cause.

### 3.2. Seemingly Small Changes That Can Break the Contract

- **Deleting `CsvExporter`:** configuration still points to a name that no longer exists.
- **Renaming or moving packages:** class names in configuration do not auto-update unless covered by tool-aware refactoring.
- **Removing the no-arg constructor:** the factory can no longer instantiate it the old way.
- **Changing visibility:** reflection may no longer be permitted to create an instance.
- **Changing the interface or return type:** the `asSubclass(Exporter.class)` check will fail.
- **Omitting the class from the deployment artifact:** source exists, yet the runtime classpath lacks the implementation.

Hence you must inspect **names in configuration, packaging, instantiation mechanisms, and type contracts**, not just a single Java statement.

### 3.3. Reflection Happens Beyond Classes

Frameworks can use method names, fields, or annotations to access members:

```java
Method handler = target.getClass()
    .getMethod(configuredMethodName, Event.class);

handler.invoke(target, event);
```

A method selected via `configuredMethodName` may **not appear in any ordinary static call**. Similarly, serializers or dependency injection frameworks may discover fields, constructors, or annotations at runtime.

**Important caveat:** not all code using reflection is safe or desirable. Loading class names directly from untrusted input carries security risks; in practice, allowed implementations should be restricted and configurations controlled. This example only explains how hidden usage is detected.

## 4. Mechanism 2: Configuration Triggering Behavior Without Direct Code Calls

An application may be configured across many formats and channels:

- `.properties`, YAML, JSON, XML, TOML, or configuration databases.
- Environment variables, command-line arguments, deployment manifests.
- Feature flags, route mappings, job schedulers, listener or handler names.
- Configs per tenant, region, version, or service tier.
- Files outside the source repository, supplied at deployment time.

Hypothetical example:

```yaml
invoice:
  exporter:
    className: example.export.CsvExporter
  retry:
    enabled: true
```

When a code branch invokes `Class.forName(config.invoice.exporter.className)`, the class name is **configuration-dependent**.

### Search Both Configuration Keys and Values

To determine whether `CsvExporter` is still used, examine both sides:

1. **Where the key is read:** which code reads `invoice.exporter.className` or `exporter.class`?
2. **Where the value is supplied:** which files, environments, pipelines, or config services supply `example.export.CsvExporter`?

Searching only for the string `CsvExporter` in source is insufficient. Values can be constructed by string concatenation, read from environment variables, or pulled from an external config service.

### Distinguishing "Configured" from "Actively Used"

A class named in a configuration file is not guaranteed to run in every environment:

- The feature might be **disabled**.
- The configuration might belong to a legacy environment.
- The tenant or job using the class might run only periodically.
- The class-loading branch might only run when a user selects a specific report type.

Still, "does not run in development" **does not prove it can be deleted from production**. Identify who owns the configuration, what scope remains active, and any infrequent schedules.

## 5. Mechanism 3: Dependency Injection and Component Scanning

Many frameworks instantiate objects from **metadata, annotations, or configuration**, rather than callers invoking constructors directly.

Example using syntax common in the Spring ecosystem:

```java
import org.springframework.stereotype.Component;

@Component("legacyInvoiceExporter")
public final class LegacyInvoiceExporter {
    public String export(String invoiceId) {
        return "invoice:" + invoiceId;
    }
}
```

An application can look up the bean by name:

```java
Object exporter = applicationContext.getBean("legacyInvoiceExporter");
```

Or the framework may wire dependencies automatically by type, qualifier, configuration, or bean factory. Consequently, a class used through DI may have **zero `new LegacyInvoiceExporter()` calls in business code**.

However, **having an annotation alone does not prove a class is in use**:

- Is the class's package included in component scanning?
- Is the bean created conditionally by profile or property?
- Does another bean replace it via override, qualifier, or special configuration?
- Is the bean created at startup or only on demand?
- Does a framework or extension invoke methods by name/annotation at runtime?

A very short forwarding class may be a **Lazy Class** if it truly adds no distinct value; yet if it serves as a DI entry point carrying permission checks, transactions, interceptors, or lifecycle configuration, deleting it can break the system.

**Principle:** examine **framework contracts and real runtime configurations**, rather than deciding from class body size or static reference counts.

## 6. Mechanism 4: ServiceLoader, SPI, and Plugin Loading

In Java, `ServiceLoader` enables discovering implementations via a **Service Provider Interface (SPI)**. Implementations do not need to be mentioned in application code.

Example:

```java
package example.export;

public interface ExportPlugin {
    String format(String raw);
}
```

A provider:

```java
package example.export;

public final class CsvExportPlugin implements ExportPlugin {
    public CsvExportPlugin() {}

    @Override
    public String format(String raw) {
        return "csv:" + raw;
    }
}
```

The application iterates over providers:

```java
import java.util.ServiceLoader;

for (ExportPlugin plugin : ServiceLoader.load(ExportPlugin.class)) {
    String result = plugin.format("sample");
    // Use result according to the application contract.
}
```

In traditional classpath/JAR provider packaging, the resource file:

```text
META-INF/services/example.export.ExportPlugin
```

may contain a single line:

```text
example.export.CsvExportPlugin
```

This is an **important reference path**. If an IDE searches only Java code, `CsvExportPlugin` may appear to have no users while actually being discovered by `ServiceLoader` via the resource file.

In applications using the **Java Platform Module System (JPMS)**, providers can also be declared with `provides ... with ...` in the module descriptor. Other plugin platforms may use manifests, registries, entry-point metadata, or extension directories.

### Before Deleting a Plugin, Check at Least

- Which interface/contract defines the provider?
- Which resource or module descriptor registers the implementation?
- Does the distribution artifact still contain the registration file and corresponding class?
- Does the class have a constructor/provider method meeting the active loader's rules?
- Does any environment, job, or tenant actually select this provider?
- Do external extensions rely on the provider's name or compatibility?

**Do not conclude "no `new`, so delete."** Inspect **registration**, **loadability**, and **business need**.

## 7. Mechanism 5: Serialization, Routing, Jobs, and External Entry Points

Hidden usage paths are not limited to explicit reflection in code.

| Mechanism | Why It Is Easily Missed | Evidence to Inspect |
| --- | --- | --- |
| **JSON/XML serialization** | Framework reads fields, constructors, getters, or annotations by runtime rules | DTOs/schemas, JSON mappers, API contracts, serialize/deserialize tests |
| **Dependency injection** | Container creates classes via annotations or registries | Component scan, bean config, profiles, qualifiers, runtime wiring |
| **HTTP routes / RPC endpoints** | Framework calls handler upon receiving external requests | Route mappings, gateways, API schemas, endpoint tests, consumers |
| **Job schedulers** | Method invoked only on schedule or by job name in config | Scheduler config, job registry, frequency, logs across rare cycles |
| **Message/event listeners** | Broker or framework calls handler by topic, queue, or event type | Subscriptions, schemas, handler names, event delivery tests |
| **CLI / scripts / batch** | A command invoked outside application code | Entry points, shell scripts, deployment jobs, operations docs |
| **Plugins / SPI** | Classes discovered via resources/manifests or classloaders | Registration metadata, packaging, provider discovery tests |
| **Library consumers** | Current repository does not contain external callers | Semantic versioning, public APIs, downstream consumers, deprecation |

A DTO with few methods or a handler with no obvious call site **can be an important entry point**, not Dead Code.

### Do Not Confuse Labels with Evidence of Use

Conversely, an annotation like `@Deprecated` or `@Component` **does not prove on its own** that a class is still needed. It signals that a mechanism or design intent may exist, which then requires checking runtime configuration and real contracts.

## 8. Complete Diagnostic Example: Suspecting `CsvExporter` Is Dead Code

Suppose a team is preparing to delete `CsvExporter` because an IDE report shows **0 usages**.

### Step 1 — State a Falsifiable Hypothesis

> "`CsvExporter` is no longer used because no direct calls are visible. If true, no configuration, registry, SPI, plugin, or external consumer requires this class across supported versions. I will inspect dynamic loading paths and startup tests before deleting."

This phrasing is better than "class is unused, delete immediately" because it states **the conditions required to conclude**.

### Step 2 — List Potential Activation Paths

```mermaid
flowchart TD
    A["Suspect: CsvExporter has no static usages"] --> B["Search class name and config keys"]
    A --> C["Check reflection and factories"]
    A --> D["Check SPI / plugin metadata"]
    A --> E["Check DI / routes / jobs / serialization"]
    B --> F["Identify environments and consumers"]
    C --> F
    D --> F
    E --> F
    F --> G{"Contract or loading path still needed?"}
    G -->|"Yes"| H["Keep, or replace with compatibility plan"]
    G -->|"Insufficient evidence"| I["Add tests, verify with owners and runtime"]
    G -->|"No, verified"| J["Plan tested removal"]
```

### Step 3 — Search Across Appropriate Source Types

In **an example repository**, you can investigate using an IDE, text search, and config inspection. The commands below are **illustrative only**, not evidence executed on the repository under study:

```bash
# Search fully qualified or short class names across code and config.
rg -n 'CsvExporter|example\.export\.CsvExporter' .

# Search mechanisms that load by name or registry.
rg -n 'Class\.forName|loadClass|getDeclaredConstructor|ServiceLoader' .

# Search configuration keys and implementation selection logic.
rg -n 'exporter\.class|className|plugin|provider' .

# Search ServiceLoader files and registration metadata.
rg --files | rg 'META-INF/services|module-info\.java|MANIFEST\.MF'
```

To avoid noisy or missed results, narrow down to relevant modules, config files, and artifacts. String search will **not catch everything**—such as dynamically concatenated class names, configs outside source, or out-of-repository consumers.

You should also read history along **the confirmed file path**, for example:

```bash
git log --oneline -- path/to/CsvExporter.java
git log -S 'exporter.class' --oneline
```

History can reveal why a class was added or past migrations, yet **does not prove on its own** whether current production configs still hold or dropped it.

### Step 4 — Inspect Artifacts and Environments

Suppose code allows two configurations:

| Environment (Hypothetical) | `exporter.class` Key | What Can Happen |
| --- | --- | --- |
| Development | `example.export.JsonExporter` | `CsvExporter` is not loaded in test flows |
| Staging | `example.export.CsvExporter` | Requires the class to exist in the artifact |
| Production tenant A | `example.export.JsonExporter` | Might not use CSV in this tenant |
| Production tenant B | `example.export.CsvExporter` | CSV remains a required supported behavior |

This is an **illustrative hypothetical table**, not a real observation. Running tests solely in development may miss failures when staging or tenant B starts up.

The critical point is identifying the **scope of environments, tenants, feature flags, job schedules, and artifact versions** the team is committed to supporting.

### Step 5 — Conclude from Evidence, Not Wishes

- If configurations still point to `CsvExporter` and CSV export remains a requirement: **do not delete**.
- If CSV was replaced, yet historical configs or consumers remain: **plan migration and compatibility**, do not delete outright.
- If the old config has been removed across all authoritative scopes, tests prove the replacement path works, and no external contracts remain: **can remove** with proper verification.
- If it remains unknown whether a tenant group or external consumer uses it: **conclude insufficient evidence**, investigate further, or ask the owner for a decision.

Choosing not to delete right now can be the right call, avoiding turning production risk into a "code cleanup" opportunity.

## 9. Testing Dynamic Loading: What Needs Protection?

### 9.1. Unit Tests Confirming a Class Loads from Configuration

Continuing the `Exporter` and `ExporterFactory` example from Section 3, a JUnit 5 test can express the contract:

```java
package example.export;

import static org.junit.jupiter.api.Assertions.*;
import java.util.Properties;
import org.junit.jupiter.api.Test;

class ExporterFactoryTest {
    @Test
    void loadsConfiguredCsvExporter() throws Exception {
        Properties settings = new Properties();
        settings.setProperty(
            "exporter.class",
            "example.export.CsvExporter"
        );

        Exporter exporter = ExporterFactory.fromConfig(settings);

        assertEquals("csv:sample", exporter.format("sample"));
    }

    @Test
    void failsClearlyForUnknownClass() {
        Properties settings = new Properties();
        settings.setProperty(
            "exporter.class",
            "example.export.DoesNotExist"
        );

        assertThrows(
            ClassNotFoundException.class,
            () -> ExporterFactory.fromConfig(settings)
        );
    }
}
```

This test **can prove** the reflection loading path works with a specific class name **in the test environment**. It does not prove every deployment has valid config files or every plugin in production works.

### 9.2. Testing ServiceLoader/SPI

For the `CsvExportPlugin` provider in Section 6, an integration test on an **artifact containing registration resources** can verify:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ServiceLoader;
import org.junit.jupiter.api.Test;

class ExportPluginDiscoveryTest {
    @Test
    void discoversCsvProvider() {
        boolean found = ServiceLoader.load(ExportPlugin.class)
            .stream()
            .anyMatch(p -> p.type().equals(CsvExportPlugin.class));

        assertTrue(found, "CSV provider must be registered");
    }
}
```

Such a test must run with the **correct classpath/module path and resources**. Testing `new CsvExportPlugin()` directly only proves the class itself works, **not that the provider discovery mechanism** is registered properly.

### 9.3. Choosing Tests by Activation Path

| Code Usage Path | Test/Verification to Consider |
| --- | --- |
| Reflection by class name | Instantiate using **exact config keys and values**; failure on invalid names |
| DI/container | Boot application context with relevant profiles/feature flags; verify selected bean |
| ServiceLoader / SPI | Test provider discovery from actual packaged artifact, not just direct instantiation |
| Serialization | Data round-trips, schema compatibility, old and new values |
| HTTP/RPC handler | Send requests to endpoint/route; check authorization and contracts |
| Job/scheduled task | Test scheduler registration and job execution under appropriate conditions |
| Message listener | Test publishing events to the corresponding channel and handler outcomes |
| Separately loaded plugin | Test plugin installation, discovery, activation, updates, and removal |
| Library consumer | Contract/API compatibility and verify downstream callers where possible |

**Running only unit tests for business logic is insufficient** when the risk lies in component discovery and activation mechanisms.

### 9.4. Beware of Tests That Only Prove the Present State

A config test rewritten to match a new implementation can pass even though **the old configuration path was lost**. To safeguard code removal, confirm upfront:

- Which contracts must be kept and which are permitted to be retired?
- Which environments still hold legacy configuration values?
- Which consumers are entitled to compatibility?
- Is testing against packaged and deployed artifacts required?

If a contract is intentionally altered, new tests must express the **approved requirement**, rather than automatically labeling it "behavior-preserving refactoring."

## 10. Evidence with Limits: Usage, Coverage, and Telemetry

When investigating dead code, metrics are easily misunderstood.

### 10.1. "Find Usages = 0"

This indicates **the tool found no references via the mechanisms it supports**. Tools can miss:

- Configuration strings or resource metadata.
- Reflection invoked with dynamically constructed names.
- DI, plugins, classloaders, generated code.
- Consumers in other repositories/artifacts.
- Runtime hooks registered solely by name or annotation.

**Valid conclusion:** further inspection needed. **Invalid conclusion:** the class definitely never runs.

### 10.2. Coverage = 0%

Coverage measures **execution during the measured test runs**. If no test enables CSV export, the provider may show 0 coverage even though production uses it monthly.

Low coverage is a **starting point to inspect tests and execution paths**, not sufficient evidence to delete code.

### 10.3. No Recent Logs or Metrics

Absence of logs can occur because:

- The feature is rarely used or runs seasonally.
- Observed environments exclude the relevant tenant.
- Log sampling, retention, or filters dropped the data.
- The execution path is uninstrumented.
- Failures occur before the logging point.

Telemetry/runtime observation is valuable when **measurement scope and observation duration fit** the feature lifecycle, yet it does not replace contract confirmation with owners.

### 10.4. Few Commits or Long-Unchanged Classes

A rarely modified component may actually be a **stable boundary** with a partner or historical data. "Not modified for a long time" should not be treated as proof of uselessness.

Conversely, a frequently edited class may be kept alive due to technical debt; examine **reasons for changes and real risks**, not just edit frequency.

## 11. Evidence Matrix Before Deciding to Delete

Survey findings can be recorded per candidate:

| Verification Group | Question to Answer | Example Evidence to Record |
| --- | --- | --- |
| **Static usages** | Are there any direct callers/imports/references left? | IDE/search results with scope and version |
| **Reflection** | Are class/method/constructor names loaded dynamically? | Factories, load tests, class-name configs |
| **Registry / SPI** | Is the class still registered via resources or manifests? | `META-INF/services` entries, module descriptors, plugin manifests |
| **DI / framework** | Is a bean/endpoint/listener/job activated at runtime? | Wiring configs, context tests, route/event registrations |
| **Config / flags** | Which environment or tenant selects this implementation? | Config inventory with owners, scope, effective dates |
| **Public compatibility** | Are there downstream consumers or committed APIs? | Contracts, versioning policies, owner confirmation |
| **Runtime / observability** | Is there execution evidence or related error logs? | Traces/metrics with explicit scope and limits |
| **Behavior tests** | Does removal change any contract that must be kept? | Unit/integration/packaged-artifact tests |
| **Rollback** | Is there a recovery path if the hypothesis is wrong? | Release/artifact and configuration rollback plans |

### Concluding by Confidence Level

- **Sufficient evidence to keep:** a valid usage path or active contract exists.
- **Sufficient evidence to propose removal:** relevant activation paths have been surveyed, owners confirm no ongoing need, replacements and tests are in place.
- **Insufficient evidence:** gaps remain around configuration, consumers, environments, or runtime. **Do not self-label as confirmed dead code**.

In reports, record **what has not been checked yet** rather than turning missing information into "there are no users."

## 12. Choosing a Safe Removal Strategy

Not every Dead Code candidate should be deleted all at once. Suitable paths include:

### 12.1. Direct Deletion When Scope Is Small and Evidence Is Sufficient

For example, a private method called only by an already-deleted branch, with no reflection or dynamic registration, no external contract, and sufficient tests for related parts. Deleting the method can then be simple and low-risk.

Even so, inspect callers and tests to ensure no unexpected path variants remain.

### 12.2. Unregister First, Remove Implementation Later

For plugins or handlers activated through a registry, a staged path may be needed:

1. Confirm feature removal is approved and consumers are notified.
2. Stop **registering/activating** the provider within the selected scope.
3. Observe errors and usage behavior over a period suited to the operational cycle.
4. Once no remaining dependencies are verified, delete the old implementation and config.
5. Update documentation/distribution contracts per versioning policy.

This is a **transition strategy**, not a mandate to split into two releases in every case. Unregistering can also break the system if consumers still expect the provider; tests and a rollback plan are needed.

### 12.3. Deprecation or Compatibility Shim

For library APIs with external consumers, a temporary forwarding class/method may need to stay, marked as discouraged from use with a removal plan aligned to compatibility policy.

Such a wrapper **should not be hastily labeled a Lazy Class**, because its compatibility role is a real responsibility.

### 12.4. Keep Code While Gathering More Evidence

If customer-installed plugins or a tenant still using an old config cannot be ruled out, a sensible decision can be:

- Keep the class.
- Add loading-path verification checks.
- Identify owners and support scope.
- Set concrete criteria for the next review.

**Do not delete just to hit a "less code" metric.** Maintaining a small class sometimes costs less than mistakenly deleting a rarely used yet critical entry point.

## 13. Relationship to Other Code Smells

When evaluating dead or redundant code, avoid "improvements" that introduce new design problems.

| Code Smell | Relationship to Code-Deletion Decisions |
| --- | --- |
| **Long Method** | An unused branch can lengthen a function; yet do not delete branches selected dynamically via mode or config without verification |
| **Large Class** | Many old handlers bloat a class; determine whether each handler is still used by routes/registries |
| **Duplicate Code** | Two similar-looking implementations may serve two distinct contracts; delete duplicates only when known to share rules and usage scope |
| **Feature Envy** | Moving or deleting behavior must respect data/rule ownership without leaking dependencies into other layers |
| **Shotgun Surgery** | A class-name config may link multiple environments; renaming/deleting a class while missing configs causes widespread failures |
| **Lazy Class / Lazy Element** | A thin wrapper might be redundant, yet could also be a reflection, DI, or compatibility entry point |
| **Comments masking problems** | A "no longer used" comment must be verified against actual configs and runtime, never trusted as standalone proof |

**Reducing code is a means, not the goal.** A sound refactoring must make **responsibilities clearer and changes safer**.

## 14. Practical Verification Workflow Before Deletion

When encountering a class with no direct calls, use the following sequence.

### Step 1 — Record Identity and Scope

Record the full class name, package, module, artifact, related feature, and inspected version. Check whether the class is public or a framework-managed entry point.

### Step 2 — Search Static References and Hidden Reference Sources

Do not rely solely on "Find Usages"; search **full name, simple name, configuration keys, resources, manifests, module descriptors, DI definitions, routes, listeners, jobs**, and dynamic name assembly.

### Step 3 — Identify Who Can Trigger It

List environments, tenants, feature flags, schedules, consumers, or plugin loaders. Ask owners about supported scope; **do not extrapolate from dev configs**.

### Step 4 — Write Loading-Path Tests/Checks

Test using the exact activation mechanism: reflection, DI context, SPI, endpoint, job, or event. Verify both missing-class and invalid-configuration error cases appropriately.

### Step 5 — Cross-Check History and Business Requirements

Why did the class exist? Has a past change truly replaced it? Are there bugs, contracts, or historical data that still require it?

### Step 6 — Choose the Smallest Justified Action

Keep, add tests/telemetry, unregister under control, use a compatibility layer, or delete once evidence is sufficient. Separate **contract changes** from **behavior-preserving refactorings**.

### Step 7 — Verify Packaged Artifacts and Recoverability

Run appropriate test suites, verify classes/resources/configs in the artifact, and test activation flows in a representative environment. Prepare rollback options for components carrying deployment risk.

### Step 8 — Record the Decision and Stopping Point

Document the inspected scope, remaining limitations, owner approvals, tests actually executed, and conclusion. No need to prolong investigation once evidence is sufficient and risks are controlled.

## 15. Diagnostic Dossier Template

A brief dossier helps reviewers understand **why to delete or keep** without guessing.

```text
Candidate:
  example.export.CsvExporter

Suspicion:
  IDE reports no static usages; possibly Dead Code.

Potential loading mechanisms:
  Class.forName via exporter.class.
  ServiceLoader/SPI if provider registration exists.
  DI/plugins or external library consumers if applicable.

Code evidence:
  Which configurations mention the class name?
  Are any factories, registries, resources, or annotations involved?

Scope:
  Modules/artifacts/versions, environments, and tenants surveyed.

Test evidence:
  Config loading test: <fill actual result>
  SPI/DI/endpoint test if applicable: <fill actual result>

History evidence:
  Commits/PRs replacing the exporter or confirming feature retention.

Runtime evidence:
  Logs/traces/metrics with time window and observation limits.

External contracts:
  Which consumers are supported? Which owner confirmed end of use?

Limitations/unknowns:
  E.g., uninspected tenants or configs supplied outside the repo.

Conclusion:
  KEEP / PENDING VERIFICATION / PROPOSE DELETION

Execution plan:
  Direct deletion, migration, deprecation, or staged unregistration.

Verification and rollback:
  Appropriate artifact/deployment tests; recovery method if hypothesis fails.
```

This is an **information template**, not a report of executed tests. When writing a real pull request, do not fill in "PASS" or "no consumers" without corresponding evidence.

## 16. Mistakes to Avoid

1. **"Zero Find Usages means definitely dead code."** Tools can miss reflection, configs, plugins, DI, serialization, and external consumers.
2. **"Class isn't called in tests, so production doesn't use it."** Tests may omit feature flags, tenants, or scheduled jobs.
3. **"0% coverage means safe to delete."** Coverage only reflects executed tests and measured scope.
4. **"A single-method class is a useless Lazy Class."** It could be a port, adapter, framework entry point, or compatibility shim.
5. **"Class name in an old config proves the code must stay forever."** Configs can expire; determine scope and ownership.
6. **"Just rename the class via IDE and everywhere will update."** FQCN strings in non-source files or outside the repository may not be updated.
7. **"Directly testing the constructor suffices to verify a plugin."** You must test the provider registration and discovery mechanism itself.
8. **"Logs over one month are enough to conclude nobody uses a feature."** There may be quarterly/annual jobs or rarely active tenants.
9. **"Removing registration doesn't change behavior because the class remains."** Stopping registration can make plugins or routes vanish from runtime.
10. **"Deleting dead code and changing policy in one pass is fine."** Separate structural, contract, and business changes for easier verification.
11. **"Only one implementation exists, so drop the interface and SPI."** Architectural boundaries or plugin contracts may matter more than implementation count.
12. **"Don't know which consumers use it, just delete and fix later."** In systems with data, transactions, or customer plugins, risk can be high; decide based on support scope and recoverability.

## 17. Applied Exercises

### Scenario A — Exporter with No Direct Calls

A `LegacyCsvExporter` class shows no call sites in the IDE. However, the repository has an `ExporterFactory` using `Class.forName(configuredName)`. Development configuration uses the JSON exporter; one production tenant's configuration has not been surveyed yet.

**Questions:**

1. Is there enough evidence to delete `LegacyCsvExporter`?
2. Which kinds of sources will you search for the class name?
3. Which test verifies **the exact configuration-based loading mechanism**?
4. If the owner confirms the production tenant no longer uses CSV, what else should be checked regarding export contracts or historical data?

**Hint:** distinguish static usage search results from certainty about runtime configurations and supported consumers.

### Scenario B — ServiceLoader Provider

A `PdfReportPlugin` implementation appears only in `META-INF/services/example.report.ReportPlugin`, with no Java calls to its constructor. At release, the team packages the provider into a plugin JAR.

**Questions:**

1. Why might the IDE report the class has no usages?
2. How would deleting the registration resource or class affect plugin discovery?
3. What test should run against the packaged JAR instead of only unit-testing the class directly?
4. If the plugin has been replaced, what must be proved before removing the old version?

### Scenario C — Profile-Scoped Bean

A `LegacyInvoiceHandler` class carries a DI framework annotation but has no direct callers. A `legacy-billing` profile can activate it in a dedicated deployment.

**Questions:**

1. Is the annotation enough to conclude the class is in use?
2. Which profiles, bean registrations, and environment configurations need confirmation?
3. If an application-context test without that profile passes, is that enough evidence to delete?
4. How do you distinguish a valuable compatibility layer from a truly redundant forwarding class?

### Scenario D — DTO Thought to Be Unused

An `ArchivePaymentRecord` DTO is not directly referenced in business code. However, long-lived stored data files use the DTO's type name and fields during deserialization.

**Questions:**

1. Which serialization contracts need review?
2. If the DTO is deleted, where might historical data reading fail?
3. Should you test with **representative legacy data** or only new data?
4. If migrating, how would you separate data conversion phases from class removal?

### Synthesis Exercise: Making an Evidence-Based Decision

Suppose there are four candidates: an uncalled private helper, a plugin via ServiceLoader, a bean enabled only by a special profile, and a compatibility facade for a published library. Build a table:

| Candidate | Potential Activation Path | Evidence to Inspect | Provisional Conclusion |
| --- | --- | --- | --- |
| Private helper | Possibly static calls only | Callers, name-based reflection, related tests | Insufficient/propose deletion after verification |
| ServiceLoader provider | SPI resource/module descriptor | Artifacts and discovery tests | Keep or migrate |
| Profile-scoped bean | DI config/annotation/profile | Profiles, context tests, deployment owners | Insufficient |
| Public compatibility facade | Downstream API consumers | Versioning policy, customers using API | Keep or planned deprecation |

Write a dossier following Section 15, explicitly stating **supporting evidence, counter-evidence, and unknown limitations**. Propose the smallest safe action; you do not need to pick "delete" for every item.

## Key Takeaways

**Absence of direct calls is not enough to prove a class is Dead Code.** Before deleting, inspect **reflection, configuration, DI, ServiceLoader/SPI, plugins, serialization, routes, jobs, and external consumers**; cross-check tests, change history, and supported runtime scope. Metrics and IDEs help find candidates, but decisions must rest on **contracts and real activation paths**. The goal of refactoring is reducing redundant code safely without losing critical behavior or architectural boundaries.
