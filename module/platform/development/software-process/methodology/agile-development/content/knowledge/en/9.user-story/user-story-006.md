# Vertical Slicing to Deliver Verifiable Results

A team receives a requirement: "Learners can resume watching a video from where they stopped." The team splits the work into three items: **build the UI**, **write the API**, and **create the progress table**. After a week, each item can be marked "done," yet learners still cannot resume a lesson: the UI is not calling the API properly, the API is not integrated with real storage, and the restore behavior has never been tested.

If the team instead splits into a smaller piece that **cuts across the required layers**—from learner interaction to business logic, persistence, and screen feedback—they can verify a complete behavior much sooner. This approach is called **vertical slicing**.

In the **User story** chapter of the **AGILE_DEVELOPMENT** module, the aim is not simply "splitting tickets small to move fast." The team needs to create usable, verifiable slices of the product, gather early feedback, adapt the backlog, deliver incrementally, and continuously improve. Scrum, Kanban, XP, and flow metrics all support that aim.

After this lesson, you will be able to:

- Distinguish **vertical slices delivering end-to-end behavior** from **horizontal slices split by technical component**.
- Choose slice boundaries by user, scenario, business rule, and expected outcome.
- Break a large story into smaller valuable stories with acceptance criteria and independent verifiability.
- Distinguish evidence of **building it right** from evidence of **genuinely creating value**.
- Spot the risks of "splitting small" by deferring testing, authorization, integration, or essential quality.
- Use feedback, the backlog, Sprint Goals, WIP, and flow metrics to improve slicing.

## 1. What Is a Vertical Slice?

A **vertical slice** is a small portion of functionality that delivers **one meaningful end-to-end behavior**, passing through whichever system components that behavior needs. For instance, in a web system, a vertical slice might include:

1. An entry point for the user, such as a screen, button, or client-facing API.
2. Necessary input validation, authorization, and business rules.
3. Processing and storing/reading data if persistence is required.
4. An observable result for the user or calling system, including key error states.
5. Testing, integration, and quality conditions so the slice is genuinely usable.

This is a way of **scoping functionality**, not a rule that every story must touch a brand-new UI, backend, and database. If a behavior only requires changing one existing component, the vertical slice may touch only that component. What matters is that **end-to-end behavior works**, not how many architectural layers were edited.

By contrast, a **horizontal slice** divides work by role or technical layer: "finish the whole database," "finish the whole API," "finish the whole UI." These items may be valid technical work, yet usually **do not by themselves produce a user-verifiable outcome**.

### Illustration

~~~mermaid
flowchart LR
    subgraph Horizontal["Horizontal split: finish each layer"]
        direction TB
        U1["Entire UI"]
        A1["Entire API"]
        D1["Entire database"]
        U1 --- A1
        A1 --- D1
    end

    subgraph Vertical["Vertical split: finish each behavior"]
        direction TB
        V1["Slice A: basic save and resume progress"]
        V2["Slice B: cross-device sync"]
        V3["Slice C: handle offline mode"]
        V1 --> V2
        V2 --> V3
    end
~~~

The diagram shows **two ways to organize scope**; it does not imply real systems have only three layers or three slices. With vertical slicing, each slice contains the UI/API/data changes needed for its own behavior and is integrated before being considered complete.

### Comparison Table

| Question | Horizontal Split by Tech Layer | Vertical Split by Behavior |
| --- | --- | --- |
| What is the primary unit of work? | A layer, component, or specialty activity. | A small end-to-end use case. |
| After one item finishes, what new thing can users do? | Possibly nothing yet. | Perform one meaningful behavior within the chosen scope. |
| When is integration verified? | Easily pushed to the end after all layers finish. | Integrated and verified within each slice. |
| When do we get product feedback? | Often after waiting on multiple items. | Opportunity for feedback after each usable piece. |
| Do UI/API/database tasks still exist? | Usually treated as separate delivery items. | **Yes**, as tasks supporting an end-to-end story. |
| Common risk | Many items marked "done" while nothing runs yet. | Slice named too small, lacking quality or real value. |

**A simple test:** once a slice is finished, can the team **demonstrate real behavior**, verify the result, and explain who benefits? If the answer is only "the table is created" or "the API returns 200 with mock data," it is usually not yet a value-creating slice.

## 2. Why Vertical Slicing Matters in Agile

### 2.1. Early Feedback Tests Assumptions, Not Just Code

Every story holds assumptions: do users actually need this behavior, do they understand the UI, do business rules make sense, can the system run it safely? Vertical slicing tests these assumptions through a working piece before building out an entire large feature.

For example, if learners cannot locate the "Resume" button, the team needs to fix navigation. Building the entire backend first discovers this interaction issue far too late. Conversely, building a clickable screen with no real progress persistence leaves the team unable to confirm "returning to the exact spot" works.

### 2.2. Reduce Work in Progress and Integration Cost

Working on "entire UI," "entire API," and "entire database" in parallel accumulates large batches of unintegrated changes. Interface mismatches, field naming bugs, error handling gaps, and authorization flaws surface all at once during integration.

A small vertical slice pushes the team to resolve integration within a narrow scope right away. Work in progress (**WIP**) drops, review cycles shorten, and true completion status becomes visible early.

### 2.3. Create Options to Reorder Priorities

After the first slice, feedback may reveal users strongly need resuming on **the same device**, while cross-device sync is rarely needed. The team can defer sync to focus on content or video playback speed. If the feature had been packaged as one giant technical bundle, pivoting would be much harder.

### 2.4. Deliver Increments Sustainably

In Scrum, an **Increment** must be usable, integrated with prior Increments, and meet the **Definition of Done (DoD)**. Vertical slicing is a **scoping technique** that helps create Increments; the two concepts are not identical. A vertical story failing DoD is still incomplete, and a Done Increment does not automatically have to be released to all users.

Vertical slices shine when the team balances **value, correctness, and ongoing changeability**.

## 3. "Verifiable Results" Have Two Levels

A common mistake is merging **verifying the solution was built right** with **validating the solution actually delivers value**.

### 3.1. Verifying the Solution Works Properly (Verification)

The team can verify:

- Authorized users clicking "Save progress" have their progress stored accurately.
- Reopening the lesson restores the saved timestamp within agreed tolerance.
- Other users cannot view or overwrite progress belonging to someone else's account.
- When saving fails, the UI never falsely claims progress was saved.
- New changes do not break existing core learning flows.

This checks **agreed behavior and quality**, typically expressed through acceptance criteria, automated tests, integration tests, and DoD.

### 3.2. Validating the Solution Solves the Need (Validation)

Once the slice is used in an appropriate trial scope, the team examines:

- Do learners find and click "Resume"?
- Do they return to lessons within the expected timeframe?
- Does resuming reduce time spent hunting for their previous spot?
- Do lesson completion rates improve, or do other obstacles still block them?

This is a question of **product value**. A feature passing every test case may still fail to solve the real problem. To draw impact conclusions, inspect sample size, baseline behavior, and contextual shifts; never treat simple before/after periods as automatic causal proof.

### Connecting Goals to Evidence

| Question Layer | Illustrative Tool | Sample Evidence |
| --- | --- | --- |
| **Expected value** | Product Goal, outcome statement, hypothesis. | Learners want less friction finding where they left off. |
| **Slice behavior** | User story and acceptance criteria. | Reopening a lesson starts at the saved spot when authorized. |
| **Completion quality** | Definition of Done, testing, and operability. | Software integrated, critical tests pass, no cross-account leaks. |
| **Product effectiveness** | Demo, user trials, outcome metrics. | Users resume more easily and return to lessons more often. |

A vertical slice should be designed so **technical verification can happen immediately** and **value validation has a fitting signal once in use**.

## 4. From a Large Story to Small Vertical Slices: A Practical Workflow

No single slicing formula fits every system. This workflow helps the team collaborate with the Product Owner, users, and specialists to find small, meaningful pieces.

~~~mermaid
flowchart TD
    A["1. Clarify user and expected outcome"] --> B["2. Map end-to-end journey/actions"]
    B --> C["3. Pick simplest valuable path"]
    C --> D["4. Cut by variants, rules, data, or user groups"]
    D --> E["5. Write acceptance criteria and quality constraints"]
    E --> F{"Can it run, be verified, and deliver value?"}
    F -->|Not yet| G["Adjust boundaries or combine slices"]
    G --> C
    F -->|Yes| H["6. Order backlog by goal and risk"]
    H --> I["7. Finish, gather feedback, and split further if needed"]
    I --> A
~~~

### Step 1 — Describe Problem and Outcome, Never Default to Solution

Start by asking:

> "Who faces what obstacle, and what outcome proves they are better supported?"

Example: "Learners who stop mid-video must hunt for where they left off; we want them to resume quickly without scrubbing manually."

Do not start with "create progress table, add API, add button," because those are **implementation tasks**, not learner outcomes.

### Step 2 — Map the User Journey End-to-End

A basic journey might include:

1. Learner opens an authorized lesson.
2. Watches part of the video.
3. Pauses or leaves the lesson.
4. System saves playback position.
5. Learner returns.
6. System restores the saved position and gives clear feedback.

Each step is an **activity within the journey**; do not automatically turn each step into an independent story. Building only "save progress" without any way to restore it leaves learners without usable value.

### Step 3 — Choose the Thinnest Valuable Path

The first slice might constrain scope to:

- Logged-in users only.
- A single video lesson the learner is authorized to watch.
- Device has network connectivity during save/read.
- Restoring the saved position on the next lesson open.
- Clear states when no progress exists yet or saving fails.

Limiting **support scope** keeps the slice small while preserving essential correctness and safety conditions.

### Step 4 — Split Out Variants for Later Slices

After the basic path, consider:

- Resuming on another device.
- Syncing after losing network and reconnecting.
- Viewing a list of all in-progress lessons.
- Resolving multiple positions if a learner opens the same lesson on two devices.

For every subsequent slice, ask: **what new capability does the user gain, and how do we verify it?**

### Step 5 — Define Acceptance Criteria and DoD

Acceptance criteria describe functional cases; DoD defines shared quality standards the finished piece must meet. Do not cram every advanced case into slice one, yet never drop non-negotiable constraints like authorization or data integrity.

### Step 6 — Order to Reduce Risk and Learn Early

The first slice is often the high-frequency path with few dependencies and easily verifiable value. However, if the biggest risk is **accurately storing progress under real load**, the team can prioritize a short technical test before or inside slice one to reduce risk.

### Step 7 — Finish and Re-evaluate the Plan

After demoing or releasing within an appropriate scope, observe behavior and decide: keep as is, refine, expand, or drop remaining slices. **A vertical slicing map is a changeable plan**, not a commitment to build every variant conceived on day one.

## 5. Common Vertical Slicing Patterns

You can split a large story by **behavioral scope**, **business rules**, **user segments**, **data**, **channels**, or **error/edge scenarios**. The patterns below are suggestions for crafting end-to-end slices; they are not mandatory sequential steps.

| Splitting Pattern | Large Story | Sample First Slice | Potential Follow-Up Slices |
| --- | --- | --- | --- |
| **By end-to-end action** | Manage all appointments. | View open slots and book one valid slot. | Reschedule, cancel, reminders. |
| **By business rule** | Apply every discount type. | Apply one percentage promo code under clear rules. | Fixed-amount codes, per-user limits, stacked promos. |
| **By user group** | Every role views reports. | Instructors view authorized class reports. | Admins view multi-class rollups; learners view personal stats. |
| **By data variant** | Import all roster formats. | Import CSV with agreed columns and valid error reporting. | XLSX, custom column mapping, large files. |
| **By access channel** | Book across all platforms. | Web booking for logged-in users. | Mobile app or other support channels. |
| **By search capability** | Advanced search. | Search by main keyword and view matching results. | Multi-filter, suggestions, custom sorting. |
| **By automation level** | Automated course recommendations. | Curate recommendations via one clear, evaluable rule. | Complex recommendation models once evidence supports it. |
| **By output/artifact** | Export all report formats. | Export one accurate report type with proper permissions. | Additional templates and custom settings. |

A pattern creates a true **vertical slice** only when it completes a behavior from start to result. For example, "only create the percentage-promo database table" remains a technical task even if motivated by the **business rule** pattern.

### 5.1. Basic Path First, Variants Later — With Clear Guardrails

Teams often pick the **happy path** first: valid, common, and valuable. Yet that never means "skip errors and access control."

In a booking feature, even the basic path must verify **slot availability at confirmation time**, block illegal double-bookings, and handle failures properly. A booking feature that occasionally double-books is not a "usable MVP" merely because its UI looks simple.

You can defer **advanced variants** like group bookings or custom reminders; never defer correctness guarantees for the behavior you are shipping.

### 5.2. Simple Business Rules First

A pricing system may support complex tax, promo, and refund rules. The team can begin with one business-approved case calculated accurately with full checks. Additional variants arrive only when genuinely needed.

However, if a legal rule applies immediately to **every transaction** in the target scope, you cannot "push it to next Sprint" while letting real users transact incorrectly.

### 5.3. One User Group First

If a platform serves learners, instructors, and admins, the team can build valuable behavior for one group first. That shrinks UI surfaces and permission combinations to build upfront.

**Access control for that first group must still be airtight.** "Only supporting instructors initially" does not mean any logged-in account can read instructor data.

### 5.4. One Integration or Format First

When a product must export data to multiple systems, start with one format users actually consume and can verify clearly. Handle errors, invalid data, and permissions within supported scope. Never choose a format solely because it is easy if target users cannot use it.

### 5.5. Controlled Manual Operations Before Full Automation

During discovery, a manual internal step can quickly test value before investing in heavy automation. Still, if users interact with a live product, be transparent about limits, maintain operational readiness, and protect data. This aligns with MVP thinking, **without calling an ad-hoc manual task a Done Increment**.

### 5.6. Vertical Slices Do Not Mean "Frontend Only"

A clickable prototype helps test UI interaction; it is not yet a working product slice. If a story promises "learners can save and revisit progress," slice one needs reliable save and restore within stated scope. Never mark a story Done using mock data unless the story was explicitly scoped as a **prototype experiment** with its own learning goal and completion criteria.

## 6. End-to-End Example: Slicing "Resume Learning" Vertically

Suppose a learning platform team plans for an initial request:

> "The system must remember progress for every video across all devices, work offline, send study reminders, and provide teacher reports."

This is a broad scope mixing multiple behaviors, conditions, and actors. Building everything before getting feedback risks creating features nobody needs.

### 6.1. Find the Product Goal

After discussion, the team agrees on the first problem to solve:

> **Learners who pause a video mid-way struggle to find their spot again; we want them to resume quickly and test whether returning becomes smoother.**

The team does not assume the feature automatically boosts course completion. That remains a hypothesis to verify with trial evidence.

### 6.2. Draw a Simple Story Map

| Journey Step | Start | Watching | Leave Lesson | Return | Resume |
| --- | --- | --- | --- | --- | --- |
| **Slice V1: single lesson, online** | Open authorized lesson. | Play video and track position. | Save latest position. | Reopen the same lesson. | Restore saved position. |
| **Slice V2: multiple lessons** | Open one of several authorized lessons. | Track position per lesson. | Persist per lesson. | View in-progress lessons list. | Pick the right lesson to resume. |
| **Slice V3: cross-device** | Log in on another device. | Define progress update rules. | Save securely across devices. | Read shared progress. | Resolve conflicting progress updates. |
| **Slice V4: offline** | Open offline-enabled lesson. | Record locally where supported. | Persist while offline. | Regain connectivity. | Sync and report errors clearly when needed. |

The rows are **candidate slices** across the journey; the columns are **steps in behavior**. This is a discussion tool. Depending on the real product, V1 and V2 might merge, or one slice might split further if still oversized.

### 6.3. Write the Story for Slice V1

> **As a** logged-in learner authorized to watch a video, **I want to** reopen the video at my most recently saved position from my last session, **so that** I do not have to search for where I stopped.

Agreed boundaries:

- Supported while device has network connectivity.
- Access permission verified under current rules.
- Position stored per account and lesson, sufficient to restore on reopen.
- Clear handling when no progress exists or saving fails.
- Cross-device conflict resolution and offline mode are not promised in this slice.

This story focuses on **an achievable learner outcome** rather than a to-do list of "database, API, UI."

### 6.4. Executable Acceptance Criteria

~~~gherkin
Feature: Resume video from saved position

Scenario: Restore position for an authorized learner
  Given a learner is logged in and authorized to view video "Lesson A"
  And the system has saved position 05:40 for the learner on "Lesson A"
  When the learner reopens "Lesson A"
  Then the video can resume at 05:40 within agreed tolerance
  And the screen displays the correct lesson title

Scenario: No saved position exists yet
  Given a learner is logged in and authorized to view video "Lesson A"
  And no saved position exists for the learner and "Lesson A"
  When the learner opens "Lesson A"
  Then the video starts from the beginning
  And the system does not falsely claim progress was restored

Scenario: Cannot view another account's progress
  Given account "Learner B" is not authorized to view progress of "Learner A"
  When "Learner B" requests progress belonging to "Learner A"
  Then the system rejects the request per authorization policy
  And does not disclose "Learner A"'s private progress data

Scenario: Progress save fails
  Given a learner is watching an authorized video
  And saving position encounters a server error
  When the app receives the failure response
  Then the app does not display a false save-success confirmation
  And provides feedback or a retry option per agreed UX
~~~

These are behavioral examples. During implementation, the team also aligns on save triggers (pause, page exit, periodic intervals...), allowed tolerance, processing timeouts, and playback behavior near the end of a video. Never bake undecided details into code by guessing.

### 6.5. Technical Tasks **Inside** V1

| Implementation Task | Why Needed | Who Might Do It |
| --- | --- | --- |
| Create progress persistence structure per account and video if absent. | Durable data to resume later. | Member with data/backend skills. |
| Add authenticated, authorized read/write progress endpoints. | Perform behavior within valid scope. | Developers collaborating with security/domain peers. |
| Connect video player interactions to save/restore actions. | Learners can actually use the behavior. | Developers with frontend skills. |
| Test behaviors, errors, permissions, and integration. | Ensure reliable operation meeting completion bar. | Developers and relevant testing specialists. |
| Instrument permitted usage signals and gather feedback. | Validate value hypothesis after trial rollout. | Product Owner, product, and engineering together. |

Tasks can be picked up by different people, yet **jointly serve one end-to-end story**. They do not automatically become independent user stories. Avoid closing V1 when only the first three tasks are finished without end-to-end verification.

### 6.6. What Counts as Done?

**Acceptance criteria** confirm V1 behaves within scope. **Definition of Done** may require appropriate automated tests, integration to main branch, change controls, quality reviews, required operational docs, and organizational security checks.

If a piece fails DoD, it is not Done in Scrum. If it is Done yet unreleased to learners, the team has a usable Increment **without yet having real user value evidence**.

### 6.7. Gather Feedback Before Choosing V2

After a controlled V1 release, the team can observe:

- Percentage of video opens where progress restores successfully.
- Rate at which paused learners return within a chosen timeframe.
- Time needed to resume the right spot compared to before.
- Save/read failures or reports of lost progress.
- Whether learners actually want a "list of all in-progress lessons."

If feedback reveals learners cannot find links back to unfinished lessons, V2 might prioritize **a homepage resume shortcut** instead of cross-device sync. If data shows frequent phone/desktop switching, V3 moves up. **Slice order should reflect what the team learns**, not stay frozen from when the story map was drawn.

## 7. Stories Small Enough Yet Valuable: Checking with INVEST

INVEST is a guideline set for discussing user story quality:

| Letter | Meaning | Question for a Vertical Slice |
| --- | --- | --- |
| **I – Independent** | Relatively independent. | Can this slice be prioritized, tested, or shipped with minimal dependencies? |
| **N – Negotiable** | Open to negotiation. | Can the team change implementation or boundaries while keeping the goal? |
| **V – Valuable** | Valuable. | What concrete outcome do users or stakeholders gain? |
| **E – Estimable** | Reasonably estimable. | Do we understand scope and uncertainty well enough to plan? |
| **S – Small** | Small enough. | Can it be finished and verified within a fitting work cadence? |
| **T – Testable** | Testable. | Are there observable inputs, behaviors, and outcomes? |

**Independent** does not mean zero real dependencies. In a product, V2 may build upon V1. The goal is minimizing coupling that forces waiting on many stories before delivering value.

**Small** has no absolute story-point limit. A small slice is one the team can finish, integrate, and verify within its delivery cadence. If a story remains too big, check what variants can split while preserving an outcome.

**Valuable** does not require every slice to display a brand-new screen. Improvements in load speed, access control, reliability, or recoverability can carry measurable value for users and operations.

### Three Quick Sanity Questions

1. **What can we demo?** Demonstrate a meaningful task or outcome, not just code files or a bare endpoint.
2. **What can we test?** Cover key passing and failing cases with observable acceptance criteria.
3. **What can we learn?** Once finished, what signal tells us whether to continue or pivot?

A slice answering all three well is usually a strong candidate to prioritize.

## 8. How Should Foundational Technical Work Be Handled?

Some necessary work **does not easily split into standalone user value**, such as setting up initial authentication, upgrading infrastructure, migrating data, rotating certificates, or fixing security risks.

Do not slap "vertical user story" onto every task just to make the backlog look uniform. Distinguish:

- **End-to-end value story:** a user or consuming system triggers a meaningful behavior.
- **Enabler / technical task:** enabling or foundational work with clear completion criteria and justification.
- **Timeboxed Spike / PoC:** investigation answering an unknown question whose output is evidence or a decision, without pretending a product feature exists.

### Right-Size Foundational Tech to Near-Term Needs

For instance, saving video progress requires storage. Instead of "design a progress warehouse supporting every lesson type, device, and future activity," build a structure serving V1 at required quality, document assumptions, and extend when real needs arrive.

However, if legal requirements, resilience, or known data constraints demand a specific foundational design, **address that right away** rather than dismissing it as "unnecessary" polish.

### Walking Skeleton and Value Slices

A **walking skeleton** is a thin path through core components, often used to prove the system connects and deploys end-to-end. It helps reduce integration risk, yet displaying only "Hello world" delivers negligible user value.

To turn it into a vertical product slice, add **minimal useful behavior**, such as letting users view a real list of authorized courses instead of merely proving frontend calls backend.

### Feature Flags Do Not Turn Unfinished Work into Done

Feature flags help control who sees a finished feature. They never replace DoD, testing, or safety. If software contains serious bugs hidden behind a flag, the team cannot claim that behavior meets quality standards.

## 9. Poor Splitting Patterns to Avoid

| Poor Split | Risk | Improvement |
| --- | --- | --- |
| **"UI story," "backend story," "database story"** for one behavior. | Stories marked done with no working flow. | Create one outcome-focused story; place UI/API/data as tasks inside it. |
| **One huge story bundling every variant.** | Long wait before integration; slow feedback. | Pick one useful flow first, then split by role, rule, and case. |
| **Building screens with mock data and calling it Done.** | Users cannot perform real tasks; false progress. | If it is a prototype, state the learning goal; if a product story, wire end-to-end. |
| **"Happy path first, security and errors later."** | Risks data corruption, wrong results, and lost trust. | Defer scope variants only; keep essential controls and error handling. |
| **Splitting down to tiny UI buttons.** | Every ticket is "small" with no standalone outcome. | Group actions enough to form a useful behavior. |
| **Each story depends on four others to run.** | Heavy waiting and rigid priorities. | Choose narrower yet complete boundaries; reduce coupling via design and collaboration. |
| **Slicing small yet deferring integration until Sprint end.** | Loses early feedback; causes merge conflicts. | Integrate, run tests, and demo each slice as it finishes. |
| **Measuring success by closed story counts.** | Encourages fragmenting tickets with no added value. | Track completion time, quality, and user outcomes alongside throughput. |

**Note:** the exact same item might be a valid story in one system and merely a task in another. For example, "API to query open slots" can be an end-to-end product for external partners consuming the API. If the API only serves one screen inside the current app, a standalone endpoint rarely produces an outcome by itself.

## 10. Vertical Slicing in Scrum, Kanban, and XP

### 10.1. Scrum: Selecting Work Achievable Within a Sprint

In Scrum, the Product Owner is accountable for maximizing value and ordering the **Product Backlog**. Developers are accountable for the implementation plan, quality, and creating a usable Increment. Product Backlog refinement helps clarify, slice, and deepen understanding of top-priority items.

In **Sprint Planning**, the team crafts a clear **Sprint Goal**, then selects feasible scope. Vertical slicing helps Developers pick behavioral increments completable within the Sprint rather than taking on an oversized, hazy feature. During the Sprint, Developers adapt the **Sprint Backlog** as they learn, negotiating scope with the Product Owner if needed without endangering the Sprint Goal.

In **Sprint Review**, a Done Increment is inspected against product goals and stakeholders share feedback—an opportunity to judge whether the next planned slice still warrants priority.

**Never force stories to split just so every person gets their own ticket.** Team members can collaborate on the same slice; finishing a shared outcome matters far more than keeping everyone individually "busy."

### 10.2. Kanban: Less Work in Progress, More End-to-End Completion

Kanban uses workflow visualization, explicit policies, WIP limits, and flow metrics to expose bottlenecks. Vertical slicing pushes smaller items through the workflow, making wait times between dev, review, testing, and release easier to spot.

For example, if several slices pile up waiting for testing, the team can **swarm to finish active slices** before pulling new stories. Reducing WIP shrinks time to genuinely verified results.

Kanban does not require every item to be a user story. Ops work, bugs, and technical improvements need explicit policies too, yet whenever possible aim for **complete value rather than stockpiling half-finished tasks**.

### 10.3. XP: Keeping Small Slices Safe to Change

**Extreme Programming (XP)** practices keep small vertical slices continuously deliverable:

- **TDD and automated testing:** express expected behavior as repeatable checks, catching regressions fast.
- **Continuous Integration:** integrate changes frequently, avoiding long-lived branch merges.
- **Refactoring:** keep code clean and adaptable as new slices arrive.
- **Pair Programming:** share context and tackle tricky integrations together.
- **Simple Design:** solve today's requirements cleanly without over-engineering imaginary futures.

Not every team adopts all XP practices, yet any team aiming for continuous small slicing needs a technical foundation solid enough that **each change does not rapidly inflate the cost of maintaining existing code**.

## 11. How Do We Measure Vertical Slicing Effectiveness?

Splitting stories is a means to an end: delivering value early, reducing risk, and maintaining quality. Never measure success solely by **completed story points** or **closed ticket counts**.

### 11.1. Flow Metrics

| Metric | Meaning | Question When Slicing |
| --- | --- | --- |
| **Lead time** | Time from when a request is recorded to completion, per team boundaries. | Which requests wait too long before yielding value? |
| **Cycle time** | Time from starting work to item completion. | Are slices too big, blocked, or integrated too late? |
| **Throughput** | Items completed per time window. | Are item sizes reasonably steady, or did counts jump merely from over-splitting? |
| **WIP** | Items started but not yet finished. | Are too many half-baked slices stuck across stages? |
| **Work item age** | Elapsed time for items still in progress. | Which slice has aged too long and needs help or re-slicing? |

Breaking a 20-day story into two 6-day slices can yield earlier feedback. Still, do not claim splitting **boosted productivity** if slices carry bugs, skip tests, or fail to help users.

### 11.2. Quality Metrics

- Share of completed slices actually meeting DoD.
- Defects found in integration or production, broken down by severity.
- Rework caused by misunderstood acceptance criteria.
- Time to detect and resolve user-impacting bugs.
- Stability of existing behaviors as new slices ship.

If cycle time drops while serious defects rise, check whether scope was cut recklessly.

### 11.3. Value Metrics

For "Resume learning," the team might track:

- Rate of successful playback position restoration.
- Time from opening a lesson to resuming the right spot.
- Rate of paused learners returning to lessons.
- Lesson/course completion rate if that is a product goal.
- Direct feedback on whether finding prior content feels easier.

**Distinction:** successful restoration is a functional outcome; learners returning and finishing lessons are broader product outcomes. Both metric sets complement each other.

### 11.4. Evaluate Changes Cautiously

Suppose after slicing stories and shipping slice one, median time from start to Done drops from 14 days to 6 days. Treat this as a **promising signal worth examining**, while weighing item count, complexity, team changes, DoD shifts, and measurement window. Never claim slicing alone caused the drop without broader evidence.

## 12. A Refinement Session to Find Vertical Slices

Hold a short discussion with the Product Owner, Developers, and relevant specialists. The aim is leaving with **a few verifiable slices**, not designing the entire system upfront.

### Needed Inputs

- A problem, target user, and expected outcome.
- An oversized story or epic plus representative business examples.
- Known constraints: permissions, data, operations, legal, dependencies.
- Available feedback, usage data, or missing assumptions.

### Suggested Steps

1. **Align on goal:** "Once slice one finishes, who can accomplish what?"
2. **Map journey:** from initial action to user-observable result.
3. **Find thin path:** pick one user group, one rule, and one high-value scenario.
4. **List variants:** business exceptions, other segments, formats, scale, advanced integrations.
5. **Set safety boundaries:** define non-negotiable controls and error cases.
6. **Write acceptance criteria:** at least one passing case and key failure cases.
7. **Check independence:** can each slice be demoed, integrated, and prioritized separately?
8. **Order slices:** pick the slice that best cuts risk or maximizes feedback; record unknowns.

### Vertical Slice Notes Template

~~~text
Slice name:
User or beneficiary:
Problem and expected outcome:
End-to-end behavior in scope:
Variants / groups NOT yet supported:
Mandatory quality constraints:
Success example:
Failure example to handle:
Acceptance criteria:
Demo / technical verification method:
Value feedback or metrics to collect:
Dependencies and assumptions to verify:
Consider next slice only when:
~~~

This template is a conversation aid. Do not turn it into bureaucracy for tiny bug fixes; capture **just enough for everyone to share the same view of the outcome**.

## 13. Exercise: Split a Large Story into Three Vertical Slices

An online learning platform team receives a request:

> "Instructors need to see progress for all learners across all courses, filter by any criterion, export PDF and Excel reports, get dropout-risk alerts, and see AI outcome forecasts."

Suppose observed need is: **instructors want to spot learners who missed lesson deadlines so they can offer early support**. Completion data already exists and class-level permissions are defined. The team lacks evidence justifying AI forecasts or fully customizable reports yet.

### Tasks

1. Rewrite the **expected outcome** from an instructor's viewpoint instead of listing features.
2. Pick a **V1 slice** spanning UI, data, and permissions that can be demoed and verified.
3. Propose **V2 and V3** expanding toward likely validated needs, noting what can wait.
4. Write at least **three acceptance criteria** for V1: overdue learners present, none overdue, and unauthorized class access.
5. List V1's technical tasks and explain why they are **not three standalone horizontal stories**.
6. Pick one user-outcome metric and two workflow metrics to check slicing effectiveness.
7. State one piece of evidence that would cause the team **not to build V3** as originally planned.

### One Reference Solution

**Expected outcome:** Instructors accurately see which learners in their assigned classes have overdue lessons so they can reach out to the right people.

| Slice | End-to-End Behavior | What Is Verified |
| --- | --- | --- |
| **V1** | Instructor logs in, selects an authorized class, and views the list of learners with overdue lessons. | Accurate data by class, lesson, and deadline; no cross-class data leaks. |
| **V2** | Instructor filters the list by lesson or due date within their class. | Accurate filtering that speeds up finding learners needing help. |
| **V3** | Instructor exports the overdue-learner list in the format actually needed for outreach. | Export matches list, preserves permissions, and output is genuinely usable. |

**Deferred:** AI forecasts, arbitrary custom reporting, and multi-format exports until demand is proven. If post-V1 data shows instructors simply message learners directly inside the app, V3 "export report" may prove unnecessary; adapt the backlog instead of blindly building the old plan.

**Illustrative V1 acceptance criteria:**

~~~gherkin
Feature: View learners with overdue lessons in assigned class

Scenario: Class has learners missing a deadline
  Given an instructor is logged in and authorized to view class "Java Basics"
  And the class has learners who have not finished an overdue lesson
  When the instructor opens the class overdue-learners list
  Then the system displays the matching learners and overdue lessons for that class
  And each row includes the minimum details needed to reach out

Scenario: No overdue learners
  Given the instructor is authorized to view class "Java Basics"
  And no learners are overdue in the class
  When the instructor opens the overdue-learners list
  Then the system displays an empty state indicating no overdue learners

Scenario: Instructor lacks permission for class
  Given the instructor is not authorized to view class "Class B"
  When the instructor requests the overdue-learners list for "Class B"
  Then the system denies access per policy
  And discloses no data from that class
~~~

**V1 tasks:** overdue-data query, authenticated/authorized API, list UI, tests covering populated/empty states and unauthorized access. Together these serve **one outcome: "view accurate list for my class"**; splitting them into separate stories lets tickets turn Done before instructors can use anything.

**Measurement:** time for an instructor to identify someone needing help, or share of instructors taking support action after viewing the list, paired with team **cycle time** and **WIP**. Monitor data accuracy and reports of wrong flags.

## 14. Quick Self-Check

**Q1.** Is "Create progress table in database" a vertical slice because it is small and estimable?

**A:** Usually no. It is a technical task supporting a behavior. A vertical slice should yield an end-to-end result usable or verifiable for a user or consuming system.

**Q2.** Must every vertical slice modify UI, API, and database?

**A:** No. Which layers change depends on current design. A vertical slice is defined by **a complete behavior and meaningful outcome**, not by touching every tech layer.

**Q3.** Can slice one support just one discount type and add others later?

**A:** Yes, if that first discount type carries real value, applicability rules are clear, and pricing is accurate within allowed scope. Never drop mandatory constraints on real transactions.

**Q4.** Users clicked through a screen backed by mock data. Can that count as a Done product slice?

**A:** If the goal was testing interaction, that may be a successful research prototype; it does not prove a real-data product slice is integrated and meets DoD.

**Q5.** Why doesn't a 100% test pass rate prove a slice is valuable?

**A:** Tests verify implementation matches specifications. Value requires observing real user needs and actual outcomes, which can differ from initial assumptions.

**Q6.** Is a story small enough for one person to finish in one day guaranteed to be good?

**A:** No. If each story is merely a button or a code layer delivering zero standalone value, that is task fragmentation, not useful vertical slicing.

**Q7.** After V1, users say they do not want V2 and instead want better performance. Should the team stick to V2 because it is already estimated?

**A:** Not by default. Evaluate value, risk, and feedback impact; the Product Owner can reorder the backlog. Essential quality and performance needs can take priority.

**Q8.** Why do WIP limits support vertical slicing?

**A:** They help the team focus on finishing, integrating, and verifying active slices before starting new work, reducing bottlenecks and wait times for feedback.

## 15. Key Takeaways

- **Vertical slicing splits by end-to-end behavioral outcome**, not merely by UI, backend, database, or hours of effort.
- **A good slice can be demoed, tested, and learned from.** It is small enough to finish yet meaningful to a user or consuming system.
- **User stories state beneficiary and goal; acceptance criteria describe behavior; DoD ensures completion quality.** Each plays a distinct, complementary role.
- **Choose simple flows and fewer variants first** while keeping proper authorization, required error handling, data integrity, and operational constraints in scope.
- **Technical tasks belong inside a vertical story.** Finishing individual tasks does not mean delivering a user outcome.
- **Vertical slices differ from prototypes, MVPs, and Increments:** prototypes explore ideas, MVPs test value hypotheses, and Scrum Increments must meet DoD; vertical slicing is a way to scope functionality that supports creating Increments and MVPs.
- **Scrum, Kanban, and XP** clarify value, curb WIP, integrate often, and keep software easy to change.
- **Measure workflow, quality, and product outcomes together.** Closing more tickets does not automatically mean users get value sooner.
- **After each slice, learn from feedback and revisit the backlog.** Never feel obligated to build every planned slice once goals or evidence shift.

When a team masters vertical slicing, a big requirement stops being a monolith that must be built completely before learning whether it works. It becomes a series of **small steps that can be used, verified, and adapted**, embodying Agile: incremental delivery, early feedback, and continuous improvement.
