# Applying Lean to Identify Waste and Improve the Value Stream

## 1. Why Look at the Value Stream Instead of Only Individual Team Progress?

A development team can constantly open Pull Requests, close many tasks, and keep nobody "idle," yet learners still wait weeks to use a course-enrollment feature. A PBI passes through analysis, design, frontend, backend, testing, approval, and release. Coding time accounts for only a small slice; the rest often sits in queues or rework loops.

For example, after the Product Owner clarifies **learners enrolling in an available free course**, the team may spend time:

- Waiting for next week's meeting to agree on the full-course notice.
- Waiting for a single specialist to approve an API change.
- Working on eight user stories in parallel before integrating any one of them.
- Waiting for a test environment with valid data.
- Discovering at period end that timeout retries create duplicate enrollments.
- Handing into operations an Increment lacking error observability.

Not all those steps are useless. Checking permissions, data consistency, or mandatory approvals protects users. However, **waiting on unclarified contracts, excessive unfinished work, or late bug discovery** represent clear improvement opportunities.

**Lean** is a way of thinking about value, workflow, and continuous improvement: understanding what customers need, viewing the whole value stream, reducing non-value-adding or non-mandatory activities, building quality in, and learning continuously from reality.

In the **AGILE_DEVELOPMENT** module, applying Lean helps select the right mix of **user stories, backlogs, Scrum, Kanban, XP, and flow metrics**, rather than adding more process by default when a team slows down.

> **Core principle:** Do not optimize individual speed or closed task counts in isolation. Improve **lead time, quality, and value** from when a real need emerges until users receive a trustworthy outcome.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

1. Explain value, value streams, and Lean principles in software development.
2. Identify **Muda (waste)**, **Mura (unevenness)**, and **Muri (overburden)** without blaming individuals.
3. Distinguish the seven classic wastes plus the **unused human capability** waste often added in an eight-waste model.
4. Build a **Value Stream Map (VSM)** from need to outcome, measuring active and wait times.
5. Use WIP, work item age, throughput, cycle time, and flow efficiency to ask questions and test improvements.
6. Choose countermeasures such as shrinking batch sizes, limiting WIP, clarifying early, automating verification, cutting handoffs, or improving architecture.
7. Connect Lean to **Scrum, Kanban, and XP**, while preserving Definition of Done, security, data, and safety.
8. Design an improvement experiment with baseline, hypothesis, measures, and guardrails.

### 1.2. Lean Does Not Mean "Cutting People, Testing, or Documentation"

Much waste stems from how work is organized, not from individuals lacking effort. True improvement means:

- **Eliminating unnecessary waiting**, not cutting time to think and learn.
- **Reducing rework**, not skipping reviews/tests to mark Done early.
- **Cutting unused documents**, not deleting vital decision, security, operational, or contract records.
- **Reducing unfinished work**, not forcing people to run continuously at 100% capacity.
- **Respecting people**, enabling feedback and improvement rather than using "waste" as a negative label against staff.

A change that increases Done task counts while **raising enrollment data errors, on-call hours, or support testing burden** cannot be called an improvement just because dashboards look prettier.

## 2. Value, Value Streams, and Five Lean Principles

### 2.1. Value Is Defined from the Recipient's Perspective

On an online learning platform, learners rarely ask for "three new endpoints" or "twelve database tables." They want to **find a fitting course, enroll successfully, and know for sure they can join**.

| Team Activity | Output | Value / Risk to Verify |
|---|---|---|
| Build enrollment API | Endpoint and code | Does it enroll learners accurately? |
| Write test for two users racing for last seat | Test cases and CI results | Does it prevent over-capacity data corruption? |
| Build status lookup screen | UI | After a timeout, do learners see true status? |
| Add status meeting | Meeting notes/session | Did it unblock any decision or dependency? |
| Re-run flaky tests manually multiple times | Labor hours and logs | Is it masking underlying instability? |

**Output does not equal outcome.** A shipped feature is an output; learners reliably completing the task themselves is the outcome to observe.

### 2.2. Five Commonly Used Lean Principles

| Principle | Practical Meaning | Question for Agile Teams |
|---|---|---|
| **Specify value** | Understand needs, outcomes, and user-protection conditions. | What value makes this PBI worth doing? |
| **Identify the value stream** | See every step from demand to value delivery, including waits and rework. | Where do learners have to wait? |
| **Create flow** | Reduce interruptions, redundant handoffs, big batches, and blockers. | Can value move more smoothly through the system? |
| **Establish pull** | Start new work only when capacity and intake conditions align. | Why start new items while current items are not Done? |
| **Pursue perfection** | Repeat cycles of observation, hypothesis, experiment, and learning. | Did the change genuinely improve outcomes? |

"Perfection" is **a direction of continuous improvement**, not a promise the system will never have bugs. Do not wait to solve every problem before shipping a useful Increment, yet never normalize severe defects.

### 2.3. How Value Stream Differs from Workflow

- **Workflow** describes steps for processing work, e.g., Ready → Developing → Review → Verify → Done.
- **Value stream** spans the broader chain connecting demand to value—e.g., learner faces a problem → demand logged → solution picked → built/verified → released → user uses it → feedback learned.
- **Value Stream Mapping (VSM)** visualizes steps, times, queues, handoffs, information flows, and problems to locate improvement opportunities.

A team can have a crisp Kanban board measuring only **start of coding to merge**, missing weeks spent waiting on business decisions beforehand or release gates afterward. VSM helps ask: **which boundaries must we see to understand real value?**

### 2.4. Three Activity Categories in VSM

A pragmatic classification:

1. **Direct value-adding:** changes valued by users/customers, e.g., accurate enrollment behavior.
2. **Non-direct yet currently necessary/mandatory:** security testing, data reconciliation, legal approvals, or risk-based logging.
3. **Reducible or removable waste:** waiting for existing information nobody shared, re-entering identical data repeatedly, fixing unclear-contract bugs, or managing unnecessary queues.

Not every technical task **invisible to users** is waste. Refactoring, testing, observability, maintenance, and skill-building are often **essential investments enabling reliable future value**.

## 3. Three Sources of Lean Problems: Muda, Mura, Muri

### 3.1. Muda — Waste

**Muda** is activity consuming resources without creating value or without being necessary in context. In software, many forms of muda are subtle:

- Waiting for someone else to review.
- Re-running tests due to unstable environments.
- Building features nobody uses.
- Manually copying docs from automated sources that already exist.
- Reworking API contracts because nobody aligned early.

When spotting muda, ask **"why did the system produce it?"** instead of **"who caused the waste?"**

### 3.2. Mura — Unevenness, Fluctuation

**Mura** is unevenness in workflow or demand:

- PBIs wait for refinement early in the Sprint, then pile into test/merge at Sprint end.
- Every team sends review requests Friday afternoon.
- Urgent incidents cut in when regular WIP is already maxed.
- Vendors grant sandbox access one day a month, creating huge integration batches.

Mura drives queues and stress. Yet not all variability is avoidable: knowledge work and user demand carry uncertainty. The goal is **making unevenness visible and tuning capacity, batches, policies, and appropriate reserves**.

### 3.3. Muri — Overburden

**Muri** is demanding more than the sustainable capacity of people or systems:

- One single reviewer must approve PRs for three teams.
- On-call engineer fights outages all night yet is forced to finish the full Sprint plan.
- CI runners queue endlessly under excess load.
- A team opens many PBIs simultaneously and constantly context-switches.

Pushing utilization near 100% **never guarantees faster completion**. Under variable flow, lacking slack to absorb variation enlarges queues, slows feedback, and raises pressure.

### 3.4. Three Related Yet Distinct Concepts

~~~mermaid
flowchart LR
    A["Mura: lumpy work / variability"] --> B["Muri: overload at a point"]
    B --> C["Muda: waiting / rework / context switching"]
    C -. "Weak feedback compounds buildup" .-> A
    D["Improve flow, WIP, capacity, and quality"] -. "Reduces all three" .-> A
    D -. "Reduces all three" .-> B
    D -. "Reduces all three" .-> C
~~~

This shows **plausible relationships**, not an iron law that mura always causes muri. A team must **observe real data and conditions** before assigning causes.

### 3.5. Respect for People Is a Boundary on Improvement

A "waste-cutting" experiment forcing Developers to skip breaks, work continuous overtime, or suppress defect reports merely **shifts cost from one metric onto health and quality**. Evaluate improvements alongside workload, safety to ask for help, focus time, and long-term quality.

## 4. The Seven Classic Wastes and the Commonly Added Eighth

Lean manufacturing names **seven wastes**: transportation, inventory, motion, waiting, overproduction, overprocessing, and defects. Many improvement programs add an eighth: **unused human talent/capability**. Mapping these to software is **a discussion tool**, not a single mandatory standard.

| Waste | Software Expression | Signals to Watch | Example Countermeasure |
|---|---|---|---|
| **Transportation** | PBIs bounce across teams; info hops systems; each group re-explains context. | Many handoffs, ping-ponged tickets. | Cross-functional teams, clear contracts, shared refinement. |
| **Inventory** | Oversized unvalidated backlog, stale PRs, many half-done features, code awaiting release. | WIP, item age, unfinished count, long-lived branches. | Limit WIP, finish before starting, shrink batch sizes. |
| **Motion** | Devs hunt logs, permissions, docs, builds, asking multiple places for status. | Info-search time, frequent context switches. | Better traceability, colocated docs, self-service. |
| **Waiting** | Waiting on reviews, CI, environments, decisions, partners. | Blocked time, queue age, PBI idle time. | Early clarification, buffer capacity, clear policies. |
| **Overproduction** | Building unverified features, generating reports nobody reads. | Unused features, backlog growing untied to outcomes. | Early feedback, purposeful MVP/slices, value ordering. |
| **Overprocessing** | Redundant approval loops, manual data reformatting, duplicate tests adding zero detection. | Steps adding no new decision or evidence. | Clarify control goals, automate fittingly. |
| **Defects** | Wrong business logic, contract bugs, flaky tests, duplicate enrollments, broken auth. | Rework, escaped defects, outages, bounce-backs. | TDD, CI, risk-based tests, DoD, early reviews. |
| **Unused talent** | Staff spotting bugs stay silent; skills go unused; top-down decrees. | Ignored ideas, skill bottlenecks, unheard builders. | Self-management, pairing, learning, servant leadership. |

### 4.1. Transportation Differs from Motion

In software contexts:

- **Transportation** mainly concerns **handing off outputs, data, or ownership between groups/locations**.
- **Motion** focuses on **unnecessary effort searching, navigating, switching tools, or hunting info while working**.

For instance, passing a ticket QA → backend → DBA → support is **transportation/handoff**. A Developer spending 40 minutes hunting the right dashboard, access, and logs to debug an error is **motion/search overhead**. Both can appear together.

### 4.2. Inventory in Software Is Not Just "Unused Code"

Unfinished items waiting include:

- PBIs started yet not meeting DoD.
- Long-lived unintegrated code branches.
- PRs awaiting reviewers.
- Unvalidated product assumptions.
- Finished features unable to release due to conditions.
- Queues of regression bugs.

Do not treat **every unselected PBI in the Product Backlog** identically to WIP; the **Product Backlog** reflects ordered needs and options, whereas **WIP** requires defined workflow start/finish boundaries. A huge backlog carries maintenance costs and staleness risk, yet stays distinct from started work.

### 4.3. Overproduction and Overprocessing Can Be Confused

- **Overproduction:** building *something lacking matching demand* or too early—e.g., building ten registration-page variants with zero evidence users need them.
- **Overprocessing:** adding *excessive steps/polish* to an already chosen demand without adding needed value or assurance—e.g., building three identical reports from the same data because departments want different layouts unnecessarily.

A secure system may require layered checks; **do not label security testing overprocessing merely because it takes time**. Ask whether the step independently detects/cuts risk and is a mandatory obligation.

### 4.4. Defects Often Trigger Other Wastes

One **duplicate enrollment** bug can generate:

1. Support tickets and debugging (**motion/waiting**).
2. Fixes and retesting (**defect/rework**).
3. New PRs waiting for review (**inventory/waiting**).
4. Operations manually fixing records (**handoff/overprocessing**).
5. Learners losing trust and abandoning enrollment (**poor outcome**).

Stopping defects at the source often **eliminates an entire downstream waste chain**, not merely turning one quality report green.

## 5. When Is an Activity Necessary Rather Than Waste?

### 5.1. Mandatory Controls Must Be Analyzed Accurately

| Activity | Potentially Necessary Because | Right Way to Improve |
|---|---|---|
| Authorization checks | Protects learner data. | Automate auth tests, clarify policy early; **never skip checks**. |
| Concurrency testing | Protects seat capacity and transaction integrity. | Build reliable test envs/data, test early. |
| Reviewing sensitive changes | Reduces security/compliance risk. | Clarify inputs, authorized owners, timely feedback. |
| Recording decision logs | Traces long-impacting decisions. | Keep brief, link sources, avoid duplicate text. |
| Hard technical training | Reduces long-term dependencies and bugs. | Pair on real work, learn on demand. |
| Reserving incident capacity | Protects operations and recovery. | Reserve capacity, clear support channels and runbooks. |
| Refactoring | Preserves safe changeability. | Keep small, test-backed, tied to risk and future value. |

"Not directly building a feature" **does not equal waste**. Lean looks at **whole-system value and risk costs**, not raw keyboard hours.

### 5.2. Classification Requires Real Context

A refinement session can be:

- **Value-enabling** if it catches full-seat rules early and prevents costly bugs.
- **Overprocessing** if content is already settled and nothing new arose.
- **Waiting** if decisions keep slipping to the next meeting simply because an authorized person is absent.

Inspect **evidence of what the activity actually contributes** and what changes cut overhead while preserving benefits.

## 6. Selecting a Value Stream to Map (Value Stream Mapping)

### 6.1. Define Start and End Boundaries

If the goal is improving course-enrollment value delivery, boundaries might be:

**Start:** team selects a demand understood well enough to begin work.

**End:** eligible users can execute enrollment accurately on the released product per policy.

This is only one option. To study **idea-to-value lead time**, start earlier when the problem is logged. To study **development cycle time**, use Started → Done per Definition of Workflow. Never compare metrics across mismatched boundaries and claim productivity rose.

### 6.2. Units of Measurement Must Be Consistent

Pick one unit type:

- **Vertical-slice** PBIs on the same journey.
- Defect fixes of comparable severity.
- Software changes from code commit to production.
- Support requests from intake to resolution.

**Never mix unclassified** one-day small PBIs with three-month data migrations into one average describing "the value stream."

### 6.3. Follow a Real Item Through Every Step

A VSM should capture:

1. Where value-creating activity happens at each step?
2. When an item **enters a queue** and when someone starts it?
3. How long direct work (**touch/process time**) takes?
4. How long waiting takes by definition?
5. Who receives the output or holds decision authority?
6. Which bounce-backs/defects/rework loops occur?
7. How many items sit waiting at each step?
8. Which safety policies or constraints must hold?

Check ticket history, PRs, CI, environments, logs, and interview builders. A map drawn solely from **idealized process docs** often misses real queues.

### 6.4. Gemba in Software Development

**Gemba** means going to where work actually happens. In software, that can mean:

- Following one PBI from selection to verification on an integrated build.
- Watching Developers hunt information when a test turns red.
- Sitting with QA to see why a scenario gets retested repeatedly.
- Observing support handle "did enrollment succeed?" using permitted data.
- Observing learners perform tasks in consented usability sessions.

The purpose is **understanding the system and helping builders solve problems**, not hunting "wasteful individuals" to blame.

## 7. Current-State Value Stream Map: Seeing Both Work Time and Wait Time

### 7.1. An Illustrative Value Stream

Consider a business slice: **logged-in learners can enroll in an available free course, with accurate status and required quality checks**.

A team inspected several similar items and built **an illustrative example** of a sequential flow below. These figures are **not real project data**; they teach mapping and calculation.

| Step | Touch/Process Time | Waiting/Queue Time | Why Waiting Occurs in Example |
|---|---:|---:|---|
| **1. Clarify demand** | 0.5 days | 2 days | Waiting for right decision-maker or refinement session. |
| **2. Align contract/design** | 0.5 days | 2.5 days | Web and API bounce questions multiple rounds. |
| **3. Develop slice** | 1.5 days | 2 days | Too many open items, context switches, missing env. |
| **4. Review and CI** | 0.5 days | 1.5 days | PR waits for reviewer; CI runners queue. |
| **5. Integrate and verify** | 1 day | 3 days | Sandbox/test data unready; contract bugs caught late. |
| **6. Release and verify** | 0.5 days | 2 days | Waiting for allowed window and release approver. |
| **Total, assuming sequential** | **4.5 days** | **13 days** | **17.5 calendar days / agreed time unit**. |

In this example, intervals **do not overlap** and share one unit. In real life if steps run concurrently, active and wait durations cannot simply sum into lead time where they overlap.

### 7.2. Value Stream Map with Both Time Types

~~~mermaid
flowchart LR
    A["Clarify demand<br/>Work 0.5 | Wait 2"] -->
    B["Contract<br/>Work 0.5 | Wait 2.5"] -->
    C["Develop<br/>Work 1.5 | Wait 2"] -->
    D["Review / CI<br/>Work 0.5 | Wait 1.5"] -->
    E["Integrate / verify<br/>Work 1 | Wait 3"] -->
    F["Release / verify<br/>Work 0.5 | Wait 2"]
~~~

In Markdown/Mermaid, this diagram shows **illustrative order and times**, not proof every real change travels purely linearly. Real VSMs should also annotate **rework loops**, queue counts, decision-makers, constraints, and uncertainty.

### 7.3. Calculating Flow Efficiency

A common formulation:

\[
\text{Flow efficiency}
=\frac{\text{Active/process time}}{\text{Total elapsed time}}\times100\%.
\]

Applying to the **sequential example with consistent active-time definitions**:

\[
\frac{4.5}{4.5+13}\times100\%
=\frac{4.5}{17.5}\times100\%
\approx25.7\%.
\]

In this **illustrative model**, roughly one-quarter of elapsed time from start to finish is direct hands-on work, while the remainder sits waiting under the chosen breakdown.

**Cautions when interpreting:**

- The 25.7% figure is **not an employee productivity score**.
- An "active" window may include testing or mandatory controls; never delete them to boost the ratio.
- When steps overlap, define **elapsed time** cleanly rather than summing parallel person-days into calendar days.
- A higher ratio alone does not prove **customers get more value**; verify quality, reliability, and outcomes.
- Different workflows cannot compare flow efficiency fairly if time definitions differ.

### 7.4. Pick Bottlenecks with Evidence, Not Gut Feel

From the table, the team can form hypotheses:

1. Is **3-day integration wait** caused by sandbox/test data?
2. Is **2.5-day contract wait** caused by unclear decisions or business examples?
3. Is **2-day release wait** a mandatory window or an improvable approval schedule?
4. Is **2-day development wait** tied to high WIP and context switching?

Never conclude "testers are the bottleneck" simply because Verify shows high wait time. The real cause may be **environments, PBI slicing, or late merging**.

### 7.5. Show Rework Loops on the Map

~~~mermaid
flowchart LR
    A["Refinement"] --> B["Code + review"]
    B --> C["Integration test"]
    C --> D{"Meets behavior and DoD?"}
    D -- "No: contract mismatch, data bug" --> B
    D -- "Yes" --> E["Qualifying Increment"]
~~~

If a PBI loops through **Code → Verify → Rework** three times, timing only "the final pass" hides the cost of late learning. VSM must show rework loops and causes, not just the sunny-day path.

## 8. Designing a Future-State VSM: System-Level Improvement

### 8.1. Do Not Draw a Future State by Deleting Mandatory Steps

A good future-state map answers:

1. Which steps **add no value and are non-mandatory** and can be removed?
2. Which steps must **stay** for quality, data, permissions, or compliance?
3. Can we **automate/shift verification earlier** instead of reworking later?
4. Can we **shrink queues** by pulling fewer items and helping finish?
5. Can we **cut batch size** or adjust team/contract design for fewer handoffs?
6. If wait drops at one step, will WIP pile up at another?

You do not need an immutable "standard Lean process." A future state is **an improvement hypothesis to test and adjust**.

### 8.2. A Controlled Future-State Proposal

For example, the team tries:

- Short **Three Amigos** clarification with the right people before starting risky PBIs.
- Writing business examples and API contracts early, backed by **contract tests**.
- Limiting WIP, prioritizing finishing waiting items.
- Risk-based tests and frequent integration, provisioning test data/envs via approved templates.
- Automating fitting review checks while **keeping mandatory reviews**.
- Preparing release readiness during construction, not on the final day.

A **hypothetical target state** (not a guaranteed forecast) could be:

| Step | Target Active Time | Target Waiting Time | Trial Improvement |
|---|---:|---:|---|
| **1. Clarify** | 0.5 days | 0.5 days | Decisions and acceptance examples settled early. |
| **2. Contract** | 0.5 days | 0.5 days | Crisp contracts, fewer follow-up loops. |
| **3. Develop** | 1.25 days | 1 day | Smaller slices, lower WIP, fewer context switches. |
| **4. Review/CI** | 0.5 days | 0.5 days | Small PRs, authorized backup reviewers, reliable CI. |
| **5. Integrate/test** | 0.75 days | 1.5 days | Early verification, automated tests, stable envs. |
| **6. Release/verify** | 0.5 days | 1.5 days | Readiness upfront while honoring mandatory windows/approvals. |
| **Target total, sequential assumption** | **4 days** | **5.5 days** | **9.5 days**. |

Target flow efficiency under the same formula:

\[
\frac{4}{9.5}\times100\%\approx42.1\%.
\]

And modeled lead-time reduction:

\[
17.5-9.5=8\text{ days}.
\]

These **are hypothetical design targets for learning goals**, not promises that capping WIP and adding contract tests automatically shaves off exactly eight days. In real trials, observe many comparable items and guardrails.

### 8.3. Tell Real Improvement from "Shifting the Queue"

Example:

- Frontend cuts review wait from 2 days to 0.5 days.
- Backend must rush-review every contract and builds a 5-day queue.
- Total time from need to usable product **does not fall**.

That may be **local optimization**, not Lean value-stream improvement. Measure **end-to-end**, watch provider burden, quality, and support before keeping a change.

### 8.4. Risk-Ordered Improvement Roadmap

Do not alter every step at once if unnecessary. Move from:

1. Observing real data.
2. Picking one large, recurring, improvable queue.
3. Formulating a mechanism hypothesis.
4. Testing in a small scope with unchanged DoD.
5. Comparing outcomes and confounders.
6. Keeping/adjusting/reverting, then picking the next bottleneck.

Improving one step often causes **another step to emerge as the new bottleneck**. That is normal as system capability evolves.

## 9. WIP, Queues, and Capacity Limits

### 9.1. Why Everyone Being Busy Does Not Mean Work Finishes Fast

Suppose a team of 4 Developers has 12 open PBIs:

- Each person switches across several items daily.
- Reviews get a giant PR batch at week's end.
- Integration tests wait for multiple changing versions together.
- When one item blocks, the builder pulls a new item instead of unblocking.

**High open counts** create an illusion of productivity, yet value arrives only when **items meet Finished/Done conditions**. High WIP lengthens queues, raises context switching, and delays defect discovery.

### 9.2. Push and Pull

- **Push:** pushing more work into a step regardless of whether downstream capacity exists—e.g., opening new user stories while Verify holds 10 items.
- **Pull:** a step with fitting capacity **pulls** the next item under explicit policy. When WIP is full, the team helps finish, unblocks, and improves quality instead of opening more.

**Pull does not mean Developers can never touch new work if one item is blocked.** Teams need policies covering blockers, urgency, work types, dependencies, and capacity; the aim is preventing overload, not creating idle waits.

### 9.3. WIP Limits Are Operational Hypotheses, Not Magic Numbers

Suppose a team trials **WIP limit = 4** across Developing + Verify:

1. Define explicitly which items count inside the zone.
2. When full, prioritize helping reviews/tests or unblocking existing items.
3. Keep authorized rules for incidents or urgent work.
4. Make limit breaches and reasons visible.
5. Track work item age, cycle time, throughput, quality, and workload.
6. Adjust if data fails to support the hypothesis.

The number **4** is illustrative, not a universal Kanban level. Capping WIP often makes **bottlenecks surface** before metrics start improving.

### 9.4. What to Do When WIP Is Full

~~~mermaid
flowchart TD
    A["Someone is ready to work"] --> B{"Is there space in relevant WIP zone?"}
    B -- "Yes" --> C["Pull priority item per policy"]
    B -- "No" --> D["Inspect open/blocked/waiting items"]
    D --> E{"Can we help finish safely?"}
    E -- "Yes" --> F["Review, pair, test, clear blockers"]
    E -- "Not yet" --> G["Surface impediment, improve capability; handle valid exceptions"]
    F --> H["Item reaches Finished criteria"]
    H --> C
    G --> B
~~~

This guides action; **never pressure staff beyond capacity or skip safety steps** just to "clear the board."

### 9.5. Little's Law and Conditions for Applicability

In a relatively stable workflow system sharing consistent boundaries and meeting applicability assumptions, **Little's Law** relates average WIP, average completion rate, and average time in system:

\[
\overline{\text{WIP}}\approx
\text{Throughput rate}\times\overline{\text{Cycle time}}.
\]

If a steady stream averages **8 open PBIs** and finishes **4 PBIs/week**, average cycle time approximates:

\[
\overline{\text{Cycle time}}\approx\frac{8}{4}=2\text{ weeks}.
\]

This **does not** mean every PBI finishes in exactly two weeks, or cutting WIP in half immediately doubles speed. Stability, boundary consistency, arrival/departure balance, and consistent measurement must hold. Never extrapolate a short incident-heavy Sprint as a rigid delivery law.

### 9.6. Watch Unfinished Items Too

**Cycle time** typically measures Finished items. If a very old blocked item sits unfinished, it stays absent from completed cycle-time stats. Add:

- **Work item age:** age of Started items not yet Finished.
- **Blocked time:** duration unable to progress per logged conditions/sources.
- **WIP:** count of open items across states.
- **Throughput:** completions in a measurement window.

A team can close lots of tiny items to brag about pretty cycle times while leaving a major PBI rotting. Lean looks at **the whole system**, not cherry-picked easy items.

## 10. Shrinking Batch Size, Handoffs, and Context Switching

### 10.1. Big Batches Delay Feedback

A team bundling eight PBIs onto one branch, waiting for all backend work before merging/frontend/testing, risks:

- Hard to pinpoint which change broke a contract.
- Heavy review burden on huge PRs.
- Integration bugs appearing weeks later.
- Bug fixes colliding with code from other features.
- Users seeing value only after the entire batch clears the pipeline.

Splitting into **small vertical slices** enables earlier integration and verification. Yet **small never means dropping half the safety rules**. User slices marked complete must satisfy DoD and business constraints.

### 10.2. Example of Slicing a User Story by Value

An oversized epic:

> "Build complete registration, payments, emails, analytics, and study-schedule system."

Candidate slices:

| Slice | Value and Risk | Quality Notes |
|---|---|---|
| **View available courses** | Learners make informed decisions. | Data cannot mislead; public permissions aligned. |
| **Enroll in free course** | Learners reserve valid seats. | Prevent over-capacity, duplicates; proper permissions and transactions. |
| **Check status after timeout** | Learners avoid opening support tickets just to check results. | Never report false success or leak data. |
| **Confirmation email upon approval** | Gives learners another channel. | Idempotent delivery, correct address/privacy, failure handling. |
| **Paid course checkout** | Opens another value model. | Transaction risks and compliance obligations need dedicated design. |

If **confirmation emails** are mandatory in the real product, you cannot casually split them off to call an Increment Done. Clarify Product Goal, acceptance criteria, DoD, and applicable policies.

### 10.3. Cut Handoffs Through Cross-Functional Collaboration

Improvements to test:

- Product Owner, Developers, and testers align examples before coding.
- API and UI settle contracts and error payloads early.
- Pair/swarm on one high-risk PBI rather than many separate tasks.
- One capable person handles multiple steps with proportionate review.
- Bring CI/contract/integration tests early instead of "tossing to QA" at the end.
- Working agreements specify decision rights and escalation paths.

Never eliminate **mandatory independent checks** just to reduce handoff counts. For critical data/security gates, improve **inputs, tooling, traceability, and response schedules** rather than deleting accountability.

### 10.4. Cutting Context Switching Does Not Mean Refusing to Help Others

**Context switching** hurts when someone juggles multiple complex tasks mentally. Yet timely collaboration can **shorten total completion time**. The contrast lies between:

- Unintentional thrashing across multiple half-done tasks due to queues (typically Muri/Muda).
- Brief focus to **help finish a blocked item**, lowering overall team WIP (often helpful).

Judge by whole-flow outcomes and sustainable workload rather than labeling every collaboration switch bad.

## 11. Build Quality at the Source Rather Than Pushing Defects Downstream

### 11.1. Quality at the Source

A core Lean idea is **preventing or catching defects right where they arise**, rather than letting them travel downstream to be fixed expensively later.

Software examples:

- Clarifying business examples before coding.
- Writing tests for duplicate-enrollment prevention.
- Using strong types/validation and proper data constraints.
- Running CI on small edits and fixing red mainline fast.
- Running contract/integration tests before release.
- Monitoring production signals and permission-related data errors.

### 11.2. TDD, CI, and Refactoring Protect Flow

If every edit breaks existing features, flow stops even with strict WIP limits. **TDD/unit tests** guard local rules, **CI** checks integration, and **refactoring** keeps code changeable.

They never replace **integration, concurrency, or permission testing**: unit tests alone cannot prove two concurrent DB requests will not double-book the last seat.

### 11.3. Illustrative Gherkin Verifying Enrollment Behavior

~~~gherkin
Feature: Reliable free course enrollment

  Scenario: Learner enrolls in a course with open seats
    Given learner A is logged in and eligible
    And course X has open seats
    When A enrolls in course X
    Then the system persists exactly one active enrollment for A
    And A receives confirmation matching persisted state

  Scenario: Resubmitting request after lost response
    Given A's initial enrollment request committed successfully
    And the response to A was interrupted
    When A retries via the system's mechanism
    Then no duplicate active enrollment is created for A in course X
    And A can verify the true state

  Scenario: Two learners race for the last seat
    Given course X has exactly one remaining seat
    When two eligible learners enroll concurrently
    Then at most one new enrollment is confirmed
    And active enrollments never exceed course X's capacity

  Scenario: Learner looks up another user's status
    Given learner B lacks permission to read A's private enrollment
    When B requests A's enrollment status
    Then the server denies access
    And exposes none of A's private data
~~~

This is an **illustrative behavior spec**, not an executable test on its own. Developers implement tests against suitable systems, data, and environments, preserving mandatory checks in Definition of Done.

### 11.4. Reducing Defects Takes More Than Adding Test Counts

Duplicate enrollments can stem from:

- Specs omitting retry behavior.
- Missing DB uniqueness constraints.
- Concurrency logic lacking safe transactions.
- UI treating timeouts as guaranteed failures.
- Testing covering happy paths only.

**Adding hundreds of identical unit tests** may leave real risks untouched. Identify **failure mechanisms**, pick fitting designs/tests, and verify on integrated builds.

## 12. Lean Is Not Just Delivery Optimization: Avoid Building Worthless Features Well

### 12.1. A Perfect Delivery Pipeline Can Still Build the Wrong Product

Suppose a team ships an analytics dashboard in three days with zero bugs. Yet admins ignore it because they needed alerts for nearly full courses. Without understanding demand, the team **optimized shipping low-value output fast**.

That is **overproduction** from a product lens, despite smooth delivery flow.

### 12.2. Discover Value Through Early Feedback

A loop can look like:

~~~mermaid
flowchart LR
    A["Observe user problem"] --> B["Value hypothesis"]
    B --> C["Slice / prototype / safe experiment"]
    C --> D["Measure behavior and feedback"]
    D --> E{"Hypothesis supported?"}
    E -- "Partially / unclear" --> B
    E -- "Yes" --> F["Controlled expansion"]
    F --> A
~~~

For example, before building a complex enrollment UI, the team can:

- Observe where learners actually struggle step by step.
- Run non-leading interviews and inspect privacy-protected support tickets.
- Test a prototype to refine timeout messaging.
- Ship one verified slice within permitted scope.
- Track self-completion rate, errors, support contacts, and qualitative feedback.

**Prototypes never replace safe production system evidence**, especially for permissions, data, and payments.

### 12.3. Product Goal and Cost of Delay

A long Product Backlog holds diverse demands. Lean asks about **value and wait impact**:

- If fixing duplicate enrollments slips further, what damage/risk grows?
- If an unused dashboard slips two weeks, what real impact occurs?
- Without CI reliability, how much rework and outage cost keeps accruing?
- Which dependencies need early prep so future goals do not stall?

**Cost of Delay** frames the economic impact of waiting. Do not invent fake exact dollar figures lacking data; use transparent estimates, compare risks, and update as you learn.

### 12.4. Use Practices Rather Than Turning Lean into a Closed Framework

Lean helps **pick which problems to improve**. Scrum, Kanban, or XP supply concrete practices:

- Scrum: inspect–adapt cycles and accountability for Increments.
- Kanban: WIP visibility, flow, policies, queue limits.
- XP: practices cutting defects and integration delay.

No need to "convert to Lean" like swapping a framework logo when the team can **apply Lean principles to practices already working**.

## 13. End-to-End Scenario: Improving the Course-Enrollment Value Stream

### 13.1. Context: Everyone Busy Yet Learners Wait Long

An edtech product team owns free-course enrollment journeys. After several releases, they observe:

- More user stories started than reach Done.
- APIs and UI frequently merge at Sprint end.
- Many PRs wait on one authorized reviewer.
- Integration suites often lack valid test data.
- Post-release, support gets tickets asking "did my enrollment go through?"
- Product Owner struggles to tell **when behavior is genuinely user-ready**.

This is an **illustrative scenario**, not real company data. Separate observed symptoms from unverified causes.

### 13.2. Start from User Outcomes

**Desired state:**

> Eligible learners can self-enroll in available free courses, see accurate status under normal network conditions, and self-verify results if responses drop—without duplicate enrollments, overbooking, or unauthorized access.

Candidate **outcome indicators**:

- Rate of learners completing self-enrollment as defined.
- Status-inquiry tickets across a defined sample of active attempts.
- Data corruption/overbooking or unauthorized-access incidents.
- How well learners understand notices, via consents/observations.

These differ from internal flow metrics. Teams need **both** to verify they deliver value **both early and reliably**.

### 13.3. Follow a PBI from Selection to User Adoption

A value stream might trace:

~~~mermaid
flowchart LR
    A["PBI selected"] --> B["Refinement"]
    B --> C["UI/API contract"]
    C --> D["Develop & CI"]
    D --> E["Review"]
    E --> F["Integrated verification"]
    F --> G["Release"]
    G --> H["Learner usage"]
    H --> I["Support / feedback"]
    F -. "Business / API bug" .-> C
    H -. "Real-world bug" .-> I
    I -. "Backlog / improvement" .-> B
~~~

Watch not just column times, but also:

| Stream Segment | Real Observations to Gather | Lean Question |
|---|---|---|
| PBI selected → clarified | Decision wait times, follow-up question counts | Why start before examples are clear? |
| Contract → code | Schema-change rounds, owners | Can shared examples reduce handoffs? |
| Code → review | PR size, reviewer wait, bounce-backs | Is the reviewer overloaded or PRs too huge? |
| Review → integration test | Environment readiness, flake rate, first real test timing | Why does integration evidence arrive so late? |
| Done → release | Mandatory windows, ops handoff work | Can early readiness cut this wait? |
| Release → users | Completion rate, real errors, support tickets | Did we ship what users actually needed? |

### 13.4. Root Causes Require Evidence

Suppose the team initially blames **"slow QA"** because cards linger in Verify. Real observation reveals:

- QA gets one huge batch at Sprint end.
- Many PBIs lack proper test data.
- Full-course API error responses vary inconsistently.
- Concurrency tests get designed only after coding.
- One shared staging environment serves multiple teams.

A sharper hypothesis is that **large batches, late clarification, and unready test infrastructure** cause waiting and rework. Even that hypothesis must be checked against item history, CI logs, and trials.

### 13.5. Wastes Linked to Symptoms

| Symptom | Potentially Linked Wastes | Mechanism to Check |
|---|---|---|
| UI and API disagree on full-course errors | Defects, transportation, overprocessing | Contracts/acceptance examples arrived late. |
| High open PBIs and late Sprint-end testing | Inventory, waiting, mura/muri | High WIP, no finish-first policy. |
| Everyone hunts dashboards/builds | Motion | Scattered docs/observability, unclear permissions. |
| Every PR waits on one specialist | Waiting, muri | Review rights and backup coverage misaligned. |
| Users ask support after timeouts | Defects/rework and possibly overprocessing | Unclear status or missing safe lookup path. |
| Extra features lack usage evidence | Overproduction | Discovery failed to verify value. |

**One symptom can involve multiple wastes.** The table prompts inquiry; it does not replace root-cause analysis.

### 13.6. Pick One Small Improvement Experiment

The team hypothesizes:

> If we **clarify enrollment, retry, and full-seat states before coding**, and write contract/integration examples during refinement, waiting and rework at Verify will drop because component mismatches surface early; **DoD and permission/data tests must not be lowered**.

An experiment across **two comparable PBIs**, when conditions permit:

1. PO, Developers, tester, and API lead pick key acceptance examples.
2. Document contracts for success, already enrolled, no seats, unauthorized, timeout.
3. Write contract tests and prepare test data/envs early.
4. Slice work into small PRs and integrate frequently.
5. Track Verify wait time and contract-mismatch rework loops.
6. Monitor security/concurrency tests and post-release bugs as **guardrails**.

Do not reorganize the whole company or buy new tools immediately to test this hypothesis.

### 13.7. Hypothetical Post-Trial Evidence

| Signal | Baseline Period (Hypothetical) | Trial Period (Hypothetical) | Cautious Reading |
|---|---|---|---|
| Comparable PBIs Finished | 8 | 9 | Small count; cannot infer whole-team speed. |
| Median Verify wait time | 3 days | 1.5 days | Signal of smaller queue; verify work type and env. |
| Logged contract-fix rounds | 6 | 2 | Contract-first may help, though confounders exist. |
| Median cycle time | 12 days | 9 days | Suggests end-to-end improvement within sample. |
| Severe data bugs observed | 0 | 0 | Small sample cannot prove zero remaining risk. |

This is **teaching data to practice analysis**. Check whether capacity, holidays, PBI types, counting rules, or neighbor-team support changed. If only two PBIs used the new practice, do not treat the entire trial period table as the effect of two PBIs without filtering; keep **observation scope and intervention scope aligned**.

### 13.8. Post-Trial Decisions

Options:

- **Keep** example clarification and contract tests if evidence holds, risk stays acceptable, and overhead fits.
- **Adjust** if meetings run too long or the same mismatch recurs.
- **Trial on another PBI group** if uncertainty persists.
- **Revert an ineffective step** if it adds process without cutting waits or bugs.

Then inspect the **next bottleneck**: if Verify speeds up while releases still stall two weeks on environments, shift the next improvement cycle to release readiness instead of over-optimizing a step that is already healthy.

## 14. Running a Valuable Value Stream Mapping Session

### 14.1. Invite the Right People and Scope

A VSM session benefits from people who **actually see each segment of the flow**:

- Product Owner / someone knowing goals and user feedback.
- Developers writing, reviewing, integrating code.
- Testers or quality leads.
- Platform/CI/ops if queues sit at environments or releases.
- Support/user reps if post-release outcomes need visibility.
- Risk/partner owners if critical constraints sit outside the team.

Every manager need not attend every session. **Missing the people doing the actual work** skews reality far worse than lacking pretty charts.

### 14.2. Reference Workshop Flow

**Step 1 — Lock the question:** e.g., "why does an enrollment slice take so long from Started to usable?" Never start with "prove QA is the bottleneck."

**Step 2 — Pick real sample items:** grab representative items including blocked or reworked ones, not just smooth ones.

**Step 3 — Map steps and milestones:** identify inputs, outputs, transition rules, decision-makers, and data sources.

**Step 4 — Capture work and wait times:** touch time, queue time, WIP, blockers, rework loops; flag missing data.

**Step 5 — Spot Muda/Mura/Muri:** tag as hypotheses, asking for systemic roots and mandatory controls.

**Step 6 — Pick one improvement direction:** weigh value impact, cost/risk, and small-test feasibility.

**Step 7 — Sketch a conditional future state:** describe new ways, safeguards, and expected changing signals.

**Step 8 — Assign experiment and owner:** set baseline, hypothesis, metrics, guardrails, review date.

**Step 9 — Track with real data:** never stop merely because "we held a VSM."

### 14.3. Ready-to-Use VSM Template

~~~text
Value stream: [Value journey name]
Value recipient: [Who?]
Desired outcome: [Behavior/outcome]
Start: [Started milestone/condition]
End: [Value-received milestone/condition]
Item type: [PBI / defect / service request ...]
Observation window: [From ... to ...]
Data sources: [Board/CI/logs/interviews ...]

Step | Owner | Active time | Waiting time
     | WIP | Transition criteria | Rework / blocker / constraints
...

Total elapsed time: [...]
Total defined active time: [...]
Wait share / measurement limits: [...]
Primary waste hypotheses: [...]
Mandatory controls to keep: [...]
Questions still lacking evidence: [...]

Future state hypothesis: [...]
Small experiment: [...]
Primary metric: [...]
Guardrails: [...]
Owner: [...]
Review date: [...]
Decision: Keep / Adjust / Revert / Continue testing
~~~

### 14.4. Four Common VSM Mistakes

- **Mapping an ideal process**, ignoring real items and hidden queues.
- **Drawing org charts**, failing to trace demand through to user outcomes.
- **Blurring active/wait times and boundaries**, making numbers incomparable.
- **Producing zero experiments**, pinning a diagram into docs and forgetting it.

A simple VSM updated from real work beats a complex map lacking owners or data.

## 15. Choosing Lean Countermeasures: Eliminate, Reduce, Simplify, or Automate?

### 15.1. Never Automate a Step That Should Not Exist

Useful question order:

1. **Is this step needed?** If it adds no value, guards no risk, and is non-mandatory, try removing it.
2. **Can scope/batch size shrink?** Keep only the minimum verifiable slice.
3. **Can it move earlier and self-serve?** Shift feedback closer to where work happens.
4. **Can it be automated safely?** Only once rules are clear and verifiable.
5. **Can bounce-backs shrink?** Design upfront tests/contracts.
6. **Should ownership/architecture boundaries shift?** When dependencies repeat with sufficient proof.

For instance, automating three reminder emails for a redundant approval step **increases notification output** without shortening flow. Ask first whether that approval **is truly required or replaceable by valid automated checks**.

### 15.2. Countermeasure Matrix by Waste Pattern

| Signal | Cause to Verify | Priority Experiment |
|---|---|---|
| PRs wait long in review | Single reviewer, oversized PRs, vague criteria. | Authorized backup reviewers; smaller, risk-clear PRs. |
| Sprint-end integration failures | Late merging, untested contracts, weak test data. | Contract-first, continuous CI, tests from refinement. |
| WIP grows while throughput stalls | Opening items while Verify is clogged. | Limit WIP, swarm to finish, inspect blockers. |
| Support gets repeat timeout questions | Confusing UI notice or missing status lookup. | Observe users, improve statuses, test safe retries. |
| Dashboards go unused | Never validated real demand. | Task interviews, prototypes, test small outcomes. |
| Duplicate data entry across tools | Manual copies and handoff chores. | Single source of truth, valid data-sync automation. |
| Test environment contention | Capacity, access, or provisioning model. | Guardrailed self-service, isolation, scheduling. |
| One specialist constantly overloaded | Siloed knowledge and permissions. | Pairing, task docs, authorized backups. |

A countermeasure needs **a clear causal mechanism**. Do not buy tools just because they "sound Lean."

### 15.3. Select Experiments by Value, Risk, and Learnability

Suppose a team considers three ideas:

| Idea | Value If Right | Risk / Cost | Small-Test Feasibility |
|---|---|---|---|
| Lock API contracts with early examples | May cut rework and waiting | Low–medium, needs right people | High |
| Buy new company-wide work-tracking platform | Unclear if it fixes bottleneck | Huge cost and disruption | Low |
| Delete all integration tests to speed CI | Speeds reports while risking defects | High quality risk, likely invalid | **Unacceptable** |

Prefer small changes with **clear rationale, observable evidence, and guardrails**, over massive reorganizations lacking solid hypotheses.

### 15.4. Theory of Constraints Complements Viewing Bottlenecks

**Theory of Constraints (TOC)** is a related yet **not identical perspective to Lean**: a system has a constraint governing overall throughput. Use this lens to:

1. Identify the **current constraint** from observation.
2. Exploit it sensibly without wasting scarce capacity.
3. Subordinate other steps to system pace rather than flooding the constraint with queues.
4. Consider elevating constraint capacity once evidence warrants.
5. Watch for the next constraint once the system shifts.

For example, if one integration environment is the bottleneck, **doubling new PRs** will not speed testing up. Cut queues, prioritize risk-based tests, or safely expand environment provisioning.

### 15.5. Do Not Optimize Steps Blindly

Doubling review speed while slowing integration testing may leave **whole-flow cycle time** unchanged. Inspect:

- End-to-end VSM.
- WIP and age in adjacent steps.
- Defects, rework, and recovery times.
- Load on supplying teams.
- Post-release user outcomes.

Lean demands **optimizing the system**, not polishing one column or team.

## 16. PDCA/Kaizen: Turning Waste Observations into Verified Experiments

### 16.1. PDCA Cycle

| Step | Question | Output |
|---|---|---|
| **Plan** | What problem? What baseline? Causal hypothesis? Test and risks? | Experiment brief, metrics, guardrails. |
| **Do** | Where did small change run, who acted, what happened? | Execution evidence, plan deviations. |
| **Check** | Did results match predictions? Side effects? Data limits? | Observation vs. hypothesis comparison, uncertainty. |
| **Act** | Keep, adjust, revert, or test another hypothesis? | Decision and next learning step. |

The **PDSA (Plan–Do–Study–Act)** variant emphasizes **studying observations** rather than rubber-stamping pass/fail. Either PDCA or PDSA works as long as hypotheses get genuinely tested.

### 16.2. Hypothesis Template

~~~text
We observed: [events, scope, timeframe, source]
Gap to improve: [current state -> target state]
We hypothesize: [mechanism that may be wrong]

If we try [small authorized change, clear scope],
then [primary metric] will shift as [prediction],
because [expected mechanism].

Baseline: [...]
Primary metric: [...]
Guardrails: [DoD, defects, security, privacy, workload...]
Potential confounders: [...]
Executor / decision-maker: [...]
Review date: [...]
Stop / revert conditions: [...]

Results: [...]
Remaining uncertainties: [...]
Decision and next action: [...]
~~~

### 16.3. Example: Cutting Review Waiting Time

**Hypothetical observation:** over two weeks, 7/12 review-ready PRs waited more than one working day.

**Hypothesis:** if qualified backup reviewers exist and small PRs open early, wait time to useful review will drop by reducing single-person queues and context-reading overhead.

**Trial:** apply to medium-risk PRs for two weeks while preserving mandatory review rules.

**Metric:** Ready for Review → useful review timestamp.

**Guardrails:** post-merge defects, review thoroughness, reviewer load, overtime.

**Learning:** if wait time stays flat while logs show most delay is **waiting on CI**, pivot the hypothesis to CI capacity instead of pressuring reviewers to reply faster.

### 16.4. Falsified Hypotheses Still Deliver Value

A team tries adding a sync meeting to "cut miscommunication," yet:

- Wait times stay unchanged.
- Participants lose focus time.
- Contract mismatches drop only after adding automated tests.

That is a **valuable lesson**: meetings were not the core mechanism. Drop the trial meeting and focus on contracts/integration. Distinguish **controlled, learning-focused experiments** from reckless edits harming users.

### 16.5. Kaizen and Respect for Builders

**Kaizen** emphasizes continuous improvement powered by insights from those doing the work. Support, QA, Developers, Product Owners, and ops spot waste dashboards miss.

Good improvement never:

- Forces whoever reports a bug to fix everything alone.
- Turns waste metrics into lists of "low-productivity" individuals.
- Keeps a bad process just because leadership picked it earlier.
- Forces tiny improvements through extra unnecessary approval gates.

Provide **voice to raise problems, transparency, accountability, and safe experiment bounds**. Respecting people never removes professional responsibility or duty to fix defects.

## 17. Lean Measurement: Avoid Optimizing Metrics Over Value

### 17.1. Three Metric Layers

| Layer | Question | Examples |
|---|---|---|
| **Activity/output** | What did we do? | Wrote contract tests, cut meetings, built automation. |
| **Flow/process** | Is value flowing better through the system? | Cycle time, blocked time, WIP, work item age. |
| **Outcome/quality** | Do users benefit and is the system more reliable? | Self-enrollment completion, fewer data errors, fewer support contacts. |

An experiment can raise integration test counts (**output**) without boosting quality if tests are redundant or flaky. A tweak can slash cycle time (**flow**) by dropping tests while degrading outcomes/quality. Measure layers **aligned to the hypothesis** alongside guardrails.

### 17.2. Consistent Metric Definitions

~~~text
Value stream: Free course enrollment
Item type: Selected vertical-slice PBIs
Started: When Developers begin working the item
Finished: When item meets published Done policy
User lead time: From defined demand milestone to usability
Cycle time: Started to Finished per Definition of Workflow
Work item age: Started to now for unfinished items
Throughput: Finished items per measurement window
Blocked time: Intervals unable to progress due to logged blockers
Flow efficiency: Active time / elapsed time under consistent counting
Quality guardrails: DoD, post-release bugs, data, permissions
User outcome: Learners self-complete/check status as defined
~~~

**Never shift Started/Finished milestones mid-measurement to make numbers look prettier.** If Done policy changes (e.g., from "code merged" to "passes integration tests"), log a **definition break**; before–after numbers are not directly comparable.

### 17.3. Compact Decision-Focused Dashboard Example

| Metric | Purpose | Sensible Use |
|---|---|---|
| Max work item age | Catch long-stuck items | Ask why, help unblock, never punish owner. |
| WIP by step | Spot queues and overload | Test pull policies or add capacity at bottleneck. |
| Cycle time distribution | See completion times and variability | Segment by work type; avoid mean-only views. |
| Throughput over time | Watch completion cadence | Read alongside WIP, age, value, and quality. |
| Blocked time by cause | Prioritize top waste | Verify bottlenecks rather than blaming people. |
| Rework/escaped defects | Guard quality | Check whether speed tweaks introduce new bugs. |
| Self-completion rate | Measure product value | Pair with behavioral insight, support, and privacy. |
| Workload and support load | Protect sustainability | Avoid dumping work onto QA/on-call or overtime. |

Do not build every chart at once. Pick **primary metric, a few causal indicators, and guardrails**, updating as learning grows.

### 17.4. Ways Metrics Get Distorted

- **Velocity becomes a quota:** teams inflate story points without increasing value.
- **Done tickets equal productivity:** splitting fake tiny tasks, dodging hard items.
- **CI speed as sole goal:** disabling slow yet vital tests.
- **Boosting flow efficiency by cutting vital active time:** dropping security reviews to report "less process."
- **Ignoring unfinished items:** Done cycle time looks sweet while vendor-waiting items rot.
- **Ranking dissimilar teams on one leaderboard:** ignoring work types, Done rules, risks, and context.

Metrics exist to **ask questions and learn**, never replacing professional judgment or measuring human worth.

### 17.5. Confounders and Small Data

If cycle time drops from 12 days to 8 days after a WIP limit trial:

- The WIP limit may have cut waiting.
- Later PBIs may have been smaller.
- A reviewer may have returned from leave.
- Test environments may have been fixed concurrently.
- DoD or timestamp rules may have changed.

Honest conclusion:

> "Observed cycle time dropped within the sample under published rules. The WIP limit may have contributed, yet work types, environment changes, and quality must be weighed before claiming a stable effect."

Small samples **can reveal signals to pick the next experiment**, yet never prove absolute causality. When decisions carry heavy consequences, gather proportionate evidence.

## 18. Applying Lean Inside Scrum Without Breaking Scrum

### 18.1. Scrum and Lean Reinforce Each Other

**Scrum** is a lightweight framework helping people, teams, and organizations generate value through adaptive solutions for complex problems. **Lean** helps spot value and waste across the whole system. Scrum rests on empiricism and lean thinking; the two do not compete in most contexts.

| Scrum Element | Lean Thinking Opportunity | Pitfall to Avoid |
|---|---|---|
| **Product Goal** | Ensure teams do not rush building low-value output. | Replacing goal with task or story-point KPIs. |
| **Product Backlog** | Order by value, risk, wait time, and Cost of Delay. | Building every old request merely because it sat long. |
| **Sprint Planning** | Pick Increment-capable goals, watch WIP/dependencies, slice small. | Cramming "capacity" with tasks regardless of Done ability. |
| **Sprint Backlog** | Keep plans visible and adapt toward Sprint Goal as learning grows. | Treating backlog as rigid manager-assigned task list. |
| **Daily Scrum** | Spot blockers, coordinate finishing, shrink queues. | Turning into status reporting to superiors. |
| **Sprint Review** | Inspect real Increments and value feedback. | Reading slides about closed tasks. |
| **Sprint Retrospective** | Pick one measurable waste-cutting experiment. | Listing ideas with zero follow-through. |
| **Definition of Done** | Build quality at the source; prevent downstream bugs. | Lowering DoD to "cut steps" and boost velocity. |

### 18.2. PDCA Retrospective Example

**Observation:** across three straight Sprints, multiple PBIs in Verify missed DoD.

**Hypothesis:** PBIs were split backend–frontend–QA and integrated late.

**Next-Sprint trial:** pick two vertically sliceable PBIs; API and test owners align examples upfront; run early smoke integration tests.

**Measures:** time to first test on integrated build, blocked time, work item age, rework count.

**Guardrails:** keep permission/data consistency tests; no rise in post-release bugs or QA burden.

**Next Retro check:** see if evidence supports the hypothesis; if real bottlenecks trace to broken staging, improve environments rather than adding meetings.

Valuable experiments **need not wait for a new Sprint to fix severe blockers**. Developers can adapt Sprint plans and handle urgent risks right when needed.

### 18.3. Sprint Goals Differ from Schedule-Filling Quotas

Useful Sprint Goal:

> "Learners can self-enroll in available free courses on an integrated Increment, with zero duplicates or overbooking."

Misleading "goal":

> "Every Developer finishes at least eight tasks at 100% utilization."

The second incentivizes **busyness and local output**, defining zero value. Teams can close dozens of tasks while holding zero usable Increments.

### 18.4. DoD Is a Quality Standard, Not a Queue to Delete

If a PBI waits for data-consistency testing, Lean asks **why verification waits** and how to run it earlier—never "to boost flow efficiency, drop concurrency tests."

When multiple Scrum Teams work on one product, they must share **one Product Goal, one Product Backlog, one Product Owner, and one Definition of Done**. Teams closing isolated tasks **never sums to a Done Increment** without meeting shared integration standards.

## 19. Applying Lean Inside Kanban: From Visualization to Steady Flow

### 19.1. Kanban Sees Flow, Not Just Columns

A Definition of Workflow (DoW) can specify:

- **Work item types:** PBIs, defects, incidents, service requests.
- **Started and Finished:** boundaries for cycle time/WIP.
- **States:** active steps vs. waiting steps.
- **Explicit policies:** pull criteria, transitions, blocked handling.
- **WIP control:** capping/tuning unfinished work.
- **Service Level Expectation (SLE):** data-backed completion expectation.

Many columns reveal little flow if items keep hopping boards or Done means "merged code."

### 19.2. Map Workflows Including Waits and Rework

~~~mermaid
flowchart LR
    A["Ready"] --> B["Developing"]
    B --> C["Review / CI"]
    C --> D["Integrated Verify"]
    D --> E["Done"]
    C -. "Rework" .-> B
    D -. "Defect / contract mismatch" .-> B
    D -. "Blocked environment" .-> D
~~~

Rework loops and blocked states need **logged causes**, rather than sliding cards back and forth and corrupting history.

### 19.3. Use Work Item Age for Early Action

Suppose a PBI sits open 11 days while similar items historically finish sooner. Instead of asking only "when will it finish?":

1. Which step holds it and is it truly blocked?
2. Which dependency is unmet, and who can decide?
3. Can we help finish without adding new WIP?
4. Which tests/DoD criteria wait; can environments prep now?
5. Should scope split validly or Product Goal risk be reviewed?

**SLE** is a probabilistic data-backed expectation, not a **contractual SLA** or hard excuse to drop testing. Never wield SLE as a stick against team members.

### 19.4. Cumulative Flow Diagrams Spot Accumulation

A **Cumulative Flow Diagram (CFD)** plots item counts across workflow states over time. If the Verify band widens, queues may be piling up. Check:

- Did transition rules shift?
- Did urgent items cut in?
- Is there a real clog or merely better logging of items?
- Did a giant batch arrive from upstream?

CFD is **visual evidence requiring interpretation**, not automatic root-cause proof.

### 19.5. Kanban Fits Uneven Arrivals

Teams handling operational bugs, API integration requests, or support receive demand outside tidy Sprint beats. **Kanban with pull, policies, WIP, and flow metrics** manages those queues while still supporting PDCA/Kaizen and XP engineering.

No need to drop Scrum if Sprint Goals and feedback loops work well. Apply **Kanban practices inside a Scrum Team** to improve flow. Pick ways of working from value types and coordination needs, not framework brands.

## 20. Lean Combined with XP: Optimizing Technical Learning Speed

### 20.1. Short Technical Feedback Cuts Defect Costs

**XP (Extreme Programming)** supplies practices aligned with value streams:

| Practice | Wastes Potentially Reduced | What Must Be Preserved |
|---|---|---|
| **TDD** | Late defect detection, rework. | Test real behavior, not fake green unit tests. |
| **Continuous Integration** | Batched integration, branch clashes, waiting. | Meaningful mandatory checks, reliable pipelines. |
| **Refactoring** | Designs forcing multi-file edits, long-term overprocessing. | Regression safety nets and risk-controlled edits. |
| **Pair programming** | Review queues, design misunderstandings, single-person dependency. | Capacity, consent, and fitting cost. |
| **Small releases** | Huge batches, slow user feedback. | DoD, rollout safety, and rollback paths. |
| **Collective ownership where fitting** | Single-specialist waits. | Quality ownership and valid permission controls. |
| **Simple design** | Building unneeded speculative capability. | Never sacrifice vital non-functional needs. |

### 20.2. Example: Cutting a 35-Minute CI Pipeline Safely

A team sees mandatory CI taking **35 minutes** from push to result; Developers wait or context-switch. They consider deleting integration tests—a move that **speeds reporting while raising risk**.

A sounder experiment:

1. Separate **runner queue wait**, setup time, and test execution time.
2. Run fast unit/static checks early.
3. Parallelize truly independent integration tests with isolated test data.
4. Cache cacheable layers without breaking reproducibility.
5. Fix flaky tests at root causes instead of rerunning to green.
6. Preserve all mandatory pre-merge/release tests per policy.

Primary metric: time from push to required verification outcome.

Guardrails: mandatory tests still run; post-merge bugs, red mainline rate, flake rate, and runner costs stay acceptable.

If a hypothetical drop from **35 to 19 minutes** occurs, that signals **faster feedback time**, not automatically fewer product defects. Watch long-term quality.

### 20.3. Lean and Engineering Must Move Together

Limiting WIP without reliable integration tests may shrink active tasks while PBIs still stall before Done. Conversely, blazing-fast CI while the Product Owner picks worthless features creates **faster overproduction**.

Lean picks **the right bottlenecks and value**, XP strengthens **technical feedback reliability**, Kanban exposes flow, and Scrum structures value-centered inspect–adapt loops.

## 21. When Should You Pick Lean as an Improvement Approach?

### 21.1. Spot Fitting Situations

Lean excels as a **systemic improvement lens** when:

- Demands cross **many steps and groups**.
- Most elapsed time goes to **waiting/handoffs/rework**, not direct work.
- WIP is high, unfinished items pile up, or bottlenecks recur.
- Members stay constantly busy while users wait for results.
- Post-release defects trigger heavy support/rework loops.
- Capacity fluctuates unevenly with big batches and overload.
- The organization wants **evidence-backed improvements** rather than piling on process.

Lean also helps **Product Discovery** avoid building unwanted features when paired with user understanding, value assessment, and product experiments.

### 21.2. What Lean Does Not Replace

| Need | What Lean Contributes | What Must Complement It |
|---|---|---|
| Coordinating a Scrum Team | Spots waste and improves flow/quality. | Scrum accountabilities, events, artifacts/commitments if using Scrum. |
| Managing continuous demand | Exposes queues and improvement hypotheses. | Kanban DoW, policies, WIP, and flow metrics. |
| Cutting code/integration bugs | Quantifies rework and slow-feedback costs. | TDD, CI, reviews, contract/integration/security tests. |
| Deciding whether features have value | Guards against overproduction; watches outcomes. | Product discovery, user research, Product Goal/backlog choices. |
| Safety/compliance-bound systems | Cuts needless waits inside verification. | Security/legal domain expertise, obligations, authority. |
| Vendors on distinct cadences | Maps end-to-end dependencies/queues. | Contracts, versioning, ops, escalation, integration strategy. |
| Low-trust/low-autonomy orgs | Encourages gemba and respect for people. | Leadership, behavioral shifts, capability and authority building. |

Lean **is not one mandatory set of roles, events, or tools**. It pairs smoothly with Scrum, Kanban, XP, or other mixes grounded in real context.

### 21.3. Symptom-to-Action Selection Table

| Primary Symptom | Priority Lens | Candidate Practices to Trial |
|---|---|---|
| Unclear what users need | **Value/outcome** | Interviews, prototypes, user story mapping, hypothesis tests. |
| Many blocked and aging items | **Workflow** | Kanban visualization, WIP limits, work item age, blocker policies. |
| Bugs caught only at final merge | **Quality at source** | XP/TDD, CI, contract/integration tests, vertical slices. |
| Retros never yield improvements | **Learning loop** | PDCA/PDSA, small experiments with owners and guardrails. |
| Heavy cross-team handoffs | **Value-stream structure** | VSM, cross-functional teams, clear contracts, lower coupling. |
| Chronic builder overload | **Muri/Mura/capacity** | WIP caps, skill sharing, capacity reserve, clear priority. |
| Multi-step approvals stall work | **Controls vs. overprocessing** | Separate mandatory vs. redundant, clarify authority, safe automation. |
| Features ship fast yet go unused | **Overproduction** | Measure usage/outcomes, pause or pivot Product Backlog. |

These are **investigation starting points**, not automatic causal conclusions from one symptom. Long cycle time alone never proves high WIP is the sole cause.

### 21.4. Choose by System Traits, Not Fads

A greenfield team under high uncertainty needs to learn **user value**; a team running critical live services prioritizes **flow, reliability, and incident response**; an engineering-strained team needs **quality at the source**. All three can apply Lean while choosing completely different experiments.

**Never impose ultra-low WIP limits or wipe out all documentation** in a high-rigor system just to mimic a famous tech company.

## 22. Constraints to Protect While Eliminating Waste

### 22.1. Separate Mandatory Work from Habit-Driven Process

In environments handling security, learner data, transactions, or partners:

| Question | Example |
|---|---|
| Which step protects users or fulfills obligations? | Checking authorization before exposing private enrollment APIs. |
| Which step implements that obligation? | Authorized specialist review of sensitive edits. |
| Which step can simplify while keeping the goal? | Standardized review inputs, automated checks, valid backups. |
| Which step is waiting adding zero value? | Fully ready requests idling for an unnecessary scheduled meeting. |
| Who holds authority to change that step? | Service/security owner, contract lead, or Product Owner within bounds. |

Neither Scrum Masters nor Developers may declare a legal mandate **"non-Lean"** and delete it.

### 22.2. Risk of Shifting Waste onto Partners or Operations

A team could:

- Drop internal testing and force QA to clean up post-release.
- Merge fast while dumping outages onto on-call.
- Boost throughput by shoving small requests onto an overloaded Platform team.
- Shrink direct ticket counts by making contact forms frustrating so users give up.

Such moves make **local metrics shine while total system costs climb**. Monitor users, support, cross-team loads, and post-release outages.

### 22.3. Vendors on Separate Cadences Belong to the Value Stream Too

If dependent on an external identity service upgrading quarterly:

- Lock current API/version contracts.
- Build contract tests and adapters to cut coupling.
- Book sandboxes before milestones.
- Decouple future features unnecessary for current value.
- Maintain rollback/forward-fix and support readiness.

Never pressure vendors into skipping safety reviews or run unsupported versions just to "cut wait time." Use proper contracts and authority.

### 22.4. Protect Human Capacity and Growth

The aim is not 100% "productive" calendar utilization. Reserve capacity for:

- Learning new skills and pairing.
- Observing users/support.
- Fixing risky technical debt.
- Incident analysis, experiments, and system improvements.
- Helping reviews, tests, and unblocking.
- Rest and sustainable work.

Starving these activities leads to **short-term local optimization, defect buildup, and brittle adaptability**.

## 23. Anti-Patterns When Applying Lean

| Anti-Pattern | Why Dangerous? | Fix |
|---|---|---|
| **"Lean means cutting headcount."** | Ignores systemic waste; forces staff to hide issues. | Focus on flow, quality, improvement, respect for people. |
| **Treating all tests/reviews/docs as waste.** | Erodes standards, spikes post-release bugs. | Separate vital controls from non-value steps. |
| **Optimizing individual task counts.** | Lots of local Done while Increments stay unusable. | Measure whole value stream and quality. |
| **Building VSM on ideal process charts.** | Misses real waits and rework. | Trace real items, check history and gemba. |
| **Conflating lead time and cycle time names.** | Compares mismatched boundaries. | Publish Started/Finished, item types, and scope. |
| **Flow efficiency as personal KPI.** | Tempts cutting vital checks or faking active time. | Use metrics to guide systemic improvements. |
| **Raising WIP to keep everyone busy.** | Boosts context switching, queues, rework. | Pull, WIP policies, finish aging work first. |
| **Setting WIP limits without blocked rules.** | Staff stall; bottlenecks stay masked. | Explicit policies, owners, and escalation. |
| **Looking only at Done items.** | Leaves big/critical open items neglected. | Track work item age and blocked time. |
| **Using one median for all PBI types.** | Mixes tiny and huge items with uneven risks. | Segment types; watch distributions and uncertainty. |
| **Cutting local wait by dumping onto others.** | Local optimization; total lead time stalls. | End-to-end VSM; check provider/support load. |
| **Buying tools before finding causes.** | Adds cost and churn without cutting waste. | Observe, hypothesize, test small countermeasures. |
| **Automating an unneeded step.** | Runs waste faster, adds complexity. | Question purpose and drop bloat first. |
| **Artificially tiny split PRs.** | Pretty PR counts, higher rework/handoffs. | Split by verifiable behavior, not line-count KPIs. |
| **Green mocks treated as integrated Increments.** | Zero proof of real providers or data integrity. | Risk-based contract/integration/E2E tests. |
| **Hiding Blocked state off the board.** | Fake lower WIP; items forgotten. | Keep item age and wait causes transparent. |
| **Shifting Done rules to polish cycle time.** | Breaks quality and comparability. | Keep DoD/published definitions; log valid changes. |
| **Retro creates 30 action items.** | High improvement WIP, zero follow-through. | Pick few experiments with owners, metrics, review dates. |
| **Declaring victory after one sparse week.** | Randomness or work mix can skew numbers. | Note confounders; observe across suitable cycles. |
| **Optimizing delivery without user research.** | Ships useless features faster. | Product discovery and outcomes. |
| **Cutting support tickets by hiding contact links.** | Abandons users, fakes clean stats. | Measure task completion and user impact. |
| **Blaming mura/muri on individuals.** | Kills psychological safety; hides bottlenecks. | Find systemic causes and guard sustainable capacity. |
| **Forcing vendors onto your Sprint cadence.** | Ignores contract/authority reality. | Decouple cadences, contract tests, milestones, fallbacks. |
| **Treating Little's Law as fixed forecast.** | Ignores instability, work mix, boundaries. | Apply only when conditions hold; verify data. |
| **Never updating future-state maps post-trial.** | Maps turn stale. | Capture learnings, update hypotheses and policies. |

## 24. Practice Exercises and Suggested Answers

### Exercise 1 — Value, Output, and Outcome

A team ships three new enrollment API endpoints, adds two internal dashboards, and closes 18 tasks. During the observation window, learners still ask support "did my enrollment succeed?" at the same rate.

**Tasks:**

1. Identify three outputs in the scenario.
2. Write one outcome tied to the learner journey.
3. Propose two ways to gather outcome evidence without violating privacy.
4. Explain why rising output does not prove rising value.

**Hint:** APIs, dashboards, and closed tasks are outputs/activities. An outcome might be rising rates of learners **self-verifying accurate status** post-timeout and dropping repeat status tickets **across a defined active-user cohort**, with zero duplicate increase. Use permitted aggregate stats and consented task observation without collecting extra personal data just for prettier reports.

### Exercise 2 — Classifying Eight Wastes

Consider these scenarios:

1. One PBI passes through five teams, each re-asking context.
2. 16 open PRs sit awaiting review.
3. A Developer opens seven tools to find the right log.
4. QA waits three days for integration data.
5. Team builds a file-export feature with zero demand evidence.
6. Two departments request two similar manually entered reports.
7. Retries write two active enrollments.
8. Someone spotting a DB risk is left out of discussions.

**Task:** match to transportation, inventory, motion, waiting, overproduction, overprocessing, defects, and unused talent.

**Suggested answers:** (1) transportation, (2) inventory, (3) motion, (4) waiting, (5) overproduction, (6) overprocessing, (7) defects and rework, (8) unused talent. One scenario can span multiple wastes; the goal is **opening investigation hypotheses**, not arguing over single-box labels.

### Exercise 3 — Muda, Mura, and Muri

A team stays fairly light during the first three Sprint days. On the last day, 12 PRs hit Review at once, overloading one specialist reviewer while test teams receive unintegrated pieces.

**Task:** identify examples of Mura, Muri, and Muda. Propose one improvement **requiring zero overtime**.

**Hint:** Sprint-end bunching is Mura; overloaded reviewer and test team are Muri; review/test waits, rework, and context switching are Muda. Try smaller PRs, early integration/testing, upfront acceptance examples, and WIP caps. Watch item age, blocked time, defects, and workload.

### Exercise 4 — Computing Current Active Time and Flow Efficiency

A hypothetical Value Stream Map shows:

| Step | Active Time | Waiting Time |
|---|---:|---:|
| Clarify | 0.5 days | 2 days |
| Contract | 0.5 days | 2.5 days |
| Code | 1.5 days | 2 days |
| Review/CI | 0.5 days | 1.5 days |
| Integration | 1 day | 3 days |
| Release | 0.5 days | 2 days |

**Assume all intervals are sequential with no overlap.** Compute total active time, total waiting time, boundary lead time, and flow efficiency.

**Answer:**

\[
\text{Active}=0.5+0.5+1.5+0.5+1+0.5=4.5\text{ days}.
\]

\[
\text{Waiting}=2+2.5+2+1.5+3+2=13\text{ days}.
\]

\[
\text{Lead time}=4.5+13=17.5\text{ days}.
\]

\[
\text{Flow efficiency}=4.5/17.5\times100\%\approx25.7\%.
\]

If steps overlap, never add active person-days into elapsed days; inspect actual timestamps.

### Exercise 5 — Comparing Current State and Future State

A future-state map targets **4 active days + 5.5 waiting days**, keeping DoD and mandatory controls intact. Current state from Exercise 4 is **17.5 days**.

**Tasks:**

1. Compute future total time and flow efficiency.
2. Compute modeled total-time reduction.
3. Explain why these numbers cannot yet be promised with certainty.
4. Name at least three guardrails.

**Suggested answer:** total = **9.5 days**; flow efficiency \(\approx42.1\%\); modeled drop = **8 days**. Future state remains a **hypothesis** depending on work mix, WIP, environments, rework, and risks. Guardrails include unchanged DoD, zero duplicate-enrollment rise, zero data leaks, and no rise in overtime/support load.

### Exercise 6 — Distinguishing Lead Time and Cycle Time

A demand is logged day 1, pulled into development day 8, code merges day 12, meets DoD day 15, and releases to users day 18.

**Task:** determine the three durations callable as **idea-to-user lead time**, **development cycle time**, and **merge-to-release wait** under consistent definitions. Why log exact milestones?

**Hint:** using **timestamp differences** in days, idea-to-user = day 18 minus day 1 = **17 days**, development cycle = day 15 minus day 8 = **7 days**, merge-to-release = day 18 minus day 12 = **6 days**. This uses **elapsed time between milestones**, not inclusive calendar-day counts. Never compare mismatched windows without stating definitions, calendars, time zones, and item types.

### Exercise 7 — Little's Law Within Applicability Bounds

A relatively stable workflow averages **8 open PBIs** and finishes **4 PBIs/week**.

**Task:** derive average time via Little's Law and name three conditions preventing its use as a guaranteed forecast for one PBI.

**Hint:**

\[
\text{Average cycle time}\approx8/(4\text{ PBIs/week})=2\text{ weeks}.
\]

Limits: instability from incidents, shifting Started/Finished boundaries, heterogeneous PBIs, small data, or unbalanced inflow–outflow over short windows. Never promise every PBI finishes in two weeks.

### Exercise 8 — Evaluating Bottlenecks Under Rising WIP

Developing has two items waiting for Review while Review holds six items stuck on one reviewer. Developers plan to start four new PBIs so they are not "idle."

**Questions:**

1. Why can starting more work worsen whole-system flow?
2. Which actions should the team try first?
3. Which metrics should track effectiveness?

**Hint:** opening more raises WIP and context switching without adding review capacity. Try prepping reviews, smaller PRs, **authorized backup reviewers**, better CI, or clearing blockers. Watch work item age, blocked time, cycle time, throughput, review defects, and staff workload.

### Exercise 9 — Is a Control Step Waste?

A team wants to drop authorization tests because they run slowly and "users don't see them." The PBI touches an API looking up private enrollment history.

**Task:** classify those tests, separate **improving the test process** from **deleting the control**, and propose two safe ways to cut runtime.

**Hint:** authorization checks are necessary to protect data and DoD. Optimize setup/fixtures, parallelize independent suites, upgrade CI runners, or shift contract/security checks earlier. Never delete authorization verification just for prettier flow metrics.

### Exercise 10 — Writing a PDCA Hypothesis

A team observes **7/12 PRs** over two weeks waiting more than a day for reviewers. Someone proposes buying a new PR management tool.

**Task:** write a hypothesis using **If… then… because…**; name baseline, primary metric, two guardrails, and what would change the hypothesis.

**Example:**

> "If a qualified backup reviewer alongside a small-PR policy applies to medium-risk API changes, review wait time will drop relative to baseline by shrinking single-person queues and context-reading cost."

Primary metric: ready-to-useful-review time. Guardrails: escaped defects and reviewer load/overtime. If logs reveal most real wait was spent waiting on CI, shift the hypothesis toward CI rather than rushing to buy tools.

### Exercise 11 — Lean and Scrum

A Scrum Team closes 32 tasks in a Sprint without an integrated DoD-compliant Increment. Sprint Review shows only slides. Retrospective notes "QA is slow" with zero data.

**Task:** propose three concrete changes touching **Sprint Goal, Sprint Review, and Retrospective**, plus verification evidence.

**Hint:**

- Orient Sprint Goal around **one user outcome** rather than task counts.
- Review inspects real Increments and gathers Product Goal feedback, not slides alone.
- Retro traces one PBI through flow, inspects blocked/rework data, and trials early contract-first/CI.

Never lower DoD or turn Daily Scrum into management reporting just to boost "progress."

### Exercise 12 — Lean and Kanban

Board shows Ready → Developing → Verify → Done. One PBI sits in Verify **12 days** unfinished, while median cycle time of recent Done items is only **3 days**.

**Questions:** why does a pretty median not prove healthy flow? Which metrics let the team act earlier, and what should they do?

**Hint:** the unfinished PBI is excluded from Done-item median cycle time and risks abandonment. Watch **work item age, blocked reasons, WIP, throughput, and cycle time distributions**. Clear blocking conditions and finish safely instead of faking Done.

### Exercise 13 — Lean and XP: Fast CI That Loses Quality

A team cuts pipeline time from 35 to 12 minutes by deleting all integration tests. Duplicate enrollment bugs promptly spike.

**Task:** explain the ignored trade-off and propose a better improvement experiment.

**Hint:** cutting CI wait pushed bugs into production, inflating rework/support and breaking quality goals. Try safe parallelization, isolated test data, layered suites, fixing flaky tests, and data-backed runner scaling while keeping mandatory tests. Measure feedback time alongside escaped defects and mainline reliability.

### Exercise 14 — Cross-Team and Vendor VSM

PBIs cross Web, API, DB, QA, Identity provider, and Release. One vendor grants sandbox access two days/month. All teams finish tasks before sandbox day only for contract mismatches to erupt then.

**Task:** propose a plan reducing waits without forcing the vendor onto your Sprint schedule.

**Hint:** lock versions/contracts early, build contract tests, document mock limits, book sandboxes ahead, keep adapters, verify against real providers in allowed windows, prep test data, and hold safe fallbacks/scope options. Never treat green mocks as final proof or pretend Sprint Planning controls vendor calendars.

### Exercise 15 — Debating Overproduction

Product wants 20 new reports immediately even though users access only two regularly. Engineering says a code generator can build them fast.

**Task:** distinguish **low build cost** from **verified value**. Design an early learning check before building all 20.

**Hint:** code generators do not turn valueless features into valuable ones. Ask about user tasks, inspect permitted usage logs, interview users, pilot one targeted report, and measure outcomes. If some reports are legal/contract mandates, verify those obligations before labeling them waste.

### Exercise 16 — Reading a Confounded Before–After Improvement

Over two matching two-week periods, a team logs:

| Period | PBIs Finished | Median Cycle Time | Post-Release Bugs |
|---|---:|---:|---:|
| Before WIP limit | 10 | 9 days | 1 |
| After WIP limit | 12 | 6 days | 2 |

In period two, a reviewer also returned from leave and PBIs were smaller.

**Task:** write an accurate conclusion, list two extra data points to gather, and state how to respond if the two new bugs are severe.

**Hint:** signals show shorter cycle time and more Finished items, yet gains cannot be credited solely to WIP limits given changing work size and review capacity. Inspect work item age/blocked time, defect severity/DoD, and item distribution. If bugs are severe, mitigate and protect users immediately, halting expansion of related changes per risk review.

### Exercise 17 — Mapping a VSM for a Real Situation

Pick an observable journey from a project or study scenario, e.g.:

- Login bug report to usable fix.
- Enrollment user story to Done/released Increment.
- Support ticket "unclear course status" to resolution.
- API change to verification with an external provider.

**Requirements for a solid VSM:**

1. Define **Start, End, item type, and value recipient** clearly.
2. Map at least five steps plus rework loops where present.
3. Record touch time, wait time, WIP, and **missing data**.
4. Classify at least three Muda/Mura/Muri signs **with system reasons and sources**.
5. Pick **one** small countermeasure, expected mechanism, and guardrails.
6. Sketch a hypothetical future state without presenting it as guaranteed.
7. Design PDCA with owner, review date, and keep/adjust/revert branches.

**Evaluation Rubric:**

| Criterion | Passing Standard |
|---|---|
| **Clear value** | Names value recipient and outcome, not merely technical tasks. |
| **Sound boundaries** | Consistent Started/Finished, item type, time units. |
| **Facts vs. assumptions clear** | Never passes guessed numbers off as real data. |
| **End-to-end view** | Includes waiting/handoffs/rework, not coding time alone. |
| **Reasoned classification** | Ties waste to systemic conditions without blaming people. |
| **Mechanism-backed fix** | Has a testable hypothesis and small trial. |
| **Protects guardrails** | Never drops DoD, security, data, or mandatory obligations. |
| **Learns from outcomes** | Specifies evidence gathering and post-trial actions. |

## 25. Checklist for Applying Lean in an Agile Value Stream

### A. Understand Value Before Optimizing

- [ ] Identified **value recipient** and desired behavior/outcome.
- [ ] Separated **activity, output, and outcome** in improvement goals.
- [ ] Know which Product Goal or business objective the improvement serves.
- [ ] Have evidence users genuinely need the planned capability rather than guessing.
- [ ] Identified **non-negotiable conditions**: data, security, safety, operations, obligations.
- [ ] Never substitute ticket/commit/story-point counts for user outcomes.
- [ ] If value evidence is missing, consider early discovery/validation before large batches.

### B. Map the Current Value Stream

- [ ] Picked **one reasonably homogeneous item type** to analyze.
- [ ] Defined **Start, End, and time units**.
- [ ] Followed real work across analysis, code, test, review, release, and feedback where applicable.
- [ ] Captured inputs/outputs, owners, and transition criteria per step.
- [ ] Recorded **active/process time** and **waiting/queue time** by definition.
- [ ] Recorded **rework**, retries, contract bugs, and dependencies.
- [ ] Included WIP/blocked work, not only smooth Done items.
- [ ] Separated real observations from unverified assumptions.
- [ ] Cross-checked board data, CI, ops, and actual builders where needed.
- [ ] Avoided summing overlapping intervals as sequential calendar time.

### C. Identify Waste and Causes

- [ ] Examined transportation, inventory, motion, waiting, overproduction, overprocessing, defects, and unused talent in proper context.
- [ ] Examined Muda alongside **Mura (unevenness)** and **Muri (overburden)**.
- [ ] Distinguished **mandatory/necessary steps** from removable waste.
- [ ] Asked why the process creates queues instead of labeling individuals "lazy" or "slow."
- [ ] Inspected contracts, architecture, tests, permissions, capacity, policies, and product goals.
- [ ] Checked **alternative causes** rather than treating waste labels as causal proof.
- [ ] Prioritized bottlenecks harming real flow/outcomes, not merely busy-looking steps.

### D. Design the Future State

- [ ] Sketched **future state as a conditional hypothesis**, without guaranteeing exact durations.
- [ ] Considered removing needless steps **before** automating them.
- [ ] Checked opportunities to cut WIP, batch size, handoffs, and context switching.
- [ ] Shifted business clarification/contracts/tests earlier in the value stream.
- [ ] Tested authorized self-service capabilities to replace repetitive resource queues.
- [ ] Picked compatible integration/release paths cutting waits without raising risk.
- [ ] Preserved mandatory checks and Definition of Done.
- [ ] Checked whether work would pile up on another team, vendor, or support.

### E. Improvement Experimentation

- [ ] Wrote a **problem statement** anchored in observed events.
- [ ] Hypothesis follows **If… then… because…** and is falsifiable.
- [ ] Experiment is small enough, scoped, owned, with a review milestone.
- [ ] Established a **baseline** using consistent measurement rules.
- [ ] Picked a problem-aligned **primary metric** plus essential guardrails.
- [ ] Set stop/adjust/revert triggers for adverse effects.
- [ ] Never altered metrics mid-trial just to declare "success."
- [ ] Logged confounders: PBI mix, holidays, environments, load, DoD shifts.
- [ ] Never ran reckless experiments on real data or users lacking permissions/readiness.

### F. Measure Flow and Protect Quality

- [ ] Tracked WIP, work item age, cycle time, and throughput per a clear **Definition of Workflow**.
- [ ] Used blocked/queue times to find mechanism-backed bottlenecks.
- [ ] Distinguished **lead time from demand** vs. **cycle time from Started**.
- [ ] Computed flow efficiency only with consistent active/elapsed definitions and assumptions.
- [ ] Documented stability and boundary assumptions whenever applying Little's Law.
- [ ] Monitored quality guardrails: DoD, escaped defects, rework, data, security.
- [ ] Tracked user outcomes, not delivery speed alone.
- [ ] Never excluded unfinished or high-risk items from reporting.
- [ ] Never used metrics to rank individuals doing differing work.
- [ ] Watched workload on QA, reviewers, support, on-call, and external groups.

### G. Closing an Improvement Loop

- [ ] Compared results against **initial predictions**, without shifting goalposts.
- [ ] Distinguished observed signals from causal claims.
- [ ] Recorded data limits and untested cases.
- [ ] Decided to **keep, adjust, revert, or continue testing**.
- [ ] Where helpful, updated working agreements, DoW, CI, tests, runbooks, or backlogs under proper authority.
- [ ] Assigned ongoing monitoring after standardizing, especially when work types or scale shift.
- [ ] Ensured the team knows **why policies exist**, not just following habits blindly.
- [ ] Picked the next bottleneck or hypothesis based on remaining value gaps.

This checklist supports **learning and decisions**, without becoming a new manual approval gate. Small changes may need just an experiment card; high-risk systems need proportionate evidence and authority.

## 26. Summary

**Applying Lean to identify waste and improve the value stream** helps Agile teams understand why plenty of activity still yields slow, hard-to-verify, or unreliable user value.

Key practices to remember:

1. **Start from value:** what outcome users need, not just how busy the team looks.
2. **See the end-to-end value stream:** demand → selection → build → integration/verification → usage/feedback; track waiting and rework too.
3. **Spot waste in context:** seven/eight forms of Muda plus Mura/Muri effects, never used to blame individuals.
4. **Preserve quality safeguards:** DoD, permission/data tests, and obligations must be improved in how we work, never deleted.
5. **Shrink WIP, batch sizes, and wait times:** enable finishing, frequent integration, and early risk detection.
6. **Measure consistent boundaries:** lead time, cycle time, blocked time, work item age, throughput, flow efficiency, and quality cannot replace each other.
7. **Pick countermeasures with mechanisms:** contract-first, pull policies, self-service, automation, or cross-functional teams matching root causes.
8. **Test small, learn honestly:** baseline, hypothesis, primary metric, guardrails, confounders, next decision.
9. **Avoid local optimization:** shrinking frontend queues by overloading QA or support does not improve the system.
10. **Blend approaches:** Scrum provides goal-driven inspect–adapt loops, Kanban exposes flow, XP speeds technical feedback, and Lean keeps focus on value and the whole system.

A team succeeding with Lean does not necessarily have **the fewest steps, maximum automation, or everyone busy 100% of the time**. It delivers **the right value earlier, more reliably, and more sustainably**, continually adapting ways of working whenever evidence reveals gaps.

### Glossary

| Term | Meaning |
|---|---|
| **Lean** | Mindset focused on specifying value, seeing the value stream, creating flow, pull, and continuous improvement. |
| **Value** | Benefit / capability meeting the recipient's needs in context. |
| **Value stream** | Entire chain of activities from demand to user outcome within defined boundaries. |
| **Value Stream Mapping (VSM)** | Technique visualizing steps, queues, durations, and rework across a value stream. |
| **Current state / Future state** | Map of present reality / hypothetical target state to be tested. |
| **Muda** | Waste—activity consuming resources without adding value or necessity in context. |
| **Mura** | Unevenness or fluctuation in workflow and demand. |
| **Muri** | Overburden of people or system processing capacity. |
| **Seven wastes** | Transportation, inventory, motion, waiting, overproduction, overprocessing, defects. |
| **Unused talent** | Commonly added eighth waste: failing to engage human ideas and capabilities. |
| **Transportation / Motion** | Moving work/outputs between groups / unnecessary searching, switching, and motion while working. |
| **Inventory / WIP** | Unfinished inventory / work in progress within defined bounds. |
| **Waiting / Blocked time** | Idle queue time / duration an item cannot advance due to logged impediments. |
| **Overproduction / Overprocessing** | Building unneeded/premature things / excessive steps adding no value. |
| **Defects / Rework** | Errors / extra work needed to make outputs right. |
| **Touch time / Process time** | Direct hands-on work duration under chosen measurement rules. |
| **Queue time** | Time an item waits before or between processing steps. |
| **Flow efficiency** | Ratio of active/process time to elapsed time across matching boundaries. |
| **Lead time** | Elapsed time from defined demand/request milestone to corresponding completion milestone. |
| **Cycle time** | Elapsed time Started → Finished per Definition of Workflow. |
| **Work item age** | Elapsed time an open item has spent from Started until now. |
| **Throughput** | Count of Finished items within a time period. |
| **Pull system** | Pulling work based on available capacity and policy instead of pushing regardless of queues. |
| **WIP limit** | Policy capping unfinished work inside a workflow zone. |
| **Batch size** | Size of change/item group built or handed off together. |
| **Bottleneck / Constraint** | Capacity limit or condition governing whole-system throughput. |
| **Little's Law** | Average relationship connecting WIP, throughput, and average cycle time when conditions hold. |
| **Gemba** | Observing where real work/value happens to understand the system. |
| **Kaizen** | Continuous improvement engaging and respecting builders. |
| **PDCA / PDSA** | Plan–Do–Check/Study–Act: plan, test, check/study, and adjust. |
| **Quality at the source** | Preventing/catching bugs near origin rather than passing errors downstream. |
| **Definition of Done (DoD)** | Quality commitment defining when a Scrum Increment is complete. |
| **Product Goal / Sprint Goal** | Long-term product objective / unifying Sprint objective. |
| **Definition of Workflow (DoW)** | Boundaries and policies governing Kanban workflow. |
| **Service Level Expectation (SLE)** | Probabilistic completion-time expectation derived from workflow data. |
| **TDD / CI / XP** | Test-driven development / continuous integration / Extreme Programming. |
| **Vertical slice** | Slice cutting across needed layers to deliver valuable, verifiable behavior. |
| **Contract test** | Test verifying communication expectations between consumer and provider components. |
| **Outcome / Output** | Real user result / product artifact or capability built. |
| **Cost of Delay** | Economic impact or value lost by delaying an outcome. |
| **Theory of Constraints (TOC)** | Thinking around constraints governing system throughput; related to yet distinct from Lean. |
| **Guardrail metric** | Metric/condition safeguarding safety, quality, or side effects of an improvement. |
| **Confounder** | External factor potentially distorting before–after result interpretation. |
