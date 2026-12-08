# Packaging and Proving a Service Is Independently Deployable

## 1. Objectives

In a microservices architecture, a service is truly independent only when its owning team can **build, test, package, deploy, observe, and roll back versions of that service without releasing the entire system in lockstep**.

Packaging creates a reproducible, deliverable deployment unit—typically an executable JAR or container image. Proving independent deployability requires far more than producing a JAR file: there must be evidence that the artifact runs in the target environment, configuration and data belong to the service's ownership boundary, integration contracts remain compatible, the pipeline deploys only this service, and new versions can be safely rolled out or rolled back.

After this lesson, you can:

- Distinguish a build artifact from a deployable artifact.
- Package a Spring Boot application as a JAR and a container image.
- Separate environment configuration, secrets, and dependencies from the image.
- Design tests that uncover deployment coupling between services.
- Build proof of independent deployability using contract tests, integration tests, smoke tests, and deployment evidence.
- Establish a release, monitoring, and rollback process for one service without forcing other services to release simultaneously.

## 2. What Does Independent Deployability Mean?

A microservice is independently deployable when a new version of it can be released to production without requiring simultaneous changes or restarts to other services. Other services can continue running their existing versions throughout the deployment.

This does not mean the service has zero runtime dependencies. A service may still call APIs, emit messages, access its own database, or rely on shared infrastructure. The core point is that **changes and releases to this service impose no synchronized release requirement outside its own ownership boundary**.

### 2.1. Necessary Conditions

| Aspect | Sign of Independent Deployability |
|---|---|
| Build | Can build and test from the service's repository or module without building the entire system |
| Artifact | Produces an artifact with a deterministic version, checksum, or image digest |
| Runtime | Starts from environment configuration without hardcoded secret config files inside the artifact |
| Data ownership | Owns its schema/data; schema changes do not force other services to update simultaneously |
| APIs and events | Contracts are versioned or backward-compatible; existing consumers keep working during transitions |
| Deployment | Pipeline can release this service alone without requiring a synchronized release train |
| Health and rollback | Provides health checks, error observability, and a prior version for rollback |

A separate container image alone does not prove independent deployability. If deploying that image still requires halting the entire system, updating a shared database in a way that breaks old consumers, or releasing multiple services together, deployment boundaries are not yet independent.

### 2.2. Distinguishing Three Concepts

- **Buildable:** source code compiles and produces an artifact.
- **Runnable:** the artifact boots when supplied with the right runtime, configuration, and dependencies.
- **Independently deployable:** the artifact can be released on its own while existing consumers and peer services continue operating on their current versions.

Verification must pass through all three levels, especially the third.

## 3. Preparing a Spring Boot Application

This example uses a service named `orders-service`, running Java 21 and Spring Boot 3.x. Adjust package names, plugin versions, and dependencies to your project's actual baseline; do not upgrade platform baselines just to match an example.

Minimal source layout:

```text
orders-service/
├── src/
│   ├── main/
│   │   ├── java/com/example/orders/
│   │   │   ├── OrdersApplication.java
│   │   │   ├── api/
│   │   │   ├── application/
│   │   │   ├── domain/
│   │   │   └── infrastructure/
│   │   └── resources/
│   │       └── application.yml
│   └── test/
│       └── java/com/example/orders/
├── Dockerfile
├── .dockerignore
├── pom.xml
└── README.md
```

What matters is not exact package names, but that the service artifact has clear boundaries: controllers/APIs, use cases, domain, and infrastructure adapters belong to one release unit. Avoid letting a service's build pull unreleased source code from another service's repository.

## 4. Packaging Spring Boot as an Executable JAR

The Spring Boot Maven Plugin packages the application and required dependencies into an executable JAR.

Example plugin configuration in `pom.xml`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

With the Maven Wrapper committed to the repository, build via:

```bash
./mvnw clean verify
```

On Windows:

```powershell
.\mvnw.cmd clean verify
```

After building, inspect the artifact in `target/`:

```bash
ls -lh target/
java -jar target/orders-service-0.0.1-SNAPSHOT.jar
```

If the application requires profiles or configuration, pass them via environment variables or runtime arguments. Never put passwords, tokens, or private keys into commands captured in CI logs.

### 4.1. Builds Must Be Reproducible

To support reliable releases and rollbacks:

1. Pin JDK, Maven plugin, and key dependency versions.
2. Commit the Maven Wrapper or Gradle Wrapper with appropriate checksum verification.
3. Use lockfiles/dependency constraints where the build ecosystem supports them.
4. Do not depend on undeclared files outside the repository.
5. Record commit SHA, build number, build timestamp, and artifact version.
6. Store test results alongside the exact artifact built in that run.

Do not rebuild from source per environment and assume resulting artifacts are identical. Best practice is **build once, promote the exact same artifact** across environments; only runtime configuration changes.

## 5. Keeping Runtime Configuration Out of Artifacts

A service can deploy to local, staging, and production using the exact same image when environment config is injected at runtime.

Example `application.yml`:

```yaml
server:
  port: ${SERVER_PORT:8080}

spring:
  application:
    name: orders-service
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
```

Variables `DB_URL`, `DB_USERNAME`, and `DB_PASSWORD` come from the target environment's secret/configuration store. Never commit production values to the repository and never bake secrets into Docker images.

Principles:

- Images contain code and runtime dependencies, never secrets.
- Non-sensitive configs can pass through environment variables or a config service.
- Secrets must be managed via a secret manager or platform secret mechanism.
- Never package a special profile containing real passwords inside the JAR.
- Logs must never print passwords, access tokens, or connection strings containing credentials.

## 6. Packaging as a Docker Image

Container images standardize the runtime and produce a deliverable unit that can be tagged, pushed to a registry, deployed, and rolled back.

### 6.1. Multi-Stage Dockerfile

Example Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace

COPY .mvn/ .mvn/
COPY mvnw pom.xml ./
RUN chmod +x mvnw
RUN ./mvnw -B dependency:go-offline

COPY src ./src
RUN ./mvnw -B clean package -DskipTests

FROM eclipse-temurin:21-jre
WORKDIR /app

RUN useradd --system --uid 10001 appuser
COPY --from=build /workspace/target/orders-service-0.0.1-SNAPSHOT.jar /app/app.jar

USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

In a real pipeline, do not skip tests as in the image build example unless tests already ran in an earlier stage. You can run `./mvnw clean verify` first and then build the image directly from the verified artifact. Ensure the final image holds the exact tested artifact rather than rebuilding a different JAR inside the Docker stage.

For production, pin base images by explicit version and consider digests to fix image contents precisely. Update base images through security patch workflows; never use `latest` as a release identifier.

### 6.2. Excluding Unnecessary Files

Example `.dockerignore`:

```text
.git
.idea
.vscode
target/
*.log
.env
.env.*
secrets/
```

If your build packages a prebuilt artifact from `target/`, align your build workflow and `.dockerignore` accordingly. Never let secret files enter the build context.

### 6.3. Building and Running the Image

```bash
docker build -t orders-service:1.4.0 .
docker run --rm -p 8080:8080 \
  -e DB_URL='jdbc:postgresql://host.docker.internal:5432/orders' \
  -e DB_USERNAME='orders_app' \
  -e DB_PASSWORD='local-only-secret' \
  orders-service:1.4.0
```

Credentials above are strictly for local illustration. Never use placeholder or sample passwords in production.

Inspect the image:

```bash
docker image inspect orders-service:1.4.0
docker image ls orders-service
```

When pushing to a registry, tag by release version and optionally add a commit SHA tag:

```bash
docker tag orders-service:1.4.0 registry.example.com/team/orders-service:1.4.0
docker push registry.example.com/team/orders-service:1.4.0
```

In production deployment manifests, prefer referencing images by digest rather than relying solely on mutable tags.

## 7. Health Checks and Operability

A service is not ready merely because the Java process started. Deployment platforms must distinguish:

- **Liveness:** is the application alive or wedged in an unrecoverable state?
- **Readiness:** is the application ready to serve traffic?
- **Startup:** does the application have enough startup headroom before liveness checks begin?

Spring Boot Actuator supports health endpoints and Kubernetes probes. Example configuration:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
```

Common endpoints:

- `/actuator/health`
- `/actuator/health/liveness`
- `/actuator/health/readiness`

Expose only endpoints matching security policies. Never expose all Actuator endpoints to the public internet. Readiness can depend on the database or mandatory request-serving dependencies; liveness should not fail simply because a downstream system temporarily slows down, if doing so causes the platform to restart pods repeatedly.

An independently deployable service needs at minimum:

- Structured logs carrying correlation/trace IDs for cross-service requests.
- Metrics for request rates, error rates, latency, and resource usage.
- Health/readiness endpoints.
- Appropriate timeouts, bounded retries, and circuit breakers on network calls.
- Version/build metadata in logs or an info endpoint to identify running versions.

## 8. Preserving Data Boundaries to Avoid Synchronized Releases

Shared databases whose tables are freely read and written by multiple services are one of the most common reasons microservices cannot deploy independently.

### 8.1. Services Own Their Data

`orders-service` should own order data and schema evolution rules for that data. Other services should not write directly to orders' internal tables; when they need data, use published APIs or events.

Services may share a physical database cluster, provided logical ownership, schemas, migrations, and access permissions remain isolated. Physically separating databases alone will not guarantee independence if services still change together.

### 8.2. Backward-Compatible Migrations

Never deploy a migration breaking existing consumers in the same release step. Follow expand-and-contract:

1. **Expand:** add new columns or tables in a way existing running versions tolerate.
2. **Dual compatibility:** applications read/write both old and new structures during transition when needed.
3. **Migrate:** backfill data and shift logic incrementally to the new structure.
4. **Switch:** confirm running versions no longer depend on the old structure.
5. **Contract:** drop old columns/tables in a later release once no consumers remain.

Migrations must be versioned, reviewed, and executed under control. Rolling back application binaries does not automatically roll back databases; applied migrations need separate compatibility and data recovery strategies.

## 9. Keeping APIs and Events Compatible Across Versions

A service deploys independently only if existing consumers continue working when the provider upgrades.

### 9.1. Safe API Changes

Generally lower-risk changes:

- Adding optional response fields old consumers ignore.
- Adding new endpoints.
- Adding defaults or new behaviors that preserve old semantics.
- Relaxing limits without breaking existing clients.

Potentially breaking changes:

- Removing or renaming fields relied on by consumers.
- Changing field data types or meanings.
- Making an optional field required.
- Changing semantics, error codes, or authorization rules.
- Altering message ordering/meaning consumers depend on.

For breaking changes, use versioning and transition periods: publish the new contract, let consumers migrate, monitor old traffic, and only then retire the old contract.

### 9.2. Event Schemas

Events need clear names and schemas, such as `OrderCreated`. When adding fields, prefer optional fields with defaults or compatible handling. Never assume all consumers upgrade simultaneously; older messages can still sit in queues after producers release.

Consumers must handle events idempotently when delivery can repeat. Schema versioning and CI compatibility checks catch breaking changes before deployment.

## 10. Testing to Prove a Service Can Release Independently

No single test tier proves independent deployability. Combine testing layers.

| Test Type | Question Answered |
|---|---|
| Unit test | Are domain/use-case rules correct? |
| Spring slice test | Do controllers, repositories, or Spring configs behave properly in narrow scope? |
| Integration test | Does the service work properly with real/mocked databases, brokers, or adapters? |
| Contract test | Do current consumers stay compatible with the provider's APIs/events? |
| Migration test | Does the new schema upgrade cleanly without breaking running versions? |
| Container test | Does the image boot, read configuration, and expose health endpoints properly? |
| Smoke test | Post-deploy, do critical endpoints respond properly? |
| Rollback test | Can we revert to the prior artifact without losing data compatibility? |

### 10.1. Integration Tests with Testcontainers

Testcontainers verifies the service against real containerized dependencies rather than mocks alone. For PostgreSQL, tests verify migrations, repository queries, and transaction behavior.

Principles:

- Start dedicated databases/containers for tests.
- Run migrations just like production pipelines.
- Verify critical queries and constraints.
- Clean up test data or use isolated databases.
- Never let tests depend on production databases or shared staging data.

### 10.2. Consumer-Driven Contract Tests

Contract tests let providers evolve without forcing simultaneous consumer releases. Consumers specify the API/event subsets they actually rely on; provider pipelines verify the new version still satisfies those contracts.

Contract tests do not replace integration tests or end-to-end tests. They focus on communication boundaries and catch breaking changes early.

## 11. Independent CI/CD Pipeline for One Service

The pipeline for `orders-service` should trigger on changes to this repository/service and release only its artifact.

Reference pipeline:

```text
Commit / Pull Request
        |
        v
Compile + Static Analysis
        |
        v
Unit + Integration + Contract Tests
        |
        v
Build Executable JAR
        |
        v
Build Container Image
        |
        v
Scan Dependencies / Image + Generate SBOM
        |
        v
Push Versioned Image to Registry
        |
        v
Deploy to Staging
        |
        v
Smoke Test + Health Verification
        |
        v
Approval / Progressive Production Rollout
        |
        v
Monitor + Record Release Evidence
```

The pipeline must ensure:

1. Build and deploy only the selected service without forcing all microservices into one release.
2. Run tests and contract verification before publishing.
3. Tag artifacts with unique versions or commit SHAs.
4. Store image digests and SBOMs for provenance.
5. Promote the exact same image through staging and production.
6. Inject environment-specific configuration/secrets at deployment time.
7. Wait for readiness and smoke tests before shifting traffic.
8. Record deployment events, required approvals, and post-deploy outcomes.

If current pipelines still build an entire monolithic repository or force every service onto a single release train, split pipelines along service boundaries or create distinct deployment units before claiming independent deployability.

## 12. Safe Deployment Strategies

Use rolling deployments, canary, or blue-green depending on platform capabilities. Whichever you choose, define concrete halt and rollback criteria.

### 12.1. Rolling Deployment

Gradually replaces old instances with new ones. Readiness probes ensure new instances receive traffic only once ready. Verify compatibility between old and new versions while both run simultaneously.

### 12.2. Canary Deployment

Routes a small slice of traffic to the new version while monitoring error rates, latency, and business metrics before scaling up. If thresholds breach, halt the rollout and route traffic back to the stable version.

### 12.3. Blue-Green Deployment

Runs two parallel environments/versions, verifies green, and switches traffic from blue to green. Requires managing sessions, data compatibility, and resource overhead.

### 12.4. Rollback

Roll back applications by redeploying a known-stable image digest rather than hastily rebuilding old source. Before rolling back, verify schema/data changes remain compatible with the older version.

A rollback plan must specify:

- Target rollback version/image digest.
- Error thresholds or conditions triggering rollback.
- Who or which automation has authority to halt the rollout.
- How traffic restores and readiness is re-verified.
- How applied migrations are handled.
- Post-rollback verification evidence: health, error rates, latency, and critical business flows.

## 13. Evidence Required to Prove Independent Deployability

Claiming "our services deploy independently" requires verifiable evidence, not merely a green CI run.

| Evidence Category | Content to Record |
|---|---|
| Source | Repository, commit SHA, branch/tag, version |
| Build | JDK/build tool versions, build ID, build result |
| Artifact | JAR checksum, image tag, and immutable digest |
| Supply chain | Dependency/image scans, SBOM, base image provenance |
| Tests | Unit, integration, contract, migration, and smoke test outcomes |
| Compatibility | Contract versions, consumer compatibility outcomes, schema migration plans |
| Deployment | Service name, environment, deployment ID, image digest, timestamp |
| Runtime | Readiness/liveness, logs, metrics, traces, and post-rollout error rates |
| Recovery | Rollback version, actions taken, and verification outcomes |

Minimal release record example:

```text
Service: orders-service
Release: 1.4.0
Commit: <git-sha>
Artifact: registry.example.com/team/orders-service@sha256:<digest>
Build: <ci-build-id>
Tests: unit=PASS, integration=PASS, contract=PASS
Migration: compatible-expand
Environment: staging
Deployment: <deployment-id>
Smoke test: PASS
Rollback target: <previous-image-digest>
```

Values in angle brackets are placeholders to populate with actual pipeline data. Never mark a release record PASS without matching executed tests or deployment outcomes.

## 14. End-to-End Practical Procedure

Use this checklist for a trial independent release:

1. Confirm the service has a clear repository/module and owner.
2. Run `./mvnw clean verify`; record test results.
3. Build the executable JAR and verify it starts with `java -jar`.
4. Build the container image from the verified artifact.
5. Run the image using external environment config, with zero embedded secrets.
6. Verify health/readiness endpoints and startup logs.
7. Run integration tests against matching databases/brokers.
8. Run contract tests against active consumer contracts.
9. Verify migrations stay compatible with the running older version during rollout.
10. Push the versioned image and record its digest.
11. Deploy only this service to staging without releasing peer services.
12. Run smoke tests and monitor error rates and latency.
13. Verify ability to halt rollout and revert to the previous image.
14. Store the release record alongside artifact, test results, and deployment evidence.

Only when these steps succeed without synchronizing peer service releases is there solid proof the service has demonstrated independent deployability within the tested scope.

## 15. Common Pitfalls

### Packaging a JAR That Fails Outside the Developer Machine

Usually caused by local configurations, files, or dependencies pulled from a developer's workstation. Fix with reproducible builds, externalized runtime configuration, and container testing in production-like environments.

### Images Containing Secrets or Production Configs

Creates credential leak risks and forces rebuilding images for every environment. Move secrets to a secret manager and configuration to runtime injection.

### Services Sharing a Database via Internal Table Coupling

One migration breaks multiple services and forces simultaneous releases. Establish data ownership, API/event contracts, and expand-contract migrations.

### Breaking API or Event Schemas

A new provider release breaks older unchanged consumers. Gate contracts in CI, version breaking changes, and maintain transition compatibility windows.

### Rebuilding Images Per Environment

Environments end up running different binaries despite identical version tags. Build once, record the digest, and promote that exact artifact.

### No Practical Rollback Path

New versions deploy yet cannot revert because schemas broke backward compatibility or old artifacts vanished. Retain immutable artifacts and design multi-version-compatible migrations.

### Checking Process Liveness Without Checking Readiness

A running container does not mean the service can handle requests. Use readiness/liveness properly alongside post-deploy smoke tests.

## 16. Completion Checklist

- [ ] Service has its own build pipeline.
- [ ] Executable JAR builds and runs.
- [ ] Container image is versioned and identified by digest.
- [ ] Image contains no secrets or hardcoded environment configuration.
- [ ] Runtime configuration is supplied by the target environment.
- [ ] Health, readiness, and liveness function accurately.
- [ ] Unit and integration tests run independently.
- [ ] Contract tests verify existing consumers remain compatible.
- [ ] Database migrations do not force other services to release simultaneously.
- [ ] Pipeline can deploy the service without releasing the entire system.
- [ ] The exact same artifact is promoted across environments.
- [ ] Smoke tests and post-deploy monitoring criteria exist.
- [ ] Previous artifact/version and a viable rollback procedure exist.
- [ ] Release evidence is traceable from commit to deployment.

## 17. Conclusion

Packaging creates a deployable artifact; independent deployability is a property of the entire service boundary, data ownership, communication contracts, and operational process. With Java and Spring, executable JARs and Docker images form the technical foundation, yet the decisive proof is that a service can be built, tested, promoted, deployed, monitored, and rolled back on its own while consumers and peer services keep running undisturbed.

A microservice is truly independent only when its changes move through an isolated, controlled, and auditable release lifecycle—not merely when it runs in its own container.