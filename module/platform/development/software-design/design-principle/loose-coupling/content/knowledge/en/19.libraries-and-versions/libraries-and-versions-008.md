# Managing Build Tool Configuration Without Creating Unintended Runtime Constraints

## Lesson Objectives

A Java project typically uses many libraries and tools: frameworks, build plugins, compilers, annotation processors, testing libraries, code generators, and dependencies needed when the application runs. If everything is declared as a regular dependency, the runtime classpath and artifact may contain unnecessary components. Conversely, if a runtime library is marked as compile-only, the application may compile successfully yet fail at runtime.

Managing build configuration is part of loose-coupling design. Good configuration separates tools used to produce an artifact from components the artifact needs during execution, while ensuring inter-module contracts do not accidentally expose implementation dependencies.

After this lesson, you can:

- Distinguish build plugins, buildscript dependencies, compile dependencies, runtime dependencies, and test dependencies.
- Choose appropriate scopes/configurations in Maven and Gradle.
- Separate annotation processors and code generation tools from the runtime classpath.
- Understand the impact of `api`, `implementation`, `compileOnly`, `runtimeOnly`, and dependency management.
- Identify dependencies packaged or propagated across modules unintentionally.
- Manage versions, toolchains, and reproducible build configurations.
- Inspect artifacts and dependency graphs to verify build/runtime boundaries.

## 1. Distinguishing Classpaths and Dependency Roles

A dependency can be used at different stages. Determine what job it serves before declaring it.

| Role | When is it used? | Needed in production application? |
|---|---|---|
| Build tool | Runs Maven/Gradle and coordinates tasks | No, unless the application intentionally embeds that tool |
| Build plugin | Performs compilation, testing, packaging, code generation, quality checks | Usually no |
| Buildscript/plugin dependency | Provides classes for plugins or build configuration logic | No |
| Compile dependency | Provides types or APIs needed to compile source code | Possibly; depends on whether bytecode/runtime needs it |
| Runtime dependency | Provides classes or resources needed when the application runs | Yes |
| Test dependency | Assertion frameworks, mocks, test engines, and fixtures | No |
| Annotation processor | Analyzes annotations and generates source/bytecode during compilation | Usually no; however, generated code may need other runtime libraries |

Key point to remember: a tool used during the build does not automatically become an application dependency. Running a plugin during a build and having plugin classes appear on the runtime classpath are two distinct relationships.

### 1.1. Build Time and Runtime Are Two Different Boundaries

For example, a project uses a plugin to generate code from an OpenAPI schema. The plugin and generator must be present at build time. The application only needs the generated classes together with the runtime libraries those classes actually reference.

```mermaid
flowchart TD
    S[Source + Schema] --> B[Build Tool]
    P[Build Plugin / Generator] --> B
    B --> C[Compile + Generated Code]
    C --> A[Application Artifact]
    R[Runtime Libraries] --> A
    A --> X[Production Runtime]
```

Plugins/generators serve the artifact creation process. Runtime libraries are packaged into or supplied in the execution environment. Putting a plugin into runtime simply because it appears in build configuration is an unnecessary form of coupling.

### 1.2. Compile Classpath Is Not the Same as Runtime Classpath

The compiler needs to know the types of classes referenced by source code. However, not every class needed only for compilation must be present when the application runs.

For example, an annotation used only in source and stripped from bytecode may not be needed at runtime. Conversely, if bytecode invokes a method of that library, the class must be present at runtime even though the compiler already accepted the source.

Do not choose a scope solely because "the compiler needs the library". Check whether bytecode, generated code, reflection, service loading, and runtime configuration still reference it.

## 2. Configuring Dependencies in Maven

Maven separates project dependencies in `<dependencies>` from plugins configured under `<build><plugins>`. Plugins have their own dependencies, independent of dependencies published by the application.

### 2.1. Common Dependency Scopes

| Maven scope | Compile classpath | Runtime classpath | Test classpath | Meaning |
|---|---:|---:|---:|---|
| `compile` (default) | Yes | Yes | Yes | Regular dependency, can propagate transitively |
| `provided` | Yes | No | Yes | Provided by deployment environment, e.g. Servlet API in some deployment styles |
| `runtime` | No | Yes | Yes | Needed at runtime, not directly referenced in source |
| `test` | No | No | Yes | Used only for testing |
| `system` | Yes | No | Yes | Similar to `provided`, but points to a local JAR by path; hard to reproduce and should be avoided |

The `compile` scope is the default. Choose the scope matching the classpaths where the dependency must appear, while checking Maven's transitive propagation rules when the module is consumed by other projects.

### 2.2. Maven Example: Separating Application Dependencies and Build Plugins

```xml
<project>
  <dependencies>
    <!-- Needed by the application at compile and runtime. -->
    <dependency>
      <groupId>org.springframework</groupId>
      <artifactId>spring-context</artifactId>
      <version>${spring.version}</version>
    </dependency>

    <!-- Needed only in tests. -->
    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>${junit.version}</version>
      <scope>test</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <!-- Plugin executes during the build, not a runtime dependency of the application. -->
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

This is a structural example; actual versions should be managed consistently per project policy. `maven-compiler-plugin` is used by Maven to compile. There is no need to add this plugin to the application's `<dependencies>`.

### 2.3. `provided` Does Not Mean `optional`

`provided` controls classpaths and assumes the deployment environment supplies the dependency. `optional` controls whether the dependency is propagated transitively to consumers of the artifact.

For example:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>legacy-integration-api</artifactId>
  <version>${integration.version}</version>
  <optional>true</optional>
</dependency>
```

`optional` does not automatically remove a dependency from the project's own runtime classpath. It primarily prevents that dependency from automatically becoming a transitive dependency of consumers. To control compile/runtime presence, choose the appropriate scope.

### 2.4. Managing Versions with `dependencyManagement`

`dependencyManagement` manages versions and certain dependency attributes for dependencies declared in the project or child modules. Version management itself does not automatically add dependencies to the classpath.

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework</groupId>
      <artifactId>spring-framework-bom</artifactId>
      <version>${spring.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Modules must still declare the artifacts they actually use under `<dependencies>`. A BOM helps modules use compatible version sets, rather than automatically pulling every artifact in the BOM into runtime.

## 3. Configuring Plugins and Plugin Dependencies in Maven

A plugin may require its own supporting libraries. Those dependencies should be declared inside the plugin configuration so they belong to the plugin's class realm, not the application's.

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.example.tools</groupId>
      <artifactId>schema-generator-maven-plugin</artifactId>
      <version>2.4.0</version>
      <dependencies>
        <dependency>
          <groupId>org.example.tools</groupId>
          <artifactId>schema-parser</artifactId>
          <version>2.4.0</version>
        </dependency>
      </dependencies>
      <executions>
        <execution>
          <goals>
            <goal>generate</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

Here `schema-parser` serves the plugin. It should not be added to the application's `<dependencies>` unless source or runtime genuinely uses its API.

### 3.1. Annotation Processors in Maven

Annotation processors run during compilation to analyze annotations and generate code. Processors can be declared inside `maven-compiler-plugin` configuration instead of treating them as regular runtime libraries:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-compiler-plugin</artifactId>
  <version>3.13.0</version>
  <configuration>
    <annotationProcessorPaths>
      <path>
        <groupId>org.projectlombok</groupId>
        <artifactId>lombok</artifactId>
        <version>${lombok.version}</version>
      </path>
      <path>
        <groupId>org.mapstruct</groupId>
        <artifactId>mapstruct-processor</artifactId>
        <version>${mapstruct.version}</version>
      </path>
    </annotationProcessorPaths>
  </configuration>
</plugin>
```

The annotation library referenced in source and the processor can be two distinct artifacts. With MapStruct, applications usually need the `mapstruct` API at compile/runtime depending on usage, while `mapstruct-processor` is needed only at compile time. With Lombok, the processor generates supporting bytecode/source; Lombok runtime is usually unnecessary in the compiled application.

Do not assume every annotation processor is completely build-only. Inspect generated source/bytecode and check whether annotations are used at runtime via reflection.

With Lombok, source directly uses annotations like `@Getter` or `@Builder`, so Maven must see the Lombok artifact during compilation. It can be declared with `provided` scope while keeping the processor path separate:

```xml
<dependency>
  <groupId>org.projectlombok</groupId>
  <artifactId>lombok</artifactId>
  <version>${lombok.version}</version>
  <scope>provided</scope>
</dependency>
```

With MapStruct, declare `org.mapstruct:mapstruct` as a compile dependency for the annotations/APIs used by source; `org.mapstruct:mapstruct-processor` stays in the processor path. Choose a runtime scope matching retention, generated code, and how the framework uses annotations in the application.

## 4. Configuring Dependencies in Gradle

Gradle separates plugins used to configure builds from project/source-set dependencies. Configurations inside `dependencies {}` decide whether a dependency appears on the compile classpath, runtime classpath, tests, or annotation processing.

### 4.1. Common Configurations

| Gradle configuration | Role |
|---|---|
| `implementation` | Dependency needed internally for compiling/running the module; not exposed on consumers' compile API like `api` |
| `api` | Dependency exposed on the module's compile API, commonly used with `java-library` when its types appear in the public API |
| `compileOnly` | Present on the compile classpath, absent from the default runtime classpath |
| `runtimeOnly` | Present only on the runtime classpath |
| `annotationProcessor` | Processor executed during compilation |
| `testImplementation` | Dependency for test compilation and execution |
| `testRuntimeOnly` | Needed only when running tests |
| `testCompileOnly` | Needed only when compiling tests |

Exact configuration names and behaviors can depend on plugins and source sets. The table above describes common Java configurations.

### 4.2. Gradle Kotlin DSL Example

```kotlin
plugins {
    `java-library`
}

dependencies {
    // Implementation needed in module code and runtime.
    implementation("org.springframework:spring-context:6.2.0")

    // Exposed as API only when Spring types appear in the library's public API.
    // api("org.springframework:spring-context:6.2.0")

    // Annotation processor runs only during compilation.
    compileOnly("org.projectlombok:lombok:1.18.36")
    annotationProcessor("org.projectlombok:lombok:1.18.36")

    testImplementation("org.junit.jupiter:junit-jupiter:5.11.3")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.3")
}
```

Do not declare a dependency with `compileOnly` if source needs it at runtime. For Lombok, configurations typically combine `compileOnly` and `annotationProcessor`: source can use annotations during compilation, the processor runs separately, and the compiled application needs no Lombok runtime.

### 4.3. `api` and `implementation` Affect Inter-Module Coupling

Suppose the `order-service` module returns the `Money` type from the `money-core` library in a public method:

```java
public interface OrderPricing {
    Money totalFor(Order order);
}
```

Consumers compiling against `OrderPricing` also need to see the `Money` type. Using Gradle `java-library`, the `money-core` dependency may need to be declared with `api` so that type is exposed on the compile API.

If the dependency is used only inside the implementation:

```java
public final class OrderPricingService implements OrderPricing {
    private final MoneyFormatter formatter;
    // Public API does not expose types of the formatter library.
}
```

`implementation` is usually better because consumers do not need to compile directly against the internal library. This reduces compile-time coupling and avoids forcing downstream modules to know implementation dependencies.

However, `implementation` does not mean the dependency is omitted from runtime. If the module's bytecode needs those classes, the dependency must still be present on the application's runtime classpath.

### 4.4. `compileOnly` and `runtimeOnly`

`compileOnly` is appropriate when source needs types to compile, while the runtime environment or another module provides those classes. For instance, a library integrating with a servlet container can compile against the Servlet API provided by the container.

`runtimeOnly` is appropriate when code does not reference an API directly at compile time, yet runtime requires an implementation or driver loaded via configuration, SPI, or reflection. For example, a JDBC driver may be loaded at runtime.

Marking a required runtime dependency as `compileOnly` can trigger `ClassNotFoundException` or `NoClassDefFoundError`. Putting a test-only library into `implementation` can bloat the production artifact and create unnecessary coupling.

## 5. Gradle Plugins Are Not Project Dependencies

Gradle plugins extend builds with tasks, extensions, or configuration logic. Plugins are declared via the `plugins {}` block or an appropriate plugin/buildscript mechanism.

```kotlin
plugins {
    id("org.springframework.boot") version "3.4.0"
    id("io.spring.dependency-management") version "1.1.6"
    java
}
```

The Spring Boot plugin assists build/packaging tasks. That does not make it a library imported by the application. The application still declares the starters or libraries needed by source/runtime inside `dependencies {}`.

### 5.1. `pluginManagement` and the `plugins` Block

`pluginManagement` in `settings.gradle.kts` can define default repositories and versions for plugins. `plugins {}` in the build script applies plugins to the project. This is plugin resolution/application configuration, not a runtime dependency.

```kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

Do not add plugin JARs to `implementation` just so Gradle can run a plugin.

### 5.2. Legacy `buildscript` Classpath

Some older builds declare plugins inside `buildscript { dependencies { classpath(...) } }`. Dependencies here belong to the build script/build logic classpath. They differ from `dependencies { implementation(...) }` for application source sets.

```groovy
buildscript {
    repositories { mavenCentral() }
    dependencies {
        classpath "com.example:custom-build-plugin:1.2.0"
    }
}
```

Do not move a dependency from `classpath` to `implementation` merely to fix a plugin resolution error; determine the exact place where the class must be loaded.

## 6. Separating Annotation Processors and Code Generators

Annotation processors or generators often need multiple libraries to parse schemas, templates, or ASTs. Those libraries belong on the processor/plugin classpath, not in the application's runtime by default.

Gradle example:

```kotlin
dependencies {
    compileOnly("org.projectlombok:lombok:1.18.36")
    annotationProcessor("org.projectlombok:lombok:1.18.36")

    implementation("org.mapstruct:mapstruct:1.6.3")
    annotationProcessor("org.mapstruct:mapstruct-processor:1.6.3")
}
```

Here `mapstruct-processor` runs at compile time. The `mapstruct` API is declared separately because source may reference its annotations/types. Whether `mapstruct` is needed inside the runtime artifact depends on whether annotations and generated bytecode are used at runtime; do not infer this solely from the processor's name.

### 6.1. Generated Code Can Introduce Runtime Dependencies

A processor may generate code referencing runtime libraries. For example, if MapStruct is configured with `componentModel = "spring"`, generated mappers may use Spring annotations such as `@Component`. In that case, the module needs the appropriate Spring API at compile and runtime, even though the processor still runs only at build time.

Distinguish three things:

1. Processor/generator: tool running during the build.
2. Generated source/bytecode: code produced and included in the artifact.
3. Runtime API referenced by generated code: libraries needed when the application runs.

Separating processors from runtime does not mean removing every library associated with code generation technology.

### 6.2. Do Not Use `compileOnly` to Hide Real Dependencies

If generated code calls classes from a library at runtime, declaring that library as `compileOnly` will let compilation succeed while runtime lacks the classes. Inspect generated source and the runtime configuration's dependency graph.

## 7. Dependency Management Does Not Mean Dependency Inclusion

Managing versions and adding libraries to the classpath are two separate operations.

### 7.1. Maven BOM and `dependencyManagement`

A BOM supplies compatible versions. Modules still declare the specific artifacts they use. This keeps modules from picking disparate versions and reduces conflicts.

### 7.2. Gradle `platform`/BOM

Gradle can import a Maven BOM via `platform()` or `enforcedPlatform()`:

```kotlin
dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.4.0"))
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
}
```

`platform(...)` provides constraints/version alignment. It does not automatically add every module in the BOM as a runtime dependency. `enforcedPlatform` forces versions more aggressively for related dependencies and can affect consumers; use it only when version policy genuinely requires enforcement.

### 7.3. Constraints and Dependency Declarations

A dependency declaration says a module requires an artifact. A constraint says which version is preferred/allowed when the artifact enters the graph. A constraint does not necessarily add the artifact to the graph by itself.

Understanding this distinction prevents confusion when a version appears in a dependency report even though the artifact is unused, or when a library enters the graph via a transitive dependency.

## 8. Transitive Dependencies and Module Boundaries

A library can pull in other dependencies. Transitive dependencies enable reuse, yet can also cause a module to receive unwanted libraries.

For example, the `order-api` module needs only an abstraction, yet an implementation dependency exposes an entire provider SDK. API consumers pull in the SDK and may have to resolve version conflicts.

### 8.1. Reducing Unintended Dependency Exposure

With Gradle `java-library`, use `implementation` for internal dependencies and `api` when dependency types appear in the public API. With Maven, examine module structure, scopes, and `optional` when a dependency is only an optional integration; do not use `optional` to hide a dependency consumers genuinely need at compile or runtime.

### 8.2. Use Exclusions Only Intentionally

A transitive dependency can be excluded:

```kotlin
dependencies {
    implementation("com.example:legacy-client:2.0.0") {
        exclude(group = "commons-logging", module = "commons-logging")
    }
}
```

Exclusions can resolve conflicts or drop unneeded dependencies, yet if the excluded library is still used by code at runtime, the application will fail. Identify which dependency supplies replacement classes and check the runtime graph after excluding.

### 8.3. Do Not Embed Implementation in Public APIs Unnecessarily

If a module exposes `ProviderSdkResponse` in a public signature, consumers must know the provider SDK. An internal DTO/contract can keep provider details inside the adapter and reduce compile-time coupling. Build configuration can leak coupling via `api`/transitive dependencies; source API design and dependency scopes must align.

## 9. Version Catalogs, Lockfiles, and Reproducibility

Builds can yield different results over time if versions are uncontrolled. Reproducible configuration clarifies the exact toolset and libraries that built an artifact.

### 9.1. Gradle Version Catalogs

Version catalogs centralize coordinates and versions:

```toml
# gradle/libs.versions.toml
[versions]
spring = "6.2.0"
junit = "5.11.3"

[libraries]
spring-context = { module = "org.springframework:spring-context", version.ref = "spring" }
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
```

Usage in the build script:

```kotlin
dependencies {
    implementation(libs.spring.context)
    testImplementation(libs.junit.jupiter)
}
```

Version catalogs unify names and versions, yet do not choose scopes for the author. `libs.spring.context` can still be mistakenly placed in `testImplementation` or `runtimeOnly`; choose configurations matching the role.

### 9.2. Dependency Locking

Gradle dependency locking records resolved versions so subsequent builds use a consistent set of versions within the locked configuration scope. Locking is useful when dependencies use version ranges, dynamic versions, or shifting transitive graphs.

Lockfiles must be updated intentionally and reviewed alongside dependency changes. Do not edit lockfiles by hand if the build tool can generate them.

### 9.3. Maven and Fixed Versions

Maven typically uses explicit versions or BOMs to manage version sets. Avoid dynamic versions such as `LATEST` or wide ranges for production builds because the same commit can resolve different dependencies over time.

### 9.4. Wrappers and JDK Toolchains

Gradle Wrapper or Maven Wrapper pins the build tool version used by the team. JDK toolchains specify the JDK used to compile/test. Distinguish:

- build tool version;
- JDK running the build tool;
- JDK used for compilation;
- target bytecode/API level;
- JRE/JDK or runtime image used to run the application.

These values can differ. For instance, a build can run on a newer JDK while using `--release` to produce bytecode/APIs compatible with an older runtime. A wrapper does not automatically guarantee the application runs on every JDK.

## 10. Profiles and Environment Configuration

Maven profiles or Gradle properties can alter dependencies, plugins, or build arguments by environment. Take care that build configuration does not turn into an unpredictable way of selecting runtime implementations.

### 10.1. Profiles Can Alter the Dependency Graph

A Maven profile can add a driver or plugin only when enabled. A local build may succeed while the production artifact lacks a dependency if the profile is inactive in the pipeline.

Document which profiles apply to compile, test, package, and release; inspect the dependency graph of the exact profile producing the production artifact.

### 10.2. Do Not Bake Environment Configuration into Builds When Runtime Needs Independent Changes

For example, database endpoints or payment providers are typically runtime configuration. If the build creates separate artifacts for dev, staging, and production just to swap URLs, promoting the same artifact across environments becomes difficult.

Prefer a single artifact configurable via environment variables, external configuration, or a secret manager at runtime. Builds should define dependencies and packaged contents; runtime configuration chooses environment values.

Some provider selections may require different artifacts or modules, yet those decisions belong explicitly in the composition root/deployment profile rather than hidden inside build plugins.

## 11. Packaging Artifacts and Inspecting the Runtime Classpath

The compile-time dependency graph does not necessarily match the final artifact contents. Packaging plugins can produce plain JARs, fat JARs, shaded JARs, or container images. Inspect the exact artifact being deployed.

### 11.1. Plain JARs

Standard Java JARs contain a module's classes/resources. Runtime dependencies can be supplied via external classpaths or manifests/classloaders depending on packaging style.

### 11.2. Spring Boot Executable JARs

Spring Boot executable JARs typically package the application and runtime dependencies under structures such as `BOOT-INF/classes` and `BOOT-INF/lib`. Build plugins help create the archive; runtime dependencies are packaged according to plugin configuration.

Do not add plugins to `implementation` merely because they build an executable JAR. Only libraries needed to run the application belong in runtime dependencies.

### 11.3. Shading and Relocation

Shading can bundle dependency classes into an artifact or relocate packages to avoid conflicts. It does not by itself eliminate behavioral/API coupling; it only changes packaging and package names. If the public API still exposes types from the shaded library, consumers can still be coupled to those types.

### 11.4. Useful Diagnostic Commands

The following commands illustrate inspection techniques; run them only in appropriate environments and projects:

```bash
# Maven: view dependency graph
mvn dependency:tree

# Maven: view effective POM after applying parents/profiles
mvn help:effective-pom

# Gradle: view runtime dependency graph
./gradlew dependencies --configuration runtimeClasspath

# Gradle: inspect why a dependency was selected
./gradlew dependencyInsight --dependency spring-context --configuration runtimeClasspath

# List JAR contents
jar tf build/libs/application.jar

# Static dependency analysis of classes/JARs (JDK tool)
jdeps -summary build/libs/application.jar
```

For Spring Boot fat JARs, inspect entries inside `BOOT-INF/lib` and `BOOT-INF/classes`. `jdeps` has limitations with reflection, service loading, JNI, or framework wiring; it does not replace integration tests.

## 12. Checking for Dependencies Pulled into Runtime Unintentionally

A useful review process:

1. List direct and transitive dependencies of the runtime configuration.
2. Identify dependencies used only for build, code generation, testing, or static analysis.
3. Check whether plugin/buildscript dependencies were mistakenly declared in application dependencies.
4. Check which runtime APIs generated code references.
5. Check whether the module's public API leaks types from internal dependencies.
6. Check whether the final artifact contains unnecessary plugins, processors, or test libraries.
7. Verify excluded dependencies are truly no longer used.
8. Run tests/integration tests with the exact artifact and runtime classpath to be deployed.

### 12.1. Signs of Misclassified Dependencies

| Symptom | Possible cause | Where to investigate |
|---|---|---|
| JUnit/Mockito present at runtime | Test dependency mistakenly declared as implementation/compile | Check scopes and runtime graph |
| Artifact contains annotation processor | Processor declared as a runtime dependency | Separate processor configuration and check generated code |
| `ClassNotFoundException` on startup | Runtime dependency wrongly marked compile-only/provided | Check runtime classpath and host-provided environment |
| Consumers must import internal SDK | Implementation dependency exposed via API | Review public signatures and `api`/`implementation` |
| Local build passes but CI fails | Different profiles, toolchains, or repositories | Check wrappers, active profiles, locks/versions, and repository config |
| Artifacts differ per environment | Build embeds endpoints or dependencies per environment | Separate runtime config and check artifact promotion pipeline |

## 13. Relationship Between Build Configuration and Loose Coupling

Build configuration is part of the contract between modules. When a module exposes unnecessary dependencies, consumers are dragged into compile-time or runtime coupling they did not ask for.

### 13.1. Reducing Compile-Time Coupling

For libraries using Gradle `java-library`, use `api` only for dependencies whose types appear in the public API or must be visible to consumers at compile time. Use `implementation` for internal details. This allows swapping implementations with minimal impact on consumers' compile graphs.

In Maven, avoid letting public APIs leak implementation types or pull unnecessary dependencies transitively. Use separate contract modules when multiple consumers need only a small set of types.

### 13.2. Reducing Runtime Coupling

Keep build plugins, test frameworks, annotation processors, and quality tools out of runtime artifacts if the application does not need them. This shrinks artifact size, attack surface, version conflicts, and operational footprint.

### 13.3. Keeping Runtime Dependencies Intentional

Do not delete every dependency that is "not directly imported". Frameworks may require libraries via reflection, SPI, service loaders, or configuration. JDBC drivers, logging providers, or JSON implementations may not appear in source code yet still be needed at runtime.

Evaluate based on how the dependency is actually used, not merely by searching for source imports.

## 14. Common Mistakes

- **Declaring plugins as application dependencies:** build plugins enter the runtime graph or create unnecessary coupling.
- **Using `implementation` for test libraries:** test frameworks can leak into runtime artifacts.
- **Using `compileOnly` for libraries needed by bytecode at runtime:** compilation succeeds while runtime lacks classes.
- **Confusing `optional` with `provided`:** optional controls transitive propagation, not removal from the project's own runtime.
- **Confusing a BOM with an install list:** BOMs manage versions rather than adding every artifact to the classpath automatically.
- **Placing annotation processors in runtime:** bloats artifacts and operational surface with no benefit to the application.
- **Ignoring dependencies referenced by generated code:** the processor is isolated properly, yet runtime APIs needed by generated code are missing.
- **Using `api` too broadly:** consumers are forced to know internal dependencies and change versions with implementation modules.
- **Using `implementation` when public signatures expose dependency types:** consumers lack required compile dependencies, or the API boundary is poorly designed.
- **Arbitrary exclusions:** dropping a transitive dependency still required by runtime or frameworks.
- **Dynamic versions and unlocked dependencies:** the same source can produce different artifacts over time.
- **Confusing build JDK with runtime target:** building with a newer JDK does not guarantee bytecode/API compatibility with production runtimes.
- **Building separate artifacts per environment unnecessarily:** hinders artifact promotion and reproducibility.
- **Inspecting only the compile graph:** missing the runtime classpath and final artifact contents.

## 15. Build Configuration Management Process

1. **Classify each dependency:** build plugin, build logic, processor, compile, runtime, or test.
2. **Determine usage mode:** direct import, generated code, reflection, SPI, service loader, or container-provided.
3. **Choose scope/configuration:** Maven scope or Gradle configuration matching the needed classpath.
4. **Separate plugins from application dependencies:** use `<build><plugins>` or Gradle `plugins {}`/plugin management.
5. **Separate processors:** use `annotationProcessor` or dedicated processor paths; add runtime APIs only when generated code actually needs them.
6. **Control the public API:** expose dependencies via `api`/transitives only when consumers genuinely need those types.
7. **Manage versions:** use BOMs, dependency management, version catalogs, and lockfiles appropriately.
8. **Pin toolchains:** use wrappers and JDK toolchains; specify target bytecode/API levels explicitly.
9. **Keep environment config at runtime where appropriate:** avoid building distinct artifacts solely for endpoints or secrets.
10. **Inspect the runtime graph and artifact:** check dependency trees, archive contents, and test with the exact deployed artifact.
11. **Review dependency changes:** inspect transitive graph shifts, size, licensing, security, and API exposure.

## 16. Self-Assessment Checklist

- [ ] Is each dependency classified as build, compile, runtime, test, or annotation processing?
- [ ] Are plugin/buildscript dependencies kept inside build-specific configurations?
- [ ] Are annotation processors separated from the runtime classpath?
- [ ] Does generated code reference any runtime APIs that must be declared separately?
- [ ] Do Maven scopes or Gradle configurations reflect the required classpaths?
- [ ] Is `api` used only when consumers need the dependency on the compile API?
- [ ] Does `implementation` hide internal details without omitting runtime dependencies?
- [ ] Does `compileOnly`/`provided` rely on a runtime environment that actually supplies the classes?
- [ ] Is `runtimeOnly` used for dynamically loaded drivers/providers where appropriate?
- [ ] Are test libraries excluded from production runtime?
- [ ] Are BOMs/constraints distinguished from dependency declarations?
- [ ] Are versions, wrappers, and JDK toolchains controlled for reproducible builds?
- [ ] Have the runtime graph and final artifact been inspected?
- [ ] Can environment configuration change at runtime without rebuilding where appropriate?

Build configuration determines which tools produce an artifact, which libraries assist compilation, and which components must exist when the application runs. Separate plugins, processors, and test dependencies from runtime; select scopes/configurations based on actual usage; inspect generated code, public APIs, and transitive dependencies; and verify both the runtime graph and final artifact. Clarifying these boundaries prevents applications from carrying unintended build tools and lets modules evolve implementations with less impact on consumers.
