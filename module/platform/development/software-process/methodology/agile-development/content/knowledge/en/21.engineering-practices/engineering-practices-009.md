# Distinguishing Continuous Delivery from Continuous Deployment

A team developing an online learning platform automated running tests on every code change. Three weeks later, code for the "Continue Learning" feature still sits in the test environment because nobody dares push it to production. Another team automatically pushes every change that passes its pipeline to production, yet lacks mechanisms to monitor lost-progress bugs or disable the feature during an incident. Both teams say: "We do CD." In reality, they are talking about **different levels of automation and software delivery capability**.

**Continuous Delivery** is the capability to keep software in a **reliably deployable/releasable state on demand**, achieved through frequent integration, test automation, and a repeatable delivery process. **Continuous Deployment** goes further: **every change passing the pipeline's conditions is automatically deployed to production**, without a routine manual deployment approval step for each change. Both rely on engineering foundations such as Continuous Integration (CI), testing, configuration management, and observability.

Both terms share the same abbreviation **CD**. In this lesson, to prevent confusion, we write out **Continuous Delivery** or **Continuous Deployment** in full whenever distinguishing them. Furthermore, **deployment** is not strictly synonymous with **release**: code already in production may remain hidden behind a feature flag and not yet exposed to users.

This lesson belongs to the **Engineering Practices** chapter of the **AGILE_DEVELOPMENT** module. Understanding these concepts accurately helps teams practice Agile toward **incremental product delivery, early feedback, backlog adaptation, and continuous improvement**. This capability complements user stories, Scrum, Kanban, and Extreme Programming (XP), yet cannot substitute for identifying user value or protecting quality.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **Continuous Integration (CI), Continuous Delivery, and Continuous Deployment** by output criteria and authority over pushing changes to production.
2. Distinguish **build, artifact, deploy, release, feature exposure, Increment, and outcome**, avoiding calling every pipeline run a valuable release.
3. Design a basic pipeline featuring **build, testing, security checks, artifact creation, staging deployment, verification, production deployment, and monitoring**.
4. Explain why Continuous Delivery **does not mean every deployment must be manual**, and Continuous Deployment **does not mean dropping all controls**.
5. Evaluate **quality gates, policy gates, feature flags, canary, blue–green, and rollback/roll-forward** mechanisms by risk.
6. Address data, authorization, and compatibility examples when shifting from rare deployments to frequent deployments.
7. Connect pipelines with Definition of Done, Sprint Goal, WIP management, and XP practices.
8. Propose a growth roadmap from CI to Continuous Delivery and then consider Continuous Deployment, using metrics and evidence rather than chasing buzzword labels.

## 2. Three Foundational Concepts: CI, Continuous Delivery, and Continuous Deployment

| Concept | Core Question | Core Capability | What **Cannot** Be Inferred |
| --- | --- | --- | --- |
| **Continuous Integration — CI** | Have small changes been integrated and tested together early? | Developers integrate frequently; builds, automated tests, and failure signals can run fast | A green build does not prove the product is release-ready, nor does it deploy to production |
| **Continuous Delivery** | If we decide to deliver the current version, can we deploy it reliably? | Pipeline builds and verifies a deploy-ready version; production delivery process is standardized and executable **on demand** | Does not require every commit to auto-deploy to production; nor does it require someone clicking a manual button in every case |
| **Continuous Deployment** | Do qualified changes automatically go to production? | After quality/policy gates pass, the pipeline **automatically** deploys valid changes to production per policy | Does not mean enabling features for all users, skipping tests, skipping security, or being unable to halt the pipeline on risk |

### A Very Quick Recognition Check

- **CI:** "Do we know whether changes integrate cleanly and pass established checks?"
- **Continuous Delivery:** "Can we **choose the moment** to push a verified version to the target environment reliably?"
- **Continuous Deployment:** "For a qualified change, does the **pipeline automatically push** that version to production per policy, or must it still wait for a routine manual deployment decision?"

**Practical relationship:**

~~~text
Early integration and verification
          |
          v
Continuous Integration (CI)
          |
          v
Ability to push a verified version to production on demand
          |
          v
Continuous Delivery
          |
          v
Automatically pushing every qualified change to production
          |
          v
Continuous Deployment
~~~

The diagram shows **capability levels typically built**, not three certifications or organizational stages every team must pass on the exact same schedule. A system may achieve Continuous Delivery yet **intentionally not auto-deploy** due to release-coordination obligations or specialized risk controls.

### "Continuous" Does Not Mean "Production Changes Every 5 Minutes"

"Continuous" emphasizes **the ability to execute frequently through a repeatable automated flow**, not a fixed clock interval applied to every product. Some teams change several times a day; others change less often yet retain the capability to deploy a verified version whenever needed. If no approved change exists, Continuous Deployment has no reason to deploy a new version.

## 3. Illustrating with a Pipeline: The Difference Lies at the Production Trigger

Suppose every change integrated into the main branch passes through the same verification workflow.

~~~mermaid
flowchart TD
    A["Small change integrated"] --> B["CI: build, unit tests,<br/>static checks"]
    B --> C["Integration, security,<br/>and quality checks"]
    C --> D["Package identified and<br/>versioned artifact"]
    D --> E["Deploy to test environment<br/>and verify system"]
    E --> F{"Meets all delivery<br/>conditions?"}
    F -->|No| X["Stop, report error,<br/>fix and retest"]
    F -->|Yes| G{"Production deployment policy"}
    G -->|"Continuous Delivery: pick timing"| H["Triggered on demand<br/>or schedule/release decision"]
    G -->|"Continuous Deployment: automatic"| I["Auto-deploy to production<br/>per quality/policy gates"]
    H --> J["Production deployment"]
    I --> J
    J --> K["Smoke checks, monitoring,<br/>protection, and incident response"]
    K --> L["Release / enable feature<br/>if policy permits"]
    L --> M["User feedback and<br/>priority updates"]
~~~

The diagram intentionally separates **deployment triggering** from **mandatory verification steps**. On both branches, a change failing quality or risk conditions must be blocked/remediated per policy; no Agile rule permits bypassing authorization tests to "keep cadence."

### Can Every Step of Continuous Delivery Be Automated?

Yes. Continuous Delivery usually has a **fully automated pipeline up to ready-to-deliver**, including the deployment execution itself. The difference is that **the moment a qualified change moves to production can be chosen on demand**. For instance:

> Every commit is built and verified automatically, producing an identified artifact ready for production. The Product Owner and operations decide to release at a convenient time; one pipeline trigger deploys automatically, without anyone SSHing into servers to copy files manually.

That is Continuous Delivery—having an on-demand trigger does not diminish the automation of the deployment procedure.

### Can Continuous Deployment Have Strict Quality Gates?

Yes, and it **should**. A pipeline can reject a version if unit/integration tests fail, security checks fail, API contracts break, or canary metrics breach thresholds. "No manual approval per deployment" does not mean "no rules." **Rules are expressed as automated checks and responsible response mechanisms**.

## 4. Distinguishing Build, Artifact, Deploy, Release, and Outcome

A major source of confusion is using "release" for every step along the code path.

| Event | What Actually Happens | Example with "Continue Learning" | What Is Not Yet Proven? |
| --- | --- | --- | --- |
| **Build** | Compiling/packaging/preparing code into runnable software | Create app binary and container image | Unknown whether app runs right in production |
| **Artifact** | Identified software package that can be distributed and verified | Image with specific digest or versioned package | No users have received the feature yet |
| **Deploy** | Placing artifact into runtime environment and configuring it to run | New container runs in production with feature flag off | Feature may not be enabled yet |
| **Release / feature exposure** | Allowing users or cohorts to use a new capability | Enable "Continue Learning" for 5% of eligible learners | Does not prove users benefit |
| **Usable Increment** | Integrated product slice meeting quality standards for use | Read, progress-save, and authorization flows reach Done | Does not guarantee long-term product goal |
| **Outcome** | Real behavior/result changes per learning goals | Learners resume the right lesson faster with fewer progress-loss bugs | Should not infer solely from deployment success |

**Deploy ≠ release ≠ outcome.** A new app can be deployed to production while the feature stays off. One can also **release a feature by toggling a feature flag** without deploying a new artifact. Using accurate terms prevents the Scrum Team, Product Owner, and ops from conflating technical capability with user value.

### Clarify What "Continuous" Refers To

- **Continuous deployment** refers to **the path of qualified changes to production**.
- **Incremental release** refers to **user access to part of the product**.
- **Continuous feedback** refers to **the speed and trustworthiness of insights helping the team adapt**.

They complement rather than replace each other. Fast auto-deployment without observing users solves only part of Agile's learning loop.

## 5. What Does "Always Deployable" Specifically Mean?

Continuous Delivery is not merely having a Deploy button in a CI tool. The **always deployable** capability rests on the team trusting product state and running a delivery process that is **repeatable, verifiable, and independent of secret steps in one person's head**.

Practical conditions include:

1. **Changes integrate early.** No long-lived branches diverging widely until merge time reveals bugs.
2. **Builds are repeatable.** Dependencies, configs, tools, and input versions are clear enough to yield trustworthy artifacts.
3. **Testing and verification match risk.** Unit, integration, contract, security, migration, and other checks are sensibly placed.
4. **Artifacts have clear identity.** Knowing which version passed which checks and runs in which environment.
5. **Deployments are repeatable.** Pipelines, environment configs, secrets, and system operations are managed under control.
6. **Pipeline failures do not linger.** When mandatory checks fail, the team fixes them before piling up changes.
7. **Observability and response capability.** Post-deploy health checks, error signals, and remediation plans exist for when things go wrong.
8. **Non-technical constraints are explicit.** Change policies, approval rights, customer support, and compliance obligations are satisfied within the process.

### How Should "Every Commit Is Releasable" Be Understood?

The target is **every qualified version at the delivery branch/stage can be shipped when selected**, not that any arbitrary unchecked commit is safe. A broken build, missing migration, or security policy violation **is never considered ready**.

If the main branch stays red for days, or manual bug-fixing must happen during a "month-end packaging week" before deploying, the team **does not yet have reliable Continuous Delivery**, even if the pipeline is named "CD."

## 6. Continuous Integration Is the Foundation, Not the Final Destination

CI focuses on **merging small changes and getting early technical feedback**. Catching bugs while code context is still fresh is usually cheaper than catching them days later after branches have drifted apart.

### A Typical CI Loop

~~~mermaid
flowchart LR
    A["Small code change"] --> B["Review / merge<br/>per team policy"]
    B --> C["Build + static checks"]
    C --> D["Unit & integration tests<br/>per stage"]
    D --> E{"Pipeline passes?"}
    E -->|No| F["Fix early, keep main branch trustworthy"]
    F --> A
    E -->|Yes| G["Artifact and integration signal"]
    G -. "Further feedback" .-> A
~~~

**Frequent integration** matters more than branch naming. A team with a main branch and very short-lived branches can practice well by integrating and verifying fast. A team with automated pipelines where everyone keeps month-long branches and merges before release still suffers late-integration risks.

### What Should CI Report On?

| Check Group | Goal | Example |
| --- | --- | --- |
| **Build and structure** | Change compiles and packages | Java project builds into properly versioned artifact |
| **Unit tests** | Small rules behave properly | Reject invalid progress checkpoints |
| **Static analysis / lint** | Catch common defects, structural issues, convention breaches | No obvious bug patterns or secrets committed to repo |
| **Contract/integration tests** | Components cooperate properly | UI/backend do not misread progress API |
| **Appropriate security checks** | Detect risky libraries, code, or configs | Dependency vulnerability checks and permission policies |
| **Artifact checks** | Produce traceable, deployable packages | Version ID, checksum/digest, build metadata |

Not every ultra-expensive test must run on every keystroke. Use **multiple feedback stages**: fast checks on commits, deeper checks before release eligibility, and selected post-deploy validations. **Mandatory checks must never be skipped merely to keep the pipeline green fast.**

### What Are the Limits of a Green Pipeline?

Tests only confirm what is **described and testable**. Without a test for "never return another account's progress," CI stays green even if an authorization flaw exists. Hence CI quality depends on **right questions, right test data, and attention to real risks**.

## 7. Structure of a Continuous Delivery Pipeline

Continuous Delivery extends the CI loop so the team can take a verified artifact and **deploy it to target environments reliably**.

### Reference Pipeline

| Stage | Input | Criteria to Advance | Output |
| --- | --- | --- | --- |
| **1. Source / CI** | Integrated change | Build, unit tests, code checks, and basic rules pass | Change with quality signal |
| **2. Package artifact** | Qualified code/source | Artifact identified, dependencies and provenance controlled | Traceable image/package |
| **3. Verify** | Specific artifact | Integration, contract, security, and required tests pass | Evidence artifact qualifies for trial |
| **4. Stage/pre-production** | **That exact artifact**, env config | Deployment, migration, E2E/smoke, and compatibility checks | Version verified ahead of production |
| **5. Ready to deploy** | Artifact and verification evidence | Quality/policy gates pass, residual risks stated | Version ready to deploy on demand |
| **6. Production deploy** | Valid authorized trigger per policy | Automated procedure runs, system health meets criteria | Version running in production |
| **7. Verify/monitor** | New version active | Smoke checks, monitoring, response readiness | Confirmation signals or remediation trigger |

**Note:** "Stage" need not mirror production in every detail, yet gaps in config, data, networking, load, and permissions create risk. For data-affecting changes, test compatibility **against how the target environment truly behaves**.

### Pseudocode Configuration Example

~~~yaml
# LOGIC ILLUSTRATION, NOT A DIRECTLY RUNNABLE CONFIG
on_change_to_main:
  - run: build_and_unit_tests
  - run: integration_and_security_checks
  - run: package_artifact_once
  - run: deploy_same_artifact_to_staging
  - run: staging_smoke_and_contract_tests

on_authorized_release_request:
  - require: all_mandatory_gates_passed
  - run: deploy_approved_artifact_to_production
  - run: production_smoke_checks
  - run: monitor_and_respond
~~~

The example shows **every change gets an automated verification path**, while moving to production happens **upon a valid request**. Triggers may come from a button click, API, scheduled window, or defined change-governance workflow—without manual SSH file copying.

### Build Once, Promote the Exact Same Artifact Across Environments

A useful design principle is **build the artifact once** and promote that same verified artifact across environments rather than compiling a fresh binary at each step. Thus staging evidence binds directly to the exact version running in production.

This does not mean production configs mirror test data or secrets get baked into artifacts. **Artifacts and environment configs** need clear boundaries, controlled management, and verification; never keep real secrets in source code or images.

## 8. What Does Continuous Deployment Change?

Continuous Deployment uses a similar verification and deployment system, yet **does not wait for a routine manual production-deploy decision for each qualified change**. Once the pipeline confirms a version meets policy, it deploys to production automatically.

### Pseudocode Variant

~~~yaml
# CONTINUOUS DEPLOYMENT LOGIC ILLUSTRATION
on_change_to_main:
  - run: build_and_unit_tests
  - run: integration_and_security_checks
  - run: package_artifact_once
  - run: deploy_same_artifact_to_staging
  - run: staging_smoke_and_contract_tests
  - require: all_mandatory_gates_passed
  - run: automatically_deploy_to_production
  - run: production_smoke_checks
  - run: monitor_canary_and_stop_if_guardrails_fail
  - run: record_version_and_deployment_evidence
~~~

**Key difference:** The step from "qualified" to "production deploy" is **automatically triggered per policy**, instead of awaiting a routine release command. The team still designs **pipeline pauses, rollout scoping, secret protection, safety checks, and incident recovery**.

### What If Manual Approval Precedes Every Deploy?

If **every change** must wait for someone to review and click approve **before production deployment**, the system is more accurately described as **Continuous Delivery with a deployment approval step**. That can still be a good process, especially when governance obligations forbid full automation.

In practice, **exceptions** exist: a system auto-deploys daily yet pauses during incidents, change freezes, or failed checks. Pausing **based on policy and abnormal situations** does not negate Continuous Deployment capability for the normal change path. However, if most changes require manual sign-off, do not claim "all qualified changes deploy automatically to production."

### Automatic Deployment Does Not Mean Every Feature Turns On Immediately

A version can auto-deploy after verification while experimental capabilities stay behind feature flags and **unused by real users**. That fits Continuous Deployment cleanly: **the system runs the new version**, while **turning on a product behavior** remains independent and risk-governed.

## 9. Quality Gates and Policy Gates: Automating Control, Not Removing Control

To deploy frequently and safely, the team must clarify **which conditions must hold before and after every change**.

| Gate | Question | Potentially Suitable Implementation |
| --- | --- | --- |
| **Unit/contract/integration gate** | Are rules and component interfaces right? | Automated tests with suitable data and environments |
| **Security gate** | Are there risky configs, dangerous dependencies, or flawed permissions? | SAST/SCA, secret scan, authorization tests, threat-model checks |
| **Data/migration gate** | Are schemas and data compatible with live versions? | Migration, contract, sample-data, and recovery tests |
| **Infrastructure/config gate** | Are infra changes reliable and traceable? | IaC review, policy-as-code, permission-config checks |
| **Artifact/provenance gate** | Do we know what was built, from what source, and what was tested? | Digest, metadata, artifact signing where appropriate, dependency manifests |
| **Performance/reliability gate** | Does the new version cause degradation? | Selective load tests, smoke checks, latency/error thresholds |
| **Operational gate** | Are observability, alerting, and error handling sufficient? | Readiness checks, canary analysis, circuit breakers/kill switches per context |
| **Compliance/governance gate** | Does it satisfy org policies and legal obligations? | Evidence retention, segregation of duties, policy checks, or approvals where truly mandatory |

Never claim SAST/SCA tools or high coverage **guarantee absolute zero security defects**. They are defensive layers within a system of design, reviews, testing, monitoring, and response.

### Do Approvals and Continuous Deployment Fundamentally Conflict?

Not every control requires **someone clicking approve before every deployment**. An organization can pre-approve **policies, deployment conditions, pipeline systems, and access permissions**; when an artifact passes verified checks, the normal path runs automatically. High-risk changes can still invoke exception mechanisms.

However, if laws or contracts **genuinely demand per-release manual sign-off**, respect that obligation. Continuous Delivery with automated deployment plus a **human approval gate** may be the right choice; never force automation merely to claim the "Continuous Deployment" title.

## 10. Role of Feature Flags in Decoupling Deploy and Release

A **feature flag** is a control mechanism enabling/disabling product capabilities without necessarily rebuilding and redeploying code each time. It lets teams ship code not yet open to all users into production, **provided that code remains safe while disabled**.

~~~mermaid
flowchart LR
    A["Verified artifact"] --> B["Production deploy"]
    B --> C{"Feature flag"}
    C -->|Off| D["Old flow continues<br/>operating"]
    C -->|"On for small cohort"| E["Pilot learners"]
    E --> F["Observe errors and feedback"]
    F -->|Suitable| G["Expand scope"]
    F -->|Risky| H["Disable feature / remediate"]
~~~

### Common Flag Types

| Flag Type | Purpose | Risk to Manage |
| --- | --- | --- |
| **Release flag** | Enable a feature once user-ready | Misconfiguration exposes unqualified functionality |
| **Experiment flag** | Split eligible cohorts to compare UX | Unsuitable samples, skewed metrics, or data leaks |
| **Operational kill switch** | Disable a failing capability without waiting for deploy | Must verify the flag truly stops the faulty path without losing data |
| **Permission/entitlement control** | Govern feature access by privilege | Never replace mandatory server-side authorization with an easily tampered client flag |

### Pseudocode Example for "Continue Learning"

~~~java
// Illustrative example: never use flags to replace permission checks
public ContinueResult continueLearning(User user, Course course) {
    accessPolicy.requireAuthorized(user, course);

    if (!featureFlags.isEnabledFor("continue-learning", user.id())) {
        return ContinueResult.featureNotAvailable();
    }

    Checkpoint checkpoint = progressService.findValidCheckpoint(user, course);
    return navigationService.openAllowedLesson(user, course, checkpoint);
}
~~~

Order matters: **feature flags control visibility/exposure**, whereas **the server must enforce real access permissions**. A disabled flag cannot excuse an endpoint leaking another account's data.

### Technical Debt from Feature Flags

Flags require **owners, review dates, default states, and removal plans**. Leaving hundreds of flags around permanently creates flag-combination explosions that complicate testing and make behavior unpredictable. Test genuinely risky combinations, not just the flag-on case.

## 11. Testing Suited to Small Releases

Continuous Delivery/Deployment relies on **fast yet reliable feedback**. If every deploy requires two days of full manual system testing, keeping up continuous small changes is hard. Yet indiscriminate automation slows pipelines and breeds false alerts.

### Test Layers by Purpose

| Test Layer | Example with "Continue Learning" | Potential Pipeline Position |
| --- | --- | --- |
| **Unit** | Pick valid checkpoint, handle lesson status | Fast feedback in CI |
| **Component/contract** | Progress API honors contract and hides sensitive fields | CI and integration stage |
| **Integration** | UI–API–storage verifies reading/writing right account | Before deploy eligibility |
| **End-to-end** | Eligible learner opens right lesson; expired access blocked | Essential cases ahead of release/deploy eligibility |
| **Security** | IDOR/reading wrong account's progress, secrets, dependencies | Risk-based: frequent automated checks plus deeper reviews |
| **Data migration** | Migrate old checkpoints without data loss | Before prod schema changes |
| **Performance/reliability** | Progress API meets expected load and sensible timeouts | Selective checks, staging or canary |
| **Production smoke/health** | App starts right version, basic actions succeed | Immediately post-deploy with monitoring |
| **Exploratory/usability** | Do learners spot and understand the "Continue Learning" button? | When suitable trial builds exist; feeds product insights |

No rule says "100% unit test coverage means safety." Coverage can be high while missing authorization, concurrent data, or user behavior tests. Similarly, green test rates are meaningless if flaky tests get routinely ignored.

### Keeping Pipelines Fast Without Dropping Risk Coverage

- Prioritize fast, reliable checks for common defects.
- Split time-consuming suites into stages with clear goals and triggers.
- Run deep checks for edits touching data, security, or key integrations.
- Fix flaky tests or test infrastructure rather than disabling entire suites.
- Automatically collect evidence so accountable owners see **which version passed which criteria**.
- For risks that cannot be fully verified pre-production, use **monitoring, canaries, limited exposure, and response plans**.

**Speed and quality support each other when verification fits the work**: small changes isolate bugs easily, good tests build deployment confidence, and early feedback lowers fix costs.

## 12. Data and Database Migrations: The Hard Part of Continuous Deployment

Code changes can be automated, yet data and schema changes often touch **both running and new versions**. Renaming a column immediately while old instances still serve requests can break rolling deployments mid-flight.

### The Expand–Migrate–Contract Pattern

Suppose the progress table initially has column **last_lesson_id**, and the team wants a richer **learning_checkpoint** structure.

| Step | Change | Safety Condition |
| --- | --- | --- |
| **Expand** | Add new structure compatibly without immediately dropping old column | Old app versions continue reading/writing during transition |
| **Migrate / backfill** | Move legacy data to new structure, monitoring errors and completeness | Run idempotently or resumable; avoid losing data |
| **Transition** | New app reads/writes via verified transition strategy | Verify consistency, concurrent updates, and rollback |
| **Contract** | Drop old fields/paths only when zero dependencies remain | Confirm old instances stopped and data stabilized |

**Never drop old columns automatically on the first deploy** if older instances or background jobs still use them. A migration may span multiple releases, observation periods, and explicit verification gates.

### Two Especially Important Questions

1. **If deploying new code fails, can we revert to old code without breaking data compatibility?**
2. **If a migration already altered/deleted real data, does code rollback undo data changes?**

For the second question, the answer is usually **not automatically**. Code rollback is not a time machine for persisted data. Risk-appropriate plans need **backups, compatibility, roll-forward, controlled recovery, and post-incident data verification**.

### Wiring Migrations into the Pipeline

Instead of running an ad-hoc migration command:

~~~text
Inspect current schema
    → verify migration compatibility
    → run via safe/version-tracked mechanism
    → measure errors and duration
    → verify sample data and contracts
    → let new application version receive traffic
    → monitor post-deployment
~~~

Actual flows vary by database engine and architecture. Preserve **repeatability, traceability, data verification, and remediation options**.

## 13. Strategies for Safely Introducing Changes to Production

Continuous Deployment is feasible only when the team can **contain the blast radius of a bad change**. Several deployment strategies apply to both Continuous Delivery and Continuous Deployment:

| Strategy | Idea | Strength | Risk / Limitation |
| --- | --- | --- | --- |
| **Rolling update** | Replace instances gradually | No full-system downtime | Old/new versions coexist; demands API/schema compatibility |
| **Blue–green** | Prepare new environment, switch traffic when ready | Easy traffic revert in many cases | Databases and shared state complicate rollback; resource cost |
| **Canary** | Route a slice of traffic to new version, watch, then expand | Limits affected audience; catches prod bugs early | Needs reliable metrics and stop mechanisms; tiny canaries miss rare bugs |
| **Feature flag / progressive exposure** | Deploy dark, enable capabilities by cohort | Decouples deploy from product decision; provides kill switch | Flag/permission flaws; does not isolate shared-path failures |
| **Rollback** | Revert to prior artifact/config | Cuts recovery time when cause is code | Data or external side effects do not auto-revert |
| **Roll-forward** | Ship a follow-up fix | Fits when schema cannot revert cleanly | Requires keeping fix, test, and safe-deploy paths fast |

### Canaries Can Automate Expansion Criteria

~~~mermaid
flowchart TD
    A["Deploy canary to small scope"] --> B["Smoke checks + metrics"]
    B --> C{"Meets agreed<br/>guardrails?"}
    C -->|Yes| D["Automatically ramp traffic in steps"]
    D --> E{"Qualified to expand?"}
    E -->|Yes| F["Complete rollout"]
    E -->|No| G["Stop/reduce traffic,<br/>alert and remediate"]
    C -->|No| G
    G --> H["Investigate, recover safely,<br/>and learn from incident"]
~~~

For example, a progress API canary can watch **error rates, latency, abnormal checkpoint writes, and data-corruption signals**. Never inspect only "CPU looks normal" and declare a data-correctness change safe.

### Automated Stopping Matters as Much as Automated Deploying

If a pipeline can auto-deploy yet **cannot halt rollout when guardrails trip**, risk escalates fast. Stop conditions must be defined **before** routing new traffic, including responders if events happen off-hours.

**Distinguish clearly:** "Auto-deploy" refers to **how qualified changes reach production**; "auto-broad-release" is a separate decision that can proceed in stages with dedicated controls.

## 14. Observability and Post-Deployment Feedback Loops

Pre-deploy pipelines verify expected logic; post-deploy systems must answer **does the new version actually operate safely in production?** That is why both Continuous Delivery and Continuous Deployment require observability, incident response, and learning.

### Three Perspectives to Separate

| Perspective | Question | Illustrative Signals |
| --- | --- | --- |
| **Technical health** | Does the service stay stable and available? | Error rate, latency, saturation, availability, dependency errors |
| **Correctness and safety** | Is business behavior accurate and non-harmful? | Wrong account ownership, overwritten checkpoints, failed updates, policy violations |
| **Product value** | Do users accomplish their goals more easily? | Time to resume lesson, right-lesson open rate, task completion, research feedback |

If a new deploy triggers zero HTTP 500s yet **saves wrong learner progress**, infra dashboards can look green while the product causes harm. Thus key **business guardrails** must be designed alongside testing and monitoring.

### Signal Sources

- **Metrics:** error rates, response times, task successes/failures, anomalies by version.
- **Structured logs:** enough detail to trace requests without leaking sensitive personal data, tokens, or private content.
- **Traces:** pinpointing latency and failure spots across UI–API–storage chains in multi-service flows.
- **Synthetic checks:** simulating safe journeys to catch service outages.
- **Real user monitoring/feedback:** observing real issues and edge cases users hit.
- **Deployment metadata:** version/digest, timestamp, rollout scope, flag state, migrations, and actor/automation trigger.

**More logs is not always better.** Telemetry should suffice to guide decisions while protecting privacy, enforcing retention limits, and applying role-based access control.

### SLIs, SLOs, and Guardrails

A **Service Level Indicator (SLI)** quantifies a service aspect, such as the ratio of valid progress retrieval requests succeeding. A **Service Level Objective (SLO)** sets a target level over a time window. Teams can use operational thresholds to decide whether rollout proceeds.

Illustrative example: "If the canary causes checkpoint error rates to exceed the agreed threshold over a representative data window, stop expansion and investigate." Thresholds should not be arbitrary, particularly when low traffic creates noisy ratios. A service SLO **does not replace** binary correctness rules on authorization.

### Post-Deploy Response Flow

~~~text
Deploy identified artifact
    |
    v
Health / smoke / business checks
    |
    +-- criteria met ------> continue rollout or maintain safe state
    |
    '-- criteria failed ---> halt expansion, alert accountable owner
                           |
                           +--> disable feature if safe
                           +--> rollback/roll-forward as appropriate
                           +--> check data and user impact
                           '--> postmortem and feed lessons to backlog
~~~

A system with a **fast highway to production** yet no **fast path to detect and fix bad impacts** is not a trustworthy delivery system.

## 15. Security, Supply Chain, and Deployment Permissions

Automation brings repeatability, yet can also propagate untrusted artifacts quickly. Protect **source code, pipelines, artifacts, and production environments**.

| Control Layer | Issue to Prevent | Useful Practices |
| --- | --- | --- |
| **Source control** | Malicious code or unauthorized edits to release branches | Proper permissions, reviews/required checks, branch protection |
| **Pipeline credentials** | Production tokens leaked in logs or repo | Secret managers, least privilege, short-lived credentials when feasible |
| **Dependencies** | Compromised or vulnerable dependencies | Lockfiles/digests, SCA, update monitoring, and risk evaluation |
| **Build provenance** | Unknown source behind an artifact | Build metadata, digests, provenance signing/attestation when suited |
| **Infrastructure** | Environment permission/config drift causing bugs | IaC, reviews, policy-as-code, configuration audits |
| **Deploy authorization** | Anyone altering production untracked | RBAC, scoped service accounts, audit trails |
| **Runtime** | New version escalates privileges or leaks data | Runtime security, monitoring, server-side permission checks |
| **Incident response** | Failures with unclear ownership | On-call, runbooks, rollback/roll-forward, and clear communication |

### How Policy-as-Code Helps

Instead of relying solely on verbal checks, teams can encode verifiable conditions into **automated rules**, such as:

~~~text
IF artifact lacks mandatory provenance:
    DO NOT deploy.

IF critical authorization tests fail:
    DO NOT deploy.

IF migration is incompatible with running versions:
    DO NOT deploy.

IF canary exceeds defined error threshold:
    HALT rollout and trigger response.
~~~

Not all risk assessments convert cleanly into code. Threat modeling, personal-data reviews, compliance audits, and policy judgments may still require humans at **design time or exception gates**. Automation should free humans for high-value judgment, not rubber-stamp skipping controls.

### Avoiding Two Extremes

- **"With Continuous Deployment, no manual safeguards are allowed":** False. Emergency stops, governance rights, and valid exceptions remain essential.
- **"Security requires manual sign-off at every step to be safe":** Not necessarily. Many controls run more consistently via automation and audit trails once policies are properly vetted.

## 16. From Small Changes to Safety: Batch Size and Flow Management

A huge deployment bundling hundreds of changes makes incident root-causing hard and rollbacks risky across many features. **Splitting changes small, integrating frequently, and reducing wait times** usually makes engineering feedback easier to act on.

However, **small does not mean risk-free**: a single-line edit can expose private data or miscalculate tuition. Risk depends on impact, design, verification coverage, and recoverability—not line count alone.

### Typical Workflow Bottlenecks

~~~mermaid
flowchart LR
    A["Idea / Product Backlog"] --> B["Developing"]
    B --> C["Code review"]
    C --> D["Build & tests"]
    D --> E["Waiting on environment / approval"]
    E --> F["Deploy"]
    F --> G["Observation & feedback"]
    C -. "High WIP" .-> H["Long review waits"]
    E -. "Bottleneck" .-> I["Release queue"]
~~~

A team with ultra-fast CI that **waits two weeks to deploy** still gets delayed production feedback. Continuous Delivery cuts manual work and increases **release-timing flexibility**, while Continuous Deployment further trims delays caused by routine deployment approvals.

### Kanban Connection

| Flow Metric | What Question Does It Ask? | Example |
| --- | --- | --- |
| **WIP** | How many changes are started yet have not reached the finish line? | Many uncompleted features waiting on QA |
| **Throughput** | How many work items genuinely complete in a period? | User stories reaching Done per week |
| **Cycle time** | How long does an item take from start to Done? | "Continue Learning" story took 6 working days |
| **Work item age** | Which active items have lingered too long? | Request waiting 9 days on an API decision |
| **Deployment waiting time** | How long does a qualified artifact wait for production deploy? | Waiting 10 days for a release committee |

**Do not equate story throughput with deployment frequency.** One deploy may hold multiple stories, and one story may span multiple deployments/flags. Define units accurately to spot real bottlenecks.

### How Limiting WIP Helps Delivery

If 12 stories sit in Doing with none reaching Done, deployment automation alone will not solve the problem. Reduce newly started items, prioritize completing one end-to-end slice, and clear review/test blocks. When qualified releasable output rises steadily, Continuous Delivery capability becomes truly exercised.

## 17. Measuring Change-Delivery Capability: Do Not Only Count Deploys

**DevOps/DORA** research and practice often use metrics around **speed of delivering changes to users and stability during change**. Metric set names may expand or shift across editions, so the concepts below explain practical usage rather than claiming every framework has strictly four numbers.

| Metric / Group | Practical Definition | What to Avoid |
| --- | --- | --- |
| **Deployment frequency** | How often changes deploy to production, per org definition | Inflating counts via empty deploys or artificial slicing |
| **Change lead time** | Elapsed time from defined code commit point to production | Confusing with lead time from product idea to user value |
| **Change failure rate** | Ratio of production deployments/changes causing degradation needing remediation, per incident definition | Using raw defect counts to compare teams with vastly different product risks |
| **Failed-deployment recovery time** | Time to restore service after a failed deployment | Reporting "rollback complete" while user data stays corrupted |
| **Deployment rework / unplanned recovery rate** | Effort fixing/reworking production-induced issues | Measuring deploy counts without measuring fallout costs |
| **Pipeline duration / reliability** | Duration and trustworthiness of verification stages | Dropping key tests to shrink run time |
| **Product outcome** | User behavior and post-release value outcomes | Inferring product success solely from code-shipping speed |

### Example of Two Teams with Identical Deployment Frequency

**Team A:** deploys daily, frequently breaks login, and spends hours on manual recovery.

**Team B:** deploys daily, keeps changes small with tests and canaries, rarely breaks, and detects/recovers rapidly.

Deploying once per day **does not mean equal delivery capability**. Examine **stability, fix speed, data quality, and real value**.

### Clearly State Which Milestones Are Measured

- "From **commit to production**" is a technical lead time.
- "From **Product Backlog item started to Increment Done**" reflects development workflow.
- "From **idea to users receiving the feature**" is time to value.
- "From **release to seven-day retention evidence**" is outcome-learning latency.

Do not lump them into one metric without agreed boundaries. A team with ultra-short change lead time yet taking months to pick the right user problem still has huge room to improve in product discovery.

## 18. Continuous Delivery and Continuous Deployment in Scrum, Kanban, and XP

These two technical capabilities **are not product management frameworks**. They help produce Increments and gather feedback with less technical friction, while goals and coordination are governed by context.

### With Scrum

Scrum defines **Product Goal, Sprint Goal, Product Backlog, Sprint Backlog, Increment**, and inspect/adapt events. Scrum **never requires deploying only at Sprint end**.

- Developers can integrate, test, and produce multiple DoD-compliant Increments within one Sprint.
- Qualified Increments can be delivered/released **prior to Sprint Review** when appropriate.
- Sprint Review lets the Scrum Team and stakeholders inspect product outcomes; it is not a mandatory approval gate before code can deploy.
- Continuous Delivery gives the Product Owner and Scrum Team the capability to **choose when to deliver value** independent of rigid release schedules.
- Continuous Deployment can move qualified changes to production automatically, while **feature activation** can still follow Sprint Goals, rollout strategies, and user feedback.

**Definition of Done** protects Increment integrity. An unfinished PBI never becomes a completed Increment merely because the pipeline built code.

### With Kanban

Kanban visualizes changes from Ready through Developing, Test, Deploy, and Done, using **Definition of Workflow, WIP, SLE, and flow metrics**. A long "Ready to Deploy" queue points to a release bottleneck rather than coding speed.

Kanban teams can deploy continuously without fixed Sprints. Yet reliable forecasting still requires tracking variance by work-item type and watching **work item age** before changes stall too long.

### With Extreme Programming (XP)

Practices like **TDD/test-first, continuous integration, refactoring, pair programming, simple design, and small releases** lower the cost of change. CI/CD builds the execution infrastructure making those principles workable at team and production scale.

Not practicing TDD does not preclude Continuous Delivery; however, **lacking test, integration, and design discipline yields fast yet untrustworthy pipelines**. XP cuts repetitive manual checking via tight technical feedback loops.

### Three Dimensions That Must Move Together

| Dimension | Question | Related Practices |
| --- | --- | --- |
| **Value and priority** | What capability should we build for whom? | Product Goal, user stories, backlog, user research |
| **Technical delivery capability** | How do we ship compliant changes safely to production? | CI, Continuous Delivery/Deployment, XP, testing, rollouts |
| **Workflow and feedback** | Where is work blocked, and what did users tell us? | Kanban, flow metrics, monitoring, Sprint Review/retrospective |

Optimizing only one dimension risks **shipping the wrong product fast**, or **picking the right value yet failing to get it to users on time**.

## 19. End-to-End Scenario: Online Learning Platform Going from CI to Automated Deployment

This is a **hypothetical case study**; timelines, rollout tiers, and illustrative results are not real project data.

### 19.1. Product Need

Learners want to click "Continue Learning" to jump back to their exact in-progress lesson. The Product Owner splits the capability into slices:

| Slice | Value | Risks Needing Verification |
| --- | --- | --- |
| **S1** — Show in-progress lesson on same device | Cuts search time | Correct account retrieval, valid checkpoint data |
| **S2** — Resume on a second device | Seamless device switching | Update ordering and consistency |
| **S3** — Status feedback on network loss | Prevents learners thinking progress saved falsely | Retries, duplicates, conflicts, and recovery |
| **S4** — Improved handling when course access expires | Clear UX when content is blocked | Never serve protected content |

**Access permissions and accurate data** apply from S1 onward, never deferred until S4.

### 19.2. Initial Stage: CI Exists Yet Releases Are Large Batches

The team currently has:

- Automated builds and unit tests on merge.
- Infrequently run integration tests, with many manual checks.
- Monthly manual artifact copying onto servers by one operator.
- Database migrations executed from steps pasted in internal chat.
- Incidents surfaced via customer complaints; no dedicated metric for checkpoint errors.

**Diagnosis:** CI covers only part of the path; the road to production is **manual, unrepeatable, and heavily person-dependent**. They cannot yet claim reliable Continuous Delivery, much less Continuous Deployment.

### 19.3. Improving to Reach Continuous Delivery

The team sets an initial target: "Whenever S1 meets the Definition of Done and mandatory gates, it can deploy on demand via a verified workflow."

Changes:

1. Automate authorization tests for the checkpoint API, including wrong-ID access attempts.
2. Add integration and smoke tests for the basic continue-learning flow.
3. Build one digest-identified artifact, storing versions and check metadata.
4. Auto-deploy that artifact to staging and verify it.
5. Move migrations into a versioned workflow checking compatibility when old/new versions coexist.
6. Standardize production deploys via an on-demand pipeline—no manual file copies.
7. Monitor checkpoint write-failure rates, wrong-lesson opens, and security alerts.
8. Assign clear incident ownership and blast-radius mitigation steps for failed deploys.

**Desired result:** When shipping S1, the team skips dedicated packaging weeks; verified versions are **deploy-ready upon valid decision**. That is Continuous Delivery—no need yet to auto-deploy every change straight to production.

### 19.4. Deciding When to Release S1

Suppose the Product Owner trials S1 with opt-in learners. The team executes:

~~~text
CI and all mandatory gates: PASS
Artifact: clearly identified, verified on staging
Release request: confirmed
Pipeline: deploy verified artifact to production
Feature flag: enabled for pilot cohort per policy
Monitoring: watch data and errors
Outcome: measure "Continue Learning" behavior, process feedback
~~~

**Deployed** and **released to pilot** are two separate milestones; accountable owners must track both.

### 19.5. Considering Continuous Deployment

After several cycles, the team observes:

- High pipeline reliability and well-maintained critical tests.
- Most small changes do not need separate timing decisions.
- Canaries, smoke checks, health metrics, and risk-triggered rollout halts exist.
- Security, provenance, and deploy permissions satisfy policies.
- Clear operational owners and fix paths exist for production changes.

The team can pilot moving **an appropriate class of changes** to Continuous Deployment: once all gates pass, changes deploy automatically to production, initially with controlled exposure. For **compatibility-breaking migrations, sensitive data, or policies demanding extra scrutiny**, do not assume full automation overnight.

**Lesson:** Continuous Deployment is an **operational decision grounded in risk-control capability**, not merely flipping an "auto-deploy" switch.

### 19.6. Hypothetical Incident: API Returns Wrong Checkpoint for Some Learners

During a canary, the team observes rising "opened lesson mismatching checkpoint" events. Though HTTP error rates remain normal, this is a severe business defect.

Response procedure:

1. Halt traffic ramp-up and stop enabling the feature for more users.
2. If toggling the flag off is safe, disable the new flow for the pilot group; if needed, rollback/roll-forward the artifact.
3. Inspect **persisted progress data** to check for loss/corruption; never assume code rollback fixed data.
4. Notify product/operations owners per impact severity and support affected users per policy.
5. Create regression tests and add business guardrails before re-rolling out.
6. Update the Product Backlog, Sprint Backlog, or workflow per team practice.

**Good auto-deployment must pair with automated bad-signal detection and responsible response.**

### 19.7. Value Feedback Differs from Technical Feedback

Once S1 runs stably, the team might discover learners still miss the button. That does not mean the pipeline failed: **a pipeline can accurately deliver an unsuitable UX**. The Product Owner and Developers must observe learners and adjust stories or design.

Conversely, users might love the UX while progress data corrupts; safety must be secured before expanding. **Both technical feedback and value feedback are vital for Agile**.

## 20. Choosing Continuous Delivery vs. Continuous Deployment by Context

No universal ranking claims "Continuous Deployment always beats Continuous Delivery" across all products. Assess **risk, capability, and feedback goals**.

| Context | Direction Worth Considering | Questions to Clarify |
| --- | --- | --- |
| Web service platform with strong tests/observability, small edits | Continuous Deployment for qualified edits; progressive exposure | If a new version fails, can canary/flags/rollback stop it fast? |
| System with rare manual deploys and weak tests | Build reliable Continuous Delivery first | Can builds, tests, and deploys repeat safely on demand? |
| Embedded software needing external certification or workflows | Continuous Delivery for verified artifacts; release per obligations | What does "production" mean here, and who authorizes device rollouts? |
| Sensitive-data platform, complex migrations | Risk-tiered approach; strong pipeline, keep human gates for special edits | Which edits auto-deploy, and which demand prior checks? |
| App running many experimental features | Auto-deploy possible; flag or cohort-controlled release/exposure | Are user sampling, monitoring, and kill switches trustworthy? |
| Small product team with thin on-call coverage | Continuous Delivery first; weigh off-hours auto-deploys carefully | Who handles failures, does the pipeline enforce deploy windows and protect team health? |

### A Six-Question Decision Framework

1. **To what extent can changes be verified automatically?** Which risks lack signals?
2. **What is the fallout if wrong?** Cosmetic UI issue, or lost data, money, or privacy?
3. **What are detection and recovery capabilities?** Are monitoring, rollback/roll-forward, feature flags, and backups ready?
4. **Are there genuine approval obligations?** Legal, contractual, partner coordination, change governance?
5. **Are environments and artifacts consistent enough?** Are configs, migrations, dependencies, and permissions governed?
6. **Is deployment wait time the main bottleneck?** Or is the team stuck in requirement discovery, testing, or excessive WIP?

If most answers remain murky, **investing in solid Continuous Delivery and observability** yields more value than turning on Continuous Deployment prematurely.

## 21. Implementation Roadmap from CI to Reliable Delivery Capability

Below is a **suggested roadmap**, not mandatory certification steps.

### Step 1 — Map the Current Path

Follow one real change:

~~~text
Code change
  → review
  → integration
  → build
  → tests
  → artifact
  → staging
  → approval / release decision
  → production
  → user exposure
  → feedback
~~~

Record **waits, manual steps, owners, verification criteria, recurring defects, and durations**. You cannot optimize bottlenecks without agreeing on the path.

### Step 2 — Make CI Trustworthy

- Developers integrate small changes, avoiding long-lived branches.
- Important edits have reliable builds and fast check suites.
- Main branch failures get prompt attention.
- Add tests by real risk, not inflating coverage just for pretty reports.
- Track and resolve flaky tests.

**Check condition:** When a change breaks tested behavior, the team gets early signals quickly enough to fix before stacking more edits.

### Step 3 — Build Repeatable Artifacts and Deploy Pipelines

- Artifacts carry clear versions/digests and provenance.
- Avoid rebuilding different artifacts per environment.
- Manage configs and secrets outside source/artifacts with least privilege.
- Auto-deploy to staging; check contracts, migrations, and smoke behavior.
- Standardize production deploys, audit trails, and recovery workflows.

**Check condition:** Given a gate-passed artifact, the team can deploy on demand without secret manual steps or bypassing quality conditions.

### Step 4 — Achieve Continuous Delivery

- Qualified changes continuously stay in a deliverable state.
- Clear, repeatable production deployment path exists.
- Choosing release timing or cohorts never requires rebuilding the app.
- Team knows how to respond when environments, configs, or data drift.
- Post-deploy monitoring and rollout-stop capability exist.

**Check condition:** The team avoids weeks of code freezes to "stabilize before release"; qualified builds deploy when chosen at acceptable risk.

### Step 5 — Pilot Controlled Continuous Deployment

1. Pick relatively small, observable, risk-appropriate change types.
2. Express quality/policy gates as automated checks.
3. Enable auto-deploy on the normal path for selected change types.
4. Apply canary/progressive rollout or suitable safeguards.
5. Watch detection time, failure rate, recovery time, and team health.
6. Retain a **pause** switch and fallback to on-demand Continuous Delivery when needed.

**Check condition:** Frequency rises while quality and response capability stay protected; stakeholders understand how auto-deployment interacts with release policies.

### Step 6 — Use Feedback for Long-Term Improvement

Regularly examine:

- Where is the pipeline stalling?
- Which gates give false alarms, and which are missing?
- Which change types cause production defects?
- Do small changes yield usable Increments and user value?
- Do WIP, ownership, CI, or test environments need adjustment?
- Is the process sustainable for on-call and working hours?

**The goal is not "reach CD and stop," but sustaining a learning and delivery capability.**

## 22. Common Anti-Patterns

### 22.1. Calling Green CI "Continuous Delivery"

A successful build does not guarantee safe production deployment. Packaging, artifact verification, configs, migrations, deploy mechanics, and incident response are still required.

### 22.2. Calling Monthly Scripted Deploys "Continuous Deployment"

An on-demand deploy script can be a fine step toward Continuous Delivery. Yet if routine manual approvals and fixed monthly schedules govern all changes, it is **not automatic deployment of every qualified change**.

### 22.3. Confusing Continuous Delivery with Fully Manual Deployment

Continuous Delivery **does not require copying files or typing manual server commands**. On-demand deploy capability must be reliable and strongly automated. Picking timing differs from executing deployment mechanics.

### 22.4. Auto-Deploying Without Stop or Recovery Capability

Shipping faulty versions fast raises risk. Observability, guardrails, ownership, and suitable rollback/roll-forward plans are mandatory.

### 22.5. Assuming Automated Tests Prove Absolute Safety

Green CI is only as valid as current test cases and tools. Missing authorization, data-loss, or contract checks still leave products broken.

### 22.6. Turning Deployment Frequency into the Sole KPI

Counting deploys while ignoring change failure rate, recovery time, data quality, and outcomes drives perverse optimization. Never reward/punish individuals by deploy counts.

### 22.7. Rebuilding a Separate Artifact per Environment

If production runs binaries different from what passed staging, quality evidence weakens. Keep identified artifacts and promote the exact build with governed configs.

### 22.8. Making Compatibility-Breaking Database Migrations in One Step

Coexisting old/new app instances crash if schemas change abruptly. Use compatible expand-then-contract strategies when qualified; understand rollback limits.

### 22.9. Misusing Feature Flags

Flags do not replace server-side authorization, auto-fix data bugs, or remove technical debt. Keep owners, state tests, and cleanup plans.

### 22.10. Skipping Data Rules Because Release Targets Only 1% of Users

Data-leak or progress-corruption bugs still harm that 1%. Narrow rollouts limit blast radius **yet never excuse** skipping mandatory checks.

### 22.11. Dropping Tests to Speed Up a Slow Pipeline

Invest in tiered feedback, test data, environments, and fixing flaky tests before cutting critical verification. Pipeline speed is not the sole goal.

### 22.12. Keeping Long-Lived Branches

Running CI only when merging after three weeks delays integration feedback. Split changes small, integrate frequently, and guard unready behavior cleanly.

### 22.13. Optimizing Deploy Steps While Ignoring Product Bottlenecks

A team can deploy in minutes yet spend two months figuring out the right story. Measure end-to-end and improve discovery, prioritization, story splitting, and value validation.

### 22.14. Using "Agile" to Bypass Real Approval Obligations

If compliance or mandatory policies apply, satisfy them consistently. Never trade safety or legal duties merely to claim Continuous Deployment.

### 22.15. Deploying Off-Hours Without Support Coverage

Auto-deploying when monitoring and responders are unavailable prolongs fallout. Align deploy windows, scope, auto-halts, and realistic on-call capacity with risk.

### 22.16. Assuming Deploy Success Means Users Received Value

A feature may remain toggled off or fail to solve user problems. Separate deploy, release, adoption, outcome, and post-product feedback.

## 23. Practice Exercise: Classifying Pipelines

Read four scenarios and classify each as **CI, Continuous Delivery, or Continuous Deployment**, explaining the deciding criterion. These are illustrative scenarios, not real teams.

| Team | Current Practice | Best Classification |
| --- | --- | --- |
| **A** | Runs build and unit tests on merge, yet batches code quarterly with manual server steps | **Scoped CI**; insufficient evidence for Continuous Delivery |
| **B** | Build, test, scan, package, staging, and production deploys are automated; production runs only upon valid release request | **Continuous Delivery** |
| **C** | Every change passing quality/policy gates auto-deploys to production; monitors canaries and halts on error | **Continuous Deployment** on the described change path |
| **D** | Auto-deploys yet disables all tests and lacks monitoring because pipeline kept failing | Has **auto-deploy mechanics**, yet is **not trustworthy Continuous Deployment** |

### Discussion Questions

1. What single factor separates B and C?
2. Can B operate with zero manual SSH steps?
3. If C uses feature flags keeping capabilities disabled, does it still count as Continuous Deployment?
4. What must D fix before claiming safe capability?
5. If C auto-halts during incidents, why does that not contradict auto-deployment?

**Hint:** The core distinction between B and C is **the routine production-deploy trigger**, not whether tests run automatically. B can still automate all deploy mechanics; C can decouple exposure via flags while controlling risk.

## 24. Application Exercises for a Concrete System

### Exercise A — Map a Pipeline from Current State

Suppose the team building "Continue Learning" has:

- Automated unit tests on merge.
- Tester manually running authorization checks on staging.
- Admin running manual deploy commands biweekly.
- No alerts for wrong checkpoints.
- Database migrations lacking rollback checks.

Draw the flow **from commit to learner feedback**, marking:

1. Which steps already have CI?
2. Where are human bottlenecks or missing quality evidence?
3. What must be automated first to reach Continuous Delivery?
4. What prerequisites must hold before trying Continuous Deployment?
5. Which risks cannot be solved by pipeline automation alone?

**Hint:** Security, data, and monitoring must be planned. Auto-deploying unverified artifacts merely ships bugs to users faster.

### Exercise B — Distinguish Deploy and Release

The pipeline auto-deploys new feature code to production after tests pass, while the feature flag remains off. Three days later, the Product Owner enables the feature for one learner cohort without deploying new code.

Answer:

1. When was it **deployed**?
2. When was it **released** to the trial group?
3. Can this qualify as Continuous Deployment? Why?
4. When can product outcomes be concluded?
5. Why must flags never replace backend authorization checks?

**Hint:** Deploy and release are separate milestones. Independent exposure decisions do not negate auto-deployment capability. Outcomes require proper data and observation.

### Exercise C — Designing Quality Gates

For a study-progress API, propose:

| Risk | Pre-Production Evidence | Post-Production Signal |
| --- | --- | --- |
| Returning another account's data | ... | ... |
| Retries overwriting progress | ... | ... |
| Migration losing checkpoints | ... | ... |
| API too slow during peak hours | ... | ... |
| Users failing to notice Continue Learning button | ... | ... |

**Hint:** Not everything can be fully tested pre-deploy. Business and operational quality require proper tests; usability requires user trials and real-world monitoring.

### Exercise D — Selecting a Deployment Strategy

One API change is backward-compatible with old apps, guarded by a feature flag and reliable metrics. Another change drops a database column used by several services.

1. Which change suits trying canary/auto-deploy first?
2. Which requires an expand–migrate–contract design?
3. What happens if rolling updates run old and new versions side by side?
4. Why might code rollback fail to save data?
5. Which decisions belong in the backlog ahead of release?

**Hint:** Avoid forcing identical "auto-deploy immediately" mechanics onto changes with vastly different risks and compatibility constraints.

### Exercise E — Measuring Post-Automation Effectiveness

Before improvement, changes averaged 12 days from merge to deploy waiting on releases; afterward, most qualified changes reach production the same day. However, production errors also rose.

Propose at least **three measures** and **two actions** to verify whether the system genuinely improved. Separate wait times, quality, and user impact.

**Hint:** Inspect change lead time, deployment frequency, change failure rate, recovery time, work item age, business-error metrics, and user feedback. Actions can tune gates, canaries, tests, auto-deploy scope, or lower WIP.

### Exercise F — Practicing Alongside Scrum and Kanban

A Scrum Team sets the Sprint Goal "Learners resume the exact in-progress lesson." Mid-Sprint, Developers create two Done Increments, yet the release calendar runs only monthly. The internal Kanban board shows many cards queued at "Ready to Deploy."

Answer:

1. Does Scrum mandate waiting until Sprint Review to deploy?
2. Which bottleneck can Continuous Delivery clear?
3. With auto-deploy active, what does the Product Owner still decide regarding feature exposure?
4. Which Kanban metric measures the release queue?
5. How can XP raise confidence in changes?

**Hint:** Combine practices deliberately: Scrum preserves Sprint Goal and Done; Kanban exposes bottlenecks; XP drives testing/integration; pipelines move compliant software to production when appropriate.

## 25. Simulation Workshop: Choosing a CD Model and Rollout Policy

This is a **60–75 minute workshop** for learners or Scrum Teams, not a mandatory event in Scrum or DevOps.

| Step | Suggested Time | Activity | Output |
| --- | ---: | --- | --- |
| **1. Pick a change** | 10 min | Select a small user story with clear behavior and risks | Feature goal and scope |
| **2. Map current delivery path** | 10 min | List commit, CI, artifact, tests, staging, deploy, release | System map and waits |
| **3. Design Continuous Delivery** | 15 min | Choose gates, artifacts, on-demand deploy, monitoring | Pipeline able to push qualified builds to prod |
| **4. Evaluate Continuous Deployment** | 10 min | Review change types, risk gates, canary, flags, stop rules | Auto-deploy yes/no decision and rationale |
| **5. Incident scenario** | 10 min | Simulate data bug or latency spike in canary | Stop/recovery plan and owners |
| **6. Measure and learn** | 10–20 min | Pick speed, stability, and value metrics | Plan to inspect impact after several cycles |

### Workshop Evaluation Criteria

- Does the pipeline trace **the exact artifact** across required gates?
- Does it distinguish **deploy-timing decisions** from **automated deploy mechanics**?
- Are **detection, halt, and recovery** mechanisms defined for materialized risks?
- Does rollout scope match risk and user permissions?
- Is there a way to gather product feedback after real user exposure?
- Do metrics support decisions rather than merely generating crowded dashboards?

A great outcome may be **choosing Continuous Delivery over Continuous Deployment** when grounded in clear evidence and risk rationale. Never grade based on "automate as much as possible."

## 26. Checklist Before Declaring Continuous Delivery

- [ ] Developers integrate changes frequently enough to catch bugs early.
- [ ] CI provides reliable builds, tests, and failure signals; main branch never stays red long.
- [ ] Critical quality and security requirements have explicit gates or evidence.
- [ ] Artifacts are clearly identified; team knows which build passed checks and which runs live.
- [ ] Pipeline can deploy **that exact artifact** to target environments on demand.
- [ ] Secrets and configs are governed outside source/artifacts per policy.
- [ ] Database changes carry compatibility and recovery strategies.
- [ ] Deployments do not rely on undocumented manual operations.
- [ ] Post-deploy health/smoke checks, monitoring, and owners exist.
- [ ] Deployment or data incident remediation exists; never assume code rollback suffices.
- [ ] Permissions and approval policies are explicit with compliance evidence where needed.
- [ ] Qualified versions can be **delivered when selected**, without multi-week packaging delays.
- [ ] **Deploy, release, and outcome** are kept distinct; never claim false value from a green build.

## 27. Checklist Before Adding Continuous Deployment

- [ ] Continuous Delivery is sufficiently stable in the target context.
- [ ] Clear definitions specify which change types auto-deploy vs. require exceptions.
- [ ] Quality/policy gates on the auto-deploy path are verified and trusted.
- [ ] Qualified versions along the normal path **deploy automatically** to production without routine per-change manual sign-off.
- [ ] Pipeline supports pausing, halting, or blocking rollouts when conditions degrade.
- [ ] Data, security, compatibility, and permission risks are governed before auto-deploying.
- [ ] Canary/rolling/blue–green/flags apply where suitable, backed by justified guardrails.
- [ ] Monitoring tracks both **technical health and business correctness**.
- [ ] Designated people/functions can respond if auto-deploy triggers incidents within operating windows.
- [ ] Rollback/roll-forward and data-recovery mechanisms are verified proportionally to risk.
- [ ] Feature exposure is controlled separately when needed, avoiding exposing everything just because code is in production.
- [ ] Speed, failure rate, recovery time, and user-outcome metrics are active.
- [ ] When adverse impacts arise, the organization willingly slows cadence or reverts to on-demand deploys rather than clinging to a label.

## 28. Further Reading and Conclusion

- Jez Humble and David Farley, *Continuous Delivery: Reliable Software Releases through Build, Test, and Deployment Automation* (2010): foundation on deployment pipelines, releasability on demand, testing, and automation.
- [Martin Fowler — Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html): mindset of frequent integration and early feedback.
- [Martin Fowler — Continuous Delivery](https://martinfowler.com/bliki/ContinuousDelivery.html): explaining always-releasable software capability.
- [DORA — DevOps Research and Assessment](https://dora.dev/): research and metrics assessing delivery capability, stability, and improvement.
- [Google SRE Books](https://sre.google/books/): reliability, SLOs, monitoring, incident response, and service operations.
- [The Scrum Guide](https://scrumguides.org/): Increment, Definition of Done, Sprint Goal, and inspect/adapt events; Scrum does not limit releases to Sprint end.
- [The Kanban Guide](https://kanbanguides.org/): Definition of Workflow, WIP, throughput, cycle time, work item age, and flow improvement.
- Kent Beck and Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd ed. (2004): test-first, continuous integration, refactoring, and small releases.
- [Agile Manifesto](https://agilemanifesto.org/): values prioritizing working software, collaboration, feedback, and responding to change.

**Conclusion:** **Continuous Integration** ensures small changes integrate and verify early. **Continuous Delivery** keeps a verified version **reliably deployable on demand**. **Continuous Deployment** automatically moves **every qualified change** on the normal delivery path to production without routine per-change manual deployment approval. Both delivery models must safeguard **quality, security, data, observability, and incident response**.

Agile's destination is **not maximizing deploy counts**. It is the capability to **deliver useful software to users early, measure trustworthy feedback, adapt the backlog, and improve engineering continuously**. A team choosing controlled Continuous Delivery while delivering value reliably and often may outperform one auto-deploying everything without knowing when its product causes harm. Pick deployment policies aligned with risk, measure real outcomes, and build the capability to always change when new insights arrive.
