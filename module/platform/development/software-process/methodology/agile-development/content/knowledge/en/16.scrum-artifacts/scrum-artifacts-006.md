# Building Multiple Increments With Integration Capability in a Single Sprint

## Learning Objectives

After this lesson, you can:

1. Explain what an **Increment** is in Scrum, why **a single Sprint can create multiple Increments**, and the conditions for each Increment to be considered complete.
2. Distinguish **Product Backlog Item, task, commit, build, Increment, deployment, and release**; avoid confusing code pushes with valuable Increments.
3. Break down a product objective into **end-to-end functional slices** that can be integrated, used, and verified incrementally.
4. Apply **Definition of Done, automated testing, continuous integration, dependency management, contract testing, and safe deployment strategies** to ensure new Increments work alongside prior Increments.
5. Design a Sprint with multiple feedback opportunities while preserving the **Sprint Goal**, keeping quality status transparent, and avoiding turning Sprint Review into a mandatory release gate.

## 1. Foundational Mindset: An Increment Is a Usable Step Forward

In Scrum, an **Increment** is a concrete stepping stone toward the **Product Goal**. Each Increment is additive to all prior Increments; parts must be **thoroughly verified to ensure all Increments work together**. In order to provide value, the Increment must be **usable**.

A Sprint is not limited to **exactly one Increment**. A team can create **multiple Increments within a Sprint**, provided each part is integrated, meets quality standards, and does not degrade the usability of the existing product.

> **Key point:** Creating multiple Increments does not mean increasing task splits or "done" reports. It means producing multiple **genuinely completed** stepping stones that can be verified in an integrated system and contribute toward the product goal.

### Opening Example

A Scrum Team develops an online learning platform with the goal of helping learners **resume a paused lesson**:

- **Increment A:** Logged-in learners see and open their most recent lesson from the home page, within the current device and data scope.
- **Increment B:** This capability expands so learners can access confirmed progress when logging in on another device.
- **Increment C:** Learners receive clear status information when progress saving has not been confirmed and can retry under agreed rules.

These are three **incremental value slices** that can be built within the same Sprint. Yet there is a mandatory condition: **A must have access control, data integrity, and safe error handling secured right upon completion**; the team must not wait until C to fix a risk of exposing data or showing false success. B and C must work alongside A, rather than only demoing separately on isolated code branches.

### Why Does This Approach Fit Agile?

Adaptive product development relies on **early feedback, incremental delivery, and continuous improvement**. Having a usable piece of functionality early lets the team verify behavior, uncover integration risks, and reorder the Product Backlog based on fresh insights.

However, **more Increments is not automatically better**. Volume only matters when each Increment delivers a clear step forward without adding unnecessary coordination or testing overhead.

## 2. Distinguishing an Increment From Things Easily Confused With It

| Term | What Is It? | Is It Automatically an Increment? |
| --- | --- | --- |
| **Product Backlog Item (PBI)** | An ordered item in the Product Backlog describing work needed to improve the product. | **No.** A PBI only becomes part of an Increment when completed per the DoD. |
| **Technical task** | An implementation step such as creating a database table, editing an API, designing UI, or writing tests. | **No.** Finishing one technical layer alone rarely creates a usable product step forward. |
| **Commit or pull request** | A source-code change saved or proposed for merging into a shared branch. | **No.** Code may be unintegrated, untested, or unusable. |
| **Green build** | A build passing configured checks. | **Not necessarily.** The pipeline may lack critical tests, or the build adds no new user value. |
| **Increment** | A concrete stepping stone added to the product, working with prior parts, usable, and meeting the DoD. | **Yes**, when all those conditions hold. |
| **Deployment** | Placing a software version onto an environment such as staging or production. | **Not identical.** Deployment may just be a technical operation without adding a new Increment. |
| **Release** | Making a capability or version available to users/stakeholders per release policy. | **Not identical.** An Increment can be released before Sprint Review; multiple Increments can accumulate before one release. |

### Three Inspection Questions

When hearing "we have a new Increment," ask:

1. **What useful or more reliable thing can the product do now?**
2. **Does the new part work alongside existing product parts and satisfy the Definition of Done?**
3. **Is there verification evidence in a suitable integrated environment, or does it only run on a local machine?**

Creating an API with no user flow, no integration, and no verification against the DoD is not automatically an Increment. Conversely, a change fixing a critical defect or improving operability can be a valuable step forward even without adding a UI button, provided it is truly complete and aligned with product goals.

## 3. Relationship Between Product Goal, Sprint Goal, Increment, and DoD

Scrum defines three artifacts, each with one commitment:

| Artifact | Commitment | Role for Multiple Increments |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Shows the longer-term direction to which stepping stones must contribute. |
| **Sprint Backlog** | **Sprint Goal** | Gives the team one shared objective for selecting and adapting Sprint work. |
| **Increment** | **Definition of Done** | Creates a unified standard to know which product parts are genuinely complete. |

A Sprint can produce multiple Increments yet **still has one Sprint Goal**. Those Increments do not need to be identical features; they should transparently contribute toward the Sprint objective or required obligations.

~~~mermaid
flowchart TD
    PG["Product Goal: learners resume learning reliably"] --> PB["Product Backlog: opportunities, defects, improvements"]
    PB --> SP["Sprint Planning: establish one Sprint Goal"]
    SP --> SB["Sprint Backlog: Goal + selected items + plan"]
    SB --> A["Increment A: open most recent lesson"]
    A --> B["Increment B: resume on another device"]
    B --> C["Increment C: save/restore status support"]
    DOD["Definition of Done"] --> A
    DOD --> B
    DOD --> C
    A --> QA["System-wide integration and verification"]
    B --> QA
    C --> QA
    QA --> FB["Feedback and outcome inspection"]
    FB --> PB
~~~

The diagram illustrates one way of building, **not a rule that A, B, and C must develop strictly sequentially** or that each Increment needs its own Sprint Planning. Teams can collaborate and integrate multiple changes frequently, as long as completion status and compatibility with the existing product remain verified.

### Quality Commitments Cannot Be Deferred to Sprint End

If Increment A only runs when authorization checks are turned off, A does not meet required quality and **cannot be called a Done Increment**. There is no "temporary DoD" for early Sprint work and a "real DoD" for Sprint end to hide flaws.

The DoD describes the state of the Increment when it meets required quality measures. If the organization has a DoD standard, the Scrum Team must adhere to it as a minimum; otherwise, the Scrum Team defines an appropriate DoD. If multiple Scrum Teams work on one product, they must **mutually define and comply with one DoD**.

## 4. Multiple Increments Do Not Mean Multiple Releases

In Scrum, **multiple Increments may be created within a Sprint**. The sum of Increments is the basis for inspecting outcomes at the **Sprint Review**. An Increment may also **be delivered to stakeholders before the Sprint ends**. The Sprint Review **is not a mandatory gate** for releasing value.

### Valid Scenarios

| Situation | Can This Happen? | Conditions |
| --- | --- | --- |
| Create three Increments in a Sprint, release all three at Sprint end | Yes | Each Increment meets DoD and works with prior parts; release follows product policy. |
| Create Increment A and deliver to pilot users before Sprint Review | Yes | Meets DoD, proper authorization and release conditions exist; legal/operational requirements met. |
| Deploy twice without adding product capability or a DoD-compliant step | Yes | Those may simply be deployment activities, not necessarily two Increments. |
| Complete five tasks without a usable integrated flow | Possible to have Done tasks | Insufficient evidence to call it an Increment if DoD or usability is unmet. |
| Merge a new branch even though it breaks existing functionality | Does not meet Increment standard | Must fix defects and verify the system works with prior parts. |
| Have an Increment meeting DoD yet hold release for business timing | Yes | Keep difference between "usable increment" and "released" transparent; watch backlog inventory risk. |

**Increment does not mean every change must automatically go to production.** Scrum addresses product state and value inspection; release decisions may also face operational, compliance, contractual, or business-timing obligations.

### Feature Flags Help Yet Do Not Replace DoD

A team can integrate code for a new capability behind a **feature flag** to lower gradual-rollout risk. However:

- Both enabled and disabled configurations need appropriate testing.
- If users are permitted to use the new part, it must meet applicable quality standards.
- Unusable code cannot be called a completed Increment **merely because it sits on the main branch behind a feature flag**.
- Someone must manage flag lifecycles to avoid accumulating conditional branches and long-term configuration debt.

## 5. Splitting Work Into End-to-End Value Slices

To achieve multiple Increments in one Sprint, the team must choose scopes that can be **completed end-to-end** instead of waiting for each specialty to finish a technical layer.

### Splitting by Technical Layer vs. by Value

| Layer-Based Split | Common Problems | End-to-End Value Slice |
| --- | --- | --- |
| Week 1 finishes database; next week API; Sprint end builds UI | User behavior cannot be verified until very late; integration contract bugs appear right at the deadline | First build reading and opening **one valid lesson** from UI through API to data, with needed tests |
| All backend pieces marked "Done" while UI and access control do not work | Increment status lacks transparency | Item is Done when target users/business flows have verified usable capability |
| Sub-teams optimize separate layer metrics | Handovers, waiting, and rework increase | Cross-functional Developers collaborate to finish one slice before starting too many others |

A **value slice** can be small yet must be real:

- A defined user group can perform a meaningful action.
- Relevant UI, data, business logic, security, and tests are integrated.
- Existing working product flows do not break.
- Outcomes can be demonstrated and feedback gathered, even from a suitable pilot user group.

A task to "create an endpoint" can certainly be necessary, yet it is **work inside a slice**, not automatically an Increment by itself.

### Practical Slicing Strategies

1. **By use case:** User opens a saved lesson; later opens a lesson from another device.
2. **By user role:** Individual learners first; later administrators view related reports, if the two flows carry independent value and authorization.
3. **By business variant:** One valid course or lesson type first; later expand to additional data types.
4. **By risk level:** Build safe duplicate-request handling before expanding into offline sync.
5. **By operability:** Add useful alerting and error controls to an existing flow as a verified quality step forward.

Never slice by **pushing dangerous parts into a later Increment**. For example, if the first Increment reads progress, identity and access checks must be verified right from the start.

## 6. Definition of Done: Shared Standard for Every Increment

The **Definition of Done** clarifies the conditions an Increment must satisfy to be considered complete. Criteria vary by product, yet must never "flex downward" based on whether the team feels pressed for time.

### Example DoD for an Online Learning Platform

| Condition Group | Suitable Evidence | Notes |
| --- | --- | --- |
| **Business behavior** | PBI acceptance criteria verified through key examples | Acceptance criteria are story-specific and do not replace the shared DoD. |
| **Integration** | Changes merged with source code and related components; build and integration tests pass | Not merely running on a local machine or isolated branch. |
| **Regression testing** | Appropriate tests confirm prior behavior still works | Choose test layers by risk rather than forcing everything through UI E2E. |
| **Data and security** | Access permissions, integrity, and sensitive data handling checked within impact scope | Never skip mandatory conditions to maintain pace. |
| **Operability** | Configuration, logs/metrics, monitoring, deployment, and recovery prepared as needed | Depth depends on impact and environment. |
| **Engineering standards** | Required reviews, pipeline checks, code quality, and organizational rules met | Checks must be meaningful, not rubber-stamp checkboxes. |
| **Docs and obligations** | Support info, API changes, migrations, or required records updated where relevant | Correctness and compliance must accompany every release step. |

This is an **illustrative DoD**, not a mandatory Scrum Guide list for every team.

### Acceptance Criteria Differ From DoD

User story:

> **As** a logged-in learner, **I want** to open my most recent lesson from the home page **so that** I can resume learning without searching.

**Story-specific acceptance criteria:**

- When valid progress exists, the button opens the exact most recent lesson.
- When no progress exists, no fake lesson is shown.
- Account B never sees Account A's private progress data.

**Shared DoD:** Changes are integrated, appropriately tested, do not break existing functionality, and satisfy product security and quality standards.

A story is considered complete only when both **specific behavior** and **shared quality** are met.

## 7. Integration Capability: What Lets Multiple Increments Coexist

If Increments A and B run separately yet fail to work together, the team does not yet have two true product stepping stones. The core requirement is **continuous integration capability**.

### Seven Practical Capabilities

1. **Controlled shared codebase:** Avoid keeping branches separate for too long, which delays discovering conflicts or API mismatches.
2. **Reproducible builds:** Changes build in a consistent environment without relying on hidden machine-specific configurations.
3. **Continuous Integration (CI):** Integrate changes frequently and run automated checks to catch defects early.
4. **Multi-layer testing:** Verify contracts, business logic, data integration, and critical user journeys.
5. **Backward-compatible data changes:** Design migrations/schemas so old and new components operate safely during transitions.
6. **Observability and incident handling:** Provide signals showing which flow broke, who is impacted, and how to recover.
7. **Cross-functional collaboration:** Developers align on UI, APIs, tests, operations, and permissions before any piece becomes a bottleneck.

**CI does not equal CD**, and a green pipeline does not guarantee zero bugs. CI catches risks encoded in checks; teams still need user testing, security reviews, and domain-specific checks.

### Short Integration Loop

~~~mermaid
flowchart LR
    A["Small slice + acceptance criteria"] --> B["Code and test changes"]
    B --> C["Merge to shared integration branch"]
    C --> D["Build + automated tests"]
    D --> E{"Checks pass?"}
    E -- "No" --> F["Fix or revert to safe state"]
    F --> B
    E -- "Yes" --> G["Verify behavior, permissions, data, and DoD"]
    G --> H{"Meets DoD, usable?"}
    H -- "Not yet" --> B
    H -- "Yes" --> I["Integrated Increment; ready for feedback"]
    I --> A
~~~

**Frequent integration** does not mean "every merge counts as an Increment." Sometimes teams merge small technical steps to keep the main branch healthy; **only a usable product step forward meeting the DoD** counts as a completed Increment.

## 8. Designing APIs, Data, and Migrations for Incremental Development

Multiple Increments often touch components relied upon by existing users or other services. Incompatible changes can cause a new Increment to break prior ones.

### 8.1. Inter-Component Communication Contracts

Example API:

~~~http
GET /api/me/learning-progress/latest
Authorization: Bearer <token>

200 OK
{
  "courseId": "course-x",
  "lessonId": "lesson-4",
  "savedAt": "2026-11-23T08:30:00Z"
}
~~~

This is **illustrative only**: endpoints, tokens, error formats, and how "latest" is defined must fit the real product. Cases to discuss:

- Learner has no latest lesson yet: what status does the API return, and what does the UI show?
- Learner's access to the lesson expired: where is filtering enforced?
- Old and new APIs coexist during rollout: are both sides compatible?
- Will dropping or renaming fields break legacy clients?
- Multiple devices update simultaneously: what is the ordering or versioning rule?

**Contract tests** help detect when API providers and consumers hold conflicting assumptions about data, status codes, or behavior. Failure cases must also be tested rather than trusting HTTP 200 as sole proof of correctness.

### 8.2. Expand – Transition – Contract (Expand/Contract)

When altering a schema already used by existing software, teams can consider this strategy:

1. **Expand:** Add new structures while legacy flows keep working.
2. **Migrate/transition:** Gradually switch data or read/write paths, checking consistency and rollback safety.
3. **Contract:** Remove old structures only after all consumers have migrated with verified evidence and data obligations satisfied.

Example replacing a single-column `lessonId` table with a versioned progress table:

| Step | Action | Verification |
| --- | --- | --- |
| Expand | Add new fields/version without removing legacy read support | Reading latest lesson still works on legacy data. |
| Transition | Shift part of update paths to the new format | Test retries, rollbacks, zero data loss or drift. |
| Contract | Clean up legacy parts after confirming zero remaining dependents | Verify related APIs/clients, data retention, and needed sign-offs. |

If migration is unsafe or rollback is unviable, treat that as a **risk to resolve before calling the Increment complete**, not a task left behind after the Sprint.

## 9. Branching, Integration, and Feature Flag Strategies

A Sprint with multiple Increments suffers when everyone works long-term on isolated branches. **Scrum mandates no specific Git model**, yet strategies should favor early drift detection and integration.

### Common Options

| Practice | Potential Benefits | Risks to Manage |
| --- | --- | --- |
| **Short-lived branches and frequent merges** | Cuts end-of-Sprint merge conflicts, gets CI feedback early | Needs solid tests and reviews to keep the shared branch healthy. |
| **Trunk-based development** | Maintains one shared integration line, enables small frequent releases | Requires discipline to keep main stable and guard incomplete work. |
| **Feature flags** | Decouples code integration from enabling features for users | Requires testing key configurations, access control, and flag cleanup. |
| **Long-lived feature branches** | Can isolate risky experiments in specific contexts | Raises merge conflicts, delays contract bugs and regression checks. |

A change may **be merged yet not ready for use**; the team must keep status transparent and never count merged branches as Increments if they miss the DoD. When using feature flags for staged rollout, inspect **both on/off states and shared data components**.

### When Rollback Is Needed

- Can code be reverted cleanly, or did changes write incompatible data?
- Should flags be turned off, traffic shifted, or data restored?
- Do prior Increments keep running normally after rollback?
- Who decides to roll back and based on which signals?

Rollback is not a cure-all for data corruption. For financial transactions or critical learning progress, teams may need recovery/reconciliation procedures rather than simply redeploying an older binary.

## 10. Layered Testing to Protect Every Increment

As Increment count rises, regression risk grows if each change is tested in isolation. Teams must **test at appropriate layers**, rather than pushing every test case through the UI.

| Test Layer | What Should It Verify? | Example |
| --- | --- | --- |
| **Unit test** | Small, fast, low-dependency rules | Latest-lesson selector filters out expired-access lessons. |
| **Contract test** | Two components agree on API schema and behavior | `lessonId` field and error statuses match contract. |
| **Integration test** | Components, data, and authorization work together | Account A cannot read Account B's progress even via direct API calls. |
| **Key End-to-End (E2E)** | Selected cross-system journeys truly work | Learner logs in, clicks "Resume learning," opens the right lesson. |
| **Exploratory / usability test** | Usability, unexpected edge cases, user goals | Can mobile learners locate the button and understand save status? |
| **Performance / security / resilience** | Quality bounds unprovable via happy paths | Latency under load; network loss handling; authorization and data checks. |

Not every Increment needs **every** manual test suite rerun if risks and pipelines are well designed. Ensure **sufficient evidence to meet the DoD**, combining automated tests and targeted manual checks by impact.

### Example Acceptance Scenarios

~~~gherkin
Feature: Reopen most recent lesson

  Scenario: Learner reopens an accessible lesson
    Given learner A is logged in and has access to course X
    And A's valid most recent lesson is lesson 4 in course X
    When A selects "Resume learning"
    Then the app opens lesson 4 in course X

  Scenario: No progress leakage between two accounts
    Given learner A saved progress in course X
    And learner B logs in on a device previously used by A
    When B opens the home page
    Then B does not see A's private progress
    And B cannot open A's content if B lacks access rights
~~~

These scenarios help verify behavior, yet the system still needs tests enforcing **server-side authorization**; hiding a UI button alone never stops unauthorized access.

### Defining "Green" Within the Right Scope

The team should know which pipeline runs per pull request, which checks run before release, and which manual checks or approvals remain mandatory. "Green CI" is meaningful only if the **test suite is relevant and trustworthy** for the change being made.

## 11. Complete Scenario: Three Increments in One Sprint

### 11.1. Context and Sprint Goal

A Scrum Team chooses a **two-week Sprint**. The Product Goal is helping learners study continuously across multiple devices. Sprint Goal:

> **"Learners can find and reopen their most recent eligible lesson, even after logging in on another device, with saved progress and reliable status feedback."**

Team capacity and API readiness were discussed in Sprint Planning. The following example is **not a universal schedule** for every team; it only illustrates building multiple valuable Increments and verifying integration.

### 11.2. Incremental Plan

| Illustrative Phase | Product Scope | Done Conditions | Benefits & Feedback |
| --- | --- | --- | --- |
| **Increment A — early days** | Logged-in learners see and reopen their exact latest lesson from saved data on the current flow. | Works across UI–API–data, permission checks, safe empty/error states, tests and DoD pass. | Can observe whether learners find the right lesson. |
| **Increment B — mid-Sprint** | Save/read confirmed progress per account to open lessons from another device; handle request retries within agreed scope. | A still works, zero cross-account data mixing, cross-device and regression tests pass, DoD met. | Validates cross-device continuity. |
| **Increment C — later phase** | Add clear save status, controlled retry action, and support telemetry on network loss; never promise saved when unconfirmed. | A and B stay unbroken, safe error handling, observability/recovery and DoD met. | Learners understand progress state; operations gets diagnostic data. |

**Note:** Even in Increments A and B, the system must handle errors at a **safe minimum level**; C enhances status communication and recovery rather than "adding safety only now."

### 11.3. Organizing Integration

The team can structure a verification chain:

~~~text
Product Goal: Continuous learning, reliable progress
  |
Sprint Goal: Reopen exact lesson across devices, clear save status
  |
  +-- Increment A: Open valid latest lesson
  |     - UI + API + data + authorization + regression tests
  |     - Meets DoD; runs alongside existing product
  |
  +-- Increment B: Read/save progress across devices
  |     - API contract tests + retry handling + authorization
  |     - A keeps working; B meets DoD
  |
  +-- Increment C: Save status and retry
        - Network failures, messaging, observability
        - A/B keep working; C meets DoD
~~~

This is **one viable progression**. If testing B reveals synchronization is unsafe within the Sprint, the team must not report B Done or let B break A. Developers stay transparent, seek sensible options, and consult the Product Owner when scope negotiation is needed to protect the Sprint Goal and DoD.

### 11.4. Verification Matrix Example After Increment B

A verification matrix might cover:

| Case | Expected Outcome |
| --- | --- |
| A saves lesson 4 on laptop, logs in on phone | A views and opens lesson 4 per confirmed progress. |
| B uses phone previously used by Account A | B cannot see or read A's private data. |
| Course access expires after saving | Blocks unauthorized content; shows suitable guidance. |
| Two save requests arrive nearly simultaneously | Resolves per agreed conflict/version rule without illegal data loss. |
| Network drops while saving progress | App never shows false success; handles state safely. |
| User has no progress yet | Shows no fake lesson; provides suitable starting guidance. |
| New API update | Increment A flow and legacy product parts still pass relevant checks. |

If a rule such as **progress conflict resolution** is unconfirmed, it must be settled before declaring synchronization complete.

### 11.5. What Is Inspected at Sprint Review?

The Scrum Team can show stakeholders:

- Which of Increments A/B/C met the DoD and work together.
- What was already released versus only ready for release; reasons if they differ.
- Pilot user results, discovered bugs, operational metrics, and remaining uncertainties.
- Impact on the Product Goal and opportunities to prioritize in the Product Backlog.

If Increment A reached users mid-Sprint, that remains valuable input for the Sprint Review. **Review is not a mandatory release gate**, nor does it allow calling undone PBIs Done just to demo them.

## 12. Scrum Events Support a Multi-Increment Cadence

| Event | Inspection Question | Link to Increments |
| --- | --- | --- |
| **Sprint Planning** | Why is this Sprint valuable, which slices do we pick, and how do we integrate? | Define one Sprint Goal; Developers create an adaptable Sprint Backlog. |
| **Daily Scrum** | What genuinely moves closer to the Sprint Goal? What blocks integration or DoD? | Developers prioritize finishing and integrating valuable work, adapting the plan. |
| **Sprint Review** | What do usable Increments reveal? What do users need next? | Inspect the real product and adapt Product Backlog direction. |
| **Sprint Retrospective** | What hinders regularly creating reliable Increments? | Improve coordination, tests, CI, DoD, review flow, and technical skills. |

The Sprint contains all these events and lasts **one month or less**. Having multiple Increments in a Sprint does not require adding formal "mini Sprint Reviews" after every piece; the team gathers feedback as needed while keeping Scrum events purposeful.

### Daily Scrum Focused on Finishing

Example:

> "Increment A met the DoD. Increment B is blocked on concurrent update rules; integration tests just caught data overwriting. Today two Developers will pair to resolve it and rerun regressions; the team holds off starting UI item C to avoid raising WIP. If risk exceeds scope, we'll talk with the Product Owner."

This message beats "I finished 80% of the API" because it shows **integrated value, impediments, and action toward the Sprint Goal**.

### Retrospective Improves Delivery Flow

If every Sprint integrates only on the last day, the team can try:

- Shrinking branch sizes and increasing integration cadence.
- Adding contract tests before wiring new APIs.
- Agreeing on one end-to-end slice as top finishing priority.
- Limiting concurrent work in progress.
- Investing in a faster, more reliable pipeline.

Each improvement should carry a hypothesis, observation method, and review checkpoint; no need to adopt every technique at once.

## 13. When Multiple Scrum Teams Work on One Product

A large product may involve multiple Scrum Teams. If each team uses a different DoD or Increments do not integrate, individual teams reporting "Done" will fail to reflect **one usable product**.

### Points requiring alignment

1. **One Product Goal and Product Backlog for the product**, with one accountable Product Owner per Scrum.
2. **A shared Definition of Done** for the product, meeting organizational standards.
3. Compatible interfaces, data, contract tests, versioning conventions, and integration paths.
4. Clear visibility into dependencies, cross-team defects, quality, and deployability.
5. Shared responsibility for coordinating and clearing impediments before they block value delivery.

### Two-Team Example

Team A builds the progress API; Team B builds the lesson page. If A renames `lessonId` to `itemId` without telling B, both parts may stay "green" locally while the **integrated feature breaks**.

Ways to reduce risk:

- Agree on contracts and change management.
- Run contract tests before merging code.
- Maintain an integration environment or checks verifying A and B work together.
- Declare an Increment complete only when it meets the **shared DoD** and works with prior parts.

Having multiple teams does not mandate a "Scrum of Scrums" or extra fixed ceremonies. The goal is a transparent product and usable Increments.

## 14. Using Data to Evaluate Integration Capability

Counting Increments per Sprint **is not enough** to judge effectiveness. Two teams with different Increment counts may face very different products and risk levels. Combine signals:

| Signal | Potential Insight | Pitfall to Avoid |
| --- | --- | --- |
| **Integration/CI frequency** | Is the team cutting technical feedback delay? | Counting every commit as an Increment. |
| **Lead time from change to verification environment** | How quickly after changing code does the team know it works with the system? | Watching green builds lacking relevant integration tests. |
| **Build/test failure rate and recovery time** | Are the pipeline and defect response stable? | Using metrics to blame individuals, causing people to hide failures. |
| **Work in Progress (WIP)** | Are too many slices started yet unintegrated? | Cutting WIP mechanically while ignoring dependencies. |
| **PBI cycle time** | Is time from start to DoD shrinking or growing? | Comparing wildly different items as if identical. |
| **Escaped defects in production** | Did integration and testing miss major risks? | Counting defects while ignoring severity and user impact. |
| **User feedback and outcomes** | Do Increments help users reach goals better? | Equating release count with product value. |

### Bottleneck Identification Example

A team merges 15 pull requests in a Sprint yet **creates no integrated UI–API flow** for users. "15 merges" does not prove 15 Increments. A better question is:

> "What are those merged changes still missing to form a step meeting the DoD? Dependencies, integration tests, or how slices were cut?"

If items sit in "Waiting for Testing" for days, limiting WIP and finishing one slice before starting another may be worth trying. If API bugs surface late, contract tests and earlier integration may have greater impact.

## 15. Anti-Examples and Remedies

| Mistake | Harm | Correction |
| --- | --- | --- |
| **Counting commits or PRs as Increments** | Numbers rise while the product gains no usable steps | Record only when integrated, usable, and meeting DoD. |
| **Splitting solely by backend/database/frontend** | Isolated parts cannot verify user outcomes | Organize end-to-end slices spanning UI/API/data and tests. |
| **"Increment A skips permissions; B adds them later"** | Deliberately ships risk to users | Uphold quality starting at A; hold release if unsafe. |
| **Each item runs only on private branches** | Integration bugs appear late; merges hurt | Integrate early into shared code per verification policy. |
| **Green pipeline means always safe** | Test suite may miss scope or differ from production | Combine contract, integration, security, and suitable testing. |
| **Feature flag means feature is Done** | Code may be hidden because incomplete or unusable | Separate partial integration, DoD-compliant Increment, and user toggle state. |
| **Waiting for Sprint Review to deliver value** | Feedback delayed unnecessarily | Release Increments early when meeting DoD and release conditions. |
| **Forcing three Increments without useful slices** | Raises coordination and test overhead without value | Pick delivery cadence by need and risk, not counts. |
| **New Increment breaks old flows** | Destroys product's additive nature | Run regression and compatibility tests against prior parts. |
| **Teams apply arbitrary DoDs per team** | No shared bar to judge one product | Mutually define and comply with one DoD across teams on one product. |
| **Reporting task completion % instead of integration state** | Hides technical debt and Sprint-end risk | Keep real Increments, DoD, blockers, and next steps transparent. |
| **Changing scope mid-Sprint while dropping Sprint Goal** | Team loses focus and fails to deliver value | Negotiate scope around the goal; handle new requests per proper authority. |

## 16. Practical Process for Safely Creating Multiple Increments

Teams can follow a lightweight loop for each slice:

### Step 1 — Pick a Small Yet Meaningful User Outcome

Clarify who uses it, the expected change, and value linked to the Product Goal / Sprint Goal. If an item covers too many behavior variants, split it.

### Step 2 — Lock Examples and Quality Boundaries

Agree on acceptance criteria, critical failure/authorization cases, operational conditions, and the DoD. Never defer conditions that leave the first step unsafe.

### Step 3 — Check Contracts and Dependencies Before Heavy Coding

Identify affected components, integration environments, data access rights, other teams' APIs, and migration risks. Run a timeboxed technical spike if uncertainty blocks decisions.

### Step 4 — Make Small Changes and Integrate Frequently

Developers collaborate to code, review, and run CI. Avoid long-lived isolated branches. When integration breaks, prioritize restoring a healthy shared codebase.

### Step 5 — Verify Usability Alongside Prior Increments

Do not run tests only for the new feature. Verify existing flows, data, and component interactions; check acceptance criteria and the DoD.

### Step 6 — Recognize the Increment and Gather Appropriate Feedback

Once the DoD is met, the team has a usable Increment. Depending on policy, it may go to users or a suitable environment before Sprint Review. Be explicit that **completed**, **released**, and **proven long-term outcome** are three distinct states.

### Step 7 — Responsibly Adapt Sprint Backlog and Product Backlog

Developers inspect progress toward the Sprint Goal via Daily Scrum and ongoing conversations; the Product Owner adapts the Product Backlog as new evidence arrives; the Scrum Team improves ways of working at Retrospective.

**Repeat with the next slice** without trading off the DoD. If no safe, feasible path exists within the Sprint, making unfinished work transparent beats forcing a Done label.

## 17. Practice Exercises

### Exercise 1 — Is It an Increment?

A Scrum Team describes five end-of-week results:

1. Endpoint code for reading the latest lesson is merged; no UI integration and no access-control tests yet.
2. Valid lesson-opening flow from home page works across UI–API–data, meets DoD, and stays compatible with prior parts.
3. CI build is green with no product change or new operational capability.
4. A data-loss bug fix passes integration tests, meets DoD, and works with the existing product.
5. A feature demos well on a private branch yet fails integration tests when merged into main.

**Prompt:** Classify which cases qualify as Increments; explain what is missing in the others.

**Hint:** (2) and (4) qualify if genuinely usable steps forward meeting the DoD; the others lack sufficient evidence. Never equate merge, build, or demo with an Increment.

### Exercise 2 — Splitting a Request Into Three Value Slices

Request: "Learners resume on any device, including offline mode, with video-position synchronization."

**Prompt:** Propose at least three integrable, usable slices; for each slice write:

- Target user and received outcome.
- Key acceptance criteria.
- Quality conditions required right in that slice.
- Parts deferred to later slices.

**Hint:** Never defer access control to a later part; supporting every content type offline can wait while verifying demand and licensing.

### Exercise 3 — Designing an Integration Test Matrix

Increment A enables opening the latest lesson; Increment B adds cross-device syncing.

**Prompt:** Write at least six test scenarios verifying **B works with A**. Must include: same account, different accounts, expired access, no progress yet, network failure, and two nearly simultaneous updates.

**Hint:** Each scenario must state data, action, and verifiable result. If conflict rules are undecided, log questions for the Product Owner and Developers to clarify before completing B.

### Exercise 4 — Release Early or Wait for Sprint Review?

On day six of a two-week Sprint, Increment A meets the DoD. Operations confirms it can deploy safely. The Product Owner wants early feedback from a pilot learner group, yet one member argues "Scrum only allows releasing at Sprint Review."

**Prompt:** Explain how Scrum views release timing, conditions to check, and how feedback from A can influence B/C while still protecting the Sprint Goal.

**Hint:** Review is not a release gate. Distinguish Increment status, release decision authority, product obligations, rollback plans, and feedback scope.

### Exercise 5 — Handling Mid-Sprint Integration Breakage

Increment A is Done. While working on B, Developers discover a schema change prevents A from opening lessons. The Product Owner wants to report B as "90% done" to keep progress reports steady.

**Prompt:** State B's true status, product risks, technical actions, and how to report at Daily Scrum. Outline a fix or rollback plan and how to verify A stays unbroken.

**Hint:** B is not an Increment. Protect the integrated product and quality; never use task percentages to excuse breaking existing capabilities.

### Exercise 6 — Two Scrum Teams on One Product

The API Team and UI Team both contribute to the "Resume Learning" flow. The API Team's DoD requires only unit tests; the UI Team requires E2E tests in an integration environment. Both teams report Done, yet combined they open the wrong lesson.

**Prompt:** Propose a shared DoD, an API contract policy, and how to verify the integrated Increment. State who needs to align to stop tossing bugs back and forth.

**Hint:** One product needs a unified DoD. Contract tests, integration tests, and access-control checks may fit; those accountable for product quality and Developers from both teams must collaborate.

### Exercise 7 — Choosing Meaningful Improvement Signals

Over three recent Sprints, a team raised pull requests from 12 to 26, yet integration bugs and testing wait times also rose. There was no clear change in user-received capability.

**Prompt:** Explain why pull request counts do not prove more valuable Increments; propose two workflow signals, two quality signals, and one user outcome to track an improvement experiment.

**Hint:** Track cycle time, WIP, pipeline recovery time, production-escaped defects, and rate of learners reopening the right lesson. Never use metrics to blame individuals.

## 18. Checklist for Inspecting a Multi-Increment Sprint

Before calling a slice a completed Increment, the Scrum Team can ask:

- [ ] Does the slice deliver a **concrete capability or step forward** toward the Product Goal?
- [ ] Does the work align with the Sprint Goal and appear transparently in the plan?
- [ ] Is the new part **usable**, rather than merely a task, commit, or build?
- [ ] Does the new Increment **work alongside all prior Increments** within relevant product scope?
- [ ] Have key acceptance criteria of the slice been verified?
- [ ] Does the change meet the product's **shared Definition of Done**?
- [ ] Are access permissions, data, security, and safety constraints protected?
- [ ] Have CI and appropriate integration/regression checks passed?
- [ ] If migrations or API changes exist, do versions and data stay compatible during transition?
- [ ] Have necessary feature-flag states been checked, without calling unusable code Done?
- [ ] Are suitable error monitoring, incident handling, and recovery/rollback paths ready?
- [ ] Have **Increment meeting DoD**, **deployed**, and **released** been clearly distinguished?
- [ ] Can early feedback be gathered without waiting for Sprint Review if conditions allow?
- [ ] Have the Product Owner and Developers communicated transparently when scope or risks shift?
- [ ] Is resolving integration issues prioritized over starting more unfinished work?
- [ ] Is the team measuring **value and quality**, not merely Increment or pull-request counts?

This checklist supports conversation rather than imposing a Scrum paperwork gate for every change. Mandatory checks come from the DoD and agreed product/organizational standards.

## 19. Key Takeaways

- **An Increment is a concrete, usable stepping stone added to the existing product that meets the Definition of Done.** Commits, merges, builds, or demos are not automatically Increments.
- **One Sprint can create multiple Increments.** They must work together; they can be delivered before Sprint Review when release conditions fit, and Sprint Review is not a mandatory release gate.
- **One Sprint still has one Sprint Goal.** Multiple Increments are steps toward a shared objective, not an excuse to bundle unrelated chores or lower quality.
- **Splitting into end-to-end value slices** creates early evidence. Avoid splitting strictly into database, backend, and frontend layers and waiting until the final day to integrate.
- **CI, contract testing, integration testing, compatible migrations, feature flags, and XP practices** increase safe change capability, yet do not replace value judgment and the DoD.
- **Never defer core risks to a later Increment**: security, access control, data integrity, and mandatory quality must hold in every Increment called Done.
- **Evaluate by real results and integration capability**: usability, DoD compliance, feedback lead time, defects, operability, and user outcomes—not just task/PR/release counts.

When a Scrum Team says "This Sprint we built three Increments," ask: **"Are those three stepping stones genuinely usable, meeting the exact same quality standard, and working smoothly together inside the current product?"**
