# Service Packaging and Image Management

In a microservices architecture, each service is built, tested, and deployed on its own lifecycle. For the same version to run reliably on developer machines, staging environments, and production, a team needs a distribution unit with deterministic content. A **container image** is a common way to package and distribute an application along with its runtime, libraries, and required files; a container is a running instance of that image.

Proper packaging is not just writing a `Dockerfile` and running `docker build`. You need to control the source used to create the image, layering, size, runtime permissions, configuration data, versioning, registries, security scanning, integrity, the release process, and rollback capability. An uncontrolled image may work on a developer laptop yet fail when moved across nodes, make it impossible to identify which build is running, or accidentally contain secrets.

This lesson uses a Java 21 / Spring Boot service named `order-service` as an example. Paths, versions, and registries in the illustrative commands should be adapted to your actual repository, infrastructure, and deployment policies.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish between **source code**, **build artifact**, **OCI container image**, **container**, and **image registry**.
- Design a multi-stage Dockerfile to produce an image containing only what is needed for runtime.
- Separate non-sensitive content that can be packaged from environment configuration and secrets injected at runtime.
- Understand tags, digests, image manifests, layers, cache, and factors affecting build reproducibility.
- Design rules for naming, releasing, retaining, vulnerability scanning, signing, and promoting images across environments.
- Choose appropriate non-root execution settings, container privilege restrictions, health probes, and signal handling.
- Test an image before deploying to Kubernetes and perform rollbacks using verified artifacts.

## 2. How Does an Image Differ from a Container and a JAR?

Consider the transformation chain:

~~~text
Source code + build scripts + dependency metadata
                       |
                       v
                Build and test
                       |
                       v
               Spring Boot JAR
                       |
                       v
      Base image + JRE + JAR + metadata
                       |
                       v
               OCI container image
                       |
                       v
                Image registry
                       |
                       v
        Node pulls image by reference
                       |
                       v
         Container running on a node
~~~

Key concepts to distinguish:

| Concept | Role | Example |
|---|---|---|
| Source code | Inputs managed by version control | Java, `build.gradle`, resources |
| Build artifact | Compiled/packaged software output | `order-service.jar` |
| Base image | Initial filesystem and runtime foundation | A selected JRE 21 image |
| Container image | Content bundle and metadata used to create containers | `registry.example.test/apps/order:1.8.2` |
| Image tag | Reference name that can be reassigned | `1.8.2`, `staging` |
| Image digest | Hash identifying the manifest/index content per OCI | `sha256:...` |
| Registry | Store for distributing/storing images | Internal registry or managed registry service |
| Container | Running process with resource limits and runtime filesystem | Order Pod/container on a node |

A JAR is an application artifact; it does not fully describe the execution environment. An image can add the JRE, root certificates, filesystem, and metadata required to run. Conversely, an image does not automatically provide every system component such as databases, DNS, network access, secrets, or orchestration.

**Do not equate an image with a virtual machine.** Containers share the host kernel, so resource isolation, namespaces, and security depend on the container runtime and underlying operating system.

## 3. Why Is Image Management Part of Microservices Architecture?

Suppose Order Service v1.8.2 is deployed with 4 replicas across two nodes. If each node builds independently from different source or pulls the same `latest` tag pointing to different content, a single service could run uncontrolled, inconsistent versions.

A reliable workflow aims for:

1. **A specific commit** is tested and passed through a trusted pipeline.
2. **A specific image version** is built, verified, and stored in the registry.
3. Staging and production environments run **the exact same image content** that was selected; differences lie primarily in runtime configuration.
4. The system records the **deployed digest** to correlate with releases and builds.
5. If an incident occurs, the previous image can be identified and redeployed, provided data schemas and configuration remain compatible.

This principle supports **independent deployability**: Payment Service can release a new image while Order Service keeps running its current artifact. Sharing a cluster does not require all services to share versions or deploy simultaneously.

## 4. Understanding OCI Image Structure

An image is typically organized into content layers, an image configuration (startup command, default environment variables, user, working directory, etc.), and a manifest referencing the associated content. The OCI Image Specification standardizes the format and distribution model enough for multiple tools to interoperate.

~~~text
OCI image manifest / index
         |
         +-- Image config (entrypoint, env, user, history...)
         |
         +-- Layer A: operating system or base filesystem
         +-- Layer B: JRE runtime and system libraries
         +-- Layer C: application dependencies
         +-- Layer D: application classes/resources
~~~

This is a conceptual model; the actual number of layers depends on the Dockerfile, builder, base image, and packaging technique.

### 4.1. Layers and Caching

A Dockerfile contains instructions that create build steps; the builder can reuse cache when a step's inputs have not changed. If you copy all source code before resolving dependencies, changing a small Java file can invalidate cache across many steps.

For Java, you can optimize as follows:

- Copy dependency metadata and the Gradle wrapper first.
- Leverage builder cache and controlled dependency caching.
- Copy source in a later step and build the artifact.
- Separate the dependency layer from the application class layer if your packaging technique and operational workflow support it.
- Do not over-rely on cache when you need to validate new artifacts, checksums, or updated dependencies.

**Layer caching does not guarantee fully reproducible builds.** Builds also depend on dependency versions, base images, toolchains, timestamps, configuration, and metadata. Caching reduces build time; consistency requires version pinning and dedicated verification mechanisms.

### 4.2. Multi-Architecture CPU Images

A single tag can reference an OCI image index containing images for both `linux/amd64` and `linux/arm64`. A node selects the manifest matching its platform when pulling.

Therefore, distinguish between the digest of the **image index** and the digest of a **platform-specific manifest**. When pinning digests or signing multi-architecture images, understand what object is being verified and which platforms the target environment supports. A build containing only `amd64` may fail to run on ARM nodes even if the tag matches.

## 5. Choosing a Build Strategy: Artifact First or Build Inside Docker?

Two common approaches:

| Approach | Flow | Advantages | Management Considerations |
|---|---|---|---|
| Build JAR externally | CI runs Gradle/Maven -> produces JAR -> Docker build copies JAR | Clear separation of app test/build and image build | Must prove the JAR inside the image is the exact tested artifact |
| Multi-stage Dockerfile | Stage with JDK/build tool -> builds JAR -> runtime stage with JRE | Single build-to-image definition; runtime has no compiler | Build speed/cache, dependency pinning, build sources, and build-stage secrets |

Both approaches can produce secure images. The key requirement is a consistent pipeline with end-to-end traceability from commit and build artifact to the final digest.

### 5.1. Build Stage and Runtime Stage

A multi-stage Dockerfile ensures the final image takes only the runtime artifacts, leaving behind Gradle, the compiler, the source tree, and build caches.

The example below assumes **a standalone Spring Boot Gradle project** with `gradlew`, `gradle/wrapper`, `settings.gradle`, `build.gradle`, and `src`. In a Gradle multi-project, paths and tasks must be adjusted for the target module.

~~~dockerfile
# syntax=docker/dockerfile:1

FROM eclipse-temurin:21-jdk AS build
WORKDIR /workspace

COPY gradlew settings.gradle build.gradle ./
COPY gradle/ ./gradle/
RUN chmod +x ./gradlew

COPY src/ ./src/
RUN ./gradlew --no-daemon test bootJar

# Convention: configure bootJar.archiveFileName = "app.jar"
# in the Gradle project to avoid picking up the wrong JAR among multiple outputs.
FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --from=build /workspace/build/libs/app.jar /app/app.jar

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

With Gradle/Spring Boot, ensure the `bootJar` task and output filename match the `COPY --from=build` instruction. If the build generates multiple JARs, avoid ambiguous wildcards in the final copy step. Even when using build caches and dependency mirrors, verify the actual resolved artifacts.

Key points to understand:

- The `build` stage contains the JDK and Gradle wrapper, but is not copied in full into the final image.
- The `runtime` stage contains only the JRE and the JAR; removing the toolchain reduces image size and attack surface.
- `USER 10001:10001` runs as a numeric non-root UID/GID. The application must be able to read the JAR and runtime files; if writing is needed, provision volumes/directories with appropriate permissions.
- `EXPOSE 8080` is metadata indicating the intended port; **it does not open ports or publish them to the host**.
- Exec-form `ENTRYPOINT` passes signals more directly than many shell-wrapped invocations; shutdown behavior still depends on the JVM, application, and orchestration.

Base image tags in this example are illustrative. In strict release pipelines, control the base image by digest and maintain a proactive update schedule to pick up security patches; do not treat a JRE 21 tag as immutable content.

### 5.2. If the JAR Is Already Built and Tested

You can use a simple runtime Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/app.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The pipeline must ensure `build/libs/app.jar` comes from the exact commit, passed tests, and was not modified after testing. If the JAR is built on one machine and the image on another, hand off via a verified artifact store rather than relying on untracked files.

## 6. Docker Build Context and `.dockerignore`

The Docker client/builder receives a **build context**: the set of files available as inputs to `COPY` or `ADD` instructions. If the context includes `.env`, private keys, tokens, logs, or the `.git` directory, that data can be sent to the builder and accidentally copied into the image.

An illustrative `.dockerignore`:

~~~gitignore
.git
.gradle
build
out
target
.idea
.vscode
*.iml
*.log
.env
.env.*
**/secrets/**
**/*.pem
**/*.key
**/*-credentials.json
~~~

This is a reference rule set; a project may legitimately need non-sensitive public keys or certificates in the build context, so rules must be tailored to actual needs.

**Do not use `.dockerignore` as your sole security barrier.** Sensitive data should be kept out of the repository and build context from the start; enforce secret scanning and access controls at the source. When building the JAR beforehand and copying the artifact, clearly verify whether the `build` directory is excluded: ignore rules must not accidentally exclude the JAR you intend to copy.

### 6.1. Never Put Secrets in Build Args or Image Layers

A dangerous practice:

~~~dockerfile
# Do not do this: shown only as an anti-pattern.
ARG PAYMENT_API_KEY
ENV PAYMENT_API_KEY=$PAYMENT_API_KEY
~~~

Values can leak into image metadata, layers, build logs, or cache storage. Never use `ARG` or hardcoded `ENV` to bake passwords, private keys, or long-lived tokens into an image.

If a build genuinely needs access to a private repository, use builder secret mounts or short-lived CI credentials appropriate for your tooling. Secrets must be scoped and short-lived, and never copied into output layers or logs. Likewise, do not use production tokens for builds that only need package read access.

## 7. Keep Images Small, but Prioritize Correctness and Security

Smaller images reduce transfer and storage size and sometimes reduce attack surface. However, "as small as possible" is not the sole objective.

Ways to improve:

1. Use multi-stage builds to exclude compilers, caches, and source code.
2. Choose a maintained runtime base image suitable for your JVM/JDK.
3. Avoid installing compilers, package managers, shells, and network tools if the runtime image does not need them.
4. Do not copy test reports, credentials, `node_modules`, or local machine configs into the runtime image.
5. Consider application layering by dependencies to optimize push/pull when code changes; measure before optimizing.
6. Consider minimal or shell-less images once appropriate debugging and observability workflows are in place.
7. Track compressed/uncompressed sizes and startup time rather than just looking at MB figures in image names.

Distroless or minimal images can be harder to debug in-place because they lack a shell. Rely on logs, metrics, tracing, ephemeral debug containers, or platform-appropriate investigation tools. There is no need to preinstall `curl`, `bash`, and package managers into every production image just in case an incident happens.

### Layering in Spring Boot

A Spring Boot executable JAR can be structured into separate dependency and application sections for layered image builds, depending on tooling and plugin versions. The idea is that rarely changing dependencies remain cached when application classes change. When adopting this, consult documentation for your exact Spring Boot/Gradle version and verify the final image boots properly. Do not add layering optimizations if they hurt release reproducibility or yield negligible gains.

## 8. Run as Non-Root and Drop Container Privileges

A container is not inherently secure just because it runs inside its own image. Execution privileges must be restricted to what is needed.

Key principles:

- Run with a non-root UID/GID unless the application genuinely requires root.
- Do not grant `privileged`, and do not mount the Docker socket or host filesystem unless there is a strictly controlled reason.
- Restrict Linux capabilities and allow writes only to required paths.
- Consider `readOnlyRootFilesystem` if the application does not write to the root filesystem.
- Set appropriate CPU/memory limits and apply seccomp/AppArmor/SELinux where supported by the platform.
- Keep secrets, private keys, and credentials out of the image; supply them via properly permissioned runtime mechanisms.
- Do not let the Java process write arbitrarily into the JAR directory; explicitly configure temp, cache, and writable volumes.
- Verify read permissions for CA certificates, keystores, and mounted configs.

An illustrative Kubernetes container configuration:

~~~yaml
containers:
  - name: order-service
    image: registry.example.test/apps/order-service:1.8.2
    securityContext:
      runAsNonRoot: true
      runAsUser: 10001
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop: ["ALL"]
    volumeMounts:
      - name: tmp
        mountPath: /tmp
volumes:
  - name: tmp
    emptyDir: {}
~~~

This is a **partial manifest snippet** and is not sufficient for `kubectl apply` on its own. If the application, JVM, or libraries need to write elsewhere, configure volumes and permissions accordingly. In Kubernetes, Pod/container security contexts and cluster policies may impose additional constraints.

Do not mistake `USER 10001` in the image for a mechanism that blocks all runtime privileges: runtime configuration can override the user or grant other privileges. Both the **image** and the **deployment policy** must be controlled.

## 9. Configuration: "Build Once, Configure at Runtime"

A single image should be deployable to staging and production without modifying code or rebuilding just to change database URLs, replica counts, or secrets.

Distinguish three categories:

| Data Category | Examples | Where to Place |
|---|---|---|
| Artifact content | Classes/JAR, static resources, version metadata | Inside the image |
| Environment-specific configuration | Service URLs, timeouts, feature flags, log levels | ConfigMap, non-sensitive environment variables, or config provider |
| Secrets | DB passwords, API tokens, private keys | Secret manager or appropriately scoped runtime injection mechanism |

Avoid embedding `application-prod.yml` containing production credentials inside the image. Some non-sensitive environment configs may accompany an image if justified, but having to rebuild whenever an endpoint changes undermines artifact reuse across environments.

With Spring Boot, configuration can be bound from environment variables or external config files according to application rules. When using mounted secrets, control file permissions and reload/rotation behavior. Never pass secrets in startup commands or log CLI arguments.

### 9.1. Ensure Images Do Not Fetch Git Source at Startup

Production containers should not pull source code, run `git pull`, or rebuild the application at startup. If new code is downloaded at runtime, the running executable is no longer pinned by the image digest. Fetching configuration, certificates, credentials, or data through managed mechanisms is a separate case and still requires proper auditing and versioning.

## 10. Image Naming, Tags, and Digests

A typical image reference:

~~~text
registry.example.test/apps/order-service:1.8.2
└────── registry ─────┘└ repository ┘└ tag ┘
~~~

Tags help humans identify releases, but by nature they can be reassigned to a new digest unless the registry enforces immutable tags. Pulling the same tag at two different times can yield different content if the tag was overwritten.

Digests reference content by hash:

~~~text
registry.example.test/apps/order-service@sha256:<64-hex-digits>
~~~

`<64-hex-digits>` here is a syntax placeholder; in real deployments, substitute the actual digest returned by the registry. For multi-platform images, clarify whether a digest refers to the index or a specific platform manifest.

### 10.1. Common Tagging Strategies

| Tag | Role | Risks and Recommendations |
|---|---|---|
| `1.8.2` | Release version via SemVer or internal convention | Requires a no-overwrite policy for reliable traceability |
| `git-<shortsha>` | Links to source revision | Short SHA is not proof of the full artifact; store the full SHA in metadata |
| `build-1042` | CI build ID | Useful when each build produces an immutable image |
| `staging` | Environment alias | Mutable; never use as sole proof of which artifact ran |
| `production` | Alias to promoted release | Can change; deployments should record the exact digest |
| `latest` | Default/convenience tag | Does not indicate approval, safety, or strictly newest over time |

A single release may carry both `1.8.2` and `git-abc1234` pointing to the same digest. When promoting across environments, record the final digest rather than relying only on aliases.

### 10.2. Why Not Just Use `latest`?

Suppose three replicas are started at different times. If `latest` is updated between pulls, replica A may run the old image while B and C run the new image even though the Deployment manifest did not change. `imagePullPolicy: Always` controls when the runtime checks the registry; it **does not turn a mutable tag into an immutable one**.

For auditable deployments, select images by approved digest and store metadata linking the digest to the commit, CI run, scan/signature results, and release.

## 11. The Registry as a Controlled Artifact Distribution Point

An image registry stores manifests and blobs so nodes can pull them. Good practices include:

- Separate repositories per team/application or matching policy.
- Grant `push` access only to CI or release roles; runtimes only need `pull`.
- Prevent developers from arbitrarily overwriting production release tags.
- Define retention policies to clean up unused images while keeping digests needed for rollbacks or investigations.
- Configure proper network/TLS and registry authentication.
- Audit who pushed, deleted, or promoted artifacts and when.
- Verify provenance and admission policies before running images if supported by the platform.

### 11.1. Separation of Privileges

| Principal | Build Repository | Production Repository | Desired Permissions |
|---|---|---|---|
| CI build job | Push built and tested images | No default push | Minimal, time-bounded write access |
| Promotion pipeline | Read approved images | Write/promote approved releases | Scoped to reviewed artifacts |
| Kubernetes node/service account | No push needed | Pull | Read-only |
| Security scanner | Read | Read | Cannot modify images |
| Administrator | Manage policies | Manage policies | Audited administrative access |

Never embed registry passwords in a Dockerfile, Git repository, or image config. CI can use workload-federated identities and short-lived tokens. Runtimes obtain pull access via orchestration/cluster mechanisms (e.g., managed image pull credentials), without granting containers push access just to pull images.

### 11.2. Multi-Region Distribution

If clusters span multiple regions, you can mirror or replicate images closer to nodes. Verify that artifact content retains the exact digest and that signing and security scan policies remain intact. Do not assume an identical tag name proves two registries hold the same content.

## 12. Promoting Images Across Dev, Staging, and Production

A sample workflow:

~~~text
Reviewed commit
      |
      v
CI build + unit/integration tests
      |
      v
OCI image -> record digest
      |
      v
Security scan + policy + signing/attestation
      |
      v
Deploy staging using digest D
      |
      v
Appropriate smoke / integration / load tests
      |
      v
Approve release
      |
      v
Promote the exact digest D to production
      |
      v
Canary/rolling deploy + observability
~~~

The **build once, deploy many** goal means the exact application image selected after testing is promoted to subsequent environments. If each environment rebuilds from source, even from the same commit, the base image, dependencies, or metadata may diverge.

Promotion can be done by updating manifest references in the registry, copying artifacts with digest verification, or using release management tools. If copying between registries changes the manifest digest due to differing structure/index/metadata, the pipeline must verify linkage to the approved artifact and equivalent policy compliance; never claim "same digest" if the registry actually returns a different digest without explanation.

### Recording Minimal Release Metadata

A release record should include:

~~~yaml
service: order-service
sourceRevision: "<full-git-commit>"
imageRepository: "registry.example.test/apps/order-service"
imageDigest: "sha256:<digest-from-registry>"
buildPipelineRun: "<ci-run-id>"
buildToolchain: "JDK 21 / Gradle (pinned versions)"
scanPolicyResult: "approved"
deploymentEnvironment: "production"
~~~

Values in `<...>` are placeholders to be filled with real values. Avoid storing secrets in metadata, image labels, or release tickets.

## 13. Image Supply Chain Security

An image can contain vulnerable dependencies, extraneous packages, or be tampered with in transit. Supply chain management requires controls across multiple stages:

1. **Source:** build only from verified commits with branch protection and review policies enforced.
2. **Toolchain:** control JDK, Gradle/Maven, base images, and dependency resolution.
3. **Build identity:** CI jobs use scoped permissions rather than long-lived personal credentials.
4. **SBOM:** generate a list of software components and versions as supported by tooling.
5. **Vulnerability scanning:** scan OS packages, runtime, and application dependencies; define remediation policies.
6. **Provenance/attestation:** record evidence of the source and process that produced the artifact.
7. **Signing/verification:** verify signatures or attestations bound to the digest and trusted publisher identity.
8. **Admission/deploy:** reject images that fail policy in protected environments.
9. **Runtime:** enforce least-privilege user/permissions, namespace/volume/network policies, and appropriate logging.

### 13.1. Vulnerability Scanning Is a Signal, Not an Absolute Guarantee

Image scanners detect dependencies or packages on known vulnerability lists. Scanners may miss dynamically loaded runtime components, zero-day flaws, or exploitable business logic. Results also depend on CVE databases and package detection accuracy.

Establish a policy to:

- Prioritize by severity, exploitability, exposure path, and affected assets.
- Distinguish findings with available patches from those without patches.
- Set SLAs and owners for remediation or controlled exceptions.
- Re-scan running images when vulnerability databases update.
- When a base image patch is released, rebuild the application image from the approved base, rerun tests, and publish a **new digest**.

Do not turn vulnerability patching into overwriting an old tag without a release record.

### 13.2. Image Signing and Deployment Policy

Signatures must bind to a specific digest and a trusted publisher identity. Verification must check the signer, signed subject, environment policy, and revocation/validity status per your chosen mechanism. An image "signed" by an untrusted source does not automatically qualify for production.

Attestations can cover the CI pipeline, test status, and provenance. However, do not treat attestation as a guarantee of bug-free code: it proves properties of the build process and artifact within defined bounds.

## 14. Build Reproducibility and Traceability from Digest to Source

A build can be re-run from the same commit, yet if dependencies use dynamic versions, base image tags change, or builds embed random timestamps, outputs can differ.

To improve reproducibility:

- Pin dependency and toolchain versions; consider dependency locking and verification.
- Control base images by digest as appropriate.
- Record source revision, non-sensitive build args, and build system versions.
- Fix package/registry sources and verify checksums/signatures.
- Avoid build-time-dependent artifact content when unnecessary; use reproducible archive settings where possible.
- Do not download files from unversioned URLs during Docker build steps.
- Record the digest returned by the registry after push; do not infer digests solely from tags or artifact names.
- Do not expect identical digests across platforms if JRE/native library contents differ.

**Reproducible builds** are stricter than "re-runnable pipelines": two builds from identical deterministic inputs should produce verifiably equivalent outputs. Bit-for-bit reproducibility may require controlling metadata, timestamps, and archive file ordering. Even if bit-for-bit parity is not achieved, released artifacts must remain immutable with clear provenance.

## 15. Testing Images Before Deployment

Application tests run via `./gradlew test` do not prove the image has the right entrypoint, valid file permissions, matching CPU architecture, or working health endpoints.

A pipeline should include these verification layers:

| Test Layer | Key Question | Example |
|---|---|---|
| Build test | Does source compile and pass unit/integration tests? | Gradle test |
| Image structure | Does the image have the right JAR, user, and entrypoint? | Inspect metadata/layers |
| Security scan | Are there packages/dependencies requiring remediation? | Registry/image scanner |
| Startup smoke | Does the container start using the real runtime image? | Test container launch |
| Readiness | Is the service truly ready for traffic? | HTTP readiness |
| Config/secrets | Does it run with runtime-injected configuration? | Test mounts/configs |
| Connectivity | Can the service talk to test dependencies? | Integration test |
| Resource | Are memory/CPU limits reasonable? | Load and saturation tests |
| Shutdown | On SIGTERM, does it stop accepting traffic and exit cleanly? | Container/pod stop test |
| Platform | Does the image run on supported node architectures? | amd64/arm64 smoke test |

### 15.1. Running Local Smoke Tests

If the image is built with the service's Dockerfile:

~~~bash
docker build -t order-service:dev .
docker run --rm --name order-local -p 8080:8080 order-service:dev
~~~

In another terminal, for an application configured with Spring Boot Actuator readiness:

~~~bash
curl --fail http://localhost:8080/actuator/health/readiness
~~~

The readiness endpoint only exists if Actuator is included and probe groups are configured. Otherwise, use the health endpoint provided by the application. Do not turn startup verification into a mere port-open check: a service can open a socket before connecting to required dependencies.

### 15.2. Inspecting Image Contents

Inspect metadata and layers using container tooling:

~~~bash
docker image inspect order-service:dev
docker image history order-service:dev
~~~

Check the runtime user, entrypoint, exposed ports, labels, and layer count. If filesystem inspection is needed, prefer image inspection/analysis tools that work on minimal images rather than assuming production images include a shell.

### 15.3. Keep Real Production Secrets Out of Smoke Tests

Use mock databases, brokers, and providers or isolated sandbox environments with test data. Never use production payment keys for local or CI tests. The path from CI to the image registry should use dedicated credentials rather than embedding credentials in images for smoke-test convenience.

## 16. Deploying Images on Kubernetes

A Deployment only describes desired state; the controller and kubelet coordinate to create Pods and pull images onto suitable nodes. An illustrative manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: commerce
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
    spec:
      containers:
        - name: order-service
          image: registry.example.test/apps/order-service:1.8.2
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              memory: "768Mi"
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
~~~

This is an architectural example; registry authentication, Services, configuration, security policies, and probe/resource tuning must be added for real use. To guarantee deployment of the exact approved artifact, use an actual **image digest** instead of a mutable tag. Tag references are used in examples for readability.

### 16.1. Readiness vs. Liveness

- **Readiness:** Should this Pod receive new requests? When unready, the endpoint must accurately reflect serving capability.
- **Liveness:** Is the process stuck in an unrecoverable state requiring a restart?
- **Startup probe:** Useful for slow-starting apps; delays liveness/readiness evaluation appropriately.

A liveness probe that repeatedly calls the database can trigger mass restarts during a brief DB outage. A few seconds of dependency loss should not automatically restart the entire service. Design probes around application behavior and recoverability.

### 16.2. Resource Requests and Limits

`requests` help the scheduler decide where to place a Pod; `limits` cap resource consumption at runtime. The JVM must be sized and measured to fit within the memory limit, accounting for heap, metaspace, thread stacks, native memory, and overhead. If the limit is too tight, the container may be OOMKilled even when a heap dump does not reflect total memory consumed.

Do not blindly copy `512Mi` and `768Mi` into production. Measure startup, steady state, peak, GC, and concurrent request load.

### 16.3. Rolling Updates Do Not Guarantee Business Rollback

A `RollingUpdate` replaces Pods incrementally, reducing disruption if readiness is accurate and capacity is sufficient. However, if a new image runs an incompatible migration or emits events old consumers cannot parse, rolling back the image alone will not recover the system. Check API/message contracts and follow expand-contract database migrations.

## 17. Ensuring Images Handle Shutdown Properly

During orchestration, when a Pod is replaced or scaled down, the application receives a termination signal and gets a grace window to stop.

Desired behavior:

~~~text
Pod receives termination request
    |
    v
Readiness endpoint fails / stops accepting new requests
    |
    v
Finish in-flight requests within budget
    |
    v
Close connections and workers in order
    |
    v
Process exits before grace period expires
~~~

In practice, events across EndpointSlices, load balancers, and hooks are not instantaneous; do not rely solely on a "sleep 5 seconds" command to drain all traffic. Test real request paths, retries, and drain timings.

With Spring Boot, configure graceful shutdown and shutdown-phase timeouts alongside Kubernetes `terminationGracePeriodSeconds`. For message consumers, stop polling new messages, finish or safely hand off in-flight work for redelivery, and commit/ACK per contract.

Packaging also affects this: exec-form `ENTRYPOINT` delivers signals directly to the JVM. If using a shell wrapper script, use `exec` or forward signals so the shell does not sit at PID 1 and swallow SIGTERM.

## 18. Release Management, Rollout, and Rollback

Every release should have an accurate record:

~~~text
Service: order-service
Version: 1.8.2
Source: commit X
Image: registry.example.test/apps/order-service
Digest: sha256:<retrieved-from-registry>
Stage approval: passed
Production deploy: revision Y
Previous digest: sha256:<previous-digest>
~~~

**Rollouts** can be rolling updates, canary, or blue/green depending on risk. For canary rollouts, route a fraction of traffic to the new image and monitor error rates, latency, business metrics, and critical dependencies before expanding.

**Rollbacks** should restore a known digest and compatible configuration. Consider factors beyond the image itself:

- Are database migrations already applied still compatible with the older binary?
- Can events emitted by the new version still be processed by older consumers?
- Do secrets/configs changed during the release still work with the older version?
- Do external side effects (payments, emails) require reconciliation?
- Are autoscaling, capacity, and resource limits adequate for the older version?

Do not immediately delete the previous image while it falls within the approved rollback window. Retention policies should balance storage cost against recovery needs.

## 19. Common Image Packaging Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using `latest` tag for production releases | Cannot identify exact running content | Pin digests and maintain release records |
| Overwriting old tags/versions | Builds and rollbacks lose traceability | Immutable releases and registry policies |
| Copying the entire repository into runtime | Leaks source, logs, caches, or secrets | Multi-stage builds, `.dockerignore`, filesystem checks |
| Using a JDK image at runtime when only a JRE is needed | Larger images and unnecessary tools | Use an appropriate runtime base image |
| Running containers as root by default | Increases blast radius if exploited | Non-root user and security context |
| Passing secrets via `ARG`/`ENV` in Dockerfile | Leaks via metadata, cache, and logs | Runtime secret injection or short-lived build secrets |
| Testing only the JAR without running the image | Misses entrypoint, permission, and OS/runtime issues | Startup smoke tests on the final image |
| Readiness pointing to a nonexistent endpoint | Pods remain permanently NotReady | Test and configure probes accurately |
| Liveness calling an unstable dependency | Restart storm when the dependency fails | Separate readiness from liveness |
| Undefined SIGTERM behavior | Dropped requests or interrupted message processing | Graceful shutdown tests |
| Building only `amd64` when the cluster has `arm64` nodes | Pods fail to start on mismatched nodes | Multi-platform build/test or node scheduling rules |
| Ignoring base image updates | Leaves patched vulnerabilities exposed | Monitor and proactively rebuild |
| CI using long-lived admin registry tokens | High impact if CI is compromised | Least privilege and short-lived credentials |
| Enabling scans with no owner for findings | Alerts pile up, unclear release policy | Blocking/exception rules and remediation SLAs |

## 20. Practical Scenario: From Commit to Production

A team owns three services: Order, Inventory, and Payment. They need to release Order 1.8.2 independently after fixing a timeout bug.

### Step 1 — Lock Inputs

Record the exact commit, Gradle/JDK versions, and dependency lockfile. Identify the approved base image by digest. Do not build from a mutable branch without locking the resolved commit.

### Step 2 — Run Application Tests

Run appropriate unit and integration tests, ensuring the resulting JAR comes from the exact source revision. If using a multi-stage Dockerfile, tests can run in the build stage, while the pipeline still archives test results and audit logs.

### Step 3 — Build Image

Use the multi-stage Dockerfile. Tag with version/revision metadata and push to the registry using scoped CI credentials. Record the digest returned by the registry after push.

### Step 4 — Security Verification

Scan dependencies, OS packages, and the final image; generate an SBOM and provenance if required by policy. Sign or attach attestations per policy; handle findings exceeding thresholds.

### Step 5 — Smoke and Integration Tests on Final Image

Run the image with staging-like configuration and mock dependencies. Verify startup, readiness, non-root execution, request/response behavior, SIGTERM handling, resource usage, and absence of secrets.

### Step 6 — Promote

Deploy the exact reviewed artifact to staging. Once criteria pass, promote that same artifact to production using its verified digest; do not rebuild code just for changing environments.

### Step 7 — Canary or Rolling Update

Route a percentage of traffic through the new Order image while Inventory and Payment remain on their running versions. Monitor timeouts, retry counts, error rates, and business metrics. As long as runtime contracts remain compatible, the other two services do not need coordinated deploys.

### Step 8 — Recover If Needed

If the canary fails, roll back to the previous Order digest and verify database/event/config compatibility. Do not delete the faulty image before gathering investigative metadata; apply appropriate access and retention controls.

### Step 9 — Close Release Record

Log source revision, digest, version, CI run, test/scan outcomes, approvals, and deployed environment. Use this record during incidents to know the exact artifact serving requests.

## 21. Practice Exercises

### Exercise A — Write a Dockerfile for Spring Boot

A Java 21 service outputs a `bootJar` named `app.jar`. Write a two-stage Dockerfile: a build stage with JDK/Gradle and a runtime stage with only JRE/JAR. Run as non-root, avoid copying source code into runtime, and describe how to verify the final image boots properly.

**What to verify:** exact JAR from tested build, non-root runtime user, process receives signals, no secrets or build caches in the final image.

### Exercise B — Distinguish Tag and Digest

Order is deployed using the `staging` tag. The team pushes a new image under that tag without modifying the Deployment manifest. Explain why two nodes might pull different content, and design a digest-based release record/manifest to remove ambiguity.

### Exercise C — Design `.dockerignore`

A repository contains source code, `.git`, `.env`, `build/libs/app.jar`, test private keys, logs, and IDE metadata. For both "pre-built JAR" and "multi-stage build from source" workflows, design separate ignore rules that send only required files without leaking secrets.

### Exercise D — Promote an Image Across Three Environments

Dev, staging, and production have different database URLs. Design a build-once/deploy-many workflow, classify configs vs. secrets, specify digest selection, pull permissions, and evidence required before production approval.

### Exercise E — Java Container OOMKilled

An image runs locally but gets OOMKilled in Kubernetes with a small memory limit. List the JVM/OS metrics to inspect, distinguish heap from native memory, and propose a load-test-driven process to tune limits and requests.

### Exercise F — Compromised Registry or Modified Image

A release tag was re-pushed outside CI. Describe how to detect the digest mismatch, verify signatures/provenance, restrict push permissions, enforce tag immutability, and recover to a verified artifact.

### Exercise G — Rollback After Schema Changes

Order image 1.9.0 ran a database migration and now must roll back to 1.8.2. Identify conditions that make an image rollback unsafe and propose an expand-contract strategy to support both old and new versions during the deployment window.

## 22. Key Takeaways

- **An image is a distribution artifact; a container is a running process from that image.** The registry manages and serves artifacts to runtimes.
- **Reproducible and auditable builds** require controlled source, toolchains, dependencies, and base images; clean tags alone are not enough.
- **Multi-stage builds and minimal runtimes** keep compilers, source code, and caches out of production images.
- **Never store secrets in images.** Environment-specific configuration is injected at runtime.
- **Tags are mutable; digests are content-addressed.** Production should record specific digests and approval evidence.
- **Security scanning, SBOMs, signing, and provenance** are complementary controls and do not replace runtime privilege restrictions.
- **Readiness, liveness, startup, resources, and graceful shutdown** determine how well an image operates under orchestration.
- **Promotion and rollback** must follow verified artifacts while accounting for databases, events, and configuration.
- **Each service maintains its own image release cadence** as long as inter-service contracts remain compatible.

A disciplined image management process turns build output into a traceable, tested, and rollback-ready deployment unit. Microservices teams can then release independently while preserving observability, consistency, and security controls across the whole system.
