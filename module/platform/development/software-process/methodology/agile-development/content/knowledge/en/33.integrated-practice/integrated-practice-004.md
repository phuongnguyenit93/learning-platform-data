# Writing, Discussing, and Slicing User Stories with Acceptance Criteria

A team building a Java learning platform receives a request from an instructor: **"We need a resume-learning feature so learners don't have to hunt for the lesson they were watching."** The Product Owner adds "Build full Progress module" to the backlog, marks it high priority, and hands it to Developers. The backend developer understands it as an API saving video timestamps; the UI developer assumes a full-course dashboard is needed; QA expects to verify a progress bar; and the instructor wants learners to reopen the exact video segment after logging in from another device.

Two weeks later, the team has plenty of source code yet no usable end-to-end capability. Everyone implemented part of a **different assumption**.

Practicing Agile is not about writing lots of "As a..., I want..., so that..." sentences and moving them across a board. The core skill is **turning a need into a decision-ready conversation, slicing it into small enough valuable increments, and defining how to verify outcomes**.

The lesson **"Writing, Discussing, and Slicing User Stories with Acceptance Criteria"** belongs to the **Integrated Practice** chapter of the **AGILE_DEVELOPMENT** module. The module focuses on Agile values and principles—early feedback, incremental delivery, and continuous improvement—alongside user stories, backlogs, Scrum, Kanban, XP, and workflow metrics. Here, those pieces connect into a **complete practical workflow**, rather than presenting user stories as standalone templates.

**Running scenario:** a Java learning platform needs to help learners return to the exact spot where they paused. We will simulate conversations among learners, the Product Owner, Developers, QA, and instructors; then build a story map, prioritized slices, acceptance criteria, Gherkin scenarios, verification plans, feedback, and backlog adaptation decisions.

## Learning Outcomes and Practice Deliverables

After completing this lesson, you can:

1. Distinguish **user stories, epics, technical tasks, acceptance criteria, Definition of Done, Product Goal, and Sprint Goal**.
2. Write user stories describing **the beneficiary, required capability, and value/outcome**, rather than just the technology to build.
3. Apply **3C: Card – Conversation – Confirmation**, without turning the story card into a full contract.
4. Ask discovery questions, observe current workflows, and separate **facts, assumptions, open questions, and decisions**.
5. Use **INVEST** to assess sliceability without applying every letter mechanically.
6. Build a **story map** from a user journey and identify a minimal valuable path.
7. Split a large requirement by **behavioral variants, rules, data, roles, edge cases, and automation levels**, while keeping slices **end-to-end**.
8. Write **clear, verifiable acceptance criteria** covering success, error, boundary, and security cases appropriately, distinct from implementation details.
9. Use **Given–When–Then** and example mapping to create shared understanding supporting testing and TDD/BDD where suitable.
10. Link stories to **Definition of Done, integration testing, authorization, Sprint Goal, Product Backlog, and releases**.
11. Conduct refinement, estimation/forecasting, and risk/value prioritization without treating story points as a goal.
12. Use user feedback and flow metrics to evaluate whether a delivered slice was truly helpful.
13. Facilitate a workshop, complete templates and exercises, and self-assess story quality.

**Minimum workshop deliverables:** a contextual Product Goal; an initial oversized story card; a log of questions/assumptions/decisions; a story map; at least three ordered vertical slices; one refined story with testable acceptance criteria; and a post-delivery feedback plan.

## 1. From Feature Requests to User Outcomes

The request "build the Progress module" describes **a solution**, not clearly what will improve for learners.

Examine these different statements:

| Statement | Information Type | Helps Prioritize and Verify? |
| --- | --- | --- |
| "Create a PROGRESS table and REST API." | Technical task/proposal. | Unclear who benefits and what end behavior emerges. |
| "Build a complete learning-tracking dashboard." | Large feature request, vague scope. | Hard to know what minimum value looks like. |
| "Learners often have to search for their lesson after leaving the browser." | Problem observation. | Useful for discovering real needs. |
| "Learners return to the exact lesson and position where they stopped without manual searching." | Desired outcome. | Can be broken into behaviors and verified. |
| "80% of trial learners finish reopening their lesson at the right spot." | Example experience metric; needs sample & method definitions. | Useful for trials; not automatically an acceptance criterion for every PBI. |

Each statement has a place in development. Trouble begins when **technical tasks are reported as user value** or **hypothetical targets are treated as verified mandates**.

### 1.1. Starting Question

> "Who is struggling with what, in which situation, and how will we know the software helped them?"

This question should guide user story writing. You do not need perfect answers before starting; uncertainties should be recorded as **assumptions or open questions to verify**.

### 1.2. An Illustrative Product Goal

> **Product Goal:** Help active Java learners return easily to unfinished learning activities, with accurate progress data visible only to authorized people.

This Product Goal does not demand dashboards, badges, AI recommendations, and offline sync in the very first slice. It provides **direction** so the team can select the next valuable increment together.

### 1.3. Value Metrics Must Be Verified Separately

In a usability trial, you can measure whether learners reopen their lesson under defined conditions, task completion time, manual searches needed, and perceived clarity. These help the PO evaluate **outcomes**; do not confuse them with testing whether an API returns HTTP 200.

## 2. Concepts Commonly Confused

| Concept | Primary Purpose | "Resume Learning" Example |
| --- | --- | --- |
| **Product Goal** | Long-term objective for the product. | Help learners resume learning smoothly and reliably. |
| **Epic / Story Group** | Groups large scope needing splitting; not a mandatory Scrum Guide element. | Entire "Resume Learning" experience across content types. |
| **User story** | Bite-sized need catalyzing conversation and value delivery. | Learner reopens a video from the saved position. |
| **Acceptance criteria (AC)** | Conditions checking a story's specific behavior. | Video opens at saved spot; handles missing data; denies unauthorized access. |
| **Task** | Activity executing a solution. | Add migration, endpoint, UI component, unit tests. |
| **Definition of Done (DoD)** | Shared quality standard for an Increment to count as complete. | Applicable integration, testing, permissions, regression, quality gates. |
| **Increment** | Usable step forward of the product meeting DoD in Scrum. | A working "Resume Learning" flow for scoped content. |
| **Sprint Goal** | Shared purpose for the Sprint in Scrum. | Logged-in learners can return to a video at its saved position. |
| **Release** | Exposes capability to a specific user group when conditions pass. | Open to an authorized trial learner cohort. |

**Stories do not equal tasks**, and **acceptance criteria do not replace DoD**. One story may involve multiple technical tasks, yet its value must appear in integrated user behavior.

### Distinguishing Examples

- "Add an index to the progress table" is a technical task.
- "As a learner, I want to resume a video from my saved spot so I don't waste time searching" is a candidate user story.
- "When another learner tries to read this progress, the system denies access" is a related acceptance criterion or test scenario.
- "Feature passes product permission, integration, and regression standards" belongs to the shared DoD where applicable.

Do not force every infrastructure item into "As a user..." phrasing. Security work, migrations, operations, and tech-debt reduction can live clearly in the Product Backlog explaining the **value/risk** they address.

## 3. 3C: Card – Conversation – Confirmation

3C is a very useful way to understand user stories:

1. **Card:** brief note of the need or capability, serving as a reminder to talk.
2. **Conversation:** dialogue between business-savvy people and builders/testers clarifying rules, examples, limits, risks, and choices.
3. **Confirmation:** confirming examples and conditions to verify whether the story meets the need within agreed scope.

~~~mermaid
flowchart LR
    A["Card: who, what, why"] --> B["Conversation: examples, rules, questions, risks"]
    B --> C["Confirmation: acceptance criteria + verification"]
    C --> D["Increment meets DoD"]
    D --> E["User and product feedback"]
    E --> A
~~~

**3C is not three sequential sign-off documents.** Teams can revisit Conversation after writing criteria and uncovering new edge cases. Value lies in **shared understanding and verifiability**, not filled-out forms.

### 3.1. An Overly Long Card Can Hide the Need for Dialogue

A card packed with 40 lines of rules, 12 screenshots, and 25 required fields is rarely clearer than a concise card paired with good examples. Especially for unagreed rules, lengthy specs often just freeze one assumption.

### 3.2. An Overly Short Card Is Also Insufficient

"Build Resume Learning" works as an epic/idea title, yet gives Developers too little to pick completion criteria independently. State **who, behavior, and value**, linking clarified decisions/acceptance examples.

## 4. Before Writing: Understand User Roles and Journeys

A user story makes sense when rooted in real users or beneficiaries. Multiple roles may exist:

| Role | Potentially Distinct Needs |
| --- | --- |
| **Learner** | Refind unfinished lessons, never lose progress, know when saved. |
| **Instructor** | Know learner progress to support appropriately within permissions. |
| **Learner Support** | Diagnose why a learner cannot resume. |
| **Authorized Admin** | Manage permissions or content settings per authority. |
| **Operations Team** | Detect progress-write errors, recover safely. |

Avoid lumping everyone into one generic "user" role when groups hold **conflicting permissions and goals**. Learners can view their own progress, which does not automatically authorize instructors to view all private data.

### 4.1. Illustrative Current Journey

1. Learner opens a Java course.
2. Selects a lesson and watches a video.
3. Pauses mid-way or loses connectivity.
4. Logs back in the next day.
5. Hunts for course, chapter, lesson.
6. Scrubs the video near where they watched.
7. Resumes studying.

The main friction sits at **steps 4–6**. Understand which cases are most common and costly before concluding a complex dashboard is needed.

### 4.2. Gather Evidence, Not Just Guessed Personas

Observe trial tasks, talk to learners and support staff, inspect relevant complaints or authorized telemetry. Distinguish:

- **Fact:** "In three observation sessions, two people spent time hunting for the video."
- **Assumption:** "Most learners need second-accurate restoration."
- **Open question:** "If a video was edited, how should old positions be handled?"
- **Decision:** "First slice supports unedited video versions only; edited content needs a separate policy to clarify."

A sample of three people **does not represent all users**. It surfaces issues to explore, without proving population-wide rates.

## 5. Writing the Story Card: Who – What – Why

Common structure:

> **As [role], I want [capability/behavior], so that [value/outcome].**

Example:

> **As a Java learner, I want to reopen a video from my saved position so that I can resume studying without manual scrubbing.**

This template helps teams think about **value**, yet is not a mandatory technical rule. A short natural sentence works fine if it expresses a clear need and sparks Conversation.

### 5.1. From Weak Cards to Better Cards

| Weak Card | Problem | Improvement |
| --- | --- | --- |
| "Build progress table." | Technical solution only. | Learner reopens unfinished video within permissions. |
| "As a user, I want a fast app." | Role, behavior, and purpose too vague. | Learner returns to studied lesson without multi-step searching. |
| "As the API, I want to save timestamps." | Fake user attached to implementation. | Keep technical tasks under a learner-facing behavior story. |
| "As a learner, I want AI, dashboard, history, badges, and offline." | Multiple outcomes/risks crammed into one card. | Split by behavior and learning priority. |
| "As a learner, I want saved progress so the system is modern." | Benefit unrelated to real need. | Cite time saved and study continuity. |
| "As a learner, I want to view classmates' progress." | Potential permission violation. | Clarify authorized roles, purpose, and policy first. |

### 5.2. What Should a Story Card Contain?

At minimum, a card holds a **clear title, role/capability/value, goal link, status, and points of contact**. When preparing to build, add **acceptance criteria, open questions, dependencies, assumptions, and evidence** as appropriate.

No need to stuff full database schemas into cards if linked technical decisions exist. Never turn form-filling into an independent goal.

## 6. Writing a Story Does Not Mean Understanding It

A card can have all three clauses and still be read differently:

> "As a learner, I want to save learning progress so that resuming is easy."

Person A imagines saving only on button click, B imagines autosaving every second, C imagines cross-device sync, and D includes videos, readings, and quizzes. That is why Conversation matters.

### 6.1. Axes to Question

- **Who:** logged-in learners or guests? instructor access?
- **When:** on Pause, leaving page, every few seconds, video end?
- **Where:** one device, multiple devices, offline/online?
- **What data:** current lesson, video timestamp, completed status?
- **Success:** return to exact lesson or exact second?
- **Failures:** dropped network, API timeout, repeat saves, expired session?
- **Boundaries:** never studied, deleted video, saved spot past duration?
- **Scope limits:** which content types in first slice? which users permitted?
- **Decision rights:** who holds authority over business rules vs. implementation?
- **Feedback:** what behavior proves learners were helped?

### 6.2. Do Not Unilaterally Pick Answers to Every Question

For instance, "must Pause save immediately?" is a product/business choice requiring PO alignment with stakeholders; Developers supply options, latency, and technical risks. **Never silently turn an assumption into a locked acceptance criterion.**

## 7. Simulating a Purposeful Conversation

A refinement conversation may include the Product Owner, one or more Developers, QA, and instructors/learners when needed. Not everyone needs to attend full-time; bring the right people to resolve key questions.

### 7.1. Sample Dialogue

**PO:** "Learners shouldn't have to hunt for their video when returning to study."

**Developer:** "Is the top value returning to the right lesson or the exact stopped second?"

**PO:** "Right lesson and roughly right spot for now; I need to confirm precision expectations with learners."

**QA:** "What if there's no saved spot yet? What if the saved spot exceeds duration because the video was edited?"

**PO:** "No saved spot starts from the beginning. Edited videos need their own rule; don't guess."

**Developer:** "Must we support guests and multiple devices in the first slice?"

**PO:** "First slice is logged-in learners, videos in an authorized course. Multi-device is a high-priority candidate, yet needs demand and cost checks."

**QA:** "If saving fails and UI still says 'Saved,' that's wrong. We must define error states."

**PO:** "Agreed—never falsely report save success. Let's clarify short copy with UX."

**Developer:** "Access boundaries? Can anyone fetch progress with an arbitrary learnerId?"

**PO:** "No. Each person only reads and edits their own permitted progress; instructor access is separate."

### 7.2. Outputs of the Conversation

| Category | Content |
| --- | --- |
| **Clarified rule** | No progress yet: start video from 00:00. |
| **Clarified rule** | Never show "Saved" without confirmed write success. |
| **First-slice scope** | Logged-in learners; authorized video; not all content types yet. |
| **Guardrail** | Never read/modify another learner's progress without permission. |
| **Open questions** | How precise must saved spot be? How to handle edited videos? |
| **Assumptions to test** | Position restoration outweighs a full dashboard in priority. |
| **Work decision** | Slice first increment, prepare verification examples, resolve DoD-impacting questions before selecting PBI. |

A good conversation **cuts uncertainty, names decision owners, and exposes unknowns**, rather than forcing everything "clear" just to pass a refinement gate.

## 8. Example Mapping: Rule, Example, Question

**Example mapping** places concrete examples beside rules and questions to surface divergent interpretations.

For the "Resume Learning" story:

| Rule | Behavioral Confirmation Example | Question or Decision Needed |
| --- | --- | --- |
| Authorized user restores saved position. | Saved at 05:20; reopening resumes near that spot. | What tolerance offset is acceptable? |
| Missing progress starts from beginning. | New unsaved video → 00:00. | Should a "no saved progress" message appear? |
| Never report false success on write error. | API timeout → UI does not display "Saved" as if succeeded. | Show "Saving," "Retry," or another message? |
| Never leak others' data. | Account A requests B's progress → denied. | How are instructor/guardian permissions governed? |
| Position cannot exceed video duration. | 12-min video has saved data at 20 min. | Reset to 00:00 or clamp to end? |
| First slice lacks offline support. | Network down: do not claim synced to server. | Cache locally for later sync or defer? |

### 8.1. Rules Need Consistency; Examples Should Distinguish Behaviors

No need for 20 examples all testing the happy path. Pick **distinct behavioral partitions**: first visit, return visit, expired permission, network error, boundary data, consecutive writes.

### 8.2. A Key Open Question Can Block "Ready"

If handling edited videos is unresolved yet the first slice **excludes edited videos explicitly**, the team can slice cleanly and proceed. Conversely, if progress-read permissions are unresolved, do not pull it into a Sprint hoping to figure it out at release.

### 8.3. Answers Need a Recorded Home

Once decided, update **acceptance criteria, rule sources, and related tests**. Never leave decisions buried in chats invisible to absent members.

## 9. INVEST: A Question Set to Evaluate Stories

INVEST is commonly understood as:

| Letter | Principle | Question When Reviewing a Story |
| --- | --- | --- |
| **I — Independent** | Relatively independent. | Can this slice finish without waiting on the entire epic? |
| **N — Negotiable** | Solution and scope open to discussion. | Does the card state a need or lock one technical design? |
| **V — Valuable** | Valuable to users/beneficiaries. | Who gains behavior or what risk drops? |
| **E — Estimable** | Understood enough to estimate/forecast when needed. | Are major unresolved questions blocking understanding? |
| **S — Small** | Small enough to finish and get early feedback. | Are multiple variants or dependencies needing a split? |
| **T — Testable** | Verifiable. | Are there clear success/error examples and criteria? |

### 9.1. INVEST Is Guidance, Not Rigid Law

**Independent** does not mean zero dependencies; software shares architecture and data. Make **dependencies explicit and cut wait risks**, rather than faking independence.

**Estimable** does not force story points on every story. A Kanban team may forecast via throughput/cycle time. What matters is understanding enough to **decide whether to build or keep slicing**.

**Negotiable** never means security obligations are negotiable away. You can negotiate **implementation or narrower scope**, never dropping mandatory safety checks.

### 9.2. Assessing the Initial Oversized Card

"As a learner, I want all progress synced across all devices, all content types, offline mode, and a dashboard to study better" may hold Value yet is usually **not Small, Estimable, or Testable**. Use story mapping and examples to slice first.

## 10. User Story Mapping: Seeing the Journey Instead of Disconnected Tickets

**Story mapping** arranges user activities and steps across a journey, placing variants/work slices beneath so teams see the end-to-end experience.

Example journey:

1. **Enter course.**
2. **Select lesson.**
3. **Watch content.**
4. **Pause or leave.**
5. **Return.**
6. **Resume.**

Each activity can have variants:

| Activity | Basic Behavior | Later Variants / Ideas |
| --- | --- | --- |
| Enter course | Log in, authorized to open course. | Cohort invites, multi-org roles. |
| Select lesson | Pick lesson from course list. | Platform-wide search. |
| Watch video | Play video in a course. | Adaptive bitrate, multi-language captions. |
| Pause | Save a valid position. | Smart autosave, offline local cache. |
| Return | Reopen from studied course/lesson. | Cross-device conflict resolution. |
| Resume | Start from saved position. | Next-content recommendations. |

### 10.1. Simplified Story Map by Release Slices

~~~text
JOURNEY: Enter course → Pick lesson → Watch → Pause → Return → Resume

SLICE 1: Authorized → 1 video → play → save stop point → reopen lesson → resume
         ----- a usable end-to-end path -----

SLICE 2: Authorized → multiple videos → watch → autosave → lesson list → resume
         ----- less manual effort, wider variants -----

SLICE 3: Authorized → multiple devices → watch → sync → conflict handling
         ----- heavier integration and data complexity -----

LATER IDEAS:
         Offline, readings, quizzes, progress dashboard, study tips.
~~~

A story map is not an immutable plan. It reveals **completable paths** and creates room for feedback to alter ordering.

### 10.2. Minimal Path Does Not Mean "Unsafe Path"

A slice supporting **only one video type** can be sensible scope; **skipping permission checks** or writing corrupt data is never a valid shortcut. Trim feature scope, never correctness of delivered behavior.

## 11. Vertical Slicing vs. Horizontal Slicing: Judged by End Result

A common mistake splits an epic like this:

- Story 1: design database.
- Story 2: write backend.
- Story 3: build frontend.
- Story 4: test.
- Story 5: integrate.

Each story may "finish" per department while **no learner can complete the behavior**. Integration risk and feedback pile up at the end.

A **vertical slice** is a small piece of **valuable behavior running through all needed layers**, verifiable and meeting DoD.

~~~mermaid
flowchart LR
    subgraph H["Horizontal split: integration at the end"]
      A["Entire DB"] --> B["Entire API"]
      B --> C["Entire UI"]
      C --> D["Testing later"]
    end
    subgraph V["Vertical split: feedback per slice"]
      E["Slice 1: resume one authorized video"] --> F["Slice 2: surface unfinished lesson in course"]
      F --> G["Slice 3: multi-device sync"]
    end
~~~

### 11.1. Technical Tasks Remain Necessary

Vertical slicing **does not eliminate** migrations, APIs, UI, tests, or telemetry. Those become **tasks beneath a story** or transparent technical work items. Avoid calling individual tasks "user value delivered" before behavior works.

### 11.2. A Vertical Story May Depend on Shared Foundation

Sometimes foundational work comes first. Ask whether you can build a **small end-to-end slice with real integration risk** instead of building the whole platform upfront. If truly independent foundation work exists, state its risk-reduction goal and Done criteria—don't disguise it as a learner user story.

## 12. Choosing How to Slice: Pragmatic Patterns

| Slicing Pattern | Large Story | Candidate Small Slice | Watch Out For |
| --- | --- | --- | --- |
| **By content type** | Support every lesson format. | Video first; readings/quizzes later. | Each type needs valid permissions and data. |
| **By primary/secondary flow** | Save, resume, dashboard, reminders. | Resume one video first; dashboard later. | First slice must complete a valuable path. |
| **By business rule** | Automate all progress policies. | Save on Pause first; autosave later. | Disclose limits clearly to prevent confusion. |
| **By workflow** | Study, pause, resume, view reports. | Minimal study–pause–resume loop. | Don't split so thin the end behavior disappears. |
| **By input data** | Every data format. | One clearly supported format. | Error/boundary handling applies immediately; never defer security. |
| **By authorized role** | Learners, instructors, admins. | Learners view own; instructors later. | Never use role slicing to bypass permissions. |
| **By automation level** | Automate all states. | Minimal confirmed action; advanced automation later. | Avoid unsafe or unworkable manual workarounds. |
| **By integration** | Connect multiple services. | Integrate one real source with clear contract. | Mocks never replace real integration evidence. |
| **By connectivity/feedback** | All devices and conditions. | Online slice for logged-in learners; offline later. | Never claim synced when not saved. |
| **By rollout scale** | Open to all learners at once. | Open to authorized cohort post-DoD. | Release slicing differs from shipping incomplete features. |

### 12.1. Do Not Slice Happy Path Only and Push Errors to "Later Story"

A "resume video" slice never permits lying on save failures or letting strangers read positions. Basic safeguards **must live inside the same slice**. Slice out advanced product variants, **never minimum safety**.

### 12.2. The Smallest Slice Is Not Always the Best Slice

Slices too tiny to show observable behavior add overhead without yielding user evidence. Ideal size is **small enough to finish, whole enough to learn from, and safe enough to use**.

## 13. From the "Resume Learning" Epic to an Ordered Backlog of Vertical Slices

From the story map and Conversation, the team creates candidate stories. **The order below is illustrative**, not a fixed roadmap commitment; the Product Owner weighs value, risk, dependencies, and real evidence.

| ID | Candidate Story | Delivered Behavior When Done | Risk Learned |
| --- | --- | --- | --- |
| **CONT-01** | Learner resumes one video in an authorized course from saved position. | Can watch, save valid spot, return, and resume. | Save/read correctness, permissions, error states, resume demand. |
| **CONT-02** | Learner quickly finds their unfinished lesson in a course. | Clear entry point to unfinished lesson. | Discoverability, UI prominence, aggregate data. |
| **CONT-03** | Learner resumes lesson from another device after login. | Cross-session/device data follows clear rules. | Sync, latency, update conflicts. |
| **CONT-04** | Learner's progress saves automatically at sensible points. | Cuts manual Pause clicks without false saves. | Write load, unstable networks, experience. |
| **CONT-05** | Learner tracks progress across multiple content types. | Videos, readings, quizzes follow respective rules. | Domain differences; avoid forcing video model onto quizzes. |
| **CONT-06** | Learner uses partial capabilities offline. | Clear offline behavior and sync/conflict policy. | Local data, security, reconnect conflicts. |
| **CONT-07** | Authorized instructor views learner progress within assigned scope. | Views info per strict permissions and purpose. | Access policies, privacy, interpretability. |

### 13.1. Story CONT-01 Delivers Whole Behavior

**Card:**

> As a logged-in learner authorized to watch a Java video, I want to return to the video at my saved spot so that I can continue learning without scrubbing manually.

**Delivered:** learner pauses video, valid position saves, returning to supported video resumes there. Integration tests verify the path and DoD protects quality.

**Not yet delivered:** full-course dashboard, multiple content types, offline, instructor analytics. None of those are claimed as present.

### 13.2. What If CONT-01 Is Still Too Big?

Split further to **one video in one course** with a simple save/restore rule, staying end-to-end and safe. Never split into "can save now, read back next Sprint" if nobody can actually use the expected **resume learning** capability.

### 13.3. CONT-02 Can Carry Independent Value

Once CONT-01 is reliable, learners still have to locate the lesson inside a course. CONT-02 targets **finding the entry point to unfinished lessons**; usability tests might reveal this brings more value than complex sync.

### 13.4. CONT-03 Requires Clarifying Update Semantics

If device A saves 05:20 and device B later saves 03:10, should the server take latest timestamp, furthest progress, or ask the learner? No single answer fits every product. This is a **business/data decision** needing Conversation, tests, and safe handling—not a hidden backend task.

## 14. Picking the "First Slice" by Value, Learning, and Finishability

Splitting stories is not enough; **order one or a few slices sensibly**.

Slice-selection questions:

1. **Early value:** do concrete users benefit once this slice is Done?
2. **Big assumption:** which major unknown does this slice test?
3. **Technical risk:** can we integrate early to verify contracts and data?
4. **Quality conditions:** can DoD, permissions, and error states hold inside scope?
5. **Dependencies:** who is needed, and can scope shrink without misleading users?
6. **Size:** can it finish within the team's cadence without pushing testing out?
7. **Feedback:** once Done/released, how will value be verified?
8. **Trade-offs:** what stays out of current scope without breaking what ships?

### 14.1. Illustrative Priority Matrix

| Slice | Early Value | Uncertainty to Learn | Complexity / Risk | Illustrative Decision |
| --- | --- | --- | --- | --- |
| CONT-01 | High | High | Manageable if scoped to one video type. | Trial first with full DoD. |
| CONT-02 | High | Medium | UI and aggregate data. | Next slice if finding lessons stays awkward. |
| CONT-03 | Potentially high | High | Sync/conflicts harder. | Clarify policy; maybe small spike first. |
| CONT-05 | Unclear | High | Many domain rules. | Research need before expanding. |
| CONT-06 | Potentially high for low-net users | High | Data and security complex. | Explore separately; don't smuggle into CONT-01. |

"High/medium" labels aid discussion, **not real research metrics**. Final ordering depends on the Product Goal and information held by the PO.

### 14.2. When a Spike Makes Sense

If it is unclear whether the player supports position saving or contract integration, run a **timeboxed spike** to test feasibility. A spike needs a clear question and output (test findings, decision, risks), yet **never automatically becomes a usable Increment**. Afterward, the team still builds the story to DoD to deliver value.

## 15. Writing Acceptance Criteria: Conditions Confirming Behavior

**Acceptance criteria** are **concrete, testable conditions** verifying that a story provides desired behavior within agreed scope. They complement Conversation and often seed acceptance tests.

Useful criteria:

- State **meaningful inputs/context**.
- State the **action or event**.
- State the **observable outcome**.
- Bound scope and applicability.
- Avoid locking implementation details unnecessarily.
- Can be verified by Developers, QA, and PO with shared understanding.
- Guard errors, permissions, and boundaries proportional to risk.
- Never contradict Product Goal, authoritative rules, or DoD.

### 15.1. Vague Criteria vs. Verifiable Criteria

| Vague Criterion | Why Hard to Verify | Improved Example |
| --- | --- | --- |
| "Video must open fast." | Lacks metric point, conditions, threshold. | "Under defined test conditions, restore request returns within the team-agreed latency limit." |
| "Progress must be accurate." | Unclear what counts as right. | "Saved 05:20 on a supported video; reopening restores within allowed tolerance rules." |
| "Must be user-friendly." | Purely subjective, lacks task. | "In scripted trials, learners locate and resume unfinished lessons without instructions." |
| "All errors must be handled." | Impossible unbounded scope. | "If saving position fails, UI does not show save success." |
| "100% secure." | Cannot be proven absolutely by one test. | "Accounts unauthorized to read/edit another's progress are denied and receive no private data." |
| "App uses MongoDB." | Implementation choice, not behavior. | Record as an authoritative architecture constraint if mandated; don't disguise as a value AC. |
| "100% code coverage." | Measures implementation, not need. | Place risk-based test policies in DoD; AC describes behavior. |

### 15.2. Not Every Criterion Needs Gherkin

An example table, data-backed business rules, or a crisp checklist can work well. **Given–When–Then** shines when branching behaviors need unified semantics. Use formats that aid clarity, not for ceremony.

### 15.3. Never Invent Fake Performance Thresholds

If no performance target is agreed, record a **question/risk and a decision activity** instead of quietly typing "100 ms" as fact. When choosing thresholds, state load conditions, percentiles, and measurement points.

## 16. Acceptance Criteria Set for CONT-01

**Story CONT-01:**

> As a logged-in learner authorized for a Java course video, I want to return to my saved spot so that I can resume studying without manual scrubbing.

**Hypothetical locked scope for example:** supported video in one course; logged-in learner; position saved after deliberate action; no offline or advanced multi-device conflict resolution yet. These assumptions must be verified by PO/team in real products.

| ID | First-Slice Acceptance Criterion | How to Verify |
| --- | --- | --- |
| **AC-01** | When an authorized learner saves a valid position successfully, next open resumes from the saved spot per rules. | Acceptance/integration tests and UI check. |
| **AC-02** | If the video has no saved position, it starts from the beginning without claiming restoration. | First-watch test. |
| **AC-03** | When position write fails or lacks confirmation, UI never shows "Saved" as if succeeded. | Timeout/API error tests. |
| **AC-04** | Accounts lacking permission to read or edit another's progress are denied without receiving private data. | Negative authorization tests. |
| **AC-05** | Invalid positions follow a clear policy without causing uncontrolled display errors. | Boundary examples once rule agreed. |
| **AC-06** | Learners unauthorized to watch the video cannot create/edit progress for it. | Negative role/content-rights tests. |
| **AC-07** | Users can distinguish saving, saved, and unable-to-save states within supported scope. | UI behavioral/accessibility checks per design. |
| **AC-08** | Replaying an already-processed write request does not corrupt data or trigger invalid side effects. | Integration tests matching request identity. |

**Important note:** AC-05 is incomplete until the team decides how out-of-duration positions behave. In this lesson, that is an **open question**. Do not mark a PBI ready if an unresolved rule impacts implementation and DoD of the chosen slice.

### 16.1. An Illustrative Decision for AC-05

After Conversation, the team might choose:

> "For unedited videos, negative or over-duration positions are rejected; when legacy invalid data is read, apply the fallback confirmed by Product Owner and Developers without claiming restoration from corrupt data."

This is just **one testable rule option**, not a universal standard. Edited-video cases, permissions, and data recovery still need alignment.

### 16.2. Do Not Cram All Future Risks into Slice One

AC-01 does not need to solve three-device sync, offline queues, AI recommendations, and instructor analytics. Those belong in **separate stories or spikes** if Product Goal/priority warrants.

## 17. Given–When–Then: Turning Criteria into Executable Examples

Gherkin typically uses steps:

- **Given:** initial context/preconditions.
- **When:** action/event.
- **Then:** expected observable outcome.
- **And/But:** extra conditions or outcomes.

Gherkin **can** be automated via suitable BDD tools, yet plain Given–When–Then text **is not an executable test** until wired to code, fixtures, and environments.

### 17.1. Success Scenarios

~~~gherkin
Feature: Learner resumes video from saved position

Scenario: Reopening a video with a saved position
  Given learner "An" is logged in and authorized to watch "Java Video 01"
  And the video duration is 12 minutes
  And An's position 05:20 was saved successfully for that video
  When An reopens "Java Video 01"
  Then the video is ready to resume from the saved position per product rules
  And other learners' progress data is not disclosed

Scenario: Watching a video for the first time
  Given learner "An" is authorized to watch "Java Video 02"
  And no saved position exists for An on that video
  When An opens "Java Video 02"
  Then the video starts from the beginning
  And the application does not report restored progress
~~~

### 17.2. Network Error and Honest State Scenario

~~~gherkin
Feature: Transparent progress-saving feedback

Scenario: Progress write service cannot confirm completion
  Given learner "An" is logged in and authorized to watch the video
  And the position write service cannot confirm the operation
  When An requests to save a valid position
  Then the UI does not state the position was saved successfully
  And the UI provides appropriate status and recovery guidance
  And previously valid saved data is not lost outside confirmed rules
~~~

**Clarify timeout semantics**: the server may have saved while the response dropped. UI must not claim success unconfirmed, while retry logic must avoid corrupting data. This shows why AC and technical design must be discussed together.

### 17.3. Access Control Scenarios

~~~gherkin
Feature: Learning progress is accessible only per permissions

Scenario: Denying reading another person's progress
  Given learner "An" is not authorized to read "Binh"'s progress
  When An requests Binh's progress using an arbitrary ID
  Then the system denies the request per policy
  And returns neither viewing position nor Binh's private data

Scenario: Denying writing progress to unauthorized content
  Given learner "An" is not authorized to watch "Java Video 99"
  When An requests to save a position for "Java Video 99"
  Then the system denies the request per policy
  And neither creates nor modifies An's progress record for that video
~~~

### 17.4. Boundary Data Scenarios

~~~gherkin
Feature: Valid video position values

Scenario: Negative position is rejected
  Given an authorized learner and a 12-minute video
  When the learner requests saving position minus 10 seconds
  Then the system rejects the invalid value per agreed contract
  And does not overwrite a previously valid saved position

Scenario: Over-duration position is rejected
  Given an authorized learner and a 12-minute video
  When the learner requests saving position 20 minutes
  Then the system rejects the out-of-range value per agreed contract
  And does not persist the invalid position
~~~

Boundary scenarios illustrate **one chosen rule**; if the PO picks differently, update acceptance examples and tests. Never treat sample examples as unquestionable law.

## 18. Using Decision Tables for Complex Condition Combinations

When many states interact, a decision table is often easier to review than 30 repetitive scenarios.

Example for permissions and positions:

| Logged In? | Authorized to Watch? | Valid Saved Spot? | Expected Outcome |
| --- | --- | --- | --- |
| No | Unknown | Any | Deny per applicable authn/authz policy; disclose no private progress. |
| Yes | No | Any | Deny unauthorized read/write of progress data. |
| Yes | Yes | None yet | Start video from beginning. |
| Yes | Yes | Yes | Restore from saved position. |
| Yes | Yes | Invalid | Handle per agreed error rule; preserve valid state. |

### 18.1. Tables Need Clear Boundaries

If "logged in" mixes expired sessions with never-logged-in guests, split permissions further. Tables work well when **input partitions are exhaustive and non-contradictory**, yet never force every state into one PBI.

### 18.2. Examples Are Not Infallible Oracles

A table agreed upon internally can still fail real users. Confirmation locks **current shared understanding**; post-delivery feedback still tests value and quality.

## 19. How Acceptance Criteria and Definition of Done Complement Each Other

A story can have crystal-clear acceptance criteria and still **not be Done** if code is unintegrated or breaches shared quality standards.

| Scope | Acceptance Criteria of CONT-01 | Product Definition of Done |
| --- | --- | --- |
| **Specific behavior** | Saved 05:20 → can resume from saved position. | New code and data integrate with current product. |
| **First-time case** | Unsaved → video starts from 00:00. | Appropriate and regression tests pass. |
| **Network error** | No false success message. | Error observability and support capability exist. |
| **Permissions** | Never read/edit others' progress. | Shared Increment permission/security standards pass. |
| **Boundaries** | Negative/over-duration handled per rule. | Does not break prior Increments; schema/contract compatible. |
| **Experience** | Save/restore status makes sense to users. | Docs, accessibility, and org policies satisfied. |

In the Scrum Guide, **Definition of Done is the commitment of the Increment**. An Increment must be usable and compatible with prior Increments; a PBI short of DoD **is not part of the Increment**.

### 19.1. Do Not Turn AC into Detailed Code Checklists

"ProgressService must expose 3 interfaces using library X" is usually a design choice or architecture constraint, not behavioral acceptance criteria. Record **technical decisions/standards** appropriately and link them.

### 19.2. Do Not Use AC to Lower DoD

If a story omits mentioning permission tests while organizational DoD mandates data protection, the team must still comply. **Unlisted on the card** never means **mandatory controls waived**.

## 20. Making Acceptance Criteria Verifiable at the Right Layer

Not every AC should be tested solely via UI end-to-end tests. Pick layers by risk:

| Behavior | Appropriate Verification Layer | Evidence |
| --- | --- | --- |
| Negative/over-duration rejected. | Unit/component + API contract/integration. | Value-rule tests and persistence effects. |
| Save/read progress across sessions. | Integration/end-to-end. | API–database–UI working together. |
| Missing data → starts at beginning. | Component/integration, optional UI acceptance. | First-visit test. |
| No reading others' progress. | Negative authorization integration/security tests. | Unauthorized account retrieves no data. |
| Network loss never reports saved. | UI behavior test and integration simulation. | Accurate UI status. |
| Learners actually find "Resume Learning." | Usability test, valid telemetry, interviews. | Observed task success, friction, feedback. |
| Does not break existing video player. | Regression tests and integration reviews. | Legacy flows still work. |
| Handles load within agreed limits. | Performance/resilience tests. | Results under defined environment, load, thresholds. |

### 20.1. Automated Test Suites Do Not Replace Business Understanding

You can write lots of tests for the wrong resume behavior. **PO and domain-savvy people confirm examples**, while Developers and QA supply feasibility and risk evidence. Everyone shares responsibility for understanding; never dump "write acceptance criteria" onto QA to guess.

### 20.2. When Does TDD Support the Story?

For the "valid video position bounds" rule, Developers can:

1. Write a test for a valid position.
2. Watch it fail because logic isn't implemented yet.
3. Write minimal code to pass.
4. Refactor without changing behavior.
5. Add tests for negative, over-duration, and null inputs.
6. Connect to full-flow integration/acceptance tests.

**TDD is an XP engineering practice** guiding design, not a substitute for picking the right Product Goal or business rules.

## 21. Example Testing a Rule with Simple Java Code

Suppose the team agreed **valid positions range from 0 to video duration, in seconds** for the first slice.

A pure Java class can verify the rule:

~~~java
public final class VideoPositionPolicy {
    public boolean isValid(
        long durationSeconds,
        long positionSeconds
    ) {
        return durationSeconds > 0
                && positionSeconds >= 0
                && positionSeconds <= durationSeconds;
    }
}
~~~

With JUnit 5, verification examples:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class VideoPositionPolicyTest {
    private final VideoPositionPolicy policy =
            new VideoPositionPolicy();

    @Test
    void allowsPositionWithinVideoDuration() {
        assertTrue(policy.isValid(720, 320));
    }

    @Test
    void allowsStartOfVideo() {
        assertTrue(policy.isValid(720, 0));
    }

    @Test
    void rejectsNegativePosition() {
        assertFalse(policy.isValid(720, -10));
    }

    @Test
    void rejectsPositionPastEnd() {
        assertFalse(policy.isValid(720, 1200));
    }

    @Test
    void rejectsInvalidDuration() {
        assertFalse(policy.isValid(0, 0));
    }
}
~~~

**Limitations:** these two classes check only one data rule. They **do not** verify permissions, prove database writes, check error rollbacks, handle edited video versions, or ensure user experience. Appropriate tests and DoD must accompany before calling CONT-01 Done.

### 21.1. Even Simple Rules Need Explicit Decisions

Some products treat position equal to duration as completion; others define "completed" via a separate event. This learning snippet **is not a universal business standard**. If rules change, update examples/acceptance criteria before changing code.

## 22. Acceptance Criteria Must Pair with Permissions and Data Safety

Security questions easily missed when focusing solely on the happy path:

- Who can save whose progress?
- Is a client-sent learner ID trusted directly?
- Which classes can an instructor view progress for?
- When a learner leaves a course, how do old access rights change?
- Is progress data dumped into logs/traces?
- Is unnecessary personal info sent in telemetry?
- Do retries create multiple records?
- When a position is invalid, does it wipe the prior valid spot?

### 22.1. There Is No "Small Cohort So No Security Needed"

Releasing to five trial learners never makes **unauthorized progress access** acceptable. Narrow scope speeds feedback while keeping **applicable guardrails** intact.

### 22.2. When a Rule Requires External Approval

Legal, privacy, security, or contractual terms may require separate authority. The Product Owner cannot waive such obligations unilaterally, nor should Developers guess. Record **decision authority, evidence, and status** instead of leaving the story ambiguous.

### 22.3. Small Slices Do Not Erase Data Risks

For instance, multi-device position updates can race on write. If CONT-01 does not support multi-device yet, document that boundary explicitly rather than claiming "full sync." Reaching CONT-03 demands Conversation on conflict resolution, concurrency tests, and data reconciliation.

## 23. Conversation Quality: Verify via Teach-Back and Clear Decisions

A practical way to confirm everyone understands alike is asking each role to **restate the expected outcome**:

**PO:** "What will learners be able to do at the end of the first slice?"

**Developer:** "An authorized learner can watch a video, save a position, and return to that spot; no full-course dashboard needed."

**QA:** "If unsaved, starts from 00:00; on write failure, never says saved; unauthorized access denied; invalid positions follow agreed rules."

**UX:** "Save statuses must be clear for keyboard and assistive-tech users within product design standards."

**PO:** "Right. Just remember the 'accurate spot' tolerance and error messages need concrete examples before pulling the PBI."

**Value of teach-back:** catches things that "sound alike" yet mean differently before coding starts.

### 23.1. Decision Record After Conversation

~~~text
STORY: CONT-01
DECISION: DEC-021
STATUS: ACCEPTED (illustrative)
CONTEXT:
  Learners lose time hunting for video positions.

SCOPE:
  Logged-in learner, authorized video,
  one video content type, and agreed save rules.

RULES:
  - No progress yet: start from beginning.
  - Never report success when write is unconfirmed.
  - Never read/edit data without permission.
  - Valid positions follow duration policy.

NOT INCLUDED:
  Full-course dashboard, offline, multi-device conflicts.

DECISION AUTHORITY:
  Defined per product/business and organizational scope.

EVIDENCE:
  Links to example map, PBI, acceptance scenarios, tests.

REVISIT WHEN:
  Learner feedback arrives or video-content policy changes.
~~~

No need for lengthy ADRs on every tiny story; this template clarifies **which answers are active** and who can change them, especially across teams or time zones.

## 24. From Exploratory Story to Build-Ready Story

A user story passes through levels of clarity:

- **Idea:** need noted; user/value still unclear.
- **Exploring:** card exists with open questions; researching.
- **Slice candidate:** variants spotted, scope still large.
- **Clear enough to consider building:** behavior, acceptance examples, key risks/dependencies, fitting scope.
- **In progress:** Developers building an Increment per plan.
- **Done:** delivered work meets Definition of Done.
- **Released / feedback observed:** distinct milestones beyond Done, per product flow.

State names vary by team. This is an **illustrative model**, not mandatory Scrum states.

### 24.1. Lean Pre-Pull Checklist

- [ ] Beneficiary and meaningful outcome described.
- [ ] Story links to Product Goal / flow objective.
- [ ] Slice scope creates end-to-end behavior.
- [ ] Necessary rules discussed with right people.
- [ ] Acceptance examples exist for main path and key risks.
- [ ] Open questions directly affecting solution/DoD have a resolution path.
- [ ] Major dependencies identified with clear responders.
- [ ] Security, quality, and data guardrails intact.
- [ ] Team understands enough to forecast or pull under their method.
- [ ] Post-delivery feedback path exists.

Use this as a **working agreement** or optional flow policy, not a rigid "mandatory Definition of Ready" gate replacing dialogue. The Scrum Guide does not mandate a formal Definition of Ready.

### 24.2. "Clear Enough" Does Not Mean Zero Uncertainty

A Product Backlog Item can always surface new questions. Distinguish:

- **Uncertainties resolvable during execution** without upending the goal/DoD.
- **Uncertainties blocking right behavior definition**, needing Conversation, examples, or spikes first.
- **Unclear safety constraints**, needing authority sign-off before release.

If a story requires "guessing missing access-control rules," it is not Ready.

## 25. Refinement: Ongoing Clarification Activity, Not a Sign-Off Ceremony

In Scrum, **Product Backlog refinement** is the ongoing activity of breaking down and clarifying Product Backlog Items—adding details, order, and size as needed. It is not a mandatory Scrum event with a fixed timebox.

Effective refinement:

1. **PO explains value and context**, not just reading ticket titles.
2. **Developers and testers surface assumptions**, error cases, dependencies.
3. **Team tells concrete examples** of success and non-success behavior.
4. **Slice or re-order** if the story stays too large.
5. **Record decisions/open questions** where everyone can find them.
6. **Assess risks and work needed for DoD**, not just coding.
7. **Stop once clear enough for next decisions**, avoiding designing the entire future.

### 25.1. An Illustrative 30-Minute Script

| Phase | Purpose | Output to Save |
| --- | --- | --- |
| 0–5 min | PO states user, problem, value. | Short card, linked Product Goal. |
| 5–12 min | Team shares real examples and questions. | Rule, Example, Question. |
| 12–20 min | Story mapping / slicing. | 2–4 candidate ordered stories. |
| 20–26 min | Pick first slice; discuss permissions/errors/data. | AC, risks, dependencies, decision owners. |
| 26–30 min | Confirm next steps and responders. | Updated PBI, owned open questions. |

This is an organizing option, **not a Scrum 30-minute rule**. Simple topics finish faster; high-risk ones may need external research or approvals.

### 25.2. Do Not Turn Refinement into a Status Meeting

The key question is not "what percent done is everyone?" but **"what helps us understand and safely deliver the next value slice?"**

## 26. Slicing Techniques When Too Many Variants Appear

Suppose users add more wishes:

- Learners reopen videos on both phone and laptop.
- Courses allow videos, readings, quizzes, and live classes.
- Learners can download some content offline.
- Instructors want a class dashboard.
- Learners want personalized study reminders.
- Some learners have tier-limited access.

These belong in multiple stories, not crammed into CONT-01.

### 26.1. Split by **Different Behaviors**

"Resume video" and "view class analytics" serve **different beneficiaries** with different permission policies. They are not two tasks under one learner story.

### 26.2. Split by **Input Variants**

Videos first; readings and quizzes later. Note quizzes may need "answered/unsubmitted" states, incompatible with simple video timestamps.

### 26.3. Split by **Business Complexity**

Single online session first; cross-device conflicts later. Even so, the first slice must handle retries safely to avoid corrupt data.

### 26.4. Split by **Authorized Users**

Open to one cohort before the whole platform. Yet **limited rollout** is a release tactic—it does not turn a backend task into a valuable story.

### 26.5. Split by **Automation Level**

Deliberate "Save position" action first, autosave later—if the first experience remains valuable. Never skip error feedback or consistent writes.

### 26.6. Split by **Risk to Learn**

If the biggest uncertainty is whether learners click "Resume Learning," a real-flow UI slice with a trial group helps. If the biggest uncertainty is conflict resolution, a spike + conflict acceptance examples come before picking implementation.

### 26.7. Do Not Slice to Inflate Metrics

One story "add positionSeconds column," one "create Progress entity," and one "create DTO" boosts ticket throughput while helping zero users. Done story counts **never replace usable Increment checks**.

## 27. Estimating and Forecasting Once Sliced

When stories are oversized, Developers struggle to estimate due to hidden assumptions and variants. Slicing can **lower uncertainty**, without turning estimates into ironclad guarantees.

### 27.1. Sizing Approaches

- **Relative comparison:** is this story larger/smaller than a comparable finished slice?
- **Story points:** an internal relative measure if chosen; never hours and never compared mechanically across teams.
- **T-shirt sizing:** XS/S/M/L to spot stories needing further slicing.
- **No points:** Kanban teams can forecast using historical throughput/cycle time and work-item traits.
- **Isolating risk:** if an estimate balloons over an unknown contract, clarify the risk instead of padding points.

### 27.2. Conditional Forecasts

A useful forecast statement:

> "The team expects to finish CONT-01 in the next cycle if the permissions API and test environment are ready; edited-video rules must be locked before expanding. If dependencies miss, we will update the forecast and revisit Product Backlog order."

It states **assumptions, limits, and adaptation choices**. Never turn "5 points" into "guaranteed 5 days."

### 27.3. Small Code Changes Can Have Large Verification Scope

A few lines of code might demand write-concurrency, permission, migration, or partner-contract checks. When judging Done feasibility, count **all applicable quality work**, not just lines of code.

### 27.4. Never Use Points as Individual Quotas

Pressuring each Developer for 20 points drives tiny ticket splitting, test cutting, and dodging teamwork. Estimates serve **scope and forecast decisions**, not individual scorecards.

## 28. Cross-Team Dependencies and Decisions in User Stories

Even a small story can get blocked because:

- Identity API needs permission confirmation.
- Video player uses a different position contract.
- Error-state design needs UX alignment.
- Data retention and storage policies need authority sign-off.
- Test environment lacks suitable video fixtures.
- Legacy mobile client contracts cannot change immediately.

### A Concise Dependency Card

~~~text
DEPENDENCY: DEP-CONT-01-IDENTITY

Story: CONT-01
Need: Contract verifying permissions to view/save video progress.
Question: Which status should expired-permission tokens return?
Consumer: Learning Team.
Provider/owner: Identity Team per assignment.
Evidence: Contract proposal, failing integration test.
Impact: Cannot verify permission ACs and DoD.
Next action: Identity confirms contract; Learning reruns tests.
Checkpoint: Per both teams' working agreement.
Escalation: Authorized leads if risk rises/overdue.
~~~

**Blocked** must state reason, action, and owner—not merely "waiting on backend."

### 28.1. Discuss When Dependencies Stay Too Large

Re-order slices, run a spike, or narrow content scope to integrate one real path. Never hardcode fake APIs and report the full Increment Done when real contracts are mandatory for promised behavior.

### 28.2. Decisions Must Carry Authority and Scope

If the PO changes the "no progress yet" rule mid-Sprint, update AC/tests and discuss Sprint Goal/DoD impact. Never whisper updates in private chat leaving each person coding a different version.

## 29. Bringing Refined Stories into Scrum Properly

When practicing full Scrum:

- **Product Owner** is accountable for maximizing value and managing the Product Backlog, including ordering PBIs.
- **Developers** are accountable for creating an Increment meeting the Definition of Done and self-managing execution plans.
- **Scrum Master** is accountable for Scrum effectiveness and helping remove impediments.
- **Product Goal** is the Product Backlog commitment.
- **Sprint Goal** is the Sprint Backlog commitment.
- **Definition of Done** is the Increment commitment.

### 29.1. Sprint Planning

PO and Developers discuss **why the Sprint is valuable**; the Scrum Team defines the Sprint Goal. Developers select PBIs for the Sprint given capacity and DoD, then plan how to build the Increment.

**Example Sprint Goal:**

> "Logged-in learners can return to a Java video from its saved position, with reliable error feedback and access controls."

The team selects CONT-01 and its tasks to hit the goal; never make "close 25 story points" the Sprint Goal.

### 29.2. Daily Scrum

Daily Scrum is a 15-minute event for Developers to inspect progress toward the Sprint Goal and adapt the Sprint Backlog. If CONT-01 blocks on permissions, Daily Scrum exposes the impact and aligns next actions—it is not a percentage status report for management.

### 29.3. Sprint Review

Sprint Review inspects outcomes, context, the Increment, and stakeholder feedback, then adapts the Product Backlog. It is not a mandatory release gate. Increments meeting DoD can deliver earlier when release conditions allow.

### 29.4. Sprint Retrospective

The team reviews whether refinement, story slicing, acceptance examples, and testing reduced rework. Pick a concrete improvement—such as **example mapping before pulling high-risk PBIs**—and measure outcomes in subsequent cycles.

### 29.5. Stories Short of DoD Cannot Count in the Increment

Even if the Resume button renders in UI, if position saving isn't integrated or permission tests fail, **do not count the story complete** simply because the Sprint ended. Keep actual status transparent and adapt.

## 30. In Kanban: Stories Become Work Items with Clear Flow Rules

Kanban teams may not use Sprints. Stories still clarify value; the Kanban board visualizes **workflow, WIP, and bottlenecks**.

~~~text
Product Goal: Learners return to lessons effortlessly

Ready -> Develop (WIP <= 3) -> Review (WIP <= 2)
                                  |
                                  v
                              Verify -> Done

CONT-01  Verify   - Resume one video, awaiting negative auth test
CONT-02  Ready    - Entry path to unfinished course lesson
CONT-03  Blocked  - Multi-device conflict rule unresolved
CONT-04  Idea     - Autosave after CONT-01 feedback
~~~

WIP limits here are **examples**, not universal rules. Teams need a **Definition of Workflow** clarifying Started/Finished, states, WIP limits, and blocked policies.

### 30.1. User Stories Do Not Make Every Work Item Identical

Kanban handles bugs, risk reduction, technical debt, and support requests alongside stories. Set classification policies without slapping fake "As a user..." phrasing onto pure engineering work.

### 30.2. Flow Metrics to Check Slicing Quality

- **Cycle time:** Started to Done under defined boundaries.
- **Throughput:** work items Done in a period.
- **WIP:** started, unfinished work.
- **Work item age:** age of unfinished work.
- **Blocked time:** duration waiting on specific causes when reliably logged.

With good slicing, **items finish and gain feedback more steadily**. Yet if a team simply splits tickets finer, higher throughput does not automatically mean higher value.

## 31. Delivery, Release, and Feedback: Story Done Does Not End Learning

A story passing its ACs and DoD **does not mean real users have experienced it**. Distinguish:

| Milestone | Meaning |
| --- | --- |
| **Done** | Increment meets Definition of Done and is usable. |
| **Deployed** | Build is present in the target environment. |
| **Released** | Capability is exposed to a defined user cohort. |
| **Feedback observed** | Team holds real data or comments testing the value hypothesis. |

### 31.1. Post-CONT-01 Feedback Plan

**Hypothesis:** learners spend less time refinding video spots when Resume exists.

**Possible test:**

1. Invite an authorized cohort with appropriate trial notices.
2. Have them watch a video, stop mid-way, leave the page.
3. Ask them to return and continue without detailed hints.
4. Observe whether they find Resume and understand save status.
5. Note learners' own words and friction points.
6. Monitor technical bugs, permission denials, and failed writes.
7. PO and team evaluate: refine CONT-01, prioritize CONT-02, or pivot?

### 31.2. Choose Defined Measurements

Examples:

- **Task success:** share of learners completing return-to-right-video/spot in clearly structured trials.
- **Task completion time:** time from returning until resuming playback, measured consistently.
- **Error rate:** failed write ratio per defined request and time window.
- **Support contacts:** inquiries categorized by root cause.
- **Qualitative feedback:** users explaining what confused them.

Testing with only a handful of people provides **exploratory evidence**, insufficient to declare platform-wide success rates.

### 31.3. Feedback Can Reshape the Next Slice

If learners still struggle to locate unfinished lessons, CONT-02 may jump ahead of CONT-03. If they care more about quizzes than videos, the Product Backlog shifts. **The whole point of slicing is enabling learning and pivoting before building an entire epic.**

### 31.4. Feature Flags Do Not Replace Quality

Enabling for a small cohort limits blast radius, yet never excuses known permission bugs or corrupt data. Turning off a flag never repairs bad records. Keep **DoD, release conditions, monitoring, and recovery plans** proportional.

## 32. Running an Integrated Practice Workshop in One Session

Here is an **illustrative 90–120 minute agenda**, adjustable to team experience and complexity.

### 32.1. Simulated Roles

| Role | Workshop Responsibility |
| --- | --- |
| **Learner role-player** | Describes experiences, needs, and pain points without dictating tech. |
| **Product Owner** | States Product Goal, prioritizes value, clarifies rules within authority. |
| **Developers** | Explores feasibility, dependencies, slicing, and DoD. |
| **QA / Verifier** | Raises success, error, boundary, and permission scenarios. |
| **UX / Instructor** | Checks wording, journey, and accessibility. |
| **Facilitator / Scrum Master** | Keeps dialogue purposeful, logs questions/impediments without overriding authorities. |

One person can play multiple roles in a learning workshop, yet **explicitly label it a simulation** so real-project authorities stay clear.

### 32.2. Practice Schedule

| Phase | Illustrative Time | Activity | Output |
| --- | --- | --- | --- |
| **Kickoff** | 10 min | Read context, Product Goal, user pain. | Value hypothesis and scope. |
| **Card writing** | 10 min | Draft 2–3 story cards, get critique. | Refined cards. |
| **Conversation** | 20 min | Role-play 3C; probe permissions/errors/boundaries. | Rule–Example–Question. |
| **Story map** | 15 min | Map journey and variants. | Map and end-to-end paths. |
| **Slicing** | 15 min | Propose 3–5 slices using INVEST and order. | Candidate vertical backlog. |
| **Acceptance criteria** | 15 min | Pick first slice; write testable criteria & Gherkin. | AC + scenario set. |
| **Cross-review** | 10 min | Peer team hunts gaps or contradictions. | Questions / AC fixes. |
| **Delivery & feedback plan** | 10 min | Connect DoD, trials, and next steps. | Concise plan, owners. |

Illustrative total is 105 minutes. Skip rigid stopwatches if learning dialogue needs depth. What matters is **every round producing a checkable artifact**.

### 32.3. Discussion Ground Rules

- Ask "why" before proposing solutions.
- Give concrete examples instead of debating adjectives.
- Never turn unanswered questions into locked rules.
- Never blame someone for spotting an edge case.
- Prefer one usable slice over a list of fake completed tasks.
- Protect permissions, correctness, and DoD.
- End with clarity on **who does what next, who decides what, and where it is stored**.

## 33. Practice Template: From Card to Confirmation

Use this template directly inside a PBI or small working doc without creating duplicate copies.

~~~text
STORY-ID:
Short name:

CARD:
  As [beneficiary and context],
  I want [behavior],
  so that [value].

GOAL LINK:
  Product Goal / Sprint Goal / flow objective:

CONVERSATION:
  Observed facts:
  Unconfirmed assumptions:
  Locked rules:
  Examples distinguishing behaviors:
  Open questions + owner + checkpoint:
  Active decisions + link:
  Dependencies and risks:

SLICE SCOPE:
  Included in this slice:
  Intentionally excluded:
  Permission/data/quality safeguards:

CONFIRMATION:
  AC-01:
  AC-02:
  AC-03:
  Success scenario:
  Error scenario:
  Boundary/security scenario where applicable:

DELIVERY:
  Referenced Definition of Done:
  Planned tests/evidence:
  Next step or responder needed:
  How Increment will be evaluated:

FEEDBACK:
  Authorized user cohort:
  Value hypothesis:
  Measurements/observations:
  Re-prioritization triggers:
~~~

For tiny stories, a card, a few examples, and a DoD link may suffice. This template **is not a mandatory field list** for every Scrum story.

## 34. Cross-Review: Critiquing Another Team's Story

When reviewing another team's story, look beyond "does it have As a/I want/So that?" Ask:

1. **Value:** if Done, who can actually do something new?
2. **Usability:** is there an end-to-end path or just a technical layer?
3. **Variants:** how many distinct behaviors sit inside this story?
4. **Unknowns:** which assumptions could invalidate the whole solution?
5. **AC:** are inputs, actions, and testable outcomes clear?
6. **Errors/boundaries:** are failures, first-time visits, retries, and invalid data covered?
7. **Permissions:** could an unauthorized access path slip past?
8. **DoD:** can it realistically integrate and test within the cycle?
9. **Dependencies:** who needs to answer or decide?
10. **Feedback:** after release, how will we learn about demand?
11. **Order:** is there a smaller slice that still brings value?
12. **Clarity:** can someone absent from Conversation understand context and decisions?

### 34.1. Constructive Feedback Example

**Unhelpful:** "This story fails INVEST—rewrite it."

**Helpful:**

> "The card clearly states user and value, yet bundles video resume with offline sync. Those two behaviors carry different risks. Suggest slicing first for online authorized video with write-error handling, deferring offline to a later story. AC currently omits missing-position and unauthorized-request cases. Could you add those two examples and name who locks the over-duration rule?"

This helps teams **improve the story**, rather than merely getting pass/fail grades.

## 35. Handling Conflicts During Conversation

Agreement does not always come easily. Some disagreements reflect **differing goals or decision rights**, unresolvable by adding more Gherkin.

### Case 1 — PO Wants Many Features; Developers See Oversized Scope

PO: "We need offline, dashboard, and multi-device right now."

Developers: "At this size and risk, we cannot forecast meeting DoD in one cycle."

**Resolution:** identify which behavior brings value earliest, expose risks, split into usable slices, give forecasts and verification paths. PO owns value ordering; Developers self-manage execution and quality. Never bully teams into scope promises by turning estimates into deadlines.

### Case 2 — QA and Developer Disagree on Retries

QA: "Retrying a request must never create corrupt state."

Developer: "The system could receive two near-simultaneous requests."

**Resolution:** clarify request-identity contracts, write policies, concurrency scenarios, test evidence, and transaction boundaries. Capture in AC/DoD per risk—never treat conflicting technical points as personal faults.

### Case 3 — UX and PO Disagree on Error Messaging

UX wants "Saved locally on device"; PO wants "Saved" even before server confirmation.

**Resolution:** distinguish **local save** from **server-synced save**; check whether the real system actually persists locally and pick wording that never misleads learners. Decide within authority, log error examples, and test with learners.

### Case 4 — Stakeholder Wants Unauthorized Access to Learner Progress

Clarify permission policies, purpose, privacy duties, and decision authorities. Never add an AC granting unauthorized access just because a senior stakeholder asked during a workshop.

### Case 5 — One Group Cannot Attend Due to Time Zones

Publish rules, examples, questions, and proposed decisions in a shared source; let affected members weigh in asynchronously. Once finalized, broadcast **the active decision and link**. Never equate silence with formal approval when official authority is required.

## 36. Integrated Exercise: From "Build a Java Exam System" to Deliverable Slices

A Java platform Product Owner receives a request:

> "Before the next cohort starts, we need a full final-exam system: multiple choice, coding problems, leaderboard, auto-grading, offline resubmit on network drop, PDF certificates, email alerts, and instructor analytics."

Views diverge across the team:

- Instructors say learners need to know **where they went wrong**.
- Support reports learners **cannot tell whether their exam submitted successfully**.
- Developers know the email service can timeout; retry contracts are unclear.
- QA finds two submission requests for one attempt can both persist.
- Product Owner thinks opening to **one small class** is safe enough for feedback.
- Security asks who is authorized to **read other learners' results**.
- A stakeholder wants the **leaderboard** first because it demos well.
- Cohort kickoff is a real date, yet contractual minimum scope remains unconfirmed.
- The team runs two-week Sprints across multiple time zones.
- Current board columns are "database," "backend," "frontend," "test," and "release."

### 36.1. Additional Simulation Facts

Suppose:

1. Learners log into a Java course and may or may not be eligible for the final exam.
2. The first quiz has ten single-choice questions; special scoring rules remain undecided.
3. The platform already has login and course lists; granular permission policies still need verification.
4. The system lacks idempotent submission transactions.
5. Learners use phones and laptops, many on unstable connections.
6. The team lacks reliable demand data for leaderboards and certificate emails.
7. Security, grading accuracy, certificate eligibility, and privacy are non-negotiable across relevant slices.
8. Releasing to a real class requires proper organizational authority.
9. Never assume ten-question MCQ rules automatically apply to code grading.
10. Workshop outputs are **proposals**, not real product agreements until confirmed by authorities.

### 36.2. Task A — Discovering Needs

1. Write **one Product Goal** framed around observable learner outcomes.
2. Separate at least **four facts, four assumptions, and four questions** to resolve.
3. Flag items in the initial request that are **proposed solutions or ideas** lacking value proof.
4. Propose three questions to ask learners/instructors directly before locking priorities.
5. Draft an **initial oversized story card**, stating why it is unsuitable to build whole.
6. List **decisions needing PO, business owners, or external authorities**.

### 36.3. Task B — Conversation and Story Map

7. Simulate a 3C dialogue with PO, Developer, QA, and business rep; record at least **three rules, five examples, and three open questions**.
8. Build a story map along **open exam → answer → submit → receive result → review → continue learning**.
9. Split the epic into **at least four vertical slices**, each with a **beneficiary and usable behavior**.
10. Identify the **first slice** and intentionally excluded items; justify by value and risk.
11. Name **two wrong horizontal splits**, then fix them into vertical slices.
12. Evaluate the first slice with **INVEST**, noting gaps or clarifications needed.

### 36.4. Task C — Confirmation

13. Write **at least six acceptance criteria** for the first slice covering happy path, first-time/boundary, timeout/retry, authorization, and honest status.
14. Write **at least three Given–When–Then scenarios** for distinct behavioral paths.
15. Contrast **first-slice AC** with **shared DoD**, listing five quality gates to check.
16. Pick the verification layer per criterion: unit, integration, contract, security, usability, or operational.
17. Identify what **must not be pushed to a later story** just to shrink size or hit velocity.

### 36.5. Task D — Delivery and Learning Plan

18. Write a fitting **Sprint Goal** if using Scrum.
19. Draft a dependency/handoff note for the unclear email service or permission policy.
20. Distinguish **Done, Deployed, Released, Feedback Observed** in a single-class launch scenario.
21. Select two flow metrics, two quality guardrails, one outcome metric, and one qualitative feedback channel.
22. Respond to the pitch "enable for 5% of users before permission tests pass."
23. If trial learners rate **explanations of wrong answers** more helpful than leaderboards, propose Product Backlog updates and communication.
24. Propose one Retrospective improvement if the team keeps re-debating rules after code merges.

**Quality expectation:** do not guess unresolved rules; mark illustrative choices as **"confirmed assumption in simulation"** or **"needs decision."** Strong submissions show **value, risk, authorities, and evidence**—not merely hitting item counts.

## 37. Reference Solution Guide for the Integrated Exercise

This is **one reasonable approach**, not the only answer. Another team may pick a different slice if backed by solid value, risk, independence, and DoD arguments.

### 37.1. Product Goal and Items Needing Verification

**Candidate Product Goal:**

> "Help eligible learners complete a Java assessment and receive accurate, understandable, safe results so they know what to study next."

This goal does not immediately commit to leaderboards, AI code grading, emails, or full analytics. Those can be prioritized once demand and obligations are confirmed.

| Fact in Simulation | Unproven Assumption | Question to Answer |
| --- | --- | --- |
| Platform has login and course lists. | All learners want a leaderboard. | What do learners need to see right after submitting? |
| Learners use multiple devices. | Offline submission is mandatory in release 1. | On timeout, how should learners read status? |
| Email retry contract unclear. | Certificate email beats a results page. | What capabilities are mandatory by cohort kickoff? |
| Two requests can double-write currently. | Retake rules match across all courses. | What ID and rules define one submission attempt? |
| Support notes unclear submit confirmation. | Learners read "Processing" as intended. | If offline after server save, how should UI recheck? |
| Role-based access limits required. | Instructors can view every result system-wide. | Who can view/edit/revoke results per class? |

**Distinction:** "two requests can double-write" is a grounded defect signal in the simulation; if tests confirm actual duplicate writes, it is an **issue/defect**, not merely a hypothetical risk.

### 37.2. Three Questions for Learners and Instructors

1. "Last time you submitted during slow internet, how did you verify it went through? What worried you most?"
2. "After seeing scores, what drives your next study step: score, missed questions & explanations, certificate, or peer ranking?"
3. "When retakes are permitted, what rules govern attempts, deadlines, and final recorded grades?"

Also ask contract owners about minimum launch obligations, privacy authorities about data access, and integration teams about partner capabilities.

### 37.3. Initial Oversized Card

> As a Java learner, I want to take final exams, receive scores, certificates, and related info so that I know my learning outcome.

Too large: bundles **many outcomes** and risks—submitting, scoring, history, certification, emails, analytics, permissions. Under INVEST, it is not Small, Estimable, or clearly Confirmable.

### 37.4. Sample Example Mapping

| Rule | Example | Question |
| --- | --- | --- |
| Only eligible learners may submit. | Unauthorized → rejected, no score saved. | Who defines eligibility by course/exam? |
| One valid submit creates no illegal duplicates. | Retry old requestId → same logical outcome, no duplicate. | Can answers be edited after recording? |
| Confirm submitted only when state is known. | Unconfirmed timeout → UI never promises success. | Which token rechecks, and after how long? |
| Learners view their own permitted results. | Valid login → sees score within rules. | When do answers and explanations appear? |
| Objective items score per agreed rule. | 8/10 right → score per locked formula. | Penalties, multi-select, or timers? |
| Results never leak to others. | Accessing another's attemptId → denied. | What scope can instructors see? |

**Priority open questions:** permissions; idempotency/retakes; timeout handling; passing thresholds and scoring formulas. Resolve these before marking the first slice ready.

### 37.5. Story Map and Vertical Slices

~~~text
JOURNEY: Open exam → Answer → Submit → Receive result → Review → Continue learning

SLICE I1:
  Authorized → one MCQ type → pick answers → safe submit
  → view accurate score and honest status
  (integration, permissions, retry, errors, and DoD in scope)

SLICE I2:
  Authorized → submitted attempt → review one saved result
  → clearly see which exam is completed

SLICE I3:
  Accurate result → view explanations for one wrong-answer type
  → know which topics to review

SLICE I4:
  Eligible → receive and view one valid certificate
  → no duplicates and policy-compliant access

SLICE I5 / LATER IDEAS:
  Email, leaderboard, coding questions, offline, advanced analytics
  (prioritize by feedback / contract terms)
~~~

**Two wrong horizontal splits:** "create entire score database" or "build entire exam backend" called valuable stories. Those are tasks, not usable end-to-end learner behavior.

### 37.6. Card for Slice I1

> As a logged-in learner authorized for a Java quiz, I want to submit an exam of supported questions and receive accurate results so I know I finished and what to study next.

**Locked scope in simulation:** single-answer MCQ; scoring rules confirmed by instructor/PO; online; no coding questions, offline, or email yet. **Never drop** permission policies, valid retry handling, correctness, or error feedback.

### 37.7. Acceptance Criteria for I1

| ID | Verification Condition |
| --- | --- |
| **AC-01** | Authorized learner submits a valid MCQ exam and receives score per locked scoring rules. |
| **AC-02** | Unanswered questions follow confirmed blank-answer rules rather than guessing scores. |
| **AC-03** | Re-sending a processed request creates no illegal duplicate results and returns consistent status. |
| **AC-04** | Unauthorized attempts are rejected with no score recorded. |
| **AC-05** | Unauthorized attempts to read others' results are denied with no data leaked. |
| **AC-06** | When the server cannot confirm persistence, UI never falsely reports successful submission. |
| **AC-07** | Each attempt has a clear identifier so learners can verify status within permitted contract bounds. |
| **AC-08** | "Processing / Submitted / Unconfirmed" states are intelligible within agreed UX scope. |

**Unresolved upfront:** blank-answer scoring, retake policy, post-timeout recheck behavior. Clarify in Conversation before calling AC sufficient.

### 37.8. Sample Gherkin

~~~gherkin
Feature: Accurate and safe Java exam submission

Scenario: Authorized learner submits a valid attempt
  Given learner "An" is logged in and permitted to take "Java 01"
  And the exam has ten single-choice questions with locked scoring rules
  When An submits a valid attempt
  Then the system saves one result per confirmed rules
  And returns an accurate submission success status
  And An can view their permitted result

Scenario: Request resent after prior completion
  Given An's request "req-100" was saved successfully
  When the same request "req-100" is resent
  Then the system creates no illegal duplicate result
  And response matches the retry contract consistently

Scenario: Unauthorized result viewing
  Given learner "Binh" lacks permission to read An's results
  When Binh requests An's exam submission result
  Then the system denies access per policy
  And discloses neither An's score nor private answers

Scenario: Persistence cannot be confirmed
  Given An is authorized to submit
  And the system cannot confirm saving the result
  When An submits the exam
  Then the UI does not definitively claim the exam was submitted successfully
  And offers appropriate status and check/retry steps
~~~

### 37.9. Distinguishing AC and DoD

**AC** verifies submission, scoring, retries, permissions, and messaging in **story I1**. Increment **DoD** additionally requires: integrated code, reviews, suitable test suites, zero regressions, data/log hygiene, error observability, support notes, and active security/org standards.

TDD assists scoring rules; **integration tests** verify DB/transactions/retries; **contract tests** verify UI/API; **negative security tests** verify permissions; **usability** checks state clarity. Never use green unit tests to declare the whole flow Done.

### 37.10. Sprint Goal, Dependencies, and Release

**Candidate Sprint Goal:**

> "Authorized learners can submit a supported Java MCQ exam and receive accurate statuses/results, even under repeat requests or network errors."

**Dependencies:** Identity permission policy and retake decisions; each carries a question, owner, deadline/checkpoint, evidence, and fallback when blocked.

**Milestones:**

- **Done:** Increment meets DoD.
- **Deployed:** build sits in target environment.
- **Released:** enabled for authorized class once gates and authorities pass.
- **Feedback observed:** real learner data/observations inform backlog shifts.

**Opening to 5% before permission tests pass:** unacceptable. Small scale never excuses data-exposure bugs. Fix and verify prior to release.

### 37.11. Flow, Outcomes, and Improvement

**Flow metrics:** Started → Done cycle time; blocked time waiting on rules/permissions or reviews.

**Quality guardrails:** no illegal duplicate results; no unauthorized score reads. Also watch grading bugs and false success states.

**Outcome:** share of learners completing valid submission tasks and grasping status/results in clearly defined trials.

**Qualitative:** observe learners trying tasks on slow networks in permitted environments; ask how they read "Processing"/"Submitted" and what step they expect next.

**Priority feedback:** if wrong-answer explanations prove more valuable than leaderboards, PO prioritizes I3 ahead of dashboards—updating the Product Backlog and broadcasting rationale rather than hiding ticket changes in private chats.

**Retrospective improvement:** run **example mapping for stories with major rule changes** before Developers begin; track rework and misunderstanding bugs in upcoming cycles.

## 38. Workshop Self-Assessment Rubric

Practice outputs can be critiqued using the criteria below. Scores help **learners spot improvement areas**, never serving as individual performance ratings.

| Criterion | Suggested Points | Strong Demonstration |
| --- | ---: | --- |
| **Value & Context** | 15 | Product Goal, users, pain points, outcomes clearly expressed. |
| **Card & 3C** | 15 | Story avoids locking solutions; Conversation logs rules/examples/questions/decisions cleanly. |
| **Story Map & Vertical Slices** | 20 | Clear journey, small end-to-end slices, transparent ordering and exclusions. |
| **Acceptance Criteria** | 20 | Testable criteria covering success/error/boundary/permissions consistently. |
| **DoD & Risk** | 10 | Separates AC/DoD; protects quality and constraints. |
| **Delivery & Feedback Plan** | 10 | Fitting Sprint Goal/flow, dependencies, feedback, adaptation plan. |
| **Dialogue & Decision Transparency** | 10 | Open questions, owners, proper authorities, constructive critique. |
| **Total** | **100** | Critique grounded in practice artifacts and evidence. |

### 38.1. Interpreting Levels

- **Beginning:** follows sentence templates yet keeps heavy assumptions, technical slices, untestable AC.
- **Developing:** states outcomes and usable slices, yet misses error/boundary/permission cases or feedback paths.
- **Solid:** 3C, story map, AC, DoD, risks, and ordering all carry clear rationale.
- **Advanced:** clarifies decision authorities, trade-offs, feedback metrics, and evidence-based reprioritization.

No rubric score replaces reviewing **product correctness and data safety**. A high-scoring sheet allowing unauthorized score reads must still be fixed.

## 39. Common Mistakes When Practicing User Stories

| Anti-Pattern | Why Harmful | Correction |
| --- | --- | --- |
| **Writing As a/I want/So that without Conversation.** | Matches template while meanings diverge. | Use 3C, example mapping, teach-back. |
| **Overly generic "user."** | Ambiguous permissions and outcomes. | Name specific beneficiaries and context. |
| **Story describes database or endpoint.** | Hides user value. | Place tasks under an end-to-end behavior slice. |
| **One story spans whole roadmap.** | Fails Small/Testable; risks pile at end. | Story map and split variants. |
| **Horizontal split DB/API/UI/QA.** | Zero usable Increments until the end. | Slice vertically, keeping technical tasks underneath. |
| **Stories sliced too tiny with no outcome.** | More tickets, zero value feedback. | Keep smallest usable, learnable slice. |
| **Happy path only.** | Network, permission, data bugs surface late. | Add examples for applicable risks. |
| **Drop permission checks to shrink size.** | Leaks unauthorized data. | Cut features, never quality. |
| **AC says "system must be good."** | Untestable. | State context, action, observable outcome. |
| **AC locks unneeded libraries/architecture.** | Blocks negotiation and design flexibility. | Record technical decisions separately when justified. |
| **Complete Gherkin lacking valid business rules.** | Green tests verify wrong behavior. | Align with domain-savvy people first. |
| **Pretending every question is decided.** | Hides uncertainty until coding fails. | Log open questions/owners/checkpoints. |
| **AC duplicates or replaces DoD.** | Fragments shared quality. | Separate story behavior from Increment standards. |
| **Story points as Sprint Goal.** | Optimizes output over value. | Sprint Goal targets meaningful outcomes. |
| **Estimates turned into personal deadlines.** | Encourages hiding risk and cutting DoD. | Forecast with assumptions and scope control. |
| **Ready stories treated as immutable.** | Fails to adapt to new info. | Keep conversing and assessing impacts. |
| **Feedback equals sign-off only.** | Learns nothing about user behavior/value. | Observe usage and Product Goal post-release. |
| **"Done" used for merged code.** | Increment unintegrated/substandard. | Uphold Definition of Done and evidence. |
| **"Deployed" reported as Released.** | Stakeholders assume users already have it. | Separate states and active cohorts. |
| **Assumed unilateral decision rights.** | Risks skipping security/legal requirements. | Map actual organizational authorities. |
| **Practice judged by story counts written.** | Encourages fragmentation and templates. | Judge value, verifiability, feedback. |
| **Retrospective says "write better stories" only.** | No concrete behavior shift. | Trial example mapping/peer review and track rework. |

## 40. Self-Check Knowledge Quiz

**Q1.** Must every user story strictly follow "As a..., I want..., so that..."?

**Answer:** No. It is a helpful template highlighting beneficiary, behavior, and value. What matters is triggering Conversation and having verifiable Confirmation.

**Q2.** What is 3C and why is a short card insufficient?

**Answer:** Card – Conversation – Confirmation. Cards remind of the need; conversation clarifies rules/risks; confirmation locks testable examples and criteria.

**Q3.** How does a user story differ from a technical task?

**Answer:** Stories describe value-creating user needs/capabilities; tasks are activities implementing solutions. Finished tasks do not guarantee usable user behavior.

**Q4.** Does INVEST require stories with zero dependencies?

**Answer:** No. Independent guides cutting unnecessary dependencies for relative completion, not erasing real architectural/authority dependencies.

**Q5.** Why isn't "build DB, then API, then UI" usually vertical slicing?

**Answer:** Isolated pieces deliver no end-to-end user behavior; integration bugs and feedback delay until the end.

**Q6.** Can a slice supporting only one video type be a valid story?

**Answer:** Yes, if users can genuinely use it within scope, it meets DoD, and limits are communicated clearly.

**Q7.** Can permission checks wait until next Sprint to keep a story small?

**Answer:** No, if it is a safety requirement for current behavior. Trim feature scope, never guardrails.

**Q8.** How do Acceptance Criteria differ from Definition of Done?

**Answer:** AC specifies behavior/checks unique to one PBI; DoD is the shared quality standard for Increments. Both are needed.

**Q9.** Why isn't "video must load fast" good AC?

**Answer:** Lacks threshold, conditions, and measurement method. Clarify from real needs and decisions without inventing numbers.

**Q10.** Does Given–When–Then automatically become runnable tests?

**Answer:** No. It needs step definitions, environments, test data, and assertions. First and foremost, it expresses examples with shared semantics.

**Q11.** Are video-position unit tests enough to call CONT-01 Done?

**Answer:** No. Persistence/read integration, permissions, network errors, UI, and product-wide DoD remain needed.

**Q12.** If PO and Developers understand autosave differently, what should happen before coding?

**Answer:** Hold a Conversation with examples and risks, establish authoritative rules/scope, and split autosave into its own story if fitting.

**Q13.** When is a story not ready to pull for building?

**Answer:** When right behavior is undefined, major dependencies/constraints lack handling, or size/Done conditions stay overly vague.

**Q14.** Is Refinement a mandatory Scrum event with a fixed timebox?

**Answer:** No. It is an ongoing activity clarifying/splitting Product Backlog Items whenever useful.

**Q15.** Why shouldn't story points be the Sprint Goal?

**Answer:** Points describe neither user value nor behavior. Sprint Goals need meaningful purpose; estimates only assist forecasting when used appropriately.

**Q16.** If a Done story sits behind an off feature flag, is it Released?

**Answer:** No. Done means meeting DoD; Deployed means in the environment; Released means exposed to a defined user group.

**Q17.** If usability tests show learners can't find unfinished lessons, what should the team do?

**Answer:** Log evidence, revisit hypotheses, and let the PO weigh raising the findability slice above lower-value features.

**Q18.** Why record open questions and decision authorities?

**Answer:** To prevent turning assumptions into locked rules, keep members from building conflicting versions, and ensure safety/compliance gets proper approval.

**Q19.** Is a story with 20 detailed ACs always better than one with 5 clear ACs?

**Answer:** No. Quantity does not create quality. Aim for risk-appropriate behavioral coverage, readable prose, zero duplication, and testability.

**Q20.** Why does post-release feedback still matter when all acceptance tests are green?

**Answer:** Tests prove described behavior held under tested conditions—not that users need or grasp the feature. Real feedback guides next prioritization.

## 41. End-of-Lesson Checklist: Is Your Story Ready to Deliver and Learn?

### Needs and Card

- [ ] Product Goal or value objective is clear.
- [ ] Concrete users/beneficiaries and context named.
- [ ] Card states capability and value, not merely a technical fix.
- [ ] Story avoids cramming unrelated roles or multiple outcomes.
- [ ] Technical tasks separated from usable user slices.

### Conversation

- [ ] Business-savvy people and builders/testers conversed.
- [ ] Concrete examples exist instead of vague words like "fast" or "easy."
- [ ] Facts, assumptions, questions, and decisions separated.
- [ ] Open questions have responders and checkpoints.
- [ ] Key decisions live in an authoritative source.
- [ ] Security, permissions, data, and integration risks surfaced where relevant.
- [ ] Absent members can read and grasp semantics.

### Story Mapping and Slicing

- [ ] User journey exists with a minimal valuable path.
- [ ] Slices cut vertically through needed layers.
- [ ] Each slice creates meaningful usability and feedback.
- [ ] Excluded features stated transparently.
- [ ] DoD/guardrails never lowered just to shrink stories.
- [ ] First slice picked for value, risk, and learning.
- [ ] Backlog order can shift on new evidence.
- [ ] INVEST used as questioning aid, not rigid bureaucracy.

### Acceptance and Verification

- [ ] ACs state conditions, actions, and observable outcomes.
- [ ] Happy path plus risk-appropriate boundaries/errors/permissions covered.
- [ ] Key rules confirmed by authorized owners.
- [ ] No invented performance numbers or guessed open policies.
- [ ] Examples/Gherkin or decision tables used where helpful.
- [ ] Test layers match what must be proven.
- [ ] AC and DoD never conflated or substituted.
- [ ] New Increment stays compatible with prior Done work.

### Delivery and Learning

- [ ] Sprint or flow selection fits the team's method.
- [ ] Dependencies/blockers carry owners and next steps.
- [ ] Sprint Goal (if Scrum) expresses meaningful outcome.
- [ ] Story points/velocity never treated as personal targets.
- [ ] Done, Deployed, and Released reported separately.
- [ ] Cohort/authority and release gates respected.
- [ ] Method exists to gather value and quality feedback.
- [ ] Feedback flows back into Product Backlog and next decisions.
- [ ] Team trials refinement/slicing improvements if rework stays high.

This checklist is a **learning and decision tool**, not a rule forcing equal paperwork on every ticket. Tiny stories need brief notes while still clarifying what **cannot be guessed or skipped**.

## 42. Summary: Good Stories Start with Conversation and End with Evidence

- **User stories invite dialogue about valuable needs**, neither complete contracts nor renamed technical tasks.
- **3C — Card, Conversation, Confirmation** turns needs into verifiable examples and criteria.
- **Ask about users, context, and outcomes before picking databases, APIs, or UI.**
- **Rule–Example–Question** exposes differing views, unverified assumptions, and needed decision owners.
- **INVEST helps question story quality**, without erasing real dependencies, mandating story points, or waiving safety.
- **Story mapping reveals the journey**, guiding usable end-to-end slices over departmental splits.
- **Small slices must still bring value, integrate, and meet DoD**; never defer network failures, bad data, or access controls as "optional later."
- **Acceptance criteria specify story-level behavior** across success, error, boundary, and security where relevant; **DoD protects shared product quality**.
- **Given–When–Then, decision tables, and tests** strengthen Confirmation without replacing business experts or user feedback.
- **Refinement is continuous clarification**; Scrum/Kanban align delivery while XP/TDD/CI provide technical verification.
- **Done differs from Deployed and Released**; post-release observation still proves whether users truly benefited.
- **Good stories adapt as new evidence arrives**, never treating the initial backlog as an unchangeable plan.

When facing a large request, start with: **"What must users accomplish, what examples prove we understand, and what is the smallest slice we can safely deliver to learn from early feedback?"** Answering with a **clear card, example-rich Conversation, testable acceptance criteria, and a DoD-compliant Increment** embodies Agile practice: incremental delivery, shrinking uncertainty, and continuous improvement.
