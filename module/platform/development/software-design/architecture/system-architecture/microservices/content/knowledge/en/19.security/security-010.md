# Vulnerability, Dependency, and Deployment Artifact Provenance Management

In a microservices system, the source code written by the engineering team is only one part of the software put into operation. A deployment also includes direct libraries, transitive libraries, runtimes, OS packages inside containers, build tools, plugins, configurations, and numerous CI/CD processing steps. A vulnerability or unexpected change in any link can affect multiple services even when each service's business code has not changed.

**Vulnerability, dependency, and deployment artifact provenance management** is a continuous security operations capability: knowing precisely what components were built and deployed, detecting related risks, deciding on remediation based on real impact, and proving that running packages originated from trusted sources and build pipelines.

Three guiding questions run through this lesson:

1. **What is inside?** Inventory dependencies, versions, sources, and components of deployed artifacts.
2. **What are the risks and how are they handled?** Correlate vulnerabilities with environment, call paths, and exploitability; remediate with verification.
3. **Can this artifact be trusted?** Bind source code, build, artifact, and deployment through identities, signatures, provenance evidence, and verification policies.

This is a software lifecycle concern that cannot be solved by running a single scanner once before release.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish direct dependencies, transitive dependencies, build components, and components present at runtime.
- Explain the differences among a component inventory (**SBOM**), vulnerability scan results, artifact signatures, and **provenance/attestation**.
- Design a workflow to detect, triage, prioritize, remediate, and verify vulnerabilities across multiple microservices.
- Build deployment-gating policies based on risk and evidence while managing time-bound exceptions.
- Link commits, build configurations, dependencies, releases, image digests, and running versions.
- Describe how to prevent dependency confusion, package tampering, and post-scan artifact substitution.
- Respond effectively when a vulnerable dependency or unverified-provenance artifact is discovered.

## 2. Attack Surface of the Software Supply Chain

Consider a hypothetical release pipeline for a Java service:

~~~text
Source repository (commit)
          |
          v
    CI build job  -----> Gradle plugins / build tools
          |
          v
 Resolve dependencies ---> Package repositories
          |
          v
   Compile + test
          |
          v
  Application JAR ------> SBOM + scan result
          |
          v
  Container build ------> Base image + OS libraries
          |
          v
 Image registry (digest)
          |
          v
   Deployment cluster --> Pod / workload running image digest
~~~

If a library receives a new version, a build plugin is swapped, a base image changes contents, or an artifact is modified after scanning, the actual running code may diverge from expectations. Therefore, inspecting source code alone cannot prove deployment integrity.

For example, the same vulnerable library can appear through several paths:

- Order Service declares library A directly.
- Inventory Service does not declare A, yet framework B pulls A into runtime.
- Payment Service runs a different version of A in an older image.
- A CI code-generation tool uses A, yet A never enters the application runtime.

Risk, exploitability, and remediation differ across these four situations. Processes must track **exact component, exact version, exact presence location, and exact running artifact**.

## 3. Distinguishing Components, Vulnerabilities, and Evidence

| Concept | Question Answered | Limitations to Understand |
|---|---|---|
| Dependency inventory | What does the system depend on? | Declared lists may not reflect resolved versions or actual runtime contents. |
| Dependency graph | Which component pulls which component into the app? | Inspect the right configuration/scope; compile and runtime can differ. |
| SBOM (Software Bill of Materials) | Which components are inside an artifact or app? | An SBOM is an inventory; it does not prove components are safe or artifacts are trustworthy. |
| SCA (Software Composition Analysis) | Which dependencies have known vulnerabilities or license issues? | Results depend on vulnerability feeds and package-matching accuracy. |
| CVE / advisory | Which vulnerability was published and which versions are affected? | Advisories may lack detail, get updated, or not apply to every usage pattern. |
| CVSS | What is the technical severity of the vulnerability? | CVSS alone cannot dictate remediation priority for a specific service. |
| EPSS / known exploited lists | What extra signals indicate real-world exploitation likelihood? | Prioritization signals; do not replace assessing service exposure and impact. |
| Artifact signature | Who or which key/identity signed the artifact's bytes? | A signature does not guarantee bug-free code or that the signer is trustworthy. |
| Provenance / attestation | From which source, tools, and build process was this artifact produced? | Must verify evidence issuer and predicate contents; never trust unverified claims. |
| Deployment inventory | Which exact digest is running where across clusters? | Tags are mutable; record digests or immutable content identifiers. |

These artifacts complement each other. A validly signed image can still embed an exploitable dependency. A complete SBOM can still come from a compromised build pipeline. A clean scan today can become outdated tomorrow when new vulnerability advisories emerge.

## 4. Managing Dependencies According to What Actually Runs

### 4.1 Direct and Transitive Dependencies

In Java/Gradle, direct dependencies are declared by the module; transitive dependencies are pulled in by other dependencies. Example:

~~~text
checkout-service
  +-- web-framework:version-X
  |     +-- http-server:version-Y
  |     +-- json-library:version-Z
  +-- resilience-library:version-P
  +-- database-driver:version-Q
~~~

Suppose an advisory affects `json-library:version-Z`. The Checkout team must know which `web-framework` brought it in and which version actually won during conflict resolution.

To inspect this in a Gradle project, run:

~~~powershell
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency json-library --configuration runtimeClasspath
~~~

On Windows, use `gradlew.bat` if your shell does not invoke Unix wrapper syntax. In multi-module builds, specify the project path as needed. These commands illustrate inspecting a typical Gradle project without assuming specific module paths.

A dependency appearing in the dependency tree does not prove its vulnerability can be triggered. Investigate how the library is used, the actual build, and whether attackers can reach the affected code path. However, **not finding a call path** is insufficient by itself to prove zero exploitability forever.

### 4.2 Classifying Dependency Scopes

Never lump every component into one context-free list:

- **Runtime dependencies:** loaded or packaged when the application runs.
- **Build dependencies:** Gradle, plugins, code generators, compilers, and tools executed by CI.
- **Test dependencies:** may sit outside release artifacts, yet still execute inside CI with access to job data and secrets.
- **Container / OS dependencies:** base packages, JDK runtime, OS libraries, and CLI tools in the image.
- **Deployment dependencies:** sidecars, monitoring agents, admission controllers, or deployment tools capable of affecting workloads.

Analysis tooling must tag each finding with its layer; never treat a flaw existing solely in a test utility identically to a library parsing public Internet traffic. Conversely, a flaw in a build plugin can be critical if the plugin runs with artifact-publishing privileges.

### 4.3 Locking Versions and Preventing Unexpected Changes

A trustworthy release must explain which dependencies were chosen. Typical controls:

1. Declare versions intentionally; restrict wildcards, dynamic versions, and uncontrolled snapshots in releases.
2. Use build-tool dependency locking and commit lockfiles to the repository when the project adopts that strategy.
3. Use dependency verification or checksums/signatures to detect package bytes differing from trusted values.
4. Control repository resolution: internal/external sources, priority order, allowed namespaces, and publish permissions.
5. Update regularly in small, tested batches rather than upgrading years of drift all at once.
6. Record Java/toolchain versions, build configs, and plugin versions for traceability.

**Dependency locking** answers "which version was resolved"; **dependency verification** helps answer "do downloaded bytes match approved metadata". Both solve distinct problems. Lockfiles also do not replace checking known vulnerabilities.

## 5. SBOM: Knowing What an Artifact Actually Contains

An SBOM is a machine-readable inventory of software components and their relationships. Common formats include **CycloneDX** and **SPDX**. A useful microservice SBOM must attach to a specific build or artifact, rather than serving as a generic repository-wide list.

Recommended fields when supported by tooling:

| Field | Why Needed |
|---|---|
| Package name, ecosystem, version | Unambiguously identify components for advisory matching. |
| Package URL (`purl`) / equivalent identifier | Prevent confusion among identically named packages across ecosystems. |
| Hash or content digest | Correlate components against produced/received bytes. |
| Supplier / package source when available | Aid supply-chain forensics and source trust assessment. |
| Dependency relationships | Trace through which path an affected package entered the app. |
| Artifact/image digest | Bind the inventory to an exact immutable release. |
| SBOM generator tool, version, timestamp | Track inventory provenance and assess freshness. |

**Distinguish two SBOM generation points:**

- **Source/build SBOM:** generated from manifests and the resolved dependency graph during build. Helpful for language-ecosystem relationships, yet may miss OS packages or files added later to the container image.
- **Artifact/image SBOM:** analyzes packages actually present inside the built JAR or container image. Helpful for output verification, though shaded or stripped libraries may lack identifying metadata.

Combining both views reveals discrepancies. Never claim an SBOM is "100% complete" simply because the generator exited cleanly.

Human-readable illustrative record (not an official CycloneDX/SPDX schema):

~~~yaml
artifact:
  name: checkout-service
  image: registry.example/checkout@sha256:<image-digest>
  source_commit: <git-commit>
sbom:
  format: CycloneDX
  generated_from: built-container-image
  components:
    - name: json-library
      ecosystem: maven
      version: version-Z
      direct: false
    - name: runtime-jdk
      ecosystem: container
      version: release-R
~~~

When storing SBOMs, ensure operators can trace from deployment to image digest and from image digest to its matching SBOM. If an image changes after SBOM generation, regenerate the SBOM or prove it corresponds to the new artifact.

## 6. Vulnerability Detection Does Not Stop at One Scanner

A vulnerability management program typically draws from multiple feeds: package maintainer advisories, CVE records, ecosystem databases like OSV, package-hosting platform advisories, runtime vendor notices, and catalogs of actively exploited vulnerabilities. Each feed differs in coverage and update latency.

Suggested workflow:

~~~text
Resolved dependency + SBOM + deployed artifact
                    |
                    v
          Advisory / vulnerability feeds
                    |
                    v
      Match: package + version + ecosystem
                    |
                    v
   Normalize / deduplicate / collect evidence
                    |
                    v
  Determine exposure + reachability + business impact
                    |
                    v
      Prioritize -> Fix / Mitigate / Exception
                    |
                    v
     Rebuild -> Rescan -> Redeploy -> Monitor
~~~

Scan findings should capture at minimum: finding ID; component and version; advisory/CVE; affected and fixed versions; presence layer (source, build, JAR, image); related service/artifact; discovery timestamp; evidence path; owner; status and due date.

**Common data pitfalls:**

- Tooling misidentifies identically named packages across different ecosystems.
- OS/distro vendors backported a patch, yet version strings do not reflect the patch level.
- One CVE has multiple advisories or gets revised after scan time.
- Source dependency graph diverges from the deployed artifact.
- A package layer is missed because the SBOM scanned Java libraries while ignoring OS packages.
- A CVE is marked "fixed" because a newer version string exists, while production still runs an old digest.

When uncertain, consult upstream advisories, package metadata, and actual artifact evidence to confirm scope. Never delete a finding merely because a second feed has not listed it yet.

## 7. Prioritizing by Exploitable Risk

A "Critical" label alone cannot dictate work order when operating hundreds of services. Conversely, a "Medium" finding on an Internet-facing component under active exploitation may demand immediate action.

Assess each finding across at least five factors:

1. **Technical severity:** impact on confidentiality, integrity, and availability; CVSS is one signal.
2. **Real-world exploitation evidence:** whether reliable public exploits exist, active exploitation is observed, or it appears on trusted exploited-vulnerability catalogs.
3. **Exposure:** Internet-facing endpoint, internal API, batch job, CI tool, or inactive library; whether required access is reachable.
4. **Business impact:** sensitive data, payments, identity, blast radius across services, environments, and customers.
5. **Remediability and compensating controls:** whether a patch exists, whether upgrading introduces operational risk, or whether traffic/features/attack paths can be blocked immediately.

Illustrative prioritization table:

| Finding | Published Severity | Real-World Context | Example Decision |
|---|---|---|---|
| Exploited flaw in a library parsing public requests | High | Call path accepts untrusted input, Internet-facing system | Urgent fix; consider blocking attack path while patching. |
| CVE in a build plugin running with publish rights | Medium | Plugin processes external inputs and job holds release permissions | High priority due to supply-chain takeover risk. |
| CVE in an optional dependency absent from runtime artifacts | High | Declared solely in test scope | Verify CI/test scope; do not misclassify as runtime risk. |
| OS package with advisory, vendor-backported fix | High | Image uses patched OS build | Record vendor/distro evidence; ensure scanner recognizes backports. |
| Vulnerability with no upstream fix | High | Feature actively used and exposed | Apply mitigations, monitor continuously, and set re-evaluation deadline. |

Set SLAs based on internal policy and risk. For instance, policy may require actively exploited Internet-facing findings to be triaged same-day, while findings proved absent from runtime follow regular cycles. These are **policy examples**, not universal timelines or compliance guarantees.

### 7.1 What Does Reachability Mean?

Reachability asks whether vulnerable code can actually be invoked under conditions required for exploitation. Static tools signal method calls and entry points, yet reflection, dynamic loading, serialization, configuration, and async flows prevent conclusions from always being certain.

Lower priority only with sound evidence. Never use "no call path found" as sole justification for permanent exemption.

### 7.2 Managing Time-Bound Exceptions

A valid exception should capture:

~~~yaml
finding: ADVISORY-EXAMPLE
component: package:version
affected_artifacts:
  - checkout@sha256:<digest>
reason: "No compatible patch available yet; endpoint blocked at gateway."
compensating_controls:
  - "Restrict /legacy-import endpoint access to internal network."
owner: "Checkout team"
approved_by: "Security owner"
review_after: "YYYY-MM-DD"
expiration: "YYYY-MM-DD"
evidence:
  - "Link to advisory and exploitation-condition verification results."
~~~

Fields here illustrate governance structure, not a mandatory schema. Exceptions do not remove vulnerabilities from reality; they document time-bounded, controlled risk acceptance. When a patch arrives, exposure shifts, or the exception expires, re-evaluate the finding.

## 8. Remediating Dependencies Without Breaking Services

Preferred remediation removes the root cause or moves to a patched version, followed by testing and releasing a fresh artifact. Options:

- **Direct upgrade:** bump affected library version, run API contract and integration tests.
- **Upgrade parent dependency:** for transitive flaws, update the framework/SDK pulling it in or apply intentional version overrides.
- **Replace library:** when upstream is unmaintained, lacks fixes, or licensing/security posture is unacceptable.
- **Remove unused components:** shrink attack surface instead of patching unneeded packages.
- **Update base image:** rebuild containers when OS packages or the JDK runtime receive patches; confirm the new image actually deploys.
- **Temporary mitigation:** disable features, tighten permissions, filter inputs/network paths, or add control rules—with deadlines and verification evidence.

Never "fix" findings by editing SBOMs or suppressing scanner results. Scan reports are signals; the artifact itself must change or exploitation conditions must be verifiably mitigated.

When updating critical dependencies, verify:

1. Application functionality and regression tests.
2. API/ABI compatibility between old and new versions.
3. Changes in serialization, timeouts, retries, database drivers, or security defaults.
4. Performance, memory, and thread-pool impact.
5. License changes or newly pulled transitive dependencies.
6. Compatibility with peer services across API/event contracts.
7. Safe rollback capability if the new deployment fails.

**Rollbacks do not always solve security incidents.** Reverting to an older image can reintroduce a patched flaw. Incident plans must distinguish operational rollbacks from rollbacks that re-open security exposure.

## 9. Deployment Provenance: From Commit to Image Digest

A trustworthy pipeline connects the chain:

~~~text
Commit SHA + reviewed source
          |
          v
Trusted build identity + declared inputs
          |
          v
Build execution
          |
          +--> test evidence
          +--> resolved dependencies
          +--> artifact/image SBOM
          +--> scan report
          +--> build provenance
          |
          v
Immutable artifact digest
          |
          +--> signature / attestation
          |
          v
Registry
          |
          v
Deployment policy verification
          |
          v
Running workload references same digest
~~~

To investigate a running image, trace backward: image digest → release → build run → reviewed source commit/tag → dependency/build inputs → SBOM and scan results → human or automated approver/publisher.

### 9.1 Tags and Digests Are Not Equivalent

Tags such as `checkout:release-42` are mutable names that can be reassigned in some registries. A digest formatted `sha256:<hash>` immutably identifies image content over hashed bytes and metadata. Deployments and evidence correlation should therefore rely on **image digests**, never solely tags or push timestamps.

Example:

~~~text
Hard to verify:
  registry.example/checkout:latest

Clearer:
  registry.example/checkout@sha256:<digest>
~~~

`<digest>` in the example is a placeholder, not a real digest; replace with the value emitted by the registry/build. Rebuilding the same source because a base image updated can change the digest. That is normal; record both commit and digest for traceability.

### 9.2 Build Provenance and Attestation

**Provenance** describes how an artifact was produced: who or which system built it, which source commit, workflow type, inputs and parameters, and output artifact subject/digest. An **attestation** is a structured signed statement about a subject—carrying provenance, test results, policy checks, or other claims.

Conceptual representation:

~~~yaml
subject:
  image: registry.example/checkout
  digest: sha256:<image-digest>
predicate:
  source_repository: <repository-identity>
  source_revision: <commit-sha>
  builder: <trusted-ci-workflow-identity>
  build_definition: <workflow-and-parameters>
  build_completed_at: <timestamp>
~~~

This is a **conceptual illustration**, not a standard attestation schema. In production, adopt verifiable formats and policies, such as provenance in the SLSA/in-toto ecosystem.

Good provenance answers "how was this package produced"; it **does not** automatically prove all dependencies are safe or that the builder was uncompromised. Trust depends on evidence integrity, build isolation, runner permissions, and independent verification at deployment time.

### 9.3 Signatures, Identity, and Trust Policy

Signing artifacts/images lets receivers detect modified bytes and verify signatures bound to trusted identities/keys. Modern signing ecosystems support traditional key management or keyless signing tied to CI workload identities and short-lived certificates.

Deployers must explicitly specify:

- Which registries/namespaces are accepted.
- Which organizational, repository, workflow, or builder identities are accepted.
- Which exact image digest the signature must bind to.
- Whether provenance or attestations are required, and which predicates or source revisions must match.
- How deployment halts when signature or policy checks fail.
- How identities are revoked/rotated and signing/publish permissions are governed.

**A valid signature from the wrong identity must still be rejected.** For instance, an individual may sign an image with their own private key, yet that does not prove Checkout's official release CI produced it.

### 9.4 Where Does SLSA Fit?

SLSA is a framework raising software supply-chain assurance, especially around build processes and provenance evidence. Use it to set incremental engineering goals: automated provenance generation, controlled builders, isolated builds, and pre-deployment evidence verification. Never simply claim "SLSA compliant" in documentation without specifying scope, concrete controls, and deployment verification.

## 10. Hardening Weak Links in CI/CD and Package Registries

Build pipelines often wield broader privileges than running apps: reading source, minting releases, signing images, publishing packages, or deploying clusters. A malicious tool inside the build chain can steal credentials or alter artifacts before release.

Controls to consider:

| Risk Point | Typical Mitigations |
|---|---|
| Dependency confusion | Reserve internal namespaces, pin allowed repositories, govern resolution and publish rights. |
| Typosquatting | Inspect package names and maintainers; require review/allowlists for new or high-risk dependencies. |
| Compromised maintainer/package account | Monitor unexpected updates, verify digests/signatures where available, review upgrades. |
| Compromised build runner | Isolated/ephemeral runners where appropriate, patched builder images, minimal secrets and network rights. |
| Rogue workflow with release rights | Protect branches/tags, review workflow edits, restrict triggers, verify run source and identity. |
| Long-lived credentials | Prefer short-lived tokens with exact audience/scope; keep tokens out of logs/artifacts. |
| Post-scan artifact tampering | Scan and sign the exact final digest; deploy policy verifies the same digest. |
| Mutable tags | Deploy by digest, restrict registry write/delete rights, retain release manifests. |
| Tampered SBOM or attestation | Bind evidence to digests with trusted signatures/identities; verify at point of use. |

Many pipelines run scanners yet lack **policy enforcement**: findings sit in a dashboard while builds violating critical rules still deploy. Explicitly define when pipelines warn, fail builds, or block deploys, tracking time-bounded exceptions with named approvers.

## 11. Designing a Controlled Release Flow

Reference pipeline for a containerized Java microservice:

~~~text
Pull request:
  1. Review source + dependency changes
  2. Dependency update check + SCA
  3. Unit tests, integration tests, contract tests
  4. Policy check for new dependencies / severe vulnerabilities

Merge to release branch:
  5. Build on controlled runner
  6. Resolve dependencies and capture build inputs
  7. Build final JAR and container image
  8. Generate SBOM bound to image digest
  9. Scan application packages + OS packages in image
 10. Evaluate risk policy + active exceptions
 11. Generate provenance/attestation for exact artifact digest
 12. Sign artifact or attest using trusted CI identity
 13. Publish image and metadata to registry

Before and during deploy:
 14. Independently verify digest, signature, identity, provenance, policy
 15. Deploy the exact verified digest
 16. Record running digest, rollout ID, and timestamp
 17. Continuously monitor new advisories + runtime exposure
~~~

Exact steps vary by tooling; the essential principle is **leaving no gap where artifact bytes can change after verification** while still deploying based on stale scan results.

High-level policy expression example:

~~~yaml
deployment_policy:
  require:
    - artifact_digest_is_immutable
    - signature_identity_matches_release_ci
    - provenance_subject_matches_image_digest
    - source_revision_is_approved
    - sbom_subject_matches_image_digest
    - vulnerability_scan_is_recent_enough
    - no_unapproved_high_risk_findings
  on_verification_failure: deny
~~~

This is **policy pseudocode**, not directly runnable syntax for GitHub Actions, Kubernetes, or admission controllers. Translate each requirement into tool-supported rules and define "recent enough" and "high risk" per organizational policy.

### 11.1 Who Produces Evidence and Who Verifies?

Never vest full trust in the exact job that could be compromised: if one job both stamps `"scan passed"` and approves its own deployment, an attacker controlling that job can forge results.

Sound designs separate duties where feasible:

- Build pipelines produce artifacts and generate evidence.
- Key/identity services grant signing rights only under constrained conditions.
- Registries store artifacts and metadata indexed by digest.
- Deployment controllers / admission policies independently verify identity, digest, and attestations before admitting workloads.
- Observability platforms record the actual running digest for comparison against releases.

Separation of duties limits the ability of one compromised component to rewrite all evidence undetected.

## 12. Microservices: Multi-Artifact Inventory and Ownership

Multi-service systems routinely run different versions across clusters and regions. A finding on package X must map cleanly:

~~~text
CVE / advisory
      |
      v
Package + affected version range
      |
      v
SBOM / artifact digest
      |
      v
Service + release + environment
      |
      v
Cluster / namespace / workload
      |
      v
Owner + exposed business function
~~~

Do not merely file a ticket saying "update package X" without stating where it runs. Staging may already be patched while production still runs an old image. A newly built release sitting undeployed also does not fix exposure in running pods.

Suggested minimal inventory fields:

| Field | Example Value |
|---|---|
| Service | checkout |
| Owner | Checkout engineering team |
| Environment | production |
| Region / cluster / namespace | cluster-a / namespace-checkout |
| Source revision | commit SHA |
| Image reference | `registry.example/checkout@sha256:<digest>` |
| Build run | CI run ID |
| SBOM / provenance | Digest-bound URI or artifact reference |
| Scan timestamp | evaluation time |
| Finding status | open / mitigating / fixed / exception |
| Next action | rebuild, deploy fix, evaluate reachability |

**Ownership:** service teams assess impact and patch app dependencies; platform teams own base images, CI, registries, policies, and shared controls; security teams guide prioritization, threat intelligence, and exception tracking. Exact splits vary by organization, yet every item must have an explicit owner.

## 13. Maintaining Security After Release

An image scanned and signed at release can remain in registries and production for months. Meanwhile, new advisories emerge, CVSS scores shift, exploits appear, or malicious packages come to light.

Maintain a continuous loop:

1. Continuously collect the inventory of actually running artifacts/digests.
2. Retain digest-indexed SBOMs long enough to match incoming advisories.
3. Re-evaluate vulnerabilities whenever feeds update, even when source code has not changed.
4. Flag affected environments and owners for impacted releases.
5. Create remediation tasks, tracking deadlines and exceptions.
6. Build new versions from controlled sources/baselines; scan and sign new artifacts.
7. Monitor rollouts until all target workloads run patched digests.
8. Close findings only once deployment inventory confirms absence or approved mitigations.

**Rescanning differs from rebuilding:** re-running a scanner does not fix an old image. If a base image gets patched without rebuilding the application image, pods keep running the vulnerable OS layer. Conversely, rebuilding unchanged source can yield a new digest if base images or dependencies change; update SBOMs/provenance for the new artifact.

**Never evaluate a tag at scan time and deploy the tag later:** check time and use time can resolve to different bytes (TOCTOU). Always pin results to immutable digests.

## 14. Practical Scenario 1 — CVE in a Transitive Dependency

Suppose Checkout uses `web-framework` version F, which pulls in `json-library` version J. A new advisory states J is vulnerable when parsing untrusted payloads under a specific configuration.

**Analysis:**

- Locate J in the `runtimeClasspath` dependency graph and inside the running Checkout image SBOM.
- Verify affected version/build variant per advisory; read exploitation prerequisites.
- Check which APIs accept external payloads and whether deserialization settings trigger the dangerous path.
- Inspect production image digests, replica counts, traffic exposure, and affected data sensitivity.
- Identify patched `web-framework` or J versions, compatibility, and breaking changes.
- If patching cannot deploy immediately, implement verifiable mitigations such as blocking the input route or risky feature, with a remediation deadline.

**Fix and verify:** upgrade dependencies cleanly, run deserialization/input-validation, integration, and contract tests; build new image; generate SBOM, scan, and sign; deploy exact digest and confirm all pods rolled over. Close the finding once evidence confirms running versions are unaffected or approved mitigations hold.

**Key takeaway:** never bump a version in a build file and mark fixed while Gradle still resolves the vulnerable version or production still runs the old image.

## 15. Practical Scenario 2 — Artifact Lacking Valid Provenance

Suppose a registry holds image `checkout:release-42`. The deployment pipeline discovers its digest lacks provenance from an approved release workflow, even though it carries an SBOM and a scan report showing "no critical vulnerabilities".

**Analysis:**

1. Pause rollout of the unverified image.
2. Record the digest and wherever it runs (if anywhere), never treating the tag as final identity.
3. Inspect registry audit trails: who pushed, when, and whether tags were reassigned.
4. Inspect official CI runs for the expected commit and their output digests.
5. Compare signatures, publisher identities, provenance subjects, and source revisions to pinpoint where the chain broke.
6. If tampering or CI compromise is suspected, trigger supply-chain incident response.

**Remediation:** rebuild from an approved commit on a trusted workflow, generate fresh SBOM and provenance, sign the new digest, pass policy checks, and then deploy. An image with "zero known CVEs" can still be rejected because **its origin cannot be proved**.

## 16. Responding to Signs of Active Exploitation or Code Injection

A newly published advisory differs from indicators of active compromise. When intrusion indicators appear, coordinate incident response rather than merely filing a version-bump ticket.

Core steps:

- **Determine scope:** potentially impacted packages, artifact digests, build runs, services, clusters, and credentials.
- **Contain spread:** restrict permissions, isolate workloads, or halt deployments as appropriate; preserve forensic evidence before actions that might wipe logs.
- **Investigate origin:** package registries, CI activity, publish rights, workflow edits, and artifact creation timestamps.
- **Handle credentials:** revoke or rotate potentially exposed tokens/secrets; never assume rebuilding an image invalidates a stolen token.
- **Recover from clean sources:** verified source revisions, trusted build environments, verified dependencies and base images; mint fresh artifacts/provenance.
- **Monitor and learn:** hunt for recurrence, add detections, tighten CI rights, and update policies.

Do not immediately delete suspicious images from the registry if forensics require preserving evidence; restrict pull permissions and follow evidence-retention rules. Likewise, do not keep rolling out just to gather more signals while spread risk remains high.

## 17. Common Implementation Mistakes

1. **Scanning only source manifests.** Misses resolved transitive dependencies, OS packages, and actually deployed images. Combine inventory layers and reconcile against artifacts.
2. **Blocking solely on raw CVE scores.** Creates noise while delaying fixes for truly exploitable risks. Use context-aware, evidence-based risk policies.
3. **Ignoring build dependencies.** A malicious plugin can corrupt artifacts even without entering runtime.
4. **Failing to lock or verify build inputs.** Two builds from the same commit can pull different dependencies unexpectedly.
5. **Treating tags as immutable.** Tags can move; record and verify digests.
6. **Signing images without verifying the signer.** Signatures matter only when identity/keys match trusted policies.
7. **Generating a JAR SBOM and labeling it for the whole image.** Creates the false impression that OS packages were inventoried.
8. **Marking fixed once a PR merges.** Old releases or pods may still be running; verify deployment inventory.
9. **Not managing exceptions.** Findings "ignored" indefinitely leave forgotten risk.
10. **Letting the same job declare pass and self-deploy unverified.** Increases tampering impact if CI is compromised.
11. **Never rescanning old artifacts.** New vulnerabilities appear long after release day.
12. **Rebuilding from an untrusted source.** New digests and signatures do not remove backdoors if source or builders remain compromised.

## 18. Applied Exercises

### Exercise A — Dependency Mapping for a Microservice

Consider a Java app with an HTTP framework, a database driver, and a JSON library. Map direct/transitive runtime dependencies, highlight key build plugins, and propose where to generate SBOMs covering both JAR and container. Tag each component with version, scope, source, and linked artifact digest. State clearly which parts the inventory cannot yet prove due to missing info.

### Exercise B — Remediation Prioritization

An organization receives three hypothetical findings:

- F1: Critical CVE in a public API's input-parser library, with active exploitation signals.
- F2: Critical CVE in a test-only library excluded from runtime packaging, running inside CI.
- F3: Medium CVE in a build plugin holding access to publish credentials.

Rank triage priority using exposure, exploitability, privileges, impact, and urgency; explain why sorting solely by severity label fails. For each finding, specify verification evidence required before closing.

### Exercise C — Designing Pre-Deploy Policy

A checkout release has an image digest, SBOM, and scan report, yet lacks provenance. Draft rules verifying source commit, build identity, signature, artifact digest, SBOM subject, and exceptions. Specify `"allow"` vs. `"deny"` outcomes and who may approve exceptions. Explain why passing just because the scanner found no Critical CVEs is unsafe.

### Exercise D — From New Advisory to Running Pods

An advisory affects package J across several services. Trace the lookup path from package/version → SBOM/image digest → release → cluster/namespace/pod → owning team. After patching and deploying, propose how to verify every target workload switched to the new digest.

## 19. Practical Release Checklist

Before declaring a microservice ready to release, owners can check:

- [ ] Source revision reviewed and recorded by exact commit SHA.
- [ ] Direct/transitive dependencies and build tools have version/source controls.
- [ ] Final artifact/image has an explicit digest; deployment pins that exact digest.
- [ ] SBOM generated from the right inputs/build and bound to the artifact digest.
- [ ] SCA/image scan findings addressed per policy; exceptions approved and unexpired.
- [ ] Required business, integration, contract, and regression tests passed.
- [ ] Provenance/attestation accurately reflects source, builder, and subject digest.
- [ ] Artifact signed or attested by an organization-trusted identity.
- [ ] Deployer independently verifies signature, provenance, digest, and policy.
- [ ] Registry, CI, and deployment run with least privilege; secrets stay out of logs.
- [ ] Inventory tracks exact running image digests per environment.
- [ ] Post-release advisory intake and remediation process exists.

A checklist is an operational aid, not a substitute for risk assessment or project-specific rules. Tune release gates to service sensitivity and compliance context.

## 20. Summary

Microservices supply-chain security rests on **three verifiable links**:

- **Composition:** accurately inventory dependencies, versions, relationships, and software layers inside artifacts.
- **Risk:** ingest advisories, evaluate exploitability in real environments, remediate with evidence, and monitor post-deploy.
- **Provenance:** bind code, builds, SBOMs, scans, signatures, provenance, and deployments to the same immutable artifact digest and trusted identities.

A release is not safe merely because "scans are green", "it has a signature", or "it built off main". Meaningful trust exists when operations can accurately answer **which exact package is running, where it came from, what it contains, which risks are managed, and which evidence proves those conclusions**.