# Building Immutable Artifacts and Recording Build Provenance

## 1. Why Do Microservices Need Immutable Artifacts?

A microservice is often built multiple times a day, run across multiple environments, and deployed by independent pipelines. When a production incident occurs, the first question is not just "which version is running?" but:

- **Which exact bytes** were deployed into the environment?
- Which commit, pipeline, and builder produced that artifact?
- Which dependencies, base images, and build tools were involved?
- Is there evidence that the artifact passed tests, security checks, and approvals before deployment?
- Can we re-run the previous stable release using the exact stored artifact?

If an image tag such as `catalog-service:latest` is overwritten, two deployments under the same name may pull different contents. If staging and production each rebuild from the same Git branch, the two environments may run different bytes because dependencies shifted, build tools changed versions, or external inputs changed.

An **immutable artifact** is a build output whose content is identified by an identifier independent of mutable names—typically a **cryptographic digest**. **Build provenance** is a structured record describing *who/what built the artifact, from which source, and with which inputs and processes*. Both concepts complement each other: the digest identifies **what** was built; provenance supplies evidence of **how it was built**.

Lesson objectives:
1. Distinguish tags, versions, digests, checksums, signatures, SBOMs, and provenance.
2. Build a pipeline that produces an artifact once and promotes that exact artifact across environments.
3. Record the chain linking source commit to build, artifact, tests, and deployment.
4. Establish policies to verify provenance and signatures at release gates.
5. Recognize the limits of immutability, build reproducibility, and software supply-chain attack vectors.

## 2. Foundational Concepts

| Concept | Question Answered | Meaning in Releases |
| --- | --- | --- |
| Source revision | What state was the source code in? | Commit SHA pins the built snapshot; branch names can move |
| Version | What do users call this release? | Example `1.8.3`; convenient for releases and compatibility |
| Artifact | What is being deployed? | Built JAR, OCI image, package, or bundle |
| Tag | Where does a human-friendly name point? | Example `catalog:1.8.3`, `catalog:stable`; many registries allow moving tags |
| Digest | What hash represents the content or manifest? | Example `sha256:...`; references artifacts by content |
| Checksum | Did bytes change during transfer/storage? | Detects tampering/corruption, though a checksum without a separate trust root can still be altered |
| Digital signature | Who or which workload identity signed it? | Verifies integrity and signing origin against a trust policy |
| Build provenance | By what process was the artifact created? | Binds subject digest to source, builder, invocation, and dependencies |
| SBOM | What components are inside the artifact? | Inventory of packages/dependencies for managing vulnerabilities, licenses, and impact |
| Attestation | Who vouches for a structured statement about the artifact? | Can carry provenance, test results, or other inspection claims |
| Release record | Why and when was it deployed? | Links digest, environment, promotion decision, and rollout outcome |

**Immutable differs from reproducible.** An artifact stored by digest is a uniquely identified content object. However, the same commit can yield two artifacts with different digests if builds embed timestamps, nondeterministic file ordering, or dynamic dependencies. A reproducible build is the ability to regenerate identical bytes from identical sources and defined inputs; it is a valuable complementary property, though not a prerequisite for using immutable artifacts.

**Digest differs from signature.** A hash proves two copies share identical bytes under a hash algorithm. A signature uses identity and trust relationships to answer whether an artifact or attestation was issued by an authorized builder or entity. Never treat a "signed" tag as sufficient if the signature is not bound to a specific digest.

## 3. Evidence Chain Model from Commit to Production

~~~mermaid
flowchart TD
    A[Source repository<br/>Commit SHA] --> B[Authenticated CI runner]
    C[Locked toolchain and<br/>dependencies] --> B
    B --> D[Build and test]
    D --> E[Immutable artifact<br/>OCI digest or JAR checksum]
    D --> F[Provenance attestation]
    D --> G[SBOM and scan results]
    E --> H[Registry/artifact repository]
    F --> H
    G --> H
    H --> I{Verify release policy}
    I -- Failed --> X[Block promotion or deployment]
    I -- Passed --> J[Deploy to staging by digest]
    J --> K[Deploy to production by same digest]
    K --> L[Release record + telemetry]
~~~

Chain of custody to preserve:

`repository@commit → build-run/builder → artifact digest → test evidence → promotion decision → deployment digest`

A record containing only "version 1.8.3" is insufficient for traceability. Version names can be misassigned, tags overwritten, and artifacts rebuilt. A release record must retain both the **content identifier** and the **release decision context**.

For example, when `catalog-service` fails, the system retains:

- Source: `git.example/team/catalog`, commit `8fa12cd...`.
- CI workflow/run: `build-catalog`, run `#1842`, CI builder identity.
- Artifact: `registry.example/catalog@sha256:<digest>`.
- Evidence: test report, provenance attestation, SBOM, scan results.
- Deploy: staging at 09:00, production at 11:00, both using the identical digest.
- Rollout: approving person or policy, canary percentages, metrics, and outcome.

The placeholder digest above is an **illustrative placeholder**, not a real digest. Never use placeholder strings as real deployment references.

## 4. Four Design Principles

### Principle 1: Build Once, Promote Many Times

CI creates an artifact from a pinned revision. CD promotes that exact artifact across integration, staging, and production. Environments may differ in URLs, credentials, or resource limits, yet **never alter the artifact's bytes**. Configuration changes require separate source control and release records.

Use:

`registry.example/catalog-service@sha256:<verified-digest>`

Be cautious with:

`registry.example/catalog-service:latest`

A deployment command referencing a tag can resolve to different contents on a subsequent run. Tags can be attached for human readability, but rollouts should pin by digest.

### Principle 2: Build Inputs Must Be Deterministic

Explicitly record the source revision, dependency lockfile or resolved graph, base image digest, toolchain/JDK/Gradle version, compiler flags, and build arguments affecting output. Avoid self-mutating inputs such as `latest`, unlocked version ranges, `SNAPSHOT`, or `curl | bash` fetching scripts dynamically at build time.

### Principle 3: Evidence Must Be Generated by a Trusted Identity

Provenance generated and signed by a managed CI runner holds far more weight than a hand-written JSON file from a developer. Builder identity, workflow permissions, source repository, and branch protections must be controlled. Signatures only matter when the verifier validates **both the right identity and the right subject**.

### Principle 4: Verify Before Permitting Deployment

Do not merely generate evidence and archive it. CD policies or admission controllers must check the digest, signature, provenance subject, builder identity, source repository, allowed revision, and mandatory check results. Failures must block release or go through an authorized, logged exception workflow.

## 5. Preserving Immutability in the Artifact Registry

For OCI images, a digest typically hashes a **manifest or image index**. The digest of a multi-architecture image index differs from the manifest digest for `linux/amd64` or `linux/arm64`. Deployment and verification policies must agree on which subject type is inspected. For JARs or ZIPs, checksums are generally computed directly over file bytes.

Immutability must be enforced in both storage and usage:

1. Enable immutable release tag policies where supported by the registry.
2. Restrict unauthorized deletes or overwrites; separate upload, promote, and delete permissions.
3. Reference digests in deployment manifests, Helm values, or GitOps revisions.
4. Keep historical mappings of version ↔ tag ↔ digest. Tags help lookup; digests identify content.
5. Configure retention and garbage collection policies so artifacts needed for rollback are not purged from the registry.
6. Separate experimental builds from artifacts approved for production release.

**Note:** A digest proves referenced content has not changed, but does not guarantee the artifact will remain stored forever. A registry might delete objects due to retention policies, operational mistakes, or lost access. Verifying artifact retrievability is part of rollback planning.

## 6. Preparing the Build Environment for a Java Service

Example of a Spring Boot service `catalog-service` producing an executable JAR and packaging an OCI image. The directory structure and Gradle tasks below are illustrative; adapt to your actual module layout.

~~~text
catalog-service/
├── src/
├── build.gradle
├── gradle.lockfile
├── Dockerfile
└── deployment/
    ├── staging/
    └── production/
~~~

At the dependency and toolchain level:

- Pin Gradle Wrapper, JDK toolchain, and plugin versions; verify they originate from trusted sources.
- Enable dependency locking for configurations actually used in the build; store the lockfile in source control.
- Use dependency verification/checksums where appropriate to detect tampered dependency artifacts.
- Prohibit `version = "+"` or dynamic versions on main release paths.
- Pin base images by verified digest; update digests intentionally on a schedule rather than silently pulling "latest".
- Distinguish clearly between build-time source dependencies and runtime dependencies packaged into the image.

Example CI commands producing a JAR:

~~~bash
./gradlew --no-daemon clean test bootJar
sha256sum build/libs/catalog-service.jar
~~~

This command is **illustrative only**: actual JAR filenames and tasks may vary. If the JAR filename includes versions or classifiers, capture the output path from build metadata rather than guessing filenames. The JAR hash describes only the JAR; the production artifact may be an OCI image bundling the base image, runtime, and filesystem configuration, so record the image digest as well.

Illustrative Dockerfile consuming the built JAR:

~~~dockerfile
# Use a vetted base image pinned by digest in real pipelines.
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY build/libs/catalog-service.jar /app/app.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

The `FROM` line uses a tag for readability; for production releases, replace it with `@sha256:<approved-base-digest>` and record that exact base digest in provenance. Never include secrets, access tokens, or `.env` files in the build context. Use a `.dockerignore` and minimal runtime privileges. If using multi-stage builds, record the builder image/toolchain and inputs for every stage.

## 7. A Reference Pipeline

Assume CI is authorized to build from a protected branch. Logically independent steps:

~~~yaml
pipeline: catalog-build
source:
  repository: git.example/team/catalog-service
  revision: exact_git_commit_sha
stages:
  - name: verify-source
    checks: [protected-branch, code-review, pinned-toolchain]
  - name: test
    checks: [unit-test, integration-test, contract-test]
  - name: build
    outputs: [jar, oci-image]
  - name: inspect
    outputs: [sbom, dependency-scan, image-scan]
  - name: publish
    outputs: [oci-digest, immutable-release-record]
  - name: attest
    outputs: [signed-provenance]
  - name: promote
    requires: [all-mandatory-checks-pass, verify-provenance]
    target: staging
~~~

This is a **descriptive model**, not an executable YAML file for GitHub Actions, GitLab, or Jenkins. Publish and attest steps may follow different ordering depending on platform capabilities; the core point is that attestations must bind to the **published artifact's digest** and accompany the artifact before CD permits deployment.

Concrete execution sequence:

1. CI checks out the exact commit and verifies branch policies and workflow permissions.
2. Runs build/tests in an isolated environment with controlled dependencies and toolchains.
3. Builds the JAR and OCI image, capturing the registry-returned digest after pushing.
4. Generates an SBOM for the artifact or image contents, linked to the digest.
5. Issues a provenance attestation from an appropriately authenticated CI system bound to the subject digest.
6. Signs the artifact/attestation via a mechanism trusted by the organization.
7. CD queries evidence for the digest, verifies policy compliance, and deploys using the digest.
8. Monitors the rollout; records the deployment digest, verification results, approver, and final outcome.

**Never rebuild in CD.** If an environment variable or setting changes, record the configuration version alongside the artifact digest. A well-identified release is typically the pair `artifact digest + deployment/config revision`, since identical images can behave differently under different configurations.

## 8. What Does Build Provenance Contain?

A provenance attestation typically contains a **subject** (artifact digest) and a **predicate** describing the build process. Standard formats like in-toto attestations and SLSA provenance enable structured data exchange; exact fields depend on the standard version and CI capabilities.

Key information groups:

| Group | Contents to Store |
| --- | --- |
| Subject | Artifact name and actual generated digest |
| Source | Repository URI, commit SHA, source input metadata |
| Builder | Build system identity, runner environment, workflow type |
| Invocation | How the pipeline was triggered, permitted build parameters |
| Materials/dependencies | Base image, key dependencies, toolchain, input resources |
| Run metadata | Build ID, timestamps, status, re-query references |
| Signature/identity | Signer/workload identity evidence and verification policy |
| Links to evidence | SBOM, test/scan reports, and approval records bound to digest |

Example **illustrative object explaining concepts**, not an exact SLSA/in-toto schema ready to feed directly into a verifier:

~~~json
{
  "subject": {
    "name": "registry.example/catalog-service",
    "digest": "sha256:<actual-artifact-digest>"
  },
  "source": {
    "repository": "git.example/team/catalog-service",
    "revision": "8fa12cd..."
  },
  "builder": {
    "identity": "ci.example/workflows/catalog-build",
    "runId": "1842",
    "toolchain": "JDK-21-and-pinned-Gradle"
  },
  "inputs": {
    "baseImageDigest": "sha256:<base-image-digest>",
    "dependencyLock": "gradle.lockfile@<git-revision>"
  },
  "evidence": {
    "sbom": "reference-to-attached-sbom",
    "tests": "reference-to-test-report"
  }
}
~~~

Never automatically assume JSON like the above is trustworthy. Anyone can hand-craft an arbitrary "provenance" file. Evidentiary value arises only when the format is verified, signatures/identities are valid, data was emitted by an authoritative build system, and the subject digest matches the artifact being deployed.

**Never record secrets in provenance.** Build arguments, environment variables, private URIs, and logs can expose sensitive data. Record only the minimum metadata needed for verification and keep internal copies properly access-controlled. Even hashes of secrets can leak information when the value space is small; keep secrets out of material lists.

## 9. Trusting Provenance and Verifying Signatures

Verification must distinguish four questions:

1. **Integrity:** does the artifact or attestation digest match the copy being used?
2. **Authenticity:** does the signature verify a trusted builder/key/workload identity?
3. **Authorization:** is that identity authorized to build and release *this service* from *this repository/branch/workflow*?
4. **Policy compliance:** do the commit, dependencies, scan results, and pipeline type satisfy environment requirements?

A valid signature from an identity outside the allowlist is **insufficient**. A valid attestation for digest A cannot authorize deploying digest B. When signing via short-lived identities like OIDC, enforce exact issuer and identity claims in policy; never trust every account under the same CI provider.

Common technology options:
- **Sigstore/Cosign:** supports signing and verifying OCI artifacts/attestations via keys or identities; requires configuring trust roots and policies.
- **in-toto/DSSE:** wraps attestations, binding signed payloads to specific content types.
- **SLSA provenance:** specification and trust model for evaluating build integrity, complementing—not replacing—organizational operational policies.
- **OCI artifacts/referrers:** attaches supporting evidence alongside images within the OCI ecosystem.

Not all registries and pipelines support these mechanisms equally. Test publishing, querying, retaining, and verifying attestations when images are mirrored across registries. **Do not infer a specific SLSA level merely because a provenance file or signature exists.** Assurance levels also depend on builder isolation and tamper resistance.

### Example Release Policy

A production rule might require:

~~~text
ALLOW DEPLOY when
  artifact_digest == verified_subject_digest
  AND provenance_signature_is_valid
  AND builder_identity IN approved_builder_identities
  AND source_repository == approved_service_repository
  AND source_revision_is_allowed
  AND required_tests_passed_for_this_digest
  AND critical_security_policy_is_satisfied
  AND deployment_target_is_authorized
ELSE DENY
~~~

This is **policy pseudocode**. Implementation must specify how signed data is evaluated, trusted test sources, vulnerability database freshness, time-bound exceptions, and fail-closed behavior if verification services are temporarily unreachable. In production, the default should deny unverified artifacts unless an authorized, audited incident/exception mechanism is invoked.

## 10. SBOMs, Provenance, and Scan Results Are Three Distinct Types of Evidence

An **SBOM (Software Bill of Materials)** lists an artifact's components, commonly exported in SPDX or CycloneDX format. It answers: "Which libraries and versions does the catalog-service image contain?" An SBOM alone does not explain who built it or whether it was approved.

**Provenance** answers: "From which revision and builder was this image created?" It does not itself prove all dependencies are vulnerability-free.

A **scan report** records comparisons of dependencies/images against security or policy criteria; scan status can change whenever new vulnerabilities are disclosed. Passing a scan yesterday does not guarantee the artifact still meets policy today.

A solid design binds all three to the same digest to enable:
- Tracing affected production services when a new CVE emerges.
- Mapping deployed workloads back to source commits and build runs.
- Avoiding reliance on scan results from a different digest simply because two images shared a tag.
- Triggering rebuilds/remediation when new vulnerabilities appear, then publishing a new digest rather than overwriting the old one.

An SBOM generated by build tooling may omit OS packages, native binaries, or dynamically loaded runtime dependencies. Define SBOM scope clearly and combine appropriate detection methods; never treat a package list as an absolute guarantee.

## 11. Deterministic Builds, Reproducibility, and Sources of Divergence

An independent verifier may rebuild the same source and compare output digests. To make this feasible, control build determinism:

| Nondeterministic Source | Consequence | Mitigation |
| --- | --- | --- |
| Timestamps in archives/manifests | JAR hashes differ despite identical source | Configure reproducible archives and normalize timestamps |
| Unstable file ordering | ZIP/JAR byte differences | Sort entries and stabilize input ordering |
| Dynamic dependencies | Subsequent build pulls newer libraries | Lock dependencies; verify checksums |
| Base image referenced by tag | Runtime contents drift | Pin digests and update deliberately |
| Self-updating plugins/toolchains | Compiler/packager version changes | Pin versions and distribution sources |
| Runner locale/time zone | Generated code, docs, or tests diverge | Fix locale/time zone where relevant |
| Random seeds/build paths | Artifacts embed environment-specific values | Strip environment metadata or control seeds |
| External input fetch timing | Resource differs between builds | Vendor/cache inputs and verify checksums |

In Gradle, reproducible archives can be configured on relevant tasks; illustrative Groovy DSL example:

~~~groovy
tasks.withType(AbstractArchiveTask).configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
~~~

Exact syntax may depend on Gradle version and task type, so verify in the actual project. Even if a JAR is reproducible, an OCI image can still produce differing hashes due to manifest metadata, layer ordering, builder versions, or base images. Clearly define **which unit** is being compared: JAR bytes, image manifest, or image index.

A non-reproducible build can still be released safely if the final artifact is verified and kept immutable. However, unexplained divergence undermines independent verification, so monitor and reduce nondeterminism over time.

## 12. Defending the Supply Chain Against Attack Scenarios

### Scenario A: Tag Overwritten After Testing

CI tests `catalog:release` at 10:00. At 11:00, someone with push rights updates the tag to point elsewhere. CD runs at 12:00, pulls `catalog:release`, and deploys untested bytes.

**Mitigation:** release gates bind tests/attestations to digests; CD deploys by digest; the registry prohibits overwriting release tags and restricts push permissions.

### Scenario B: Artifact Signed by an Unauthorized Builder

A pipeline in a fork builds an image containing malicious code and signs it with a key the verifier mistakenly trusts. The signature is cryptographically valid, yet the source is unauthorized.

**Mitigation:** allowlist builder identities, repositories, branches/refs, and workflow identities; protect privileged CI workflows; verify subject digests and trigger origins.

### Scenario C: Dependency Inputs Altered

A pipeline uses dynamic dependencies or downloads scripts from unpinned URLs. Rebuilding the same commit yields different code.

**Mitigation:** lock dependencies, verify checksums, pin external actions/tooling by commit/digest, and use trusted binary sources. Provenance records resolved dependencies to aid investigations.

### Scenario D: CD Rebuilds for Production

Staging tested image A. Production rebuilds from the same branch and receives image B due to a newer base image. The team mistakenly believes it promoted the approved build.

**Mitigation:** promotion pipelines read only digest A from the registry, verify A, and deploy exact digest A; forbid rebuild steps in CD.

### Scenario E: Provenance Exists, But the Builder Was Compromised

If a runner is compromised, an attacker can emit valid artifacts and attestations under that runner's identity. Having a signature does not guarantee the build environment was tamper-free.

**Mitigation:** use isolated, ephemeral runners where possible, least privilege, short-lived secrets, workflow controls, CI config change auditing, approval policies, and independent verification when warranted. Provenance assurance is bounded by builder security.

## 13. Release Manifests and GitOps Control

A release record can be authored and reviewed as a GitOps change:

~~~yaml
service: catalog-service
environment: production
release:
  version: "1.8.3"
  gitRevision: "8fa12cd..."
  image: "registry.example/catalog-service@sha256:<approved-digest>"
  provenance: "attestation-for-approved-digest"
  sbom: "sbom-for-approved-digest"
  buildRun: "catalog-build/1842"
rollout:
  strategy: canary
  pauseOnSloRegression: true
~~~

This YAML is **illustrative data**, not a valid Kubernetes Deployment manifest. GitOps translates reviewed configuration into workload specs and should verify on the cluster that the running image matches the intended digest.

Separate clearly:
- **Build record:** proves where the artifact came from.
- **Release decision:** proves who/what authorized deploying that digest.
- **Deployment record:** proves which digest the environment is actually running.
- **Runtime evidence:** proves the release is operating as expected.

In Kubernetes, deploying by image digest paired with admission policies prevents unapproved images from running. Account for sidecars, init containers, admission mutations, and image mirrors to know exact runtime components. Recording metadata via annotations/labels aids observability, but labels never replace cryptographic digest and attestation verification.

## 14. Promotion, Rollback, and Artifact Retention

A typical promotion strategy works as follows:
1. Dev/integration verifies artifact digest X alongside test evidence.
2. Staging deploys X and runs smoke and business tests.
3. Production re-verifies X and its provenance; starts a canary on a fraction of traffic.
4. Once signals meet criteria, expands traffic while keeping digest X.
5. If rollback is needed, redeploys previously stored and approved digest Y.

During rollback, **never rebuild the old version** from old source because outputs may differ from Y. Deploy the stored artifact Y, verify its signature/provenance, and confirm compatibility with the current data schema. Rolling back an image does not automatically undo destructive migrations, emitted events, or external side effects; rolling forward or disabling a feature flag may be required.

Retention policies should cover:
- Digests currently running across all critical environments.
- A sufficient set of recent stable releases for rollback.
- Artifacts/attestations required for investigations and audit compliance.
- Metadata mapping releases to evidence.
- Procedures to revoke and quarantine artifacts identified as malicious.

When copying images to another registry, manifest digests can generally be preserved if bytes and structure remain unchanged, though never assume every copy tool preserves manifests, signatures, or attestations. **Re-verify** after mirroring or promoting.

## 15. Designing Permissions and Responsibility Boundaries

| Role | Permitted Actions | Should Not Be Granted by Default |
| --- | --- | --- |
| Developer | Modify code, open PRs, view build evidence | Overwrite release artifacts or deploy directly to production |
| CI build identity | Check out allowed sources, build, test, push artifacts, issue attestations | Edit production policies or delete finalized releases |
| CD identity | Read artifacts, verify policies, deploy approved digests | Edit source/provenance or rebuild artifacts |
| Security/platform | Manage trust policies, registries, secrets/identities, and audits | Silently modify business code |
| Service owner | Own quality, rollouts, SLOs, and incidents | Bypass mandatory gates without an exception process |

Exact permissions depend on the platform, but the universal principle is **separating build, verification, and deployment privileges** proportional to risk. When sharing CI runners across services, ensure catalog credentials cannot publish or deploy order-service.

Maintain full audit trails for overrides. An emergency release may require an expedited path, yet must still identify the digest, owner, justification, exception expiration, and follow-up verification plan.

## 16. Step-by-Step Implementation Roadmap

**Phase 1 — Gain artifact visibility:** every build produces a commit SHA, build ID, and digest; CD deploys by digest; release history records running digests.

**Phase 2 — Stabilize inputs:** pin base images and toolchains, lock dependencies, normalize archives, and implement retention and digest-based rollbacks.

**Phase 3 — Attach evidence:** generate SBOMs, scan reports, and provenance attestations; link all to subject digests; enable signing and signature checks in staging.

**Phase 4 — Block invalid releases:** enforce verification in production deployment/admission; bind builder identity, source, workflow, test results, and approval authority.

**Phase 5 — Continuous operations:** test recovery capabilities, audit trust roots, handle missing attestations and mirrored images; review policies as new supply-chain threats or builders emerge.

Never enforce blocking policies in production before confirming pipelines reliably emit complete verification data and an exception remediation path exists. Roll out enforcement with dry-run testing and clear observability.

## 17. Metrics to Confirm the Solution Works

Measurable questions:

- What percentage of production deployments reference **digests** instead of tags?
- How many artifacts carry provenance/attestations and SBOMs bound to the correct digest?
- How many releases verify builder identity and source revision prior to deploy?
- Are any deployments running digests absent from release records?
- How quickly can a production pod/container be traced back to its commit, build run, and test results?
- Does a rollback retrieve the exact previously approved artifact?
- How many times have policies blocked artifacts from invalid sources, missing evidence, or mismatched digests?
- In reproducibility tests, what percentage of builds from identical sources and inputs yield identical digests?

Do not optimize solely for attestation volume. Quality comes from evidence generated on trusted builders, bound to exact subjects, and verified at gates capable of stopping risky deployments.

## 18. Practice Exercise

Suppose a system includes `catalog-service`, `checkout-service`, and `payment-service`. Catalog's pipeline currently deploys `catalog:latest`, staging builds from `main`, production rebuilds from `main`, and test reports state only "catalog build succeeded".

**Requirements:**
1. Redesign the pipeline so each commit produces exactly one immutable image and captures the image digest after publishing.
2. Propose mandatory build provenance fields, including at least subject digest, commit, builder identity, build run, and core inputs.
3. Distinguish SBOM from provenance and specify where each is stored and verified.
4. Design a release gate that rejects artifacts with mismatched subject digests, invalid signer identities, or unauthorized sources.
5. Write a staging/production release manifest using the **same digest** and two separate deployment records.
6. Describe a rollback plan when the previous image still exists but the database has already executed an irreversible migration.

**Follow-up scenario:** the next day, another build from the same commit produces a new digest. Identify potential inputs causing the difference and how to investigate. Never assume "malware" solely because digests differ: check toolchains, base images, dependencies, and archive metadata before drawing conclusions.

A strong solution demonstrates the complete traceability chain `commit → build-run → digest → attestation → release decision → deployed digest` and explains why digest promotion eliminates rebuild drift between staging and production.

## 19. Key Takeaways

- **Versions/tags are labels; digests identify artifact content.** Releases must bind to digests.
- **Build once, promote the exact artifact** so test environments and production execute identical approved bytes.
- **Provenance records build origin and process**, while SBOMs record components; signatures and verification policies give evidence teeth.
- **Builder identity, source revision, and subject digest** must be verified together. A valid signature from the wrong builder is insufficient to authorize a release.
- **Reproducibility is a complementary goal**, distinct from keeping an artifact immutable after creation.
- **Rollbacks require retained legacy artifacts and compatible data**; rebuilding an old tag is not a rollback.
- Microservice autonomy grows stronger when each team operates its own pipeline while sharing reliable supply-chain security and release evidence standards.
