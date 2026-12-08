# Creating Spring Boot Applications with Independent Build Pipelines

## Learning Objectives

After this lesson, learners can:

1. Explain what it means for each Spring Boot application to be built, tested, packaged, and released through its own pipeline.
2. Distinguish between independent build, independent deployment, independent scaling, and independent ownership of a microservice.
3. Organize repositories using either a one-repository-per-service model or a monorepo with clear build boundaries.
4. Design Gradle/Maven structures to build a single application without rebuilding the entire system.
5. Manage dependencies, Spring Boot plugins, Java toolchains, BOMs, and shared libraries without creating coupling across applications.
6. Build per-service CI pipelines with testing, artifact versioning, caching, security checks, and reproducibility.
7. Package applications as executable JARs or container images and deploy them using environment-specific configuration.
8. Keep API/event contracts compatible when applications are built and released at different times.
9. Design unit, integration, contract, and smoke tests appropriate for each application.
10. Evaluate trade-offs in build speed, maintenance cost, consistency, and autonomy when choosing between a monorepo and multi-repo.

In a microservices architecture, each Spring Boot application needs a build pipeline that its owning team can run and verify independently. When the Catalog team edits code, they should be able to compile, test, and produce the Catalog artifact without waiting for Order, Billing, or Notification to build successfully in the same run.

**Independent builds are part of service ownership boundaries.** They help catch errors early, shorten feedback loops, and support separate releases; however, shared library versions, API/event contracts, and runtime dependencies still require management.

## 1. What Does an Independent Build Mean?

Suppose the system contains these applications:

~~~text
commerce-platform/
  catalog-service/
  order-service/
  payment-service/
  inventory-service/
  notification-service/
~~~

Each application can own:
- Its own source code and package namespace.
- A clear build configuration and dependency graph.
- Its own Spring Boot application entry point.
- Its own unit/integration/contract tests.
- Its own packaged configuration and resources.
- Its own executable JAR or container image.
- Its own artifact versions and CI pipeline.
- Its own release, rollback, and operational procedures.

When building Catalog, the system only needs Catalog's source, Catalog's dependencies, and already-published contract/library artifacts. The build does not need to compile the source of Order or Payment.

### Distinguishing Four Concepts

| Concept | Question | Example |
| --- | --- | --- |
| Independent build | Can it compile/test/package separately? | Running Catalog's build task |
| Independent deployment | Can a new version be deployed without releasing other services? | Deploying Catalog v1.8 while Order stays at v2.1 |
| Independent scaling | Can resources be scaled separately? | Scaling Catalog from 3 to 10 replicas |
| Independent ownership | Is there an owner responsible for code and production? | Team Catalog manages SLOs and on-call |

An application may build separately yet still have to deploy alongside another application due to an incompatible contract change. Conversely, multiple modules may be deployed together even when each module's build task is selected individually.

Independent build is an enabling condition for autonomy, but it does not by itself prove the entire system has achieved independent deployability.

## 2. Choosing How to Organize Source Code

There are two common models.

### 2.1 Multi-repository: One Repository per Service

~~~text
git/
  catalog-service/
    build.gradle
    settings.gradle
    src/
    Dockerfile
  order-service/
    pom.xml
    src/
    Dockerfile
  payment-service/
    pom.xml
    src/
    Dockerfile
~~~

Each repository has its own history, access permissions, pipeline, release tags, and review process.

**Advantages:**
- Small and clear build context.
- Easy to define team ownership.
- Pipelines run only for a single service.
- Each service can choose its own upgrade cadence for Java, Spring Boot, and dependencies.
- Releases/tags/versions of each application do not depend on a shared repository.

**Costs:**
- Hard to make cross-service changes in a single pull request.
- Must manage many repositories, permissions, branch protections, and templates.
- Plugin/dependency versions easily drift without shared governance mechanisms.
- Shared library changes require publishing an artifact and updating consumers.
- Creates duplicate CI configurations if templates are lacking.

Multi-repo fits well when teams have clear ownership, pipelines/platform tooling are mature, and services require relatively independent lifecycles.

### 2.2 Monorepo: Multiple Services in One Repository

~~~text
commerce-platform/
  settings.gradle
  build.gradle
  catalog-service/
    build.gradle
    src/
  order-service/
    build.gradle
    src/
  payment-service/
    build.gradle
    src/
  inventory-service/
    build.gradle
    src/
  contracts/
    build.gradle
    src/
~~~

A monorepo holds multiple applications while still allowing a single service to be built via specific tasks/paths. A change in Catalog can be reviewed alongside contracts and consumer tests if needed.

**Advantages:**
- Easy to make synchronized changes in one PR when genuinely needed.
- Shares conventions, plugins, wrappers, and tooling.
- Convenient reuse of code or contracts within the same repository.
- Easy to inspect dependencies between modules when the structure is well managed.

**Costs:**
- Root build may configure too many projects if poorly designed.
- Pipelines must determine which modules are affected.
- A change to a root plugin/convention can impact multiple services.
- Large repositories can increase checkout, indexing, and CI times.
- Access permissions and ownership must be defined by directory/module.

**Monorepo does not mean a shared build.** The goal is to preserve task/dependency boundaries so one application can be verified independently even though sources reside in the same repository.

### 2.3 Choosing Based on Organization Structure

| Condition | Potentially Suitable Direction |
| --- | --- |
| Small teams, many coupled changes | Monorepo with clear module boundaries |
| Large domain teams, separate ownership | Multi-repo |
| Shared contracts change frequently | Monorepo can help coordinated reviews |
| Services with different runtime/dependency cadences | Multi-repo or monorepo with independent build conventions |
| Platform team provides strong golden paths | Either model can operate effectively |
| Multiple services owned by one team | Choose by dependency and release cadence, not repo count |

There is no single right model for every organization. Prioritize traceability, build reproducibility, ownership, and maintenance cost.

## 3. Standard Structure of a Spring Boot Application

A Catalog application can have the structure:

~~~text
catalog-service/
  .gitignore
  .dockerignore
  README.md
  Dockerfile
  settings.gradle
  build.gradle
  gradlew
  gradlew.bat
  gradle/
    wrapper/
      gradle-wrapper.jar
      gradle-wrapper.properties
  src/
    main/
      java/
        com/example/catalog/
          CatalogApplication.java
          api/
          application/
          domain/
          infrastructure/
      resources/
        application.yml
        db/migration/
    test/
      java/
        com/example/catalog/
          api/
          application/
          domain/
          infrastructure/
    integrationTest/
      java/
~~~

Meaning:
- The build file describes the Java toolchain, dependencies, and tasks of Catalog itself.
- The wrapper pins the Gradle version so developers and CI use the same build tool.
- Main source contains the code to be packaged.
- Test source contains the application's tests.
- Resources contain default configs, migrations, and packaged assets.
- Dockerfile builds the runtime image for that exact artifact.

With Maven, the equivalent structure uses pom.xml and the Maven Wrapper:

~~~text
catalog-service/
  pom.xml
  mvnw
  mvnw.cmd
  .mvn/
    wrapper/
  src/
    main/java/
    main/resources/
    test/java/
~~~

### A Single Application Entry Point

~~~java
package com.example.catalog;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CatalogApplication {
    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}
~~~

Each executable Spring Boot application has its own entry point. When running Catalog, the Spring context should load only components belonging to Catalog and libraries actually required.

Do not create one giant application class that scans packages of every service in the system. Overly broad component scanning can pull unrelated dependencies and beans into the runtime.

## 4. Gradle: Building a Single Service Independently in a Monorepo

A Gradle monorepo can declare projects in settings.gradle:

~~~groovy
rootProject.name = 'commerce-platform'

include 'catalog-service'
include 'order-service'
include 'payment-service'
include 'inventory-service'
~~~

Root build.gradle contains just enough shared conventions:

~~~groovy
allprojects {
    group = 'com.example.commerce'
    version = '1.0.0'
}

subprojects {
    repositories {
        mavenCentral()
    }
}
~~~

The catalog-service/build.gradle file:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.x.y'
    id 'io.spring.dependency-management' version '1.x.y'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

Plugin versions 3.x.y and 1.x.y are placeholders. Replace them with versions compatible with the Java, Gradle, and Spring Boot versions supported by your organization; do not use literal placeholders in real builds.

Run from root:

~~~bash
./gradlew :catalog-service:clean
./gradlew :catalog-service:test
./gradlew :catalog-service:bootJar
~~~

On Windows:

~~~powershell
.gradlew.bat :catalog-service:clean
.gradlew.bat :catalog-service:test
.gradlew.bat :catalog-service:bootJar
~~~

Gradle executes only the requested tasks and the dependency graph required for those tasks. However, the root build may still configure multiple projects. To reduce configuration overhead, use appropriate plugins/conventions, avoid heavy root logic, and consider capabilities such as configuration cache or isolated projects depending on the actual Gradle version.

### Verifying the Artifact

Typically, the Spring Boot Gradle plugin produces an executable JAR inside the project's build/libs:

~~~text
catalog-service/build/libs/catalog-service-1.0.0.jar
~~~

The exact filename depends on archiveBaseName, version, and build configuration. Run:

~~~bash
java -jar catalog-service/build/libs/catalog-service-1.0.0.jar
~~~

When building only Catalog, CI does not need to build JARs for Order or Payment unless Catalog declares a dependency on artifacts built from their source.

## 5. Gradle Multi-Repo: Each Service Is an Independent Build

With multi-repo, catalog-service has its own settings.gradle:

~~~groovy
rootProject.name = 'catalog-service'
~~~

Its own build.gradle manages plugins and dependencies:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.x.y'
    id 'io.spring.dependency-management' version '1.x.y'
}

group = 'com.example.commerce'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

In CI, check out the Catalog repository, use the Gradle Wrapper, and build the repository's artifact. There is no need to clone Order or Payment source to compile.

If Catalog needs a shared library, the dependency should be consumed as a published artifact, for example:

~~~groovy
dependencies {
    implementation 'com.example.platform:observability-starter:2.3.1'
}
~~~

This allows the Catalog build to pull the dependency from an artifact repository without compiling the observability repository's source in the same run.

### Gradle Composite Builds

A composite build allows one build to reference another during local development, for example:

~~~groovy
includeBuild('../platform-libraries/observability-starter')
~~~

This is useful when editing a library and its consumer simultaneously. However, if production CI always has to include the library's source build, the service still has a build-time dependency on that repository. For service artifacts to be truly reproducible and independent, publish/version libraries and clearly define when composite builds are used for development.

## 6. Maven: Building an Independent Application

A separate Maven repository has a pom.xml such as:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.commerce</groupId>
    <artifactId>catalog-service</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>21</java.version>
        <maven.compiler.release>21</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <spring-boot.version>3.x.y</spring-boot.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-dependencies</artifactId>
                <version>${spring-boot.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
                <version>${spring-boot.version}</version>
                <executions>
                    <execution>
                        <goals>
                            <goal>repackage</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Version 3.x.y is a placeholder to be replaced with an actual compatible version. The Maven Wrapper should be committed to the repository so developers and CI use the same Maven distribution.

Common commands:

~~~bash
./mvnw clean
./mvnw test
./mvnw package
./mvnw spring-boot:repackage
~~~

On Windows:

~~~powershell
.mvnw.cmd clean
.mvnw.cmd test
.mvnw.cmd package
~~~

With proper plugin execution configuration, package produces an executable Spring Boot JAR. Inspect target/ and run with java -jar.

### Maven Multi-Module in a Monorepo

Root pom.xml can declare modules:

~~~xml
<packaging>pom</packaging>
<modules>
    <module>catalog-service</module>
    <module>order-service</module>
    <module>payment-service</module>
</modules>
~~~

Build a single module separately:

~~~bash
./mvnw -pl catalog-service test
./mvnw -pl catalog-service package
~~~

Add -am (also make) if the module needs other modules within the same reactor:

~~~bash
./mvnw -pl catalog-service -am package
~~~

Understand the distinction clearly: -pl selects only the project, whereas -am tells Maven to also build dependent modules in the reactor. If Catalog depends on the source of a shared module in the reactor, the build no longer includes only Catalog. This may be intentional in a monorepo, but it must be reflected in the dependency graph and CI duration.

## 7. Managing Spring Boot, Java, and Dependency Versions

Services may share a Java/Spring Boot baseline to reduce support costs, but they do not necessarily have to share every dependency or upgrade cadence.

### Using a BOM to Manage Dependencies

Spring Boot dependency management provides a compatible set of versions for many libraries. With Maven, you can import spring-boot-dependencies; with Gradle, you can use the dependency management plugin or native platform/BOM support.

Goals:
- Avoid declaring scattered versions for every Spring module when the BOM already manages them.
- Prevent two services from accidentally using two library versions with differing behaviors when contracts need consistency.
- Update dependencies intentionally and through CI/security checks.
- Record runtime and build tool versions in artifact metadata.

### Java Toolchain

Gradle Java toolchains specify the JDK used to compile/test instead of relying on the default JDK on a developer's machine:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

Maven can use maven.compiler.release or configure the toolchain plugin per organizational policy. CI must also provide the corresponding JDK.

Do not check compilation alone. The runtime container must use a JRE/JDK compatible with the packaged bytecode and libraries. An application compiled with a newer JDK but run on an older runtime can fail immediately on startup.

### Version Catalogs and Convention Plugins

In a Gradle monorepo, a version catalog can centralize dependency aliases and versions; convention plugins can consistently apply Java, test, Spring Boot, and quality check configurations.

However, if a root build/convention plugin changes, every service can be affected. Test convention plugins, version them if published, and have a migration plan when changing shared rules.

## 8. Shared Libraries: Reuse Just Enough

Libraries suitable for sharing:
- Logging/trace context integration.
- Authentication clients or internal security standards.
- Error response models when the contract is governed.
- API clients generated from OpenAPI/gRPC.
- Observability starters.
- Truly stable, domain-independent utilities.

Be cautious when creating a shared library containing:
- JPA entities across multiple services.
- Repositories accessing another service's database.
- Business services spanning multiple bounded contexts.
- DTOs shared across endpoints despite different semantics.
- A massive domain model library that forces all services to update on every release.

**Shared libraries can create build-time coupling.** If every service depends on the latest version of a large library, a small library change can force everything to rebuild and retest. Prefer small, versioned libraries with compatibility policies and without carrying another service's data ownership.

### Distinguishing Contract Artifacts and Implementation Libraries

A contract artifact describes how two services communicate; an implementation library contains execution code. For example, an OpenAPI spec can generate a client for Catalog consumers, whereas Catalog's entire implementation should not be placed on Order's classpath.

If a consumer needs a DTO, publish a versioned schema/contract or generated model. The consumer must still understand the semantics and must not treat shared DTOs as database access privileges.

## 9. Package Structure in Spring Boot

One way to organize by feature/domain:

~~~text
com.example.catalog
  CatalogApplication.java
  product/
    api/
      ProductController.java
      ProductRequest.java
      ProductResponse.java
    application/
      GetProductUseCase.java
      UpdateProductUseCase.java
    domain/
      Product.java
      ProductRepository.java
    infrastructure/
      JpaProductRepository.java
      ProductEntity.java
  category/
    api/
    application/
    domain/
    infrastructure/
  config/
  health/
~~~

This structure keeps Catalog's API, application logic, domain, and persistence within a single application boundary. It is not necessary to create a Gradle subproject for every package; code-level package/module boundaries and application build boundaries are two distinct levels.

Avoid letting one service directly import private packages of another service. If two services need to communicate, use an HTTP/gRPC client or an event consumer per published contracts.

### Component Scan

The application class should reside in the root package of its own service so component scanning naturally covers the necessary subpackages. If a shared library provides configuration, use auto-configuration or explicit imports as supported by the library.

Do not widen component scanning to the root package of an entire monorepo; this can pull controllers, repositories, entities, and beans from other applications into the context.

## 10. Independent Application Configuration

Each service has its own application.yml and configuration:

~~~yaml
spring:
  application:
    name: catalog-service
  datasource:
    url: ${DB_URL:jdbc:postgresql://localhost:5432/catalog}
    username: ${DB_USERNAME:catalog}
    password: ${DB_PASSWORD:}
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
server:
  port: 8080
~~~

Placeholders in YAML illustrate how configuration is read from the environment. Do not commit production passwords or tokens to the repository. Use a secret manager or the platform's secret management mechanism.

### Profiles and Environments

You may have:
- application.yml: safe defaults, containing no secrets.
- application-local.yml: personal machine configuration.
- application-test.yml: testing configuration.
- Environment variables: deployment configuration.
- Secret store: passwords, private keys, credentials.

Do not create a profile named production and hardcode endpoints/secrets inside it. Runtime configuration must be supplied per environment and inspectable separately from the artifact.

### Each Service Has Its Own Port and Identity

When running concurrently locally:
- Catalog: 8081.
- Order: 8082.
- Payment: 8083.

Ports are examples; production containers can usually share the same internal port 8080 because each has its own container/network namespace. Service names, metrics, health endpoints, and resource identities must be consistent for observability.

## 11. Managing Database Migrations Separately

A Spring Boot application can use Flyway or Liquibase to manage schemas belonging to that service. Example:

~~~text
catalog-service/
  src/main/resources/
    db/migration/
      V1__create_product.sql
      V2__add_product_status.sql
~~~

Catalog is responsible for the Catalog schema. Order should not depend on Catalog's internal migrations or run scripts directly against the Catalog DB.

Independent builds do not mean migrations always run safely at application startup. For production:
- Migrations can run via a dedicated job or a controlled release stage.
- Use expand-and-contract for breaking schema changes.
- Verify compatibility between the old app version and the new schema during rolling deploys.
- Backup/restore and migration rollback plans must exist.
- Avoid long-running lock-holding migrations during peak traffic.
- Track migration versions and results across each environment.

For example, renaming a column should be rolled out in phases: add the new column, backfill, dual-read/dual-write if needed, switch code, and only then drop the old column when no consumers remain. Do not drop a column in a single release while old app instances are still running.

## 12. API/Event Contracts Must Not Require Building Simultaneously

Suppose Order needs to use the Catalog API. In Order's build, it only needs the published contract or generated client version. It does not need to build Catalog's source at the same time.

~~~text
Catalog Service
    |
    +--> OpenAPI contract v2
             |
             v
      Artifact/Contract Registry
             |
             v
      Order generated client v2
             |
             v
       Order Service build
~~~

Principles:
- Contracts have versions and owners.
- Producers add fields in a backward-compatible way whenever possible.
- Consumers have tests for the schemas and semantics they rely on.
- Breaking changes use migration plans and support windows.
- Event consumers support historical data per replay/retention policies.
- Do not assume a passing build implies runtime contract compatibility.

If Order calls the Catalog API at runtime, compilation does not prove Catalog is deployed at the matching version. Integration/contract tests and rollout compatibility are required.

## 13. Creating REST Clients from Contracts

Spring Boot can use HTTP interfaces, RestClient, or WebClient depending on version and needs. Simple interface example:

~~~java
public interface CatalogClient {
    ProductResponse getProduct(String productId);
}
~~~

The implementation must define base URL, timeouts, auth, serialization, and error mapping per Order's configuration. Do not hardcode production Catalog addresses in code.

A production client needs:
- Connect/read timeouts suited to the latency budget.
- Bounded retries only for appropriate operations.
- Idempotency when requests have side effects.
- Circuit breaker/bulkhead if needed.
- Trace propagation and metrics.
- Clear error mapping.
- Version compatibility.

If using a generated client, the client artifact version must be pinned and updated per contract. Do not automatically pull latest on every build because the artifact could change behavior without PR review.

## 14. Building and Testing Without Running Other Services

One goal of independent builds is that Catalog unit tests do not have to start Order, Payment, or a real broker.

Testing tiers:
1. **Unit tests:** domain/application logic with deliberate fakes or mocks.
2. **Spring slice tests:** e.g., WebMvcTest or DataJpaTest to test the required Spring slice.
3. **Component/integration tests:** run against real databases/brokers via Testcontainers or equivalent test environments.
4. **Contract tests:** verify provider/consumer against specs.
5. **End-to-end tests:** verify multi-service journeys, run less frequently and reserved for critical flows.
6. **Smoke tests:** verify the newly deployed artifact starts up and responds on required endpoints.

Spring Boot test example:

~~~java
@SpringBootTest
class CatalogApplicationTest {
    @Test
    void applicationContextLoads() {
    }
}
~~~

This test verifies the context starts under the test configuration, but it does not prove all APIs/DBs/events work. Additional tests are needed based on application risks and dependencies.

### Testing with Testcontainers

An integration test can launch an isolated PostgreSQL container to test repositories/migrations. During testing, each service starts only the dependencies that service itself needs.

Benefits:
- Builds do not require a shared staging database.
- Tests are repeatable and isolated.
- DB versions can be pinned.
- CI can run in suitable workers/containers.

Costs:
- Requires Docker/container runtime or a supported environment.
- Starting containers takes time.
- Tests must manage data and cleanup.
- Does not replace real network/security testing in integrated environments.

## 15. Per-Service Gradle Tasks and Maven Lifecycles

A service build pipeline should have clear steps:
- Verify wrapper/toolchain.
- Compile.
- Unit tests.
- Integration/contract tests per scope.
- Static analysis/linting.
- Dependency vulnerability checks.
- Package executable JAR.
- Generate SBOM/metadata if required by the organization.
- Build container image.
- Scan image.
- Publish immutable versioned artifact/image.

Gradle example:

~~~bash
./gradlew :catalog-service:check
./gradlew :catalog-service:bootJar
~~~

Maven example:

~~~bash
./mvnw -pl catalog-service verify
~~~

Maven verify typically runs preceding lifecycle phases and plugins bound to the lifecycle. If an integration test plugin is not configured, running verify will not automatically create all the tests the team expects.

### Do Not Use Shared Build Tasks by Default

Running ./gradlew build or mvn verify at the root may build multiple services. This suits nightly/full regressions or root convention changes, but per-service CI should target only the affected project.

If a shared library changes, the pipeline needs to run consumer impact tests for services using that artifact. Separating builds does not mean ignoring real dependencies.

## 16. Independent CI Pipeline for Each Application

A CI workflow for Catalog can be described as:

~~~text
Push / Pull Request affecting catalog-service
                  |
                  v
          Checkout repository
                  |
                  v
          Set up JDK / Gradle
                  |
                  v
            Compile + Unit Test
                  |
                  v
        Integration / Contract Test
                  |
                  v
       Static analysis / dependency scan
                  |
                  v
            Build bootJar
                  |
                  v
          Build container image
                  |
                  v
         Scan + publish immutable artifact
                  |
                  v
         Deployment workflow / approval
~~~

Catalog's CI does not need to run Order's pipeline when Order's source has not changed. However:
- Changes to shared build conventions can affect all services.
- Changes to Catalog contracts need verification against registered consumers.
- Changes to shared libraries need compatibility tests.
- Changes to base images or JDKs may require rebuilding multiple services.
- A PR changing multiple directories must identify all affected modules.

### Path Filters in a Monorepo

CI can run Catalog only when changes occur in:
- catalog-service/**
- build conventions used by Catalog.
- contracts owned by Catalog.
- shared libraries Catalog depends on.

However, path filters must understand the dependency graph. If a root build.gradle file changes, all services may be affected even if a naive path filter only looks at service directories.

### Avoiding Non-Reproducible Builds

- Commit Gradle/Maven Wrappers.
- Pin plugin and dependency versions.
- Use lockfiles/dependency locking when appropriate.
- Control JDK, locale, and build environment.
- Do not fetch dependencies from unstable URLs.
- Use an artifact repository with retention and access policies.
- Do not use latest or dynamic versions in release builds without control.
- Store build metadata/commit SHA in the artifact.

Reproducible builds help identify which source and dependencies produced a production artifact, supporting rollbacks and audits.

## 17. Versioning Artifacts and Container Images

Each service should have an independent version, for example:
- catalog-service: 1.8.0
- order-service: 2.4.1
- payment-service: 1.3.2

Services do not need to increment versions in lockstep. Versions should reflect each artifact's releases and SemVer conventions if the organization adopts SemVer.

Container images should be published with unambiguous tags, for example:

~~~text
registry.example.com/catalog-service:1.8.0
registry.example.com/catalog-service:git-a1b2c3d
~~~

Production deployments should have a way to specify immutable image digests, since tags can be overwritten if registry policy allows it. The build pipeline should record commit SHA, build time, and dependency metadata per audit requirements.

If a shared library releases version 2.3.1, Catalog can upgrade individually and run tests without forcing Order to upgrade at the same time. Library compatibility must be maintained according to support policies.

## 18. Dockerfile for a Spring Boot Application

A simple Dockerfile using an executable JAR:

~~~dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app

RUN useradd --system --uid 10001 appuser

COPY build/libs/catalog-service-1.0.0.jar app.jar

USER 10001

EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The artifact name must match the actual build output. Base images and versions must be pinned by policy; in production, prefer scanned images with controlled digests/versions and security updates.

### Building Containers from Tested Artifacts

Two common approaches:
- CI builds the JAR and then packages the image from that exact tested JAR.
- Multi-stage Docker build compiles/packages in a builder stage and then creates the runtime image.

The first ensures the image contains the exact artifact that passed tests, provided the pipeline does not rebuild different contents. Multi-stage builds are convenient for developer environments, though caching, dependencies, and provenance must be controlled.

### Runtime Containers

- Run as a non-root user.
- Do not bake secrets into images.
- Externalize configuration.
- Set appropriate CPU/memory limits.
- Provide health endpoints.
- Log to stdout/stderr per platform standards.
- Configure graceful shutdown and termination grace periods.
- Keep images small with minimal extra packages.
- Scan for vulnerabilities and have a rebuild process when base images receive patches.

## 19. Spring Boot Health and Readiness

An independently built service must still provide signals so the platform knows whether it can serve traffic.

Spring Boot Actuator can provide health endpoints. Example configuration:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,metrics
~~~

A Kubernetes Deployment can use readiness and liveness:

~~~yaml
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 5
  failureThreshold: 3

livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
  failureThreshold: 3
~~~

Readiness answers whether the pod is ready to receive traffic. Liveness helps detect processes that cannot self-recover. Do not put every external dependency into the liveness probe in a way that causes all pods to restart when an external system temporarily errors.

Endpoint configurations must match the actual Spring Boot version and health groups of the application. Do not copy probe paths into Kubernetes if Actuator has not been added or the endpoints are not enabled.

## 20. Runtime Configuration Must Not Force Artifact Rebuilds

A useful principle is **build once, deploy many**: the same artifact is deployed across dev, test, staging, and production with different external configurations.

For example:
- Dev uses a local database.
- Test uses a container database.
- Staging uses a staging database.
- Production uses environment-supplied endpoints and secrets.

Do not build a separate JAR for production just to swap a URL or password. Runtime configuration must be externalized and validated at application startup.

You can use:
- Environment variables.
- Kubernetes ConfigMaps/Secrets.
- A secret manager.
- Spring profiles for non-sensitive configuration.
- A config server if the organization genuinely needs one and operates it properly.

A shared config server is also a runtime dependency; you must account for availability, caching, bootstrapping, and how services start if the config server fails.

## 21. Shared Build Conventions and Golden Paths

When there are many applications, copying build.gradle or pom.xml from one service to another causes drift. The platform team can provide:
- Gradle convention plugins.
- Maven parent POMs/BOMs.
- Repository templates.
- Base Dockerfiles/runtime images.
- Reusable CI workflows.
- Dependency/security policies.
- Logging/metrics/trace starters.
- Build caches and artifact repositories.

A Gradle convention plugin can apply Java toolchains, test tasks, linting, and plugin versions consistently. A parent POM can manage dependencyManagement and pluginManagement.

However, shared conventions should not contain business logic or force every service onto the same database/runtime when workloads differ. When changing conventions, provide versions, changelogs, and migration guides; a root change can affect every build.

## 22. Local Integration: Running Multiple Services While Keeping Separate Builds

Developers can run each application individually:

~~~bash
./gradlew :catalog-service:bootRun
./gradlew :order-service:bootRun
~~~

Or with multi-repo:

~~~bash
cd catalog-service
./gradlew bootRun
~~~

To test a flow where Order calls Catalog, Catalog and Order can run as two separate processes, each with its own local config. Docker Compose can spin up dependencies such as PostgreSQL, Redis, or a broker.

This allows:
- Catalog unit tests without needing Order.
- Order component tests mocking the Catalog API.
- Integration tests running both services simultaneously when needed.
- Each service still building its own artifact.

Do not turn a local run command for one service into a script that automatically clones/builds/deploys the entire system without good reason. Keep fast service feedback separate from full integration environments.

## 23. Isolating Test Dependencies

An independently built application must know which dependencies are required for compile, test, and runtime.

| Dependency Type | Example | Management Approach |
| --- | --- | --- |
| Compile/runtime | Spring Web, JDBC driver | Declared in application build |
| Test only | JUnit, Mockito, Testcontainers | Test scope/configuration |
| Contract | Generated API client/schema | Versioned artifact |
| Runtime external | PostgreSQL, Redis, broker | Config + integration environment |
| Build tool | Gradle/Maven, JDK | Wrapper/toolchain |
| Platform | logging/trace starter | Versioned shared artifact or convention |
| Deployment | base image, Helm chart | Pinned version/digest and pipeline |

If tests require access to a shared staging environment to run, builds will easily fail when staging is unavailable. Separate self-contained unit/component tests and use shared environments only for necessary integration testing.

## 24. Managing Dependencies Between Services

A reasonable build dependency tree could look like:

~~~text
Order Service build
    |
    +--> Spring Boot dependencies
    |
    +--> order-domain code
    |
    +--> catalog-api-client:2.1.0
    |
    +--> platform-observability:1.7.2
    |
    +--> test libraries
~~~

Order does not need Catalog's source to compile. At runtime, it calls Catalog over HTTP or consumes events per published contracts.

If Order declares a direct Gradle project dependency on catalog-service, or a Maven module dependency on the source module containing all of Catalog, the two applications become coupled at build time. This may be a temporary step in a monorepo, but you should evaluate whether it is a small shared contract/library or has pulled in another service's implementation.

### Dependency Direction

- API clients depend on published contracts.
- Service implementations depend on versioned platform libraries.
- Do not let Service A's domain model become a shared persistence model for Service B.
- Do not use shared database entities as contracts.
- Do not make A's build tasks require running application B.
- Do not use absolute source paths from a developer's machine.

## 25. Changing Shared Libraries Without Breaking Independent Pipelines

Suppose observability-starter is at version 1.7.2, and the Platform Team releases 1.8.0:
1. The library has its own pipeline, tests, and artifact publishing.
2. A changelog describes changes and compatibility.
3. Catalog bumps the version in a Catalog pull request.
4. Catalog CI runs compile/test/contract checks.
5. Catalog releases independently after passing.
6. Order stays on 1.7.2 until the Order team is ready to upgrade.

This is the benefit of dependency versioning. If every service uses latest snapshots or pulls from the main source branch, builds cease to be reproducible and library changes can cause unexpected breakages.

A breaking change in a shared library needs a migration plan, a support window, and checks across registered consumers. Do not treat an internal library as "contractless" just because it is published in a private artifact repository.

## 26. Build Caching and Speed Optimization

Independent builds are not only about selecting the right project; they are also about making feedback fast and reliable.

Gradle can use:
- Local build cache.
- Remote build cache with proper permissions and isolation.
- Configuration cache if plugins/build logic support it.
- Parallel execution when tasks are safe.
- Incremental compilation and dependency caching.

Maven can use:
- Local repository cache.
- Remote artifact repository.
- Incremental plugin configurations where appropriate.
- Build agents with managed caches.

Monitor:
- Configuration time.
- Compile time.
- Unit/integration test time.
- Dependency download time.
- Cache hit/miss rates.
- Container image build time.
- Time from push to feedback.

Do not split tasks for speed if doing so sacrifices correctness or creates unsafe caching across branches/tenants. Remote build caches need controls over artifact contents, write permissions, and consistency.

## 27. Reproducible Builds and Artifact Provenance

An artifact should be traceable back to:
- Commit SHA.
- Service version.
- Java/Gradle/Maven version.
- Spring Boot/plugin version.
- Dependency locks/BOM.
- Build environment/base image.
- Test results and scan results.
- Build timestamp/provenance per regulations.

The goal is that when production runs catalog-service:1.8.0, the team can pinpoint the exact source and dependencies that produced it.

Do not rebuild an artifact after testing and deploy a different file with the same tag. Pipelines should promote the exact same artifact across environments, using immutable digests and storing appropriate metadata.

## 28. CI Example for a Service in GitHub Actions

A condensed workflow example for the Catalog repository:

~~~yaml
name: catalog-service-ci

on:
  pull_request:
    paths:
      - 'catalog-service/**'
      - '.github/workflows/catalog-service-ci.yml'
  push:
    branches: [main]
    paths:
      - 'catalog-service/**'
      - '.github/workflows/catalog-service-ci.yml'

jobs:
  verify:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: catalog-service
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Verify
        run: ./gradlew clean check bootJar
~~~

This is a structural workflow example; adjust runners, action versions, wrappers, and paths to the real repository. If build.gradle sits at the root of a standalone repository, working-directory catalog-service is not needed.

In a monorepo, path filters must include shared build convention files, shared libraries, and contracts that Catalog uses. Otherwise, a change to a shared dependency might fail to trigger Catalog's pipeline.

### Pull Requests and the Main Branch

- PR: compile, unit, contract, static analysis, and change checks.
- Main: build immutable versioned artifact, scan, and publish per policy.
- Release: promote the published artifact to target environments.
- Deploy: rollout/canary, smoke tests, and SLO monitoring.

Deploying to production on every main change is not mandatory. Release policies may require approvals or deployment windows; yet the service's build/test pipeline can remain independent.

## 29. Quality Controls and Dependency Security

Each build pipeline should consider:
- Static analysis and formatting.
- Unit/integration tests.
- Dependency vulnerability scanning.
- License policies.
- Secret scanning.
- Container image scanning.
- SBOM generation.
- Artifact signing/provenance if required.
- Base image and JDK support checks.
- Checks for unmaintained dependencies.

Do not let an unrelated service's vulnerability scan failure block every build unless policy requires it; however, when a root/base image/shared library is impacted, fan out checks to real consumers.

Dependency updates should be categorized:
- Security critical: handle per security SLA.
- Compatible patch/minor: can auto-create PRs and run tests.
- Major/breaking: requires migration review.
- Runtime/JDK upgrades: check behavior, memory, GC, and performance.

## 30. Independent Builds and Independent Deployment in Kubernetes

After creating separate images, each service has its own Deployment/Service:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-service
  template:
    metadata:
      labels:
        app: catalog-service
    spec:
      containers:
        - name: catalog
          image: registry.example.com/catalog-service:1.8.0
          ports:
            - containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: production
~~~

This example only illustrates Deployment structure. Production requires adding resources, probes, service accounts, security contexts, secret/config management, rollout strategies, image digests, and appropriate policies.

Each service has its own deploy pipeline, allowing Catalog to deploy without rolling out Order. However, if Catalog makes a breaking contract change, producer/consumer deployment order must still be coordinated for runtime compatibility.

### Independent Build Does Not Eliminate Runtime Dependencies

Catalog can build without Order, yet at runtime it still calls Pricing or Search. When a dependency is down, Catalog may degrade functionality or return errors per contract. Independent builds do not mean a service has no runtime dependencies.

## 31. Safe Releases and Database Migrations

An independent build can produce a new artifact while the database schema is still used by an old version. Therefore, migrations must remain compatible across the rollout window.

Example renaming product_name to display_name:
1. Add the display_name column.
2. Migrate/backfill data.
3. New app version writes both or reads with fallback per rules.
4. Roll out all new pods.
5. Verify data and consumers.
6. Stop reading the old column.
7. Drop the old column in a subsequent release.

If the column is dropped in the very first deployment, old pods may fail during rolling updates or rollbacks. Even a service with its own build pipeline needs a schema compatibility plan across multiple runtime versions.

## 32. Verifying Build Independence via the Dependency Graph

Signs a build is not yet independent:
- Building Catalog automatically triggers Order's compile task.
- Catalog compiles via source paths pointing to another repository.
- CI must check out every repo just to build Catalog's JAR.
- Catalog tests require the entire staging environment to be up.
- A shared module contains business implementations of multiple services.
- Dependency versions use uncontrolled latest or snapshots.
- A root plugin change forces rebuilding everything without impact analysis.
- Catalog artifacts cannot be reproduced from a commit and stored dependencies.

You can inspect Gradle's task graph with an appropriate dry-run, or Maven's reactor build plan. The goal is to know **which projects/tasks are genuinely required**, without building everything to verify one service.

Do not equate skipped tasks with non-existent dependencies: a root build may still configure projects, plugins, or conventions even if task execution covers only one service. If configuration time becomes a bottleneck, optimize build logic separately.

## 33. Organizing Tests for Both Independence and Integration Protection

| Test Type | When Run | Dependencies |
| --- | --- | --- |
| Unit test | Every PR | No other services needed |
| Spring slice/component test | Every PR or per module | Only required context |
| DB integration test | PR/release | DB container or test environment |
| Contract test | PR and provider release | Contract artifacts/registry |
| Consumer verification | Provider CI | Currently supported consumer contracts |
| End-to-end | Nightly/release gate by risk | Group of integrated services |
| Smoke test | After deploy | Real artifact/runtime |
| Performance test | Before major releases or periodically | Representative workload and dependencies |

An oversized E2E suite can force every service's pipeline to wait on the whole system. Splitting tests by scope gives fast feedback without neglecting contracts and critical business journeys.

## 34. Managing Test Data and Local Dependencies

A service built and tested separately needs independent test data:
- Fixtures/factories generating meaningful data.
- Test databases reset or using appropriate transaction rollbacks.
- No reliance on manual records in staging.
- No production credentials.
- No sharing mutable test accounts across parallel pipelines.
- Dynamic container/port allocation for concurrent tests.
- Clear test cleanup and timeouts.

If a Catalog test fails because Order data in staging was modified by another team, the pipeline is not truly isolated. Creating dedicated test environments or Testcontainers for dependencies owned by Catalog yields more stable results.

## 35. Anti-Patterns to Avoid

**A giant root build.gradle containing logic for all services.** Small changes slow down and complicate every build. Use convention plugins and per-module configs.

**Services depending on another service's source.** Reduces build autonomy and leaks implementation boundaries. Use versioned contract/client artifacts.

**A shared library containing the entire system's domain model.** Forces every team to update together. Keep libraries small and stable.

**Using latest/snapshot in release builds.** The same commit can yield different artifacts at different times. Pin dependencies.

**CI running the entire monorepo for every PR.** Slows feedback and increases cost. Use path/dependency impact analysis while still fanning out on shared root changes.

**CI building JARs without running tests.** Artifacts compile but may fail behavior or contract checks. Use risk-appropriate test gates.

**Independent builds yet always deploying together.** Pipelines are split, yet release coupling remains. Monitor dependencies and compatibility.

**Rebuilding images per environment.** Dev/test artifacts cease to match production artifacts. Promote the same artifact/digest and externalize config.

**Putting secrets in application.yml or images.** Increases leak risk and forces rebuilds on rotation. Use secret management.

**Running uncontrolled database migrations on startup.** Multiple replicas can contend for locks or long migrations can cause downtime. Use migration jobs/locks and release plans.

**Testing all dependencies via shared staging.** Pipelines depend on external environment health. Use isolated unit/component/integration tests and selective E2E.

**Splitting repositories while casually sharing databases/schemas.** Independent builds remain data-coupled. Establish clear contracts and data ownership.

**Not pinning JDK/Gradle/Maven.** Developers and CI get divergent results. Use wrappers and toolchains.

**Using a passing root task as proof each service is independent.** Run specific target tasks and inspect the dependency graph.

## 36. Checklist for Creating a Spring Boot Application with an Independent Build

- [ ] The service has a clear repository or module boundary and a specific owner.
- [ ] It has its own application entry point.
- [ ] It has Gradle/Maven build files and a committed wrapper.
- [ ] Java toolchain/runtime version is defined.
- [ ] Dependencies are pinned or managed via BOM/version catalog.
- [ ] The build requires only the service's own source and real artifact dependencies.
- [ ] Shared libraries are small, versioned, and have compatibility policies.
- [ ] No implementations or database entities are imported from other services.
- [ ] Runtime configuration is externalized; no secrets are packaged.
- [ ] Database migrations belong to the owning service and have a rolling compatibility strategy.
- [ ] API/event contracts are versioned and tested.
- [ ] Unit, integration, and contract tests run within the service's scope.
- [ ] CI builds/tests/packages independently according to path/dependency graphs.
- [ ] JAR/image artifacts have clear versions and provenance.
- [ ] Images run non-root with appropriate health probes and resource limits.
- [ ] The exact same artifact is promoted across environments.
- [ ] Dedicated smoke tests, monitoring, and rollback exist.
- [ ] Builds are reproducible from commit and pinned dependencies.
- [ ] Runbooks and production owners are defined.
- [ ] Confirmed that independent builds do not mean ignoring runtime contracts.

## 37. Practical Exercise

An e-commerce platform has three Spring Boot applications: Catalog, Order, and Payment. Currently they reside in a Gradle monorepo; the root build has a shared common module containing DTOs, JPA entities, and utilities. CI runs the entire build whenever any file changes. Catalog needs frequent releases; Order and Payment have slower release cadences. All three share one database schema.

Design:
1. A new monorepo structure so each service has separate build tasks.
2. Which parts of common should become contract artifacts or small libraries, and which must belong to owning services.
3. Gradle tasks to build/test/bootJar Catalog separately.
4. How to manage Java toolchains, Spring Boot BOM, and plugin versions.
5. CI path/dependency filters when Catalog or shared conventions change.
6. How to produce immutable artifacts/images and promote them across environments.
7. A roadmap to decouple database ownership without disrupting Order/Payment.
8. Contract tests ensuring newly deployed Catalog remains compatible with old consumers.
9. A Testcontainers and E2E strategy keeping builds fast while still verifying integration.
10. Metrics demonstrating build autonomy: CI duration, task graph, dependency wait times, build failures, and release frequency.

Clearly distinguish between building Catalog separately and being able to deploy Catalog separately. Because the three services still share a database schema and migrations, specify the next steps to reduce runtime/data coupling.

## Conclusion

Creating Spring Boot applications with independent build pipelines enables each team to get fast feedback, control dependencies, and produce isolated artifacts. This can be achieved with either multi-repo or monorepo setups; the deciding factor is having clear boundaries around build graphs, contracts, and ownership. Gradle/Maven wrappers, Java toolchains, BOMs, versioned shared libraries, layered tests, and per-service CI form the foundation for reproducible builds.

To carry those benefits into production, continue managing API/event compatibility, database migrations, runtime configuration, image provenance, observability, and rollbacks. An application that builds independently is an important step; true independent deployment is only achieved when services can coexist across multiple versions without synchronized releases.