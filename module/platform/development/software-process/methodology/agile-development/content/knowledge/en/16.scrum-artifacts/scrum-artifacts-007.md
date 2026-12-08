# Delivering an Increment When Ready Without Waiting for Sprint Review

A Scrum Team developing an online learning platform completes the capability for **learners to answer a quiz question and receive right/wrong feedback** by day four of a two-week Sprint. The feature is integrated with the existing product, verified across critical scenarios, and meets the **Definition of Done (DoD)**.

Yet the whole team says: "We have to wait for Sprint Review late next week for approval before deploying to learners." As a result, usable software sits idle for many extra days simply because the team treats an inspect-and-adapt event as a **release-authorization gate**.

Conversely, other teams claim "Scrum lets us release anytime" and push code lacking access-control checks straight to production. That interpretation is also wrong: **the ability to release early does not mean skipping quality and necessary controls**.

This lesson belongs to the **Scrum Artifacts** chapter of the **AGILE_DEVELOPMENT** module. In Agile software development, early feedback, incremental delivery, and continuous improvement only create value when teams understand **what constitutes a finished Increment**, **when it can be delivered/released**, **who participates in the decision**, and **what Sprint Review still accomplishes after earlier releases**.

After this lesson, you can:

1. Explain the relationships among **Increment**, **Definition of Done**, **Sprint Review**, **deployment**, and **release**.
2. Identify conditions allowing an Increment to be delivered or released **before the Sprint ends**.
3. Separate quality completion from the authority to distribute the product to users.
4. Design small user story slices, integrate frequently, and monitor post-release feedback.
5. Coordinate among Product Owner, Developers, Scrum Master, and operations, security, or legal functions when needed.
6. Avoid turning Sprint Review into a sign-off gate while still using it to inspect results and adapt the Product Backlog.
7. Assess special cases: missing DoD, Done yet unapproved for release, feature flags, staged rollouts, and incident risks.

## 1. Core Principle: Sprint Review Is Not a Release Gate

According to the **2020 Scrum Guide**, an **Increment** is a concrete stepping stone toward the Product Goal. Each Increment is additive to all prior Increments and must be thoroughly verified to ensure they work together. An Increment must be **usable**.

Key points to remember:

- **Multiple Increments may be created within a Sprint.** There is no rule allowing only one Increment at Sprint end.
- An Increment **may be delivered to stakeholders prior to the end of the Sprint**.
- **The Sprint Review is not a mandatory gate to releasing value**; there is no need to wait for that event before providing a suitable Increment to users.
- A Product Backlog Item that does not meet the **Definition of Done** cannot be considered part of an Increment; if needed, it returns to the Product Backlog for future consideration.
- Releasing an Increment before Sprint Review **does not make Sprint Review redundant**. The event still serves to inspect Sprint outcomes and collaborate with stakeholders on next adaptations.

However, "can release before Sprint Review" does not imply "must release every day" or "no conditions are needed for production." Release dates, enabled user cohorts, security steps, legal obligations, and operational readiness depend on the product and organization.

**Accurate statement:** Once an Increment meets the DoD and relevant release conditions are satisfied, the organization **can** deliver it to users prior to Sprint Review; Sprint Review **is not a default approval step**.

## 2. The Three Scrum Artifacts and Related Commitments

To understand Increments, view them within Scrum's whole transparency system.

| Scrum Artifact | Commitment Attached to Artifact | Question Supported |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | What long-term outcome should the product move toward, and which work deserves priority? |
| **Sprint Backlog** | **Sprint Goal** | In the current Sprint, what objective does the team pursue together, and what is the execution plan? |
| **Increment** | **Definition of Done** | Is the new product piece complete per quality standards and usable? |

These three pairs are not mere document titles:

- The **Product Goal** helps the Product Owner and Scrum Team select changes contributing to long-term value.
- The **Sprint Goal** gives short-term direction, helping Developers adapt the Sprint Backlog as new information arises.
- The **Definition of Done** ensures what is called an Increment is **not merely written code**, but product meeting agreed completion standards.

Sprint Review is a **Scrum event**, not a fourth artifact or commitment. It helps the team inspect outcomes and adapt plans, rather than substituting for the Definition of Done.

### Relationships in a Development Cycle

~~~mermaid
flowchart TD
    A["Product Goal"] --> B["Ordered Product Backlog"]
    B --> C["Sprint Goal and Sprint Backlog"]
    C --> D["Developers build small changes, integrate frequently"]
    D --> E{"Meets Definition of Done?"}
    E -->|"No"| F["Not an Increment yet; finish or return to Product Backlog"]
    F --> B
    E -->|"Yes"| G["Usable Increment"]
    G --> H{"Meets contextual release conditions?"}
    H -->|"Yes"| I["Can release now without waiting for Sprint Review"]
    H -->|"No"| J["Keep Increment Done; resolve missing conditions"]
    I --> K["Gather usage and operational feedback"]
    J --> L["Sprint Review: inspect results, learn, adapt"]
    K --> L
    L --> B
~~~

This diagram is a decision model, **not a rigid workflow**. Fixing an incomplete item can continue within the Sprint when time and plan permit; the arrow back to the backlog illustrates when an item remains short of the DoD.

## 3. What an Increment Is—and Is Not

An **Increment** in Scrum is a stepping stone **integrated, verified to work with prior product parts, meeting the DoD, and usable**. An Increment does not have to be huge or a full marketing launch feature.

Example on an online learning platform:

- One Increment adds the ability to **submit a quiz question and get feedback** for logged-in learners.
- The next Increment adds **saving answer results**.
- Another Increment adds **class result reporting** for properly authorized instructors.

Multiple Increments can be created in the same Sprint, provided each part called Done genuinely meets the DoD and remains compatible with existing software.

### 3.1. Things Insufficient to Be Called an Increment

| Artifact / State | Why Might It Still Be Useful? | Why Is It Not Automatically an Increment? |
| --- | --- | --- |
| Clickable UI design prototype | Tests comprehension and navigation. | May lack real product behavior and real integration. |
| Endpoint running on developer's machine | Tests implementation idea. | May lack proper authorization, tests, or product integration. |
| Merged pull request | Advances code integration. | Merging does not automatically prove all DoD conditions passed. |
| Working feature with severe defects | Demonstrates partial feasibility. | Lacks agreed usability and quality standards. |
| List of UI/API/database tasks all closed | Technical parts were performed. | End-user flow may not yet work end-to-end. |
| Deployed build | Software sits on a running environment. | May not meet DoD or be enabled for users. |

Even a small change such as fixing a user-facing bug can contribute to an Increment. What matters is a **standards-compliant product step forward**, not screen counts or story points.

### 3.2. Increments Must Work With Prior Parts

Suppose a new Increment adds authentication to the quiz page. If it breaks login or turns incompatible with existing APIs, the team must resolve integration and DoD issues before calling it a completed Increment.

When multiple Scrum Teams work on **one product**, they need **one shared product Definition of Done** and Increments must work together. Team A cannot declare Done under a weaker standard while Team B depends on integrating an under-verified piece.

### 3.3. Meeting DoD Does Not Mean Market Value Is Proven

The quiz-answering feature can pass tests, security, and integration, yet learners might ignore it or find it unhelpful. The DoD answers **whether the software is built completely to standard**; user feedback helps answer **whether it creates desired value**.

Therefore, releasing early is advantageous: the team gets a chance to learn about value **before investing further** in advanced enhancements.

## 4. Distinguishing Done, Handover, Deployment, and Release

The word "delivery" or "handover" in organizations can mean many things: passing work to QA, handing over to operations, providing a trial build, contractual acceptance, or opening a feature to customers. When discussing Scrum, **name the actual action clearly**.

| State / Action | Substantive Question | Must Wait for Sprint Review? |
| --- | --- | --- |
| **Code complete** | Is primary coding finished? | No, though this is not yet the Increment standard. |
| **Done per DoD** | Is the change integrated, verified, and meeting quality to be usable? | **No.** Reaching DoD does not depend on Sprint Review. |
| **Deliver Done result to stakeholders** | Can stakeholders view/use the Increment under appropriate conditions? | **No.** Can happen before Sprint ends. |
| **Deploy** | Was code/software placed onto a running environment? | **No.** Deploy is a separate technical/operational action. |
| **Release** | Can a user group access the product capability? | **No.** Timing depends on relevant conditions and decisions. |
| **Contractual acceptance (if any)** | Has an authorized party confirmed contractual obligations? | Depends on terms; not inherently Sprint Review. |
| **Sprint Review** | Do Scrum Team and stakeholders inspect Sprint outcomes, progress toward Product Goal, and next direction? | This is a cadence-based Scrum event, **not a release gate**. |

### Feature Flag Example

A team pushes the "Retake quiz" feature to production with its **feature flag turned off**. Status may be:

- **Deployed:** Yes, if code exists in the production environment.
- **Released to learners:** Not yet, if learners cannot use the capability.
- **Done:** Concluded only if the work meets the product's DoD; a feature flag by itself does not make unfinished code Done.
- **Ready for release:** Requires checking tests, access control, monitoring, operations, and relevant obligations before turning on for users.

Never use "deployed" to imply a feature already delivered value, or use a flag to hide unfinished work while claiming completion.

## 5. Definition of Done Is the Foundation for Safe Early Delivery

The **Definition of Done (DoD)** is a formal description of the state of the Increment when it meets the quality measures required for the product.

Under Scrum, if organizational quality standards apply to the product, they form the **minimum required compliance**; if none exist, the Scrum Team must craft an appropriate DoD for the product. Developers are accountable for adhering to the DoD when creating Increments.

The DoD need not look identical across organizations, yet must be explicit enough that "done" never turns into a subjective hunch.

### 5.1. An Illustrative DoD

For quiz features on an online learning platform, a DoD might include:

- Changes are **integrated** with the existing product without breaking core learning flows.
- **Acceptance criteria** of related Product Backlog Items are verified.
- Essential automated tests and relevant integration tests pass.
- Business rules, data, and **access permissions** comply with policy.
- No unresolved critical defects exceed allowed thresholds.
- Error observability or incident diagnostics meet operational needs.
- Configuration/schema changes, support guides, or required documentation are updated if specified by the DoD.
- Mandatory safety, security, and compliance standards are met.

This is a **learning example**, not a DoD copied verbatim for every product. Distinguish DoD conditions from activities needed only for one special release.

### 5.2. Acceptance Criteria Differ From DoD

**Acceptance criteria** describe specific behavioral scenarios of a story. For instance, learners pick an answer and get right/wrong feedback; if time expires, they see a valid status.

**The DoD** describes overall quality, integration, and completion standards for the Increment.

A story can pass its acceptance criteria yet **fail the DoD** because it lacks integration tests, authorization checks, or needed configuration. Conversely, meeting the DoD does not replace checking whether business goals were achieved.

### 5.3. Never Replace DoD With a Signature in Sprint Review

Suppose answer submission returns right/wrong results yet exposes other learners' answers. Having the PO, PM, or customer say "accepted" in a meeting does not erase that risk. That piece **does not meet quality and cannot be considered Done** if required access controls fail.

If a DoD is genuinely flawed, the Scrum Team and organization must improve it per quality policy. Never quietly relax standards for one story to preserve Sprint metrics.

## 6. When Can an Increment Be Released Immediately?

Separate two questions:

1. **Is the Increment Done and usable?** This determines whether it qualifies as the Scrum artifact.
2. **Is it appropriate and permitted to expose that Increment to a specific user group right now?** This is a release decision within product and organizational context.

Meeting the DoD is a **vital prerequisite**, yet does not guarantee all release logistics are ready. For instance, production might be undergoing an incident, a payment partner's maintenance window may be closed, or a contract may prohibit shipping a feature to certain clients yet.

### 6.1. Release Conditions to Review

| Category | Questions to Check | Example |
| --- | --- | --- |
| **Value / scope** | Which users receive what capability, and is timing valuable? | A pilot class can test a short quiz. |
| **DoD and quality** | Is the Increment truly Done, integrated, and working with the current system? | Answer submission and access tests pass. |
| **Security and privacy** | Are learner info, answers, and score visibility protected? | Learners cannot view others' private scores. |
| **Operations** | Are monitoring, support, error handling, and recovery ready? | Track submission errors and handle malformed data. |
| **Data and compatibility** | Are schema changes, migrations, and older client versions safe? | New release preserves prior attempt history. |
| **Rollout scope** | Open to all or pilot cohort, with load and support limits? | Enable for 20 learners in a pilot class first. |
| **Authority and obligations** | Who must decide or be notified per organizational policy? | Release lead aligns with PO and operations. |
| **Feedback measurement** | Are signals ready to check usefulness and errors? | Successful submission rate, learner feedback, production errors. |

Not every product needs a separate release meeting. Conditions can be automated in pipelines and clear policies. What to avoid is **inventing Sprint Review as a default approval gate absent from Scrum**.

### 6.2. DoD and "Release Readiness" Can Overlap Yet Are Not Identical

Some organizations include everything needed for immediate release inside their DoD; others keep release-specific steps (like marketing campaign approval or off-hours config changes) separate. State the boundary clearly so "release not yet allowed" does not mislabel a Done Increment as undone, and "DoD met" does not bypass specific release obligations.

Example:

> "The Increment met the DoD at 14:00 Tuesday. We are holding customer activation because our payment provider is in maintenance; scheduled to reassess release readiness at 09:00 Wednesday."

That message is far more transparent than saying "story isn't done" or "released" when neither is accurate.

## 7. Who Is Accountable and Who Decides on Release?

Scrum defines three **accountabilities** inside the Scrum Team, yet **does not prescribe one title that must approve every release**. Release authority can depend on product structure, operations, legal duties, and organizational policy.

| Participant | Key Contribution | What Not to Infer |
| --- | --- | --- |
| **Product Owner (PO)** | Maximize product value, manage Product Goal and Product Backlog order; provide value context and target cohorts for release choices. | Does not automatically control every technical step or alter the DoD. |
| **Developers** | Create Increments meeting DoD, clarify deployability, testing, technical risks, and operational readiness. | Do not defer every technical implementation detail to the PO. |
| **Scrum Master** | Support Scrum effectiveness, remove impediments, prevent misreading Sprint Review as a release gate. | Not automatically a release manager or sign-off approver. |
| **Operations / SRE, security, legal, support** | Participate in conditions within their expertise and organizational authority. | Should not create redundant, purposeless approval gates. |
| **Project Manager / Release Manager (if any)** | Coordinate schedules, vendors, comms, and release obligations per organizational authority. | Title does not grant authority to mark a non-DoD Increment as Done. |
| **Stakeholders / users** | Provide feedback, evaluate results and release impact. | Do not have to attend Sprint Review before any new value can be enabled. |

Points to clarify in a **working agreement or release policy**:

- Who has authority to turn on a feature for specific user groups?
- Which conditions are automated and which require manual approval?
- When severe risk appears, who halts rollout?
- Who decides to roll back or disable a feature flag?
- Who notifies users, support, and stakeholders?
- Who tracks post-release signals and feeds insights back into the Product Backlog?

If an organization lacks answers, **ownership gaps must be resolved directly**, rather than defaulting all authority onto Sprint Review.

## 8. End-to-End Example: Releasing Multiple Increments in One Sprint

Suppose a Scrum Team runs a **two-week Sprint** with the Sprint Goal:

> "New learners can complete a short quiz and receive reliable feedback to know what to review next."

The team selects Product Backlog Items sliced end-to-end rather than "build whole UI" then "build whole API."

### 8.1. Candidate Plan

| Illustrative Timing | Increment / Value Slice | Done Conditions | How Value Reaches Users |
| --- | --- | --- | --- |
| **Day 3** | **I1:** Authorized learners open one question, pick an answer, and see right/wrong feedback. | UI, logic, data, and tests integrated; access control and DoD pass. | Can open to pilot learners once release conditions are ready. |
| **Day 6** | **I2:** Save answer results so learners see progress again within supported scope. | Integrated with I1, data and failure cases tested, DoD met. | Can open to the same pilot group or expand gradually. |
| **Day 8** | **I3:** Learners see basic review suggestions after submitting. | Behavior, permissions, tests, and integration meet DoD. | Can enable before Sprint Review when appropriate. |
| **Sprint End** | **Sprint Review:** Scrum Team and stakeholders inspect outcomes, feedback, and next steps. | Inspect/adapt activity, not a certification gate making I1–I3 Done. | Assess value and update Product Backlog. |

These days are illustrative only. In reality, three Increments might not all finish; or an Increment might finish yet wait for operational conditions. **Never turn Day 3/6/8 into rigid individual deadlines just to make a table look neat.**

### 8.2. Why Is I1 Small Yet Valuable?

I1 enables learners to **complete one whole task**: open question, pick answer, submit, receive feedback. It is not fake UI or an unattached endpoint.

I1 might **not yet** support saving results across sessions, detailed instructor reports, or personalized tips. Lacking advanced extras **does not prevent** I1 from being an Increment, provided its agreed scope is genuinely usable, integrated, safe, and meets the DoD.

Conversely, if I1 claims to let learners submit answers yet **returns wrong grades** or lets learners view another account's data, it cannot be called Done just because it is "version one."

### 8.3. User Story and Acceptance Criteria for I1

> **As** a learner authorized to take the quiz, **I want** to choose an answer and receive feedback after submitting **so that** I know how well I understand the lesson.

~~~gherkin
Feature: Take a quiz question

Scenario: Submit a valid answer
  Given the learner is logged in and authorized for the "Java Basics" quiz
  And the question currently has a valid set of options
  When the learner selects an option and clicks "Submit"
  Then the system evaluates the choice against the configured correct answer
  And displays clear right or wrong feedback
  And does not expose private data of other learners

Scenario: No option selected
  Given the learner is authorized to take the quiz
  And has not selected an option for the current question
  When the learner clicks "Submit"
  Then the system does not record a valid answer
  And guides the learner to pick an option before submitting

Scenario: Unauthorized learner
  Given a user lacks authorization for the "Java Basics" quiz
  When that user sends a submission request
  Then the system denies the action per policy
  And discloses no private info from others' attempts

Scenario: System fails to process submission
  Given the learner is authorized and selected an option
  And the submission processing service encounters an error
  When the learner clicks "Submit"
  Then the UI does not show a false success result
  And provides an appropriate message or retry guidance
~~~

Acceptance criteria describe **behavior**. The DoD must still cover quality standards, integration tests, and completion conditions applied to the product. For I1, the team must check duplicate submissions, invalid data, or dropped connections if within agreed essential scope.

### 8.4. Early Feedback Reorders the Backlog

After opening I1 to the pilot class, the team observes many learners finish answering yet do not understand **why an answer was wrong**. That is valuable feedback. The PO can prioritize answer explanations ahead of a previously proposed gamification leaderboard.

Had the team waited until Sprint end for real learners to try I1, they might have spent days building I2 and I3 on unvalidated assumptions.

Still, getting early feedback **does not automatically authorize abandoning the Sprint Goal mid-flight**. The Scrum Team must discuss impacts on the current goal and adapt the Sprint Backlog appropriately while protecting quality and transparency.

## 9. Delivery Architecture: Vertical Slicing and Continuous Integration

Early release is harder when work is split horizontally by layer: "all database," "all backend," "all frontend." Each specialist group finishes its layer while users still cannot complete a task.

### 9.1. Slicing by Verifiable Value

Quiz example:

| Horizontal Split Waiting on Integration | Value-Driven Vertical Slice |
| --- | --- |
| Build every table for every quiz type. | One multiple-choice question with required data and proper permissions. |
| Create every quiz API upfront. | One end-to-end flow: open question – submit answer – show feedback. |
| Design full UI for every mode. | UI sufficient for one real flow, verified by tests. |
| Assemble at Sprint end. | Integrate, verify, and consider releasing each Done slice. |

**Vertical slicing does not require each slice to invent a new database or UI framework.** It requires the slice's output to be end-to-end usable within chosen scope.

### 9.2. Continuous Integration (CI)

Integrating frequently with automated tests lets teams catch conflicts early. For example, every quiz change runs unit tests, API tests, and checks against critical existing flows.

That supports creating multiple Increments inside a Sprint instead of bundling everything into one painful Sprint-end merge.

### 9.3. Continuous Delivery vs. Continuous Deployment

Distinguish clearly:

- **Continuous Delivery:** software is kept in a deployable state ready for use whenever a release decision fits; it does not mean every change automatically opens to users.
- **Continuous Deployment:** changes passing automated checks can deploy automatically to production; this still **does not mean** all users see a feature hidden behind a flag.
- **Targeted rollout:** selecting who gains access via canary, percentage rollout, or feature flags under controlled conditions.

Teams can apply XP practices such as **test-driven development (TDD), refactoring, pair programming, and simple design** to keep code changeable and integration reliable.

### 9.4. Quality Enables Sustainable Fast Releases

A team that skips testing to ship early often spends next week fixing bugs, rolling back, or fighting incidents. **Sustainable feedback speed** comes from maintaining solid quality in every slice, not offloading verification onto production users.

## 10. Feature Flags, Canaries, and Staged Rollouts

Staged rollout techniques reduce blast radius when exposing an Increment, provided proper controls remain in place.

### 10.1. Feature Flags

Feature flags let teams toggle capabilities without necessarily redeploying all code. A team can:

1. Deploy a Done Increment with the flag off for general users.
2. Enable it for internal accounts or authorized pilot groups.
3. Monitor errors, performance, and behavior.
4. Expand gradually as conditions permit.
5. Turn off the flag if issues occur and doing so actually mitigates impact.

**Limitation:** Flags do not fix corrupted data already written; hiding a UI button does not automatically halt background jobs. Evaluate data impact, async tasks, caches, and version compatibility.

### 10.2. Canary Release

A **canary** exposes changes to a small slice of traffic or users first. The aim is spotting issues with controlled blast radius.

For example, the team opens I1 to one internal class, watches submission success rates and access errors, and only then expands to more classes. Progression rules must use **quality thresholds and clear monitoring owners**, avoiding "expanding automatically just because the calendar date arrived."

### 10.3. Blue-Green Deployment and Rollback

In suitable systems, two parallel environments let traffic switch between old and new versions. Still, rolling back code **does not guarantee data reverts cleanly**, especially if schemas or data changed.

Therefore, changes involving migrations require backward compatibility, backups, recovery capabilities, and plans for cases where code rollback is not enough.

### 10.4. Do Not Mistake Limited Rollout for Unsafe Testing

Shipping to 1% of users narrows **blast radius**, yet does not make a severe security vulnerability acceptable. Mandatory constraints must still pass before opening to **any** real user.

## 11. Lightweight Release Decision Flow

A team can use the flow below without turning it into a chain of mandatory meetings.

~~~mermaid
flowchart TD
    A["Is change ready for inspection?"] --> B{"Meets DoD?"}
    B -->|"No"| C["Not a Done Increment; finish and re-verify"]
    C --> B
    B -->|"Yes"| D["Increment is Done and usable"]
    D --> E{"Release value/scope clear?"}
    E -->|"No"| F["PO and stakeholders clarify target and audience"]
    F --> E
    E -->|"Yes"| G{"Security, ops, release authority met?"}
    G -->|"No"| H["Keep Increment Done; resolve missing conditions"]
    H --> G
    G -->|"Yes"| I["Release when ready without waiting for Sprint Review"]
    I --> J["Monitor errors, impact, feedback; roll back if needed"]
    J --> K["Sprint Review inspects outcomes and adapts direction"]
~~~

### One-Minute Pre-Release Check

- Has this change **genuinely met the DoD**?
- Which users will use it, and **what outcome do they get**?
- Are any **security, privacy, data, contractual, or operational** obligations unmet?
- Is **release authority** clear, with suitable stop/recovery mechanisms?
- Once enabled, how will the team know **it works and helps**?
- Are we waiting for Sprint Review **merely out of habit** or due to a real constraint needing resolution?

If all relevant conditions pass, there is no reason to hold a value-creating Increment idle just to "unveil it at Sprint end."

## 12. What Role Does Sprint Review Play After Early Releases?

A common misconception: "If we release continuously, Sprint Review is just a repeat demo and can be skipped." That is inconsistent with Scrum.

**The purpose of the Sprint Review** is to inspect the outcome of the Sprint and determine future adaptations. The Scrum Team and stakeholders inspect **what was accomplished**, progress toward the **Product Goal**, **what changed in the product environment**, and **what to do next**. The Product Backlog may be adjusted to meet new opportunities.

### 12.1. What Review Covers When I1 Shipped on Day 3

At Sprint Review, the team does not pretend I1 is being handed over for the first time. Instead:

- Summarize the **Sprint Goal** and Increments that reached Done.
- Show which user groups received the feature and when.
- Share usage data, errors, qualitative feedback, and pilot limitations.
- Discuss why learners struggled, improvement options, and disproven assumptions.
- Review with stakeholders whether the Product Goal remains fitting and how the Product Backlog should reorder.
- Inspect Increments that are **Done yet unreleased**, clarifying reasons and plans.

Sprint Review should be a **working session between the Scrum Team and stakeholders**, not a one-way presentation asking for sign-off. The key output is **better understanding and next choices**, not a form "granting Done."

### 12.2. Sprint Review Is Not Where Issues First Surface

If a critical bug occurs on day five, the team responds immediately per operational responsibility; never wait until Sprint Review to speak up. Likewise, if learner feedback disproves a key assumption, the PO and Developers can discuss adjusting related decisions while preserving transparency and the Sprint Goal.

### 12.3. Sprint Review Does Not Replace Contractual Acceptance

A project may require **acceptance evidence** or customer sign-off under specific contract terms. Organizations must honor those obligations without conflating contract procedures with Sprint Review. Schedules can coordinate and Done Increments/data can serve as evidence, provided each activity's purpose remains distinct.

## 13. Frequently Debated Scenarios

### Scenario A — Feature Meets DoD, Yet Marketing Campaign Is Not Ready

The Increment is Done, usable internally, and stable. Marketing wants to open it alongside a planned campaign next week.

**Understanding:** Increment is Done; **broad release is held** by business choice. No need to keep the story "In Progress" merely because the campaign has not launched. Clearly record release status and comms plans.

### Scenario B — Code Deployed, Yet Authorization Tests Fail

A quiz endpoint reached production, yet tests reveal learners can view another account's attempts.

**Understanding:** Does not qualify as a Done Increment under required security standards. Trigger risk/incident handling per severity, protect data, and fix. Never cite "early release in Scrum" as an excuse.

### Scenario C — Increment Is Done Yet Waits on Payment Vendor

Changes are integrated and meet the DoD; however, the payment vendor announces a maintenance window making it unsafe to open the new flow during that period.

**Understanding:** Keep the Increment marked Done and **defer release timing** due to real operational constraints. Distinguish clearly between "Done yet unexposed" and "not Done."

### Scenario D — PM Insists Only Sprint Review Can Sign Off Releases

An organization has a PM overseeing contracts and launch milestones. The PM insists "we need a signature at Sprint Review" due to legacy habit, even though current policy does not require sign-off on that day.

**Handling:** Clarify actual authority and obligations. If no mandatory control requires it, propose releasing upon readiness conditions and reporting outcomes at Sprint Review. If contracts require acceptance, run acceptance per contract **separately from Sprint Review's Scrum purpose**.

### Scenario E — Team Wants to Release Every Story Right Upon Merge

A story may have merged only UI while API or data parts remain incomplete.

**Understanding:** Merging does not equal Done. Publish only parts forming an Increment meeting the DoD and release conditions; focus on **end-to-end slices** rather than pull-request counts.

### Scenario F — Multiple Scrum Teams Share One Product

Team A finishes API changes, Team B finishes UI, yet the two are incompatible in the integration environment.

**Understanding:** Parties must coordinate to produce one integrated, usable Increment meeting the shared product DoD. Never call two disconnected parts two valuable Increments if they do not yet work together per standard.

## 14. Early Release in Scrum and Kanban Workflows

**Kanban** techniques can help a Scrum Team spot bottlenecks between technical Done and user-facing value.

Example workflow board:

~~~text
Ready -> Development -> Review -> Verify -> Done -> Released
             WIP 3       WIP 2

Done     : Increment has met Definition of Done.
Released : Feature has been opened to defined user audience.
~~~

Columns and WIP limits are illustrative; **Scrum does not require this Kanban board**. If a team keeps "Done" and "Released" columns, keep **definitions consistent**. Release may depend on marketing schedules or organizational duties without altering Done status.

### 14.1. Useful Flow and Delivery Metrics

| Metric | Question Served | Caution |
| --- | --- | --- |
| **Cycle time to Done** | How long from starting an item to meeting DoD? | Define clear start/end points; do not treat one slow item as personal fault. |
| **Wait time from Done to Released** | How long does a ready Increment wait for release, and why? | Business/compliance waits can be reasonable; not every wait is waste. |
| **Lead time to usable value** | How long from request until users can actually use it? | Clearly define start point and target user cohort. |
| **Deployment frequency** | How often do changes reach running environments? | Frequent deploys alone do not prove rising value. |
| **Change failure rate** | What percentage of deployments cause incidents needing remediation? | Standardize incident and severity definitions. |
| **Service recovery time** | When incidents happen, how fast does the team restore stability? | Never optimize numbers by hiding incidents. |
| **Product outcomes** | Do users finish tasks, return, and learn better? | Combine data and context; avoid attributing every shift to one release. |

These measures support improving delivery flow. **Never create individual leaderboards based on release or commit counts**, as product delivery is a collective outcome.

### 14.2. Reduce WIP Before Demanding Faster Releases

If the board piles up items in Review/Verify while few reach Done, inspect story sizing, acceptance criteria, missing test automation, or dependencies. Demanding "daily releases" without Done Increments pressures teams into cutting quality.

The goal is not high release frequency at all costs, but **shortening delay from a valuable idea to reliable feedback**.

## 15. Structuring Release Information for Transparency

To release early without confusion, teams can write a brief summary per feature rollout. No long document or extra meeting is required.

### Release Info Template

~~~text
VALUE GOAL:
  What should users be able to do / which hypothesis is being tested?

INCREMENT:
  Scope meeting DoD; variants explicitly OUT of scope.

STATUS:
  Done / Deployed / Released (record separately, never conflate).

AUDIENCE AND TIMING:
  Pilot cohort or broad users; when enabled.

READINESS CONDITIONS:
  DoD evidence, security, data, operations, authority if needed.

RISK CONTROLS:
  Error monitoring, rollout limits, disable or recovery plan.

FEEDBACK:
  Product metrics, qualitative feedback, monitoring owner.

ACCOUNTABLE OWNERS:
  Who decides release, who supports, when to review?
~~~

**Brief example:**

> "I1 — Answer one quiz question — met the DoD and was enabled for one pilot class on day four of the Sprint. Multi-attempt history is not yet supported. The team monitors submission success rate, access errors, and feedback on result clarity. If severe issues occur, operations and Developers act per agreed plan; data goes to Sprint Review to decide the next slice."

What matters is **reporting what actually happened**. An unreleased Increment should not be presented as having produced live user outcomes, and a release to 20 learners should not be described as open to all customers.

## 16. Managing Dependencies and Incidents During Mid-Sprint Releases

### 16.1. Surface Dependencies Early

An Increment may need external APIs, environment configs, schema changes, or infrastructure setup. The team should:

1. Clarify dependencies during refinement and Sprint Planning.
2. Test connectivity or tackle risky integration early.
3. Slice stories into end-to-end behaviors rather than merging layers at Sprint end.
4. Reflect blocked status and Sprint Goal impact transparently.
5. Talk with the Product Owner when forecasts or scope choices must shift.
6. Enlist the Scrum Master to help remove impediments with authorized external owners when needed.

A prototype or mock reduces early risk, yet **never replaces real integration testing** when real interaction is required for Done.

### 16.2. Post-Release Incidents Do Not Wait for Sprint Review

If I1 opens on day four and causes submission errors, the team responds per **severity and incident procedures**. Fixes, rollbacks, or disabling flags happen right away under authorized owners, without waiting for the end-of-Sprint event.

After resolving the incident, the Scrum Team can analyze root causes and improve DoD, tests, pipelines, and operations during the **Sprint Retrospective**. At Sprint Review, the team can discuss impact on value and product direction without turning the meeting into personal blame.

### 16.3. Do Not Abandon the Sprint Goal Over Multiple Release Opportunities

Being allowed to create multiple Increments and release early does not mean **every Increment needs an unrelated business objective**. Increments can jointly advance the Sprint Goal. Developers still craft and adapt plans toward one coherent objective rather than scattering work just to hit release-count targets.

## 17. Common Misconceptions

| Misconception | Why Is It Inaccurate? | Proper Understanding |
| --- | --- | --- |
| **"Sprint Review is the sign-off meeting to release."** | Scrum Guide does not make Sprint Review a release gate. | Release when Increment meets DoD and practical conditions; Review inspects and adapts. |
| **"Every Sprint has exactly one Increment."** | Multiple Increments can occur within a Sprint. | Integrate and satisfy DoD for each finished part. |
| **"Must wait until Sprint end to deliver value."** | An Increment can be delivered before the Sprint ends. | Deliver value to users early when appropriate and safe. |
| **"Deployed means released."** | Code can be deployed yet disabled via feature flag. | Report deployed and released separately. |
| **"Early release means skipping testing."** | Violates usable Increment and DoD principles. | Protect quality, raise automation, slice small. |
| **"If PO agrees, code missing DoD is still Done."** | Agreement does not replace quality standards. | Finish and verify to DoD before calling it an Increment. |
| **"Unreleased means story is not Done."** | Release timing can depend on business/operations. | Separate Increment Done status from user-availability state. |
| **"Already released, so skip Sprint Review."** | Review still inspects outcomes, feedback, and Product Goal direction. | Bring early release data into Review to inform next choices. |
| **"Turning flag on for one person needs no security."** | Data and permissions still require protection. | Enforce risk controls before any real-user release. |
| **"At least one release per day is required to be Agile."** | Scrum sets no release quota; cadence fits the product. | Optimize value, feedback, quality, and sustainable delivery. |
| **"Release belongs to Scrum Master because SM manages process."** | Scrum does not grant release authority to SM. | Clarify organizational authority while preserving Scrum accountabilities. |
| **"Teams on one product can use different DoDs for convenience."** | For one product, Increments must share one DoD and integrate. | Agree on a shared DoD across Scrum Teams. |

## 18. Practice Exercise: One Sprint and Three Release Choices

Your team develops a **Java knowledge practice platform**. The current Sprint Goal is: "Learners can complete a short quiz and see reliable results."

By **day five** of a two-week Sprint:

- **PBI-A:** Learners pick an answer and receive feedback. Integrated, tested, meets DoD.
- **PBI-B:** Save attempt history. Duplicate submissions have not been tested; may save twice.
- **PBI-C:** Send review reminder emails. Code and API written, yet not integrated with the real email provider; using mocks only.
- **Infrastructure:** Production is stable; operations permits a limited release to one pilot class with monitoring and a kill switch.
- **Stakeholder:** Project manager wants to wait until Sprint Review at Sprint end to enable everything because "it hasn't been approved."
- **Existing prototype feedback:** Learners did not understand the message "invalid answer."

### Prompts

1. Classify A, B, and C: which can count as a **Done Increment** given these facts? Which cannot? Explain.
2. Propose an **early release plan before Sprint Review** for valuable, eligible scope.
3. Write a minimal checklist for the pilot release: quality, permissions, operations, audience, and feedback.
4. If the manager says "needs sign-off at Sprint Review," which questions separate **habit** from **mandatory obligation**?
5. What will the team present at Sprint Review **beyond a simple demo**?
6. After releasing A, data shows 40% of pilot users submit successfully yet many drop off at reading results. Pick two hypotheses to test before investing further in B/C.
7. If a bug exposing private answers appears, do you wait for Sprint Review or act immediately? Who must be involved?
8. Name one workflow metric and one product value metric to evaluate benefits of early release.

### Reference Solution Guide

**Classification:** A is described as meeting the DoD and usable within tested scope; B lacks data-saving correctness, and C lacks verified real integration. Do not call B/C Done Increments merely because code exists or mocks pass.

**Release:** Consider enabling A for the pilot class prior to Sprint Review after confirming release authority, security, and operational readiness. B/C stay out of scope. If A actually depends on B/C to function, recheck; this exercise assumes A works independently within core scope.

**Checklist:** A's DoD and failure cases; authentication and permissions; error monitoring; pilot accounts; disable/recovery path; monitoring owner; submission success rate and confusing-feedback signals.

**Clarifying "approval":** Is any legal/contractual clause tied specifically to Sprint Review day? Who holds real release authority? Can control checks run as soon as the Increment meets DoD rather than waiting for the meeting? Who notifies stakeholders and how?

**Sprint Review:** Inspect progress toward Sprint Goal/Product Goal together; share real usage results, errors, feedback comprehension issues, product value, and next Product Backlog choices—without requiring a signature to recognize A as Done.

**New hypotheses:** Right/wrong feedback wording may be unclear; or learners expect answer explanations and next review steps. Test with data/interviews rather than guessing causality from one ratio.

**Incident:** Respond immediately per incident process, contain impact, involve Developers, operations, security, and authorized owners; update PO on impact. Never wait for Sprint Review.

**Measurement:** Time from Done to Released per Increment; rate of learners finishing quizzes and understanding feedback or relevant learning signals, rather than just release counts.

## 19. Knowledge Self-Check

**Q1.** An Increment meets the DoD on Wednesday. Sprint Review is on Friday. Does Scrum force waiting until Friday to release?

**Answer:** No. An Increment may be delivered or released prior to Sprint Review once relevant conditions are met. Sprint Review is not a release gate.

**Q2.** Can a Sprint create and release more than one Increment?

**Answer:** Multiple Increments can be created within a Sprint. Each must integrate, work with prior Increments, and meet the DoD. Releasing each individually or together depends on organizational context.

**Q3.** Code for a story merged, yet authorization tests fail. Is it a Done Increment?

**Answer:** No. Work missing required quality standards cannot be considered a Done Increment, even if merged or deployed.

**Q4.** An Increment is Done yet unreleased due to an external maintenance window. Should its status change back to "not Done"?

**Answer:** Not automatically. Record clearly that the Increment met the DoD and awaits release conditions. Only if a defect is discovered meaning the DoD was never met should Done status be revisited.

**Q5.** How do deploy and release differ?

**Answer:** Deploy puts software onto a running environment; release exposes product capability to target users. Code can deploy behind an off feature flag without being released.

**Q6.** If we released on day three and got feedback, is Sprint Review still needed in Scrum?

**Answer:** Yes. The Scrum Team and stakeholders use Sprint Review to inspect Sprint outcomes, progress toward the Product Goal, and next adaptations. Early feedback makes the Review richer.

**Q7.** Does the Scrum Guide designate the Product Owner, Scrum Master, or Project Manager to approve every release?

**Answer:** No. Scrum defines accountabilities of PO, SM, and Developers, while concrete release approvals must be clarified by the organization based on context and obligations.

**Q8.** Can a feature flag substitute for testing or security on a feature missing the DoD?

**Answer:** No. Flags help control rollout exposure, yet do not turn unfinished work into a usable Increment or remove data risks.

**Q9.** Why should release count in a Sprint not be a team's sole metric?

**Answer:** Release frequency alone does not indicate user value, quality, or risk levels. Pair it with product outcomes, incidents, and delivery capability in context.

**Q10.** What can be adapted at Sprint Review when Increments already shipped early?

**Answer:** Understanding of user outcomes, opportunities, risks, Product Backlog order, and options advancing toward the Product Goal. Review is not a forum to retroactively waive Increment quality.

## 20. Key Takeaways to Remember

- **An Increment in Scrum is an integrated, usable stepping stone meeting the Definition of Done.** "Code complete" alone does not qualify as Done.
- **Multiple Increments can be created within a Sprint and delivered/released before the Sprint ends.**
- **Sprint Review is not a mandatory gate to releasing value.** It is a Scrum event to inspect outcomes, engage stakeholders, and adapt direction.
- **Done, deploy, release, and contractual acceptance are distinct concepts.** Report statuses accurately to prevent false greens or pointless delays.
- **Never trade quality to deliver early.** DoD, access control, security, data accuracy, and mandatory operational requirements must still be satisfied.
- **Release authority must be clear**, though Scrum does not mandate PO, SM, or PM sign-off for every rollout.
- **Vertical slicing, continuous integration, and continuous testing** produce small, reliable Increments fit for early user exposure.
- **Feature flags, canaries, and staged rollouts** manage blast radius; they never replace the DoD or ignore severe risks.
- **Post-release feedback drives adaptation.** Use usage data, errors, quality, and flow metrics to decide what to build next.
- **The goal is not maximizing release counts at any cost**, but shortening the distance from a valuable idea to usable software and real feedback.

Once an Increment is Done and ready for use, teams can **deliver or release right away instead of treating Sprint Review as an approval gate**. Early release puts value in users' hands and helps the Scrum Team learn faster; Sprint Review then becomes a data-informed session evaluating Product Goal progress and choosing next steps. That is how Scrum enables Agile: **clear quality, incremental value delivery, and continuous feedback-driven adaptation**.
