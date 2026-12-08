# Integrating Compliance and Verifiable Evidence into Agile Workflows

> **Core idea:** Compliance should not be a "paperwork gate" that appears only after code is finished. An Agile team turns **confirmed constraints** into **verifiable behavior, controls, and completion criteria**, while generating and storing **trustworthy evidence right where work happens**. The goal is delivering adaptive, valuable software with provable fulfillment of relevant obligations—not turning every Sprint into a signature hunt for trivial edits.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **compliance obligations, internal policies, risks, controls, acceptance criteria, evidence, and approval decisions**.
2. Translate data-protection, access-control, or accessibility requirements into **Product Backlog Items**, acceptance criteria, test cases, and reconcilable evidence.
3. Establish **bidirectional traceability** from obligation sources to code edits, checks, results, versions, and authorized confirming roles.
4. Select suitable verification levels across **static checks, unit/component, contract/integration, E2E, manual checks, and expert reviews**, never mistaking automated tests for proof of every obligation.
5. Embed controls into **Definition of Done, CI/CD, reviews, and release policies** proportionate to risk.
6. Spot evidence that **lacks context, expired, matches the wrong version, lacks trustworthiness, or exposes sensitive data**.
7. Handle **exceptions, compliance debt, blockers, and incidents** transparently with proper decision authority and mitigations.
8. Apply Scrum, Kanban, XP, and flow metrics to cut **control wait times** while protecting quality.
9. Design a risk-based verification plan for a learner progress-saving feature, including a requirement–evidence matrix and improvement actions.

## 2. Opening Scenario: "Code Complete" Yet Unshippable

A Scrum Team building an online learning platform wants to add **progress saving and lesson resumption**.

Early in the Sprint, the team selects the user story:

> "As an active learner, I want to save and resume progress so I don't have to restart from the beginning."

Developers finish coding, unit tests go green, and the UI runs. Right before release, questions hit:

- **Who may read progress?** Can a learner view someone else's data by changing an API parameter?
- **Which data truly needs saving?** Does storage include unnecessary personal details?
- **What does "Saved" mean?** Can UI show success before persistence confirms?
- **Is there a change trail?** Where are access decisions and mandatory checks recorded?
- **Who holds authority to accept residual risk?** Does policy demand a separate review before user enablement?
- **Which evidence ties to this release?** Does a green CI screenshot from another branch suffice?

The team built partial functionality yet **failed to prove critical constraints**. Discovering controls late triggers rework, blocks releases, and delays user value.

An Agile-capable team does not react by saying "skip controls to go fast." They **clarify obligations with authorities, pull them into backlogs and Done criteria, verify early, store evidence cleanly**, and adapt plans as new facts appear.

> **Workflow design question:** "Which requirements bind this change, what evidence proves compliance, who evaluates it, and **at which step** can the team get the earliest trustworthy feedback?"

## 3. Foundational Terms: From Obligations to Evidence

### 3.1. Do Not Conflate These Concepts

| Concept | Question Answered | Fictionalized Learning Platform Example |
| --- | --- | --- |
| **Obligation source** | Why is this mandatory? | Active contract, data protection policy, regulation, or internal control rule |
| **Compliance requirement** | What exact condition must hold? | Only authorized accounts may access a given learner's progress |
| **Risk** | What goes wrong if unmet? | One learner reads or alters another learner's progress |
| **Control** | What preventive, detective, or corrective safeguard applies? | Server-side resource authorization check before reads/writes |
| **Acceptance criteria** | How must the PBI behave to be accepted? | Unauthorized requests are denied without returning data |
| **Definition of Done (DoD)** | Shared quality bar to consider an Increment complete? | Integrated, risk-based tests pass, mandatory control proof traceable |
| **Evidence** | What proves the control works for this scope/version? | Integration test output tied to commit/build plus sanitized test logs |
| **Review / approval** | Who holds authority to conclude or accept residual risk? | Role designated by organizational policy |
| **Exception** | Which unmet condition needs authorized handling? | Mandatory test skipped due to broken staging environment |
| **Traceability** | Can we trace obligations → controls → PBIs → code → tests → evidence → decisions? | Link CTL-ACCESS-01 → PBI-42 → PR-42 → tests → build |

**Note:** A link to a test run **never proves compliance automatically**. Results must still cover the right scope, version, environment, criteria, and assurance depth required by the obligation.

### 3.2. Not All "Compliance" Requirements Work the Same Way

Real constraints originate from:

1. **Applicable laws or regulations:** Depends on jurisdiction, data type, subjects, and business activities.
2. **Customer / partner contracts:** Terms on access, security, data handling, reporting, or evidence.
3. **Internal policies and standards:** E.g., permission governance, secret protection, change trails, reviews.
4. **Industry standards or certifications:** Scope and proof depend on the specific program.
5. **Technical / operational constraints:** Reliability, recovery, release controls, legacy system limits.

Never declare a standard **mandatory for all software**. Before scheduling work, confirm **source, version, applicable scope, authorized interpreter, and accepted verification proof**.

Examples here use **fictionalized policies to teach workflow design**; they are not legal advice or claims that any particular law/standard always governs learning platforms.

### 3.3. Compliance Does Not Guarantee Product Value

A feature can:

- **Satisfy several controls** while learners have zero need for it.
- Lift **user outcomes** while breaching access controls.
- Pass **unit tests** without verifying real database connections.
- Hold **release approval** once yet lose compliance after configuration drift.

Teams must view **Product Goal, Increment quality, mandatory constraints, and usage feedback** together. "Compliant" never means all risks disappeared.

### 3.4. Three Assurance Layers Should Stay Explicit

| Layer | What You Want to Know | How to Inspect |
| --- | --- | --- |
| **Control design** | Does the intended safeguard fit the risk and obligation? | Threat/risk review, architecture, policy, specialist review |
| **Control implementation** | Do code and configs actually implement that safeguard? | Peer review, static/unit/component/contract/integration tests |
| **Operational effectiveness** | Does the safeguard keep working in live production? | Telemetry, access audits, scoped audits, incident tracking |

A design diagram never proves code exists. A green CI run never proves production configs stayed untouched. State clearly **which layer a piece of evidence supports**.

## 4. Turning Abstract Requirements into Testable Conditions

### 4.1. Start from the Control Objective

Overly vague requirement:

> "The system must protect learner data."

Untestable as stated because it omits **which data, who acts, under what rules, and what happens on failure**. Clarify via concrete questions:

- Which data needs protection: progress, profiles, lesson content, activity logs?
- Who are the actors: learners, instructors, support, admins?
- Which actions: read, write, delete, export, edit?
- Under which context: same account, role, tenant, active session?
- How must denials behave?
- What logging is mandatory, and which fields may appear?
- Are there retention, deletion, or residency rules? Who confirms?

**Crucial point:** Developers must never guess vague legal duties into arbitrary numbers or rigid policies just to write a test.

### 4.2. Traceable Requirement Template

~~~yaml
# Educational example, not an official compliance schema.
requirement_id: REQ-ACCESS-01
source_type: "Illustrative internal policy"
source_reference: "POL-DATA-04, confirmed version"
applicability: "Learner progress read and update APIs"
purpose: "Prevent unauthorized reads/edits of another learner's data"
risk: "Unauthorized disclosure or tampering of learning progress"
control_id: CTL-ACCESS-01
control: "Server enforces resource authorization prior to read/write"
acceptance_examples:
  - "Authorized subject reads own permitted progress"
  - "Unauthorized subject is denied with zero data leak"
verification:
  - "Unit/component tests on authorization logic"
  - "API/integration tests checking cross-account access"
evidence_required:
  - "Test results tied to build/commit"
  - "Control review and policy conclusion"
accountability: "Role defined by organizational policy"
review_trigger: "Policy, API, role model, or architecture changes"
~~~

In real products, **source_reference and accountability** must come from authoritative owners. Here they serve purely as illustrative labels.

### 4.3. Use Acceptance Examples to Eliminate Dual Interpretations

Assume the illustrative policy: **learners may view only their own progress**, absent explicitly confirmed rights for other roles.

~~~gherkin
Feature: Progress access control
  To prevent unauthorized disclosure of learning records

  Scenario: Learner views own progress
    Given account A is validly authenticated
    And lesson progress belongs to account A
    When A requests to read that progress
    Then the system returns permitted data per contract

  Scenario: Learner cannot view another's progress
    Given account A is validly authenticated
    And lesson progress belongs to account B
    And A lacks authorization to access B's data
    When A requests to read B's progress
    Then the system denies the request per policy
    And does not expose B's progress data
~~~

Gherkin clarifies behavior yet **does not create executed tests automatically**. Step definitions, environments, controlled test data, and confirmation that scenarios match real risks are still needed.

### 4.4. Clarify Edge Cases and Exceptions

Questions to resolve:

| Question | Impact If Unclear |
| --- | --- |
| May instructors view progress for learners in their own class? | Permissions too broad or wrongly denied |
| Does customer support need temporary read access? | Missing approval and logging controls |
| Can locked accounts still reach old data? | Permission lifecycle flaw |
| What error does the API return on denial, and what does it reveal? | Existence-enumeration leakage |
| Could UI-cached permissions go stale? | Client checks fail to protect server data |
| What if a session expires mid-action? | Unspecified edge behavior |
| What happens on account deletion or data requests? | Unclear retention/deletion duties |

Never invent an "all-powerful support role" just to simplify testing. **Permissions and exceptions must be confirmed by authorized owners.**

### 4.5. Separate Behavioral Criteria from Evidence Duties

| Needed Artifact | Meaning | Example |
| --- | --- | --- |
| **Acceptance criteria** | How the feature must behave | Unauthorized actor is denied |
| **Test** | Verifies a specific example | API test with two test accounts and distinct IDs |
| **Evidence artifact** | Records results, scope, and verified version | Test run tied to commit, environment, timestamp |
| **Control review** | Confirms design and coverage per policy | Authorized reviewer's conclusion |
| **DoD** | Increment-wide quality bar | Integrated, required tests and mandatory controls pass |
| **Release decision** | Permitted to expose to users right now? | Gate evidence and residual risk handled under authority |

**One test can satisfy multiple goals**, yet note explicitly what it proves instead of duplicating suites just because two teams use different terminology.

## 5. Tracing from Obligations to Increments and Back

### 5.1. Why Bidirectional Traceability?

**Top-down (obligation → execution):** For REQ-ACCESS-01, which PBIs, code changes, tests, and results prove the control works?

**Bottom-up (change → obligations):** When a PR touches the progress API, which controls require re-verification, and which past evidence becomes stale?

Traceability only helps when it **spots gaps and gauges change impact**, not when counting table rows.

### 5.2. Illustrative Traceability Matrix

| Source ID | Constraint / Control | PBI or Work Item | Verification | Expected Evidence | Status |
| --- | --- | --- | --- | --- | --- |
| REQ-ACCESS-01 | Authorized progress read/write | PBI-42 | Auth unit tests; cross-account API integration | Build-linked test run + access review | In progress |
| REQ-STATE-02 | Never show "Saved" without confirmation | PBI-43 | UI component + contract + targeted E2E | Test run and contract version | Incomplete |
| REQ-LOG-03 | Avoid excess PII in logs | PBI-44 | Log schema review + test log inspection | Control doc and review output | Scope check needed |
| REQ-A11Y-04 | Controls/status meet selected accessibility criteria | PBI-45 | Static checks + keyboard testing + expert check | Results per standard/version | Not started |
| REQ-REL-05 | Detect and recover save errors per service targets | PBI-46 | Integration/resilience + ops checks | Scenarios, logs, trial conclusion | Planned |

All IDs, rules, and statuses are **purely illustrative**. Real products must specify exact standard versions for **REQ-A11Y-04** and organization-confirmed targets for **REQ-REL-05** instead of placeholder numbers.

### 5.3. Evidence Chain Diagram

~~~mermaid
flowchart TD
    N["Active obligation source"] --> R["Requirements in applicable scope"]
    R --> C["Controls and target risk reduction"]
    C --> P["PBIs / acceptance criteria / DoD"]
    P --> I["Versioned code, configs, docs"]
    I --> T["Verification: automated + specialist"]
    T --> E["Evidence: result, time, build, scope"]
    E --> D{"Required conditions met?"}
    D -->|"Not yet"| B["Blocker / fix / authorized exception review"]
    D -->|"Yes"| A["Increment and appropriate release decision"]
    A --> O["Monitor live effectiveness, changes, incidents"]
    O --> R
~~~

This educational model is **not a rigid approval diagram for every company**. Different products may insert gates or run independent checks in parallel.

### 5.4. Traceability Status Must Stay Fresh

A matrix marking "tests passed" last month **stops being valid** once:

- API contracts change.
- Production permission configs change.
- The obligation source updates versions.
- A service switches providers or deployment regions.
- A test stops running in the pipeline.
- Authorization logic gets refactored.

When changes hit, **reassess how much old evidence still holds**, rather than merely flipping spreadsheet cells.

### 5.5. Traceability Need Not Require Manual Linking Everywhere

Cut overhead using:

- Stable requirement/control IDs in tickets and PRs.
- Behavioral test names linked to PBIs/requirements.
- CI automatically attaching commit SHA, build ID, environment, timestamp, and suite name.
- Versioned policy documents with explicit effective status.
- Review rules targeting high-risk control changes.

Yet **automated links** do not verify control quality. Knowledgeable people still verify whether tests validate the **actual control goal** rather than merely sharing a requirement ID.

## 6. What Makes Verification Evidence High Quality?

### 6.1. Evidence Is More Than a Green Screenshot

A passing test still **fails release readiness** if it lacks:

| Attribute | Verification Question | Gap Signal |
| --- | --- | --- |
| **Relevance** | Does it test the actual requirement and risk? | Test checks only valid API calls while obligation requires rejecting unauthorized users |
| **Authenticity / provenance** | Who/what generated it; is the source verifiable? | Screenshot lacks build link or input context |
| **Version accuracy** | Which commit, artifact, config, and contract ran? | Old branch result reused for new release |
| **Scope / env fidelity** | Does test env represent the target control risk? | Mock approves rights while real DB query skips check |
| **Completeness** | Covers happy path, failure modes, and key edges? | Happy path only; zero cross-account tests |
| **Reproducibility** | Clear criteria, steps, test data, and method? | Note saying only "manually checked, OK" |
| **Integrity** | Protected against tampering or accidental deletion? | Result file editable without trace |
| **Timeliness / validity** | Needs re-test after changes or time window? | Config changed while old review stays marked valid |
| **Security & data minimization** | Free of leaked secrets or sensitive PII? | Logs capture tokens or personal content |
| **Retrievability** | Can authorized reviewers find it promptly? | Stored on a personal laptop or expiring link |

Not every test needs identical formality. **Assurance depth and retention should fit real obligations**, avoiding busywork that adds zero confidence.

### 6.2. Structured Evidence Record Example

~~~yaml
# Illustrative manifest example, not a specific CI system artifact.
evidence_id: EVD-ACCESS-2026-0042
requirement_id: REQ-ACCESS-01
control_id: CTL-ACCESS-01
verification_type: "API integration test and control review"
test_suite: "progress-access-integration"
commit_sha: "<actual-CI-recorded-commit-sha>"
build_id: "<actual-CI-recorded-build-id>"
artifact_version: "<artifact-version>"
environment: "Controlled integration environment"
execution_time: "<actual-UTC-timestamp>"
result: "PASS only if all mandatory checks genuinely pass"
test_summary:
  allowed_access: "Passed per defined criteria"
  denied_cross_account_access: "Passed per defined criteria"
open_questions:
  - "Support role access scope requires separate review"
review_reference: "<link to authorized conclusion>"
storage_reference: "<approved storage location>"
retention_policy: "<confirmed retention rule>"
~~~

These are **schema field examples**, not live evidence. Angle-bracket values must be **recorded by real systems or authorities**, never filled in manually to look clean.

### 6.3. Positive Results Must Pair with Negative Results Where Needed

For access control, testing "A reads A's progress" is necessary yet insufficient. Also test:

- A cannot read B's progress.
- A cannot write B's progress.
- Invalid roles or sessions fail safely.
- Responses and logs omit sensitive details per policy.

Some products also need tests for support roles, multi-tenant isolation, or mid-session permission revocations. **Derive cases from the real permission model**, never copying generic lists that miss product specifics.

### 6.4. Manual Evidence Has Value When Documented Well

Accessibility audits or complex operational drills often require human testing. Records should capture:

- Specific criteria or requirements checked.
- Pages, flows, devices, and versions covered.
- Methodology and assistive/test tools used.
- Tester or authorized reviewer role per policy.
- Findings, limits, severity, and conclusion.
- Linked remediation items for open gaps.

Never call a manual review "automated compliance proof." Conversely, **never dismiss manual verification** when automated tools miss real user risks.

### 6.5. Evidence Integrity and Lifecycle

A sensible evidence lifecycle:

~~~mermaid
flowchart LR
    A["Verification produces result"] --> B["Attach source, build, timestamp, scope"]
    B --> C["Store in authorized, access-controlled repository"]
    C --> D["Review / reconcile per policy"]
    D --> E["Inform quality / release decision"]
    E --> F["Monitor changes and expiry"]
    F --> G{"Still valid?"}
    G -->|"No"| H["Re-verify or replace"]
    G -->|"Yes"| I["Retain and retrieve when needed"]
~~~

**Never pick retention windows arbitrarily.** Obligation sources mandate varying durations, formats, access rules, and deletion duties; confirm them with authorities and design accordingly.

### 6.6. When Tests Are Green Yet Evidence Fails

| Symptom | Why Insufficient? | Next Step |
| --- | --- | --- |
| Unit tests pass for auth helper | Unproven how API extracts real identity/resource | Add boundary-level integration tests |
| Local branch passes; release builds another commit | Version mismatch | Re-run and bind evidence to release artifact |
| Technically complete log leaks tokens | Breaches evidence security rules | Scrub sensitive data; run incident steps if needed |
| Review approved without scope statement | Unclear which obligations were assessed | State scope explicitly and confirm authority |
| Dashboard shows 100% compliance | May only count checked boxes | Audit source quality and risk coverage |
| CI skipped test due to down env | Zero PASS evidence exists | Block, restore env, or run valid exception path |

## 7. Embedding Checks into CI/CD and the Development Flow

### 7.1. Shift Feedback Left Instead of Crowding Release Day

A balanced strategy spans stages:

| Stage | Controls / Feedback to Consider | Generated Evidence |
| --- | --- | --- |
| **Discovery / refinement** | Confirm obligation source, scope, risks, acceptance examples | Requirement record, risk/control map, open questions |
| **Design** | Threat modeling, data-flow review, access/data rules | Design conclusions, decisions, residual risks |
| **Coding** | Compile, lint, unit/component tests, TDD, small reviews | Local runs and versioned changes |
| **Pull request** | Risk-based static/security checks, core contracts, peer review | Commit/PR-linked CI output |
| **Integration** | API–DB, permissions, schema/migrations, logging, dependency faults | Build/environment integration runs |
| **Pre-release** | Mandatory quality gates, specialist sign-off if required, readiness | Release conclusion and linked evidence |
| **Post-release** | Monitoring, live permissions, config drift, incidents, re-verification | Operational trails and remediation decisions |

This is an **adaptable structure**, not a single rigid gate sequence for all projects. Every key rule needs **early feedback signals** so surprises don't block launch.

### 7.2. Conceptual Pipeline in YAML

~~~yaml
# Pseudocode: organizational pattern, NOT ready-to-run CI syntax
# for any specific CI vendor.
on_pull_request:
  - compile_and_type_check
  - unit_and_component_tests
  - targeted_static_security_checks
  - required_api_contract_tests
  - access_control_integration_tests
  - peer_review_for_sensitive_changes

on_mainline:
  - integration_tests_with_isolated_data
  - database_migration_compatibility_checks
  - verify_required_test_reports_are_present
  - attach_commit_build_and_environment_metadata

before_release:
  - confirm_definition_of_done
  - check_release_artifact_matches_verified_build
  - verify_required_controls_for_release_scope
  - obtain_authorized_assessment_if_policy_requires
  - record_remaining_risks_and_decisions

after_release:
  - deployment_smoke_checks
  - monitor_authorization_failures_and_errors
  - review_configuration_drift_and_incidents
  - reassess_evidence_after_material_changes
~~~

**Critical rule:** Unexecuted steps **must never default to PASS**. Report **Not Run / Blocked / Unknown** honestly per policy instead of faking green.

### 7.3. Not Every Control Is a CI Check

Examples:

- **Secret scanning:** Catches some leaked secrets automatically; never proves all secrets are safely managed.
- **Dependency scanning:** Flags vulnerable packages; still requires assessing exploitability, reachability, and remediation.
- **SAST:** Finds certain flaw patterns; carries false positives and false negatives.
- **Contract tests:** Guard producer/consumer expectations; do not prove business rules or real permissions.
- **Static accessibility checks:** Catch common markup issues; manual interaction checks remain vital.
- **Threat-model review:** Examines design flaws; cannot be replaced by a tool badge.
- **Production monitoring:** Detects live anomalies post-release; never excuses skipping pre-release controls.

**Automation has limits**, yet cuts manual copy-pasting and accelerates early feedback when designed well.

### 7.4. Test at the Lowest Layer That Delivers Real Assurance

| Risk | Effective Verification Mix | Why One Layer Falls Short |
| --- | --- | --- |
| Data-access rules | Unit/component + API integration + risk-based security review | Mocked unit tests don't prove API identity binding |
| Sensitive data in logs | Code review + log integration check + ops inspection | Static regex misses dynamic log paths |
| API schema change exposing fields | Contract + integration tests | Valid schema can still leak unauthorized data |
| Progress corrupted during migration | Integration/migration + recovery rehearsal | Unit tests miss real DB behavior |
| Status alerts fail keyboard/screen reader | UI component + manual accessibility check | Automated DOM checks miss real usability |
| Config drift widens role permissions | Config review + integration/live controls | Staging config may diverge from production |

There is no **universal unit/integration/E2E ratio**. Pick layers by impact, reliability, and cost while guarding mandatory controls.

### 7.5. Fast Feedback Must Stay Trustworthy

A 3-minute pipeline that is **falsely green** because access checks are absent gives false comfort. A 3-hour suite on every commit gets ignored.

Balance:

1. **Detection:** Which critical controls are checked?
2. **Latency:** How fast do results reach someone who can fix them?
3. **Stability:** Do unrelated env/data flakes break runs?
4. **Diagnosability:** Do failures pinpoint the broken control and root cause?
5. **Upkeep cost:** Do tests break on harmless internal edits?
6. **Evidence fidelity:** Do results bind to the right version and scope?

When integration tests bottleneck Sprint end because they never ran earlier, the issue is **feedback-loop and workflow design**, not "QA being slow."

## 8. Definition of Done, Acceptance Criteria, and Release Conditions

### 8.1. Distinguish Three Criteria Layers

| Layer | Scope | Example |
| --- | --- | --- |
| **Acceptance criteria** | Item-specific behavior for a PBI/capability | API denies B's progress when A lacks rights |
| **Definition of Done** | Shared Increment quality bar | Integrated, mandatory checks pass, zero unmet quality bars |
| **Release criteria / approval** | Rules to expose a version to users under real policy | Artifact matches build, controls verified, rollout/recovery ready |

Passing one acceptance test **does not make a PBI Done** if DoD criteria remain unmet. Meeting DoD **does not automatically mean released**, as release governance may carry separate operational or approval rules.

### 8.2. Scrum and Definition of Done

Per Scrum Guide 2020:

- An **Increment** is a usable stepping stone integrated with prior Increments.
- **Definition of Done** is the formal description of the Increment state when it meets required product quality measures.
- If a PBI misses DoD, it **cannot be released or presented as a completed Increment** at Sprint Review; it returns to the Product Backlog.
- Organizations may set **minimum DoD standards**. Scrum Teams must comply, or create an appropriate DoD if none exists.

In regulated or constrained settings, embed **relevant mandatory quality conditions** into DoD and daily engineering. No Agile rule authorizes weakening quality near Sprint end.

### 8.3. Example DoD for Data-Permission Changes

**Illustrative reference needing organizational confirmation**, not a universal DoD:

- Code integrated into a usable build state.
- Acceptance criteria—including unauthorized and failure cases—verified.
- Required unit/component/contract/integration checks **pass within scope**.
- Critical security alerts resolved or concluded under proper authority.
- Zero sensitive data leaked in logs or test artifacts per policy.
- Relevant controls linked to evidence on the exact build.
- API contracts and decision logs updated when behavior shifts.
- Needed operational checks and risk-matched recovery plans reviewed.

Avoid stuffing item-specific rules into DoD if it forces every trivial edit through identical paperwork. Combine a **shared quality baseline** with **change-tier policies and clear release gates**.

### 8.4. "Approved" Never Equals "Verified"

Approvers sign off on releases using **evidence supplied by systems and specialists**; approval is an authority decision, never a substitute for unrun tests.

Conversely, green tests do not satisfy an **independent review** when obligations demand separation. Scrum leaves such governance unprescribed; separate **Scrum accountabilities** from **organizational authority**.

### 8.5. When a Change Is Too Large to Hit DoD in One Sprint

Teams can:

- Slice PBIs into **small usable vertical Slices** that integrate and verify cleanly.
- Keep unfinished parts **not Done**, excluded from completed Increments.
- Budget capacity for tests, docs, and required reviews from Sprint Planning onward.
- Use feature flags / controlled rollouts safely while testing both states and data effects.
- Renegotiate scope with the Product Owner as learning happens—never drop mandatory controls.

Never push "compliance debt to next Sprint" while presenting risky features as finished.

## 9. Binding Evidence to Release Decisions

### 9.1. Releasing Is Not Just Clicking Deploy

Every release needs answers to:

- Which artifact ships, and does it match the verified build?
- Which changes sit inside scope?
- Are mandatory controls for those changes verified?
- Are any checks/approvals pending, and how are they recorded?
- Were residual risks, dependencies, migrations, and rollbacks assessed?
- Who holds decision authority under policy?
- If post-rollout issues occur, who gets alerted and how do they act?

Low-risk edits need no heavy approval board. **Control depth scales with risk, obligations, and reversibility**, not line counts.

### 9.2. Release Manifest and Linked Evidence

~~~json
{
  "releaseId": "learn-progress-release-example",
  "artifactVersion": "<actual-version>",
  "commitSha": "<actual-commit>",
  "buildId": "<actual-build>",
  "controlScope": [
    "REQ-ACCESS-01",
    "REQ-STATE-02"
  ],
  "evidenceLinks": [
    "<actual-integration-result>",
    "<valid-review-conclusion>"
  ],
  "verificationStatus": "PENDING_UNTIL_EVIDENCE_IS_CHECKED",
  "residualRisks": [],
  "releaseDecision": "NOT_YET_APPROVED"
}
~~~

This is an **illustrative data schema**, intentionally marked pending verification. **Never flip to APPROVED without real evidence and real authority.**

### 9.3. Verify the Build–Test–Release Link

A common failure:

1. Tests run on commit **A**.
2. A Developer tweaks authorization in commit **B**.
3. Pipeline packages commit **B**, while release paperwork attaches **A**'s green test image.
4. Release sign-off cites stale tests as proof.

The issue isn't whether tests failed—it's that **evidence does not match the shipped artifact**. Bind commit, build ID, and config metadata, verifying alignment before release.

Pipelines should automate **this linkage**. Where tooling lags, manual reviews must check version parity while working to remove error-prone copying.

### 9.4. Controlled Rollouts and Operational Duties

Matched to risk, teams can:

- Release small slices.
- Use feature flags with controlled permissions and verified states.
- Stage rollouts while watching error guardrails.
- Prepare blast-radius caps and recovery plans.
- Name who holds authority to halt rollouts.

**Code rollback never restores lost data or reverses every migration.** Assess reversibility, backups, and data repair constraints upfront.

### 9.5. Verification Duties Continue Post-Release

Controls can decay due to:

- Production role/permission edits.
- Cloud config or IAM drift.
- Expired or mishandled secrets/keys.
- Dependency behavior changes.
- New services reading data under altered contracts.
- Policy or obligation updates.

Define **re-verification triggers** and ongoing monitoring. "Passed once" never guarantees "compliant forever."

## 10. Managing Compliance Scope in the Product Backlog

### 10.1. Do Not Force Every Control Item into One Ticket Mold

Product Backlogs can include:

| Work Type | Example | How to Express Value or Risk |
| --- | --- | --- |
| **Behavioral feature / PBI** | Learner saves progress | Creates user capability with acceptance criteria |
| **Access-protection slice** | Block cross-account progress reads | Cuts data-exposure risk, supports Product Goal |
| **Technical enabler** | Standardize server-side auth checks | Makes future edits safer and easier to verify |
| **Verification / research** | Confirm data retention under obligation source | Cuts uncertainty before committing build |
| **Defect remediation** | Strip sensitive fields from logs | Resolves verified risk |
| **Evidence automation** | Bind CI test runs to release builds | Cuts record drift and inspection wait |
| **Workflow improvement** | Alert on PBIs missing evidence | Catches blockers before release day |

Not every item needs "As a user..." framing. Express enablers and controls via **goal, impact, and verification criteria** rather than inventing fake UI stories.

### 10.2. Prioritization Dimensions

The Product Owner, Scrum Team, and specialists weigh:

1. **Mandatory vs. optional?** Obligation source and authority?
2. **Impact if undone:** Users, data, operations, contracts?
3. **Hard timing:** Real deadlines, release gates, dependencies?
4. **Requirement clarity:** Confirmed interpretation or needs research?
5. **Small-slice risk reduction:** Can we retire risk early?
6. **Capacity and dependencies:** Tests, environments, specialists, vendors?
7. **Opportunity cost:** What gets delayed if this goes first?
8. **Verification signal:** How do we know the control works?

Never let a **generic priority score** bury mandatory obligations or severe risks. Authorized rules act as **constraints on choices**, not optional items competing with cosmetic polish.

### 10.3. Never Fabricate Hard Engineering Dates

Compliance items with real statutory/contractual deadlines must be tracked cleanly; technical completion dates **remain forecasts carrying uncertainty**.

Maintain transparency on:

- Confirmed **effective dates and obligations**.
- Exact scope needed to satisfy them.
- Capacity, dependencies, and required tests/approvals.
- Current forecast and confidence.
- Safe phased or scoped options preserving compliance.
- Decisions needing authority and by when.

Never treat a casual chat date as law; never treat a verified statutory deadline as deferrable by reordering the backlog.

### 10.4. Slice Compliance Work Instead of Creating Endless Epics

Illustrative huge epic: "Protect all learner data and meet all compliance rules."

Better vertical slices:

1. **Read-access enforcement on core progress API**, with allowed/denied cases.
2. **Write-access enforcement and expired-session handling**, bound to build proof.
3. **Sensitive-field log reduction**, with verification and log access rules.
4. **Export-flow protections**, if confirmed in scope.
5. **Live permission monitoring**, triggering re-checks on config shifts.

Each slice yields **verifiable proof** and integrates cleanly—without pretending completing slice one satisfies all compliance.

### 10.5. Discovery with Obligation Experts

An early discovery sync may involve:

- Product Owner: value, Product Goal, scope, priority.
- Developers: architecture, data, dependencies, control design.
- Tester / quality specialist: test examples, failure cases, evidence.
- Security/privacy/legal/audit specialist: obligation meaning, controls, approvals within mandate.

This is an **optional collaboration pattern**, not a new official Scrum event. When obligations stay unclear, log questions for authorized decision—**never guess and hardcode assumptions as policy**.

## 11. Integrating Governance into Scrum Without Breaking Empiricism

### 11.1. Scrum Does Not "Exempt" Teams from Obligations

Scrum defines accountabilities, events, artifacts, and commitments for complex product delivery. It **prescribes no legal regime, paperwork templates, or compliance frameworks**, nor permits dropping confirmed duties.

Within a constrained organization:

- **Product Owner** owns value maximization and Product Backlog management, including ordering.
- **Developers** own creating usable Increments, managing Sprint Backlog, upholding DoD, and professional accountability for plans.
- **Scrum Master** owns Scrum Team effectiveness, supporting Scrum, and clearing systemic impediments.
- **Control specialists/units** may hold authority to confirm duties, run independent assessments, or approve releases per policy. They do not become a new Scrum accountability.

**Organizational authority and Scrum accountabilities must align explicitly**, preventing anyone from misusing either Scrum or compliance to overstep mandates.

### 11.2. Product Backlog Refinement: Catch Obligations Early

When refining a learner-data PBI:

1. Product Owner clarifies **users, Product Goal, and value**.
2. Developers map **data, services, interfaces, and change boundaries**.
3. Invite needed specialists to confirm **constraint sources and scope**.
4. Draft **acceptance examples** covering happy paths, denied access, errors, and edges.
5. Specify **required evidence** and DoD/release criteria.
6. Slice PBIs small enough for early verification.

Refinement is an **ongoing activity**, not a formal Scrum event. Never wait until Sprint Planning to discover high-risk access/data duties.

### 11.3. Sprint Planning: Budget Time for Verification

For a realistic Sprint Goal, Developers account for:

- Implementation and integration work.
- Writing and running risk-based tests.
- Required control reviews or specialist checks.
- Environment, access, and approval dependencies.
- Remediation buffer and open unknowns.

Estimating coding alone and treating verification as "QA's job after the Sprint" causes missed plans and end-of-Sprint bottlenecks.

### 11.4. Daily Scrum: Surface Goal-Threatening Blockers

Daily Scrum is a **15-minute Developers event** to inspect Sprint Goal progress and adapt the Sprint Backlog.

Example blockers:

- Progress API contract tests lack a test environment.
- Access-policy confirmer is unavailable.
- A new cross-account leak was spotted.
- Evidence bound to wrong build needs re-running.

Developers **adapt plans**, swarm to help, and escalate impediments—never turning Daily Scrum into compliance sign-off or management status reporting.

### 11.5. Sprint Review: Inspect the Increment and Product Risk

Sprint Review aligns the Scrum Team and stakeholders on Sprint results, shifting context, and next steps:

- Present **Increments truly meeting DoD**.
- Share transparently what access/data rules were verified.
- Note evidence limits and remaining risks.
- Gather UX feedback on error messages or resume flows.
- Adapt the Product Backlog from fresh insights.

**Sprint Review is never a single late gate** to start verifying controls; checks run throughout the Sprint. Never showcase non-DoD PBIs as Done Increments.

### 11.6. Sprint Retrospective: Improve the Verification System

Retrospectives ask:

- Which controls were discovered too late?
- Which evidence lacked version or owner tags?
- Which approvals stalled waiting on mismatched timezones?
- Which flaky tests eroded CI trust?
- Which manual copy-paste steps can be automated safely?
- Did quality get squeezed into Sprint-end overtime?

Leave with **one or two concrete improvement experiments with owners and signals**, not slogans like "do compliance sooner."

### 11.7. Sprint Goal, Scope, and Cancellation Authority

During the Sprint, the Sprint Goal anchors focus. When a new constraint appears:

- Developers adapt the Sprint Backlog and negotiate scope with the Product Owner.
- **Quality never drops** because an unexpected control surfaced.
- Only if the Sprint Goal genuinely **becomes obsolete** may the Product Owner cancel the Sprint per the Scrum Guide.
- Severe production incidents demand immediate policy response—**not automatically canceling Sprints**.

Surface new obligations, capacity impacts, and options transparently; never silently skip controls to hit a deadline.

## 12. Kanban: Visualizing Verification and Wait Queues

### 12.1. Controls Can Create Queues Too

If a team codes six PBIs and dumps all six into "Awaiting Security Review" simultaneously, everything stalls until Sprint end. The culprit isn't necessarily "slow security"; often it's:

- Large PBIs hitting verification in batches.
- Identical manual reviews forced on low- and high-risk items alike.
- Vague review-entry criteria causing ping-pong questions.
- Engaging specialists only after code locks.
- Evidence unlinked to builds, forcing rework.
- Workflows hiding wait start times and helpers.

Kanban visualizes **the entire real workflow**, not coding alone.

### 12.2. Definition of Workflow Can Reflect Controls

Illustrative workflow:

~~~mermaid
flowchart LR
    A["Ready: reqs / risks clear"] --> B["Implement + verify"]
    B --> C["Risk-tiered review"]
    C --> D["Integrate + required checks"]
    D --> E["Done per DoD"]
    B -. "Blocked" .-> F["Awaiting obligation / env / authority"]
    C -. "Blocked" .-> F
    D -. "Blocked" .-> F
    F -. "Resolved" .-> B
~~~

Not every PBI needs the **same manual review column**. Embed matching checks into build flow while upholding **Definition of Done and mandatory rules**.

### 12.3. Flow Metrics

| Metric | Basic Definition | Compliance Signal Visible |
| --- | --- | --- |
| **WIP** | Started items not yet finished | Are PBIs piling up waiting on evidence/review? |
| **Work item age** | Elapsed time since an open item started | Which PBIs sit longest waiting on controls? |
| **Cycle time** | Elapsed time from start to Done | Does early verification shorten time to Done? |
| **Throughput** | Items hitting Done per period | Is completion steady and sustainable? |

Use consistent **start/Done definitions**. Never use throughput or cycle time to rank individuals, and never move non-DoD PBIs to Done to flatter charts.

### 12.4. Example Control Work Item Age

| PBI | Status | Illustrative Age | Risk to Watch |
| --- | --- | ---: | --- |
| PBI-42 | Awaiting API integration test | 6 days | Access control lacks boundary proof |
| PBI-43 | Awaiting retention definition | 4 days | Source rule unconfirmed by authority |
| PBI-44 | Fixing log leak | 2 days | Sensitive data exposure found; remediating |
| PBI-45 | Meets DoD | Not open | Inspect via cycle time for finished items |

Numbers are **purely illustrative**. Separate normal work, unreasonable dependency waits, and urgent incident handling per policy.

### 12.5. WIP Limits and Exception Rules

When verification queues back up:

- Pause pulling new work to finish open items.
- Slice PBIs smaller for earlier reviews and evidence.
- Strengthen **self-checks** via reliable checklists and automated tests.
- Standardize review packets to cut clarification loops.
- Define clear policies for **urgent/incident work** so "compliance" isn't abused to bypass queues randomly.

No single WIP limit fits every team. Aim for **predictable completion flow** without weakening controls.

## 13. XP and Lean: Building Quality in at the Source

### 13.1. Engineering Practices Preventing "Compliance Bolted On Later"

| Practice | Helpful Effect |
| --- | --- |
| **TDD** | Writes access/state checks before code for instant feedback |
| **BDD / ATDD** | Aligns roles on business obligations as examples before coding |
| **Pair programming** | Surfaces assumptions early, spreads knowledge during tricky control edits |
| **Refactoring** | Keeps architecture easy to adapt when policies or interpretations shift |
| **Continuous Integration** | Verifies continuously and binds evidence to changes |
| **Small releases** | Isolates changes, clarifies risk blast radius, speeds feedback |
| **Collective code ownership** | Reduces single-person bottlenecks on critical control fixes |
| **Sustainable pace** | Prevents cutting tests/reviews under delivery stress |

Teams need not adopt all of XP wholesale, yet these practices drive **early checks, adaptable code, and traceable outputs**.

### 13.2. TDD Differs from Merely "Having Unit Tests"

TDD runs **Red → Green → Refactor**:

1. Write a failing test for one small clarified behavior.
2. Write minimal code to pass.
3. Clean design while keeping tests green.

For access rules, a unit test checks "unauthorized subject denied." Yet **unit tests with fake repositories never prove the real API doesn't leak data**; pair them with risk-based integration/security tests.

### 13.3. BDD / ATDD Explores Constraints Collaboratively

A cross-perspective conversation across product, dev, and QA asks:

- "What defines authorized progress access?"
- "What access does support hold during emergencies?"
- "What does the API return when a session expires?"
- "How does a learner see an **unconfirmed** save state?"
- "Which examples prove the control meets acceptance?"

BDD emphasizes **discovery and shared domain language**; ATDD emphasizes **agreed acceptance examples before coding**. They overlap and rarely require two separate test suites.

### 13.4. Lean: Cut Waste Without Cutting Controls

Common wastes to eliminate:

- Screenshotting the same green test run three times for different reports.
- Emailing bare PBI approval requests missing context, triggering repeated questions.
- Testing access only at Sprint end, forcing UI+API rework.
- Saving unlinked evidence manually, requiring pre-release reconciliation.
- Forcing tiny low-risk edits through heavy authorization-tier reviews.

**A mandatory control is not "waste" just because it takes effort.** Lean cuts non-value steps while building quality in and preventing defects—never casually deleting safeguards.

### 13.5. Combining Technical and Product Feedback Loops

~~~mermaid
flowchart TD
    P["Product Goal + confirmed obligations"] --> D["BDD/ATDD: examples and risks"]
    D --> T["TDD + engineering practices"]
    T --> C["CI: verify and generate evidence"]
    C --> I["Increment meeting DoD"]
    I --> R["Risk- and authority-based release"]
    R --> F["Product feedback + control monitoring"]
    F --> P
~~~

A green CI build is **technical feedback**; a valid release call is **governance feedback**; user outcomes are **value feedback**. Products with serious control obligations need all three.

## 14. Exceptions, Unpassed Checks, and Residual Risk

### 14.1. Missing Evidence Never Means Passing

Keep statuses distinct:

| Status | Meaning |
| --- | --- |
| **PASS** | Executed/assessed against criteria in scope and succeeded |
| **FAIL** | Verified condition failed |
| **NOT RUN** | Check never ran; no result exists |
| **BLOCKED** | Cannot run due to dependency, env, or pending decision |
| **NOT APPLICABLE** | Confirmed out of applicable scope by qualified role |
| **EXCEPTION REQUESTED** | Exception proposed; no valid decision yet |
| **EXCEPTION APPROVED** | Exception granted **within scope and expiry** by proper authority |
| **EXPIRED / REVOKED** | Exception lapsed or canceled |

**NOT APPLICABLE requires justification**, never serving as a shortcut around tough tests. **APPROVED EXCEPTION never converts FAIL into PASS**; it is a bounded risk decision carrying its own conditions and accountability.

### 14.2. Remediation vs. Waiver vs. Risk Acceptance

- **Remediation:** Fix root cause so the control passes.
- **Compensating control:** An assessed alternative safeguard when the primary control cannot yet run, **if policy permits**.
- **Risk acceptance / waiver:** Authorized role accepts exposure within defined scope, conditions, and timebox; **often disallowed** for non-waivable statutory duties.
- **Temporary restriction:** Limit features or rollout to eliminate exposure pending fix.
- **Defer feature:** Hold back non-compliant capabilities while protecting active software.

Never treat "waiver" as a blank ticket to ignore laws or non-waivable mandates. Where exceptions are disallowed, **comply, narrow scope, or disable the affected feature under authority**.

### 14.3. Illustrative Exception Record

~~~yaml
# Exception governance template; NOT an approved exception.
exception_id: EXC-ACCESS-02
requirement_id: REQ-ACCESS-01
requested_state: "EXCEPTION_REQUESTED"
gap: "Required integration check did not execute"
reason: "Shared test environment unavailable"
affected_scope: "Progress feature remains disabled for users"
impact_assessment: "Awaiting authorized specialist verification"
proposed_mitigation:
  - "Keep feature disabled until check passes"
  - "Restore environment and execute required checks"
requested_by: "Named requester in system of record"
authorized_decision_maker: "Per confirmed policy"
valid_until: "Populate only if validly approved"
reassessment_trigger: "Environment restored or scope shifted"
decision: "PENDING"
evidence_links: []
~~~

Here, the request is **unapproved and untested**, so it cannot support declaring compliance.

### 14.4. Incident Response When a Breach Surfaces

If a live API exposes another learner's progress unlawfully:

1. **Protect users and contain impact** per incident process.
2. Confirm scope, version, and behavior without widening unauthorized access.
3. Gather forensic evidence safely, avoiding further PII spread.
4. Engage security, privacy, legal, and ops authorities per context.
5. Fix and re-verify rather than merely closing the ticket.
6. Assess notification/reporting duties under real obligations.
7. Run a postmortem on why the bug arose, spread, and escaped detection.

Never wait for Sprint Retrospective to act on an active severe incident. **Retrospectives** address systemic improvements afterward.

### 14.5. Ownership of Control Gaps

Gaps stem from many sources:

- Ambiguous obligation interpretations.
- Unready test environments or vendors.
- Legacy architecture lacking safeguards.
- Limited specialist review capacity.
- Newly enacted policies.

Assign **coordination and decision owners** instead of blaming the last Developer or Tester in line. At the same time, never use "systemic issue" to excuse deliberate control circumvention; address willful breaches via proper governance channels.

## 15. Collaborating with Control Functions and External Partners

### 15.1. Avoid "End-of-Phase Compliance Audits" Where Possible

Some independent assessments require specific timing and authority. Yet most control questions can be **clarified before coding** to cut rework:

- Which APIs handle sensitive data?
- Is the current role model approved?
- What evidence proves valid access enforcement?
- May test environments hold real data?
- Which release gates require specialist sign-off?

**Early collaboration preserves independence** as long as policy protects the assessor's independent judgment.

### 15.2. RACI / RAPID and Scrum Accountabilities: Clarify Without Rigidity

Responsibility matrices like RACI clarify who executes, consults, or stays informed. Avoid misusing them to:

- Blur Product Owner accountability for the Product Backlog.
- Treat the Scrum Master as signer for all compliance risks.
- Name a Developer "security owner" while bypassing policy approvals.
- Route every sign-off to a direct line manager when rules mandate independent assessment.

Illustrative mapping:

| Activity | Product Owner | Developers | Scrum Master | Control Specialist / Unit |
| --- | --- | --- | --- | --- |
| Order PBIs balancing value and constraints | Accountable for Product Backlog | Provide feasibility, risk, cost | Help clear impediments | Supply obligations and risk context |
| Design/implement controls in code | Clarify product behavior | Build and protect Increment quality | Support collaboration effectiveness | Consult/review per assigned mandate |
| Assess obligations / special approvals | Align within product scope | Supply evidence | Help unblock queues | Execute per organizational authority |
| Resolve verification blockers | Adjust scope/value if needed | Clarify status and options | Facilitate impediment removal | Support within delegated bounds |

This table **never overrides formal policy**; verify exact titles and authorities locally.

### 15.3. Structured Control Handoffs

Weak review ping:

> "@security check before release please, urgent."

Actionable handoff:

~~~text
PBI / RELEASE: LEARN-42 — Progress Save API
CONTROL OBJECTIVE: Prevent unauthorized reads/writes of progress data
OBLIGATION SOURCE: REQ-ACCESS-01, confirmed policy version
CHANGE SCOPE: Read/write endpoints, role mapping, related schema
VERIFIED: Unit, contract, integration tests with build link
UNVERIFIED: Support-role access cases (awaiting clarification)
RISK / DECISION NEEDED: Confirm support-role scope
TARGET RESPONSE TIME: Specific date/time with timezone and rationale
LINKS: PBI, PR, contract, test report, decision log
POINT OF CONTACT: Technical / PO lead as appropriate
~~~

Clear handoffs let specialists assess **the right questions**, cutting ping-pong loops and avoiding pressure to sign off on opaque scope.

### 15.4. Vendor Dependencies

When platforms rely on external identity, storage, or email services, distinguish:

- What the organization **controls directly**.
- What the vendor **commits contractually**.
- What must be **verified via evidence or assessments**.
- What staging verification **cannot delegate to a generic vendor certificate**.
- How vendor contract, scope, or service changes get handled.

Never assume a vendor's certification makes your product **automatically compliant**. Define **shared responsibility**, evidence sources, and re-assessment triggers.

### 15.5. Unfindable Documentation Is Also an Impediment

Hundreds of PDFs and screenshots unlinked to builds or requirements slow every review. Improve via:

- Consistent control/requirement IDs.
- Direct links to CI runs and builds.
- Clear naming, access controls, and versioning.
- Scoped/versioned evidence manifests.
- Content owners and change-based review triggers.
- Linking to canonical sources instead of scattered copies.

**Retrievable, accurate evidence** beats "saving as many files as possible."

## 16. End-to-End Case Study: Shipping Verifiable Progress Persistence

### 16.1. Context and Assumptions

A Scrum Team building an online learning service holds the **Product Goal**:

> "Learners can start, save, and resume lessons reliably, steadily increasing first-lesson completion."

The team prepares an Increment for **saving progress and resuming study position**. Components span:

- Web/mobile frontend.
- Progress read/write APIs.
- State persistence database.
- Identity service.
- Logging, metrics, and CI/CD.

To illustrate the flow, assume the organization confirmed **three internal requirements**:

1. **REQ-ACCESS-01:** Only authorized subjects may read/write progress data.
2. **REQ-STATE-02:** The app must never show "Saved" without trusted persistence confirmation per contract.
3. **REQ-LOG-03:** Operational logs must avoid unnecessary sensitive fields and restrict access to authorized roles.

These are **educational requirements**. Real statutory rules or retention periods cannot be inferred from these three IDs.

### 16.2. Joint Risk Analysis

| Constraint | What Could Go Wrong | Who Clarifies | Planned Verification |
| --- | --- | --- | --- |
| REQ-ACCESS-01 | Learner A reads/edits B's progress | PO, Developers, data-access specialist | Permission rules, API/integration, review |
| REQ-STATE-02 | UI fakes save success on timeout | PO, UI/API Developers, Tester | BDD/ATDD, TDD, contract, targeted E2E |
| REQ-LOG-03 | Logs/CI artifacts leak learner PII | Developers, security/privacy, ops | Log schema review, sample check, access check |

Open questions—like **whether customer support can read progress**—feed authorized discovery instead of guessing broad admin roles to code faster.

### 16.3. Selecting Sprint Goal and First Slice

**Illustrative Sprint Goal:**

> "Authorized learners can save and resume valid lessons with accurate save status; data operations enforce authorization at the API boundary."

Product Owner orders the backlog by value and risk; Developers budget integration, tests, and required reviews. Slices:

| PBI | Deliverable Behavior | Related Controls |
| --- | --- | --- |
| **LEARN-201** | Account owner saves and retrieves progress while connected | REQ-ACCESS-01, REQ-STATE-02 |
| **LEARN-202** | Reject unauthorized reads/writes on progress API | REQ-ACCESS-01 |
| **LEARN-203** | UI distinguishes CONFIRMED / FAILED / UNKNOWN | REQ-STATE-02 |
| **LEARN-204** | Safe logging and traceable verification evidence | REQ-LOG-03 |
| **LEARN-205** | Operational checks and controlled rollout | Applicable confirmed duties |

Slices can combine differently per architecture, yet **never ship data-leaking features before mandatory access controls hold**.

### 16.4. Acceptance Examples and Testing

Clarified behaviors:

~~~gherkin
Feature: Progress data protection and accurate save state

  Scenario: Account owner reads back confirmed saved progress
    Given learner A is validly authenticated
    And lesson progress belongs to A
    When A requests to save progress
    And persistence confirms save success
    Then A can read back permitted progress
    And the UI shows status "Saved"

  Scenario: Deny another account reading progress
    Given learners A and B are distinct accounts
    And A has no permission to read B's data
    When A requests to read B's progress
    Then the API rejects the request per policy
    And returns zero data from B's progress

  Scenario: Do not confirm success when outcome is unknown
    Given learner A sent a valid save request
    When connection drops before trusted confirmation arrives
    Then the UI does not display "Saved"
    And displays an indeterminate status per product rules
~~~

**Never automatically assume** a timeout means either failure or success. If retry or reconciliation rules remain unclear, clarify before encoding arbitrary assertions.

### 16.5. Tracing Requirements to Evidence

| Control | Evidence Needed | Verification Layer | Where Linked? |
| --- | --- | --- | --- |
| Only owner reads progress | Positive test for A; negative test A reading B | Unit + API/integration | PBI-201/202, CI build, control record |
| Zero fake save confirmations | Tests for CONFIRMED/FAILED/UNKNOWN; UI flows | Component/contract + targeted E2E | PBI-203, API contract, CI |
| No excess sensitive fields logged | Logged-field review; sample log inspection | Review + integration/ops check | PBI-204, policy review record |
| Release readiness confirmed | Artifact verification, gates, rollout call | Pipeline + required assessment | Release manifest |

Never claim "100% compliant" simply because four rows exist. **Assess coverage against obligation sources, risk cases, and real scope.**

### 16.6. CI Catches Unmet Control Before Merge

Sample output:

~~~text
Build: learn-progress-ci-0042
Commit: <actual-CI-recorded-sha>

unit/save-status-mapper ........ PASS
contract/progress-api-v2 ....... PASS
integration/owner-can-read ..... PASS
integration/other-cannot-read .. FAIL
log-sensitive-field-check ..... NOT RUN (env missing)

Conclusion:
  NOT eligible to claim mandatory controls met.
  Do not cite this report as RELEASE APPROVED evidence.
~~~

This **illustrative run** distinguishes real states. A critical access failure requires **fixing, re-testing, and risk review**. NOT RUN cannot become PASS; if mandatory for the Increment/release, it stays an open gap.

### 16.7. Empirical Remediation

The team investigates:

1. **Defect description:** A received B's data via a secondary query route.
2. **Scope:** Affected endpoints, role models, data classes, and environments.
3. **Likely cause:** Server trusted a client-supplied ID instead of verifying resource ownership.
4. **Fix:** Enforce server-side resource authorization and add tests for that route.
5. **Verify:** Re-run unit/integration suites; audit sibling endpoints sharing the pattern.
6. **Evidence:** Bind post-fix test runs to the exact release commit/build.
7. **Operational risk:** If potentially live in production, trigger incident assessment per policy.

Never stop at "changed response code to 403"; verify **zero data leakage** across all risky access paths.

### 16.8. Evaluating Post-Fix Evidence

New build output:

| Condition | Build 0042 | Build 0043 |
| --- | --- | --- |
| Status-mapping unit tests | PASS | PASS |
| API contract | PASS | PASS |
| Owner read access | PASS | PASS |
| Reject unauthorized access | **FAIL** | PASS post-fix |
| Log schema check | **NOT RUN** | PASS post-env recovery |
| Access risk review | Insufficient | Concluded per lesson premise |
| Evidence tied to commit/artifact | Missing criteria | Properly linked |

All values are **fictionalized examples**, not real evidence. Real products verify actual logs, test outputs, and authorized signers; self-typed PASS tables never replace verification.

### 16.9. Done Criteria and Release Decision

Assuming mandatory checks validly pass on build 0043:

- PBIs meet acceptance criteria, integrate cleanly, and satisfy DoD.
- Evidence links remain retrievable under access rules for the exact version.
- Open findings are dispositioned under proper authority.
- Rollout scope, blast-radius caps, and monitoring are reviewed.
- Release decision is recorded **where policy mandates**, never mistaking a green CI badge for formal approval.

If a mandatory review remains pending, **keep status honest and follow policy**. "Almost done" is not compliant.

### 16.10. Post-Release Monitoring

Illustrative signals:

- API denied-access rate cleanly sampled without logging sensitive payloads.
- Progress read/write errors and timeouts.
- Verified unauthorized-access incidents.
- Regressions tied to role/permission edits.
- Progress-loss rates and lesson-resumption rates.
- Evidence validity when dependencies or production configs change.

**Never treat high denied-access rates as automatic proof of attack**; distinguish benign bad requests, misconfigurations, user behavior, and malicious activity safely.

### 16.11. Feedback Contradicting Initial Assumptions

Suppose unit and integration tests pass, yet learners report seeing **"Saved" and later losing progress** on a specific device.

Never reply "we're compliant so the user is wrong." Instead:

1. Gather safe reproduction context and device facts.
2. Check past evidence boundaries: did tests cover that device/network condition?
3. Identify impacted obligations and acceptance criteria.
4. Add tests at the right layer (component, integration, E2E, or environment checks).
5. Adjust the Product Backlog and plan while upholding DoD.
6. Monitor post-fix and update traceability.

**Evidence always has limits** and must adapt alongside continuous improvement.

### 16.12. Lessons from the Case Study

1. Clarify obligations and criteria **before coding**, not on release day.
2. Verify access on **both allowed and denied paths**.
3. Test at multiple layers matching risk instead of dumping everything into E2E.
4. **NOT RUN and FAIL never equal PASS**, regardless of schedule stress.
5. Bind evidence to exact **build, environment, and scope**.
6. DoD guards Increments; release/approval conditions follow real policy.
7. Post-release findings feed **re-verification and the Product Backlog**, never personal blame.

## 17. Measuring Governance and Verification Effectiveness Without Gaming

### 17.1. Signals to Inspect Together

| Category | Signal | Question | KPI Gaming Trap |
| --- | --- | --- | --- |
| **Early detection** | Share of control bugs caught pre-merge/pre-release by risk | Are late escapes dropping? | Labeling high test FAILs "bad team" despite early catch |
| **Flow** | Work item age in review, WIP, cycle time, throughput | Where do evidence/approvals stall? | Splitting tickets artificially to boost throughput |
| **Evidence quality** | Results missing build ID, wrong version, untraceable files | Can evidence actually be used? | Generating more files without improving proof |
| **Test health** | Flaky tests, skipped tests, CI turnaround | Is technical feedback trustworthy? | Deleting tests to keep pipelines green |
| **Residual risk** | Unresolved findings, expired exceptions, unassessed scope | Are hazards being hidden? | Aiming for zero exceptions by hiding them |
| **Operations** | Verified access/data incidents, time to detect/recover | Do controls hold post-release? | Inferring legal compliance from raw logs |
| **Product outcome** | Progress-loss defects, study continuation, completion | Does the team still deliver learner value? | Treating compliance checks as the sole metric |
| **Sustainability** | Specialist wait time, review overload, overtime | Is control integration sustainable? | Forcing reviewers into overtime |

Systems can **produce more evidence at lower quality**. Watch **fitness and reconcilability**, not sheer volume.

### 17.2. Illustrative Before–After Metrics

All figures below are **fictionalized**, assuming consistent work types and denominators:

| Indicator | Phase A | Phase B | Cautious Interpretation |
| --- | ---: | ---: | --- |
| PBIs with controls clarified pre-coding | 8/20 | 16/20 | Signs of earlier discovery |
| Control findings spotted only late in phase | 6 | 2 | Check severity and logging consistency |
| Test runs missing build ID | 12 | 1 | Traceability likely improved |
| Median wait for control review | 4 days | 2 days | Confirm not achieved by skipping mandatory checks |
| PBIs meeting DoD | 13 | 15 | Account for PBI type, complexity, and total load |
| Verified learner data incidents | Insufficient data | Insufficient data | Cannot conclude production impact yet |

Two periods alone cannot prove a pipeline tweak **caused** every shift. Inspect sample size, scope, seasonality, policies, and concurrent changes.

### 17.3. From Observation to Improvement Experiment

~~~yaml
# Retrospective improvement experiment example.
experiment_id: IMPROVE-EVIDENCE-01
problem: "Missing build-linked evidence discovered only at Sprint end"
observations:
  - "Multiple test screenshots lacked build IDs"
  - "Security reviewers repeatedly asked for version/scope"
hypothesis: >
  If CI attaches commit/build metadata automatically to test reports and
  PBIs link control IDs, reconciliation wait and unusable evidence drop.
scope: "PBIs touching the progress API over two Sprints"
actions:
  - "Include requirement/control IDs in PBIs"
  - "Have CI embed build metadata in relevant test reports"
  - "Use review handoff template listing scope and open gaps"
signals:
  - "Count of reports missing required metadata"
  - "Work item age while awaiting review"
  - "Rework cycles caused by version mismatches"
guardrails:
  - "Never drop mandatory quality checks"
  - "Never put sensitive data inside reports"
  - "Never create unreasonable out-of-hours review load"
review_point: "Retrospective after two trial Sprints"
decision_options: ["Keep", "Adjust", "Stop"]
~~~

### 17.4. Targets Never to Treat as Goals in Themselves

Avoid targets such as:

- "Every Developer must produce 20 evidence items/day."
- "Every PBI needs at least five test screenshots."
- "Zero compliance findings ever—even during early checks."
- "Never log exceptions so dashboards stay green."
- "Zero approval time, even without qualified reviewers."

Such targets drive **paperwork cosmetics** that destroy transparency. Real goals are **effective controls, credible evidence, healthy flow, and user value**.

## 18. Common Misconceptions and Anti-Patterns to Avoid

| Misconception / Anti-Pattern | Why Dangerous? | Better Practice |
| --- | --- | --- |
| "Agile needs no compliance." | Confuses adaptability with obligation immunity | Clarify constraints and embed into Increment delivery |
| "Check compliance only before release." | Late surprises, review queues, heavy rework | Discover and verify early based on risk |
| "Someone typed 'approved' in chat, good enough." | Unclear authority, scope, and evidence | Decide per policy with source and audit trail |
| "Developer guesses vague rules to code fast." | Wrong scope or bogus policies baked into code | Ask qualified owners when rules are unclear |
| "Every control applies to every PBI." | Overload; treats tiny edits like high-risk shifts | Verify applicability by change class and policy |
| "Unit tests passed, so access controls work." | Mocks don't prove real API/DB boundaries | Test at right assurance tier with integration/security |
| "Green CI equals full compliance." | May omit required checks or miss scope | Verify evidence, DoD, and release criteria |
| "Green screenshot proves everything." | Lacks build/version, scope, provenance | Bind artifact, commit, criteria, env, result |
| "Reuse old build PASS for new release." | Evidence mismatches shipped binary | Reconcile evidence against released artifact |
| "NOT RUN means zero bugs." | Missing execution proves nothing | Keep NOT RUN / BLOCKED / FAIL / PASS distinct |
| "Zero reported bugs means secure." | Absence of reports isn't absence of flaws | Run threat/risk tests, monitoring, reviews |
| "Scanners replace human specialists." | Tools carry blind spots and false positives | Pair automation with context and expert review |
| "Expert review eliminates testing." | Reviews cannot verify runtime code behavior | Back reviews with risk-matched technical tests |
| "More evidence files mean higher trust." | Duplicate copies, version drift, hard lookup | Curate relevant, authoritative, lifecycle-managed proof |
| "Put real user data in evidence for fidelity." | Leaks PII, secrets, credentials | Use synthetic data and data minimization |
| "An approved exception counts as PASS." | Masks active residual risk | Log risk/conditions/expiry; preserve real check status |
| "Every duty can be waived." | Some statutory rules forbid waivers | Check waiver authority; else comply or cut scope |
| "Product Owner can sign off skipping security." | Confuses PO mandate with org authority | Respect real authority alongside Scrum accountabilities |
| "Scrum Master is the compliance signer." | Misreads Scrum accountability | Scrum Master removes impediments and boosts effectiveness |
| "Emergency hotfix skips DoD." | Ships new hazards to users | Follow authorized emergency flow protecting core quality |
| "Review is slow because reviewers are lazy." | Ignores missing inputs, high WIP, timezones | Inspect flow and systemic bottlenecks |
| "More approvals equal more safety." | Breeds rubber-stamp approvals lacking evidence | Review by risk and necessary authority |
| "Highest risk score always goes first blindly." | May starve mandatory obligations | Combine value priority with non-negotiable duties |
| "Vendor has certification, so we're compliant." | Certs cover bounded scope and shared duties | Verify own services, configs, and obligations |
| "Approved release stays compliant forever." | Configs, dependencies, laws, policies shift | Define re-check triggers and evidence expiry |
| "Compliance met means Product Goal met." | Controls don't prove users gain value | Track outcomes and feedback post-release |
| "Increase tests and screenshots every Sprint." | Metric gaming and maintenance bloat | Measure risk coverage and evidence reliability |
| "Compliance belongs to another department." | Controls arrive post-implementation; costly rework | Collaborate early while keeping independent oversight |
| "Log everything in max detail for errors." | Leaks PII/secrets into CI or logs | Design logs by purpose, access, and minimization |
| "Saving evidence on my laptop suffices." | Unretrievable, unbacked, unprotected | Store in controlled, linked, lifecycle-managed systems |

## 19. Checklist for Integrating Compliance into the Workflow

### 19.1. Before Selecting a PBI

1. **Source:** Does this stem from law, contract, policy, or technical choice?
2. **Validity:** Is the source at the active version and effective date?
3. **Scope:** Which data, features, roles, and environments apply?
4. **Authority:** Who holds power to interpret and confirm unknowns?
5. **Risk:** What harm occurs if the control fails or stays absent?
6. **Goal:** How does this tie to the Product Goal and user value?
7. **Traceability:** Are requirement/control IDs and source links clear?
8. **Urgency:** Are hard deadlines or non-deferrable duties confirmed?

### 19.2. During Refinement and Design

9. **Examples:** Are permitted, denied, and key failure cases clear?
10. **Edge cases:** Are special roles, timeouts, and unknown states decided?
11. **Control design:** Do preventive/detective/corrective safeguards fit risk?
12. **Data:** Are usage, test data, and logs minimized?
13. **Verification outputs:** Which evidence is needed, at which test layer?
14. **Reviews:** Which specialist/independent reviews or gates apply per policy?
15. **DoD:** Does shared quality include relevant constraints?
16. **Slicing:** Can we ship a small verifiable Increment instead of a vague epic?

### 19.3. During Implementation and Integration

17. **Code / review:** Do sensitive edits get contextual, authorized review?
18. **Tests:** Do unit/component/contract/integration/E2E suites guard real risks?
19. **CI:** Do required checks run early, stay reliable, and bind to commits?
20. **Evidence:** Captures build, version, env, scope, timestamp, provenance?
21. **Failures:** Are PASS / FAIL / NOT RUN / BLOCKED kept strictly separate?
22. **Test data:** Are staging envs, test accounts, and logs access-controlled?
23. **Blockers:** Do decision/review waits show work item age and helpers?
24. **Reverse trace:** Do code edits assess impact on linked controls?

### 19.4. Pre- and Post-Release

25. **Increment:** Does the PBI meet Definition of Done rather than merely "coded"?
26. **Artifact:** Does evidence match the exact build/config being shipped?
27. **Approvals:** Where policy requires gates, did authorities assess clear scope?
28. **Exceptions:** Handled within authority, expiry, and scope? Non-waivable duties respected?
29. **Rollback / recovery:** Do data and deployment carry fitting mitigation plans?
30. **Monitoring:** How are key controls and errors tracked post-release?
31. **Drift:** Do policy, role, API, or vendor shifts trigger re-verification?
32. **Retention:** Is evidence stored, accessed, and purged per real policy?
33. **Outcomes:** Do users get intended value while avoiding target harms?
34. **Improvement:** Do Retrospectives inspect waits, bad evidence, and late catches?

This checklist supports **risk-based assessment**, not turning every PBI into 34 sign-off forms. Confirm exact applicable criteria locally with authorities.

## 20. Applied Exercises

### Exercise 1 — Classify the Concepts

Classify each statement as **obligation, risk, control, acceptance criterion, evidence, DoD, or release decision**:

1. "Unauthorized users must not read another person's progress."
2. "API verifies identity and resource permission before returning data."
3. "Learner progress exposed via unauthorized access."
4. "Integration test on build 2043 proves request A reading B is denied."
5. "Increment is integrated and passes shared quality standards."
6. "Authorized role decides to enable feature after reviewing control record."

**Guidance:** (1) can be a requirement or criterion depending on framing/source; (2) control; (3) risk; (4) evidence description; (5) DoD standard when applied; (6) release decision. Identify **missing details** needed to make each tight.

### Exercise 2 — From Policy to Acceptance Examples

Illustrative policy: "Learners may update only their own account's progress, unless separate permissions are explicitly confirmed."

**Tasks:**

1. Assign a requirement ID and state the source to confirm.
2. State the primary risk and server-side control.
3. Write three acceptance examples: permitted, unauthorized, and invalid session.
4. Pick one unit test and one API integration test.
5. Describe evidence to retain for the released build.
6. Note a support-role question the team cannot resolve alone.

### Exercise 3 — Audit a Traceability Trail

A PBI shows:

~~~text
REQ-ACCESS-01 -> PBI-42 -> PR-42 -> unit test: PASS
API integration test: NOT RUN
Release build: B-005, different commit from PR-42
Security review: "looks good" in chat
~~~

**Tasks:**

1. Point out at least four gaps.
2. Explain why passing unit tests fails to prove the control.
3. Write an accurate status reflecting true evidence state.
4. Propose next verification steps and confirming authorities.
5. Explain why reusing an old screenshot to "fill the cell" is wrong.

### Exercise 4 — Check Evidence Attributes

The team has three artifacts:

- A: Green CI screenshot without commit or link.
- B: API test output bound to build/commit with env and negative cases, yet logs hold live tokens.
- C: Scoped access review with conclusion, yet the API updated role mappings afterward.

Evaluate against **relevance, provenance, version, integrity, security, and validity**, then propose fixes. Never call an artifact "sufficient" because it looks tidy.

### Exercise 5 — Design a Risk-Based Verification Pipeline

A team prepares three changes:

- Fix help copy on a page.
- Modify the progress-reading API.
- Edit service authorization config.

**Task:** Design checks at local, PR, mainline, pre-release, and post-release. Explain why all three do not need **identical check depth** while upholding DoD and mandatory duties. Identify checks no static analyzer can replace.

### Exercise 6 — Scrum When a Mandatory Obligation Appears Mid-Sprint

Sprint Goal is "Learners save and resume lessons reliably." Mid-Sprint, a control specialist confirms the API lacks a mandatory permission check.

**Tasks:**

1. How should Product Owner, Developers, and Scrum Master collaborate?
2. How should the team handle Sprint Backlog and scope?
3. Why cannot the PBI be marked Done while the mandatory control is missing?
4. When may the Product Owner alone cancel the Sprint?
5. Propose a way to slice work preserving value and quality.

### Exercise 7 — Govern Exceptions Under Proper Authority

A mandatory log test fails to run because staging is down. A project manager says "mark it PASS so we don't miss release."

**Tasks:**

- Record the test's true status.
- State the risk and unknowns.
- Distinguish remediation, compensating control, and waiver.
- Propose impact limits pending verification.
- Identify who confirms if exception workflows exist, and when exceptions are invalid.

**Hint:** Never flip **NOT RUN → PASS**. Even a valid exception never converts an unrun check into a passing one.

### Exercise 8 — Design a Definition of Workflow for Verification

A Kanban team sees PBIs queuing behind control reviews at Sprint end. Design the workflow:

~~~text
Primary states:
Pull criteria:
WIP counting boundary:
Cycle time boundary:
When to flag Blocked:
Required info sent to reviewers:
Risk-tiered review policy:
Urgent / exception path:
Done transition bar:
Work item age & throughput signals:
Retrospective improvement focus:
~~~

Propose a trial WIP limit while **explaining how to review it** rather than treating it as a universal constant.

### Exercise 9 — Certified Vendors

The learning platform uses an external identity vendor advertising a security certification. The team assumes their login flow automatically meets all obligations.

**Tasks:**

1. List at least four questions on **scope and shared responsibility**.
2. Identify controls the team still must own, like mapping access to progress.
3. Propose evidence for integration configuration.
4. List re-verification triggers when vendor or contracts change.
5. Explain why vendor certification never equals end-to-end compliance.

### Exercise 10 — Author an Honest Release Manifest

Build a release manifest covering:

~~~text
Release ID:
Artifact and commit:
Related PBIs / controls:
Acceptance tests and outcomes:
Integration / security reviews and outcomes:
Evidence links with source / version:
NOT RUN / FAIL checks:
Residual risks and exceptions (if valid):
Authorized decision role / scope:
Rollout / rollback conditions:
Post-release monitoring:
Current decision status:
~~~

**Critical rule:** While any mandatory check stays missing, preserve pending status and **never self-write APPROVED**.

### Exercise 11 — Analyze Metrics and Metric Gaming

Two Sprints show fictionalized data:

| Signal | Sprint A | Sprint B |
| --- | ---: | ---: |
| PBIs started | 20 | 20 |
| PBIs with controls clarified pre-code | 8 | 16 |
| Test runs missing build ID | 12 | 1 |
| Median security review wait | 4 days | 2 days |
| Post-release product bugs | Insufficient data | Insufficient data |

**Tasks:** Name two improvement signals, three confounders, one guardrail preventing rushing reviews, and why you cannot yet conclude the product is safer live.

### Exercise 12 — Design a Team Improvement Experiment

Pick a real or hypothetical workflow where compliance evidence gets reworked at Sprint end.

~~~text
Product Goal and control scope:
Confirmed requirement / obligation source:
Current state and evidence:
Risk of inaction:
Workflow bottleneck:
Cause hypothesis:
Small improvement experiment:
Implementers and consulted roles:
Backlog / DoD / CI updates:
Evidence metadata to automate:
Artifact security and access policy:
Flow and reliability signals:
Quality and outcome guardrails:
Review milestone:
Keep, adjust, or stop criteria:
~~~

**Self-check:** For one requirement, can you point to **which concrete control cuts that risk**, which **build- and scope-matched evidence proves it**, and **which limits** must be surfaced pre-release?

## 21. Summary

Integrating compliance and evidence into Agile workflows keeps teams **adaptive without sacrificing accountability**. Core principles:

1. **Confirm obligation source and scope before designing:** Laws, contracts, policies, and standards do not apply identically everywhere.
2. **Convert duties into verifiable behaviors and controls:** With requirement IDs, risks, acceptance examples, controls, and expected outputs.
3. **Trace bidirectionally:** From obligations to Product Backlog, code, tests, evidence, and releases—and from code edits back to impacted duties.
4. **Generate evidence as checks run:** Bind commits, builds, environments, timestamps, methods, results, scope, and required reviews; guard integrity, access, and retention.
5. **Match evidence to risk:** Unit, contract/integration, E2E, specialist reviews, and monitoring reinforce each other; no single badge proves everything.
6. **Keep Definition of Done and release criteria distinct:** Green tests never equal DoD or formal approval; base releases on artifact-matched proof and real authority.
7. **Keep PASS, FAIL, NOT RUN, BLOCKED, and exceptions separate:** Waivers never turn FAIL into PASS, and some duties allow no waiver.
8. **Use Scrum, Kanban, and XP for early feedback:** Refinement surfaces duties, CI captures evidence, WIP/age expose queues, engineering practices keep changes safe.
9. **Avoid ceremonial compliance:** Automate repeatable links, tier reviews by risk, cut redundant copying, and never treat screenshot counts as KPIs.
10. **Verify continuously post-release:** Configs, roles, dependencies, policies, and user behavior can invalidate old evidence; update controls and backlogs from feedback.

> **Guiding question:** "For a specific change, can we show **which requirements truly apply, which controls were built, which version-accurate evidence proves them, who holds conclusion authority, and what triggers require re-verification**?"

### References

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Goal, Product Backlog, Sprint Goal, Increment, Definition of Done, and Scrum Team accountabilities.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Principles](https://agilemanifesto.org/principles.html) — customer collaboration, valuable software delivery, and technical excellence.
- [The Kanban Guide](https://kanbanguides.org/) — Definition of Workflow, WIP, work item age, throughput, and cycle time.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/projects/ssdf) — reference on organizing secure software development and verifiable assurance practices.
- [OWASP Application Security Verification Standard (ASVS)](https://owasp.org/www-project-application-security-verification-standard/) — reference for application security verification requirements, scoped and versioned appropriately.
- [OWASP Software Assurance Maturity Model (SAMM)](https://owaspsamm.org/) — reference for improving software assurance organization-wide.
- [W3C Web Content Accessibility Guidelines (WCAG)](https://www.w3.org/WAI/standards-guidelines/wcag/) — accessibility reference; confirm applicable requirements and versions.
- [Martin Fowler — Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — early integration feedback and reliable build recovery.
- [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/) — TDD, CI, refactoring, and small releases driving fast feedback.
