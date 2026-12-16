# Controlling Transitive Dependencies and Version Conflicts

An application rarely depends only on the libraries it declares directly. Each library may pull in many other libraries to handle serialization, logging, HTTP, parsing, or foundational utilities. Libraries pulled in this way are **transitive dependencies**.

When multiple branches in the dependency graph request different versions of the same library, the build tool must resolve the conflict. If the selected version is incompatible with one branch, the application may build successfully yet fail at runtime, or a small change in a direct library may alter the entire dependency tree.

In loose-coupling design, it is necessary to control both the contracts of direct libraries and the infrastructure details behind them. The goal is not to eliminate all transitive dependencies, but to know where they come from, which version is actually selected, what the blast radius is, and how to make changes without propagating constraints into business logic.

## 1. Understanding the Dependency Graph

### 1.1. Direct and Transitive Dependencies

A direct dependency is a library that a module's source code declares and uses directly. A transitive dependency is a library declared by another dependency and brought into the graph by the dependency management tool.

For example:

~~~text
Application
├── payment-client 4.x
│   ├── http-core 2.x
│   └── json-codec 3.x
└── reporting-sdk 7.x
    ├── http-core 1.x
    └── csv-parser 5.x
~~~

The application declares payment-client and reporting-sdk. It does not directly declare http-core in this example, yet both branches require that library with different version ranges.

The graph can be represented as:

~~~mermaid
flowchart TD
    APP[Application] --> PAY[payment-client 4.x]
    APP --> REPORT[reporting-sdk 7.x]
    PAY --> HTTP2[http-core 2.x]
    REPORT --> HTTP1[http-core 1.x]
    PAY --> JSON[json-codec 3.x]
    REPORT --> CSV[csv-parser 5.x]
~~~

The dependency graph is an input to the resolver for version selection, not a guarantee that every requested version will coexist at runtime.

### 1.2. Why Do Transitive Dependencies Still Affect the Application?

A transitive library can:

- Be loaded onto the classpath or into the runtime bundle.
- Provide data types exposed by a direct library's API.
- Register plugins, serializers, logging providers, or service providers.
- Open network connections, read configuration, or initialize resources.
- Carry security vulnerabilities or licenses requiring compliance.
- Change behavior when the resolver selects a different version.

Therefore, even if application source code does not import that library directly, changes in it can still impact builds, startup, runtime, performance, or security.

### 1.3. Reading the Graph by Origin Path

When noticing a dependency of interest, trace the path from your module to that dependency. Knowing only its name and final version is not enough.

For example, if http-core appears twice, you need to know:

- Which branch requests version 1.x?
- Which branch requests version 2.x?
- Which rule determined the selected version?
- Was any copy omitted or replaced?
- Is that dependency used at compile, test, or runtime?
- Are multiple copies actually packaged, or did the resolver choose just one?

The origin path helps decide whether to upgrade the parent library, adjust constraints, remove an unnecessary branch, or isolate the implementation.

## 2. What Is a Version Conflict?

### 2.1. Multiple Dependencies Requesting Different Versions

Suppose the application uses two libraries:

- payment-client requires http-core in the 2.x range.
- reporting-sdk requires http-core in the 1.x range.

Depending on the ecosystem and resolver configuration, the system may pick one shared version, install multiple versions side by side, or reject dependency resolution if constraints cannot be satisfied.

There is no single universal resolution rule across all package managers. Read the output of the tool you are using instead of guessing the final version from manifest files.

### 2.2. Conflicts Are More Than Two Different Version Numbers

Common problem patterns:

| Problem type | Manifestation | Risk |
|---|---|---|
| Disjoint constraints | One library requires 1.x, another only accepts 3.x | Resolver cannot find a valid version set |
| Version mediation | Multiple branches request different versions | Selected version may be incompatible with one branch |
| Duplicate packages | Multiple copies of the same package are installed | Size increases; types or classes may be incompatible |
| Binary incompatibility | API or ABI has changed | Linkage or runtime errors |
| Behavioral incompatibility | Same API, but behavior or defaults changed | Subtle logic bugs |
| Classpath conflict | Multiple JARs contain the same class or service provider | Wrong class loaded or unpredictable behavior |
| Native dependency conflict | Two libraries require different native runtime versions | Library load failure or crash |
| Security conflict | Transitive dependency has a known vulnerability | Increased exploit risk and upgrade obligation |

A resolver may find a valid dependency set according to metadata, yet that does not prove behavioral compatibility for the application. A successful build is only part of verification.

### 2.3. Distinguishing Resolution Failures from Compatibility Failures

- **Resolution failure:** the package manager cannot find a version set satisfying constraints.
- **Compile failure:** APIs or data types no longer match source code.
- **Linkage/runtime failure:** the program references symbols, methods, or classes absent in the loaded version.
- **Behavioral failure:** the program runs, but outputs change unexpectedly.
- **Operational failure:** the new library alters timeouts, retries, pools, logging, or resources, causing the system to behave differently.

Investigation and testing must cover all of these layers.

## 3. Understanding Version Rules and SemVer

### 3.1. Semantic Versioning

For libraries following Semantic Versioning, versions typically have the form:

~~~text
MAJOR.MINOR.PATCH
~~~

- **MAJOR:** incompatible changes per the publisher's API commitment.
- **MINOR:** backward-compatible functionality additions.
- **PATCH:** backward-compatible bug fixes.

For example, upgrading from 2.4.1 to 2.4.3 is generally expected to be a compatible patch; upgrading to 2.5.0 usually adds features; upgrading to 3.0.0 may introduce incompatible changes.

This is a publisher commitment, not automatic proof that every consumer is compatible. A library may not follow SemVer, may change behavior unexpectedly, or may publish inaccurate metadata.

### 3.2. A Version Range Is Not the Installed Version

A manifest can declare a version range instead of a fixed version. Illustrative example with npm:

~~~json
{
  "dependencies": {
    "http-client": "^4.2.0",
    "schema-tools": "~2.5.1"
  }
}
~~~

Under npm range rules:

- A caret generally allows SemVer-compatible updates within the same major version, with special rules for 0.x versions.
- A tilde generally restricts updates to patches within the declared minor version.
- A range does not indicate the exact final installed version.

A lockfile records the concrete dependency resolution result for an installation. Therefore, examine both the manifest and the lockfile when investigating.

### 3.3. Prerelease and Major 0 Versions Require Caution

Prerelease versions such as alpha, beta, or rc can change before stable release. Many resolvers do not automatically select prereleases unless the range explicitly allows them.

For 0.x versions, compatibility scope is typically treated more conservatively because APIs may still be unstable. Do not assume patch/minor bumps of a 0.x package are always as safe as libraries with stable SemVer commitments.

### 3.4. Constraints Are Part of the Contract

Declaring a version range expresses the degree of change a module is willing to accept. If a library has only been tested against a specific major version, the constraint should reflect that.

Avoid declaring overly broad ranges just so the resolver always finds a version. Also avoid pinning every dependency to a fixed patch without a process for security and compatibility updates.

Choose constraints based on:

- Publisher compatibility commitments.
- APIs actually used.
- Risk level when changes occur.
- Automated testing capability.
- Project update and release policies.

## 4. Directly Declare What Source Code Uses

### 4.1. Do Not Rely Accidentally on Transitive Dependencies

Suppose application code directly imports json-codec, but package.json only declares payment-client. Currently payment-client also depends on json-codec, so the project builds.

~~~ts
import { parseJson } from "json-codec";

export function parsePaymentResponse(payload: string) {
  return parseJson(payload);
}
~~~

The application is using a package it has not declared directly. If payment-client drops json-codec or changes its version, the application may no longer resolve this package.

If source code genuinely uses that library, declare it as a direct dependency and manage its version under project policy.

### 4.2. The Dependency Graph Does Not Replace Ownership

Each module should declare the libraries its source code or public API actually needs. Do not rely on another package pulling that library in.

This rule ensures:

- Manifests accurately reflect the module's dependencies.
- Upgrading or replacing a direct library does not accidentally break clients.
- Audit tools identify dependency owners accurately.
- The project can remove a parent library without losing directly used dependencies.
- Reviewing dependency changes is easier to understand.

### 4.3. Distinguishing Dependencies from Peer Dependencies

Some ecosystems support peer dependencies so a package can require the host to provide a compatible library, commonly seen in plugins or framework-integration packages.

For example, a React plugin may require the host application to supply React within a supported version range. In that case, the plugin should not bundle its own React copy if doing so breaks shared-runtime assumptions.

Use peer dependencies only when the package contract genuinely requires the host to supply the dependency. Do not turn a normal dependency into a peer dependency just to silence conflict warnings.

### 4.4. Classifying Scopes

A dependency may only be needed for compile, test, build, or runtime. Setting the accurate scope reduces the packaged library set and avoids shipping development tools to production.

However, do not mark a runtime dependency as test-only just to slim down the package. Determine whether the dependency is actually needed when the application runs.

## 5. Locking and Reproducing Dependency Resolution Results

### 5.1. Lockfiles Record the Concrete Dependency Graph

Common ecosystems use lockfiles or equivalent mechanisms:

| Ecosystem | Manifest | Common lock or locking mechanism |
|---|---|---|
| Node.js / npm | package.json | package-lock.json |
| pnpm | package.json | pnpm-lock.yaml |
| Yarn | package.json | yarn.lock |
| Python with Poetry | pyproject.toml | poetry.lock |
| Python with uv | pyproject.toml | uv.lock |
| .NET | project/package references | packages.lock.json when lock restore is enabled |
| Maven | pom.xml and dependencyManagement | typically uses BOMs, dependencyManagement, and reproducible build workflows |
| Gradle | build.gradle(.kts) | dependency locking and version catalogs/platforms |

Lockfiles usually record resolved versions, download sources, and integrity information depending on the tool. They help environments install the same dependency graph to the extent guaranteed by the tool and configuration.

### 5.2. Applications and Libraries Have Different Locking Needs

Deployed applications typically require reviewed and committed lockfiles so builds/releases are reproducible.

Libraries distributed to others typically publish dependency constraints in manifests so consumers resolve dependencies in their own environments. A library repository's lockfile may serve tests and development, but does not always dictate the consumer application's graph.

Follow ecosystem and repository conventions. Do not delete an application's lockfile merely because the manifest already has version ranges.

### 5.3. Controlled Lockfile Updates

When upgrading a dependency, the lockfile may change many transitive packages. Inspect the diff to see:

- Which packages were upgraded, downgraded, added, or removed.
- Whether any package changed major version.
- Whether integrity hashes or download sources changed unexpectedly.
- Whether new dependencies pull in native binaries or install scripts.
- Whether there are license changes or security advisories to review.

A large lockfile diff is not necessarily wrong, but its cause must be explainable. Avoid regenerating the entire lockfile with a different tool or package manager version without reviewing the impact.

## 6. Using Centralized Version Management Mechanisms

### 6.1. BOMs and Dependency Management

In the Java/Maven ecosystem, a Bill of Materials (BOM) can manage a set of versions tested together. Modules import the BOM to use a unified version set instead of declaring scattered versions in multiple places.

Illustrative example:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.example</groupId>
      <artifactId>platform-bom</artifactId>
      <version>5.2.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

A BOM helps align versions of a library family. It does not by itself prove the BOM suits the application; choose a BOM compatible with the runtime, framework, and upgrade policy.

Maven dependencyManagement manages versions and metadata for dependencies when declared, while the actual dependency must still appear in the dependencies section of the using module.

### 6.2. Version Catalogs and Platforms in Gradle

Gradle can use a version catalog to centralize names and versions:

~~~toml
[versions]
httpCore = "4.2.1"
jsonCodec = "3.6.0"

[libraries]
http-core = { module = "org.example:http-core", version.ref = "httpCore" }
json-codec = { module = "org.example:json-codec", version.ref = "jsonCodec" }
~~~

Modules use aliases instead of repeating version strings. Gradle platforms or dependency constraints can manage version convergence across multiple modules.

Version catalogs centralize declarations; they do not replace inspecting the dependency graph and do not automatically resolve all conflicts.

### 6.3. Central Package Management in .NET

For multi-project .NET solutions, Central Package Management can place package versions in a shared file such as Directory.Packages.props. Projects declare packages while using centrally managed versions.

This helps prevent each project from picking a different version. You still must check the actual graph, target frameworks, transitive packages, and runtime behavior.

### 6.4. One Version Source Does Not Mean Forcing Everything to the Same Version

Do not apply a single global version across unrelated packages just for superficial uniformity. Packages have different release cycles and compatibility guarantees.

Centralized management aids review and coordination; concrete constraints must still reflect real compatibility relationships.

## 7. Conflict Resolution Strategies

### 7.1. Prefer Upgrading the Direct Dependency Causing the Old Branch

If a direct library pulls in an outdated transitive version, check whether a compatible upgrade of the direct library has already updated that branch.

This is often the best option because the direct library's publisher may have tested against the newer version. Still, read the changelog and run the application's tests.

### 7.2. Use Constraints or Overrides When Evidence of Compatibility Exists

If a transitive dependency must be upgraded due to a known vulnerability or bug, the package manager may support overrides, resolution strategies, or dependency constraints.

Override only when:

- The package and path causing the old version have been identified.
- The replacement version is compatible with all affected consumers.
- Tests exist for the APIs and behaviors used by the branches.
- Peer dependency or runtime requirements are not violated.
- A rationale and removal plan are recorded if the override is a temporary measure.

Do not blindly force the latest version. A branch might rely on an API removed in the newer release.

### 7.3. Exclude a Transitive Dependency Only When Certain It Is Unneeded

You can exclude a transitive dependency from a branch if it is unused or intentionally replaced. However, check all other paths.

Illustrative Maven exclusion example:

~~~xml
<dependency>
  <groupId>org.example</groupId>
  <artifactId>legacy-client</artifactId>
  <version>2.8.0</version>
  <exclusions>
    <exclusion>
      <groupId>org.example</groupId>
      <artifactId>old-json-codec</artifactId>
    </exclusion>
  </exclusions>
</dependency>
~~~

An exclusion removes the dependency only from the specified branch. If another library still needs old-json-codec, the package may still appear via that other branch. If legacy-client actually needs the excluded package, runtime may fail even if the build succeeds.

### 7.4. Keep Multiple Versions When the Ecosystem Supports It and It Is Needed

Some package managers can install multiple versions of the same package in separate locations. Some runtimes offer classloader isolation or assembly isolation.

This can be valid when two libraries genuinely require incompatible majors and can be isolated. However, consider:

- Artifact size and memory.
- Class identity or type identity.
- Serialization across boundaries between the two versions.
- Native libraries and global singletons.
- Plugin discovery and classpath shadowing.
- Security vulnerabilities remaining in an older copy.

Do not force two versions into one if doing so breaks compatibility; nor leave multiple copies around without knowing which copy the runtime loads.

### 7.5. Replace the Parent Library or Isolate with an Adapter

If a direct library continually pulls in an unsuitable dependency tree, consider replacing the library or writing a small adapter based on a stable protocol.

For example, if the application only needs to send simple HTTP requests, domain/application code does not need to depend on a provider's entire SDK. A small port and adapter can limit the scope of external libraries.

This is an architectural decision, not merely a version-forcing operation. Weigh the maintenance cost of an adapter against the benefits of reduced coupling and dependency risk.

## 8. Tools for Inspecting Dependency Graphs

### 8.1. Node.js

Common commands:

~~~bash
npm ls http-client
npm explain http-client
npm dedupe
pnpm why http-client
pnpm list --depth Infinity
yarn why http-client
~~~

- npm ls displays the installed package tree.
- npm explain explains why a package is present.
- pnpm why and yarn why help trace dependency paths.
- npm dedupe can reorganize the install tree to share compatible packages; review the lockfile diff afterward.

Do not run dedupe or update lockfiles in a change without checking the impact on the graph.

### 8.2. Maven

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.example:http-core
mvn help:effective-pom
~~~

dependency:tree shows dependency paths and resolved versions. effective-pom helps inspect configuration after parent inheritance and BOM imports.

The Enforcer plugin can be used with appropriate rules to check dependency convergence, banned dependencies, or disallowed versions.

### 8.3. Gradle

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency http-core --configuration runtimeClasspath
~~~

dependencies displays the graph by configuration. dependencyInsight explains why a version was chosen and lists related requests/constraints.

Gradle can display the selected version along with the conflict resolution or constraint rationale. Inspect both compile and runtime configurations if their graphs differ.

### 8.4. Python

~~~bash
python -m pip show requests
python -m pip check
python -m pip freeze
~~~

pip check detects installed dependencies with incompatible requirement metadata. pip freeze reports the current environment, but does not replace a lockfile with managed origins and hashes for applications.

Use a lock tool suited to the project to reproduce environments. Do not treat the list of packages installed on a developer machine as the sole source of truth.

### 8.5. Inspecting the Runtime Artifact

The package manager's dependency graph can differ from the final contents inside a container, JAR, bundle, or deployment image due to shading, bundling, plugins, or packaging steps.

When an error occurs only in production:

- Inspect the actual released artifact.
- Inspect the runtime classpath or module path.
- Check for excluded or relocated dependencies.
- Check versions inside the container/base image.
- Check native libraries and runtime extensions.

## 9. Protecting Architectural Boundaries from External Libraries

### 9.1. Do Not Let Third-Party Library Types Spread Across the Application

If domain models or public ports use external SDK types directly, swapping SDKs can force many modules to change.

For example, instead of returning a library-specific HTTP response object:

~~~ts
interface CustomerDirectory {
  findCustomer(id: string): Promise<Customer | null>;
}
~~~

The adapter translates the SDK response into internal types:

~~~ts
class VendorCustomerDirectory implements CustomerDirectory {
  constructor(private readonly sdk: VendorSdk) {}

  async findCustomer(id: string): Promise<Customer | null> {
    const response = await this.sdk.customers.get(id);

    if (!response) {
      return null;
    }

    return {
      id: response.customer_id,
      displayName: response.display_name,
    };
  }
}
~~~

When switching SDKs or library versions, changes remain mostly inside the adapter and contract tests. Domain/application continues using Customer.

### 9.2. Restrict the Module's Public API

A module should expose the types and operations consumers genuinely need. Do not re-export entire infrastructure libraries from a public package without intent.

When a transitive dependency's type leaks into a public API, consumers may have to install that exact dependency or be affected when the module changes versions. This is a form of coupling that is hard to spot solely from source imports.

### 9.3. Choose Appropriately Sized Adapters

There is no need to wrap every third-party utility function. Create adapters where a library represents a changeable boundary: database, payment, messaging, cloud storage, identity, or protocol.

A wrapper that forwards every SDK method and type verbatim provides no useful abstraction. Adapters should translate external semantics into internal contracts and keep vendor details at the boundary.

## 10. Security and Dependency Provenance

### 10.1. Transitive Dependencies Also Need Auditing

A package that is not declared directly can still carry vulnerabilities or install scripts. When reviewing graph changes, check:

- Relevant advisories and CVEs.
- Patched versions and affected versions.
- Whether the package is still maintained.
- Registry source and integrity.
- Licenses and distribution obligations.
- Install scripts or native binaries.
- Whether the dependency changed ownership or had publishing access compromised.

Do not judge safety by version number alone; cross-check advisories and the project's official sources.

### 10.2. Pinning and Reproducibility Do Not Replace Security Updates

Lockfiles help reproduce graphs, but can also lock in a vulnerable dependency if there is no upgrade process.

Establish a schedule or automated mechanism to:

- Scan dependencies periodically.
- Triage severity levels.
- Open update pull requests with clear diffs.
- Run tests and builds on the new graph.
- Review major changes or new packages.
- Record time-bounded exceptions if an upgrade cannot happen immediately.

Do not keep overrides or security exceptions indefinitely without an owner.

### 10.3. Controlling Package Sources

Use trusted registries, verify package names and namespaces, lock integrity where tools support it, limit unnecessary dependencies, and review new packages.

A package name closely resembling a popular package may be typosquatting. Adding a new dependency requires reviewing functionality, provenance, and script execution permissions.

## 11. Process for Investigating and Resolving Conflicts

When a build or runtime reports a version conflict, follow this sequence:

1. **Reproduce the issue:** record the build command, target runtime, environment, and exact error.
2. **Identify involved packages:** obtain package names, selected versions, and affected configurations.
3. **Trace dependency paths:** find every branch pulling the package in and each branch's constraints.
4. **Locate usage sites:** which packages call APIs or expose types of that dependency?
5. **Classify the failure:** resolution, compile, linkage, behavior, native runtime, or security.
6. **Evaluate low-risk solutions:** upgrade the parent dependency, adjust constraints, use a BOM/platform, swap adapters, or apply a justified exclusion.
7. **Keep changes scoped:** avoid upgrading unrelated dependencies in the same diff.
8. **Review lockfile and artifact:** verify the final graph, package origins, and packaged versions.
9. **Test compatibility:** build, unit, integration, contract, and smoke tests in the target runtime.
10. **Record decisions:** rationale for version selection, exceptions, owner, and review date.

If it is unknown whether two versions are compatible, keep the change in a needs-verification state instead of forcing the resolver to pick one and treating a passing build as sufficient.

## 12. Testing After Dependency Changes

### 12.1. Build and Graph Checks

- Build all modules and deployment targets.
- Inspect the compile classpath and runtime classpath.
- Check dependency convergence or constraint violations if supported by the tool.
- Confirm no direct dependency is used without being declared.
- Inspect the final artifact rather than relying solely on manifests.

### 12.2. Contract Tests for Adapters

If an external library is hidden behind a port, contract tests verify that the new adapter still satisfies the contract:

- Inputs are mapped properly.
- Outputs preserve meaning.
- Errors are classified properly.
- Timeouts and retries do not cause duplicate side effects.
- Nulls, empties, enums, and boundary data are handled as promised.

The same contract tests can run against old and new implementations to compare behavior.

### 12.3. Integration and Runtime Tests

Dependency changes can affect connections, serialization, transactions, TLS, or discovery. Test real paths:

- Connecting to databases, brokers, or providers.
- Parsing and serializing payloads.
- Initializing plugins or service providers.
- Opening/closing resources and connection pools.
- Running inside a production-like container or runtime.
- Monitoring logs, warnings, and linkage errors.

### 12.4. Security and License Tests

When the graph changes, re-run dependency audits and license scans. A new version may fix a CVE while pulling in another package or changing a license. Review the entire new graph.

## 13. Common Design Mistakes

### 13.1. Relying on Undeclared Transitive Dependencies

An application imports a package solely because another library happens to pull it in. When the parent dependency changes, the application breaks. Directly declare packages that source code directly uses.

### 13.2. Forcing All Dependencies to the Latest Version

A new version may break APIs or be incompatible with a consumer in the graph. Upgrade with justification, check release notes, and test all affected branches.

### 13.3. Deleting or Modifying Lockfiles Without Review

Regenerating a lockfile can update many transitive dependencies and alter the runtime graph. Review diffs and run tests before merging.

### 13.4. Excluding Dependencies Just to Silence Warnings

An excluded package may still be needed at runtime. Exclusions must be based on verifying usage and all remaining paths.

### 13.5. Using Unbounded Global Overrides

Overrides can mask an incompatible parent library. Document the rationale, test compatibility, assign an owner, and plan override removal.

### 13.6. Checking Only Compilation

A passing build does not prove the runtime loads the right classes, native libraries, or behaviors. Add integration and smoke tests in a production-like environment.

### 13.7. Letting Dependency Types Leak into the Domain

Domain or public ports depending directly on SDK types widen the blast radius when upgrading libraries. Translate through adapters and internal models where a meaningful boundary exists.

## 14. Dependency Control Checklist

- [ ] Are direct dependencies and transitive branches known?
- [ ] Is every package directly imported by source code declared directly?
- [ ] Is it known which version the resolver selected and why?
- [ ] Do version ranges reflect compatibility commitments and real risk?
- [ ] Are lockfiles managed and reviewed alongside manifests?
- [ ] Do modules use BOMs, platforms, or version catalogs when managing a shared version set?
- [ ] Do exclusions or overrides have justification, tests, and an owner?
- [ ] Are compile, runtime, and final artifacts inspected?
- [ ] Do public APIs avoid unnecessarily exposing dependency types?
- [ ] Are third-party libraries isolated behind adapters at appropriate boundaries?
- [ ] Are dependency audits, license reviews, and registry controls in place?
- [ ] Is there a process for updates, CVE remediation, and time-bounded exception removal?
- [ ] Are contract, integration, and smoke tests run after version changes?
- [ ] Are dependency diffs scoped and explainable?

**Conclusion:** Transitive dependencies are part of the dependency graph and can directly affect an application's build, runtime, security, and contracts. Trace origin paths, understand version resolution rules, directly declare libraries used by source code, manage lockfiles, and centralize versions where appropriate. Only override or exclude with evidence of compatibility, test the final graph, and keep external libraries behind proper adapters. When dependencies are managed intentionally, changing a package causes fewer cascading impacts and the system is easier to maintain.
