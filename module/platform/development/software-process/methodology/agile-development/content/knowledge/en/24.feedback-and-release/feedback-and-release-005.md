# Feedback and Release: Controlled Releases Using Feature Flags and Limiting Rollout Scope

A team is developing a workshop registration platform. They just finished writing a new registration status screen: replacing the confusing phrase "Request received" with two clear statuses, **"Pending confirmation"** and **"Seat confirmed."** Tests pass, yet the Product Owner worries the new wording might make some learners think they were rejected. Developers want to push code to production to test early; the operations team does not want to turn it on for all users at once only to discover discrepancies later.

A useful approach is to **deploy code safely first, yet let only a limited user group see the new feature**, observe technical signals and usage results, and then expand step by step once sufficient evidence exists. If an issue arises, the team needs a way to **stop displaying or disable a new behavior** without always redeploying the entire software version.

That is the purpose of **feature flags** and **progressive delivery / controlled rollout**. A feature flag is a mechanism that decides whether a behavioral branch is activated in a specific context. Limiting rollout scope (*limiting rollout scope / blast radius*) reduces how many users and systems are affected when an assumption turns out wrong.

However, **feature flags are not an absolute safety shield**. If new code has already written bad data, sent wrong notifications, or broken schema compatibility, turning off the flag will not automatically undo the consequences. A good release plan combines **Definition of Done, testing, backward compatibility, observability, stop conditions, rollback mechanisms, and decision accountability**.

This lesson belongs to the **AGILE_DEVELOPMENT** module: learning Agile through early feedback, incremental software delivery, continuous improvement, user stories, backlog, Scrum, Kanban, XP, and workflow measurement. The focus is **controlled releases with feature flags and limiting rollout scope**, from design to operations and evidence-based decisions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Clearly distinguish **build, deploy, release/exposure, rollout, rollback**, and **value validation**.
2. Explain feature flag mechanics, flag types, and why decoupling code deployment timing from user exposure timing is valuable.
3. Design flags with an **owner, safe default, scope, lifecycle, enable/disable conditions**, and suitable observability.
4. Compare **internal rollout, canary, percentage rollout, ring-based rollout, blue–green, dark launch, shadow traffic**, and **A/B testing** by purpose.
5. Determine **blast radius**, risks that cannot be cured merely by toggling a flag, and how to mitigate risks before releasing.
6. Plan gradual feature expansion across cohorts with **go / pause / rollback** conditions grounded in guardrails and trustworthy data.
7. Implement a simple feature-flag branch and test both **ON/OFF** states, cohort stability, and fallback paths.
8. Understand **sticky assignment**, allocation ratio nuances, cache/propagation delay, fail-safe defaults, sensitive data, and interacting flags.
9. Apply **expand–migrate–contract**, backward compatibility, idempotency, and recovery plans for data changes or external side effects.
10. Connect controlled releases to the Product Goal, Sprint Review, backlog, DoD, Kanban flow, XP/CI, and user feedback.
11. Analyze a failure scenario during a limited rollout, choose the right response, and extract lessons learned.
12. Create a practical **release plan, runbook, and checklist** for team use.

## 2. Decoupling Software Deployment From Feature Activation

### 2.1. Milestones often lumped together as "release"

| Concept | Question | Example on workshop status screen |
| --- | --- | --- |
| **Build** | Which version were code and config packaged into? | Build contains both old and new UIs |
| **Deploy** | Which version was placed into a running environment? | App with new UI code deployed to production |
| **Enable** | What condition activates the new behavioral branch? | Flag enabled for internal staff testers |
| **Release / expose** | Which target users actually experience the feature? | 5% of eligible learners see new statuses |
| **Rollout** | In what stages is exposure expanded or narrowed? | 5% → 25% → 50% → 100%, with checkpoints |
| **Observe** | What happens when real users interact? | Comprehension rate, follow-up inquiries, API errors |
| **Rollback / disable** | If results are bad, how does the team return to safety? | Turn off new UI flag or roll back version if needed |

**Successful deployment does not equal successful release.** A version may run in production while the feature stays off. Conversely, an enabled flag does not prove users saw or used the feature: cohort conditions, permissions, navigation paths, and live state also apply.

### 2.2. Controlled release flow

~~~mermaid
flowchart TD
    A[User story and acceptance criteria] --> B[Code, test, integrate, Definition of Done]
    B --> C[Deploy code with suitable default flag]
    C --> D[Verify legacy path and enable conditions]
    D --> E[Enable for small trial cohort]
    E --> F[Observe guardrails, quality, and outcomes]
    F --> G{Enough evidence to expand?}
    G -->|Yes| H[Increase exposure scope per plan]
    G -->|Unclear| I[Hold steady, investigate, or collect more data]
    G -->|Unsafe| J[Pause/disable flag, handle incident]
    H --> F
    I --> F
    J --> K[Verify system and data, fix, and learn]
    K --> B
~~~

This diagram is a **practical model**, not a mandatory sequence of Scrum events. A critical production incident must follow incident policy immediately rather than waiting for rollout review checkpoints.

### 2.3. Why is decoupling deploy from exposure valuable?

- **Reduce initial exposure:** only a fraction of users experience new behavior while uncertainties remain.
- **Test in live production:** easier to observe impact on users, data, and operations within controlled bounds.
- **Enable frequent deployment:** code can be integrated and technically deployed before enabling full business behavior.
- **Coordinate launch timing:** Product Owner and stakeholders can choose exposure timing based on value and support readiness.
- **Support experimentation:** compare old/new behavior when valid measurement designs exist.
- **Quickly stop a feature branch:** helpful when bugs appear in the enabled path, provided the legacy path remains safe.

These benefits carry **design and operational costs**: extra code branches, testing complexity, configuration management, and state drift. Not every small change needs a feature flag.

## 3. What a Feature Flag Is—and Is Not

A **feature flag** is a runtime-configurable or runtime-evaluated decision used to select **executable behavior** based on a **flag key and context** such as environment, trial group, user/tenant, or business rules.

UI example:

~~~text
If status-page-v2 = ON for current user:
    Render registration status using new UI
Else:
    Keep previously verified presentation
~~~

### 3.1. Different flag types serve different purposes

| Type | Purpose | Example | Typical lifecycle |
| --- | --- | --- | --- |
| **Release flag** | Hide or gradually open a new feature | `status-page-v2` | Usually temporary; removed once rollout stabilizes |
| **Experiment flag** | Split experience groups to measure a hypothesis | `copy-status-experiment` | Time-bounded trial, conclude decision, and cleanup |
| **Operational / kill-switch flag** | Reduce impact of a feature or integration during errors | `enable-bulk-email-send` | May live longer if operationally valuable |
| **Permission / entitlement flag** | Enable capabilities by plan/role/customer tier | `enable-premium-report` | Only one part of an access-control system |
| **Migration / compatibility flag** | Support gradual cutover between two mechanisms | `use-new-notification-adapter` | Temporary until migration completes |
| **Prerequisite flag** | A feature depends on a foundational feature being on | `new-receipt` requires `new-checkout` | Needs transparent dependency policy |

**Important:** a display flag or client-side check is **not a security authorization mechanism**. Actions involving sensitive data or restricted capabilities must enforce **server-side permission checks** under policies independent of UI. Entitlement flags can support product packaging, yet never replace authentication/authorization.

### 3.2. Feature flags vs. standard configuration

Settings like endpoint URLs, timeouts, or memory limits typically serve operations. Feature flags typically serve **behavioral changes, exposure control, and targeted selection**. The line is not absolute: some operational flags are also dynamic configuration.

Ask: "Does this change need two branches coexisting at once and toggling by cohort, timing, or risk?" If not, **explicit configuration or a direct code change** can be simpler and easier to maintain.

### 3.3. Not every flag is safe to turn off

There are two distinct patterns:

1. **Presentation-routing flags:** enable new UI, disable to revert to old UI, underlying data unchanged. Reversal risk is typically lower.
2. **Flags controlling behavior with side effects:** alter payment confirmation, database writes, email/SMS sending, or schema migrations. Disabling the flag may **fail to undo effects that already happened**.

If new behavior can trigger irreversible side effects, the team must design **transactions, idempotency, compatibility, recovery paths, and safety conditions** before relying on a kill switch.

## 4. Limiting Blast Radius

**Blast radius** is the scope of users, data, systems, or processes that could be impacted when a change fails. Limiting rollout scope reduces harm **while the team is still learning from production**.

### 4.1. Scope is not measured solely by user percentage

Scope can be constrained by:
- **Users:** internal staff, opt-in testers, a percentage of eligible users.
- **Organizations / tenants:** a few consenting customer units.
- **Regions or environments:** deployment zone, cluster, device platform.
- **Tasks / workflows:** only one workshop type or a low-risk flow.
- **Data:** a non-sensitive dataset or safe test space.
- **Traffic:** a slice of requests or bounded shadow traffic.
- **Time:** an observation window with live support coverage.
- **Sub-capabilities:** enable display improvements first without enabling proactive notifications.

Do not pick a "5%" cohort if **that 5% still holds all high-impact customers** or if the change is **a shared-data write capable of harming the entire system**.

### 4.2. A simple risk assessment frame

~~~text
Potential harm depends on:
- Severity of the defect.
- Number of users / systems / records potentially affected.
- Time from defect appearance to detection and mitigation.
- Recoverability, rollback paths, and already-triggered side effects.
~~~

This is not a calibrated probability formula. **Small rollouts usually shrink direct exposure**, yet do not guarantee linear risk reduction. A bug in a shared database or shared queue can still affect users outside the cohort.

### 4.3. Concrete example

A system has 20,000 learners eligible for the new status feature. Enabling 5% under the current cohort rule means **roughly 1,000 learners** may enter the new branch.

However:
- Not all 1,000 will open the screen during the observation window.
- Error rates must use **actually exposed users or relevant requests** as the denominator.
- If the new view overwrites a shared data field, users with the flag off can still suffer consequences.
- If cohorts are split by tenant, one giant tenant can drive most traffic even at a tiny tenant percentage.

**Cohort limits are one protective layer, not a replacement for dependency and data-path analysis.**

## 5. Designing a Feature Flag Responsibly

Naming a flag clearly is not enough. A flag needs **ownership, evaluation policy, fallback paths, and a retirement plan**.

### 5.1. Fields to agree upon

| Field | Content | Illustrative example |
| --- | --- | --- |
| **Key** | Unique, stable identifier | `registration-status-v2` |
| **Purpose** | Problem or hypothesis being addressed | Reduce mistaking "received" for "seat confirmed" |
| **Owner** | Who decides expansion/disablement and cleanup | Product Owner + technical owner by role |
| **Flag type** | Release, experiment, operational, migration… | Release flag |
| **Default** | Behavior when disabled or config unavailable | Previously verified legacy status path |
| **Eligibility** | Which users and environments may be exposed | Production, learners in trial cohort |
| **Rule precedence** | When multiple rules match, which wins? | Emergency OFF > eligibility > percentage |
| **Enable/disable criteria** | Go / pause / stop rules | Guardrails and trustworthy data present |
| **Dependency limits** | Prerequisite flags or data compatibility needed | New UI requires stable status API |
| **Observability** | How exposure, errors, latency, and outcomes are logged by cohort | Variant-tagged metrics without leaking PII |
| **Expiry** | When the flag must be reviewed and deleted | After stable rollout and cleanup |
| **Rollback path** | Is flag OFF enough? Need code/data rollback? | Revert to legacy view, check data integrity |
| **Runbook** | Who has toggle authority and how to verify | Pause/disable procedure in on-call docs |

### 5.2. A transparent evaluation rule

Example policy:

~~~text
If environment is not production:
    Use environment-specific test configuration
Else if emergency-disable = TRUE:
    Return OFF for everyone
Else if user is not eligible:
    Return OFF
Else if in approved internal-test group:
    Return ON
Else if within current rollout percentage:
    Return ON
Else:
    Return OFF
~~~

This policy is illustrative only. Publish **rule evaluation precedence explicitly**, especially across internal overrides, tenant overrides, percentages, and emergency-off. Never let two engineers reading the flag interpret its conditions differently.

### 5.3. Safe defaults when configuration is unavailable

Common options:
- **Fail closed / OFF:** do not enable the new path when flag state cannot be fetched; suitable when the legacy path is safe and introduces no new harm.
- **Last verified value:** useful for intermittently connected apps, accepting propagation delay.
- **Fail to system-protection policy:** for security or risk-limiting flags, decisions must never rest solely on a boolean in an external service.

**No single OFF default fits every flag.** If a flag blocks malicious activity and missing config opens a dangerous path, design an appropriate fail-safe mode from the start. Nor should authorization logic live in a UI flag treated as a security barrier.

### 5.4. Flags have lifecycles, not permanent residence

A release flag left at 100% with dead legacy code sitting around for years will:
- Multiply test cases to maintain.
- Hinder refactoring.
- Risk a config change accidentally re-enabling incompatible old code.
- Raise onboarding and debugging complexity.
- Accumulate configuration technical debt.

Set **review milestones and removal plans**: keep long-lived operational/entitlement flags only when justified. Removing a flag is itself a code change requiring tests and risk-appropriate rollout.

## 6. Gradual Feature Rollout Strategies

### 6.1. Approaches that are not identical

| Approach | How it works | Suitable when | Notes |
| --- | --- | --- | --- |
| **Internal / dogfood rollout** | Employees or internal group try first | Checking basic flows, ops, support | Internal staff do not represent all users |
| **Allowlist / pilot cohort** | Pick specific users or tenants | Close support and deep feedback needed | May skew toward volunteer customers |
| **Percentage rollout** | Enable for a fraction of eligible targets | Increasing exposure step by step | Needs sticky cohorts and clear denominators |
| **Ring-based rollout** | Expand in rings: internal → beta → broad users | Groups carry different risk profiles | Early rings may differ from later ones |
| **Canary release** | Route change to small scope, compare to baseline | Checking real-world risk of a change | Needs guardrails and disable/rollback ability |
| **Blue–green deployment** | Maintain two environments and switch traffic | Reducing downtime during version swaps | Does not auto-solve schema/data migrations |
| **Dark launch** | Run new component in background without showing UI | Checking capacity or readiness | Can still add load or side effects if poorly designed |
| **Shadow traffic** | Copy requests to new system without affecting real outputs | Comparing behavior and performance | Must block real writes/side effects; protect PII |
| **A/B experiment** | Split groups to estimate causal effect under valid design | Have product hypothesis and enough data | Not synonymous with simple percentage rollout |

A **feature flag** is an enabling mechanism for several approaches, **not a synonym for canary, A/B, or blue–green**. Infrastructure can canary via traffic routing without application-code flags. An A/B flag can hold fixed splits to measure outcomes even when code is deployed everywhere.

### 6.2. Conditional percentage rollout

**Illustrative** expansion cadence:

| Stage | Scope | Questions to answer before expanding |
| --- | --- | --- |
| **0. Legacy path** | Flag OFF for real users | Do old path, fallback, and compatibility still work? |
| **1. Internal** | Staff or test accounts | Any obvious business, permission, or data bugs? |
| **2. Small canary** | 1% eligible | Severe errors, bad latency, or abnormal behavior? |
| **3. Cautious expansion** | 5% | Enough exposures and evidence to assess guardrails? |
| **4. Medium expansion** | 25% | Do new segments differ in devices, load, or profiles? |
| **5. Broad expansion** | 50% | Cumulative errors, infra saturation, or cohort effects? |
| **6. General availability** | 100% eligible | Value achieved, support and ops ready? |
| **7. Cleanup** | Remove legacy path & temporary flag | Regression tests, migrations, and owner assigned? |

**There is no rule requiring 1–5–25–50–100.** A low-traffic system may not gather enough signal in one hour at 1%. A safety defect forbids advancing to 100% merely because a calendar date arrived. Stages and observation windows must follow risk, traffic, decision criteria, and on-call coverage.

### 6.3. Ring rollout and product cohorts

A team may define:
- **Ring 0:** test accounts / internal tools, non-sensitive data.
- **Ring 1:** pilot customers with explicit support channels.
- **Ring 2:** small percentage of eligible users.
- **Ring 3:** majority of users.
- **Ring 4:** all eligible audiences.

Rings excel at controlling **support readiness and risk tiers**. Drawback: pilot groups often differ in skill, devices, or behavior from general users. Assess whether prior-ring results **generalize** to the next ring.

### 6.4. Do not enable for all users merely as a "100% target"

Even at 100%, the team must still:
- Watch **edge segments** absent from earlier cohorts.
- Verify backend, caches, queues, and providers handle full traffic.
- Be ready for scenarios where users already on the new path revert to the legacy path.
- Align customer support and product messaging.
- Keep monitoring after expansion rather than stopping observation at 100%.

**100% exposure does not automatically mean the Product Goal is met**; users may be exposed without adopting or gaining value.

## 7. Stable Bucketing and Consistent Flag Evaluation

### 7.1. Why sticky assignment matters

Suppose user A opens the status screen and sees the new UI. Next load, they see the old UI—without switching accounts—because the system rolls a fresh random number on every request for a 5% rollout. Users get confused, and exposure/error metrics become nearly impossible to interpret.

**Sticky assignment** keeps a user or bucketing unit consistently assigned under a rule over a defined trial period. Typically uses:
- A stable **subject key** such as internal user ID or appropriate tenant ID.
- A dedicated **salt / namespace** per flag or experiment.
- Deterministic bucketing rather than per-request randomness.
- Explicit policies for logged-out users, account switching, or tenant switching.

### 7.2. Illustrative bucketing model

~~~text
subjectKey = stable identifier matching rollout scope
flagKey = "registration-status-v2"
salt = managed assignment rule/version

bucket = stableHash(flagKey + salt + subjectKey)
         mapped to integer in [0, 9999]

Enable if:
    subject is eligible
    AND bucket < percentage * 100
    AND not emergency-disabled

Example:
    percentage = 5
    threshold = 500
    bucket 0..499 -> ON (roughly 5% with uniform hash distribution)
~~~

This is **pseudocode**, not a production-recommended cryptographic hash or algorithm. Production systems must evaluate **distribution uniformity, stability, anti-leakage properties, targeting rules, and cross-version compatibility**.

### 7.3. Bucketing will not hit exact ratios on small samples

A 5% threshold is an **expectation over large sets**, not a guarantee that every 20 users contain exactly one ON user. With 20,000 eligible users, selected counts approximate 1,000 depending on distribution; **actual exposures** still depend on whether users visit the feature.

Distinguish:
- **Eligible:** meets criteria to participate.
- **Assigned:** bucketed into a variant by rule.
- **Exposed:** actually traverses that behavioral branch.
- **Engaged:** interacts enough to compute behavioral metrics.

Never use eligible counts as the default denominator for every error or outcome rate.

### 7.4. Increasing rollout percentage should preserve already-enabled users when possible

With an unchanged hash and salt, raising the threshold from 5% to 25% typically keeps the original 5% enabled while adding new subjects. Changing salt, hashing algorithm, or subject key mid-rollout can unexpectedly flip users between branches.

For **A/B experiments** measuring impact, altering allocation mid-stream can complicate analysis. Explicitly record rule versions, timestamps, and participating populations.

### 7.5. Bucketing unit must match impact scope

If multiple users inside one tenant act on shared data, splitting **per individual user** can cause the same order to be viewed through two incompatible UIs. Sometimes you must bucket by **tenant, workspace, or account** to prevent mixed states.

Rules for picking the unit:
1. At what scope does the new behavior share state?
2. Who needs a consistent experience?
3. Do data structures support both branches concurrently?
4. What skew risks arise from tenant-level bucketing?
5. If one organization is huge, how much traffic spike could enabling one tenant cause?

### 7.6. Personal data must not become unbounded metadata

Flag evaluation logs and exposure events can contain sensitive data if teams log raw emails, phone numbers, or registration payloads. Prefer appropriate internal identifiers, cap retention, enforce access controls, and collect only needed attributes.

**Never send personal data to external flag-management providers without valid basis, policy, and proper review.** Legal and privacy obligations must be verified per organization and operating jurisdiction.

## 8. Java Example: Separating Presentation Choice From Business Rules

The safest flags to start with **select presentation** while business invariants and access controls remain independently enforced. The Java 17 / JUnit 5 example below sends no notifications, updates no database, and changes no seat-allocation decisions.

### 8.1. Flag evaluation contract

~~~java
public interface FeatureFlags {
    boolean isEnabled(String flagKey, String subjectKey);
}
~~~

The status presenter depends solely on this contract:

~~~java
import java.util.Objects;

public final class RegistrationStatusPresenter {
    private static final String FLAG = "registration-status-v2";
    private final FeatureFlags flags;

    public RegistrationStatusPresenter(FeatureFlags flags) {
        this.flags = Objects.requireNonNull(flags);
    }

    public String labelFor(String subjectKey, RegistrationStatus status) {
        Objects.requireNonNull(subjectKey);
        Objects.requireNonNull(status);

        // Permission to view registration must be verified by service/API
        // before calling presenter; this is not authorization logic.
        if (flags.isEnabled(FLAG, subjectKey)) {
            return switch (status) {
                case PENDING -> "Pending confirmation";
                case CONFIRMED -> "Seat confirmed";
                case REJECTED -> "Not confirmed";
            };
        }

        return switch (status) {
            case PENDING -> "Request received";
            case CONFIRMED -> "Seat allocated";
            case REJECTED -> "Request unsuccessful";
        };
    }
}
~~~

Status enum in the same example:

~~~java
public enum RegistrationStatus {
    PENDING, CONFIRMED, REJECTED
}
~~~

Design notes:
- **RegistrationStatus** is the single business state; the flag only changes **presentation**.
- The presenter never writes data, confirms seats, sends SMS, or alters permissions.
- A stub evaluator can be injected in tests to verify both branches.
- The legacy branch must be deleted once the release flag completes its lifecycle.
- Protecting permission to view a registration remains an independent server-side responsibility.

**Note:** the example assumes no fallback handling is shown on evaluator failure. Production implementations must define flag-service disconnect behavior, caching, and policy defaults; never let a flag-evaluation glitch crash an entire request when safe design is possible.

### 8.2. Testing both ON and OFF

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class RegistrationStatusPresenterTest {

    @Test
    void presentsNewPendingLabelWhenFlagOn() {
        FeatureFlags flags = (key, subject) -> true;
        RegistrationStatusPresenter presenter =
            new RegistrationStatusPresenter(flags);

        assertEquals(
            "Pending confirmation",
            presenter.labelFor("user-100", RegistrationStatus.PENDING)
        );
    }

    @Test
    void preservesOldLabelWhenFlagOff() {
        FeatureFlags flags = (key, subject) -> false;
        RegistrationStatusPresenter presenter =
            new RegistrationStatusPresenter(flags);

        assertEquals(
            "Request received",
            presenter.labelFor("user-100", RegistrationStatus.PENDING)
        );
    }

    @Test
    void confirmedRemainsConfirmedInBothBranches() {
        RegistrationStatusPresenter oldPresenter =
            new RegistrationStatusPresenter((key, subject) -> false);
        RegistrationStatusPresenter newPresenter =
            new RegistrationStatusPresenter((key, subject) -> true);

        assertEquals(
            "Seat allocated",
            oldPresenter.labelFor("user-100", RegistrationStatus.CONFIRMED)
        );
        assertEquals(
            "Seat confirmed",
            newPresenter.labelFor("user-100", RegistrationStatus.CONFIRMED)
        );
    }
}
~~~

These tests protect the **presentation contract**; they do not prove users understand the status, no access bugs exist, or capacity invariants hold. Corresponding tests and observations are still required.

### 8.3. Testing rollout rules outside the presenter

If a team builds a percentage evaluator, verify:
- At **0%**, all eligible subjects evaluate OFF.
- At **100%**, all eligible subjects evaluate ON unless overridden.
- Same flag, subject, salt, and config yield a **stable decision**.
- Ineligible subjects **always evaluate OFF**.
- **Emergency OFF** overrides all other rules per chosen policy.
- Raising threshold from 5% to 25% never flips already-ON subjects to OFF if algorithm/conditions remain constant.
- Missing data, blank identifiers, or evaluator errors fall back safely per policy.
- No emails or phone numbers leak in evaluation logs.

Avoid writing brittle assertions like "5% gives exactly 5 of 100 IDs ON" if the algorithm does not guarantee exact small-sample counts. Statistical distribution checks should fit the real hash model rather than forcing exact small-sample quotas.

### 8.4. Risk-based testing for flag combinations

If a feature involves three independent flags, theoretical ON/OFF combinations equal **2³ = 8**. With ten flags, **2¹⁰ = 1,024**. Thus **accumulating temporary flags rapidly inflates testing costs**.

Ways to reduce:
- Consolidate or clarify overlapping flags.
- Define dependencies/prerequisites explicitly.
- Test **valid and high-risk** combinations rather than blindly testing impossible states.
- Delete expired release flags.
- Log active flag environment and rule versions on errors.

This is a primary reason never to keep legacy branches indefinitely.

## 9. Readiness Conditions Before Enabling for Real Users

**Deploying with a flag OFF does not excuse skipping development standards.** Deployed code can affect startup, dependencies, schemas, resources, and pipelines even before anyone enters the ON branch.

### 9.1. Readiness layers

| Layer | Readiness requirement | Example |
| --- | --- | --- |
| **Business** | Clear user story, acceptance criteria, Product Goal | Statuses cannot be misread as confirmed |
| **Code quality** | Review, unit/integration tests, appropriate DoD | Both ON and OFF branches pass |
| **Data** | Schema compatibility, read/write rules, safe migrations | Old UI still reads new records safely |
| **Security** | View/edit permissions enforced independently | Cannot view another learner's registration |
| **Observability** | Metrics, logs, traces, cohort tags, denominators ready | Know ON error rate vs. OFF error rate |
| **Operations** | Owners, toggle permissions, runbook, on-call hours | Know how to disable safely and verify |
| **Recovery** | Fallback, code/data rollback, stop conditions | Never rely on kill switch to fix bad data |
| **Customer support** | Messaging and feedback intake channels | Support knows two UI versions coexist |

### 9.2. Test the legacy path too

Common mistake: testing only ON because "OFF is existing old code." Legacy code can still break due to:
- Upgraded dependencies.
- Changed API schemas or contracts.
- Modified shared components or configs.
- Changed traffic routing, caches, and auth.
- Refactored shared utilities.

Therefore run **regression tests for OFF**, at least on critical and high-risk integration paths. A flag provides useful rollback **only if the legacy path still works**.

### 9.3. Cases where small rollout is not a valid excuse to ship

Never enable even for 1% if:
- There is a known unresolved personal-data exposure risk.
- Critical invariants like capacity limits lack protection.
- Required legal basis or consent is missing.
- High-impact irreversible changes lack mitigation.
- The new code can break shared system infrastructure even when triggered by one user.
- Error detection or mitigation falls short of risk requirements.

**Canary rollouts are not a way to accept defects already known to be unacceptable.**

## 10. Measurement During Rollout: Guardrails, Quality, and Outcomes

### 10.1. Every metric must inform a decision

Metrics typically split into three groups:

| Group | Examples | Question |
| --- | --- | --- |
| **Safety guardrails** | Data leaks, duplicate confirmations, severe errors, permission breaches | Is there an issue requiring immediate stop? |
| **Technical health** | HTTP error rate, p95/p99 latency, timeouts, CPU, queue lag, rollbacks | Is functionality or operational capacity degrading? |
| **User outcomes** | Status comprehension, completion rate, follow-up inquiries, task duration | Does the change help users? |

Define **metrics and data sources before rollout**. A polished dashboard without known denominators or exposure timing leads to bad decisions.

### 10.2. Distinguish counts and rates

Suppose during a hypothetical observation window:

| Cohort | Requests to API | Errors beyond expected business rejections | Error rate |
| --- | ---: | ---: | ---: |
| OFF | 9,000 | 45 | 0.5% |
| ON | 1,000 | 15 | 1.5% |

By the table's definition, ON error rate is **15 / 1,000 = 1.5%**, OFF is **45 / 9,000 = 0.5%**.

Comparison gives a **signal to investigate**: ON rate is higher in this window. We cannot conclude the flag **is the sole cause**, because cohorts may differ in devices, behavior, traffic, or timing. Inspect error types, baselines, confidence, and real impact.

Never say "ON had 15 errors and OFF had 45 so ON is better" while ignoring denominators.

### 10.3. Measuring outcomes requires real exposure

In the status trial:
- Eligible: learner has an authorized registration to view.
- Assigned ON: learner bucketed into new UI branch.
- Exposed ON: learner actually opens the page and sees the new status.
- Outcome: learner understands status or avoids follow-up inquiries afterward.

Using all assigned users as the denominator for comprehension can skew results with people who **never opened the screen**. Conversely, analyzing only users who chose to open it can introduce **selection bias**. Match analysis to the question: analyze by assignment (*intention-to-treat*) or by exposure, stating each method's limits explicitly.

### 10.4. Define stop/go thresholds before enabling

A plan may specify:

- **Stop immediately:** evidence of data leaks, over-capacity confirmation, or severe status corruption.
- **Pause and investigate:** ON error rate spikes unusually against baseline with sufficient sample; latency exceeds thresholds or major negative feedback appears.
- **Hold steady:** sample not yet representative, noisy signals, or an unverified dependency.
- **Expand:** guardrails healthy, exposures sufficient for evaluation, quality met, no new risks emerged.
- **Roll back / narrow scope:** decide based on consequence severity and recoverability, not one KPI alone.

No single error-rate threshold fits every application. For seat confirmations, **one invariant violation** may warrant immediate stop even at a tiny percentage. For copy changes, evaluation can weigh comprehension and qualitative feedback more heavily.

### 10.5. Watch duration and sample size

If 1% yields 3 visits per day, watching for one hour cannot prove safety at scale. Conversely, a severe incident needs no thousand-request wait before acting.

Observation time should reflect:
- Traffic and actual **exposures**.
- Day/night, weekday/weekend, and seasonal cycles.
- Rare flows like retries, timeouts, and registration closeouts.
- Infrastructure headroom when scaling.
- User segments not yet exposed.
- Telemetry/log ingestion latency.
- Severity of potential risks.

**Never claim "95% confidence reached" without an appropriate statistical design.** Safe release verification and causal A/B tests can demand different evidence.

## 11. Canary vs. A/B Testing: Similar Grouping, Different Goals

### 11.1. Canary primarily asks about release risk

In a canary, the team asks: "Does the change operate safely in a small scope before expanding?" Technical, error, latency, and data metrics dominate. An eligible cohort compared against baseline suffices without necessarily designing for causal product inference.

### 11.2. A/B experiment asks about user impact

In A/B testing, the question might be: "Does 'Pending confirmation' help learners understand status better than the old wording?" To infer impact:
- Define hypothesis, outcome, and guardrails upfront.
- Split groups so they are **comparable**.
- Keep assignments sticky across the needed period.
- Record randomization unit: user or tenant.
- Watch for **sample ratio mismatch**, unjustified sample changes, or incomplete exposure logs.
- Never stop early simply upon seeing an appealing chart.
- Separate statistical significance from practical impact and safety constraints.

An experiment can use feature flags to deliver variants; **not every percentage rollout is a valid A/B test**.

### 11.3. Side-by-side comparison

| Question | Canary | A/B experiment |
| --- | --- | --- |
| Focus | Does the change cause incidents or abnormal risk? | Does the variant change user outcomes? |
| Decision | Expand, hold, disable, fix | Which variant to keep; is effect meaningful? |
| Priority metrics | Guardrails, latency, errors, data | Pre-defined outcomes and guardrails |
| Cohort design | Can select lower-risk group | Needs bias-minimized split/analysis |
| When to stop | Stop immediately on severe bugs | Also stop immediately for safety; effect claims need proper design |
| Permitted conclusion | No tested risks observed in trial scope | Can estimate effect if research assumptions hold |

### 11.4. Never run user experiments by violating safety

Never test "safe vs. unsafe" variants to see which users prefer. Never deliberately leave a cohort without authorization checks, allow overbooking, or send grossly wrong notices just to "measure impact."

**Guardrails are not secondary goals to trade away for A/B wins.**

## 12. Kill Switch, Rollback, and Recovery: How They Differ

### 12.1. What does a kill switch do?

A **kill switch** is the capability to **quickly turn off a behavior or integration designed to be safely stoppable**. For example, disabling bulk notification sends if a gateway starts sending duplicates.

Know clearly:
- Where is the switch and who can flip it?
- How long does disabling take to propagate to instances/clients?
- Does the OFF branch remain safe with data created while ON?
- Do in-flight requests or queued jobs keep executing?
- Does disabling stop all side effects or only new triggers?
- Can disablement effectiveness be verified via metrics and behavior?

### 12.2. Disabling a flag differs from code rollback

| Action | Primary effect | Does not automatically guarantee |
| --- | --- | --- |
| **Disable flag** | Halts exposure or reverts to legacy branch per design | Undoing writes already made; recalling sent emails |
| **Reduce rollout** | Shrinks percentage/cohort seeing new branch | Removing shared DB/queue impacts |
| **Rollback binary** | Runs prior code version | Compatibility with already-altered schemas/data |
| **Revert config** | Restores operational settings | Fixing business logic or corrupted records |
| **Compensating action** | Executes business reversal per policy | Automatically undoing every consequence |
| **Data recovery** | Restores or repairs bad data | Resolving out-of-sync external events |
| **Forward fix** | Ships a new safe fix | Suitable when ongoing harm cannot wait |

Many incidents require **combining multiple actions**. Base decisions on real impact and recovery needs, never assuming toggling a flag solves everything.

### 12.3. Caches and propagation delay

A feature flag system can cache evaluations at:
- Server instances.
- Edge / CDN.
- Client-side SDKs.
- Offline-capable mobile apps.
- Asynchronous background workers.

If you toggle OFF in a dashboard while a worker caches ON for minutes, **the kill switch is not instantaneous**.

Operational plans must state:
1. Expected propagation delay and acceptable limits.
2. How to verify across critical components.
3. Behavior rules when configuration cannot be reached.
4. Whether traffic blocking or independent worker stops are needed in severe incidents.
5. How queued jobs and in-flight operations are handled.

Do not advertise "instant off" if current tooling cannot guarantee it.

### 12.4. Incident response flow on defect discovery

~~~text
1. Detect signal and assess impact severity.
2. Protect users and data; activate incident policy as needed.
3. Identify affected flags, cohorts, app versions, and dependencies.
4. Decide pause / narrow scope / disable / rollback / alternative.
5. Execute with proper authority and change logging.
6. Verify flag propagation, traffic, and new side effects stopped.
7. Inspect data, in-flight requests, queues, external side effects.
8. Log remaining consequences, recover, and notify stakeholders.
9. Identify root cause, fix, re-test, and plan fresh rollout.
10. Update runbooks, guardrails, and policies from lessons learned.
~~~

**Safety and urgency override rollout schedules.** Never wait for Sprint Review or the next canary milestone to stop active harm.

## 13. Database Migrations and Side Effects: Practical Limits of Flags

### 13.1. Do not design two branches on incompatible schemas

If ON needs a new column while OFF only works on the old schema, deploying code or schema out of order breaks fallback.

A common pattern is **expand–migrate–contract**:

1. **Expand:** add new schema/read-write capability compatible with running versions.
2. **Migrate:** move data or behavior incrementally with tests and monitoring.
3. **Contract:** remove old schema/paths only after all dependent clients/services have migrated and been verified.

A migration flag can control when reads switch to the new path. Yet **not every migration can be rolled back by turning off a flag**, especially once data types changed or old fields were dropped.

### 13.2. Checking forward/backward compatibility

| State | Required verification |
| --- | --- |
| **Old code + new schema** | Must still read/write safely during transition if rollback is expected |
| **New code + new schema, flag OFF** | Legacy branch still works properly |
| **New code + new schema, flag ON** | New branch works without corrupting data |
| **New code + flag OFF after ON ran** | Can legacy branch safely handle data written by new branch? |
| **Old workers or old clients still live** | Do contracts and messages stay compatible? |
| **Post-contract / old schema dropped** | Never promise old binary rollback when incompatible |

Without checking transition states, teams may think they have a fallback when they really have a broken OFF switch.

### 13.3. Flags controlling notifications

Suppose `new-sms-notification` turns on for 5% of registrations. Once ON sends an SMS, disabling the flag:
- Can stop creating **new send requests** if code and queues honor the flag.
- **Cannot recall already-sent SMS messages.**
- Does not automatically cancel previously queued jobs.
- Cannot fix wrong text users already read.
- Does not auto-resolve gateway timeouts where the SMS actually went through.

You need **idempotency keys, delivery states, retry policies, clear decision-point timing, and in-flight handling**. Rollouts limit user exposure, while external side effects still need dedicated safeguards.

### 13.4. Shadow traffic and dry-runs must cause zero real side effects

If duplicating registration requests to a new service for comparison, the shadow path must:
- Never decrement real workshop seats.
- Never email/SMS real learners.
- Never create invoices or duplicate business records.
- Protect data and permissions per safety policies.
- Account for response differences caused by snapshots or timing.

**"It's just shadow" does not make it harmless** if engineers accidentally leave production writes enabled.

## 14. Decisions and Accountabilities in Agile Teams

### 14.1. Accountability is not a single toggle button for someone lacking context

| Accountability | Typical decisions / coordination |
| --- | --- |
| **Product Owner / product decision-maker** | User value, target cohorts, outcome criteria, backlog order |
| **Developers / engineering** | Flag design, tests, compatibility, performance, rollback safety, quality standards |
| **SRE / Operations / On-call** | Observability, toggle permissions, runbooks, alerts, incident severity |
| **Security / Privacy** | Access constraints, data rules, policy risk reviews |
| **Support / Customer Success** | Guides, user feedback, assisting trial cohorts |
| **Scrum Master (if Scrum)** | Supports transparency and collaboration improvements; does not default to owning product/technical calls |
| **Relevant stakeholders** | Provide domain context, risks, and scoped feedback |

Depending on the organization, one person may wear several hats; **system toggle authority must be explicit**. During an incident, unclear decision authority must never slow mitigation.

### 14.2. Product Backlog must reflect safe release costs

A PBI "update status screen" may require:
- UI updates and acceptance tests.
- Flag creation, defaults/fallback, ON/OFF tests.
- Exposure, error, and user-outcome metrics.
- Risk-appropriate dashboards/runbooks.
- Rollout and support plans.
- Flag cleanup work once stable.

**Do not estimate only UI code and treat the rest as free.** Nor add heavy ceremony to tiny PBIs without weighing risk.

### 14.3. Scrum does not mandate waiting for Sprint Review to release

In Scrum:
- Sprint Planning aligns on the Sprint Goal and feasible work.
- Developers create Increments meeting the **Definition of Done**.
- Increments **can be delivered before Sprint Review** when operational conditions pass.
- Sprint Review inspects outcomes and Product Goal with stakeholders to adapt the Product Backlog.
- Sprint Retrospective inspects decision quality, processes, and improvements.

**Sprint Review is not a mandatory pre-release gate**, and a flag at 5% does not by itself prove the Sprint Goal is achieved. Inspect real Increments, feedback, and product outcomes.

### 14.4. Kanban and workflow measurement

In Kanban, rollout-related work can be tracked across:
- Building feature and tests.
- Preparing guardrails.
- Opening canary and gathering evidence.
- Investigating bugs, pausing, or expanding rollout.
- Cleaning up flags and legacy paths.

Define clear **start/finish points** for each work item type, especially avoiding confusing "deployed" with "release outcome achieved." High WIP and work item age can expose too many concurrent open flags or releases stuck awaiting approval.

### 14.5. XP and risk-reduction engineering

- **TDD:** verifies behavior per branch and critical safety rules.
- **Continuous integration:** integrates steadily, runs unit/integration/contract tests.
- **Refactoring:** removes old flags and obsolete paths safely under test coverage.
- **Pair programming:** reasons jointly about flags with side effects and rollback behavior.
- **Small releases:** keeps changes small so feedback and root-cause isolation stay easy.
- **Simple design:** places flags only at useful boundaries, avoiding needless branching frameworks.
- **Sustainable pace:** avoids turning every rollout into an all-nighter due to missing observability and runbooks.

### 14.6. Lean and appropriate decision points

Lean encourages **deferring hard-to-reverse commitments while evidence is lacking**, yet learning early actively. Release flags let teams **defer full exposure** even after code deploys. However, data migrations or vendor contracts still need early lead-time and risk planning.

Feature flags help only when they **lower learning cost**, not when used to postpone accountability.

## 15. End-to-End Scenario: Rolling Out Workshop Status UI v2

### 15.1. Product Goal and real problem

A Scrum Team builds a workshop registration app. Product Goal:

> Learners submit requests independently, know clearly when they have a seat, and never need to ask organizers just to confirm status.

Current state:
- Page shows "Request received" for pending registrations.
- Some learners think their seat is already reserved.
- Staff must reply to follow-up messages.
- The team wants to revise labels, layout, and helpful explanations.

**User story:**

> As a registered learner, I want to clearly distinguish "Pending confirmation" from "Seat confirmed," so I know when to wait and when I have a seat.

### 15.2. Separating behavior and risks

The team chooses **not** to change confirmation rules, transactions, or data permissions in this UI rollout. Branch v2 reads status from the same trusted backend and renders differently.

Invariants:
1. Users view only registrations they are authorized to access.
2. PENDING status is never displayed as confirmed.
3. UI v2 never triggers notifications or writes confirmations.
4. Branch v1 remains functional when OFF.
5. Cohorts are identifiable and receive consistent feedback.

**Narrowing change scope** makes the flag genuinely controllable rather than wrapping complex data changes in a boolean.

### 15.3. Definition of Done and release readiness

To treat the Increment as Done, the team checks:
- Business scenarios for both v1 and v2.
- Authorization and API response tests.
- Compatibility of both branches with current data.
- Clear loading/error states.
- Accessibility, plain copy, and testing matching target users.
- Zero known scenarios misdisplaying seat confirmation.
- Integrated code meeting DoD quality.

To **open rollout**, they also ensure:
- Owner, cohort plan, and support notice.
- Metrics separating exposed ON vs. OFF.
- Flag toggle permissions, runbook, propagation limits.
- Pause/rollback criteria.
- Observation plan matching user cycles.

**Code Done** and **ready for broad release** are distinct questions, though teams may fold parts of readiness into their shared DoD.

### 15.4. Designing the rollout

A **hypothetical** plan:

| Step | Scope | Key checks | Criteria to advance |
| --- | --- | --- | --- |
| 0 | OFF in production after deploy | v1 works normally; v2 unexposed | Zero degradation from deploy |
| 1 | Internal & test accounts | Permissions, readability, fallback, logs | No critical errors |
| 2 | 1% eligible learners | Errors, latency, wrong status, support feedback | Guardrails hold, enough exposures |
| 3 | 5% | Multiple devices, experience, feedback | No concerning side effects |
| 4 | 25% | Load and user outcomes | Sufficient valid data |
| 5 | 50% | Stability across larger cohorts | Support and ops ready |
| 6 | 100% | Broad usability, longer observation | No rollback signals |
| 7 | Cleanup | Delete v1 branch and temporary flag | Regression & monitoring pass |

Timelines should not be fixed by wall-clock alone; require **exposure counts, risk levels, and guardrails**. Low daily traffic requires longer observation windows.

### 15.5. Hypothetical canary data

At 5%, **purely hypothetical** data over an observation period:

| Signal | ON / v2 | OFF / v1 |
| --- | ---: | ---: |
| Users who actually opened status | 120 | 1,900 |
| Trial observations checked for comprehension | 30 | 30 |
| Participants understanding status correctly | 26/30 | 18/30 |
| Unexpected API errors per requests | 3/600 | 18/9,000 |
| Detected data leaks / wrong confirmations | 0 | 0 |

Trial comprehension rates are **86.7%** (26/30) vs. **60%** (18/30). Error rates from the table are **0.5%** (3/600) vs. **0.2%** (18/9,000).

Responsible reading:
- **Positive signal** on comprehension in two small trial groups.
- **Higher technical error signal on ON**, requiring inspection of error types and distribution.
- Zero severe incidents **detected during observation** does not prove zero bugs exist or can occur.
- Groups may differ; do not claim v2 alone caused all comprehension gains.
- Check representativeness and outcome measurement before going to 100%.

The team may **hold at 5% to investigate errors** rather than expanding simply because comprehension looks good.

### 15.6. A bug emerges when expanding to 25%

Suppose after expanding, users on an older browser miss the "pending" note, thinking registration succeeded. Support gets multiple inquiries within an hour.

Response:
1. Confirm bug belongs to ON branch, affected browser group, and impact scope.
2. If users risk serious wrong decisions, **pause rollout**, narrow scope, or disable flag immediately.
3. Verify OFF propagation, browser caches, client sessions, and exposed users.
4. Brief support appropriately; never promise seats before confirmation.
5. Write reproduction test, fix accessibility/compatibility, and verify in proper environments.
6. Re-run ON/OFF regression, restart cautious canary with improved guardrails.
7. Capture lessons in Retrospective or service review.

Note: if v2 only changed **presentation**, disabling the flag halts new exposure. If the new branch **wrote wrong statuses to the database**, separate data repair and side-effect checks are required.

### 15.7. Post-stabilization evaluation

If later rounds show:
- Zero critical bugs in tested cohorts.
- Improved comprehension in valid checks.
- Fewer follow-up inquiries.
- Acceptable error rates/latency.
- Support and ops ready.

Then the team can decide to **expand exposure**. Once stable at 100%, they schedule work to **delete the release flag, v1 branch, and v1-only tests**, while retaining vital behavioral tests for v2.

Only then does the **release flag lifecycle end**—not by keeping two UIs forever just because you can.

## 16. Another Scenario: High-Risk Data-Writing Flag

### 16.1. Proposal to flag a new seat-confirmation rule

Someone proposes changing confirmation mechanics:
- Legacy path updates via transaction.
- New path calls another service to reserve seats.
- Flag ON for 1% of requests.

Danger: both paths could write to shared state, or retried requests could cross versions, double-confirming seats.

**1% traffic does not protect data invariants.** You must verify:
- Single decision point and authoritative data source.
- Atomicity / concurrency controls.
- Stable idempotency keys across retries.
- Consistency across clients, services, and DB.
- Preventing conflicting writes on the same entity.
- Whether non-mutating shadow/dry-run is possible.
- Data verification and recovery if reverting to the old branch.

### 16.2. Pre-rollout verification plan

~~~text
Risk:
Two requests or two versions both confirm the final seat.

Invariant:
confirmed_count never exceeds capacity;
each request key produces at most one confirmation.

Checks before ON:
- Integration tests with database/write mechanism.
- Concurrency test with multiple requests competing for one seat.
- Retry test across timeouts using identical request key.
- Contract test with both versions running concurrently.
- Migration rehearsal for persisted records and states.
- Observability/recovery mechanism when data issues arise.

STOP:
Any invariant violation or severe data-permission breach.

Fallback:
Use legacy path only if data/contracts remain compatible;
otherwise execute separate recovery plan.
~~~

If risks remain unresolved, the right choice may be **enabling for zero real users**. Flags never make an unsafe change safe merely through low percentages.

## 17. Common Mistakes and Fixes

| Mistake | Why it harms | Fix |
| --- | --- | --- |
| Calling deploy "release" | Unknown who actually saw new behavior | Track build, deploy, exposure, rollout clearly |
| Turning on 100% right after green CI | Misses user/ops issues before broad impact | Roll out by risk, with guardrails |
| Treating 1% as "proof of safety" | Small samples and shared-infra bugs still hurt broadly | Map real blast radius; add tests and metrics |
| Re-randomizing flag per request | Users flip variants constantly; noisy data | Use sticky assignment at proper unit |
| Confusing assigned with exposed | Skews denominators and outcome inference | Track eligibility, assignment, exposure, engagement |
| Using client-side flags for auth | Users can bypass UI and hit API directly | Enforce independent server-side permissions |
| Logging emails/phones in flag events | Privacy and data exposure risks | Minimize fields; use safe IDs and access controls |
| Treating flag OFF as full undo | Written data and sent notices remain | Prepare recovery, idempotency, compensation |
| Forgetting caches/workers holding ON | Kill switch lags, prolonging harm | Verify propagation, in-flight jobs, runbooks |
| Skipping tests on OFF branch | Fallback breaks when rollback is needed | Run regression for both branches and schemas |
| Lacking cohort-tagged metrics | Cannot tell whether errors come from ON or OFF | Tag version, exposure, and data sources |
| Looking only at raw error counts | High-traffic cohort looks worse even at lower rate | Use denominators, error types, and context |
| Treating canary as causal A/B test | Lacks split design and outcome rigor | Pick method matching the question |
| Expanding on rigid schedule without data | Ships unobserved bugs to more users | Set evidence-based go/pause/stop rules |
| Flagging every tiny change | Flag debt, combinatorial test cost, maintenance drag | Flag only when control value exceeds cost |
| Keeping release flags forever | Dead branches, fragile configs | Assign owner and cleanup expiry upfront |
| Incompatible DB changes | Legacy branch breaks when OFF | Expand–migrate–contract; test both versions |
| Dark launch / shadow causing side effects | Duplicate records or messages | Isolate test handling, permissions, dry-runs |
| Unclear stop/rollback authority | Delays incident mitigation | Clear authority, owners, runbooks, escalation |
| Optimizing error rates while ignoring Product Goal | Technically healthy yet useless to users | Measure outcomes alongside quality and flow |
| Measuring success by flags turned on | Encourages shipping valueless features | Focus on user problems and release effectiveness |
| Skipping post-incident Retrospective | Same bugs recur in next rollout | Record lessons; improve checks and stop triggers |

## 18. Practice Lab: Designing a Controlled Release

### 18.1. Context

A Scrum Team built **registration status page v2** for 20,000 eligible learners. The old page is live; v2 clarifies "pending confirmation" vs. "confirmed." A shared API provides statuses. The team wants fast delivery while controlling risk.

Facts for the exercise are **all hypothetical**:
- 20,000 eligible learners.
- Flag v2 defaults OFF.
- Backend business logic has permission and capacity tests.
- Latency and error dashboards exist, without flag-exposure metrics yet.
- Older mobile browsers may render layout differently.
- Support staff are on duty for the first two days of testing.

### 18.2. Task A – Distinguish milestones (10 min)

Classify actions under **build, deploy, release/expose, observe, disable/rollback**:

1. Pipeline produces artifact containing both old and new UI branches.
2. Artifact deploys to production; flag stays OFF.
3. Internal staff enable flag for test accounts.
4. 5% of eligible learners are bucketed into the new branch.
5. Dashboards log errors and users answer surveys.
6. After error signals, team turns OFF and verifies propagation.
7. Team runs prior version due to a shared-dependency bug.

**Hint:** step 2 is deploy without learner exposure; step 4 is rollout/exposure; step 6 is disable flag; step 7 is binary rollback. Step 3 is internal exposure, not general learner release.

### 18.3. Task B – Calculate cohort scope (10 min)

Assuming all 20,000 learners are eligible and bucketing distributes proportionally **over this set**:

| Rollout percentage | Expected learners assigned ON |
| --- | ---: |
| 1% | 200 |
| 5% | 1,000 |
| 25% | 5,000 |
| 50% | 10,000 |
| 100% | 20,000 |

Explain:
1. Why **1,000 assigned** does not mean 1,000 opened the UI?
2. Why 5% of one huge tenant may not equal 5% of requests?
3. Why ON users should not arbitrarily flip OFF when expanding percentages?
4. When is tenant-level bucketing needed instead of user-level?

**Hint:** cohort is selected audience; exposure needs real events, and request volume follows user activity.

### 18.4. Task C – Design flag spec (15 min)

Draft a specification covering:
- Key, owner, user goal.
- Default OFF and eligibility rules.
- Cohort, sticky assignment, bucketing unit.
- Stages 0% → internal → 1% → 5% → 25% → 100%.
- One critical guardrail and two technical metrics.
- One comprehension outcome.
- Disable authority, propagation delay, and verification.
- Review/cleanup deadline.
- Code/test paths maintained for ON and OFF.

Include **pause** conditions for unclear signals, not just binary go/rollback.

### 18.5. Task D – Read rollout data (15 min)

During 5%, hypothetical data shows:

| Branch | Requests | Unexpected errors | Observed users understanding rightly |
| --- | ---: | ---: | ---: |
| ON | 800 | 16 | 24/30 |
| OFF | 8,000 | 40 | 18/30 |

Compute:
1. ON error rate = **16/800 = 2%**.
2. OFF error rate = **40/8,000 = 0.5%**.
3. ON comprehension rate = **24/30 = 80%**.
4. OFF comprehension rate = **18/30 = 60%**.
5. Should we jump straight to 100%?
6. Which error types, devices, and cohort differences need investigation?
7. Why is 24/30 insufficient to conclude certainty for all learners?

**Hint:** outcome shows positive signs while technical guardrails worsened; verify risks, data quality, and stop/go rules before expanding.

### 18.6. Task E – Handle bug at 25% (15 min)

Suppose at 25%, one group sees **"Confirmed"** while the backend stores **PENDING** due to a client mapping bug.

Propose:
1. Immediate user-protection actions.
2. How to verify OFF propagation on mobile/web.
3. How to confirm source records remain uncorrupted.
4. How to brief support and affected users if needed.
5. Regression tests to add.
6. Conditions allowing re-trial on a small cohort.
7. Retrospective actions preventing recurrence.

**Hint:** even if backend didn't write bad data, wrong display **still causes real harm**. Communicate clearly and confirm true registration status before closing the incident.

### 18.7. Task F – Analyze kill switch limits (15 min)

A new feature sends confirmation SMS post-transaction. Turned on for 1%, some users receive duplicate SMS. After turning OFF, queued jobs remain.

Explain:
- Why OFF does not recall sent SMS?
- How queued jobs and in-flight requests must be handled?
- Where idempotency keys are needed?
- Should gateway timeouts trigger infinite retries?
- Which delivery states and stop conditions to monitor?
- Differences between flag disable, binary rollback, and business compensation?

**Hint:** flags stop new triggers per design; they do not erase prior effects. Choose recovery matching gateway contracts and real state.

### 18.8. Task G – Test both branches (15 min)

For `RegistrationStatusPresenter` in section 8:
1. Write a test for v2 ON with PENDING.
2. Write a test for v1 OFF with PENDING.
3. Test CONFIRMED and REJECTED on both branches.
4. Verify user permissions at **service/API**, not only presenter.
5. Test missing config or evaluator error per safe policy.
6. Note what unit tests **do not prove** (learner comprehension, browser compatibility, data transactions).
7. Propose one integration test and one user test.

### 18.9. Task H – Design cleanup (10 min)

After three stable weeks at 100%, the team wants to remove v1 and the release flag. List:
- Evidence proving v2 is ready as the sole path.
- Whether old clients/workers still depend on v1?
- Which v2 behavioral tests to keep?
- Which legacy-only tests/configs can be removed?
- Any needed data/contract migrations?
- How to deploy, monitor, and roll back the **flag-removal change**.
- When to update docs and retire obsolete dashboards/metrics.

### 18.10. Self-assessment rubric

| Criterion | Needs work | Proficient | Strong |
| --- | --- | --- | --- |
| **Decoupling deploy/release** | Calls every step release | Distinguishes deploy, exposure, rollback | Connects DoD, readiness, and Product Goal |
| **Flag design** | Just a boolean | Has owner, default, cohort, fallback | Includes sticky assignment, expiry, dependencies, observability |
| **Controlled rollout** | 100% immediately or arbitrary % | Has rings/stages and checks | Evaluates blast radius, samples, rings, multi-tenant, rollback |
| **Guardrails** | Watches only user count | Has tech metrics, outcomes, stop rules | Reads denominators, bias, permissions, non-linear impacts |
| **Recovery** | Assumes OFF undoes all | Separates OFF/rollback/data effects | Plans jobs, data, idempotency, caches, recovery |
| **Quality** | Skips tests due to flags | Tests ON/OFF and DoD | Handles migration compatibility, security checks, CI, cleanup |
| **Agile** | Measures "% enabled" only | Uses feedback to adapt backlog | Optimizes value, flow, and sustainability |

## 19. Ready-to-Use Team Templates

### 19.1. Feature flag specification

~~~text
Flag key:
Purpose / user story / Product Goal:
Flag type: release / experiment / ops / entitlement / migration:
Created date / product owner / technical owner:
Allowed environments:
Default state:
How ON and OFF branches differ:
Eligibility and cohort unit:
Sticky assignment, salt, rule version:
Emergency override and rule precedence:
Dependencies on other flags/APIs/schemas:
Potential side effects:
Evaluation rule when config unreachable:
ON/OFF, integration/security/contract tests:
Metrics: eligible, assigned, exposed, outcome:
Guardrails and stop/pause thresholds:
Toggle authority and propagation limits:
Code/data rollback or compensation:
Mandatory review/removal date:
Links to PR, runbook, dashboard, rollout plan:
~~~

### 19.2. Progressive rollout plan

~~~text
Release / app version:
Product Goal and hypothesis:
Eligible user group:
Key business and technical risks:
Definition of Done and readiness:
Stages: internal / 1% / 5% / 25% / 50% / 100%:
Minimum data-driven observation time:
Exposure events to record:
Critical guardrails:
Error/latency/quality metrics:
User outcomes:
GO criteria:
PAUSE criteria:
STOP / DISABLE criteria:
Expansion approver:
On-call owner:
How decision effectiveness is verified:
Support guide and user communication if needed:
Review date and results log:
~~~

Percentages above are **structural prompts only**; teams may substitute cohorts/rings and other ratios based on risk.

### 19.3. Disable and rollback runbook

~~~text
Trigger scenario:
Severity and affected users:
Flag key, rule version, current rollout:
Involved apps, services, clients, workers:
Who holds toggle authority:
Command/steps to disable or reduce rollout:
Expected propagation delay:
How to verify per component:
In-flight requests / queued jobs handling:
Already-occurred data/side effects:
Binary rollback required?:
Are schemas and data compatible?:
Compensation or data recovery needed?:
Post-action dashboards/alerts:
Stakeholder communication plan:
Stability criteria to close incident:
Lessons, extra tests, and action owners:
~~~

### 19.4. Flag lifecycle log

~~~text
Flag:
Owner:
Created date:
Purpose still active? Yes/No:
Current % / cohort ON:
Reached 100% / experiment ended?:
Risks of deletion:
Client/server code still referencing it:
Docs/metrics/tests to retain:
Legacy-path removal plan:
Cleanup issue and deadline:
Execution date:
Post-cleanup verification results:
~~~

### 19.5. GO / PAUSE / STOP decision record

~~~text
Rollout milestone:
Version and data window:
Eligible / Assigned / Exposed:
How comparable ON/OFF groups are:
Error rates and latency:
Incidents / guardrails:
Outcomes and qualitative feedback:
Sufficient data? Sample limitations:
Dependency / backend / shared-data impact:
Decision: GO / PAUSE / STOP:
Rationale and remaining uncertainty:
Actions, owner, next review time:
If rolled back: verification and additional recovery:
~~~

Templates are **learning and operational aids**, not mandatory Scrum artifacts or rigid corporate forms. What matters is the team's ability to **act on the information when needed**.

## 20. Controlled Release Checklist

**Before deploying and enabling:**

- [ ] User problem and release goal are clearly articulated.
- [ ] Code deployment is distinguished from enabling features for users.
- [ ] Blast radius evaluated across users, data, infrastructure, and side effects.
- [ ] Security, access control, and data invariants protected independently of flags.
- [ ] Both ON and OFF branches tested per risk; fallback is not neglected.
- [ ] Database/API/workers maintain needed compatibility while versions coexist.
- [ ] No known critical unacceptable bugs even at 1% user exposure.
- [ ] Flag has key, owner, safe default, targeting rules, and review deadline.
- [ ] Sticky assignment fits user/tenant unit and shared data.
- [ ] Operators know what happens when flag config is unreachable.

**During rollout:**

- [ ] Each stage has clear purpose, scope, and expansion criteria.
- [ ] Eligible, assigned, and exposed counts are separated in metrics.
- [ ] Data/permission guardrails and error/latency metrics are observable.
- [ ] User outcomes measured with transparent hypotheses and data limits.
- [ ] GO, PAUSE, STOP thresholds defined upfront with clear decision authority.
- [ ] Observation time suffices for traffic, business cycles, and real risks.
- [ ] Canary is not treated as a causal A/B experiment without valid design.
- [ ] Signs of harm trigger urgent response rather than waiting for rollout milestones.
- [ ] Support, on-call, and relevant stakeholders know which cohort sees what.
- [ ] Decisions to expand/hold/disable are recorded with data and uncertainty.

**Recovery and lifecycle:**

- [ ] Runbook exists for narrowing/disabling flags, with known propagation delay.
- [ ] Flag disablement verified across clients, services, and workers.
- [ ] In-flight jobs, sent emails/SMS, and written records accounted for separately.
- [ ] Disabling a flag is not equated with binary rollback or database recovery.
- [ ] Migrations have expand–migrate–contract or compatible transition plans.
- [ ] Temporary flags have owners and cleanup deadlines; legacy branches deleted when ready.
- [ ] Critical behavioral tests remain intact when removing feature flags.
- [ ] Team reviews incident causes and improves release readiness.
- [ ] Release success is judged by **quality, delivery capability, and user value**, not just % rolled out.

**Conclusion:** **Controlled releases** let teams deliver changes across observable scopes, learn from real data, and shrink blast radius when assumptions fail. **Feature flags** decouple deploy from exposure, yet value only emerges when paired with **consistent cohorts, guardrails, testing, monitoring, rollback, and cleanup lifecycles**. Irreversible effects—corrupted data, broken permissions, sent notifications—require dedicated safeguards. Connecting this practice with the Product Goal, backlog, Definition of Done, Scrum, Kanban, and XP enables teams to **deliver software early, gather continuous feedback, and scale usage responsibly without sacrificing quality**.
