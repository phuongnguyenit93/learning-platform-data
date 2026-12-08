# Separating Application Configuration from Source Code and Release Artifacts

> **Context:** Software Design Architecture → System Architecture → Microservices → Configuration and Secrets. The goal of this document is to design configuration management so that a single application build can run across multiple environments, each receiving appropriate values at deployment or startup time, while sensitive information is protected separately.

## 1. Problem: Why Does Coupling Configuration to Source Code Cause Risk?

A microservice often depends on values that vary by environment: URLs of other services, database connections, timeouts, maximum connection counts, feature flags, file storage locations, broker addresses, log levels, rate limits, and authentication credentials.

When values are hardcoded in Java code, placed directly into configuration files packaged inside the JAR, or used to build a separate image per environment, engineering teams face the following problems:

1. **Every configuration change requires modifying code or rebuilding:** slows down deployment and makes it difficult to distinguish configuration errors from business logic bugs.
2. **No consistency guarantee across environments:** images for staging and production may be built at different times or with different dependencies.
3. **Secret leakage:** passwords, tokens, or private keys may end up in Git, artifact registries, build logs, Docker layers, and backup files.
4. **Hard-to-control rollbacks:** restoring an older image can accidentally pull back old environment configuration, or the configuration baked into the image may no longer be valid.
5. **Complex operational scaling:** each region, tenant, deployment, or environment creates yet another build variant that is difficult to govern.
6. **Difficult to test the deployment path:** the build running in tests does not truly match what is deployed to production.

**Design principle:** Source code describes *what the application does*; the release artifact packages *which program will run*; deployment configuration describes *how that program runs in a specific environment*.

In a practice aligned with the Config principle of the Twelve-Factor App, values that vary between deployments are injected from outside the application. **One immutable artifact can be deployed multiple times with different configurations**, provided it remains compatible in schema and dependencies.

## 2. Distinguishing Code, Configuration, Secrets, and Business Data

| Category | Examples | Where Should It Live? |
| --- | --- | --- |
| Business logic | Order validation rules, fee calculation logic | Source code, version control, artifact |
| Design constants | Protocol field names, internal status codes | Source code, unless genuinely an operational parameter |
| Non-sensitive configuration | Internal URLs, timeouts, pool size, log level | Deployment config, environment, ConfigMap, or config service |
| Secrets | DB password, API token, private key, JWT signing credentials | Secret manager or secret management platform; scoped per workload |
| Behavioral flags | Enable new checkout, rollout percentage | Feature-flag/config service, with access control and audit history |
| Business data | Product prices, orders, customer-specific policies | Database or business service with clear ownership |
| Code-level, environment-independent config | Default mappings, serializer structure | Can remain in source if it does not vary by deployment |

Not every line in `application.yml` is "wrong." A file in source control can contain **configuration structure, keys, safe defaults, and placeholders**; what must be avoided is hardcoding production URLs, accounts, real quotas, or environment-specific secrets inside the release package.

Special care is needed to distinguish:

- **Config** is typically readable by authorized operations staff; a **secret** requires separate access policies, encryption, rotation, leak detection, and revocation.
- **Deployment config** affects an entire instance or group of instances; **business data** is modified by business operations at runtime with different validation and auditing.
- **Feature flags** alter behavior at runtime and usually require rollout/kill switches; they should not be treated as a permanent mechanism for every logic change.
- **Build-time values** are baked into the artifact; **runtime values** are supplied when creating or starting the process; changing a runtime value does not necessarily take effect immediately if the application only reads it at startup.

## 3. Architectural Goals to Achieve

A well-designed configuration separation should satisfy the following properties:

1. **Build once, deploy many:** use the same JAR/container image digest for development, staging, and production when the software is compatible.
2. **Promotable artifact:** test an image in staging and then promote that exact digest to production without rebuilding with a new set of environment variables.
3. **Configuration available at runtime:** deployment manifests, the orchestrator, the environment, or a config service provides the values.
4. **Isolated secrets:** secrets are absent from plaintext Git, artifacts, public manifests, Dockerfiles, CI logs, or access URLs.
5. **Validation before serving traffic:** missing or invalid configuration causes the service to fail fast with messages that strip sensitive data.
6. **Ownership and history:** know who changed which configuration, when, in which environment, and under which version.
7. **Reproducible deployments and rollbacks:** record the artifact digest, configuration version, secret version/alias, and verification results.
8. **Observable without leaking information:** know that configuration was loaded and verify behavior without logging secrets.
9. **Bounded blast radius:** a misconfiguration in one service or tenant does not take down all microservices.
10. **No extended downtime during secret rotation:** support credential transition windows and connection management.

These goals do not require every project to deploy a config server. For small services, environment variables provided by the deployment platform and the platform's secret manager may be sufficient.

## 4. The Three-Layer Model

~~~text
                    SOURCE CODE
                 Java + tests + schema
                         |
                  build / unit test
                         v
             IMMUTABLE RELEASE ARTIFACT
             JAR or OCI image + digest
                         |
                 deploy same digest
          +--------------+--------------+
          |              |              |
          v              v              v
       DEV             STAGING         PROD
    Config DEV      Config STG      Config PROD
    Secrets DEV     Secrets STG     Secrets PROD
          |              |              |
          +--------------+--------------+
                         v
               APP LOADS RUNTIME CONFIG
                 parse -> validate
                         |
                         v
                  READY -> TRAFFIC
~~~

**Layer 1 — Source & build:** contains logic, unit tests, declarations of required properties, type constraints, and safe defaults. CI runs the build once to produce the JAR/image.

**Layer 2 — Artifact:** the image is identified by an immutable digest (for example, the image's `sha256`). The artifact contains the runtime, binary, and resources needed to execute, but no production credentials or hardcoded addresses.

**Layer 3 — Deployment:** deployment specifies the artifact digest, resource limits, non-sensitive values, secret sources, network configuration, identity, and policies. Startup sequence: fetch configuration → parse/validate → connect using the appropriate strategy → advertise readiness → accept traffic.

It is essential to recognize that **configuration is also part of the release state**. Knowing only the Git commit of the code is not enough to reproduce a production incident state. Record the config revision or checksum alongside the image digest, without recording secret values.

## 5. Designing the Configuration Contract Before Deployment

Instead of scattering environment-variable reads across every class, define a **configuration contract** covering key name, type, purpose, scope, whether it is required, default, sensitivity level, and owner.

Example for an order-processing service:

| Configuration Key | Type | Required | Scope | Policy |
| --- | --- | --- | --- | --- |
| PAYMENTS_ENDPOINT | HTTPS URL | Yes | Per environment | Non-sensitive, validate scheme/host |
| PAYMENTS_TIMEOUT | Duration | May have default | Per environment | Must be positive and within request deadline |
| DB_JDBC_URL | JDBC URL | Yes | Per environment | Do not embed password in URL |
| DB_USERNAME | String | Yes | Per workload | Often treated as protected info per policy |
| DB_PASSWORD | Secret | Yes | Per workload | Retrieved from secret manager/runtime |
| ORDER_WORKERS | Integer | May default | Per deployment | Bounded by DB pool and CPU |
| ENABLE_NEW_CHECKOUT | Boolean | May default false | Per rollout | Must have owner and removal plan |
| LOG_LEVEL | Enum | May default INFO | Per instance | Disallow unrestricted debug in PROD |

**Do not create environment-specific variables via key names**, such as `PAYMENTS_URL_DEV` / `PAYMENTS_URL_PROD` in the same program with `if-else` logic selecting the environment. Use **a single key `PAYMENTS_ENDPOINT`**, and let the deployment platform supply the appropriate value for the current environment.

Practical naming rules:

- Favor consistency and traceability: `SERVICE__SECTION__KEY` or the framework's `ENV_VAR_NAME` convention.
- Specify units explicitly: `REQUEST_TIMEOUT_MS`, `RETENTION_DAYS`; or use a standard `Duration` format such as `500ms`/`2s` and parse uniformly.
- Avoid ambiguous names like `ENABLED`, `HOST`, or `SIZE` when multiple dependencies exist.
- Declare scope: application-wide, per-region, per-tenant, per-request. These scopes have different lifecycles and security requirements.
- Define compatibility when renaming or deleting keys; avoid abrupt renames that break replicas still running an older version.

## 6. Common Configuration Delivery Channels

| Channel | Advantages | Limitations / Caveats | Best Fit |
| --- | --- | --- | --- |
| Environment variables | Simple; supported by most runtimes | Changes usually require restart; easily exposed if full env is dumped | Small/medium config, 12-factor |
| CLI arguments | Explicit at launch time | Can appear in process lists and logs; hard to manage many parameters | Non-sensitive parameters, admin commands |
| Volume-mounted files | Good for PEM/certs and structured config | Requires reload policy, mount permissions, and file permissions | TLS, large files, K8s config volumes |
| Kubernetes ConfigMap | Manages non-sensitive values per namespace | Not a secret store; env vars do not auto-update in running processes | Apps on Kubernetes |
| Kubernetes Secret | Pod-integrated; mountable or via env | Secret data is base64-encoded; needs encryption at rest, RBAC, backup protection | Runtime secrets on K8s |
| Dedicated secret manager | Auditing, identity-based access, rotation, versioning | Introduces network dependency, SDK, quotas, bootstrap | Critical credentials, multi-environment |
| Centralized config service | Shared configuration, versioning, sometimes watch/reload | Adds dependency, consistency concerns, and failure modes | Many microservices, dynamic config |
| Feature flag service | Cohort targeting, rollout, kill switch | Has latency/consistency concerns; stale flags easily accumulate | Controlled behavioral changes |

No single channel fits everything. A system might use environment variables for URLs/timeouts, volumes for certificates, a secret manager for passwords, and a feature flag service for rollouts.

**Security note:** Environment variables are convenient but are not inherently a "secure secret store." Values can leak into debug output, telemetry, crash dumps, shell environments, or processes with sufficient privileges. For sensitive secrets, prefer workload identity and a secret manager or permission-restricted volume; limit disclosure in logs and admin UIs.

## 7. Plain Java Example: Read Once, Convert to an Immutable Object

Do not call `System.getenv` directly inside business methods. Place reading, conversion, and validation in the **composition root** at application startup.

~~~java
import java.net.URI;
import java.time.Duration;
import java.util.Map;

public record PaymentConfig(URI endpoint, Duration timeout) {
    public PaymentConfig {
        if (!"https".equalsIgnoreCase(endpoint.getScheme())) {
            throw new IllegalArgumentException(
                "PAYMENTS_ENDPOINT must use HTTPS"
            );
        }
        if (endpoint.getHost() == null) {
            throw new IllegalArgumentException(
                "PAYMENTS_ENDPOINT must have a host"
            );
        }
        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException(
                "PAYMENTS_TIMEOUT must be positive"
            );
        }
        if (timeout.compareTo(Duration.ofSeconds(30)) > 0) {
            throw new IllegalArgumentException(
                "PAYMENTS_TIMEOUT exceeds supported limit"
            );
        }
    }

    public static PaymentConfig fromEnv(Map<String, String> env) {
        String endpoint = required(env, "PAYMENTS_ENDPOINT");
        String timeout = env.getOrDefault("PAYMENTS_TIMEOUT", "PT2S");

        try {
            return new PaymentConfig(
                URI.create(endpoint),
                Duration.parse(timeout)
            );
        } catch (IllegalArgumentException ex) {
            throw new IllegalStateException(
                "Payment configuration is invalid", ex
            );
        }
    }

    private static String required(Map<String, String> env, String key) {
        String value = env.get(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing required configuration: " + key
            );
        }
        return value;
    }
}
~~~

Usage at the startup entry point:

~~~java
PaymentConfig paymentConfig =
    PaymentConfig.fromEnv(System.getenv());

// Inject the config object into classes that need it;
// do not read or mutate the environment mid-business flow.
PaymentClient client = new PaymentClient(paymentConfig);
~~~

In this example, `Duration.parse` accepts ISO-8601 format such as `PT2S` for 2 seconds. The exact parsing format must be documented in the contract and aligned across CI, the orchestrator, and the application.

Benefits of this structure: easy to test with a mock `Map`, type-safe, centralized validation, reduced global dependencies, and prevents components from inventing conflicting defaults. Config objects should be immutable once the application is ready; if hot reload is genuinely needed, use a versioned snapshot mechanism with atomic updates.

For secrets, avoid including values in exception messages or a record's `toString`. Use an abstraction that supplies credentials to clients just in time and **never exposes secrets in logs**; choosing between `String`, `char[]`, or buffers must follow library constraints without promising absolute memory erasure inside the JVM.

## 8. Spring Boot Example: Type-Safe Binding and External Configuration

Spring Boot supports loading configuration from the environment, command line, and external sources according to the framework's configuration mechanism. With Spring Boot 3 and Java 17, you can use `ConfigurationProperties`:

~~~java
import java.net.URI;
import java.time.Duration;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "payments")
public record PaymentsProperties(
    @NotNull URI endpoint,
    @NotNull Duration timeout
) {}
~~~

Enable configuration scanning at the entry point:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
~~~

Provided by the deployment platform:

~~~text
PAYMENTS_ENDPOINT=https://payment.staging.internal
PAYMENTS_TIMEOUT=2s
~~~

Under Spring Boot's standard relaxed binding, the environment variable `PAYMENTS_ENDPOINT` maps to `payments.endpoint`, and `PAYMENTS_TIMEOUT` maps to `payments.timeout`. Spring Boot's `Duration` binding accepts units such as `2s`. Ensure the validation dependency is present and add deeper domain constraints via a custom validator (for example, enforcing HTTPS, valid host, and timeout smaller than the overall request budget).

**Recommended practices:**

- Keep keys, metadata, and safe defaults in source if needed; supply environment-specific values at deployment.
- Enable mandatory validation for critical configuration so a service does not report `READY` when an endpoint or credential is missing.
- Keep configuration precedence clear; avoid having an environment variable, a CLI flag, and a mounted file all overriding the same key without operators knowing.
- For configuration files outside the JAR, specify explicit load paths and read permissions; avoid mounting over the entire application directory.
- Do not expose full environment variables, configuration properties, or actuator endpoints to unauthorized clients. If using Actuator, restrict access and sanitize sensitive values.

Distinguish **configuration errors** from **temporarily unavailable dependencies**. Invalid key schemas, malformed URLs, or missing passwords should generally fail fast; a slow-starting database may need bounded retries and `readiness = false` rather than an infinite crash loop. The exact policy depends on operational requirements and SLOs.

## 9. Immutable Artifacts: Build Once, Deploy Anywhere

An ideal pipeline:

~~~text
Git commit
   |
   v
compile + unit test + security scan
   |
   v
JAR -> OCI image
   |
   v
registry: image digest sha256:...
   |
   +---- deploy DEV + config DEV + secret DEV
   |
   +---- promote same digest -> STAGING + config STAGING + secret STAGING
   |
   +---- promote same digest -> PROD + config PROD + secret PROD
~~~

Illustrative Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/order-service.jar /app/order-service.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/order-service.jar"]
~~~

The Dockerfile only packages the program—no `ENV DB_PASSWORD`, no `RUN` fetching secrets from the internet, no `production.env` file, and no `COPY` of production-specific certificates. A non-sensitive `ENV` variable shared across all environments can exist in the image; the core point is **never baking in values that differ across deployments**.

Manual launch example with non-sensitive variables:

~~~bash
docker run --rm \
  -e PAYMENTS_ENDPOINT=https://payment.dev.internal \
  -e PAYMENTS_TIMEOUT=2s \
  registry.example.com/order-service:1.8.0
~~~

The command above is illustrative only; in production, secrets must be supplied via a platform-managed mechanism rather than typed into command lines or shell history. Tags can be reassigned, so production rollouts and rollbacks should record the **immutable digest** corresponding to the tested tag.

**Do not rebuild the image just to change an endpoint or timeout.** Update the deployment configuration and roll out the application with the same digest; if the platform supports dynamic configuration, define clearly when the process applies changes and how rollbacks work.

## 10. Kubernetes: ConfigMap for Configuration, Secret for Credentials

Kubernetes is a classic example of separating artifacts from deployment configuration. The service image does not need to know the environment's namespace, endpoints, or credentials.

ConfigMap for non-sensitive values:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-service-config
  namespace: orders
data:
  PAYMENTS_ENDPOINT: "https://payment.prod.internal"
  PAYMENTS_TIMEOUT: "2s"
  ORDER_WORKERS: "8"
  LOG_LEVEL: "INFO"
~~~

Deployment referencing the exact keys:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      serviceAccountName: order-service
      containers:
        - name: api
          image: registry.example.com/order-service:1.8.0
          ports:
            - containerPort: 8080
          envFrom:
            - configMapRef:
                name: order-service-config
          env:
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: order-service-credentials
                  key: db-password
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 5
~~~

This example assumes the Secret `order-service-credentials` has already been provisioned by a controller or secret management workflow. No actual secret values are present in this manifest. The probe path illustrates an application exposing the corresponding readiness endpoint; if the app does not enable that endpoint or port, the deployment must be adjusted.

**Update behavior that must be understood accurately:**

- Values injected from ConfigMap/Secret via **`env`/`envFrom`** are captured into the container environment at startup. Editing a ConfigMap/Secret **does not automatically update environment variables in a running process**; a workload rollout or restart is usually required.
- ConfigMaps/Secrets **mounted as volumes** can be updated by Kubernetes over time, but the application must also re-read/reload the files. `subPath` mounts have different update behavior and should not be assumed to receive automatic updates.
- If a Deployment changes only the contents of a ConfigMap without changing the Pod template, Kubernetes does not automatically recreate Pods. Use versioned ConfigMap names, a checksum annotation on the Pod template, or a controlled rollout controller.
- A Kubernetes `Secret` **does not equate to end-to-end encryption**. Base64 values in YAML are encoding, not encryption. Configure encryption at rest for the cluster data store, RBAC, namespace isolation, auditing, and strict Secret read permissions.
- Do not grant broad IAM/cloud permissions to read all secrets to every service account. Each workload should only be allowed to access its own secrets.

Example: an Order Service image with digest X runs in both staging and production, while ConfigMaps, Secrets, service accounts, and replica counts differ. Testing image X before promotion is therefore far more meaningful than building two independent images.

## 11. Secret Management: Keep Secrets Out of Source and Artifacts

Places that **must not contain real secrets**:

- Files committed to Git, including private branches or deleted commit history.
- `application-prod.yml` packaged inside a JAR, Dockerfile `ARG`/`ENV` for secrets, Docker build context, and layer caches.
- CI/CD artifacts, test reports, build logs, exceptions, stack traces, or debug endpoints.
- URLs with query strings containing tokens, or shell commands with credentials that can be recorded in history.
- Dashboards, telemetry tags, emails, or tickets containing screenshots of secret values.
- Documentation examples that readers might accidentally copy straight into production.

Instead:

1. Choose a secret manager with **encryption, auditing, IAM/workload identity, and policy** suited to the system.
2. Create dedicated identities and access policies for Order Service in each environment.
3. Deliver secrets via CSI volume, platform injection, or direct retrieval using workload identity; choose a mechanism compatible with the SDK, availability, and rotation.
4. Do not log full config objects or the process environment; use structured redaction by key or data type.
5. Maintain processes for **rotation**, **revocation**, **emergency replacement**, and detecting continued use of old secrets.
6. For secrets cached in the application, define TTL, when to refresh, behavior on refresh failure, and tolerance for stale credentials.
7. If the application requires multiple credential versions to coexist during rotation, the target service should support an overlap window accepting both old and new before revoking the old secret.

Rotation flow:

~~~text
Secret version V1 -> application using V1
        |
create V2 in secret manager
        |
activate V2 / allow overlap
        |
reload or rollout app to V2
        |
verify requests using V2
        |
revoke V1 and monitor failures
~~~

**A leak cannot be fixed simply by deleting the secret from Git HEAD.** If a value was ever committed or appeared in a registry or log, you must revoke/rotate the real secret, assess blast radius, and handle history per security procedures. Documentation and scripts should only use key names or dummy placeholders.

## 12. Startup-Immutable vs. Runtime-Adjustable Configuration

Not every configuration setting needs hot reload. Divide them into groups:

| Group | Examples | Recommended Approach |
| --- | --- | --- |
| Bootstrap | Config service address, trust anchor, identity | Available before or right at startup |
| Startup immutable | JDBC URL, pool strategy, port, thread architecture | Parse/validate at startup; roll out to change |
| Runtime adjustable | Log sampling, rate-limit ratios, rules not breaking invariants | Watch + versioned snapshot, atomic update |
| Dynamic feature flag | New checkout per cohort, kill switch | SDK with cache and safe fallback |
| Rotatable secret | API credentials, certificates | Safe refresh or rolling restart per policy |

**Risks of hot reload:**

- A request may read half old configuration and half new configuration if fields are mutated individually.
- Changing pool sizes, endpoints, or credentials while connections are active can drop or duplicate transactions if lifecycle handling is not designed.
- A config service outage can leave services unsure which cached data to use.
- An invalid value can propagate to hundreds of instances immediately.

Build a versioned **immutable config snapshot**, validate the entire snapshot before swapping, and then atomically update the reference; audit the revision and log only the list of updated keys, never sensitive values. For structural or pool changes, prefer rolling deployments with readiness checks and rollback.

Define behavior when the config service loses connectivity: how long **last known good** can be used, whether the application continues serving traffic, and when to alert. For access controls and revoked secrets, serving stale data is usually far riskier than for UI flags; do not apply one default fail-open policy to all configuration types.

## 13. Config Precedence and Conflict Handling

An application may simultaneously receive configuration from code defaults, packaged files, external files, environment variables, command-line arguments, and a config service. If a key exists in multiple sources, know the exact **precedence order defined by the framework and deployment**, rather than guessing.

A useful organizational principle:

1. **Contract code:** defines keys, types, valid ranges, and safe defaults.
2. **Environment/deployment config:** defines values that vary per deployment.
3. **Secret source:** defines credentials per workload identity and environment.
4. **Emergency override:** if permitted, must have an expiration, audit trail, and removal procedure.

For example, a timeout property has a default of `2s`, a ConfigMap supplies `5s`, and a deployment override sets `10s`. Without a clear precedence policy, the service may run with `10s` while the runbook still says `5s`. After loading, emit only an **effective non-sensitive config fingerprint** or a list of selected keys/sources; secrets must be redacted.

Avoid duplicate or overly generic variable names in multi-service environments. When a manifest injects `envFrom` from multiple ConfigMaps/Secrets simultaneously, colliding keys can produce unpredictable behavior for operators. Maintain single ownership per key or enforce policy checks in CI/CD.

## 14. Managing Configuration Across Environments Without Duplicating Artifacts

Example of how properties are partitioned:

| Property | DEV | STAGING | PROD |
| --- | --- | --- | --- |
| Image digest | Digest X under development | Digest X selected for testing | Same digest X promoted |
| Payment endpoint | Sandbox/dev service | Staging/sandbox provider | Production provider |
| DB | Dedicated dev DB | Dedicated staging DB | Dedicated production DB |
| Secrets | DEV-scoped identity | STG-scoped identity | PROD-scoped identity |
| Replica count | 1 or few | Close to test configuration | Per capacity/SLO |
| Log level | DEBUG when permitted | INFO | INFO, adjusted under control |
| Feature flags | On for testing | Canaries/testing | Rollout per policy |

This is an illustrative separation; staging parity with production must be designed around the test types, rather than assuming staging should use real production credentials. **Never share production secrets with dev/test.** External services may only offer sandboxes, so the pipeline should document differences to avoid misjudging test coverage.

Across multiple regions or tenants, avoid creating dozens of images for the same code. Deployment values can be parameterized by region, taking care with per-region **residency, access permissions, circuit breakers, quotas, and endpoints**. When tenant-specific config is frequently changing business data, use a config/data store with ownership and auditing instead of 1,000 environment variables per Pod.

## 15. CI/CD: Separating Compilation, Configuration, and Secret Provisioning

A reference pipeline:

~~~text
CI:
  checkout
  -> compile
  -> unit + integration tests
  -> build JAR / OCI image
  -> scan + sign/attest if available
  -> publish image by digest

CD:
  choose tested image digest
  -> load environment-specific deployment manifest
  -> policy + schema validation
  -> resolve secret references (without printing values)
  -> deploy canary/rolling
  -> readiness + smoke tests + SLO gates
  -> record digest/config revision and finalize
~~~

**Code changes** produce new artifacts. **Runtime config changes** do not necessarily produce a new artifact, yet still must go through review, validation, deployment, and rollback proportional to risk. **Secret changes** have their own lifecycle—including provisioning, rotation, and revocation—and may force restarts or refreshes depending on how the app consumes them.

Separation of permissions: developers can propose timeouts; authorized deployers decide releases; workloads read secrets at runtime; the build pipeline does not need production passwords. Avoid pipelines that inject all secrets into environment variables during the build step, as they can leak through build tooling, caches, or logs.

**GitOps:** store non-sensitive manifests/kustomize/Helm values in environment-specific config repositories and review via pull requests. Secrets in GitOps should use secret references, an external secrets controller, or encryption aligned with key policies and permissions. Do not treat a base64 string in Git YAML as secret protection.

## 16. Versioning Strategy and Safe Rollback

To reproduce a deployment, record the following components:

- **Image:** repository + immutable digest.
- **Config revision:** commit/version of deployment config or config service, plus a secret-free checksum.
- **Secret reference/version:** alias or version ID per policy, without storing the raw value.
- **Platform:** Java runtime/version, Kubernetes namespace/cluster, region, and required dependencies.
- **Database schema:** applied migration version compatible with the app version.
- **Feature flag state:** snapshot or change history at incident time if flags affect business flows.

During rollback, reverting to an older image may not suffice if the schema or config keys changed. For example, app version `1.8` reads `PAYMENTS_TIMEOUT`, while `1.7` reads `PAYMENT_TIMEOUT_MS`. If the key is renamed simultaneously with promotion, rolling back the app will fail to start. The safe approach is maintaining a **compatibility window**: the new app accepts both old and new keys during transition, config is migrated in order before/after, and the old key is removed only once no version needs it.

With secret rotation, rollback does not necessarily permit reusing a revoked secret. **A configuration rollback must never automatically resurrect old credentials**; operational procedures must stay compatible with the new secret and older app.

If using versioned immutable ConfigMap names, rollbacks can reference a retained older version; ensure the retention policy covers the rollback window and old configs contain no sensitive data.

## 17. Startup, Readiness, and Failure Policy

A service should have clear states:

~~~text
START
  |
  v
Load sources -> Parse -> Validate -> Build dependencies
  |               |            |
  | error         | error      | dependency temporarily unavailable
  v               v            v
FAIL STARTUP   FAIL STARTUP   NOT READY / bounded retry
                                   |
                              connected?
                               /      \
                              no      yes
                              |        |
                         NOT READY    READY
~~~

**Missing required config:** report the missing key name without displaying values. **Invalid schema:** log the type, bounds, and source with sensitive data masked; fail startup before advertising readiness. **Slow dependency:** perform bounded retries within the startup budget or keep readiness `false`; do not hide outages behind infinite loops. **Config service unavailable:** make an explicit choice between last-known-good and fail-closed, defining how long the cache remains valid.

On Kubernetes, readiness prevents unready Pods from receiving traffic from a Service, but it does not fix misconfiguration on its own. Liveness must avoid continuous restarts caused by temporarily slow dependencies; startup probes can help apps with longer bootstrap times. Operations should monitor restart counts, readiness status, validation failure reasons, and config revisions.

**Never log secrets when startup fails.** Exceptions can accidentally contain URLs with passwords, JDBC credentials, or tokens. Write messages using key names and error categories; redaction must apply across exception chaining and telemetry exporters.

## 18. Testing Configuration: Logic Tests and Deployment Tests

### 18.1. Unit Tests for Schema and Defaults

With the plain Java example in Section 7, logic tests can supply a mock `Map`:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import org.junit.jupiter.api.Test;

class PaymentConfigTest {
    @Test
    void acceptsValidConfiguration() {
        PaymentConfig cfg = PaymentConfig.fromEnv(Map.of(
            "PAYMENTS_ENDPOINT", "https://payments.example.test",
            "PAYMENTS_TIMEOUT", "PT2S"
        ));
        assertEquals("payments.example.test", cfg.endpoint().getHost());
    }

    @Test
    void rejectsMissingEndpoint() {
        assertThrows(IllegalStateException.class,
            () -> PaymentConfig.fromEnv(Map.of()));
    }

    @Test
    void rejectsNonHttpsEndpoint() {
        assertThrows(IllegalStateException.class,
            () -> PaymentConfig.fromEnv(Map.of(
                "PAYMENTS_ENDPOINT", "http://payments.example.test"
            )));
    }
}
~~~

Test thoroughly: missing, blank, invalid URL, wrong timeout unit, negative/zero values, configurations exceeding budgets, renamed keys, and incompatible values. **Unit tests do not need real secrets**; use local fakes/stubs and non-sensitive test data.

### 18.2. Integration Tests and Test Environments

- Start the same artifact with different test configurations; verify endpoints and behavior change without rebuilding.
- Use Testcontainers or integration environments to verify DB/broker connectivity; inject URLs and temporary test credentials.
- Test missing secrets, incorrect access permissions, secrets not yet ready, secret rotation, and restarts.
- Test Spring Boot environment variable mapping, especially complex property names and override sources.
- Test changing a ConfigMap in Kubernetes: for env vars, verify a rollout is needed; for volumes, verify the reload mechanism the app actually supports.
- Test rolling back an artifact against old/new config versions, especially when keys are renamed or removed.
- Test multiple replicas simultaneously to ensure config and secret versions do not diverge longer than expected.

### 18.3. Policy Tests in the Pipeline

Add pre-deploy checks:

1. Required keys have valid values or secret references.
2. Types, min/max bounds, URL schemes, TLS policies, and timeouts are validated.
3. No plaintext secrets appear in manifests, artifacts, or scanner logs.
4. Service accounts have least privilege; services do not mount unrelated secrets.
5. Images are selected by digest; deployment configs have revisions.
6. Compatibility versions exist to support rolling updates and rollbacks.
7. Sensitive configuration is not exposed via actuator, metrics, or debug endpoints.
8. Smoke tests can verify configuration took effect without reading secrets.

## 19. Common Scenarios and Practical Decisions

### Scenario A — Changing the Payment URL in Staging

**Input:** Order Service image is already tested, but the Payment Service sandbox changed its endpoint.

**Approach:** update `PAYMENTS_ENDPOINT` in the staging ConfigMap/deployment, run policy validation, roll out Pods if the app loads via env vars, and check readiness and integration requests. **Do not rebuild the image.** If the new endpoint fails, roll back the config revision; record the change event.

### Scenario B — Production DB Password Approaching Expiration

**Approach:** provision a new credential via the secret manager, establish an overlap window for old/new if the DB supports it, update the secret reference/rotation, roll out or reload pools and verify new connections, then revoke the old credential. Avoid running for long periods with old Pods that only know the revoked password. Have a procedure to halt rollout if connection errors rise.

### Scenario C — Increasing Pool Size as Traffic Grows

**Approach:** update `ORDER_WORKERS` and DB pool size under control within the **cluster-wide** DB quota, rather than looking solely at a single Pod's CPU. Roll out, monitor saturation, and roll back if the DB bottlenecks. Increasing per-replica pool size from 20 to 40 across 20 replicas raises maximum demand from 400 to 800 connections; verify DB limits first.

### Scenario D — Rapidly Enabling a New Feature for 5% of Users

**Approach:** use a feature-flag service with targeting and auditing if supported by the system, with safe defaults, a kill switch, and an owner. Do not rebuild images for each rollout percentage adjustment. Once the feature stabilizes, clean up the flag and obsolete logic branches per the product lifecycle.

### Scenario E — Multi-Tenant Configuration

If each tenant has hundreds of frequently changing keys, do not place all tenant configs into the environment of every instance. Use a config/data service with tenant identity, schema validation, TTL caching, auditing, access controls, and versioning. Separate environment configuration (deployment scope) from customer-varying attributes (business scope).

### Scenario F — TLS Certificates Requiring File Mounts

Some libraries read certificates and private keys from file paths. Use file mounts with minimal file permissions, such as a Secret or CSI volume; do not bake real PEM files into the image. When certificates rotate, verify explicitly whether the library re-reads files and replaces connections or requires a rolling restart. Validate the full certificate chain, SAN/hostname, and truststore.

## 20. Observing Configuration in Operations

Signals to monitor without exposing secrets:

| Signal | Meaning |
| --- | --- |
| `app_image_digest` | Confirms the actual running binary version |
| `config_revision` | Traces configuration changes |
| `config_validation_failures_total` | Detects rollouts with missing or invalid values |
| `config_reload_success_total` / `failure_total` | Tracks dynamic reloads |
| `config_last_successful_reload_timestamp` | Detects instances running stale config |
| `secret_refresh_errors_total` | Detects rotation failures or unreadable secrets |
| `dependency_connection_errors_total` | Detects wrong endpoints, TLS issues, or bad credentials |
| `deployment_ready_replicas` | Verifies rollout readiness to serve traffic |
| `5xx` / `latency` / `saturation` | Evaluates business impact of configuration changes |

Do not place tokens, passwords, or entire configurations into metric labels, as this leaks data and causes high cardinality. If version differentiation is needed, use revisions/digests approved for internal visibility. Release dashboards should place **image digest + config revision + rollout time + readiness + error rate + p95/p99 latency** on a shared timeline.

A startup log message might show:

~~~text
INFO order-service started
     image_digest=sha256:<redacted-example>
     config_revision=deploy-2026-11-12-03
     required_config_valid=true
     secret_source=managed
     payments_endpoint_scheme=https
~~~

Never log `DB_PASSWORD`, access tokens, private keys, or raw `Authorization` headers. If a URL contains sensitive userinfo or query parameters, do not log the full URL.

## 21. Common Design Mistakes

| Mistake | Impact | Proper Practice |
| --- | --- | --- |
| Hardcoding production URLs in Java | Requires code changes/rebuilds per environment | Inject endpoints via runtime config |
| Committing `application-prod.yml` with passwords | Secrets persist in Git and artifacts | Secret manager, rotation, and secret scanning |
| Putting `ENV` tokens in a Dockerfile | Tokens exist in image metadata/layers/distribution | Inject at runtime via workload identity/secrets |
| Building different staging and production images | Uncertain whether the exact binary was tested | Promote the same digest |
| Using one DB password across DEV/STG/PROD | One leak compromises everything | Scope secrets per environment and workload |
| Storing base64 passwords in ConfigMaps | Easily exposed and lacks secret protection | Secrets/secret manager + RBAC/encryption |
| Editing a ConfigMap expecting env vars to change | Replicas continue running old values | Rollout or appropriate reload mechanism |
| Skipping config validation on startup | Errors surface only after receiving traffic | Type-safe binding, fail fast/readiness |
| Multiple unclear config override sources | Effective value is unknown | Precedence contract and auditing |
| Logging all of `System.getenv()` | Leaks tokens and passwords | Structured logging with redaction |
| Renaming keys without supporting old apps | Rollbacks or rolling updates break | Expand/contract key migration |
| Autoscaling without bounding DB connections | Overloads shared dependencies | Cluster-wide capacity budget |
| Hot reload mutating individual fields | Requests observe mixed configuration | Immutable snapshots, atomic swap |
| Recording only image version during incidents | Deployment cannot be reproduced | Record config revision and secret reference too |
| Deleting leaked secrets only from Git | Credentials remain usable | Revoke/rotate, investigate blast radius |

## 22. Roadmap from Hardcoded to Externalized Configuration

**Step 1 — Inventory:** list every value in Java, YAML, Dockerfiles, CI variables, and scripts. Mark what varies across environments and what is a secret. Identify which values belong to business logic to avoid over-configuring.

**Step 2 — Establish the contract:** define semantically unique keys, data types, validation, defaults, sensitivity levels, ownership, and change SLAs. Align naming between the application and the orchestrator.

**Step 3 — Build configuration adapters:** read configuration sources only at the composition root, bind to type-safe objects, and inject into services via constructors. Remove `if DEV/STG/PROD` branches in business logic. Write unit tests for missing and invalid cases.

**Step 4 — Migrate secrets:** move credentials into a secret manager and revoke any values previously committed or packaged. Restrict IAM/RBAC per workload and verify logs and artifacts contain no secrets.

**Step 5 — Update CI/CD:** build the artifact once and publish by digest; staging and production receive the same digest with different deployment configs. Add policy checks, smoke tests, versioned rollouts, and rollbacks.

**Step 6 — Migrate service by service:** deploy first to dev/staging, compare behavior, monitor readiness and connection errors, and maintain a key compatibility window during rollout. Do not remove old keys while old-version replicas still exist.

**Step 7 — Observe and operate:** record config revisions, dashboards, config/secret change procedures, auditing, and runbooks. Test scenarios such as secret manager unavailability, invalid config types, rollbacks, and rotations.

**Step 8 — Clean up:** remove hardcoded logic, delete environment-specific copies inside packages, purge exposed secrets, and update configuration contract and ownership docs. Verify success by deploying **the exact same image digest** to two environments with two different configuration sets.

## 23. Pre-Production Service Checklist

- [ ] No environment-specific endpoints or real credentials are hardcoded in source.
- [ ] A tested artifact can be promoted to staging/prod using the exact same digest.
- [ ] Keys, types, required/default status, scope, sensitivity, and owners are documented.
- [ ] Non-sensitive config is supplied at deployment; secrets have a separately managed source.
- [ ] CI builds do not require production passwords and do not print secrets in logs/artifacts.
- [ ] App loads config at a clear startup boundary, binds type-safely, and validates fail-fast.
- [ ] Config precedence is defined with no untraceable key overrides.
- [ ] Env var updates on Kubernetes trigger rollout/restart; mounted files have reload rules.
- [ ] RBAC/IAM, encryption at rest, and secret access follow least privilege.
- [ ] Credential rotation/revocation and leaked-secret response procedures exist.
- [ ] Config keys remain compatible between old and new app versions during rolling updates and rollbacks.
- [ ] Deployments safely record image digest, config revision, and secret version/reference.
- [ ] Invalid config fails readiness or startup before receiving traffic.
- [ ] Dynamic config is used only with versioning, validation, atomic updates, and recovery policies.
- [ ] Config schema, integration, secret permissions, rollout, and rollback are tested.
- [ ] Metrics/logs contain only necessary metadata; secrets and sensitive data are redacted.
- [ ] Runbooks exist to fix, restore, and verify configuration during incidents.

## 24. Frequently Asked Questions

**Must environment variables be used for all configuration?**

No. Environment variables are convenient for simple values that vary by deployment. File mounts suit certificates and structured config; secret managers suit credentials; feature flags suit intentional behavioral changes. What matters is that **configuration is separated from the binary and has a clear lifecycle**.

**Should all `application.yml` files be banned from Git?**

No. Files in source control can hold key names, safe defaults, or configuration that is genuinely identical across all environments. Avoid putting production environment values and real secrets in source or artifacts. A secret-free configuration template helps developers understand the contract.

**Is there an absolute security difference between Kubernetes ConfigMaps and Secrets?**

No. ConfigMaps are meant for non-sensitive data; Secrets provide a dedicated resource type for managing sensitive data, yet still require RBAC, encryption at rest, access controls on kubelet/Pods, backup protection, and auditing. Base64 is not encryption.

**If I only change a timeout, do I need an application release?**

Not necessarily a new artifact build. If the timeout is loaded from the environment at startup, updating the value and rolling out/restarting is standard; if loaded from a config service supporting reload, follow a safe reload policy. Any change affecting SLOs should still go through review, validation, and post-change monitoring.

**What happens if a secret expires while an instance is running?**

A rotation policy is required. Depending on the client/SDK, the application refreshes credentials and recreates connections, or undergoes a rolling restart. If the old credential is revoked before instances receive the new one, access failures can occur. Designing transition windows and monitoring connections is mandatory for critical workloads.

**Does using one image across all environments mean behavior is always identical?**

No. Identical binaries with different dependencies, configurations, loads, network permissions, feature flags, and data will behave differently. That is why contracts, integration tests, deployment smoke tests, and config version tracking are essential rather than testing only the artifact.

**When the config service fails, must the service shut down immediately?**

It depends on the configuration type and safety requirements. For UI flags, last known good may be used; for revoked secrets or access policies, serving stale data may be unacceptable. Clearly specify fallback/TTL rules, alerts, and fail-closed behavior per configuration category.

---

**Principle to remember:** *Build the application once, deploy an immutable artifact many times, supply environment-appropriate configuration at runtime, protect secrets through dedicated mechanisms, validate before serving traffic, and version every operationally significant configuration change.*