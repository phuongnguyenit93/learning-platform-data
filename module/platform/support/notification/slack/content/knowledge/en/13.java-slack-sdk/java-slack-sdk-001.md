# Adding slack-api-client with Gradle and Managing Dependency Versions

Java/Spring applications can use the Slack Java SDK to call the Slack Web API, post messages with `chat.postMessage`, update messages with `chat.update`, or send other operations supported by the SDK. The primary module commonly used for Web API calls is `com.slack.api:slack-api-client`.

For the `SUPPORT_NOTIFICATION_SLACK` system, dependencies should be declared centrally with controlled versions. This approach ensures build environments use the same set of libraries, avoids transitive version conflicts, and supports SDK upgrades that can be tested, reviewed, and rolled back.

## 1. Identify the Required SDK Module

The Slack Java SDK is divided into modules by functionality. An application sending notifications via the Web API typically starts with:

```text
com.slack.api:slack-api-client
```

This module provides the client for calling the Slack Web API and pulls in the required dependencies, including request/response models. There is no need to manually declare each transitive module if the application only uses the APIs already provided by `slack-api-client`.

Several other modules may be suitable for extended needs:

| Module | When to consider |
| --- | --- |
| `slack-api-client` | Calling the Slack Web API such as `chat.postMessage`, `chat.update`, `conversations.*` |
| `slack-app-backend` | Building endpoints and backend components to handle Slack app requests, events, or interactions according to module capabilities |
| `slack-socket-mode` | Connecting to Slack Socket Mode when the architecture requires receiving events over a WebSocket connection |

Only add modules that serve features actually being used. If the application only sends alerts via the Web API, starting with `slack-api-client` reduces the number of dependencies and maintenance scope.

## 2. Declare Repository and Dependency in Gradle

Gradle needs to know where to download artifacts and which dependencies belong on the application's classpath. For a Spring Boot project using Gradle, `mavenCentral()` is typically the appropriate repository for publicly released Slack Java SDK artifacts.

### Groovy DSL (`build.gradle`)

Direct declaration example:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'com.slack.api:slack-api-client:1.45.3'
}
```

In a Spring Boot project, keep the Spring Boot plugin already configured in the current build; the snippet above only illustrates the Java plugin and the Slack dependency. The Slack SDK version in the example only illustrates declaration syntax. Choose the SDK version approved by your organization; do not treat the example version number as a recommendation for every application.

### Kotlin DSL (`build.gradle.kts`)

If the project uses Kotlin DSL, the equivalent declaration is:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.slack.api:slack-api-client:1.45.3")
}
```

Do not mix Groovy and Kotlin DSL syntax in the same build file. Check whether the project uses `build.gradle` or `build.gradle.kts` and apply the matching example.

## 3. Choose the Right Dependency Configuration

The Gradle configuration determines whether a dependency is present at compile time, runtime, or only in tests.

| Configuration | Usage with Slack SDK |
| --- | --- |
| `implementation` | Common choice in a Spring application when internal code calls the Slack SDK |
| `api` | Consider only in a library module using `java-library` if Slack SDK types appear in the public API that other modules must compile against |
| `testImplementation` | Used when the SDK is only needed in test code, not in runtime application code |
| `runtimeOnly` | Not suitable if code needs to import and call SDK classes at compile time |

For a Spring notification-sending application, typically declare `implementation`. Do not use `api` merely to expose the dependency to another module; doing so widens the module's dependent API surface.

## 4. Centralize Version Management with Version Catalog

When a project has multiple Gradle modules or multiple libraries that need the same version, place the version in `gradle/libs.versions.toml`. A Version Catalog helps avoid repeating version numbers across multiple build files.

Example `gradle/libs.versions.toml`:

```toml
[versions]
slack-java-sdk = "1.45.3"

[libraries]
slack-api-client = { module = "com.slack.api:slack-api-client", version.ref = "slack-java-sdk" }
```

Then, in `build.gradle.kts`:

```kotlin
dependencies {
    implementation(libs.slack.api.client)
}
```

Or in `build.gradle`:

```groovy
dependencies {
    implementation libs.slack.api.client
}
```

Gradle generates accessors from aliases in the Version Catalog. The alias `slack-api-client` corresponds to the `libs.slack.api.client` accessor in Kotlin DSL. When upgrading the SDK, change a single version line in the catalog and then review the dependency graph of all modules using that alias.

If the project does not yet use a Version Catalog, versions can be managed via `gradle.properties`:

```properties
slackSdkVersion=1.45.3
```

In `build.gradle.kts`:

```kotlin
val slackSdkVersion = providers.gradleProperty("slackSdkVersion").get()

dependencies {
    implementation("com.slack.api:slack-api-client:$slackSdkVersion")
}
```

Choose one consistent version management mechanism across the repository. Do not simultaneously maintain independent version numbers in multiple files because they easily drift apart during upgrades.

## 5. Use the Same Version for Slack SDK Modules

If the application needs additional Slack SDK modules, declare a shared version ref in the catalog:

```toml
[versions]
slack-java-sdk = "1.45.3"

[libraries]
slack-api-client = { module = "com.slack.api:slack-api-client", version.ref = "slack-java-sdk" }
slack-app-backend = { module = "com.slack.api:slack-app-backend", version.ref = "slack-java-sdk" }
slack-socket-mode = { module = "com.slack.api:slack-socket-mode", version.ref = "slack-java-sdk" }
```

And only add the modules that are used:

```kotlin
dependencies {
    implementation(libs.slack.api.client)
    // Enable only when the application actually handles Slack app requests/events:
    // implementation(libs.slack.app.backend)
    // Enable only when the architecture uses Socket Mode:
    // implementation(libs.slack.socket.mode)
}
```

Sharing a single version ref ensures Slack Java SDK artifacts are upgraded in the same batch. However, Gradle still resolves other transitive dependencies according to each artifact's metadata; inspect the dependency tree rather than assuming all third-party libraries also share the same version.

Do not create your own BOM or platform dependency for the Slack SDK if the project does not have a verified official BOM. A Version Catalog is sufficient to centrally manage the artifacts the application declares directly.

## 6. Lock Resolved Versions with Dependency Locking

Declaring versions directly can still allow Gradle to select transitive versions based on metadata and resolution rules. Dependency locking saves the actual resolved versions for locked configurations, helping subsequent builds produce more consistent results.

In the project's `build.gradle.kts`:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

With Groovy DSL:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

After enabling locking, run a task that resolves dependencies and instruct Gradle to write the lock state. For example, on Windows:

```powershell
.\gradlew.bat dependencies --write-locks
```

Or on macOS/Linux:

```bash
./gradlew dependencies --write-locks
```

Gradle will create or update lock files in the repository for the resolved configurations. Commit the lock files to version control so CI and developer machines use the same dependency graph. When intentionally upgrading the SDK, update the version catalog, re-resolve dependencies, and review changes in the lock files.

Locking does not replace declaring direct versions. It records resolution results, including many transitive dependencies, to prevent the same commit from building different sets of libraries at different times.

## 7. Verify Dependencies and Check for Conflicts

After adding the SDK, verify that Gradle actually downloads the right artifacts and that there are no unexpected transitive versions.

View all dependencies on the runtime classpath:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
```

Find out why a dependency was selected:

```powershell
.\gradlew.bat dependencyInsight --dependency slack-api-client --configuration runtimeClasspath
```

Check compilation:

```powershell
.\gradlew.bat compileJava
```

And run the appropriate project tests:

```powershell
.\gradlew.bat test
```

If a dependency appears multiple times across different modules, `dependencyInsight` shows the path pulling in the dependency and the reason Gradle selected the version. Avoid adding `force` or exclusions immediately upon seeing multiple versions; first identify which module requires that version and check compatibility.

You can enable version conflict detection so the build fails when the same module has conflicting version requests:

```kotlin
configurations.configureEach {
    resolutionStrategy.failOnVersionConflict()
}
```

This is a broad-scope option: it can cause the current build to fail due to pre-existing conflicts in other dependencies. Enable it only after the team has evaluated and resolved conflicts across the entire project.

## 8. Verify Dependency Checksums

Gradle's Dependency Verification can verify checksums or signatures of downloaded artifacts. This is an additional safeguard to detect unexpected artifact changes.

Generate initial checksum metadata:

```powershell
.\gradlew.bat --write-verification-metadata sha256 help
```

Gradle creates or updates `gradle/verification-metadata.xml`. Review this file and commit it along with the build changes. On subsequent builds, Gradle verifies artifacts against the stored metadata.

Do not automatically accept every new checksum during an upgrade. Verify the artifact source and version change first, then update verification metadata as part of the dependency upgrade pull request. If your organization already has a digital signing workflow or internal Maven mirror, apply that policy alongside Gradle's metadata.

## 9. Choose Compatible JDK and Gradle Wrapper

The Slack SDK runs in a Java application, so three factors should be checked together:

- The JDK version the project uses to compile and run.
- The Gradle Wrapper version supported by the project's Gradle/Spring Boot plugins.
- The Java requirement of the chosen Slack Java SDK version.

A Java toolchain can be declared in `build.gradle.kts`:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

The Java 17 example only illustrates toolchain configuration; choose the version compatible with Spring Boot, the deployment runtime, and the SDK version in use. Do not upgrade the JDK or Gradle Wrapper solely because a dependency was added if the project has not evaluated compatibility.

Always use the Gradle Wrapper (`gradlew` or `gradlew.bat`) committed in the repository instead of relying on a globally installed Gradle on the machine. The wrapper ensures CI and developer machines run the same Gradle version.

## 10. Never Put Credentials in Dependency Configuration

Slack bot tokens, app-level tokens, signing secrets, and Incoming Webhook URLs are not dependencies. They must not be placed in `build.gradle`, `libs.versions.toml`, lock files, or source control.

Dependencies only describe libraries to download. Credentials must be retrieved at runtime from a secret manager or protected environment variables. For example, runtime configuration can read the token from the environment:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
```

Do not log tokens when initializing `MethodsClient`, do not pass tokens as Gradle arguments, and do not store credentials in lock or verification metadata files. If a token is exposed, revoke or rotate it according to Slack app management procedures.

## 11. Slack Java SDK Upgrade Process

Upgrading a dependency should be a controlled change. Recommended workflow:

1. Identify the reason for upgrading: bug fix, security patch, new API support, or newer JDK/Spring compatibility.
2. Check release notes and API changes of the target version; pay attention to breaking changes and transitive dependencies.
3. Update the version centrally in the Version Catalog or single property.
4. Run Gradle dependency insight and inspect the dependency graph to identify changed versions.
5. Update dependency locks and verification metadata after verifying the artifacts.
6. Run compilation, unit tests, and integration tests for the Slack client.
7. Send a test message to a test workspace/channel using a protected test token; verify `chat.postMessage`, response, Block Kit, and error handling.
8. Review the diff of build files, lock files, and verification metadata before merging.

Do not upgrade the Slack SDK simultaneously with many other foundational libraries unless necessary. Isolating changes makes it easier to pinpoint causes when compilation or integration tests fail and makes rollback simpler.

## 12. Minimal Complete Configuration Example

A Kotlin DSL configuration might look like the following.

`gradle/libs.versions.toml`:

```toml
[versions]
slack-java-sdk = "1.45.3"

[libraries]
slack-api-client = { module = "com.slack.api:slack-api-client", version.ref = "slack-java-sdk" }
```

`build.gradle.kts`:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation(libs.slack.api.client)
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencyLocking {
    lockAllConfigurations()
}
```

The versions in this complete configuration remain illustrative values. In a real repository, keep the project's existing Spring Boot plugins and test dependencies, choose an SDK version tested and compatible with the JDK/Spring Boot in use, and then generate the lock state and verification metadata.

## 13. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Could not find com.slack.api:slack-api-client` | Missing `mavenCentral()`, wrong artifact coordinates, or blocked repository | Check group/artifact/version, repository, and Gradle proxy settings |
| Build downloads multiple versions of Slack modules | Version declared in multiple places or Slack SDK modules out of sync | Use a shared version ref and inspect with `dependencyInsight` |
| Compilation cannot find SDK classes | Dependency is in `testImplementation`/`runtimeOnly` or not added to the compiling module | Use `implementation` in the module whose source calls the SDK |
| CI uses different dependencies than local machine | Lock file not committed or build environments use different wrappers | Commit lock state and use the Gradle Wrapper |
| Build reports checksum mismatch | Artifact changed compared to verification metadata or metadata is incorrect | Verify source and update metadata with review |
| SDK upgrade causes compilation errors | API or transitive dependencies changed | Read release notes, update code for compatibility, and run tests |
| Token exposed in build logs | Credential passed via arguments or written directly in build script | Revoke/rotate token and move secret to a runtime secret store |

## 14. Application Guidelines

- Start with `com.slack.api:slack-api-client` for Slack Web API call flows.
- Use `implementation` in Spring applications; add other SDK modules only when there is a clear need.
- Declare `mavenCentral()` and use the repository's Gradle Wrapper.
- Manage versions centrally via a Version Catalog or a single Gradle property.
- Use a shared version ref for directly declared Slack SDK modules.
- Enable dependency locking to pin the resolved dependency graph.
- Consider dependency verification to check artifact checksums.
- Verify compatibility across JDK, Gradle Wrapper, Spring Boot, and Slack SDK before upgrading.
- Never store tokens, signing secrets, or webhook URLs in build files or dependency metadata.
- Every upgrade should include reviewing release notes, dependency diffs, compilation, tests, and a test send to a test workspace.

When declaring the right `slack-api-client` module and managing versions centrally, a Java/Spring application has a stable foundation for Slack integration. Dependency locking, verification, and a tested upgrade process help keep builds consistent and reduce risk when changing the SDK.
