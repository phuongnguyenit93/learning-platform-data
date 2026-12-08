# Technical Investigation Using Purposeful Spikes and Prototypes

## 1. When You Don't Know Enough to Design, What Should the Team Do?

A team developing an online learning platform wants to let learners watch video on their phone, continue on their laptop, and avoid losing progress on unstable networks. The idea offers clear value, yet Developers do not yet know:

- Can progress be synced across multiple devices without overwriting newer data with stale data?
- If a learner watches offline, what happens when the device reconnects?
- How high a frequency of progress updates can the current API handle?
- Is a complex event-processing mechanism required, or are conditional updates in the existing database sufficient?
- Is progress data allowed to be sent to an external service, or must it stay within the system?

If the team picks a large architecture immediately, they might invest weeks before discovering a flawed assumption. If the team only debates in meetings, they still lack new evidence to decide.

**Technical spikes** and **purposeful prototypes** are two proactive ways to reduce uncertainty through small-scale learning. They help the team ask clear questions, run bounded experiments, gather evidence, and choose the next step before making a large investment.

In the **Evolutionary Design** chapter of the **AGILE_DEVELOPMENT** module, this connects directly to:

- Prioritizing value in the **Product Backlog**.
- Delivering software **incrementally** instead of predicting every detail from the start.
- Getting early feedback to **adapt** design and plans.
- Using **Scrum, Kanban, XP** practices and workflow measurement to organize learning.
- Continuously improving engineering without compromising **quality and safety**.

**Key takeaway:** The purpose of a spike or prototype is not to prove how much code the team wrote, but to **turn a critical unknown into actionable understanding**.

## 2. From Predefined Design to Evolutionary Design

**Evolutionary design** is an approach where software structure develops alongside understanding accumulated through small slices, testing, integration, and real-world feedback. The team still designs intentionally, yet does not assume all needs and constraints are fully understood at the beginning.

For instance, instead of immediately designing an event-processing platform to sync learning progress for every imaginable future, the team can:

1. Clarify business rules for the first version: save the latest viewing position without losing confirmed progress.
2. Check whether the current API and database handle concurrent updates safely.
3. Build a small slice allowing learners to save and revisit progress.
4. Collect usage feedback and observe real errors and load.
5. Expand the design only when evidenced risks or needs emerge.

| Prematurely Fixed Design | Disciplined Evolutionary Design |
| --- | --- |
| Locks in technology based on distant predictions | Investigates key risks and selects a good-enough option |
| Builds the entire system before integrating | Validates an end-to-end slice early |
| Discovers wrong requirements after many weeks | Uses feedback to update design incrementally |
| Changes direction via a massive rewrite | Uses test-backed refactoring and small changes |
| Treats every change as a planning failure | Treats evidence-based change as an opportunity to improve results |

Evolutionary design is **not** "code first, think later." Hard-to-reverse decisions involving data, security, legal compliance, and core architecture still need appropriate investigation, approval, or upfront design.

### 2.1. Learning and Building Are Two Different Outcomes

A spike might end with the conclusion: "Option A is unsafe when two devices write concurrently; recommend B." This is a **useful learning outcome**, even without a user-ready feature.

A completed Increment, however, must meet the **Definition of Done** and be usable in the product context. Never mark unverified experimental code as an Increment merely to inflate Done item counts.

### 2.2. When Is a Spike Not Needed Yet?

Not every task is ambiguous enough to warrant a separate investigation. If the team already knows how to fix a label display bug—with small impact, easy reversibility, and protective tests—**direct implementation** is usually faster than opening a formal "research" item.

Use a spike when **uncertainty can alter the design choice, scope, or risk level** and a bounded experiment can yield valuable evidence.

## 3. How Spike, Prototype, PoC, Walking Skeleton, and MVP Differ

These terms are often used interchangeably. Distinguishing them by **the question being answered** and **what is being verified** is more useful than arguing over labels.

| Form | Primary purpose | Learning platform example | Main outcome |
| --- | --- | --- | --- |
| **Technical spike** | Reduce uncertainty about feasibility, solutions, or technical risk within a timebox | Test two ways of handling concurrent progress updates | Evidence, limitations, decision/recommendation |
| **Prototype** | Represent an idea concretely enough to test a hypothesis | Interactive mockup of "continue learning" on mobile | Behavioral, interaction, or technical feedback |
| **Proof of Concept (PoC)** | Check whether an idea is feasible in principle | Connect sandbox to a video transcoding service | Minimal feasibility proof, not production-ready |
| **Walking skeleton** | Thin frame cutting across all system components | UI → API → data storage → basic progress read-back | Verifies connectivity and deployment pipeline |
| **MVP — Minimum Viable Product** | Product version valuable enough to test market/usage assumptions | Learners genuinely resume an active course within bounded scope | Usable product and real-world feedback |
| **Increment** | Usable piece of product meeting the product's DoD | Tested and integrated progress save/restore capability | Completed product value meeting quality standards |

A PoC can be executed **inside a spike**, and a prototype can be the vehicle for conducting a spike. These are **not mutually exclusive categories of work**.

### 3.1. A Spike Is a Question and Learning Method, Not a Type of Code

Example:

> "Under conditions where two devices update progress simultaneously, can a version-checked record prevent stale updates from overwriting newer data?"

A spike may produce a test app, a concurrency test suite, result logs, and a decision. Code is only the **medium for testing the hypothesis**.

### 3.2. A Prototype Is a Model to Test an Idea

A prototype can be a paper sketch, an interactive screen, a mocked API, or a bounded technical implementation. It can help ask:

- Do learners understand the "Synced" status?
- What will users do when two devices hold different progress?
- Does the conflict message cause confusion?
- Does the technical flow work in a controlled test environment?

A prototype does not have to be fully functional. **Never use feedback from a mocked UI to claim the real API is safe or can handle production load.**

### 3.3. Avoid Calling Every Mockup an MVP

An MVP requires sufficient value and usability conditions to learn from a product hypothesis. A non-persisting mockup can still be a useful prototype, yet it is not a product for real learners. Conversely, a slice with few features that meets DoD and serves a real need may fit an MVP test.

## 4. Find the Right Uncertainty Before Designing the Investigation

A question like "Should we pick Kafka or our current database?" already **frames the problem around technology too early**. First ask what the system must achieve, what is unknown, and what consequences a mistake would bring.

| Uncertainty category | Key question | Evidence that can be collected |
| --- | --- | --- |
| **Business and value** | Which progress state do learners expect restored? | User interviews, acceptance examples, usability tests |
| **Correctness** | Do two simultaneous update requests lose data? | Concurrency tests, data invariants |
| **Performance** | Is latency at the required load acceptable? | Benchmarks in a representative environment and dataset |
| **Availability** | When network drops or a service fails, how does recovery work? | Controlled fault injection, monitoring, and recovery paths |
| **Integrability** | Does the existing API suit the new read/write patterns? | Contract tests, walking skeleton |
| **Operability** | Can the team diagnose incidents easily? | Trial logs/metrics/tracing and incident runbooks |
| **Security and data rights** | Is learning data permitted to be sent to external providers? | Review with authorized stakeholders |
| **Cost of change** | If the option proves wrong, how hard is replacement? | Dependency analysis, bounded architectural spike |

### 4.1. Prioritize Investigations by Risk, Not Technology Appeal

A simple discussion table:

| Uncertainty | Likelihood assumption is wrong | Consequence if wrong | Ability to learn fast | Priority |
| --- | --- | --- | --- | --- |
| Concurrent progress updates | Unclear | Possible loss of learner data | Can build simulation tests | **High** |
| New button animation library | Low | Easy to swap out | Small UI trial | Low |
| Data rights in external service | Unclear | Major legal/security risk | Can review early | **Very high** |
| Latency under projected load | Unclear | Poor learning experience | Can benchmark | High |

This is an **illustrative qualitative assessment**, not a standardized Lean or Scrum score. If a mandatory constraint is violated, an option may have to be rejected immediately rather than ranked.

### 4.2. Pick Narrow Questions

**Too broad:** "Research sync architecture."

**More specific:** "When two devices update the same progress record within one second, does version checking detect and prevent stale records from overwriting newer data?"

**Even more specific:** "On the target database, is conditional update by version executed atomically when two competing requests arrive?"

Narrow questions make experiments quick to design, clarify what data to collect, and make stopping criteria obvious.

## 5. Write a Spike Charter Before Experimenting

A **Spike Charter** is a brief agreement on the purpose, bounds, and output of a technical investigation. It is an **optional management template**, not a mandatory Scrum Guide artifact or rule.

### 5.1. Complete Yet Concise Template

| Field | What to record |
| --- | --- |
| **Decision supported** | Which option is the team about to select or eliminate? |
| **Assumptions/uncertainties** | What is unknown that could change the decision? |
| **Verification question** | What question can be answered with evidence? |
| **Options** | Which alternatives will be compared? |
| **Environment and data** | Where to test, what data to use, trust boundaries? |
| **Method** | Prototype, benchmark, integration test, technical docs, interviews? |
| **Timebox** | Time/effort cap and review point |
| **Conclusion criteria** | Signs to accept, reject, or investigate further |
| **Guardrails** | Safety, privacy, security, performance, or non-negotiable constraints |
| **Output** | Record of evidence, decision, and next actions |
| **People involved** | Who executes, who confirms business rules, and who approves constraints? |

### 5.2. Spike Charter Example for Progress Sync

> **Question:** Does a record with a version field and conditional update prevent data loss when two devices write concurrently?  
> **Hypothesis:** With an atomic compare-and-set operation supported by the database, a request using a stale version is rejected rather than silently overwriting.  
> **Experiment:** Build a minimal service and test multiple competing writes in a test environment configured like the target database.  
> **Timebox:** Two working days, including documenting results and discussing the decision.  
> **Evidence:** No silent overwrites of newer data in tested scenarios; conflict errors returned clearly; response times measured at defined test load.  
> **Limits:** Tests only one data type, one configuration, and selected load levels. Does not prove full production readiness.  
> **Exit:** Recommend selecting, rejecting, or investigating further, along with risks and next steps.

**Never** set the criterion "if we can demo it, pick the architecture immediately," because a successful demo does not sufficiently test edge cases, data safety, and operations.

### 5.3. Timebox Caps Learning Effort, Not Evidence Requirements

When the timebox expires, the team can:

1. **Conclude sufficiently:** evidence exists to choose or eliminate an option.
2. **Conclude insufficiently:** know clearly what remains unproven and what investigation is needed next.
3. **Change the question:** the initial hypothesis is no longer true or no longer matters.
4. **Stop:** the cost of further investigation exceeds the value of information gained.

If evidence is still insufficient while serious risks remain, **never declare the option safe just because two days have elapsed**. Report the gap, adjust the decision, or raise verification rigor accordingly.

## 6. Form Falsifiable Hypotheses and Measure What Matters

A useful technical hypothesis needs **context, expected outcome, test conditions, and signals that could disprove it**.

### 6.1. From Slogans to Hypotheses

| Vague statement | Testable hypothesis |
| --- | --- |
| "This database is fast." | "At 100 writes/sec on test dataset X, p95 update latency for configuration Y stays below the team-defined target threshold Z." |
| "Versioning prevents data loss." | "Two update requests carrying the same version cannot both succeed on the same record under the chosen atomic operation." |
| "This prototype is easy to use." | "Target learners can identify which progress is being retained when two devices hold conflicting data during defined test tasks." |
| "The external service is reliable." | "Under defined simulated fault modes, the system handles timeouts/retries per policy without false success reports and surfaces observability signals." |

Do not adopt "p95 under 200 ms" blindly as a universal standard for every product. **Thresholds must come from needs and context**, including deployment environment, load, user expectations, safety levels, and cost.

### 6.2. Establish Three Types of Criteria

- **Success criteria:** What observations suffice to support the option, e.g., "zero pairs of concurrent transactions both succeed on a stale version in contention tests."
- **Failure/stop criteria:** What disqualifies an option, e.g., missing recovery after failed writes or failing data-rights obligations.
- **Guardrails:** Rules that cannot be violated to gather test data, such as no real personal data in unapproved environments.

Failing to define criteria beforehand leads to **moving the goalposts after seeing results**, keeping only metrics favorable to a preferred option.

### 6.3. Choose Valid Measurements

**Latency:** specify measurement start/end points, units, p95 calculation method, and load.

**Correctness:** define invariants to preserve, e.g., no conflicting valid progress updates are silently overwritten.

**Reliability:** state injected fault types and how recovery is verified.

**Usability:** define tasks, test participants, observations, and sample limits; do not extrapolate from a handful of trials that all learners will behave identically.

**Operational complexity:** measure recovery time, deployment steps, or real dependency counts rather than relying on a hunch that "Option A feels simpler."

## 7. Timeboxes, Decision Points, and the Cost of Keeping Options Open

A spike is useful when it **informs an upcoming decision**. Without knowing when a decision must lock in, investigations can drag on indefinitely.

### 7.1. Work Backwards from Value Milestones

Suppose a course program launches in **six weeks**. For a given progress-sync option, once architecture is selected, the team needs:

| Activity after locking the option | Assumed duration |
| --- | ---: |
| Implement product slices and integrate | 2 weeks |
| Test concurrency, data permissions, and network failures | 1 week |
| Operational checks and process-compliant release | 1 week |
| **Total protected time under assumptions** | **4 weeks** |

If these intervals must run sequentially and cannot be compressed, the **latest decision point under this simplified calculation** is:

\[
6\ \text{weeks}-4\ \text{weeks}=2\ \text{weeks from start}
\]

This does not mean the team **should** wait the full two weeks before deciding. If sufficient evidence arrives in three days, or extra buffer is needed due to high risk, decide earlier. Waiting so long that mandatory obligations are missed is no longer "responsible deferral."

### 7.2. Value of Information vs. Cost of Delay

A spike is valuable when new evidence **can change the decision** and avoid significant rework costs. Yet experimenting also consumes capacity, environments, and time.

Suppose **illustrative figures**:

- Picking a hard-to-reverse solution immediately carries a rework cost of **15 person-days** if wrong.
- The team tentatively assumes a **25%** probability of picking wrong.
- A two-day spike can test key risks, though it may not eliminate all uncertainty.

Expected rework loss in this simplified model:

\[
0{,}25\times15=3{,}75\ \text{person-days}
\]

Compared to two person-days of investigation, running the experiment **may be worth considering**. However, **25% is a thought-exercise assumption**, not a measured probability; evaluate whether the spike truly reduces that risk, add cost of delay, and weigh consequences that cannot be neatly quantified.

**Never apply this calculation as an automated formula for data safety or legal obligations.** Mandatory constraints cannot be ignored merely because "expected probability looks low."

## 8. Choosing Between a Spike, a Prototype, and a Real Slice

Not every question calls for the same tool. One selection flow:

~~~mermaid
flowchart TD
    A["New problem or decision arises"] --> B{"Which uncertainty could change the choice?"}
    B -->|"Correctness, integration, load, ops"| C["Technical spike / bounded PoC"]
    B -->|"User comprehension, interaction, UX"| D["Prototype and usability testing"]
    B -->|"Understood enough, small, easy to reverse"| E["Usable product slice"]
    C --> F["Review evidence, risks, and limits"]
    D --> F
    E --> G["Verify DoD and real-world feedback"]
    F --> H{"Enough to decide?"}
    H -->|"No"| I["Refine question or run bounded follow-up investigation"]
    I --> B
    H -->|"Yes"| E
    G --> J["Learn more and adjust design"]
    J --> A
~~~

### 8.1. A Selection Example

| Question | Appropriate approach | What is insufficient |
| --- | --- | --- |
| "Will learners understand the 'Resume from here' button?" | UI prototype + usability test | Backend benchmark |
| "Can concurrent updates to a progress record be prevented?" | Spike with contention tests and test data | Smooth UI demo |
| "Can the existing API return saved progress?" | Walking skeleton and integration tests | Reading design docs only |
| "The team knows how to save single-device progress and needs the first part." | Small value slice meeting DoD | Opening a spike just to log research activity |
| "Are we allowed to use an external service for learning progress?" | Data rights, policy, and technical review | A PoC running successfully with sensitive data |

### 8.2. Multiple Types of Evidence May Need Combining

An experience prototype clarifies what learners want to see when connectivity drops. A technical spike reveals how consistency can be maintained. Only by combining both does the team have grounds to design the right slice.

Do not force a single experiment to answer **every** question. Pick a small test for **the highest-impact uncertainty**, then update the next question.

## 9. Spike Code: Throw Away or Evolve?

Two common strategies exist, and the choice must be deliberate:

| Strategy | Nature | When appropriate | Risk |
| --- | --- | --- | --- |
| **Throwaway spike/prototype** | Code purely for learning, not intended for production | Trying multiple libraries, sync methods, error paths, or unclear structures | Deadline pressure pushes experimental code into production without raising quality |
| **Evolutionary prototype** | Starting with a small slice intentionally grown into the product | When environment/architecture is understood enough and quality strategy exists from day one | Accumulates shortcuts if "fix later" never happens |

**A spike does not mandate deleting every line of code**, yet you must separate **learning outcomes** from the **production readiness** of any code snippet.

### 9.1. When Should Experimental Code Be Discarded?

Consider discarding code when it:

- Was written in a sandbox with fake data and intentionally skipped product quality controls.
- Uses unapproved libraries or versions.
- Contains temporary configurations, test secrets, or simulated error handling.
- Has an architecture built solely to observe one hypothesis and does not reflect real needs.
- Lacks proper test suites, operability, and security review.

**Preserve the learning outputs**: valid datasets, reproduction tests, charts, assumptions, decisions, and reasons for rejecting alternatives. Discarding code does not mean discarding knowledge.

### 9.2. When Intending to Keep Prototype Code

Do not automatically relabel "prototype complete" as "feature Done." You must:

1. Review business requirements and acceptance criteria.
2. Add proper error handling, transactions, authorization, and operational design.
3. Clean up temporary configurations, mock code, test data, and unapproved dependencies.
4. Perform code review and risk-based unit/integration/behavioral testing.
5. Meet the **Definition of Done** and organizational obligations.
6. Release per policy, observe, and maintain recovery plans when needed.

**Code proving an idea works in principle** is rarely code ready to bear real load, recover gracefully, protect data, or operate sustainably.

### 9.3. Thin Prototype, Big Problem

A UI prototype might take a few hours, yet the real system must handle account permissions, learning records, offline states, sync, and network errors. Never scale prototype hours by an arbitrary multiplier to estimate production work.

Prototypes show **what may be needed** or **what might happen**; implementation estimates still require real scope, DoD, dependencies, operability, and remaining uncertainty.

## 10. End-to-End Example: Investigating Learning Progress Sync

### 10.1. Product Context

A learner watches the "Intro to Java" course on their phone up to minute 18, then opens it on their laptop. They want to resume near where they stopped. When the phone goes offline, it may send a late update; if the system overwrites unchecked, newer laptop progress could be replaced by older progress.

**User values to protect:**

- Viewing position is saved and restored meaningfully.
- Other learners' data cannot be accessed or overwritten by mistake.
- Sync failures are communicated or handled by agreed rules without false success messages.
- Under concurrent handling, newer valid updates are not silently lost.

**Undecided:** How to resolve conflicts when progress is updated across multiple devices.

### 10.2. Initial Options

| Option | Idea | Potential benefits | Risks needing investigation |
| --- | --- | --- | --- |
| **A — Last write wins by arrival** | Overwrite position field in arrival order at the server | Simple | Late updates can overwrite newer progress |
| **B — Version-conditional update** | Write only when current version matches the version read by the client | Detects conflicts | Client must handle rejections and merge per business rules |
| **C — Store viewing events and compute progress** | Append events to a stream, derive state from valid events | Preserves history and supports complex logic | Operational cost, event ordering, data rights, and complexity |

**Important note:** "Highest timestamp/position" is not always the right answer. A learner might intentionally rewatch an earlier section; the system may need to store **latest resume position** and **confirmed completion level** as two separate concepts. Conflict resolution rules must be clarified with the Product Owner and learning experience experts—never invented unilaterally by an algorithm.

### 10.3. The Chosen Spike

The team decides to start with **B**, since it can be tested cheaply in the existing database. The spike is not meant to prove B is permanently best, but to check **whether conditional updates prevent silent overwrites in a key contention scenario**.

**Hypothesis:** If two requests both carry version 7, an atomic version-checked update lets only one succeed and increment version to 8; the other receives a conflict status without overwriting.

**Left unresolved in this spike:** Which state the client chooses after conflict, prolonged offline rules, data permissions, and notification UX. Those belong to follow-up hypotheses or PBIs.

### 10.4. Minimal Data Model

An experimental progress record might look like:

~~~json
{
  "learnerId": "learner-42",
  "courseId": "java-basic",
  "lessonId": "intro-01",
  "positionSeconds": 1080,
  "version": 7
}
~~~

This is **dummy data**, not a production-ready API or schema. Never put real personal identifiers or real learner progress into an uncontrolled sandbox.

### 10.5. Conditional Update Pseudocode

The **SQL pseudocode** below illustrates the principle. Exact syntax, column types, transactions, affected-row semantics, and atomicity must be verified on the **target database**:

~~~sql
-- Example of optimistic concurrency control concept.
UPDATE learning_progress
SET position_seconds = :new_position,
    version = version + 1
WHERE learner_id = :learner_id
  AND course_id = :course_id
  AND lesson_id = :lesson_id
  AND version = :expected_version;

-- 1 row updated: succeeded under checked conditions.
-- 0 rows updated: could be a version conflict,
-- missing record, or unmatched criteria.
-- Must distinguish and handle per business + authorization rules.
~~~

**Never use affected row count as a substitute for authorization checks.** A real system must authenticate the learner, enforce data scope, distinguish missing records from wrong versions, and handle transaction errors.

### 10.6. Conflict Test Scenario

~~~text
Initial state:
  server.version = 7
  server.position = 1080 seconds

Device A reads version 7.
Device B also reads version 7.

A sends position update 1200 seconds, expectedVersion=7.
B sends position update 1100 seconds, expectedVersion=7.

Spike expectations:
  Only one update succeeds, advancing version 7 to 8.
  The remaining update does not silently overwrite data.
  API returns a clear conflict signal for the client to handle.

Not yet concluded:
  Which final position is best for user experience?
  How to handle prolonged offline sync?
  What are production-scale latency and reliability?
~~~

If tests simply run A first and B sequentially afterward, they may fail to reproduce **real contention**. Design concurrent requests or schedule controls capable of testing the invariant.

## 11. Designing Fair and Reproducible Experiments

A spike result of "worked on my laptop" is hard to use for architectural decisions. The team should record:

- **Code revision** and library configurations.
- **Database version** and transaction isolation policy.
- **Request counts and types**: sequential, concurrent, retries, dropped network.
- **Test data**: how initialized and whether cleaned between runs.
- **Environment**: machine specs, connections, resource limits.
- **Measurement method**: tools, start/stop timestamps, percentile calculation.
- **Run counts**: what was observed and what was not tested.
- **Error behaviors**: timeouts, invalid data, permission denials.

### 11.1. Reference Scenario Set

| Scenario | Purpose | Evidence to record |
| --- | --- | --- |
| Single write from one device | Correct behavior baseline | Value and version after write |
| Two requests with same expectedVersion | Check lost updates | Did strictly one update succeed? |
| Retry of identical request | Observe duplicate handling | Did it produce wrong results or confusing states? |
| Late-arriving request | Observe stale-version update | Was conflict detected? |
| Client disconnects mid-flight | Verify handling of uncertain outcomes | Was a false success reported? |
| Accessing another person's progress | Check authorization boundary | Was the request properly rejected? |
| Controlled load ramp | Identify initial bottlenecks | Latency, errors, resources in test environment |
| Database connection loss | Test recovery behavior | Were errors observable and handled cleanly? |

For a timeboxed spike, **not all scenarios must run**; select those that decide the option. Remaining risks must be documented and addressed at the proper step before the product is marked Done.

### 11.2. Avoid Drawing Conclusions from Non-Comparable Benchmarks

An option that runs fast on 100 rows cannot prove it handles millions of rows. Similarly, testing on a local development database does not show network latency or production cluster behavior.

If a result holds only in a sandbox, write **"observed in sandbox,"** not **"ready for production load."**

### 11.3. Experiment Report Template

~~~text
Spike ID: SPIKE-PROGRESS-01
Question: Does version-checked update prevent lost updates?
Environment: Test database, synthetic data, revision documented
Scenario: Two competing requests with the same expectedVersion
Results: Description of runs, statuses, updated row counts, and errors
Limits: Has not verified full offline interactions or real load
Option: Keep testing B / drop A / need more evidence on C
Next step: Confirm conflict resolution rules with Product Owner
Reviewers: Developers, domain expert, data specialist
~~~

Reports do not need to be long, yet must enable others to **understand the method, repeat the check, and avoid over-interpreting results**.

## 12. Reading Test Results Without Manufacturing False Certainty

Suppose the team trials all three options in **a sandbox** and gathers **hypothetical illustrative data**:

| Observation criterion | A — Last write | B — Versioned | C — Event-based |
| --- | --- | --- | --- |
| Prevents silent overwrite when two requests use stale state? | **No** in tested scenario | **Yes** in tested scenario | Depends on event replay/handling logic |
| p95 write latency at chosen test load | 24 ms | 31 ms | 47 ms |
| Initial experimentation effort | Low | Medium | High |
| Remaining risk | Lost updates | Needs conflict resolution rules | Event ordering, operational complexity |
| Conclusion within spike scope | Rejected for no-lost-update requirement | Recommended for next-slice investigation | Insufficient reason yet for deep rollout |

The numbers **24, 31, 47 ms are purely illustrative data**, not executed benchmarks or real performance guarantees. When a real report cites p95, state measurement definitions, sample sizes, load distributions, percentile methods, and variance.

### 12.1. Evidence-Appropriate Decision

The team can conclude:

> "In the verified contention scenario, option A permits silent overwrites and fails the data preservation requirement. Option B detects conflicts on the tested database, with lower initial implementation cost than C. Recommend using B for the next slice while clarifying client-side conflict handling rules and testing recovery and real load before release."

This is a **conditional and bounded** decision, better than either extreme:

- "B ran fast, so it is definitely the best architecture forever."
- "We don't know every future scenario yet, so we can't build anything at all."

### 12.2. A Failed Experiment Can Succeed at Learning

If B fails to guarantee atomic updates under existing infrastructure, it is not a "wasted failed spike." The team just eliminated a flawed assumption before shipping to production and can investigate C or adjust scope.

However, if a spike lacks a question, records no findings, makes no decision, and simply drags on, **it can hardly be considered valuable learning**.

## 13. From Spike to Design Decisions and Backlog

Finishing a spike does not mean rewriting the entire design. Turn the outcome into one small, reasoned decision and one or more next slices.

### 13.1. Short Architecture Decision Record (ADR)

An **ADR** is a way to record an architectural decision and its context. It is helpful yet **not a mandatory Scrum artifact**.

~~~text
ADR: Handling progress updates from multiple devices
Status: Selected for first slice trial, subject to review conditions
Context:
  Learners may save progress from multiple devices.
  Stale updates must not silently overwrite newer data.
Options:
  A. Last write wins
  B. Version check
  C. Event log
Decision:
  Prefer B for the first slice since it detected conflicts in testing.
Rationale:
  Fits the existing database; lower initial complexity than C.
Conditions:
  Must verify integration, data, security, and client conflict rules.
Consequences:
  Client must handle conflict responses and trigger reload/sync.
Review point:
  When offline needs or operational load exceed initial assumptions.
~~~

You do not need a hundred-page design doc to make an informed decision. A concise note helps newcomers understand **why** an option was chosen and what conditions might change it.

### 13.2. Next Product Backlog Items

| PBI or activity | Value / goal | Completion conditions to consider |
| --- | --- | --- |
| Save and read progress from one device | Learner resumes at a valid position | Behavior tests, authorization, accurate data, DoD |
| Detect stale-version updates | No silent overwrites of newer data | Integration/concurrency tests per confirmed assumptions |
| Display sync status | Learner knows whether progress is saved | Acceptance criteria and usability tests |
| Handle network drop/resync | Appropriate experience when offline | Business rules, error testing, DoD |
| Observe sync errors | Team detects post-release issues | Appropriate logs/metrics with data privacy protection |
| Update ADR after real results | Keep design evolvable | Decisions and review conditions updated |

Items can be sliced further into **value slices**. Never turn the backlog into a list of technical layers built separately without creating a usable Increment.

## 14. UI Prototypes for Conflict Scenarios

A backend spike may prove conflicts are detected, yet **what learners should see when a conflict happens** remains an experience design question.

The team can create two small prototypes:

- **P1 — Automatically pick the newest server position**, with a brief note that this device's progress was out of sync.
- **P2 — Present two choices: "Continue from this device's position" and "Continue from synced position,"** with explanatory details.

Do not treat the exact wording above as mandatory product rules; they are **two experience hypotheses to test**.

### 14.1. Usability Test Prompt Example

**Task:** The learner watches up to minute 18 on a phone, then continues to minute 25 on a laptop. The phone regains connectivity and the UI notifies them about progress.

**Questions to observe:**

1. Does the learner understand that the two devices held different states?
2. Does the learner accurately predict what happens when selecting an option?
3. Can the learner resume studying without worrying about losing work?
4. Do any words or icons cause confusion?
5. Does the option meet required accessibility criteria?

**Signals collected:** Task completion rate per defined criteria, error counts, interaction time, qualitative feedback, high-consequence mistakes.

### 14.2. Do Not Over-Interpret Small Sample Results

Suppose five users test P1 and three understand it correctly; five others test P2 and four understand it. **3/5 and 4/5 are merely observed ratios in a small trial**, insufficient to conclude P2 is better for all learners or statistically significant.

Moreover, if the two groups had different experience levels and were not randomly assigned, you cannot claim the prototype alone caused the difference. This evidence helps surface problems and **decide what to test next**, not guarantee long-term outcomes.

### 14.3. Prototype Code Does Not Default to Production Quality

A mockup may simulate success/failure without actually persisting data. When moving to a real Increment, verify:

- The UI never claims success until the server appropriately confirms.
- Behavior during retries, network drops, and conflicts.
- Per-account access rights for progress data.
- Accessibility and other quality attributes.
- Proper state and data recovery after defined failures.

**Good usability in a prototype** and **technical correctness in a spike** address distinct risks and do not substitute for one another.

## 15. Testing and Integration for Evolutionary Design

Spikes reduce initial uncertainty. Once an option is chosen, **testing and continuous integration** let the team keep evolving without breaking confirmed behaviors.

### 15.1. Risk-Based Testing Grid

| Layer | What to protect | Example |
| --- | --- | --- |
| **Unit test** | State selection rules or conflict detection | Stale version returns result prohibiting overwrite |
| **Component test** | Service logic with controlled dependencies | Distinguishes missing record from conflict |
| **Contract test** | Client–API contract | Conflict status is represented consistently |
| **Integration/concurrency test** | Real transactions and database in test environment | Two competing requests cannot both write using stale version |
| **End-to-end test** | Key learner journeys | Network drop, reload, restore position |
| **Security/privacy review** | Data boundaries and access control | User A cannot view/modify B's progress |
| **Operational test** | Observability and recovery | When DB is unavailable, clear error returned and no fake save reported |

Not every PBI requires a fixed quota of every test type. **Select tests based on risks to verify** and applicable DoD standards, not vanity coverage targets.

### 15.2. Gherkin for a Slice with Confirmed Rules

~~~gherkin
Feature: Sync learning progress

  Scenario: Save progress without conflict
    Given the learner is logged in
    And has read the progress record at the current version
    When the learner submits a new position with the matching version
    Then the system saves progress per the agreed rule
    And returns the new version upon successful save

  Scenario: Update using stale data
    Given the learner read progress at version 7
    And another device updated the record to version 8
    When the first device submits an update based on version 7
    Then the system does not silently overwrite version 8 data
    And responds with a conflict for the client to handle per product policy

  Scenario: Prohibit modifying another account's progress
    Given learner A is logged in
    And a progress record belongs to account B
    When A attempts to send an update request for B's progress
    Then the system denies the action per authorization policy
    And leaves B's progress unchanged

  Scenario: Save failure
    Given the service cannot confirm progress was saved
    When the learner submits an update
    Then the system does not falsely report a confirmed save
    And the UI displays an appropriate unconfirmed status
~~~

These are **illustrative behavior scenarios**; automating them requires step code, test data, and test environments. The team must further clarify position rules when a learner intentionally rewatches and retry behavior before production use.

### 15.3. Refactoring After a Spike

Suppose the team discovers multiple services managing version checks inconsistently. Test-backed refactoring can consolidate the rule behind a clear boundary, cutting duplicate edits and contract drift risks.

**Refactoring** improves internal structure without intentionally altering established behavior. If the team also alters conflict rules at the same time, that is a **behavior change** requiring separate acceptance criteria and tests.

### 15.4. CI Catches New Changes That Break Old Outcomes

In evolutionary design, every decision and slice can keep changing. Reliable CI helps reveal:

- Is the API still compatible with clients?
- Do migrations still run on representative data?
- Is the no-overwrite invariant still protected?
- Did a performance optimization break correctness?

Do not keep experimental branches isolated for weeks and merge once at Sprint end. Small, frequent integrations surface issues before they spread.

## 16. Safety, Security, and Data Rights in Experiments

"It's just a prototype" is **not an exemption from compliance**. An investigation can cause real harm if it touches production accounts, secrets, learner data, or external services.

### 16.1. Minimum Guardrails

- Prefer **synthetic/dummy data** or data authorized and sanitized per policy.
- Never commit real secrets or tokens to repositories, screenshots, reports, or logs.
- Isolate test environments from production data when risk warrants.
- Grant least privilege to runners, services, and experimenters.
- Never run destructive tests against real data without approval and recovery plans.
- Check privacy, retention, and data-transfer rules before calling external providers.
- State experiment bounds and how to stop or recover on error.

### 16.2. Two Cases Where You Cannot "Try First, Ask Later"

**Case A — Personal data:** An external recommendation service wants learning history. Even if the API works smoothly, the team cannot treat it as a valid option before resolving data rights and approvals.

**Case B — Payments:** A payment-updating prototype must not process real user money without required transaction controls, authorization, verification, and recovery mechanisms.

A spike can prove feasibility **within safe, permitted conditions**. A release decision demands higher rigor.

### 16.3. Technical Boundaries vs. Decision Authority

Developers can propose measurement methods, test environments, and implementation options within their technical domain. Decisions on **product value scope** require collaborating with the Product Owner; **legal, security, contractual, or data** requirements must be reviewed by relevant authorities.

Self-management does not mean unilaterally bypassing mandatory constraints.

## 17. Organizing Spikes and Prototypes in Scrum

Scrum defines accountabilities, events, artifacts, and commitments; it **does not mandate an artifact named "spike,"** does not require every PBI to be a user story, and sets no dedicated timebox for technical research.

However, a Scrum Team can place **valuable learning work** in the Product Backlog when needed to advance toward the Product Goal or reduce risk for an upcoming Increment.

### 17.1. How the Product Owner and Developers Collaborate

| Question | Appropriate responsibility |
| --- | --- |
| Why investigate? What value or goal does it support? | Product Owner and Developers clarify together |
| What is technically unknown? | Developers identify assumptions and risks |
| How should the spike be executed? | Developers choose the suitable technical method |
| How much capacity should go into investigation? | Scrum Team discusses based on goals, priorities, and actual capacity |
| Do new findings alter scope? | Developers align/negotiate with Product Owner |
| Has experimental code become an Increment? | Measure against Definition of Done and usability conditions |

### 17.2. Can a Spike Belong to a Sprint?

Yes, if selected and structured sensibly to support the Sprint Goal. For example, a Sprint Goal might focus on **verifiably reducing risk** for the progress sync flow rather than shipping the entire final feature.

However:

- The **Sprint Goal** remains the commitment focusing the Scrum Team.
- **Developers** create and update the Sprint Backlog.
- The **Definition of Done** applies whenever claiming a finished Increment.
- Spike outputs like reports or internal prototypes **do not automatically become an Increment**.
- During a Sprint, quality cannot be lowered and changes must not endanger the Sprint Goal; scope is clarified or renegotiated with the Product Owner as learning emerges.

A research note may have its **own completion criteria for learning**; that is **different** from declaring a product feature Done.

### 17.3. Using the Scrum Events

| Event | Role in investigation |
| --- | --- |
| **Sprint Planning** | Identify risks to resolve, goals, capacity, and learning plan |
| **Daily Scrum** | Developers inspect progress toward Sprint Goal, surface impediments, and adapt spike plan |
| **Sprint Review** | Inspect outcomes and learned facts with stakeholders; adapt Product Backlog |
| **Sprint Retrospective** | Examine how spikes were timeboxed, evidence quality, and conversion into decisions |

**The Daily Scrum is not a research status report to management**; it helps Developers adapt their plan toward the Sprint Goal.

## 18. Kanban, XP, and Lean Improve Investigation Flow

### 18.1. Kanban: Making Learning Work Visible and Limiting WIP

If a team opens ten spikes without reaching any decisions, research work itself becomes **stuck WIP**.

A small workflow board:

~~~text
To Select        Investigating          Awaiting Conclusion   Decided
--------------- ---------------------- --------------------- -----------------
Offline load     Version/concurrency    Third-party API       Login rules
Conflict UI      Data migration
~~~

Team policies could include:

1. Every spike has a clear question and timebox.
2. Without a conclusion or clear next step, it is not considered Done.
3. Do not start excessive new spikes while decision-makers have not reviewed earlier results.
4. Track **work item age** of investigations, especially when waiting on environments or approvals.
5. Track **throughput** of decision-producing items if it genuinely helps flow, without gaming spike counts through artificial splitting.

A spike sitting for 15 days waiting for data approval points to a **decision bottleneck**, not developer laziness.

### 18.2. XP: Use Spikes to Learn, Then Keep Design Simple and Refactor

In Extreme Programming, spikes are useful when facing major unknowns. After learning:

- Pick a **just-simple-enough** design based on evidence.
- Write tests for behaviors that must hold.
- Integrate small changes via **Continuous Integration**.
- Use **refactoring** to improve structure as understanding grows.
- Release small increments when quality is met.
- Consider pair programming to clarify risks together and share knowledge.

Spikes do not replace engineering discipline. If experimental code highlights a sound option yet subsequent development lacks tests, CI, or adaptable design, agility still erodes.

### 18.3. Lean: Optimize Learning per Unit Cost

Lean encourages **amplify learning** and **defer commitment responsibly**: gather meaningful information ahead of costly decisions, keep options open while option value stays high, and lock in at the right moment.

A prototype built solely to impress in a demo without informing a decision can be **waste**. A small experiment that rules out a flawed architecture can create huge value even without adding a single product screen.

| Approach | Practical contribution | Limitations to remember |
| --- | --- | --- |
| **Evolutionary design** | Evolves design from new evidence | Must not avoid all architectural decisions |
| **Scrum** | Goals, accountability, cadence of inspection/adaptation | Does not define spike as a mandatory event |
| **Kanban** | Exposes WIP, item age, and investigation bottlenecks | Many Done tickets do not prove useful learning |
| **XP** | Spikes, TDD, CI, refactoring, simple design | Spike code does not automatically meet product standards |
| **Lean** | Targets high-value uncertainties, avoids premature commitment | Deferral has a cost and needs a stopping point |

## 19. Measuring Spike Results by Decision Quality

**Never use prototype lines of code as a success metric.** Neither should you reward high spike counts, which breeds performative research.

### 19.1. Signals Worth Tracking

| Signal | Question | Caution |
| --- | --- | --- |
| **Question to decision time** | How long until actionable evidence arrives? | Fast yet unfounded conclusions are harmful |
| **Risks eliminated/clarified** | Which major uncertainties shrank? | "Looked into it" is not verified evidence |
| **Rate of spikes yielding next decisions** | Did investigations clearly select, reject, or refine follow-ups? | Do not force every spike to pick a winner immediately |
| **Spike work item age** | Where are investigations blocked or lingering? | High age may reflect approval delays |
| **Investigation cost** | How much capacity and environment time was spent? | Cheap yet off-target experiments still waste effort |
| **Avoided rework** | Is there evidence the spike prevented a wrong design? | Counterfactuals are hard to measure; never invent savings numbers |
| **Later bugs at investigated boundaries** | Did the spike miss critical risks? | One bug does not prove all prior spikes useless |
| **User outcomes** | Did the chosen solution produce desired results? | Must be observed after real delivery |

### 19.2. Evaluating Decisions by Assumptions and Revisitability

A sound decision does not guarantee perfection under all future conditions. It must:

- Be made with the **best reasonable evidence available at the time**.
- State **assumptions and limits** explicitly.
- Violate no mandatory constraints.
- Specify **signals that trigger re-evaluation**.
- Enable the next step without adding pointless complexity.

Do not judge a spike solely on "we never had to change the design afterward." Products and contexts shift; evolutionary design aims for **controlled course changes**, not predicting the entire future.

## 20. Common Pitfalls

**1. "Spike" is just a renamed unestimated task.** Without a clear question, timebox, evidence, and conclusion, it turns into vague busywork.

**2. Researching every technology before picking any direction.** Not every uncertainty carries major impact; prioritize key decisions and commitment points.

**3. Asking only "does it run?".** A working PoC does not answer safety, operational cost, performance, or correctness under real load.

**4. Having no stopping criteria.** The team expands the spike endlessly without converting findings into a decision.

**5. Declaring an option safe simply because the timebox ended.** A timebox caps investigation cost; it does not eliminate unproven risks.

**6. Writing a prototype to production polish with no plan to reuse it.** Build and maintenance cost exceeds learning value.

**7. Pushing throwaway code to production because "the demo worked."** Experimental code lacking tests, reviews, security, and operations causes real incidents.

**8. Deleting all findings when discarding experimental code.** Keep evidence, reproduction scenarios, and rejection rationales.

**9. Testing only the happy path.** Risks usually hide in concurrency, legacy data, permissions, timeouts, or boundary conditions.

**10. Benchmarking without environment context and extrapolating to production.** Measurements apply only to the tested setup, data, and load.

**11. Using real user data in an unapproved sandbox.** Technical experiments do not exempt security and privacy obligations.

**12. Claiming "users liked the prototype" proves sound architecture.** Usability and technical feasibility require different forms of evidence.

**13. Treating every mockup as an MVP.** Prototypes, PoCs, usable products, and Increments carry distinct quality bars.

**14. Failing to record conclusions and rejected options.** Within a few Sprints, the team repeats the same debates or re-runs identical tests.

**15. Keeping every option alive indefinitely.** Open options consume time and add complexity; narrow down as evidence arrives.

**16. Choosing hard-to-reverse architecture by the highest-ranking person's opinion.** Weigh risks, data, expertise, and appropriate decision authority.

**17. Forcing spikes to produce immediate Increments.** Useful learning differs from DoD-compliant product functionality; never blur the two.

**18. Using spikes to dodge the Sprint Goal or sneak in scope.** Research in Scrum must support goals and involve the Product Owner when scope shifts.

**19. Measuring only completed spike counts.** The objective is better decisions and value delivery, not ticket counts.

**20. Skipping testing/integration steps after deciding.** Spikes pick direction; CI, tests, refactoring, and DoD turn direction into trustworthy software.

**21. Treating evolutionary design as needing no architecture.** Safety, data constraints, and hard-to-reverse decisions demand responsible design.

**22. Unilaterally inventing product rules during technical trials.** Developers must clarify needs and conflict rules with the Product Owner or authorized stakeholders rather than hardcoding experimental guesses as business policy.

## 21. Case Exercise: Choosing a Sync Approach Under a Delivery Deadline

An online learning platform team has **six weeks** before a new course launches. The Product Owner wants learners to resume lessons across two devices. Developers propose three options:

| Option | Nature | What needs verification |
| --- | --- | --- |
| **A — Save last received position** | Simple, fast to build | Does it lose progress when stale updates arrive late? |
| **B — Version check** | Detects updates based on stale state | Is it atomic in the current DB; how should UI handle conflicts? |
| **C — Event log** | Richer history, higher complexity | Are ordering, storage, operations, and cost acceptable? |

A preliminary **hypothetical** trial suggests A silently overwrites when two requests arrive together; B avoids overwrites yet clients do not know how to resolve conflicts; C remains untested due to high investigation cost. After locking in one option, the team needs at least **four weeks** to implement, test, and release under current conditions.

### Questions

1. Why is A working on one device **insufficient** for the two-device problem?
2. Write a concrete spike question and hypothesis for option B.
3. Choose **three key test scenarios**, including at least one failure case.
4. With a six-week deadline and four weeks of post-decision work, when is the latest decision point under simple math? What caveats apply?
5. What prototype tests **conflict-handling UX**, not just the algorithm?
6. If spike B uses fake data and skips authorization, can that exact code be merged as a Done feature?
7. If B passes contention tests in a sandbox, what may be concluded and what remains unproven?
8. Write a minimal ADR and two follow-up PBIs from the spike results.
9. When the test environment is unavailable, how should the team handle the blocked spike?
10. At Sprint Review, how should investigation findings be presented so stakeholders do not mistake them for a finished Increment?

### Suggested Solutions

**Question 1:** A only proves sequential writes; concurrent or late-arriving updates can overwrite newer state. This is a **correctness** uncertainty with direct impact on learners.

**Question 2:**

> "Given two requests carrying the same expectedVersion against the target database, does an atomic version-checked update guarantee strictly one succeeds while the other reports conflict without overwriting?"

The hypothesis is disproven if both requests succeed or post-contention data is corrupted.

**Question 3:** (1) Normal write with matching version; (2) two requests with same version, strictly one succeeds; (3) client sends stale version after offline period or unauthorized request—system rejects appropriately and leaves others' data untouched.

**Question 4:** \(6-4=2\) weeks from plan start. This is only the **latest decision point under simplified timing assumptions**, not a target date to wait for. Risks, dependencies, parallelism, and buffers may force deciding earlier.

**Question 5:** Test two notification screens/flows when phone and laptop diverge: auto-applying server position with explanation vs. guided learner choice. Observe whether users grasp choices and consequences; do not infer API safety from a UI prototype.

**Question 6:** No. Account authorization, error handling, integration tests, reviews, DoD standards, and operational checks are required. Experimental code can serve as reference or be hardened to production quality, yet **is not automatically an Increment**.

**Question 7:** You may state B **prevented silent overwrites in the tested scenarios and environment**. You cannot claim all offline cases, production load, data permissions, recovery, or UX are verified.

**Question 8:** Short ADR recording context, A/B/C, evidence, decision to trial B, consequence that clients must handle conflicts, and review triggers. Two example PBIs: (i) save/read versioned progress with DoD authorization checks; (ii) display/resolve conflict state once business rules are confirmed.

**Question 9:** Make the blocker reason, assisting owner, next check-in, and decision-point impact transparent. Never mark a spike "Done" without evidence; switch test methods or revisit priorities with the Product Owner.

**Question 10:** Present **questions, test findings, limits, proposed option, and decisions needed**. If only a report or internal prototype exists, state clearly it is **not yet a usable DoD Increment**. Present any real Increment separately.

### Extended Exercise: Design Your Own Spike for a Technology Choice

Prompt: The system wants to send notifications when learners finish a quiz. The team does not know whether to use an event queue or synchronous service calls.

Write a one-page Spike Charter covering:

1. Decision supported, reliability needs, and zero-lost-notification conditions.
2. Two options compared; how operational/cost profiles differ.
3. At least two failure scenarios like timeouts, duplicate requests, or unavailable target service.
4. Safe environment and test data, plus measurement methods.
5. Timebox and hard decision point.
6. Criteria to pick, drop, or investigate further, and report format.

**Reference direction:** If the system must not lose notifications while the target service often drops, testing queue/retry mechanics is vital. Still, "using a queue" **does not automatically guarantee exactly-once delivery**; idempotency, monitoring, and duplicate handling at the receiver may be required. Never choose a technology by name alone without verifying requirements and actual mechanics.

## 22. Practical Checklist Before, During, and After a Spike

### Before Starting

1. **Problem:** Is there a concrete decision to inform, or just vague curiosity?
2. **Uncertainty:** Which unknown could change the team's choice?
3. **Value:** How do findings help users, the Product Goal, or the Sprint Goal?
4. **Risk level:** Are mistakes high-impact or hard to reverse?
5. **Options:** Is there a simpler option worth checking first?
6. **Hypothesis:** Could specific results falsify the hypothesis?
7. **Method:** Does a spike, prototype, PoC, or real slice best answer the question?
8. **Guardrails:** What safety, data-rights, and mandatory approval rules apply?
9. **Timebox:** Are effort limits and review points set?
10. **Decision point:** When can the team no longer afford to wait?

### During Experimentation

11. **Environment:** Are configurations and revisions recorded for reproducibility?
12. **Data:** Is test data valid and free of exposed personal information?
13. **Scenarios:** Are risky cases tested, not only happy paths?
14. **Measurements:** Are units, run counts, conditions, and statistical limits noted?
15. **Dependencies:** If blocked, is there an owner, next action, and decision-point impact?
16. **Scope:** Are we avoiding expanding the prototype beyond the original question?
17. **Authority:** Are technical decisions separated from business/compliance decisions?

### After Experimentation

18. **Conclusion:** Was the question answered, or must we report "insufficient evidence"?
19. **Limits:** Is it stated accurately what remains unproven?
20. **Comparison:** Were options kept/dropped based on evidence and risk rather than preference?
21. **Knowledge capture:** Are tests, findings, ADRs, and decisions recorded sufficiently?
22. **Experimental code:** Was a clear decision made to discard it or raise its quality before reuse?
23. **Backlog:** Are follow-up value PBIs/slices and risk-reduction tasks created?
24. **DoD:** Are prototypes not confused with completed Increments?
25. **Feedback:** Is there a plan to observe users and operations after real delivery?
26. **Improvement:** Did the team learn how to run shorter, sharper spikes?

## 23. Summary: Investigate to Decide, Not to Procrastinate

Spikes and prototypes help Agile teams do evolutionary design when information is incomplete, yet each tool serves a distinct type of question:

| If the question is… | Approach to consider | Required output |
| --- | --- | --- |
| "Can the technology mitigate a key risk?" | **Bounded technical spike/PoC** | Evidence, remaining risks, decision |
| "Do users understand and use this interaction?" | **Experience prototype** | Observations, signals, adjustments needed |
| "Can components connect end-to-end across the system?" | **Walking skeleton** | Integration risks surfaced early |
| "Do users get enough value to test product assumptions?" | **Appropriate MVP/real usage slice** | Quality-compliant product and real feedback |
| "How do we keep changing safely after deciding?" | **TDD, CI, refactoring, DoD, observability** | Reliable Increments, controllable cost of change |

**Remember:** **A spike starts with an uncertain decision**, **a prototype starts with a hypothesis to test**, and both must end with **evidence, limits, and clear next actions**. Timeboxes control cost—they never turn insufficient evidence into truth. Experimental code does not automatically satisfy the Definition of Done. Combining purposeful investigations with user stories, the Product Backlog, Scrum, Kanban, and XP engineering practices lets teams **learn quickly, make responsible design choices, ship safe Increments, and keep evolving with real feedback**.
