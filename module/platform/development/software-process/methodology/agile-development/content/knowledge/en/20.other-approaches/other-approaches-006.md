# FDD: Features Lists with Feature-Based Planning, Design, and Building

An online learning platform team receives a request: "Learners must save progress, continue studying across multiple devices, and see what percentage of a course they have completed." The team faces interconnected business entities such as learners, courses, lessons, enrollments, progress records, and access rules. Starting with a list of hundreds of technical tasks makes it hard to tell when users actually gain a new capability. Trying to design the entire system down to every detail before coding also risks learning too late about wrong assumptions.

**Feature-Driven Development (FDD)** is an iterative and incremental software development approach organized around **small features valuable to the customer/business**. FDD combines domain-model understanding with a **features list**, **planning by feature**, **designing by feature**, and **building by feature**. Each feature should be small enough to design, implement, test, and integrate within a short window rather than waiting for the whole system to finish.

This lesson belongs to the **Other Approaches** chapter of the **AGILE_DEVELOPMENT** module. Its goal is understanding FDD as one option in the Agile landscape—delivering incrementally, getting early feedback, and improving continuously—while knowing how to combine or distinguish it from **user stories, backlogs, Scrum, Kanban, XP**, and flow metrics. FDD is not mandatory for every team; its value lies in clarifying the domain, turning needs into small outcomes, and moving them through a transparent engineering process.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain what FDD is, what problem it solves, and in which contexts it helps.
2. Accurately describe the **five core activities**: Develop an Overall Model, Build a Features List, Plan by Feature, Design by Feature, and Build by Feature.
3. Write a small **feature** phrased by behavior/business outcome, distinguishing features from epics, user stories, technical tasks, and non-functional requirements.
4. Organize features into **feature, feature set, and major feature set**, clarifying boundaries, dependencies, and priority order.
5. Understand responsibilities of **domain experts, chief programmer, class owner, Developers, and supporting roles** in classic FDD.
6. Run a **design-and-build by feature** cycle covering rule clarification, design, review, implementation, testing, and integration.
7. Plan by feature using capacity data, risks, and quality boundaries without treating estimates as guaranteed promises.
8. Distinguish FDD from Scrum, Kanban, and XP; select complementary practices without mechanically gluing frameworks together.
9. Spot anti-patterns such as **oversized features, over-modeling, completing technical layers separately, misreporting progress, and single-person dependencies**.

## 2. What Is FDD and Why Did It Emerge?

Feature-Driven Development emerged for software projects with **rule-rich business domains**, many interacting entities, and a need to organize work for incremental delivery. It is associated with **Jeff De Luca** and **Peter Coad** from the late 1990s; principles and practices appear in *Java Modeling in Color with UML* and *A Practical Guide to Feature-Driven Development*.

Unlike delivering isolated modules or technical components, FDD centers on a small unit meaningful to whoever receives value:

> **A feature is a small, client- or business-valued capability that can be defined and completed within a relatively short time.**

Examples:

- "Record a learner's latest position in a lesson."
- "Display the in-progress lesson to a learner on the course page."
- "Deny lesson access when the user no longer holds learning rights."
- "Calculate course completion percentage from lessons meeting completion rules."

These features express **functional outcomes** rather than standalone engineering steps like "create progress table," "write endpoint," or "style button." While building each feature, the team still performs UI, API, data, security, and testing work.

### Problems FDD Aims to Solve

| Project Problem | Perspective FDD Proposes | Expected Benefit |
| --- | --- | --- |
| Large business scope with many relationships | Build a just-enough domain model | Team shares common language on entities and rules |
| Task lists made solely of tech chores | Break down into business-meaningful features | Clear visibility of value slices being delivered |
| Hard to decide what to build first | Order and plan by feature | Sequencing grounded in value, dependencies, and risk |
| Multiple developers editing a complex domain | Coordinate design by feature with clear tech roles | Fewer disagreements on models and integration interfaces |
| Big-bang integration at project end | Build and integrate small features frequently | Earlier defect signals and realistic progress checks |
| Unfounded % completion reports | Track milestones and quality-compliant feature counts | Greater transparency into true work status |

These benefits **do not appear merely by renaming tickets to features**. FDD works only when features are sized well, backed by an adequate domain model, tested, and genuinely integrated/delivered.

## 3. Five Core Activities of FDD

Classic FDD materials describe **five processes/activities** in this sequence:

| Activity | English Name | Key Question | Key Output |
| --- | --- | --- | --- |
| **1. Develop an Overall Model** | Develop an Overall Model | Which domain objects, relationships, and rules must the system understand? | An overall domain model sufficient for team discussion |
| **2. Build a Features List** | Build a Features List | Which small capabilities deliver client/business value? | Features list grouped by business structure |
| **3. Plan by Feature** | Plan by Feature | Which features come first, who owns parts, and what are the dependencies? | Sequence, ownership assignments, forecasts, and plan |
| **4. Design by Feature** | Design by Feature | Which design realizes a small set of features? | Detailed design, model updates, design inspection |
| **5. Build by Feature** | Build by Feature | How do we implement, test, review, and integrate chosen features? | Integrated, verified software feature by feature |

~~~mermaid
flowchart TD
    A["1. Develop an Overall Model<br/>Understand business domain"] --> B["2. Build a Features List<br/>Decompose into small value slices"]
    B --> C["3. Plan by Feature<br/>Sequence and forecast"]
    C --> D["4. Design by Feature<br/>Design feature group"]
    D --> E["5. Build by Feature<br/>Code, test, integrate"]
    E --> F["Small Increment<br/>and real evidence"]
    F -. "Feedback updates list<br/>or model as needed" .-> A
    F -. "Update priorities<br/>and plan" .-> C
    E -. "Continue to next feature" .-> D
~~~

**Do not read this diagram as a five-stage waterfall executed once.** The overall model and features list give initial orientation; designing and building by feature **repeat many times**. Whenever new behaviors, rules, or data emerge, the team must update the model, features list, and plan accordingly.

FDD emphasizes **domain modeling and technical organization** more than several other Agile methods. That helps in complex domains, yet creates risk if the team turns modeling into a long project unverified by working software.

## 4. Activity 1 — Develop an Overall Model: Understand the Domain Before Splitting Features

In FDD, business experts and technical contributors jointly build a **shared big picture of the domain**: which entities matter, how they relate, and how core rules operate.

### Online Learning Platform Domain Example

Concepts appearing when building learning-progress tracking:

| Domain Concept | Business Meaning | Rule or Question to Clarify |
| --- | --- | --- |
| **Learner** | Person taking courses | Can one person hold multiple course enrollments? |
| **Course** | Structured collection of lessons | Must certain lessons finish before others? |
| **Lesson** | Unit of learning | Is "completed" judged by video, quiz, or assignment? |
| **Enrollment** | Link between a learner and course access rights | When enrollment expires, is progress viewable while content stays locked? |
| **LearningProgress** | Learning status and saved position | Are multiple checkpoint types saved? When is an update valid? |
| **CompletionRule** | Policy deciding when a lesson counts as done | Are there quiz score thresholds or video watch percentages? |
| **ProgressEvent** | An update or observation action | How do we prevent data overwrites across multiple devices? |

An illustrative conceptual model:

~~~mermaid
classDiagram
    class Learner {
      learnerId
    }
    class Enrollment {
      status
      accessUntil
    }
    class Course {
      courseId
      title
    }
    class Lesson {
      lessonId
      order
    }
    class LearningProgress {
      lessonId
      position
      completionStatus
    }
    Learner "1" --> "0..*" Enrollment : holds
    Course "1" --> "0..*" Enrollment : receives
    Course "1" --> "1..*" Lesson : contains
    Enrollment "1" --> "0..*" LearningProgress : tracks
    LearningProgress "*" --> "1" Lesson : for lesson
~~~

**This is a domain diagram for discussion, not a mandatory database schema or deployment architecture.** Storing progress per enrollment vs. per learner–lesson pair depends on actual product rules. Never copy an illustrative diagram straight into code without checking business rules.

### A Just-Enough Modeling Process

1. **Domain walkthrough:** Business experts walk through real journeys—studying a lesson, passing a quiz, switching devices, or losing access.
2. **Identify core concepts:** Clarify entities, terms, and relationships with concrete examples.
3. **Discuss modeling options:** Engineers propose alternative representations and test them against business rules instead of assuming the first draft is right.
4. **Pick a sufficiently coherent overall model:** Log assumptions, unknowns, and boundaries needing verification.
5. **Stay adaptable:** When a feature exposes a new case, update domain understanding and affected dependencies.

### How Much Detail Is Appropriate?

The model must be clear enough to **identify and group features**, without detailing every field, table, endpoint, and edge case up front. An overly sketchy model causes disputes while splitting features; an overly detailed model freezes plans before feedback arrives.

**Activity 1 aims to create shared domain understanding, not prove the team already designed the whole product.**

## 5. Activity 2 — Build a Features List: From Model to Units of Value

After establishing the domain picture, the team translates domain activities into a **features list**. In classic FDD phrasing, a feature often follows **action – result – object**, such as "Calculate the total of a sale."

Do not force unnatural word order if it feels awkward; preserve **a clear behavioral verb, an observable outcome, and a concrete business entity**.

| Phrasing Style | Example | Assessment |
| --- | --- | --- |
| **Action + result + object** | "Calculate the completion rate of a course from lessons meeting rules." | Clear behavior, rule, and business outcome |
| **User action + value** | "Display the in-progress lesson to the learner on the course page." | Verifiable from learner experience |
| **Protective rule with outcome** | "Deny content access to a learner whose access rights expired." | Safe business outcome, testable |
| **Technical component name** | "Create progress table in database." | A task, not an independently valuable feature |
| **Overly broad request** | "Build full multi-device, offline, reporting, and reminder progress system." | Too big; needs splitting |
| **Vague label** | "Improve learning experience." | Lacks observable behavior and completion criteria |

### Three Common Grouping Levels

In FDD, the list can be structured across three tiers:

1. **Major feature set:** Broad domain capability, e.g., "Learning Journey Management."
2. **Feature set:** Sub-activity forming a group of capabilities, e.g., "Per-Lesson Progress Tracking."
3. **Feature:** Small behavior/outcome to design and build, e.g., "Save latest study position for a lesson."

~~~text
Major feature set: Learning Journey Management
|
|-- Feature set: Per-Lesson Progress Tracking
|   |-- F-01 Record valid study position for a learner
|   |-- F-02 Display in-progress lesson on the course page
|   |-- F-03 Mark lesson completed when rules are met
|   '-- F-04 Reject progress updates without sufficient permission
|
|-- Feature set: Course Progress Aggregation
|   |-- F-05 Count completed lessons in a course
|   '-- F-06 Display course completion percentage
|
'-- Feature set: Cross-Device Continuation
    |-- F-07 Read progress for the same account from another device
    '-- F-08 Resolve concurrent progress updates
~~~

This hierarchy **need not mirror packages, microservices, or team org charts**. It categorizes business capabilities; features across distinct feature sets can share data models or technical services.

### Feature Sizing

Classic FDD expects a feature to finish in **roughly two weeks or less**, splitting larger ones. This is a **historical rule of thumb**, not a mandatory metric or guarantee that every team finishes in that duration.

A small-enough feature should:

- Have a clear outcome domain experts can confirm.
- Be understood well enough by Developers to design and implement.
- Carry appropriate tests and completion conditions.
- Not require all other features to finish before it can be tested.
- Never shrink by skipping mandatory security or correctness rules.

## 6. How Features Differ from Epics, User Stories, Tasks, and Quality Constraints

These units relate without being identical:

| Unit | Typical Role | Example | Use Alongside FDD |
| --- | --- | --- | --- |
| **Epic / large need** | Big goal or capability needing breakdown | "Learners resume studying across devices." | Split into feature sets and small features |
| **User story** | Invitation to discuss a need: role – want – benefit | "As a learner, I want to jump back to my unfinished lesson so I avoid searching manually." | Source for deriving features; need not map 1–1 |
| **FDD feature** | Small capability with concrete business outcome | "Display learner's most recent unfinished lesson on course page." | Unit for planning, designing, and incremental building |
| **Technical task** | Implementation step inside a feature | "Add query for latest valid checkpoint." | Part of Design/Build by Feature |
| **Quality constraint** | Cross-cutting condition protecting multiple features | "Never allow reading another account's progress." | Built into design, tests, and Done criteria of affected features |
| **Increment / release** | Usable or released product slice | "Eligible learners can use the Continue Learning button." | Usually results from integrating one or more compliant features |

### Do Features Need the "As a User..." Template?

No. User stories frame needs in conversation, whereas FDD features highlight **concrete domain actions and outcomes**. Teams can use both:

> **Story:** "As a logged-in learner, I want to see my unfinished lesson so I can resume quickly."
>
> **Feature:** "Display the learner's latest unfinished lesson on the course page."

The story gives context on **why**; the feature clarifies **what capability to build**. Both sides must align on rules and acceptance criteria—avoid keeping duplicate tickets solely to add administrative overhead.

### "Client-Valued" Means More Than Button Colors

Important features can serve **safety, correctness, access control, or compliance**, even when users do not click a new button. Equally, avoid calling every internal chore a feature just to inflate progress reports. Demonstrate that it delivers **a verifiable business outcome or enabling capability**.

## 7. Detailed Example: Building a Features List for Learning Progress

Suppose Product Owner, domain experts, and Developers agree on the goal:

> "Help learners see where they stopped and resume cleanly, while protecting progress data."

Illustrative features list:

| Code | Feature | Feature Set | Value / Outcome | Related Conditions |
| --- | --- | --- | --- | --- |
| **F-01** | Record valid study position for a lesson | Progress tracking | Checkpoint exists to resume study | Write permission, validity, anti-data-loss |
| **F-02** | Display in-progress lesson on course page | Progress tracking | Learner spots resume point | Account, lesson status, invalid data |
| **F-03** | Open unfinished lesson at saved position | Progress tracking | Learner resumes study quickly | Read permission, valid position bounds |
| **F-04** | Mark lesson complete per lesson-type rule | Lesson completion | Consistent completion state | Video, quiz, or assignment rules clarified |
| **F-05** | Calculate completion rate of a course | Course aggregation | Overall progress metric | Clear denominator and completion rules |
| **F-06** | Display completion rate on course page | Course aggregation | Learner sees study progress | Avoid misleading display on sparse data |
| **F-07** | Retrieve checkpoint from another device on same account | Multi-device | Resume journey across devices | Auth, synced data |
| **F-08** | Preserve checkpoint under near-simultaneous updates | Multi-device | Prevent overwrites/lost progress | Conflict policy, integration testing |
| **F-09** | Report save status during network drops | Resilience | Users know if data saved or not | Never display false success |
| **F-10** | Deny lesson open when learning rights expire | Access control | Protect content and data | Mandatory Enrollment rules |

**Table order is not mandatory execution order.** For instance, F-10 is a security rule required **in every release slice exposing content**, not something "deferred until the final feature locks content down." Teams can represent F-10 both as an early verified feature **and** a continuous standard for later features.

### One Product Slice May Need Several Features

For learners to actually use a "Continue Learning" button, the product may need F-01 + F-02 + F-03 plus access controls. Shipping F-01 alone gives users no visible experience. When planning releases, define **the minimal feature bundle creating end-to-end behavior**, rather than assuming every integrated feature automatically delivers full user value.

**Small features are units for planning and building; usable Increments are properly integrated outcomes.** Recognizing that difference keeps FDD from degenerating into mere feature counting.

## 8. Breaking Down Large Features by Flow, Rules, and Risk

An item like "Sync progress across all devices in all conditions" is too large. Split along three lenses:

| Lens | Splitting Angle | Example |
| --- | --- | --- |
| **Usage flow** | From main path to valuable alternative paths | Resume on same device → load checkpoint on second device → handle reconnect |
| **Business rules** | By state and behavior-changing conditions | In progress → completed → expired access → prerequisites |
| **Risk** | Verify high-consequence or high-uncertainty parts early | Progress write conflicts, retries, permissions, migrations |

### Example Splitting an Oversized Feature

**Too big:** "Sync full course state across devices."

**Smaller verifiable features:**

1. Retrieve valid checkpoint for the same account on a second device.
2. Display retrieved checkpoint so learner picks the lesson to resume.
3. Save new checkpoint with version checks per domain policy.
4. Handle retries on interrupted updates per data policy.
5. Notify when a conflict cannot be safely auto-resolved.

This split is *illustrative*. If feature (1) lacks access controls or overwrites another session's data, it is **not safe to ship standalone**. Never use splitting as an excuse to postpone mandatory quality.

### Checking Each Feature with Questions

- Does this behavior produce a concrete, observable business outcome?
- Can it be designed, built, tested, and integrated within a short window given team capacity?
- Which domain entities, classes, or services must collaborate?
- Are major risks and dependencies explicit?
- Can true Done status be verified rather than counting lines coded?
- If released standalone, are boundaries clear to users without causing harm?

## 9. Activity 3 — Plan by Feature: Evidence-Based Planning

After building the features list, FDD sequences **execution order and ownership by feature**. Classic implementations assign **feature sets** to technical leads and designate model class owners. Plans must weigh **dependencies, complexity, capacity, and value**, not ID order.

### Necessary Inputs

| Input | Question | Illustration |
| --- | --- | --- |
| **Value & product goal** | Which features bring users desired outcomes soonest? | F-01/02/03 enable the "Resume Study" flow |
| **Business priority** | Which case matters most for the target segment? | Do learners mainly return on one device or switch devices? |
| **Model dependencies** | Which features touch shared domain objects or APIs? | F-05 needs lesson completion rules from F-04 |
| **Major risks** | What hurts badly if discovered late? | F-08 could silently overwrite data |
| **Technical capacity** | Which classes, skills, or environments are constrained? | Multiple changes contend on `Enrollment` |
| **Historical completion data** | How variable is delivering small features? | Done feature count and cycle times |
| **Quality constraints** | What must never be deferred? | Permissions, tests, integration, corrupt-data handling |

### An Illustrative Plan

| Planned Wave | Priority Features | What Can Be Learned | Risks to Control |
| --- | --- | --- | --- |
| **Wave A — Single-device resume** | F-01, F-02, F-03 + mandatory access control | Do learners find and reopen the right lesson? | Progress data, per-account permissions |
| **Wave B — Course overview** | F-04, F-05, F-06 | Does completion % help learners track progress? | Completion rules by lesson type |
| **Wave C — Multi-device** | F-07, F-08 + conflict verification | Is cross-device switching helpful and reliable? | Concurrency, session data, consistency |
| **Wave D — Resilience** | F-09 + needed safety extensions | Do weak-network learners lose less progress? | Retries, status UI, data loss |

This is an **expected roadmap**, not a frozen sequence or release contract. If research shows learners switch devices constantly, Wave C moves up; if the checkpoint model proves unsafe, verify it before expanding.

### Planning by Feature Does Not Mean Minute-by-Minute Scheduling

Classic FDD tracks small features closely, yet in complex environments estimates are **conditional forecasts**. Finishing the first feature in three days does not guarantee every remaining feature takes three days—especially as rules, data, and dependencies differ.

Plans need **revision checkpoints when new evidence arrives**: model flaws, changed business rules, capacity drops, or user feedback invalidating priorities.

## 10. Roles and Organizational Structure in Classic FDD

A distinctive aspect of FDD is relatively explicit technical roles. Titles and assignments vary across organizations; **never copy a full org chart into a small team unless it genuinely improves coordination**.

| Common Role | Main Contribution | What to Understand Accurately |
| --- | --- | --- |
| **Domain expert** | Explains real rules, entities, and operations; confirms examples | Not just "signing final specs"; must join early to cut misunderstandings |
| **Chief architect** | Guides overall model and architectural consistency across feature sets | Should not become a bottleneck approving every tiny detail |
| **Chief programmer** | Leads design/build of a feature batch and coordinates feature teams | Technical coordinator in classic FDD, not a line manager |
| **Class owner** | Primary steward for design, code, and quality of assigned classes | *Individual class ownership* risks bottlenecks if only one person knows a class |
| **Feature team** | Temporary team gathering owners needed to design and build a feature | Evolves per feature; must coordinate integration across classes |
| **Development / Project manager** | Coordinates capacity, schedule, and dependencies at appropriate level | Never replaces technical expertise or product value authority |
| **Supporting roles** | Testing, build, tooling, deployment, docs, and ops | Shared or embedded in teams depending on scale |

### How Do Chief Programmer and Class Owners Collaborate?

Suppose F-03 modifies related classes:

~~~text
Feature F-03: Open unfinished lesson at saved position

Chief programmer
  |
  +-- Class owner: Enrollment / AccessPolicy
  +-- Class owner: LearningProgress
  +-- Class owner: LessonNavigation
  '-- Developers supporting tests, UI, integration, and review
~~~

The chief programmer gathers needed contributors and clarifies design and interface boundaries. Class owners oversee edits in their areas; the whole group ensures the feature **works end-to-end**, not merely class by class.

**Risk:** if a class owner is away or overloaded, work stalls. Mitigate via reviews, pair programming, lean documentation, and designated backups. Classic FDD uses **individual class ownership**, whereas XP promotes **collective code ownership**; weigh that real difference carefully rather than pretending they are identical.

### Feature Teams Need Not Be Permanent Departments

FDD feature teams **form around a feature or small group of features**, uniting owners of affected classes. It is cross-component collaboration; never assume every feature spawns a new department or gets assigned to one solo developer from start to finish.

## 11. Activity 4 — Design by Feature: Designing a Small Set Ready to Build

After picking a small batch of features, **Design by Feature** crafts the solution for that batch grounded in the overall model. Classic FDD walks through forming the feature team, domain walkthrough, exploring options, drawing a **sequence diagram**, detailing affected classes, and holding a **design inspection**.

### Illustrative Design Cycle

1. **Select a small related feature group:** e.g., F-01 + F-03 to save and reopen progress.
2. **Assemble needed participants:** Chief programmer, relevant class owners, and domain expert when clarifying rules.
3. **Walk through business examples:** Logged-in learner, valid access, valid checkpoint.
4. **Design interactions:** Which components check access, read checkpoints, and route to the lesson?
5. **Check hard cases:** Expired access, stale checkpoints, concurrent updates.
6. **Review / inspect design:** Verify alignment with the domain model and quality boundaries.
7. **Adjust model or plan if needed:** Never defend a diagram disproven by evidence.

### Simple Sequence Diagram for F-03

~~~mermaid
sequenceDiagram
    actor Learner as Learner
    participant UI as Course Page
    participant Access as Access Check
    participant Progress as Progress Service
    participant Lesson as Lesson Navigation
    Learner->>UI: Click Continue Learning
    UI->>Access: Check course access rights
    alt No access
        Access-->>UI: Denied
        UI-->>Learner: Show inaccessible notice
    else Permitted
        Access-->>UI: Allowed
        UI->>Progress: Fetch valid checkpoint
        Progress-->>UI: Saved lesson and position
        UI->>Lesson: Open lesson at valid position
        Lesson-->>Learner: Render study content
    end
~~~

This diagram serves **design discussion**. It omits auth, caching, session expiry, corrupt data, and real transport protocols. Constraints affecting safety must be clarified and tested rather than ignored because the diagram shows only the happy path.

### Design Inspection Is Not Endless Up-Front Design

A design inspection has a clear goal: verifying the design obeys domain rules and integrates cleanly with the current model. If inspection for a small feature drags on for weeks, check whether:

- The chosen feature is too large or overly coupled?
- The overall model is too rigid to adapt?
- Authorized rule-clarifiers are missing?
- Quality bars and verification methods are unclear?

**Designing just enough to build responsibly** is the goal—not proving every future requirement is solved.

## 12. Activity 5 — Build by Feature: From Design to Integrated Software

**Build by Feature** turns the small batch's design into code, tests, reviews, and an integrated build. Classic FDD highlights **class ownership, code inspection, unit testing, and promote to build**. Specific steps vary by tech stack; what matters is **the feature works and is integrated**, not merely "coding finished."

### Practical Steps

| Step | Quality Question | Example |
| --- | --- | --- |
| **Implement/update code per feature** | Is the business outcome realized? | API saves checkpoint for right account and lesson |
| **Unit testing** | Are rules and boundary cases accurate? | Reject out-of-range study positions |
| **Code review / inspection** | Are design, readability, logic, and risks checked? | Inspect data queries and permission enforcement |
| **Integration testing** | Do classes/services collaborate accurately? | UI–API–DB opens the exact lesson |
| **Promote / integrate to build** | Does code meet shared-build criteria? | CI pipeline passes agreed standards |
| **Confirm feature completion** | Are acceptance and quality bars met? | Eligible learners successfully use promised flow |

### Illustrative Acceptance Scenarios

~~~gherkin
Feature: Resume an in-progress lesson

  Scenario: Learner with valid access resumes lesson
    Given the learner is logged in with active access to course K
      And the learner has lesson B in progress
      And lesson B has a valid checkpoint
    When the learner selects "Continue Learning" on course K's page
    Then the system opens lesson B at the checkpoint position
      And does not expose progress from any other account

  Scenario: Learner no longer has access rights
    Given the learner is logged in but lacks access to course K
    When the learner tries to open lesson B via saved progress
    Then the system does not return protected content of lesson B
      And clearly states the content is currently inaccessible
~~~

**Acceptance tests do not replace all engineering tests.** For learning progress, concurrency, retry, migration, security, and recovery tests may be vital even though absent from those two short scenarios.

### Does "Promoted to Build" Mean Released?

Not necessarily. **Integrating cleanly into the shared build** does not mean users already have access. Distinguish:

- **Code complete:** developer believes changes are implemented.
- **Integrated / build verified:** merged into system and passing agreed technical checks.
- **Feature Done:** satisfies defined functional and quality criteria.
- **Released:** permitted users can actually use it.
- **Outcome:** user behavior or business results measurably improve.

A system with many features "promoted to build" may still deliver **zero usable value** if capabilities remain disconnected or disabled behind flags. Track **end-to-end outcomes**, not just engineering milestones.

## 13. A Realistic Design–Build by Feature Cycle

Suppose the team prioritizes F-01 and F-03 to enable "Continue Learning." One cycle may look like:

| Stage | Activity | Completion Cue |
| --- | --- | --- |
| **Clarify** | Domain expert states access rules, valid positions, lesson states | Developers have clear pass/fail examples |
| **Design** | Feature team reviews model and UI–API–DB interactions | Design reviewed; major risks surfaced |
| **Build small slice** | Implement minimum end-to-end journey | Learners can test valid path in suitable environment |
| **Test and fix** | Unit, integration, permission, and bad-data tests | No mandatory quality conditions failing |
| **Integrate** | CI and shared build verified | Feature introduces no known regressions |
| **Feedback** | Demo/observe with users or business reps | Clear decision to expand, fix, or reprioritize |

These steps **can iterate and overlap**, without waiting for every diagram to be rubber-stamped before testing code. Once F-01 runs, F-03's design sharpens from real feedback.

### What Moves to Subsequent Features?

**Scope extensions**—such as offline sync or cross-course history—can wait for later features. Yet **essentials making the delivered slice safe and correct** must never wait:

- Account-scoped authentication and authorization.
- Checkpoint correctness within supported scope.
- Safe handling of bad data, disconnects, and errors without false success.
- Agreed testing and quality requirements.

That boundary keeps incremental delivery from turning into unreliable releases.

## 14. Managing Dependencies When Features Share the Model

FDD clarifies domain objects well, yet one feature often touches multiple classes, and parallel features can edit the same class or data policy.

### Three Common Dependency Types

| Dependency Type | Example | Risk Mitigation |
| --- | --- | --- |
| **Business** | F-05 completion rate needs F-04 lesson completion rule | Clarify denominator rules and release sequence |
| **Model / technical** | F-01 and F-08 both edit `LearningProgress` | Coordinate class owners, integration tests, clear contracts |
| **Organizational** | Needs domain expert sign-off on access rule before integration | Set early sync cadences; log open questions and decision owners |

### Handling Contention on a Shared Class

If `LearningProgress`'s class owner gets pulled by three feature teams at once, simply "starting more features" slows everyone down. Instead:

1. Watch parallel WIP and wait time on the class owner.
2. Prioritize the feature creating earliest value or testing top risk.
3. Clarify contracts and backward-compatible changes.
4. Spread knowledge via reviews and pairing to reduce single-person reliance.
5. Adjust feature order and capacity before overloading the queue.

This connects FDD with **Kanban's WIP limits and flow management**. Feature-team count means nothing if everyone queues behind one shared bottleneck.

### Must "Class Ownership" Stay Rigid When Adding XP?

No universal rule fits everywhere. **Individual class ownership** clarifies model stewardship; XP's **collective ownership** lets multiple Developers improve code when needed. Combined, teams need a **consistent ownership policy**: who edits, who reviews, how blockers resolve, and what tests guard changes.

Never claim simultaneously "only class owners touch code" and "any Developer edits anything freely" without resolving the policy clash.

## 15. Release Planning by Features Without Confusing It with Engineering Cadence

FDD highlights **designing and building small features**. Yet finishing one feature **does not force** a separate deploy or public release. Depending on context, teams can integrate continuously and release several features together once they form a complete behavior.

### Four Questions for a Release Wave

1. **What do users gain?** A useful capability or just internal layers?
2. **Is quality sufficient?** Are features integrated, tested, secured, and monitored?
3. **What is the support scope?** Feature flag, pilot cohort, or documented limits?
4. **What do we learn post-release?** Are telemetry, errors, and qualitative feedback ready to steer priorities?

### Example Independent Milestones

~~~text
Feature F-01 designed + implemented
         |
         v
Feature F-02 integrated with F-01
         |
         v
Test "Continue Learning" journey + access control
         |
         v
Increment meets quality for safe release
         |
         v
Release to target learner cohort
         |
         v
Observe value and defects; update Features List
~~~

With **feature flags**, code can deploy without exposing unfinished behavior. Always distinguish **integration, deployment, release, and outcome achievement**.

### Testing and Operations Are Never Optional

One small slice can break a large system through bad schema migrations or data leaks. Sound release plans include:

- Checking API and data backward compatibility.
- Ways to catch defects right after release.
- Rollback or roll-forward plans—noting code rollbacks do not always undo data migrations.
- Clear operational and incident owners.
- Honest scope communication without advertising unsupported cases.

## 16. Measuring FDD Progress: Technical Milestones vs. Completion Outcomes

FDD is known for **tracking progress by feature**. Classic texts break feature lifecycles into milestones like:

1. **Domain walkthrough**
2. **Design**
3. **Design inspection**
4. **Code**
5. **Code inspection**
6. **Promote to build**

These are **progress representations from classic FDD texts**; never treat milestone names or fixed percentage weights as mandatory rules for modern teams.

### Example Realistic Status View

| Feature | Domain / Design | Code / Inspection | Integration & Testing | Value Status |
| --- | --- | --- | --- | --- |
| **F-01 Save checkpoint** | Walked through | Implemented | Passed scoped tests | Can persist valid data; needs UX integration |
| **F-02 Show unfinished lesson** | Walked through | In review | Incomplete end-to-end flow | Not Done |
| **F-03 Open lesson at checkpoint** | Designing | Not started | Untested | Not Done |
| **F-08 Prevent concurrent overwrites** | Risk identified | Partial design | Needs technical spike first | Not Done; prioritize if blocking current scope |

Everyone sees engineering progress, yet nobody should declare **"75% of value delivered to users"** just because most milestone boxes are checked. A feature can be 90% coded while missing critical security checks that block safe usage.

### Tie Feature Progress to Outcomes

Distinguish four levels:

- **Technical milestones reached:** shows internal engineering step.
- **Feature Done per quality policy:** concrete capability completed.
- **Feature bundle forming a usable Increment:** end-to-end behavior for value recipients.
- **Outcome:** users actually adopt and benefit from it.

Good reporting keeps all four distinct rather than relabeling technical milestones as business outcomes.

## 17. Combining Flow Metrics with FDD Planning

With dozens of features, **counting in-progress features alone** falls short. Kanban flow metrics expose what delays outcomes.

| Metric | Question | Caution When Using in FDD |
| --- | --- | --- |
| **Throughput** | How many features reach Done per week? | Valid for comparison only with consistent feature size and Done rules |
| **Cycle time** | How long does one feature take from start to Done? | Do not confuse with solo coding hours |
| **Work item age** | Which unfinished features have stayed in workflow too long? | Often flags waits on class owners, domain experts, or integration |
| **WIP** | How many features are started yet unfinished? | High WIP stalls all feature teams simultaneously |
| **Defects / rework** | How much work comes back or breaks post-integration? | Speed achieved by skipping quality gates raises risk |
| **Outcome metrics** | Did customers receive desired value? | Done features do not prove product value |

### Example Interpreting Throughput

Over four weeks, a team finishes features per week: **3, 4, 2, 5**. Four-week total throughput is:

\[
3+4+2+5=14\ \text{features}
\]

Average throughput is:

\[
\frac{14}{4}=3{,}5\ \text{features/week}
\]

With 14 features left, dividing 14 / 3.5 gives a **rough four-week estimate**, **not a guaranteed completion probability**. It breaks if remaining features are harder, depend on new APIs, lose capacity, or grow in scope.

### Responsible Metric Habits

1. Define **start point, finish point, and Done criteria** for a feature.
2. Inspect time distributions, not averages alone.
3. Separate wildly different feature types if data is heterogeneous.
4. Watch blocked time and work item age to clear jams before it is too late.
5. Update forecasts when model, scope, team, or capacity shifts.
6. Never use feature or ticket counts to rank individual productivity.

**Numbers above merely illustrate arithmetic**, not empirical claims about FDD throughput.

## 18. End-to-End Example: Applying FDD's Five Activities to "Continue Learning"

This is a **hypothetical case study** tying together all parts of the lesson.

### 18.1. Context

A platform hosts multi-lesson courses with videos and quizzes. Learners complain about wasting time finding where they stopped. Product wants faster resumption without knowing yet how high cross-device demand is. Key constraints: **never leak progress across accounts and never allow access to expired courses**.

### 18.2. Activity 1 — Develop an Overall Model

Domain experts and Developers examine **Learner, Enrollment, Course, Lesson, LearningProgress** and rules:

- One learner can hold multiple enrollments.
- Progress binds to the right lesson and learner/enrollment context.
- Only authorized learners access corresponding content.
- Completed lessons behave differently from in-progress ones.
- Checkpoint selection across multiple concurrent sessions must be clarified.

Output is a **just-enough domain picture** plus open questions—not a frozen schema.

### 18.3. Activity 2 — Build a Features List

The team groups feature sets:

- **Progress tracking:** save checkpoint, read checkpoint, show unfinished lesson.
- **Learning navigation:** open valid lesson, handle completed lesson.
- **Access control:** guard content and progress reads.
- **Cross-device:** cross-device fetch and concurrent update safety.

Each feature states an **outcome**, never splitting into "table – API – UI."

### 18.4. Activity 3 — Plan by Feature

Product prioritizes the **same-device online "Continue Learning" flow** to validate the problem. Developers insist on validating permissions and data consistency immediately. The team selects a small bundle forming the complete flow and marks multi-device sync as high-risk future scope needing early investigation.

### 18.5. Activity 4 — Design by Feature

The feature team walks through:

> "Logged-in learner with valid course access and valid checkpoint → clicks Continue Learning → opens right lesson at right position."

They pinpoint where permissions check, how checkpoints load, and behavior when none exist. Domain experts review the design; flaws spotted in the model get corrected before heavy investment.

### 18.6. Activity 5 — Build by Feature

Developers implement an end-to-end slice, test, review code, and integrate frequently. Testing uncovers checkpoint overwrites when two browser tabs stay open. The team **does not postpone fixing it until "multi-device sync"** since it corrupts promised behavior now. They add tests, safeguard persistence, and clarify experiment scope.

### 18.7. Release and Feedback

Once the Increment meets quality, the team enables it for target learners and monitors:

- Do learners find the button and resume the right lesson?
- How does time-to-resume change?
- Are there lost checkpoints or permission leaks?
- Do device-switching users genuinely need fuller support?

The Product Owner / value owner uses this evidence with Developers to **update the Features List and Plan by Feature**. If data reveals quizzes lack video-style timestamps, the team updates the model and rules rather than blindly sticking to old sequence plans.

## 19. FDD and Early Feedback: Strengths and Limits

FDD shines in complex domains, yet having a "features list" does not equal "validated value."

### Potential Strengths

| Strength | Practical Value |
| --- | --- |
| **Domain model aids communication** | Rule-heavy domains share common terminology, cutting business–tech gaps |
| **Structured features list** | Clarifies small capabilities and relationships |
| **Design/Build by Feature cycles** | Shrinks batch sizes for incremental integration and checks |
| **Concrete technical accountability** | Large groups know who stewards which classes and feature sets |
| **Clear milestones** | Exposes which features sit in design, review, or integration |

### Cautions

| Risk | Potential Consequence | Mitigation |
| --- | --- | --- |
| **Over-modeling before delivery** | Late user feedback; unvalidated model | Cap initial modeling; test small slices early |
| **Frozen features list** | Plan drifts from real needs | Feed learnings back into list and priority order |
| **Excessive class ownership** | Single-person bottlenecks and knowledge silos | Reviews, pairing, shared learning, explicit ownership policies |
| **Counting milestones instead of value** | "Nearly 100%" reports while users have nothing usable | Track Increments, releases, and outcomes separately |
| **Missing customer representation** | Code matches technical model yet misses user needs | Keep regular access to domain experts and users |
| **Features shrunk into pure tasks** | Inflated throughput without business outcomes | Ensure every feature delivers verifiable behavior/outcome |

**FDD does not automatically guarantee rapid market learning.** Staying adaptive requires **releasing usable slices, observing users, and reprioritizing from evidence**.

## 20. Comparing FDD with Scrum, Kanban, and XP

These approaches have distinct emphases; they can complement without being equated:

| Aspect | **FDD** | **Scrum** | **Kanban** | **XP** |
| --- | --- | --- | --- | --- |
| **Signature work unit** | Small domain-grounded business feature | Product Backlog Items selected toward Sprint Goal | Work items flowing through Definition of Workflow | User stories / small capabilities + engineering practices |
| **Work cadence** | Design/Build per feature; scheduled by feature batch | Fixed Sprint timebox, max one month | Continuous flow, capacity-driven pull | Short planning and technical feedback loops, small releases |
| **Planning** | Plan by Feature after modeling and Features List | Sprint Planning: Why–What–How | Replenishment, pull/WIP policies, flow governance | Planning Game, close business–tech collaboration |
| **Feedback** | Design, code, integration checks per feature; add user feedback | Daily Scrum, Sprint Review, Retrospective, within-Sprint checks | WIP, cycle time, age, throughput, SLE, feedback loops | TDD, CI, pair programming, small releases, close customer |
| **Technical ownership** | Chief programmer, feature teams, class owners in classic FDD | Self-managing Developers; Scrum Guide sets no class owners | No fixed technical roles | Emphasizes collaboration and collective code ownership |
| **Common misuse** | Modeling and milestones become the goal | Sprints turn into fixed ticket lists | Board without policies or flow management | "Ship fast" while dropping engineering discipline |

### When a Scrum Team Learns from FDD

A Scrum Team can use:

- **Lightweight domain models** to clarify complex Product Backlog rules.
- **Feature sets** to organize PBIs by business capability.
- **Design/Build by Feature** as Developers' internal engineering workflow within a Sprint.
- **Feature-level model reviews and tests** to strengthen consistency.

Yet the Scrum Team preserves **Product Goal, Sprint Goal, Sprint Backlog, Increment, and Definition of Done**, plus Scrum accountabilities—never letting a chief programmer replace the Product Owner on priority decisions.

### When a Kanban Team Applies FDD

A team can define **features** as work items and apply **Definition of Workflow, WIP limits, and flow metrics** to cap active features, watch age, and fix design–review–integration jams.

You do not need Sprints or fixed two-week plans to apply FDD. **FDD does not replace flow management**; it provides feature structure and build organization.

### When Combining with XP

TDD, CI, refactoring, pair programming, and acceptance tests accelerate **Build by Feature** safely—provided the team resolves tensions between **class ownership** and Developer autonomy.

## 21. When to Choose FDD: A Decision Framework

FDD is worth considering when:

- The domain contains **rich entities, rules, and interactions** requiring shared language.
- The product breaks down into **small, valuable capabilities** integrated progressively.
- Domain experts and technical capacity support frequent design, code, and integration reviews.
- The organization wants progress visibility by small capabilities rather than department silos.
- Multiple groups coordinate around a shared model with clear ownership policies.

FDD may not be the top first choice if:

- The product is a tiny prototype with simple rules needing immediate demand validation.
- Domain experts are unavailable, leaving features lists built on guesses.
- Most work is unpredictable operations/interrupts lacking stable small features; Kanban makes a stronger primary workflow.
- A small team finds separate chief programmer/class owner titles pure overhead.
- The organization tends to **freeze models and plans**, turning FDD into waterfall phases.

### Diagnostic Questions Before Choosing

1. Is the team's biggest problem **domain confusion**, **unclear priority**, **slow integration**, **high WIP**, or **missing user feedback**?
2. Can work split into small features whose **outcome customers recognize**?
3. Are domain experts close enough to clarify rules and test assumptions?
4. Which roles and ownership rules **genuinely cut dependencies** rather than adding bottlenecks?
5. Can the team test, integrate, release, and measure outcomes to learn from features?
6. Is there a path to **update the Features List** when reality diverges from forecasts?

**Choose an approach for the problem it solves, not for its acronym or tidy diagram.**

## 22. Common Anti-Patterns in FDD

### 22.1. Renaming Every Task a Feature

"Create repository," "write DTO," "add DB column" are necessary engineering chores, yet standalone they rarely deliver business outcomes. Group tasks under features with clear behaviors and acceptance tests.

### 22.2. Demanding a Perfect Overall Model Before Writing Code

Trying to solve three years of future rules and entities blocks real-system feedback. Build a **just-enough** model, test a small slice, and update from evidence.

### 22.3. Locking the Features List After Approval

If users do not need a previously predicted feature, building it anyway destroys adaptability. Allow **reordering, splitting, merging, adding, or dropping features** with clear rationale.

### 22.4. Forcing Every Feature to Finish in Exactly Two Weeks

Two weeks is a historical heuristic for **target sizing**, not permission to declare Done before testing. If too big, slice meaningfully and address risk; never lower quality bars.

### 22.5. Delivering Only Technical Layers

Splitting a feature into database wave, API wave, and UI wave without a runnable user path delays product feedback. Drive an **end-to-end** slice to Done.

### 22.6. Treating the Chief Programmer as Sole Decision-Maker

Technical leadership never replaces customer feedback, Developer collaboration, or value governance. Avoid "one person assigns tasks while everyone else obeys."

### 22.7. Treating Class Owners as Sole Permitted Editors or Knowers

Overly strict ownership breeds queues and knowledge silos. Reviews, pairing, lean docs, and backups lower risk.

### 22.8. Equating Milestone % with Value Delivered %

Passing design/inspection without integration testing proves nothing works. Report **technical milestones, feature Done, releases, and outcomes** separately.

### 22.9. Running Many Features Simultaneously to Keep Everyone Busy

High WIP queues features behind class owners and testers, inflating cycle time. Finish active work before pulling more.

### 22.10. Pushing Testing and Integration to Cycle End

Isolated layers merged late expose domain and API bugs too late. CI, automated tests, reviews, and frequent integration contain risk.

### 22.11. Expanding Features Before Mandatory Safety Works

Access control and data integrity are never "advanced features for later" once real data is exposed. Mandatory safeguards belong in the very first slice.

### 22.12. Ranking Individuals by Closed Feature Counts

Done feature counts vary with size, risk, collaboration, and slicing. Individual quotas incentivize trivial splitting, dodging hard work, and hiding bugs. Use metrics to **improve the system**, never as context-free targets.

### 22.13. Assuming Integrated Means Customer Value Created

Code in production behind a flag serves nobody yet; live UI solving no problem fails too. Track real releases and user feedback.

### 22.14. Copying Every Classic FDD Role into a Small Team

A five-person team rarely needs specialized titles to run a features list and design/build by feature. Keep **clear accountability, low coordination cost, and fast feedback**.

## 23. Practice Workshop: From Need to Features and Plan

This is a **60–90 minute simulation exercise** for Agile learners, not a mandatory FDD workshop duration.

| Step | Reference Duration | Activity | Output |
| --- | --- | --- | --- |
| **1. Clarify goal** | 10 min | Identify users, problem, desired outcome | One-sentence value goal |
| **2. Domain walkthrough** | 15 min | Sketch domain objects and core rules | Simple domain model and open questions |
| **3. Build Features List** | 15–20 min | Split major feature set → feature set → features | Outcome-oriented small features list |
| **4. Plan by Feature** | 10–15 min | Sequence by value, risk, dependencies, capacity | Prioritized batch with justified order |
| **5. Design by Feature** | 10–15 min | Pick 1–2 features; sketch interactions and edge cases | Just-enough design, risks to verify |
| **6. Build/release plan** | 10–15 min | Define tests, reviews, CI, Done, feedback path | Safe build and slice-delivery plan |

### Workshop Scenario

> "A training center wants learners to enroll in courses, track completion percentage, and earn a certificate once criteria are met."

Start with **Learner, Course, Enrollment, Lesson, CompletionRule, Certificate**. Write zero code before aligning on foundational rules:

- Which enrollment grants study access?
- When does a lesson count as completed?
- Are prerequisites, quiz scores, and time limits enforced?
- When is a certificate issued, and can it be revoked?
- Which personal data must be protected?

Then sketch a list:

~~~text
Major feature set: Course Completion Management
  Feature set: Lesson Completion Evaluation
    - Determine completion status of a lesson by lesson type
    - Aggregate qualifying lessons within a course
  Feature set: Certificate Issuance
    - Verify learner satisfies certificate eligibility rules
    - Issue certificate for an eligible learner
    - Display certificate only to the rightful account owner
~~~

**Closing workshop questions:** Which feature can be built first for small yet real value? If "Certificate Issuance" cannot be tested while completion rules remain fuzzy, what should be clarified or built first? Which security rules apply from day one?

## 24. Self-Check Exercises and Hints

### Exercise A — Identifying the Five Activities

Classify each description:

1. "Business experts and Developers determine how Enrollment relates to Course and Learner."
2. "The team writes 'Calculate course completion rate' instead of 'Build progress system'."
3. "The team sequences priority features by value, dependencies, and class-owner capacity."
4. "The feature team draws a sequence diagram and runs a design inspection."
5. "Developers implement, unit test, review, and integrate into the shared build."

**Hint:** (1) Develop an Overall Model; (2) Build a Features List; (3) Plan by Feature; (4) Design by Feature; (5) Build by Feature.

### Exercise B — Feature or Technical Task?

Classify:

| Item | Proposal |
| --- | --- |
| A | "Create progress table and database migration." |
| B | "Display in-progress lesson on course page for eligible learners." |
| C | "Deny access to expired content." |
| D | "Refactor variable names in progress module." |
| E | "Calculate completion percentage from qualifying lessons." |
| F | "Rebuild the entire online learning platform." |

**Hint:** B, C, E can be features with business outcomes; A, D are mainly technical tasks; F is an oversized need requiring breakdown. Technical work still matters and may belong on a backlog, yet lacks standalone client value.

### Exercise C — Building a Features List for Checkout

Large need:

> "Customers can apply promo codes at checkout and the system always calculates the correct total."

Tasks:

1. Identify at least **four domain concepts** such as Customer, Cart, Promotion, Order.
2. Create one **major feature set**, two **feature sets**, and at least **five features**.
3. Split by **code type, eligibility rules, and pricing risks**.
4. Identify which rules are **mandatory from release one**.
5. Pick the first 2–3 features combining into a safe checkout slice.

**Note:** Never "defer" preventing negative totals or invalid discounts if release one can trigger them. Broad features may split, yet every released piece must calculate totals accurately.

### Exercise D — Planning Around Class-Owner Dependencies

Three features all modify `Enrollment`, yet only one person knows it well—and also carries incident on-call duties.

1. What happens if all three features start simultaneously?
2. How can they be sequenced by value and risk?
3. Should reviews/pair programming spread knowledge?
4. Should ownership policy change?
5. What do you measure to confirm the bottleneck eased?

**Hint:** WIP, wait time, work item age, and cycle time help. Never use total active coders as the sole gauge of feature delivery capacity.

### Exercise E — Reading Progress Accurately

A feature finished model walkthrough, design, design inspection, and coding, yet lacks code inspection, integration testing, and promote to build.

1. Can it be marked Done?
2. Can it release to users?
3. How should engineering progress be reported?
4. If business wants a demo, what can be shown without misleading them?

**Hint:** Never equate "most technical steps done" with Done. Report transparently what exists and what risks remain; never claim a usable Increment until mandatory conditions pass.

### Exercise F — Comparing FDD, Scrum, Kanban, and XP

A 14-Developer team works in a complex domain using Scrum with two-week Sprints. PBIs stall over unclear rules and overlapping edits on data classes.

Propose **two FDD practices** complementing Scrum without replacing the Sprint Goal, **one Kanban practice** to expose bottlenecks, and **one XP practice** to lower technical risk.

**Hint:** Example-updated domain models, grouping features by touched classes, WIP/work item age, and CI/TDD fit well. Clarify coordination ownership and evidence proving improvement.

## 25. Responsible FDD Practice Checklist

- [ ] Users/value recipients and **product problems** identified, not just technical modules.
- [ ] Domain experts and Developers share a **just-enough domain model**, never frozen permanently.
- [ ] Terms, entities, and rules backed by concrete examples.
- [ ] Features list structured as **major feature set → feature set → feature** when helpful.
- [ ] Every feature expresses a **clear business action/outcome**, not merely a file, API, or table name.
- [ ] Features are small enough to design, build, test, and integrate quickly within real capacity.
- [ ] "Two-week" heuristic is never abused to skip tests or fake Done.
- [ ] Feature plans reflect **value, risk, dependencies, capacity, and quality bounds**.
- [ ] Sequencing adapts when user or technical feedback alters assumptions.
- [ ] Chief programmer, class owners, domain experts, and Developers understand accountabilities without creating silos.
- [ ] Feature teams include everyone needed to design and build an end-to-end outcome.
- [ ] Design by Feature covers walkthroughs, design checks, and edge cases.
- [ ] Build by Feature includes code review/inspection, testing, integration, and verified completion criteria.
- [ ] Permissions, data integrity, correctness, and mandatory rules are protected from the very first slice.
- [ ] Team distinguishes **technical milestones, feature Done, Increment, release, and outcome**.
- [ ] If tracking throughput/cycle time, work items and Done follow consistent definitions.
- [ ] Team avoids pulling parallel features while class owners or testing are backed up.
- [ ] Mechanisms exist to reach value recipients and measure post-release feedback.
- [ ] Borrowed Scrum/Kanban/XP practices align without conflicting accountabilities or ownership.
- [ ] Team can point to **at least one decision changed by new evidence** and its resulting improvement.

## 26. Further Reading and Summary

- Peter Coad, Eric Lefebvre, and Jeff De Luca, *Java Modeling in Color with UML: Enterprise Components and Process* (1999): domain modeling ideas and FDD foundations.
- Stephen R. Palmer and John M. Felsing, *A Practical Guide to Feature-Driven Development* (2002): five processes, features lists, roles, designing and building by feature.
- [Agile Manifesto](https://agilemanifesto.org/): values and principles on frequent software delivery, collaboration, and adaptation.
- [The Scrum Guide](https://scrumguides.org/): Product Backlog, Sprint Goal, Sprint Backlog, Increment, and Definition of Done when pairing FDD techniques with Scrum.
- [The Kanban Guide](https://kanbanguides.org/): workflow, WIP, throughput, cycle time, work item age, and Service Level Expectation.
- Kent Beck and Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd ed. (2004): test-first, refactoring, CI, pair programming, and safe code change.
- Jeff Patton, *User Story Mapping* (2014): using user journeys to spot valuable release slices.

**Key point to remember:** FDD is not simply writing a feature list. It connects a **domain model** with a **list of small client-valued features**, then **plans, designs, and builds feature by feature** with continuous verification and integration. This works well when organizations must tame complex domains and coordinate many capabilities—provided they avoid over-modeling, frozen features lists, and milestone reporting detached from real value. Only when features yield **usable software at proper quality, real user feedback, and evidence-updated plans** does FDD fulfill adaptive Agile principles.
