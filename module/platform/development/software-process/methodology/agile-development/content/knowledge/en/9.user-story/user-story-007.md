# Splitting Stories by User Flow, Business Rules, and Risk

A product requirement often starts as a deceptively simple story: "As a learner, I want to resume my unfinished lesson so that I do not have to hunt for my progress." Upon discussion, the team uncovers dozens of scenarios: single or multiple devices, completed lessons, dropped connections, revoked course access, inconsistent legacy data, and security requirements around syncing progress. Putting everything into one user story forces a long wait before delivering value; splitting into "build database," "build API," and "build UI" leaves each piece without a usable experience.

**Story splitting** means breaking a large need into smaller stories, each representing a **vertical slice of value**: a user or beneficiary can perform a useful behavior, and the team can verify the result and gather feedback. Three especially practical lenses for finding those slices are **user flow**, **business rules**, and **risk level**.

This lesson belongs to the **User story** chapter of the **AGILE_DEVELOPMENT** module. In the Agile spirit, teams learn from early feedback, deliver incrementally, and continuously improve. How stories are split shapes how quickly a team tests product assumptions, maintains technical quality with practices like XP, organizes the backlog in Scrum, or manages flow with Kanban.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **technical task breakdown** from **splitting user stories into value-creating slices**.
2. Identify the main user flow, variants, exceptions, and boundaries of each story.
3. Group business rules to expand product behavior in verifiable steps.
4. Assess risks around **value, usability, feasibility, quality, and dependencies** to order splitting and execution.
5. Write small stories with clear, testable acceptance criteria and appropriate completion standards.
6. Avoid splitting patterns that fill the backlog with tickets while yielding no usable Increment.
7. Design a sequence of stories from a broad request, balancing early feedback with security, data integrity, correctness, and technical debt.

## 2. "Smaller" Does Not Automatically Mean "Better"

A user story is often phrased as:

> **As a** [role/user], **I want** [capability or behavior] **so that** [I achieve a benefit or solve a problem].

This is a helpful communication template, not the sole definition of a user story. Stories still need **conversation** to clarify needs and **confirmation criteria** to verify results. Simply filling in three clauses is not enough for a team to understand and test.

A large story can accurately capture a need yet still be tough to build:

> "As a learner, I want to resume learning across every device, even on weak networks, so that I never lose progress under any circumstances."

This request packs multiple flows and risks. It can be split in two ways:

| Split Style | Resulting Items | Issue or Benefit |
| --- | --- | --- |
| **By technical layer** | Design progress table; build API; create UI; write tests | Convenient for engineering assignment, yet individual items rarely give users an observable outcome; value appears only when all pieces combine |
| **By behavioral slice** | Logged-in learner resumes an unfinished lesson on the same device; then add cross-device sync; then handle offline retry | Each slice completes a testable behavior that can ship, gather feedback, and expand |

**Technical breakdown is still needed.** Developers can break one story into API, UI, DB, testing, and deployment tasks to coordinate. Just never present each technical task as a user story delivering independent value.

### Vertical Slice Across Layers

~~~mermaid
flowchart TB
    U["Learner behavior:<br/>Resume unfinished lesson"] --> UI["User interface"]
    UI --> API["Application logic / API"]
    API --> DATA["Persist and retrieve progress"]
    DATA --> TEST["Testing, observability, and Done bar"]
    TEST --> V["One usable capability,<br/>ready for feedback"]
~~~

The diagram illustrates a slice passing through the needed system components. Depending on architecture, a slice might use controlled stubs or avoid creating a brand-new datastore right away; what decides validity is **honoring the story's promise without hiding limits that affect users**.

## 3. Three Splitting Lenses: Flow, Rules, and Risk

| Lens | Splitting Questions | Sample Slice | Primary Benefit |
| --- | --- | --- | --- |
| **User flow (workflow / path)** | Which steps does the user follow? What is the minimum valuable journey? Which uncommon branches can wait? | First resume an unfinished lesson on the same device; later resume across devices | Delivers a valuable path early; observes real usage |
| **Business rules** | Which conditions, limits, classifications, or calculations drive behavior? Which rules are mandatory upfront? | First handle in-progress lessons; later handle completed and locked lessons | Bounds complexity per step; enables boundary testing |
| **Risk / uncertainty** | What failure would destroy value, cause severe defects, or force major rework? What must be proven early? | Verify progress-sync correctness early before investing in rich UI | Cuts uncertainty; spots dead ends while change is cheap |

These three lenses **combine**, rather than excluding each other. One story can be "the main flow for logged-in learners, under the incomplete-lesson rule, tested early due to high value risk." Good splitting chooses **meaningful boundaries** across value, rules, and risk.

### Opening Questions for a Refinement Session

- **Value:** Who needs this behavior? When? Without it, what manual workaround do they use?
- **Flow:** What is the shortest path from intent to outcome? Which branch occurs most often?
- **Rules:** Which conditions change system decisions? Are any rules non-negotiable upfront?
- **Risk:** What are we only assuming? If wrong, how much of the solution would require rework?
- **Completion:** What does Done mean under quality standards? Can a target group safely try it?
- **Feedback:** After delivering this slice, what will we know that we do not know today?

## 4. Starting from a Broad Story and Value Goal

Suppose the product needs to help learners continue courses. Product objective:

> "Help learners find where they stopped and continue smoothly while keeping progress accurate."

Initial broad story:

> "As a learner, I want to resume any course from my latest spot across every device, even when offline or when access changes, so that I waste no time and lose no progress."

This is usually too big for one short cycle because it bundles independent behaviors and tricky edge cases. Before splitting, clarify:

1. **Who benefits first?** Logged-in learners mid-way through a course.
2. **What is the moment of value?** Reopening the right lesson at a spot they can continue from.
3. **What are the main journey steps?** Open course page → see current lesson → click "Resume" → system opens the right lesson.
4. **Which rules are mandatory?** Never expose another user's progress; never open revoked content; never corrupt data.
5. **What are the biggest risks?** Uncertainty whether learners truly struggle here; sync overwrites; unreliable event logs.
6. **How do we measure?** Time to find lesson, rate of opening the right lesson, navigation errors, user feedback, and continuation rate—all with clear definitions.

Only from here should the team select small stories. Starting from "split work evenly across four developers" shapes the backlog around org charts rather than value delivery.

## 5. Splitting by User Flow: Deliver the Simple Path First

A **user flow** is the sequence of steps a user takes toward a goal. Systems typically have a main path, alternate branches, and exception states.

Example:

~~~text
Learner opens course page
  ├─ Has an unfinished lesson
  │    ├─ Same device, online
  │    ├─ Different device, online
  │    └─ Offline, connection just restored
  ├─ Completed all lessons
  ├─ Has not started any lesson
  └─ Lost course access permissions
~~~

Instead of stuffing every branch into one story, identify **the first usable path**. Sample sequence:

| Story | Added Flow | Verifiable Value |
| --- | --- | --- |
| **US-01: Resume online on same device** | Logged-in learner with access, mid-lesson | Returns to current lesson in one action |
| **US-02: Resume after switching devices** | Same account accesses from a second device | Consistent cross-device experience without manual searching |
| **US-03: Resume when connectivity returns** | Progress changed while offline then synced | Reduces lost progress; handles a complex edge journey |
| **US-04: Guide new learners with no progress** | Learner has not started any lesson | Clear starting point instead of broken/misleading buttons |
| **US-05: Explain revoked access** | Lesson/course is no longer accessible | Learner understands status; unauthorized access blocked |

These US IDs are illustrative, not a mandatory sequence. If data shows most learners switch devices and that is the top pain point, **multi-device flow may come first**. If revoked access is a mandatory security constraint, access checks must exist from slice one even if polished explanatory UI arrives later.

### A "Simple" Slice Must Still Be Correct and Safe

Building the main flow first **never means** skipping authentication, authorization, data validation, billing rules, or baseline quality. Mandatory requirements belong in the **Definition of Done**, acceptance criteria, or minimum baseline of the first story.

For instance, US-01 may defer complex offline conflict resolution, yet **must never** return another user's progress. If a narrow slice cannot deliver its promised behavior safely, it is not ready to ship.

### Main Path First, Exceptions Later: When Does It Make Sense?

Appropriate when:

- The main path occurs often enough and carries real value for feedback.
- Exceptions are well-bounded extensions that can be scoped out harmlessly.
- The team can still verify all mandatory conditions in the first slice.

Inappropriate when:

- The "exception" is actually how most users interact with the system.
- Omitting exception handling risks data loss, data leaks, or wrong charges.
- There is no way to constrain users/scope of version one, causing severe real-world impact.

## 6. Splitting by Business Rules: From Minimal Rules to Variants

**Business rules** dictate how the system behaves under domain conditions: access permissions, lesson status, completion criteria, time limits, pricing, account tiers, or support policies.

For "Resume learning," rules might include:

| ID | Rule | Mandatory Level | How to Use for Splitting |
| --- | --- | --- | --- |
| R1 | Users only view and update progress belonging to their own account | **Mandatory immediately** | Security and quality baseline for every slice; never deferred |
| R2 | For a started but unfinished lesson, "Resume" opens that lesson | Core of main flow | First story |
| R3 | Once current lesson finishes, suggest next valid lesson | Clear additive value | Separate story by completion state |
| R4 | With no prior progress, suggest first accessible lesson | Variant for new learners | Separate story by unstarted state |
| R5 | If course access is revoked, never open protected content | **Mandatory immediately in auth** | Enforce block upfront; rich guidance UI can be a later story |
| R6 | When near-simultaneous progress updates arrive, avoid data loss or bad overwrites | Correctness risk | Verify early if architecture allows concurrent updates |
| R7 | For lessons marked "completed," resume at policy-defined point | Rule by lesson/course type | Split into variant story if unneeded in slice one |

Separate **rules mandatory for correctness** from **rules expanding behavior**. Only the latter can be deferred relatively safely. Whenever a rule involves legal compliance, authorization, payments, or data preservation, assess concrete risk before deciding order.

### Rule-Based Splitting Techniques

**By state:** not started → in progress → completed → locked. Each well-defined state forms a testable branch.

**By object type:** free courses first, prerequisite-gated courses later—provided supported courses obey accurate rules. Never hide unsupported scope so users assume all course types work.

**By calculation complexity:** calculate progress by completed lesson count first, then weight by duration if genuinely needed. Never ship a naive formula labeled "exact progress" if it misleads users.

**By parameter or policy:** support one grounded default first, then custom settings. For instance, one standard reminder timing before custom schedules.

**By input and boundaries:** prioritize common valid inputs first, expanding special formats later—while keeping safety-critical invalid-input checks from day one.

### Writing Rules in Testable Language

Avoid:

> "The system must handle all reasonable progress scenarios."

Prefer:

> "For a logged-in learner with active access who paused Lesson A mid-way, selecting 'Resume' on the course page opens Lesson A and restores the valid saved position."

Clear boundaries help the team discuss acceptance criteria, design tests, and know when to expand rules.

## 7. Using Decision Tables to Expose Cases

When multiple conditions combine, long prose easily misses edge cases. A **decision table** isolates rules and defines expected responses.

Simplified example for the "Resume" button:

| Logged In | Course Access | In-Progress Lesson | All Lessons Finished | Expected Behavior |
| --- | --- | --- | --- | --- |
| No | — | — | — | Prompt login before accessing personal progress |
| Yes | No | — | — | Do not open restricted content; show appropriate status |
| Yes | Yes | Yes | No | Open the unfinished lesson at valid saved progress |
| Yes | Yes | No | No | Suggest the first uncompleted accessible lesson |
| Yes | Yes | No | Yes | Show completion state or review action per policy |

A dash "—" means that condition does not affect the outcome in that row. This table shows sample cases; a real system may also consider enrollment status, release schedules, expired data, and sync states.

One way to slice from this table:

1. Row "Has access, has unfinished lesson" is the core valuable slice.
2. Row "No unfinished lesson, not all finished" gives new learners a starting flow.
3. Row "All lessons finished" adds completion rules.
4. Row "No access" **must be enforced immediately in every access check**; detailed explanation screens can evolve later.

Decision tables clarify boundaries; they do not automatically prove stories are independent or safe to release. Developers and domain experts must weigh consequences before deferring any row.

## 8. Splitting by Risk: Learning Early What Might Change Direction

The story delivering the most direct visible value is not always the smartest one to build first. Some technical or product assumptions would force major rework if wrong. Choosing a slice that **mitigates major risk** makes good sense then.

### Common Risk Categories

| Risk Type | Question to Answer | Useful Evidence |
| --- | --- | --- |
| **Value risk** | Do users truly face this problem and want to change behavior? | Contextual interviews, task observation, small product experiments |
| **Usability risk** | Do users understand and complete the intended action? | Prototypes and usability tests with target users |
| **Technical feasibility risk** | Do APIs, storage, and sync hold up under real conditions? | Spikes, proofs of concept, integration or load tests |
| **Correctness / quality risk** | Could progress be lost, leaked across accounts, or regressed severely? | Automated tests, boundary tests, appropriate security reviews |
| **Dependency risk** | Are we waiting on APIs, permissions, designs, data, or external approvals? | Integration contracts, test environments, early coordination |
| **Operational risk** | Can we monitor, release, roll back, and handle incidents? | Deployment drills, alert checks, recovery tests |

### Simple Prioritization Heuristic

Evaluate each assumption across four dimensions:

1. **Likelihood of being wrong / uncertainty:** how much reliable evidence exists today?
2. **Impact if wrong:** how severe is lost value, data corruption, rework cost, or reputational harm?
3. **When we need to know:** must we decide before committing large effort or long dependencies?
4. **Cost to learn:** is there a fast, safe, relatively cheap way to test it early?

| Assumption | Uncertainty | Impact if Wrong | Suggested Order |
| --- | --- | --- | --- |
| Learners actually struggle finding their paused lesson | High | High (risk building unwanted feature) | Observe learners and test a UI slice early |
| Progress API avoids overwrites during concurrent updates | Medium | Very high (risk of data loss) | Run technical tests and define conflict rules before scaling |
| A green button icon stands out more than gray | Medium | Low (easy to reverse) | Test after foundational risks |
| Auth provider will deliver test environment next week | High | High (blocks integration) | Confirm early; build verifiable contract mocks |

These levels are **qualitative examples**, not probability calculations. Never invent fake numeric scores to simulate objectivity.

### Testing Risk with a Story vs. a Spike

If you can build **a usable behavior and learn from it**, prefer a vertical story. For example, "Learner saves and restores single-lesson progress on one account" both delivers value and verifies storage mechanics.

If you must resolve technical uncertainty before full implementation, run a **timeboxed spike**: prototype sync conflict handling and test feasibility. A spike outputs knowledge, evidence, technical options, or a decision; **it is not automatically a usable Increment**. Afterward, the team still needs complete stories and DoD before claiming product value was delivered.

A good spike has a clear question, stop time, evaluation method, and decision goal. Vague spikes like "research sync until it feels right" drag on endlessly.

## 9. Combining All Three Lenses in One Backlog

When planning, view the three lenses as sequential filters:

~~~mermaid
flowchart TD
    A["Large user need"] --> B["Identify value-creating journey"]
    B --> C["Pick first useful,<br/>observable flow"]
    C --> D["Clarify mandatory rules vs.<br/>extensible rules"]
    D --> E["Assess value, technical,<br/>quality, and dependency risks"]
    E --> F["Write a small story<br/>and acceptance criteria"]
    F --> G{"Can it reach Done<br/>and verify value?"}
    G -->|Not yet| H["Adjust boundaries,<br/>decouple, or run a spike"]
    H --> F
    G -->|Yes| I["Prioritize, build,<br/>verify, and learn"]
    I --> J["Reorder upcoming<br/>slices"]
~~~

For instance, if "resume on another device" attracts high learner interest yet carries severe overwrite risk, the team can:

1. Target the multi-device user flow.
2. Split rules into "read progress from server" and "update progress under confirmed conflict policy."
3. Test concurrency/overwrite risk early with a spike or small integration test.
4. Deliver the progress-restoration story with integration tests, authorization, monitoring, and an appropriate trial user scope.
5. Gather feedback before deciding whether complex offline sync is worthwhile.

Here, risk is not an excuse to delay value forever; it identifies **the minimum evidence needed before expanding**.

## 10. Detailed Example: Splitting a Request into Incremental Releases

### 10.1. Initial Epic

> "As a learner, I want to resume learning from where I stopped under every condition so that my progress is always preserved."

The epic holds a valid goal yet is far too broad. The team analyzes across flow, rules, and risk:

| Lens | Missing Question | Discovery Action |
| --- | --- | --- |
| Flow | Do learners mostly return on the same device or switch devices? | Analyze account behavior and interview based on real past sessions |
| Rules | Does "progress" mean latest lesson, video timestamp, or active quiz question? | Consult domain experts and write concrete examples |
| Risk | Could simultaneous updates across devices lose progress? | Test concurrency and correctness invariants |
| Value | Does reducing search clicks actually bring learners back more often? | Trial a "Resume" slice; observe search time and continuation behavior |

### 10.2. Illustrative Story Sequence

| Sample Order | Small Story | Primary Lens | Observable Verification |
| --- | --- | --- | --- |
| **S1** | Logged-in learner with access resumes an unfinished lesson on the same online device | Main flow | Clicking "Resume" on course page opens exact lesson and valid saved spot |
| **S2** | New learner with no progress is guided to the first accessible lesson | State rule | With zero progress, start action opens valid lesson without empty errors |
| **S3** | Learner finishing a lesson is suggested the next lesson in course order | Business rule | Never sends them back to finished lesson wrongly; suggests right next lesson |
| **S4** | Learner logging in on a second device resumes from saved server progress | Multi-device flow | Reads and displays server progress accurately; zero cross-account leaks |
| **S5** | Progress is preserved under near-simultaneous updates per agreed conflict policy | Correctness risk | Tests covering conflicts, retries, and malformed payloads |
| **S6** | Learner studying offline can sync once connectivity returns | Exception flow + risk | Shows sync status, prevents bad overwrites, recovers safely |
| **S7** | Learner receives clear guidance when course access is revoked | Auth rule + UX | Restricted content blocked; clear explanation of why access stopped |

**Note:** Authorization, core data correctness, testing, error tracking, and security apply from S1. S7 only enhances **explanatory UX** after access checks are already enforced—never defer access protection until S7. Likewise, conflict handling cannot wait if S1 already exposes users to real data loss.

This sequence is purely illustrative. The Product Owner and team can reorder whenever evidence highlights a higher-value branch, an urgent dependency, or tighter initial scope boundaries.

### 10.3. Reading One Slice End-to-End

Story S1:

> **As a** logged-in learner with access to a course, **I want to** reopen my unfinished lesson directly from the course page **so that** I can continue without searching manually.

**Scope:** One learner, one authorized course, one unfinished lesson; performed online; system stores and restores valid position. Does not promise offline mode or multi-device concurrent sync in version one unless mechanisms exist and those cases are explicitly enabled.

**Observable value:** Learner locates the paused lesson and resumes immediately. The team can watch users complete the task and measure time from course page open to opening the right lesson using trustworthy telemetry.

**Mandatory quality:** Authorization, account-scoped progress lookup, automated tests covering criteria, graceful handling of malformed data, logs free of sensitive PII, and meeting Definition of Done.

### 10.4. Same Epic, Different Splits for Different Goals

| If the current priority is... | Prioritize slice... | Why |
| --- | --- | --- |
| Validate whether learners even use a "Resume" shortcut | S1 with an appropriate user group | Get early feedback on core value and flow |
| Fix existing sync bugs losing user progress | S5 or foundational correctness checks before expanding | Data integrity outranks new UI |
| Serve learners constantly switching phones | S4 much earlier | Multi-device flow is core value for that segment |
| Enforce content licensing rules | Access checks in every story, plus S7 for guidance | Mandatory safety, not an optional feature |

No universal "standard story list" fits every product. Proper order depends on value evidence, mandatory rules, and actual risks.

## 11. Writing Acceptance Criteria for Each Slice

**Acceptance criteria** specify behavioral and business conditions for a story to be accepted. They must be clear, testable, and aligned with chosen slice boundaries. When behaviors involve multiple conditions, **Given–When–Then** helps teams align using concrete examples.

Example S1:

~~~gherkin
Feature: Resume unfinished lesson

  Scenario: Learner reopens an unfinished lesson
    Given a learner is logged in and has access to course K
      And the learner has an unfinished lesson B in course K
      And the system holds valid progress for the learner on lesson B
    When the learner opens course K and selects "Resume"
    Then the system opens lesson B at the saved position
      And does not display progress belonging to any other account

  Scenario: Learner no longer has course access
    Given a learner is logged in but no longer has access to course K
    When the learner requests to resume lesson B in course K
    Then the system does not return lesson B content
      And displays an appropriate inaccessible status
~~~

Why include the "no access" scenario even though S7 comes later? Because **access protection is mandatory** from the very first slice. S7 refines helpful messages and recovery paths; S1 must block unauthorized content immediately.

### Separating Acceptance Criteria from Definition of Done

| Component | Answers the Question | Example |
| --- | --- | --- |
| **Acceptance criteria** | How must this specific story behave? | Clicking "Resume" opens the right lesson and position for eligible learners |
| **Definition of Done** | What shared quality bar must work meet to count as a complete Increment? | Code reviewed, appropriate tests pass, integrated, secure, docs/monitoring per org standards |
| **Outcome validation criteria** | Once shipped, did the solution truly deliver value? | Time to find lesson drops and resume completion shifts as hoped |

A story can pass both acceptance criteria and Definition of Done while its value hypothesis remains unproven by users. User feedback must then flow back into the backlog for adaptation.

## 12. Splitting with Concrete Examples: Turning Vague Rules into Cases

When the team disagrees on what "lesson finished" means, use **example mapping** or an example table:

**Story:** "When a learner finishes a lesson, the system suggests the next lesson."

| Card / Element | Discussion Example | Expected Result |
| --- | --- | --- |
| **Rule** | A lesson is marked finished when the learner meets that lesson type's completion rule | Clarify rule per lesson type |
| **Example** | Video watched past course-configured threshold | Mark finished; suggest next valid lesson |
| **Example** | Quiz score below passing threshold | Keep unfinished; guide learner to retry |
| **Example** | Final lesson of the course finished | Show course completion instead of suggesting a nonexistent lesson |
| **Open Question** | Can the next lesson have unmet module prerequisites? | Must decide access rule before confirming story |

Example cards reveal that "finished" hides several policies. You can pick the **most common lesson type** for slice one and add other types later. Still, agree with domain experts on baseline expectations and consequences of partial support.

### When Should a Rule Become Its Own Story?

A rule warrants its own story when it introduces **a new observable behavior** with clear value or risk and can be completed cleanly in a small scope. By contrast, cross-cutting safety rules (like "never view another user's data") belong as mandatory baseline checks on every relevant story.

Avoid hollow stories like "As the system, I want to check permissions to be valid" if it is just an internal technical check of a user action without standalone verifiable benefit. Yet legitimate security infrastructure upgrades can be valid technical backlog items without forcing "As a user..." syntax.

## 13. Checking Story Size and Quality Before Starting

A familiar reference checklist is **INVEST**:

| Criterion | Practical Question |
| --- | --- |
| **Independent** | Can the story be prioritized, built, and tested without forcing a chain of other stories at once? |
| **Negotiable** | Is there room to discuss implementation, scope, and approach? |
| **Valuable** | What benefit do users or beneficiaries gain from this slice? |
| **Estimable** | Is uncertainty clear enough to gauge relative scope and effort? |
| **Small** | Can it be finished at required quality within the current work cadence? |
| **Testable** | Are there concrete examples and observable results to confirm acceptance? |

INVEST is a **heuristic** (a thinking aid), not an absolute law. Some stories carry real dependencies or estimation uncertainty from new tech; surface and mitigate those risks instead of hiding them.

### Quick Review Table

| Question | If the Answer Is "No" |
| --- | --- |
| Does the story describe a concrete usage outcome? | Revisit the user need/behavior; check if it is actually a technical task |
| Can it be tested from a user/business viewpoint? | Add concrete examples and acceptance criteria |
| Can it finish across needed layers? | Narrow scope by flow/rule; decouple dependencies |
| Are mandatory safety rules included? | Put them in the current slice; never defer them |
| Is there data or a way to gather feedback? | Clarify the value hypothesis and how to observe it |
| Are deferred cases captured in the backlog? | Record variants/exceptions so they are not forgotten after slice one |

"Small enough" does not mean every story must take identical hours or story points. Reasonable size depends on team capability, complexity, DoD standards, and uncertainty. If stories repeatedly spill across cycles, inspect splitting habits and systemic blockers rather than pressuring lower estimates.

## 14. Splitting Anti-Patterns That Create Bad Backlogs

### 14.1. Splitting by Tech Layer and Calling Each a User Story

> Story A: create progress table. Story B: build REST API. Story C: build UI button.

These may be necessary **tasks**, yet users get zero value until all connect into a complete experience. Whenever possible, keep them under one vertical story and collaborate to reach Done.

### 14.2. Splitting So Fine Each Story Changes One Text Label

Stories like "Add button label," "Set button color," and "Add icon" bloat the backlog while losing connection to user needs. Usually these are UI polish steps or tasks inside a larger story. Treat a tiny tweak as an independent story only when it genuinely tests an independent value hypothesis.

### 14.3. Building a Pretty Happy Path While Skipping Safety

"Ship fast first, add authorization later" is an unsafe split if user data can leak. Mandatory rules for security, correctness, and access control must hold inside the shipped increment.

### 14.4. Dumping All Exceptions into One Final Story

A story like "Handle all edge cases" lacks boundaries, resists estimation, and is hard to test. Group exceptions by cause: network loss, revoked access, completion state, legacy data, concurrent sync. High-risk exceptions belong much earlier.

### 14.5. Ordering by "Easiest First" Instead of Value and Risk

Polishing button colors is fast, yet getting foundational sync assumptions wrong can force rewriting the whole architecture. Good ordering combines **value, uncertainty, impact, and dependencies**, not merely developer convenience.

### 14.6. Splitting Without Defining Support Boundaries

If the product only supports resuming on the same device, UI and docs must not imply "cross-device sync everywhere" before it exists. Clearly state supported boundaries, target trial groups, and migration plans when expanding.

### 14.7. Optimizing Completed Story Counts Instead of Outcomes

Higher Done counts can come purely from slicing tickets tiny without getting value to users any faster. Track **time from idea to usable increment, quality, feedback, and outcomes**, never ranking individuals by closed story counts.

## 15. Story Splitting and Collaboration in Scrum

In Scrum, the Product Backlog is an ordered list of what is needed to improve the product. **Product Backlog refinement** is the ongoing activity of making items smaller and clearer; it is not a mandatory timeboxed event in the Scrum Guide.

Teams can apply the three splitting lenses during refinement:

1. **Product Owner** clarifies goals, value, priority order, and product assumptions needing verification.
2. **Developers** examine flows, rules, technical risks, dependencies, testability, and what scope can reach Done.
3. **Domain experts, design, ops, security, or users** contribute real-world edge cases within relevant scope.
4. **Scrum Master** helps the Scrum Team understand and practice effective refinement and remove impediments, without overriding the Product Owner's Product Backlog accountability.

### Link to the Sprint Goal

A Sprint Goal is a shared objective for the Sprint, not a grab bag of unrelated tickets. If the Sprint Goal is "Logged-in learners can return directly to their current lesson," the team can select story S1 along with required quality work. Advanced stories like multi-device or offline support wait for a later Sprint once evidence and capacity align.

As new insights emerge, Developers and the Product Owner renegotiate scope to protect the Sprint Goal and Definition of Done. **Sensible scope adjustment never means lowering quality standards.**

### A Complete Increment Can Be Small

An Increment does not have to wait for an entire epic's features to be useful. A "resume unfinished lesson on same device" flow meeting Definition of Done within a fitting user scope already lets the team learn early. Increments can even release mid-Sprint once ready; Scrum does not force waiting until Sprint end.

## 16. Story Splitting and Flow Management in Kanban

Kanban helps teams visualize active stories, limit WIP, and spot bottlenecks. Splitting too large leaves items aging in "Doing" and delays feedback; splitting too tiny inflates coordination overhead and distorts throughput metrics.

Example workflow:

~~~text
Refined → Ready → In Development → Review / Test → Done
                  WIP limits per team policy across active stages
~~~

Supporting metrics:

| Metric | Meaning | Signal Related to Story Splitting |
| --- | --- | --- |
| **Cycle time** | Elapsed time from defined start point to completion point | Oversized or heavily coupled stories drive long, erratic cycle times |
| **Work item age** | Age of an item still in flight | Broad stories or unclear rules cause items to keep aging |
| **WIP** | Number of started, unfinished items | If active WIP piles up, finish current slices before pulling new ones |
| **Throughput** | Items completed per time window | Meaningful only alongside item size and work type; never an absolute "productivity score" |

**Changing how you split stories changes what your metrics mean.** If yesterday one ticket equaled a full user flow and today one ticket equals a CSS tweak, rising throughput does not prove faster value delivery. Keep work-item sizing consistent or annotate shifts explicitly.

Teams can define a policy: "An item enters Ready only when value goal, main flow/conditions, acceptance criteria, and key dependencies are clear enough." Keep policies pragmatic and revisit them when flow data exposes friction.

## 17. XP Keeps Small Slices Safe to Change

Splitting by flow and rules often means touching the same parts of the codebase repeatedly. If each edit breaks prior behavior, incremental delivery loses its advantage. Engineering practices commonly associated with **Extreme Programming (XP)** curb that risk:

- **Test-Driven Development (TDD)** defines and checks behavior per slice, especially business rules.
- **Refactoring** improves code structure while preserving existing behavior, keeping future rule additions cheap.
- **Continuous Integration (CI)** detects merge conflicts and integration errors early as multiple stories touch shared layers.
- **Pair programming / code review** spreads understanding of edge cases and design choices.
- **Small releases** gather early feedback on focused changes, limiting unverified work.

### TDD Example for Next-Lesson Selection Rules

~~~text
Red:
  When learner has not finished lesson B,
  "Resume" must open lesson B, not jump to lesson C.

Green:
  Write the minimal code needed to satisfy the rule.

Refactor:
  Extract lesson-selection logic into a clearly named function,
  keeping all prior tests green.

Next story:
  Once lesson B is finished, select valid lesson C
  per course policy.
~~~

TDD does not replace integration testing, security testing, or user value validation. It helps the team add business cases smoothly while preserving strong quality signals during change.

## 18. A 45–60 Minute Story-Splitting Workshop Flow

A refinement session with Product Owner, Developers, and domain representatives can follow six steps. Timings are suggestions for focus, not Scrum rules:

| Step | Suggested Time | Activity | Output |
| --- | --- | --- | --- |
| 1. Restate goal | 5 min | Clarify user, problem, outcome, and why prioritize now | One value-goal sentence |
| 2. Map journey | 10 min | List steps, main flow, and alternate branches | Flow map |
| 3. Clarify rules | 10–15 min | Write conditions, pass/fail examples, boundary cases | Rule table and open questions |
| 4. Spot risks | 10 min | Assess value, tech, data, safety, and dependency assumptions | Risks needing early proof |
| 5. Propose slices | 10–15 min | Pick one small story able to reach Done with AC and clear limits | First slice and follow-up stories |
| 6. Review & decide | 5 min | Check value, independence, measurement, quality, priority | Refined backlog and question owners |

### Sample Dialogue

**Product Owner:** "Learners complain they cannot find where they stopped. We want to cut the time they spend resuming."

**Developer:** "For version one, a logged-in learner on the same device can reopen their unfinished lesson with one button. Cross-device sync is riskier because of concurrent writes."

**Domain Expert:** "We still must check course access from the start; users who lost access cannot open old lessons."

**Tester:** "I suggest an example table for in-progress, unstarted, completed, and revoked access. In-progress is story one; authorization is mandatory."

**Product Owner:** "Agreed. Let's prioritize the in-progress flow safely while running a technical check on data conflicts before expanding cross-device. After slice one, we'll see if users actually find lessons faster."

The magic of this conversation is that **each perspective resolves a different piece of uncertainty**, rather than one side "writing a story and tossing it over the wall."

## 19. Practice Exercises

### Exercise A — Identify Vertical Stories vs. Technical Tasks

Classify these items:

1. "Create shopping-cart table in database."
2. "As a logged-in shopper, I want to add an in-stock item to my cart so that I can buy it later."
3. "Write POST endpoint for saving progress."
4. "As an in-progress learner, I want to click 'Resume' and open the right lesson without manual search."
5. "Create regression test suite verifying denial of access to another user's progress."

**Hint:** (2) and (4) are user-behavior stories suitable for vertical slicing. (1), (3), and (5) are technical tasks or quality work belonging inside stories or as justified technical backlog items. Tasks still matter; the key is **identifying value and completion correctly**.

### Exercise B — Split Using All Three Lenses

Epic: "As a shopper, I want to apply promo codes at checkout so that I receive eligible discounts."

Propose at least three stories, explaining each by lens:

- **By user flow:** Shopper enters one valid code and sees updated order total; variants for auto-applied codes or editing codes come later.
- **By business rules:** Percentage discount, fixed-amount discount, product-category restrictions, per-account limits, or expiration dates.
- **By risk:** Block reusing single-use codes, prevent negative totals, prevent race conditions double-applying discounts, ensure accurate payment totals.

**Constraint:** Never split so a "simple discount" story charges wrong totals or skips mandatory guards. If safety rules are unsolved, verify and enforce them before shipping checkout functionality.

### Exercise C — Pick the First Story

Suppose research shows:

- 70% of surveyed users study on one device per course, though the sample is small.
- Support logs report lost progress on some multi-device accounts.
- The team has zero tests for concurrent progress updates.
- The Product Owner wants proof that a "Resume" button speeds up finding lessons.

Which story would you pick first and why? Do you need a parallel technical spike? What must be in Definition of Done for slice one? How do you avoid over-generalizing from a small survey?

**Reasoning hint:** You might build the simple online flow to test demand while simultaneously testing data-loss and authorization risks if real users could be affected. Exact order depends on release constraints and extra evidence. A strong answer demonstrates **reasoned trade-offs**, not merely picking easy work.

### Exercise D — Write Acceptance Criteria

Write at least three Given–When–Then examples for "Learner who finishes current lesson is suggested the next valid lesson," covering:

1. A next lesson exists and the learner has access.
2. The learner just finished the final lesson.
3. The next lesson has unmet prerequisites.

Then answer: which criteria belong to story behavior, which are cross-cutting quality standards, and what post-release metric confirms users actually benefit?

## 20. Pre-Commit Checklist for Story Splits

- [ ] **User, problem, and desired value** of the large story are clearly stated.
- [ ] **Main user flow** and key variants are mapped out.
- [ ] The first slice is small enough to deliver one **complete, usable behavior**.
- [ ] Separate database/API/UI layers are not disguised as standalone value-delivering user stories.
- [ ] **Extensible rules** are separated from **mandatory safety and correctness rules**.
- [ ] Decision tables or concrete examples surface states, conditions, and edge cases.
- [ ] Major **value, usability, technical, quality, and dependency risks** are identified.
- [ ] High-consequence assumptions are tested **before broad investment**.
- [ ] **Spikes reducing uncertainty** are clearly distinguished from **stories delivering Increments**.
- [ ] Stories carry clear acceptance criteria and meet Definition of Done.
- [ ] Feature boundaries, supported users, and unsupported behaviors are communicated honestly.
- [ ] **Outcome** observation is planned alongside functional verification.
- [ ] Remaining stories stay in the backlog, ready to reorder on new feedback.
- [ ] Execution order balances **value, risk, and team capacity**, not coding ease alone.
- [ ] Flow metrics are interpreted alongside story size/type and never used to rank individuals.

## 21. Summary and Further Reading

**Splitting by user flow** answers: *what is the smallest path that already delivers value and can be tested with users?*  
**Splitting by business rules** answers: *which behavior varies by state, condition, and policy while mandatory rules hold from day one?*  
**Splitting by risk** answers: *what must we prove early to avoid building the wrong thing, corrupting data, or creating costly coupling?*

Combined, these three lenses produce a stream of **small Increments ready to verify and learn from**. User stories invite conversation about desired user outcomes; technical tasks, tests, design, and deployment make those outcomes real. Agile gains adaptability when teams deliver incremental value, protect quality, and use what they learn to steer the backlog.

Helpful references:

- [Manifesto for Agile Software Development](https://agilemanifesto.org/): values and principles of early delivery, feedback, and adaptation.
- [The Scrum Guide](https://scrumguides.org/): Product Backlog refinement, Sprint Goal, Increment, Definition of Done, and Scrum accountabilities.
- Bill Wake, "INVEST in Good Stories, and SMART Tasks" (2003): guiding questions on story independence, value, estimability, size, and testability.
- Jeff Patton, *User Story Mapping* (2014): visualizing user journeys to find valuable release slices.
- Gojko Adzic, *Specification by Example* (2011): clarifying business rules and scenarios with verifiable examples.

**Key takeaway:** A well-split story is not merely "small enough to code"; it is **complete enough to yield a user-recognizable outcome, clear enough to test, and small enough for the team to validate value or cut risk early**.
