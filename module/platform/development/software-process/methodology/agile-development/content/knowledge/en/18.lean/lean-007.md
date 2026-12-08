# Building Quality In Throughout the Development Process

> **Focus:** In Lean, quality is not something "bolted on" via an end-of-project testing phase. **Built-in quality** means clarifying what right looks like, preventing defects at the source when possible, detecting deviations early, fixing root causes, and preserving the capability to produce reliable software at every step. Testing, reviews, and operations remain vital, yet should not be turned into the sole place accountable for quality.

## 1. Learning objectives

After this lesson, you can:

1. Explain why **early detection, defect prevention, and process improvement** are central to quality in Lean thinking.
2. Distinguish **building quality in at the source** from **end-gate quality inspection**, and understand why both early verification and post-release verification are needed.
3. Connect **Jidoka, Andon, Poka-yoke, Kaizen, batch-size reduction, and WIP reduction** to software development activities.
4. Translate user needs into mutually verifiable **user stories, acceptance criteria, test examples, and Definition of Done**.
5. Apply **TDD/ATDD when fitting, reviews, continuous integration, automated testing, and safety controls** to prevent defects from propagating downstream.
6. Handle deviations detected in workflow or production without hiding status or lowering quality standards just to meet deadlines.
7. Design a balanced set of metrics across **quality, workflow, recovery capability, and user value**.
8. Analyze a learning-progress save bug scenario and propose an improvement cycle with hypothesis, evidence, actions, and observable results.

## 2. The problem: why is "testing thoroughly at the end of the project" insufficient?

Suppose a team develops an online learning platform. Over three weeks, Developers build enrollment, lesson opening, and progress saving. Pieces are written separately and wait until period end for integration.

During full-system testing, the team discovers:

- The UI shows **"Saved"** before the progress service confirms success.
- The API rejects certain mobile inputs, yet the UI shows no error.
- When learners tap repeatedly after a connection drop, older state sometimes overwrites newer state.
- The Product Owner's acceptance criteria never specified offline behavior.

By now, the defect does not sit inside one isolated function. It spans UI, API, data, business rules, and testing layers. The team must recover context, reproduce the bug, edit multiple places, wait for environments, and rerun tests. Rework causes other features to pile up at the end.

Lean thinking asks a different question:

> "What conditions allowed this deviation to pass through multiple steps, and how can we detect or prevent it **earlier, closer to its source**?"

Examples:

- Clarifying connection-drop cases **before coding** aligns the whole team on right behavior.
- Writing tests for unconfirmed save states **while designing the API** catches logic bugs early.
- Running CI after each small change exposes regressions quickly.
- Integrating end-to-end flows in small slices avoids piling risk at period end.
- Observing post-release errors catches unforeseen cases and improves prevention.

This is a **change in how quality is created**, not merely increasing test-case counts or shifting extra burden onto QA.

## 3. What does "built-in quality" mean?

### 3.1. Quality is a property of both product and creation process

For software, quality can encompass:

| Perspective | Question | Example |
|---|---|---|
| **Fits real need** | Does it solve a genuine user problem? | Learners resume previous lessons instead of redoing them |
| **Functional correctness** | Does behavior satisfy rules and edge cases? | Show saved only after valid confirmation |
| **Safety, security** | Does it prevent unauthorized access, data leaks, and harmful actions? | Block other accounts from reading a user's progress |
| **Reliability** | Does the system behave properly when services or networks fail? | Connection loss never generates fake success messages |
| **Performance and accessibility** | Is it usable on target devices and conditions? | Lessons open smoothly on mobile/weak networks within agreed thresholds |
| **Operability** | Can incidents be detected, diagnosed, and resolved sensibly? | Track save-failure rates without logging sensitive data |
| **Maintainability** | Can it change safely when new feedback arrives? | Regression tests and design let sync rules change with low risk |

Quality is not just "zero bugs." A product can have **zero bugs against specs** yet create no value if specs solved the wrong problem.

### 3.2. Quality assurance is not just the QA department

A useful distinction:

- **Quality assurance:** building capability and methods so work achieves quality consistently.
- **Quality control:** inspecting outputs to detect non-conformance against requirements or standards.
- **Built-in quality:** embedding prevention, detection, and feedback across **the entire product creation stream** rather than checking outputs only at the end.

This does not mean QA, Testers, or security specialists are unnecessary. They contribute hugely via test design, risk discovery, verification strategies, and knowledge sharing.

**Core idea:** everyone involved in the Increment shares responsibility for quality; accountability should not be pushed onto a "final test gate."

### 3.3. Where is "the source"?

A deviation's source can lie in:

- **Requirements:** misunderstanding what users try to do.
- **Design:** API protocol failing to define failure states.
- **Code:** missing error-handling or concurrency branches.
- **Data:** inconsistent constraints or write patterns.
- **Process:** integration environments prepared only at Sprint end.
- **Operations:** lacking signals to see save failures in release.

Building quality at the source requires finding **the earliest reasonable point to prevent or detect**. Not every bug can be foreseen on day one; hence multiple defense layers and post-release learning remain vital.

## 4. Foundational Lean ideas related to quality

### 4.1. Jidoka — stop and address abnormalities when they appear

In Lean / the Toyota Production System, **Jidoka** is often interpreted as automation capable of detecting abnormalities and stopping defects from passing downstream. Applied to software, it is an **analogy for organizing feedback and handling deviations**, not a demand to shut down every server or halt every programmer whenever a test fails.

Software examples:

- CI pipeline blocks merging or releasing when critical tests fail.
- An API contract check catches incompatibility before integrating changes.
- Monitoring alerts on error spikes and triggers incident channels.
- Developers pause pulling new work to fix a bug blocking Increment delivery.

The lesson to take: **never let defective product keep moving through the process while everyone reports status as "fine."**

### 4.2. Andon — making deviations visible

In Lean, **Andon** centers on signaling abnormal conditions visibly so the right people can respond. In software, this can look like:

- CI displaying a red build and failure cause.
- Work boards highlighting blocked PBIs and wait durations.
- Dashboards alerting on rising progress-save errors post-deploy.
- A concrete notice in an incident channel rather than a private message to one individual.

Effective Andon is not about having many alerts, but **clear, reliable signals with clear owners and responses**. Noisy alerts owned by nobody become waste themselves.

### 4.3. Poka-yoke — designing to make mistakes harder

**Poka-yoke** is designing mechanisms that prevent mistakes or make them easy to detect. Examples:

| Likely mistake | Illustrative preventive design |
|---|---|
| Entering invalid progress values | Types, input constraints, and validation at API boundaries |
| User double-clicking save causing duplicate writes | Idempotent or safe repeated-action design when business rules allow |
| Production config pointing to test environment | Typed/sourced config checks, least privilege, pre-release verification |
| Accidentally committing secret keys to repo | Secret scanning, secret management, access controls |
| Forgetting error-case tests | Acceptance criteria templates prompting key failure scenarios |

These mechanisms **lower error probability**, without justifying claims of absolute safety. They must be designed around real threats and behaviors.

### 4.4. Kaizen — continuous improvement from real issues

**Kaizen** emphasizes iterative improvement from reality. When a bug occurs:

1. Clarify **impact** and protect users.
2. Restore or fix broken behavior appropriately.
3. Investigate **systemic causes** and conditions letting the bug escape.
4. Add useful prevention/detection mechanisms.
5. Measure whether the change cuts similar errors without side effects.

Not every minor bug needs a long meeting. For serious or recurring errors, **blameless postmortems** yield far better improvements than merely asking "Who wrote this code?"

### 4.5. Reducing batch size and WIP

Building a large feature chunk for weeks before integrating lets deviations pile up. **Small vertical slices** spanning UI, backend, data, and tests earn feedback sooner.

Combined with **Work in Progress (WIP) limits**, teams prioritize finishing active work rather than opening more features while reviews and tests back up. Value comes from complete Increments, not the count of "in progress" items.

## 5. Viewing quality through the value stream, not just job titles

An illustrative workflow:

~~~mermaid
flowchart TD
    A["User problem / Product Goal"] --> B["Clarify examples and risks"]
    B --> C["Small PBI, clear acceptance criteria"]
    C --> D["Design + early tests + code"]
    D --> E["Review and CI"]
    E --> F{"Meets DoD and needed checks?"}
    F -->|"No"| G["Clarify, fix root cause, rerun checks"]
    G --> D
    F -->|"Yes"| H["Integrated Increment"]
    H --> I["Controlled release + observation"]
    I --> J["Product feedback, errors, outcomes"]
    J --> A
~~~

Notice the **short fix loops**. When a defect surfaces right after a small change, the team usually remembers context and fixes fast. When found weeks later, investigation costs and blast radius grow.

### 5.1. Quality must cross boundaries

| Step | Common risks | Ways to build quality in right there |
|---|---|---|
| Product discovery | Building to spec yet missing user need | Interviews, observation, testable hypotheses |
| PBI refinement | Participants interpret things differently | Business examples, acceptance criteria, Three Amigos |
| Design | Missing error, security, or ops cases | Risk-based threat modeling, key design reviews, contract tests |
| Coding | Wrong conditions, regressions, bad concurrency | Right-level tests, TDD, pair programming, reviews |
| Integration | Parts work alone yet fail together | CI, integration tests, failure observability |
| Release prep | Unclear failure behavior, no recovery plan | DoD, deployment checks, risk-tiered rollout/rollback |
| Live use | Real conditions differ from test assumptions | Telemetry, user feedback, incident response, postmortems |

Seven departments or seven sign-off gates are unnecessary. What is needed is **timely info and verification**, with shared quality responsibility throughout.

### 5.2. Distinguishing prevention from detection

**Prevention:** e.g., designing the API to return "saved" only after valid confirmation, avoiding fake success states.

**Detection:** e.g., automated tests verifying that when the backend returns an error, the UI shows the matching notice.

The two complement each other. A well-designed API can still be coded wrong; a strong test suite cannot simulate every real user situation.

## 6. Clarifying quality before starting to code

### 6.1. Start from user outcomes

Example Product Goal:

> "Learners can resume lessons without losing progress when switching devices or hitting network drops under supported product conditions."

If the team just writes "Build progress-saving API," they might build an API returning HTTP 200 without solving the learner's key behavior.

A helpful user story:

> **As** a learner in the middle of a lesson, **I want** to know whether my progress saved successfully **so that** I can continue studying without misreading state or losing effort.

User stories are a usable Agile practice, **not a mandatory format for every PBI in Scrum**.

### 6.2. Three Amigos: aligning on what is right

A brief conversation can bring three perspectives:

- **Business/product:** which cases create value, what outcome do learners need?
- **Development/design:** how to persist state, what protocols and technical failures can occur?
- **Testing/quality:** which examples distinguish right from wrong?

**Three Amigos** names a collaboration practice, not three mandatory Scrum roles or events. Participants can be Developers with varied specialties alongside the Product Owner or relevant experts.

### 6.3. Acceptance criteria in Gherkin examples

~~~gherkin
Feature: Reliable learning progress saving

Scenario: Service confirms successful save
  Given the learner is logged in and studying an authorized lesson
  When the system confirms new progress was saved
  Then the UI informs the learner that progress is saved
  And progress can be read back per product rules

Scenario: Save fails due to lost connection
  Given the learner has changes awaiting save confirmation
  When the save request receives no success confirmation
  Then the UI does not falsely report saving completed
  And provides status alongside suitable next-step guidance

Scenario: Learner triggers repeated save requests
  Given a save action is resent due to network glitches
  When the service processes equivalent requests
  Then progress neither regresses nor duplicates against sync rules
  And response status stays consistent with processed outcome

Scenario: Another learner attempts to read progress
  Given a user lacks authorization for the progress data
  When that user requests another account's progress
  Then the system discloses no unauthorized learning data
  And handles the request per applicable security policy
~~~

These are **illustrative scenarios**, not defining exact retry policies, conflict sync, or identity schemas of a real product. For security rules, involve specialists to verify logic and contextual testing.

### 6.4. Add edge cases before they turn into bugs

A scenario table helps:

| Condition | Desired behavior | What to verify |
|---|---|---|
| Stable network, service saves successfully | Show saved after confirmation | Read-back matches saved data |
| Connection drops before confirmation | No fake success message | Learner sees right status and recovery guidance |
| Repeated requests sent | No harmful action or state regression | Idempotency/retry rules and consistency |
| Writes from two devices | Handled per defined conflict policy | No silent unintended overwrites |
| Account access expired | Reject invalid operations | No data leak or access bypass |
| Saved on server yet UI response lost | No unfounded confirmation | Status refresh and result query behavior |

Lean thinking brings **defects and uncertainty into the light early**. Hundreds of acceptance criteria upfront are unnecessary; select cases carrying the biggest risk and value, then refine as needed.

## 7. Definition of Done: quality not silently negotiated away

In Scrum, the **Definition of Done (DoD)** is the commitment for the **Increment**, formally describing the state of the Increment when it meets required quality standards. Once a Product Backlog Item meets DoD, an Increment is born.

If a PBI has not met DoD, it **is not part of a completed Increment** and should not be released or presented at Sprint Review as Done. Unfinished work returns to the Product Backlog for reconsideration.

### 7.1. Distinguishing acceptance criteria and DoD

| Aspect | Acceptance criteria | Definition of Done |
|---|---|---|
| Scope | One specific PBI | Shared quality standard of the Increment |
| Example | "Do not show saved before confirmation" | "Code integrated and relevant tests pass" |
| Purpose | Confirm desired business behavior | Create shared understanding of completion and quality |
| In Scrum | Helpful description tool, not a formal artifact | Formal commitment of the Increment |

Passing acceptance criteria while integration tests fail **is not Done**. Conversely, green CI with wrong business behavior failing acceptance criteria is **not an Increment meeting the need** either.

### 7.2. Illustrative DoD for a learning platform

- PBI behavior verified against agreed acceptance criteria.
- Appropriate automated tests and relevant integration tests pass.
- Changes integrated and compatible with prior Increments.
- Applicable security, access-control, data, and quality controls met.
- Key failure cases behave safely and remain observable.
- Operational docs, configs, and recovery plans updated if affected by changes.

This is a **contextual example**, not a universal mandatory DoD dictated by Scrum. If the organization has applicable standards, the Scrum Team must meet them as a minimum; if multiple Scrum Teams share a product, they must share a single DoD.

### 7.3. Protecting quality near deadlines

If the Sprint is ending and a key PBI has not met DoD:

1. Make what is finished and unfinished transparent.
2. Check impact on the Sprint Goal.
3. Developers negotiate scope with the Product Owner as needed.
4. Prioritize fixing bugs, testing, and integrating the core slice.
5. Return unfinished portions to the Product Backlog for proper ordering.

Never cite "need velocity," "promised a demo," or "only one red test left" to falsely mark Done. **Cutting scope or renegotiating expectations differs from cutting mandatory quality standards.**

## 8. XP engineering: bringing quality feedback to every small change

**Extreme Programming (XP)** offers technical practices fitting Lean built-in quality well: TDD, pair programming, continuous integration, refactoring, and incremental development. No single engineering practice replaces understanding user needs, yet they compress **bug creation → detection → fix** time.

### 8.1. Test-Driven Development (TDD)

The **Red → Green → Refactor** cycle:

1. **Red:** write a small test describing desired behavior, confirming it fails because the behavior does not yet exist.
2. **Green:** write the minimum code needed to pass the test.
3. **Refactor:** improve code structure while preserving behavior and keeping the suite green.

Example for save confirmation behavior:

~~~text
RED:
  Test: when repository reports save failure,
        service must not return SAVE_CONFIRMED.

GREEN:
  Write logic returning SAVE_CONFIRMED only on valid confirmation.
  On failure, return failed or indeterminate status
  per agreed API contract.

REFACTOR:
  Separate repository result handling from response formatting.
  Rerun test suite to guard behavior.

CONTINUE:
  Add scenarios for duplicate sends, lost responses, access rights, race conditions
  matching risk level and supported scope.
~~~

**TDD does not guarantee bug-free code.** Tests can omit cases, encode wrong expectations, or over-test implementation details. Therefore, other test levels and live feedback remain necessary.

### 8.2. Acceptance Test-Driven Development (ATDD)

**ATDD** places business/user acceptance examples at the start. Product Owner, Developers, Testers, and domain experts clarify critical scenarios together; acceptance tests can be automated where fitting.

Distinction:

- TDD typically focuses on **design and small code behavior**.
- ATDD clarifies **business outcomes and acceptance criteria**.
- Both complement one another rather than acting as opposing camps.

### 8.3. Pair programming and early reviews

Pair programming lets two people reason through solutions together, catch misunderstandings, and share knowledge while writing code. Reviewing small changes also surfaces risks before they spread.

Do not turn code review into a place where reviewers **bear sole responsibility for quality**. Authors still must test and understand impacts; reviews add another perspective, not a replacement for other steps.

### 8.4. Refactoring preserves changeability

Hard-to-read code with tangled dependencies makes every requirement change risk regressions. **Refactoring** improves internal structure without intentionally altering external behavior, typically backed by tests.

For instance, when progress-saving rules appear across several places, the team can centralize confirmation-state handling behind a clear boundary, reducing the risk of one place saying "saved" while another says "pending."

Do not treat "refactoring for beauty" as an end in itself; weigh risk, maintenance gain, and movement toward product goals.

## 9. Continuous Integration: immediate feedback when changes integrate

**Continuous Integration (CI)** is integrating changes frequently into the shared codebase and using appropriate automated checks to catch issues early.

In a healthy integration system, checks do not merely report **"ran,"** they must validate meaningful product behaviors and risks.

### 9.1. Complementary verification layers

| Check level | Question | Example |
|---|---|---|
| Static checks / lint / type checks | Are there easily caught mistakes before running? | Type errors, coding rules, secrets accidentally committed |
| Unit tests | Does a small rule hold in defined cases? | Confirm "saved" only after success result |
| Component/service tests | Does a service boundary honor contracts and errors? | Save-progress API returns meaningful statuses |
| Contract/integration tests | Do components collaborate cleanly across boundaries? | UI–API–repository; external service contracts |
| Selective end-to-end tests | Do critical journeys work from user view? | Login → open lesson → save → reopen |
| Risk-based security/performance checks | Are there notable vulnerabilities or regressions? | Access control, save latency, load limits |
| Post-deploy checks | Does software run reliably in production? | Monitor error rates and lesson completions |

Not every test must run on every commit if cost is prohibitive. You can structure **fast feedback first, deeper checks when appropriate**, while keeping pre-integration and pre-release criteria explicit.

### 9.2. Illustrative CI pipeline

~~~yaml
# Illustrative YAML pseudocode, independent of any specific CI platform.
pipeline:
  on_change:
    - compile_and_static_checks
    - unit_tests
    - component_tests
    - secret_and_dependency_checks_if_configured
  before_integration:
    - critical_contract_and_integration_tests
    - required_review_and_quality_policy
  before_release:
    - product_risk_based_checks
    - operational_readiness
    - rollback_or_recovery_plan_when_needed
  after_release:
    - observe_error_rate_latency_and_product_outcomes
    - respond_and_roll_back_when_thresholds_require
~~~

There is no single test suite or threshold for all teams. Real pipelines must reflect product risk, regulations, and technical capability.

### 9.3. What to do when CI goes red?

1. **Identify the cause:** code bug, environment, test data, infrastructure, or flaky test?
2. **Contain impact:** do not merge unverified changes where reliable results are expected.
3. **Coordinate resolution:** people able to fix collaborate to restore reliable checks.
4. **Fix the root cause:** add tests or stabilize environments as needed rather than blindly rerunning.
5. **Track repeats:** if a test flakes regularly, prioritize fixing it; never silently disable important tests.

**Not every CI failure needs to "halt the whole company."** Response proportional to impact and policy is right, yet failures must stay visible and be handled responsibly.

## 10. Shifting quality from an "end gate" to multiple feedback loops

### 10.1. Shift-left: detect early when possible

*Shift-left* refers to bringing quality thinking and verification earlier:

- Discuss acceptance criteria when refining PBIs.
- Inspect security risks during design decisions.
- Build tests, code, and integrations in small slices.
- Prepare environments or API contracts before dependencies become blockers.

**Shift-left does not mean QA must test everything early at any cost.** It means placing the right feedback type at the earliest useful point.

### 10.2. Shift-right: keep learning from production

Some issues only appear under real conditions: rare device quirks, heavy traffic, flaky networks, messy historical data, or unexpected user workflows.

Measures can include:

- Monitoring error signals, latency, and task completion rates.
- Releasing in small waves, bounding trial groups where suitable.
- Using feature flags with clear management and removal strategies.
- Having rollback, recovery, or kill-switch procedures when needed.
- Structured intake of customer support and product feedback.

**Post-release observation does not replace pre-release testing.** Both directions combine to learn and protect users.

### 10.3. When a severe production defect occurs

For example, the system loses learner progress:

- **Prioritize protecting users and data** proportional to severity.
- Trigger policy-defined response, identify owners, and communicate clearly.
- Isolate impact, pause related rollouts, or roll back when needed and feasible.
- Verify fix/recovery with evidence, not merely because logs say "deployed."
- Conduct systemic postmortem: why did it escape, what signals were missed, what prevention is worth investing in?

Jidoka thinking applies here in the sense of **not letting known defects keep spreading**, rather than blindly shutting down every service if doing so causes worse harm.

## 11. Integrating Lean with Scrum and Kanban

### 11.1. Scrum: DoD protects the Increment, Sprint Goal preserves focus

Scrum rests on **transparency, inspection, and adaptation**. Regarding quality:

- **Product Goal** keeps the team anchored on real value to create.
- **Sprint Goal** keeps focus when new info emerges.
- **Increment + DoD** creates a shared standard for genuinely finished product.
- **Daily Scrum** lets Developers check progress and adapt plans.
- **Sprint Review** inspects Increment and product context with stakeholders.
- **Sprint Retrospective** improves quality and effectiveness of ways of working.

During a Sprint, **quality cannot drop**; Developers can negotiate scope with the Product Owner as understanding grows, provided the Sprint Goal is not endangered. Never equate "Scrum has timeboxes" with "marking unfinished items Done."

### 11.2. Kanban: managing workflow and exposing issues early

If PBIs sit waiting days for review and testing, even skilled coders struggle to get Increments to users.

Kanban helps by:

- Clearly defining **workflow**, start, and finish points.
- **Controlling WIP** to curb starting unfinished work.
- Making **blocked items**, work item age, and queues visible.
- Using **throughput, cycle time, WIP, and work item age** to evaluate improvements.
- Trying appropriate pull policies, prioritizing finishing open work over opening new tickets.

Do not assume cutting WIP guarantees throughput will rise; measure reality alongside quality and outcomes.

### 11.3. XP: technical practices supporting quality at the source

XP complements via **TDD, CI, refactoring, pair programming, and automated tests**. Practical pairing can look like:

| Problem | Lean asks | Scrum/Kanban/XP support |
|---|---|---|
| Bugs appear only at Sprint end | Why does feedback arrive so late? | Small PBIs, early testing, CI, sensible WIP |
| Nobody knows what "Done" means | Where is the quality standard? | DoD, acceptance criteria, transparent status |
| Review and QA overloaded | Where is the system creating queues? | Kanban WIP limits, skill sharing, pairing |
| Users still struggle despite green tests | Are we building the wrong thing? | Product Goal, Sprint Review, feedback, experiments |
| Regression bugs repeat | Where can they be prevented at source? | TDD where fitting, refactoring, contract tests, postmortems |

This is not a rigid recipe forcing every practice onto every project. What matters is picking mechanisms that **detect deviations early and cut rework costs** aligned with real risks.

## 12. End-to-end scenario: fixing progress-save bugs with built-in quality

### 12.1. Context and signals

An online learning platform has the Product Goal:

> "Learners can complete their first lesson and resume studying without losing progress under supported conditions."

Users report that on weak networks, the app sometimes says saved yet reloading the lesson shows no progress. Support encounters many hard-to-reproduce tickets.

The team checks permitted data, logs, and reproduction steps. They observe:

1. Frontend displays success as soon as the request fires, **without awaiting save confirmation**.
2. API can return transient errors, yet failure states lack clear distinction.
3. Current tests cover only happy paths on stable networks.
4. PBIs had been marked Done once coding finished, even though weak-network testing was outside criteria.

This is a **behavior, process, and quality-transparency** problem, not merely a bug in one function.

### 12.2. Clarifying right states with Product Owner and Testers

The team discusses:

- When is there proof of successful saving?
- What status should learners see while waiting?
- On connection loss, what retry behavior is allowed?
- With actions from two devices, what is the conflict rule?
- Which data or statuses must never leak to other users?

These then become acceptance criteria, tests, and applicable quality items in DoD.

### 12.3. Cutting a small vertical slice

Instead of building a massive offline sync engine all at once, the team picks a slice:

> "For one lesson and one device in the chosen scope, the UI confirms saved only when the service returns a valid result; on failure, learners see accurate status and can act per policy."

This slice traverses **UI → API → data storage → testing → observability**. It does not solve every multi-device or prolonged-offline scenario yet, yet integrates and verifies a vital behavior.

### 12.4. Using multiple layers to build quality in

| Layer | Action | Verification evidence |
|---|---|---|
| Business clarification | Align on "saving," "confirmed," and "failed" states | Acceptance criteria reviewed with examples |
| Design | Decouple confirmation state from button-click event | Fitting API response contract |
| Unit/component | Test success and failure result branches | Automated tests red before fix, green after if using TDD |
| Integration | Check UI–API–repository on simulated unstable networks | Zero fake success notices in chosen scenarios |
| Review | Check state handling, concurrency risks, access rights | Comments and decisions resolved |
| CI | Run tests regularly on integration | Required build and checks pass |
| DoD | Verify slice quality | Integrated Increment meets standard |
| Production | Monitor save errors and user feedback | Data available to decide scaling or further fixes |

### 12.5. Stopping defects from spreading instead of pushing past gates

Suppose an integration test catches the UI still flashing saved before backend confirmation. The team:

1. **Does not move the PBI to Done**.
2. Explicitly records the failing case on the board and CI output.
3. Developers collaborate to resolve it, avoiding opening more PBIs while WIP is high.
4. Fix the root cause, rerun tests, and review affected parts.
5. Create the completed Increment only once the slice meets DoD.

This applies **Jidoka/Andon** spirit in software work: error signals become visible and are resolved near their source rather than pushed downstream.

### 12.6. Controlled release and observation

Suppose the team rolls out to a suitable trial group with save-error tracking and recovery ready. They observe:

- Rate of unconfirmed save attempts.
- Rate of users seeing error status yet unable to keep studying.
- Verified progress-loss reports.
- Rate of learners resuming or finishing the first lesson.
- Save latency and newly emerging bugs post-change.

**Hypothetical illustrative metrics** to practice reading data:

| Indicator | Before change | After change | What else to verify |
|---|---:|---:|---|
| Verified progress-loss reports in window | 18 | 5 | Were user volume and observation duration comparable? |
| Measured failed save-action rate | 4.0% | 1.5% | Did event definitions and segments stay constant? |
| 7-day first-lesson completion rate | 27% | 29% | Did content, campaigns, or devices shift concurrently? |

These numbers **do not prove causality** and are not benchmarks. Fewer reported bugs can come from fewer users, altered tracking, or undetected bugs. Check denominators, tracking coverage, and confounders.

### 12.7. Improving after fixing the defect

In Sprint Retrospective or an appropriate postmortem, the team asks:

> "Why did an unconfirmed save state still reach the trial environment, and what minimal mechanism helps prevent similar defects from recurring?"

Improvement hypotheses:

- Include **success–failure–unknown outcome** scenarios during PBI refinement for data operations.
- Add contract/CI tests catching inconsistent responses.
- Integrate slices early across UI and API.
- Clarify Definition of Done for changes affecting user data.

Do not blindly require every PBI across the whole product to list dozens of error cases. Pick **mechanisms matching risk level**, then monitor actual cost and benefit.

## 13. Measuring quality without turning metrics into ends in themselves

A team measuring only **bugs found** may incentivize logging trivial bugs while ignoring major issues. Measuring only **test pass rate** can encourage deleting or skipping hard tests. Measuring only **throughput** can prompt splitting tiny tickets or prematurely calling Done.

Examine a balanced set of signals:

| Signal group | Example | Question to ask | Limitation |
|---|---|---|---|
| **Prevention** | Share of PBIs with critical failure cases clarified early | Is the team preventing misunderstandings before coding? | More cases are not automatically better |
| **Technical feedback** | Time from commit to CI result, recurring test failures | Are checks fast, reliable, and useful? | Green CI does not guarantee right user need |
| **Post-release quality** | Critical bugs, regressions, data-affecting bugs | Are bugs escaping to users? | Bug counts depend on usage volume and detection |
| **Recovery capability** | Time to detect, restore, or isolate incidents | When bugs happen, does the team respond well? | Must stratify by severity, not just one average |
| **Workflow** | WIP, cycle time, throughput, work item age | Is quality piling up at one stage? | Does not measure user value on its own |
| **Product value** | Learners finish lessons, keep progress, feedback | Does the product solve the problem? | Outcomes are influenced by many variables |
| **Team health** | Rework rate, review wait time, overtime pressure | Is the way quality is built sustainable? | Requires context and qualitative input |

### 13.1. Simple useful calculations

**Save-action error rate** under consistent measurement:

\[
\text{Save error rate} =
\frac{\text{Save actions failing per definition}}
{\text{Total eligible observed save actions}}
\times 100\%.
\]

**Meaningful bug-fix time** should measure between an agreed start and end—for example, from incident confirmation to behavior restoration—rather than mixing intake delays with code-fix times when measurement purposes differ.

**Defect rework rate** can count items reopened due to wrong behavior divided by total items of that type in a period. Yet distinguish **rework from bugs** from **intentional solution pivots after user feedback**—reasonable learning is not necessarily waste.

### 13.2. Metrics should inform decisions

Example:

> "Over the last three Sprints, PBIs waiting long for integration rose and regressions caught at Sprint end increased. The team will try lowering WIP and integrating main-flow tests earlier. We will review cycle time, work item age, defects, and DoD attainment, not just Done ticket counts."

This is **an improvement hypothesis**. If indicators fail to improve, the team must adjust the approach rather than forcing metrics to validate the initial guess.

## 14. Quality is also an organizational and collaboration issue

### 14.1. Who is accountable?

In Scrum, the **Scrum Team** is accountable for creating a valuable, useful Increment. **Developers** are accountable for instilling quality by adhering to DoD, planning, adapting work, and holding one another professionally accountable. The **Product Owner** maximizes value and clarifies the Product Backlog; the **Scrum Master** supports Scrum Team effectiveness and Scrum adoption.

Job titles like QA, Tester, SRE, Security Engineer, or UX Designer do not by themselves dictate whether someone is among Developers; that depends on whether they are Scrum Team members co-creating the Increment or external specialists invited to assist.

**Quality is shared, yet does not mean everyone does everything.** Clarify who provides specialty expertise and which approvals are mandatory under organizational policies.

### 14.2. Do not turn quality processes into new queues

A process requiring three signatures for every tiny change creates huge waits without commensurate quality gains. Conversely, skipping needed reviews on access-control changes invites severe risk.

Tier by **risk and impact**:

- Small, reversible changes: proportional checks and reviews.
- Business behavior changes: relevant acceptance criteria and regression tests.
- Data, auth, financial, or safety changes: appropriate verification, consultation, and approvals per policy.
- Cross-team architectural changes: contract checks, migration and ops plans, compatibility evidence.

**Lean seeks to reduce waste**, never permitting dropping essential controls merely because they take time.

### 14.3. Direct communication and just-enough trace

When disagreement arises over what "saved" means, a brief conversation with concrete examples clears misunderstandings fast. Then record **decisions, acceptance criteria, tests, and risks** where others can find them.

Neither trap all knowledge in private chats nor force long minutes for every minor choice. Aim for **the right info, at the right time, sufficient to build and verify**.

## 15. Common misconceptions

| Misconception | Why it falls short | Correction |
|---|---|---|
| "Quality is QA's job." | Defects in requirements, design, code, and ops arise before QA tests | Clarify and verify collaboratively across the whole stream |
| "More test cases always mean higher quality." | Can be redundant, brittle, slow, and miss real risks | Prioritize critical scenarios, maintainability, and layered feedback |
| "Green CI means users will be happy." | Code can pass tests yet miss user needs | Observe outcomes and product feedback |
| "No post-release checks needed once shifted left." | Production differs from test environments | Pair pre-checks with post-release observability/recovery |
| "Jidoka means halting all work if one test fails." | Over-mechanical application can cause harm | Expose and handle deviations by risk level without spreading bugs |
| "Poka-yoke eliminates all possibility of error." | Preventive mechanisms still have limits | Use defense in depth and continue verifying |
| "To hit deadlines, lower Definition of Done." | Destroys Done meaning and pushes risk onto users | Negotiate scope/dates; protect quality standards |
| "Longer code reviews are always safer." | Creates bottlenecks and overloaded reviewers | Review by risk, small changes, tests, and suitable automation |
| "Cutting WIP always raises throughput." | Too-low limits or missing skills can slow things | Experiment, watch cycle time, throughput, and quality |
| "Production bugs prove weak programmers." | Encourages hiding issues and ignores system conditions | Blameless postmortems; fix root causes and controls |
| "Refactoring builds no features so it is waste." | Tech debt can breed bugs and block changes | Assess risk, benefit, and maintainability |
| "Every bug must be fixed immediately regardless of impact." | Drives erratic priority thrashing | Triage severity against goals and obligations |
| "Many dashboards equal transparency." | Data may use wrong definitions or spark no action | Use metrics tied to clear questions and decisions |
| "At Sprint end, untested PBIs still count as Done." | Violates DoD and Increment transparency | Mark unfinished, revisit in Product Backlog |

## 16. Built-in quality practice checklist

### Before starting a PBI

1. **Value:** which Product Goal or key risk does the item serve?
2. **Users:** are normal usage and key failure scenarios clear?
3. **Examples:** do Product Owner, Developers, and Testers agree on verifiable behavior?
4. **Risks:** does it touch data, access, safety, performance, or ops?
5. **Scope:** can it split into a small vertical slice integrated and verified early?

### During development

6. **Testing at source:** what logic can be prevented or caught early via tests/design?
7. **Integration:** are changes integrated and checked frequently?
8. **Review:** is there fitting feedback on behavior, design, and risk?
9. **Workflow:** are WIP and blockers visible, and does the team prioritize finishing?
10. **Deviations:** are red builds, failing tests, or anomalies handled per policy?
11. **DoD:** is everyone applying the same definition of completion?

### Before and after release

12. **Increment:** is the deliverable integrated and meeting mandatory standards?
13. **Scope and plans:** if unmet, do we reduce scope instead of hiding bugs?
14. **Operations:** are monitoring, alerting, recovery, or rollback matched to risk?
15. **Feedback:** which user outcomes need measuring, and when will enough data exist?
16. **Learning:** when bugs happen, does the team fix systemic causes, not just symptoms?
17. **Improvement:** is one right-sized change and review checkpoint defined?

Checklists are **question-prompting tools**, not mandatory signature forms for every PBI. Control rigor must match risk level.

## 17. Applied exercises

### Exercise 1 — Finding earlier places to build quality in

A team builds a payment feature. The Product Owner only says "Never double-charge," Developers code API and UI independently, and Testers receive the integrated build only at Sprint end. Network glitches cause buyers to click again and create duplicate transactions.

**Task:** create a table of at least four points in the workflow that could prevent or detect the bug earlier: requirements, design, code, integration, release. State who participates and verification evidence per point.

**Hint:** business examples of repeated clicks; idempotency policy where fitting; contract/integration tests; unconfirmed payment state; duplicate-transaction monitoring.

### Exercise 2 — Distinguishing acceptance criteria and Definition of Done

PBI: "Learners can resend the account activation email."

**Task:**

1. Write three acceptance criteria covering successful send, repeated send requests, and mail service failure.
2. Write five appropriate DoD conditions (integration, testing, security, observability, operations...).
3. Explain why passing acceptance criteria without running mandatory regression tests means not reporting Done yet.
4. State one post-release outcome to monitor.

**Hint:** never display false success status, never expose sensitive data, and uphold the shared Increment quality standard.

### Exercise 3 — Classifying Jidoka, Andon, and Poka-yoke measures

Review these measures:

- A. CI turns red when API contract tests fail.
- B. API rejects progress values outside valid domain bounds.
- C. Dashboard alerts on an unusual spike in data-write errors.
- D. Team halts deploying a change with a severe security flaw until properly fixed.
- E. A PR checklist prompts checking access-permission cases.

**Task:** explain which measures primarily aid **error prevention**, **error detection/display**, or **stopping defect propagation**, and why one measure can serve multiple ideas at once.

**Hint:** do not treat Lean terms as mutually exclusive labels. What matters is the mechanism generating feedback and action.

### Exercise 4 — Choosing tests by risk

"Save lesson progress" carries risks: returning fake success messages, losing state on network failure, other users reading progress, and rising latency under high learner concurrency.

**Task:** select at least one suitable check at each level: unit, integration, end-to-end, and operations. State what each level **cannot prove on its own**.

**Hint:** unit tests check response logic; integration tests check UI–API–storage; E2E checks critical journeys; production needs real error and performance monitoring.

### Exercise 5 — Fixing a process piling defects at the end

A team has 14 open PBIs, with code reviews and testing piling up at Sprint end. People usually start a new PBI once their own coding ends. Three recent Sprints caught many late regression bugs.

**Task:** propose a two-Sprint improvement experiment including:

- Problem and existing evidence.
- Root-cause hypothesis.
- WIP policy and how to assist near-Done work.
- How to use early CI/review/testing without adding useless ceremony.
- Flow metrics, quality metrics, and one guardrail signal.
- Conditions to keep, adjust, or stop the experiment.

**Hint:** never promise "cutting WIP 50% doubles speed"; monitor throughput, cycle time, work item age, defects, and overload levels.

### Exercise 6 — Reading metrics to avoid hasty conclusions

After improvements, measured save-error rate dropped from **4.0% to 1.5%**, progress-loss reports dropped from **18 to 5**, and 7-day first-lesson completion rose from **27% to 29%**.

**Task:**

1. State at least four things to check before concluding the improvement worked.
2. Compute the absolute drop in save-error rate in **percentage points**.
3. Distinguish technical quality impact from product outcome.
4. Propose a sound product/technical decision while data remains uncertain.

**Hint:** absolute error-rate drop is **2.5 percentage points**. Check denominators, time windows, user cohorts, tracking changes, and impacts of concurrent changes.

### Exercise 7 — Blameless postmortem

A release suddenly logs users out. Afterward, a manager wants to conclude "Because the Developer forgot to test."

**Task:** write a short postmortem containing:

~~~text
Confirmed incident and impact:
Detection point and user-protection action:
Knowns / unknowns:
Suspected technical cause:
Process conditions letting the bug escape:
Source prevention controls:
Post-release checks/monitoring to add:
Collaborators and decision accountability:
Signals used to evaluate improvement:
Review date:
~~~

**Hint:** avoid turning root-cause analysis into individual blame; still maintain clarity on decisions, actions, and real obligations.

### Exercise 8 — Designing quality for your PBI

Pick a PBI from your project and fill in:

~~~text
Product Goal / user value:
PBI and desired behavior:
Three important cases, including errors:
Highest quality risk:
Defect prevention by design:
Unit/component tests:
Contract/integration tests:
Risk-based end-to-end / manual tests:
Relevant DoD conditions:
CI status / blocking point on deviation:
Deployment and post-release observation:
User outcome / quality metrics to monitor:
Conditions to change decision:
~~~

**Self-check:** instead of just writing "QA will test," can a reader see **how quality is built from understanding the problem through live software usage**?

## 18. Summary

Lean reminds us that **the biggest waste is not only working slowly**, but creating work, defects, and decisions that must be redone because feedback arrived too late.

Keep in mind:

1. **Quality at the source:** clarify right behavior before coding, design mistake-resistant mechanisms, and detect deviations as early as useful.
2. **Jidoka/Andon/Poka-yoke:** make abnormalities visible, stop defects from spreading, and reduce errors by design; apply to software context, never mechanically.
3. **Small slices and sensible WIP:** prioritize finishing, integrating, and getting early feedback instead of opening lots of work and piling tests at period end.
4. **Acceptance criteria and DoD complement each other:** one clarifies PBI behavior; the other sets the shared quality standard of the Increment.
5. **XP and CI speed up technical feedback:** TDD/ATDD, reviews, pairing, frequent integration, and fitting tests catch/fix defects near their source.
6. **Shift-left and shift-right go together:** early verification does not replace post-release observability, incident response, and learning.
7. **Metrics are learning tools:** watch bugs, feedback time, flow, recovery, and user outcomes; never optimize one metric alone.
8. **Shared responsibility:** quality belongs to more than one department. Near deadlines, stay transparent and manage scope rather than faking Done or cutting mandatory standards.

> **Question to remember:** "If a major defect is caught at Sprint end or after release, **which part of our product-creation stream could prevent, recognize, or stop it earlier** — and how will we verify that improvement?"

### References

- [Lean Enterprise Institute](https://www.lean.org/) — Lean foundations, value-creation thinking, waste reduction, and continuous improvement.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — empiricism, Lean thinking, Sprint Goal, Increment, Definition of Done, Developers' accountability, and inspect–adapt.
- [The Kanban Guide](https://kanbanguides.org/) — Definition of Workflow, WIP, throughput, work item age, and cycle time for managing and improving flow.
- [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/) — testing, TDD, continuous integration, refactoring, and engineering practices lowering change cost.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Principles](https://agilemanifesto.org/principles.html) — focus on working software, technical excellence, early value delivery, and regular improvement.
