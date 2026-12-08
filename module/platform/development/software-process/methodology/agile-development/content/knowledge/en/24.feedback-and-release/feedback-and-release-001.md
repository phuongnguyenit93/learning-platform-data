# Distinguishing Development Cadence, Verification Cadence, and Release Cadence

A Scrum Team building an online learning platform runs two-week Sprints. At the Sprint Review, the team demonstrates a **"Resume unfinished lesson"** feature that meets the Definition of Done. However, the business wants to release the feature only to a small group of learners next week to monitor data errors, and needs additional time to observe whether users resume learning faster.

Someone says: "The Sprint is over, so we must release immediately." Another says: "Without enough user data, we cannot call the work Done." Someone else proposes waiting until the end of the quarter to batch all changes, even minor bug fixes. Those three views mix up **activities with different goals and frequencies**.

In Agile, we need to distinguish:

- **Development cadence:** how frequently the team refines work, designs, writes code, integrates, and creates a new product slice.
- **Verification/validation cadence:** how frequently the team gathers evidence that the software is **correct and sufficiently safe** (*verification*) and that the solution **actually solves the need** (*validation*).
- **Release cadence:** how frequently a capability or change is **made available to a defined group of users** according to business and safety conditions.

The three cadences are connected, but they are **not a single clock**. A team can integrate code multiple times a day, run automated tests on every change, gather stakeholder feedback every two weeks, and perform controlled releases several times a week or on a less frequent schedule. **Which frequency is appropriate must be based on value, risk, verification capability, and operational constraints**, rather than a slogan like "faster is more Agile."

This lesson belongs to the **Feedback and Release** chapter of the **AGILE_DEVELOPMENT** module. It connects Agile values and principles with user stories, the Product Backlog, Scrum, Kanban, XP, and workflow metrics: delivering small Increments, inspecting and adapting through evidence, releasing safely, and learning from users.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the three concepts—**development cadence, verification/validation cadence, and release cadence**—and why they can operate relatively independently.
- Distinguish **verification** ("Are we building it right according to conditions?") from **validation** ("Are we solving the right need?"), without turning the two questions into two rigid phases.
- Distinguish **code complete, integrated, tested, Done, Increment, deployed, released, and outcome**.
- Describe the relationship between **Sprint, Sprint Review, Sprint Goal, Increment, Definition of Done**, and release timing according to the *Scrum Guide 2020*.
- Compare **Continuous Integration, Continuous Delivery, and Continuous Deployment** at a conceptual level.
- Choose cadences for automated checks, user feedback, and releases based on **cost of delay, risk, and level of uncertainty**.
- Design a multi-week coordination schedule featuring **frequent development, multi-layered verification, and conditional releases**.
- Select staged release approaches such as **feature flags, canary, rolling deployment, or blue–green** when appropriate and understand their limitations.
- Track **WIP, cycle time, throughput, lead time for changes, regression defects, recoverability, and outcomes** without using metrics to rank individuals.
- Recognize anti-patterns such as "Sprint Review is a release approval gate," "green CI equals Done," "deploying code means all users can see it," or "every PBI must be released at the end of the Sprint."
- Build practical approaches to both **get early feedback** and maintain quality and protect users.

## 2. First: Three Different Questions

### 2.1. Development cadence asks "when do we create new changes?"

Activities may include:

1. Clarifying the problem and selecting items from the backlog.
2. Discussing business examples with the Product Owner or users.
3. Writing code, testing, reviewing, and refactoring.
4. Integrating frequently into the shared mainline.
5. Completing a slice of software at sufficient quality to be usable.

A team using Scrum can organize work into **Sprints of one month or less**. A team following Kanban can pull work continuously based on capacity, policies, and WIP limits. Both can still write and integrate code multiple times a day.

**A Sprint is a cadence for planning, inspection, and adaptation—not a mandatory unit for counting deployments.**

### 2.2. Verification/validation cadence asks "what are we learning and how fast?"

Two layers should be separated:

- **Verification — checking correctness and conformance to standards:** Does the software satisfy contracts, acceptance criteria, tests, usability, and the Definition of Done?
- **Validation — validating the value hypothesis:** Once a suitable solution is available to try, do users complete tasks better? Is the result worth further investment? Are there side effects?

A test running in seconds can answer a question about a data-processing function. A real-world observation may take place days after a group of users gains access to the feature. Both types of evidence can appear **at multiple points in the development loop**, rather than forming two strict sequential phases where you "finish all testing before talking to users."

### 2.3. Release cadence asks "when is a change delivered to users?"

Releasing is the decision to make a capability or change usable by a **defined target audience**. The team must consider:

- Within what scope is the software sufficiently high quality and safe?
- Which users are authorized to see the feature?
- Are there coordination needs, business timing, or compliance obligations?
- Are error monitoring, blast-radius limits, and suitable recovery mechanisms in place?
- Is there a way to collect post-release feedback ready?

**Releases can be frequent or follow a clear schedule.** What must be avoided is waiting without creating value or releasing too fast without controlling risk.

## 3. Terminology Map: Avoid Calling Everything "Done"

| Concept | Evidence / Meaning | Not synonymous with |
| --- | --- | --- |
| **Code complete** | A planned portion of code has been written | Fully verified or Done |
| **Integrated** | Changes have been integrated with the shared codebase/related systems | Meeting all quality standards |
| **Verified** | A defined set of requirements and checks has been confirmed | Having created real value for users |
| **Done per Definition of Done** | The Increment meets the product's formal quality standard | Released to all users |
| **Increment** | A concrete stepping stone toward the Product Goal, usable, additive, and verified to work with prior Increments | "Number of closed tickets" |
| **Build artifact** | Software/product package produced by the build system | Safe for all production conditions |
| **Deployed** | Code/package deployed to a specific environment | Functionality enabled for all users |
| **Released** | A change/capability made available to a user group per policy | Users definitely received value |
| **Validated** | Evidence exists for the solution/value hypothesis within a user scope and context | All long-term impacts proven |
| **Outcome** | Observable change in user behavior or results | Output metrics such as feature count or PR count |

Terms like **delivery, deployment, and release** are sometimes used differently across organizations. To collaborate effectively, the team should **explicitly define events, audiences, and conditions** rather than relying solely on tool labels.

### 3.1. Example of a Done Increment that is not yet released

The team has completed the slice "learner logs in and resumes the lesson on the same device":

- Core functional and edge-case tests pass.
- Access-control checks with accounts A/B pass.
- Code is integrated, and the Increment is usable.
- The product's DoD has been met.

The organization decides **not to enable the feature for all learners yet**, because it wants to run a limited trial first. Not enabling it broadly **does not automatically invalidate the Done status** of the Increment. Release decisions and outcome validation continue afterward.

### 3.2. Example of deployed code that is not yet a released feature

An application has the code for a new feature in production, but the feature flag is off for all users. **Deployment has occurred**; releasing the new feature to users **has not occurred**.

However, merely having a flag **does not automatically prove the code is safe or meets DoD**. Code can still cause data migrations, background load, configuration changes, or errors even when the UI is hidden. Real risks must be checked.

## 4. Development Cadence: Frequently Creating Verifiable Slices

### 4.1. In Scrum, the Sprint is a container for work

The *Scrum Guide 2020* describes the Sprint as a container event for all other events, with a fixed length of **one month or less**. Within a Sprint:

- **Sprint Planning** clarifies why the Sprint is valuable, what can be Done, and how the work will be done.
- **Daily Scrum** helps Developers inspect progress toward the Sprint Goal and adapt the plan.
- Developers collaborate with whoever is needed to refine, design, implement, test, and integrate.
- **Multiple Increments** can be created; an Increment can be delivered before the Sprint ends.
- **Sprint Review** inspects the outcome and determines future adaptations.
- **Sprint Retrospective** examines ways to increase quality and effectiveness.

There is no rule saying "there must be exactly one Increment per Sprint" or "code may only be merged when the Sprint ends."

### 4.2. In Kanban, work can be pulled continuously

A team that does not use Sprints can still:

- Maintain an ordered set of work options.
- Visualize work from "Ready" to "Done."
- Limit WIP to encourage finishing before starting more.
- Measure work item age, cycle time, and throughput.
- Hold feedback loops and policy reviews at an appropriate cadence.

**A continuous development cadence does not mean having no meeting schedule or no goals.** It means work is pulled based on capacity and policies rather than waiting until the end of a timebox to change state.

### 4.3. Limiting overly large batches of work

If a team only integrates a large change after several weeks, verification and remediation costs can be higher:

- Hard to identify which commit caused a defect.
- Multiple people modify the same contract over a long period.
- Features become coupled to one another.
- User feedback arrives late.
- Work in progress increases.

You can create small vertical slices: "resume lesson on the same device" first, and then address "two-device sync," provided each slice delivers enough value and meets the DoD. **Do not split into "frontend Done" and "backend Done" just to inflate ticket counts when no usable Increment exists.**

## 5. Technical Verification Cadence: Feedback Close to the Change

### 5.1. Feedback loops operate at different speeds

| Loop | Example timing | Verification question | Evidence |
| --- | --- | --- | --- |
| **In IDE / local** | While a Developer edits code | Are small rules correct? | Compile, unit tests, formatter, static checks |
| **On PR / commit** | Every time a change is submitted | Do known parts still work together? | CI, selective integration tests, code review |
| **Integration environment** | When testing the real system is needed | Are APIs, database, UI, and config compatible? | Contract, integration, and E2E tests |
| **Pre-release** | According to the risk of the release | Are safety, data, and recovery controls sufficient? | Release readiness checks, observability, operations plan |
| **Post-release** | When real users are active | Are there new errors, latency, or side effects? | Appropriate logs, metrics, incident signals |

Not every change needs to run a full multi-hundred-minute E2E suite locally. The team should have **fast loops for common defects** and **deeper loops for risks that require verification**, governed by clear policies.

### 5.2. Running tests often is not enough if tests are untrustworthy

A test can be green because:

- It only checks the "happy path."
- Mocks hide the very integration that needs testing.
- Authorization tests are skipped.
- Some test suites did not run due to configuration.
- Results are not tied to the right revision.
- Flaky tests are rerun until they pass.

**The technical verification cadence must measure both the reliability and coverage of evidence**, not just pipeline run counts.

### 5.3. Quality evidence is gathered incrementally

There does not have to be a single "hand off to QA" gate on the last day of the Sprint. Developers and specialists in testing, security, and operations can co-design verification conditions right during refinement:

- What behaviors do users need?
- Which edge cases and failure modes matter?
- What belongs in the DoD?
- Which tests are appropriate at unit, API, or E2E levels?
- Which parts need observability in live operation?

**Early verification is a way to reduce late-delivery risk**, not merely performing a testing formality a few days earlier while still piling up integration at the end of the Sprint.

## 6. Value Validation Cadence: Learning Whether the Solution Fits the Need

### 6.1. Verification differs from Validation

A way to remember:

- **Verification:** "Did we build the software correctly against known behaviors, standards, and constraints?"
- **Validation:** "Does that behavior actually help the target user group solve a meaningful problem?"

Example:

**Verification:** for an authorized account, clicking "Resume" opens the right lesson; an expired account cannot open the lesson; progress is never mixed between learners A and B.

**Validation:** do learners returning to a course after an interruption **find their study point faster**, abandon less at the lesson-finding step, and feel their progress is more trustworthy?

A product can be **verified yet not validated** regarding its value hypothesis. Or it may show positive value signals while still having unacceptable safety defects; in that case, outcomes must never be used to justify dropping quality standards.

### 6.2. Validation happens before and after software exists

A team can learn before heavy building through:

- Real-context interviews.
- Observing current user journeys.
- Prototypes or task testing with mockups.
- Analyzing support requests and valid behavioral data.
- Introducing a small slice to an appropriate user group.

Once an Increment meets the DoD, the team can check further:

- Do users notice the feature?
- Does the task succeed?
- Does task completion time decrease?
- Are there side effects on errors, reliability, or accessibility?
- Does the change produce an outcome significant enough to warrant further investment?

**Validation is not a single meeting and does not necessarily wait for a broad release.** Different tests generate evidence at different confidence levels.

### 6.3. Learning cadence depends on outcome latency

A change in lesson-finding speed can be observed in a single task-testing session. A change in **course completion rate** may take weeks or months. A quarterly accounting feature may only be used at a few specific times of the year.

You should not conclude "no value" just because a long-term outcome has not appeared after one day. Conversely, you should not use "we need more time" to endlessly prolong a hypothesis that evidence consistently fails to support.

**Choose observation windows based on the value-creation mechanism and actual usage frequency.**

## 7. Release Cadence: Decoupling Software Deployment from User Enablement

### 7.1. Deployment and Release are not synonymous

- **Deployment:** moving a build/configuration to a specific environment, such as production.
- **Release:** allowing a group of users or customers to access a capability/version based on product and operational decisions.

In some systems, **deployment is simultaneously a release**, such as a simple website where every change pushed to production is visible to all users. But many systems can **decouple the two events** using configuration, feature flags, entitlements, or cohort rollouts.

### 7.2. Three case examples

| Case | Deployed? | New feature released? |
| --- | --- | --- |
| Pushing new code to staging for integration tests | Yes, in staging | Not yet for production users |
| Pushing code to production with the flag off | Yes | Not yet, if the capability remains unavailable to users |
| Enabling the flag for 5% of eligible learners | Possibly no new deployment at the moment of enabling | Yes, for the 5% group |
| Changing only configuration content served to users | Possibly no new code package deployed | May be a behavior-changing release |
| Disabling a faulty feature via kill switch | Possibly no new code deployed | Changes feature availability |

These cases are **conceptual models**. In practice, an off flag can still affect execution, the database, or costs; therefore, both **enabled and disabled states** must be tested to an appropriate degree.

### 7.3. Release cadence depends on the environment

A service website can release small changes multiple times a day if verification, monitoring, and recoverability are strong. A mobile app may face app-store review schedules, version-upgrade lag, and client/server compatibility needs. A system processing financial data may require stricter windows and control responsibilities.

**There is no single "Agile-standard" release frequency for every product.** The core principle is reducing the time from learning a need to delivering real value while keeping risks under control.

## 8. Diagram of the Three Cadences Operating in Parallel

```mermaid
flowchart TB
  subgraph DEV["Development cadence"]
    A1["Backlog and goals"] --> A2["Design, code, small tests"]
    A2 --> A3["Integrate and create Increment"]
    A3 --> A1
  end
  subgraph CHECK["Verification/validation cadence"]
    B1["Verification: tests, CI, DoD"] --> B2["Validation: users and outcomes"]
    B2 --> B3["New hypotheses and adjustments"]
    B3 --> B1
  end
  subgraph REL["Release cadence"]
    C1["Assess release readiness"] --> C2["Deploy and/or enable access"]
    C2 --> C3["Monitor, expand, or roll back"]
    C3 --> C1
  end
  A3 --> B1
  B1 --> C1
  C2 --> B2
  B3 --> A1
  C3 --> B3
```

The diagram shows **interacting feedback loops**, not a mandate that all work must pass through in strict sequence. Validation can occur **before coding**, verification can continue after deployment, and a Done Increment may remain unreleased.

### 8.1. Direct comparison

| Dimension | Development | Verification / Validation | Release |
| --- | --- | --- | --- |
| **Purpose** | Create usable, valuable changes | Know whether software is correct/safe and whether the solution helps | Put capability into use under manageable conditions |
| **Unit of discussion** | PBI, code change, slice, Increment | Assertions, contracts, hypotheses, evidence, metrics | Version, user cohort, rollout wave, release decision |
| **Illustrative cadence** | Multiple commits/day; two-week Sprint | Unit tests/minute, CI/PR; research every few days; behavioral outcomes | By need and control level: daily, weekly, periodic |
| **Who collaborates** | Developers, PO, relevant specialists | Developers, testers, PO, UX, operations, users | Release owner, operations, PO, security/compliance as needed |
| **Signals** | WIP, cycle time, Done Increment | Test results, defects, experience, outcomes | Incidents, rollout impact, recoverability, usage level |
| **Risk if cadences are collapsed** | Waiting on large batches before integrating | Late testing or equating a UI demo with value | Batching huge releases or enabling unsafe features |

The frequencies in the table are **examples**, not mandatory schedules under Scrum, Kanban, or XP.

## 9. Scrum: Sprint Review Is Not a Release Approval Gate

### 9.1. Increment and Definition of Done

According to the *Scrum Guide 2020*, an **Increment** is a concrete stepping stone toward the Product Goal. Each Increment is additive to all prior Increments and thoroughly verified, ensuring that all Increments work together, and it must be **usable**.

The **Definition of Done** is a formal description of the state of the Increment when it meets the quality measures required for the product. The moment a Product Backlog Item meets the Definition of Done, an Increment is born. **If a Product Backlog Item does not meet the Definition of Done, it cannot be released or even presented at the Sprint Review** as completed work; instead, it returns to the Product Backlog for future consideration.

This keeps the **quality** boundary clear even when release schedules shift.

### 9.2. Multiple Increments and delivery before the end of the Sprint

The Scrum Guide states:

- Multiple Increments **may be created within a Sprint**.
- An Increment **may be delivered to stakeholders prior to the end of the Sprint**.
- **The Sprint Review should never be considered a gate to releasing value.**

Therefore:

> **A two-week Sprint does not mean releasing once every two weeks.**

A team can finish a PBI that meets the DoD on day four, deliver it according to appropriate policy, and move on to other work. They do not have to wait for the Sprint Review to be allowed to deliver completed software. At the same time, a Done Increment can be kept hidden from users based on a well-founded rollout decision.

### 9.3. What does Sprint Review inspect if releases happened earlier?

The Sprint Review remains valuable:

- Inspecting the Increment and progress toward the Product Goal.
- Discussing what has changed in the product environment.
- Inspecting new feedback from users and stakeholders.
- Collaboratively determining options and adapting the Product Backlog.
- Reviewing what was learned from releases during the Sprint.

**Releasing before the Sprint Review does not make the Sprint Review useless.** In fact, it grounds the conversation in real usage evidence rather than only a demo in a staging environment.

### 9.4. What does the Sprint Retrospective do with the cadences?

The Retrospective inspects how the Scrum Team works and plans ways to increase quality and effectiveness. For example:

- Why does integration pile up at the end of the Sprint?
- Why is CI frequently red and delaying releases?
- Why is user data missing after enabling a feature?
- Which approval processes create unnecessary queues?
- What makes rollback difficult or puts data at risk?

The Retrospective is **not a place for the PO to accept lowering the DoD to match a release date**. The team seeks improvements in slicing, engineering, collaboration, and risk control.

## 10. Scrum, Kanban, and XP for Different Cadences

### 10.1. Scrum establishes a timeboxed inspect-and-adapt cadence

Scrum is helpful when a team wants a **Sprint Goal, focused planning, a Product Goal, and a formal cadence of events**. Not every Sprint has to be a mandatory release package. At any point during the Sprint, Developers still need to verify software and can create Increments.

### 10.2. Kanban helps manage flow independently of release milestones

Kanban can visualize:

```text
Options -> Ready -> In Progress -> Review -> Verification -> Done
                         WIP 2       WIP 2         WIP 2
```

These columns and WIP limits are **illustrative examples**, not a mandatory board layout.

A team can pull work based on capacity and measure:

- **WIP:** work currently in progress concurrently.
- **Work item age:** how long an unfinished item has been in the flow.
- **Cycle time:** time from start point to completion per measurement policy.
- **Throughput:** number of items completed within a time period.

These signals answer **how work is flowing**; they do not by themselves indicate whether a release is safe or whether the solution is valuable. A Done column full of tickets does not guarantee users received a usable Increment.

### 10.3. XP provides tight technical feedback loops

**Extreme Programming** practices such as TDD, Pair Programming, Continuous Integration, Refactoring, Collective Code Ownership, and Small Releases help:

- Provide early defect feedback while changes are small.
- Share understanding and avoid single-author bottlenecks.
- Keep code changeable.
- Integrate frequently, reducing large change batches.
- Support frequent releases when product conditions are met.

Do not equate **small releases** with "turning on unverified features for everyone." Small batches reduce risk scope, but only help when quality and observability are appropriate.

## 11. Continuous Integration, Continuous Delivery, and Continuous Deployment

These three terms are often mixed up when discussing "release cadence."

| Practice | Focus | Impact on cadence |
| --- | --- | --- |
| **Continuous Integration (CI)** | Integrating changes frequently, automated builds/tests, and fixing integration failures early | Shortens development and verification loops |
| **Continuous Delivery** | Keeping software in a **releasable state on demand** via reliable verification and deployment pipelines | Reduces cost and waiting between Done/ready and release; release timing can be decided by humans |
| **Continuous Deployment** | Changes passing pipeline and policy checks are **automatically deployed to production** without per-change manual approval | Deployment can match change cadence; user release can still be controlled by flags |

**Continuous Delivery does not require automatically releasing every change.** **Continuous Deployment** is about automated deployment; whether a feature is actually turned on for users still depends on configuration and how the system decouples release from deployment.

### 11.1. A possible pipeline sequence

```mermaid
flowchart LR
    A["Small commit"] --> B["CI: build and check"]
    B --> C["Qualified artifact"]
    C --> D["Deploy per policy"]
    D --> E["Release to user cohort"]
    E --> F["Observe behavior and errors"]
    F --> G["Keep, expand, adjust, or disable"]
```

The diagram **does not mean every policy ends in an automated release**. Between C, D, and E there may be human decisions, compliance controls, or business timing windows.

### 11.2. Protecting the shared mainline

When a team wants to increase CI cadence:

- Integrate small changes instead of keeping branches open for weeks.
- Maintain fast tests locally and in CI.
- Distinguish code defects, environment failures, and flaky tests.
- Fix a broken main branch quickly instead of continuing to build on red.
- Keep environment configuration and dependencies reproducible.
- Conduct risk-appropriate reviews without creating unnecessary queues.

**Green CI only confirms that configured checks passed.** It does not replace the DoD, risk-based testing outside the pipeline, release decisions, or user validation.

## 12. Safe Releases Through Multiple Approaches

### 12.1. Big bang vs. partial releases

A **big-bang release** to all users at once may be simple to communicate, but it increases the **blast radius** if a defect appears. Partial releases allow the team to:

- Observe a small group first.
- Limit how many people are affected by an error.
- Adjust before expanding.
- Test value hypotheses under appropriate conditions.

However, partial releases also increase **configuration, segmentation, support, and verification complexity**. Not every product needs every rollout technique.

### 12.2. Common techniques

| Technique | Core idea | Caution |
| --- | --- | --- |
| **Feature flag** | Enable/disable capability via configuration or target group | Inactive code can still affect the system; stale flags create config debt |
| **Canary release** | Expose change to a small group and observe before expanding | Small sample may not be representative; stop conditions needed |
| **Rolling deployment** | Gradually replace running software instances | Old/new versions must remain compatible during overlap |
| **Blue–green deployment** | Maintain two environments/deployment groups and switch traffic | Shared data, migrations, and environment costs can complicate rollback |
| **Phased rollout** | Expand user groups in waves | Requires fairness, support readiness, and criteria to advance |
| **Kill switch** | Quickly disable a risky behavior | Does not replace recovering corrupted data or handling incidents |

Partial rollouts should not be used to **test a feature that already violates minimum quality conditions**. Limited release is not an exemption from security or privacy.

### 12.3. Conditions to ramp from 5% to 100%

An illustrative rollout plan might be:

1. Release to 5% of eligible learners with appropriate support prepared.
2. Observe progress accuracy, authorization errors, API latency, and usage feedback.
3. Check team-agreed alert thresholds against a real baseline.
4. If signals are acceptable, expand to 25% and continue monitoring.
5. Continue expanding or pause/adjust if risks appear.

**5% and 25% are only examples**, not universal optimal thresholds. Choose cohort sizes based on eligible user count, feature sensitivity, defect detectability, and failure impact.

## 13. Feature Flags: Decoupling Release from Deployment Without Compromising Quality

### 13.1. Behavior illustration

Pseudocode, **not production-ready deployment code**:

```text
function resumeLesson(request):
    learner = authentication.verifiedIdentity(request)
    requirePermission(learner, request.courseId)

    if featureFlags.enabled("resume-v2", learner):
        return resumeV2(learner, request.courseId)

    return resumeV1(learner, request.courseId)
```

Key points:

- **Identity must come from a trusted authentication mechanism**, never by trusting a client-supplied ID as verified.
- Both old and new paths must meet applicable quality and access-control standards.
- A flag must have defined targeting, an owner, and a recovery path.
- Testing must cover **flag enabled and disabled** while both paths remain active.
- If a flag alters data or schema, disabling the flag may **not restore the old state**.

### 13.2. Do not let flags live indefinitely

Feature flags need a lifecycle:

1. Create with a clear purpose and review date.
2. Set a safe default.
3. Measure actual state and affected users.
4. Remove the legacy path once rollout completes and risks are addressed.
5. Delete the flag, obsolete tests, and unused configuration.

If each release adds two branches without removing old ones, state combinations grow and verification becomes costly—this itself is a form of **technical debt in release configuration**.

### 13.3. Flags and data require a separate plan

For example, the new version stores multi-device progress in a new table. The team can turn off the v2 UI, but cannot automatically "reverse" records already written under the new schema.

For data changes, teams must verify **parallel compatibility, migration ordering, recovery paths, missing data, and access controls**. The ability to turn off a UI does not equal the ability to roll back data.

## 14. Pre-Release Quality Conditions

Teams should agree on condition layers proportional to risk. An illustrative table:

| Condition group | Question | Example evidence |
| --- | --- | --- |
| **DoD / Increment** | Has the product increment met formal quality standards? | Tests, reviews, integration, and applicable conditions all pass |
| **Security / data** | Is there risk of unauthorized access, data leaks, or irreversible migrations? | Authorization checks, test data, migration plan |
| **Compatibility** | Do old clients and new API versions work during transition? | Contract / integration tests |
| **Observability** | Can errors and user impact be detected? | Metrics, safe logs, alerts, operational dashboards |
| **Recovery** | Can rollout be halted, feature disabled, or rolled back/fixed forward as needed? | Suitable runbook/drills, assigned on-call owner |
| **Support readiness** | Do users and support understand the changes they need to know? | Announcements, guides, cohort enablement conditions |
| **Compliance / regulatory** | Are there mandatory obligations for this product/data type? | Required organizational approvals and records |
| **Value validation** | Is there a plan to measure outcomes once users have access? | Hypothesis, baseline, guardrails, evaluation checkpoint |

This table is a **thinking framework**, not a statement that every bug fix requires eight approval meetings. Verification depth must be risk-based. For software involving money, health, safety, or sensitive data, mandatory conditions must never be skipped to increase release frequency.

### 14.1. Do not turn controls into endless queues

If a simple release always waits on multiple departments for sign-off despite clear verification, the team should examine:

- Which approvals are legal/security requirements?
- Which parts can be standardized into policy and automated evidence?
- Who actually holds decision-making authority?
- Can changes be categorized by risk?
- Can verification conditions be shifted earlier in the development loop?

**Increasing release capability does not mean removing governance**—it means making governance more accurate, transparent, and less wasteful.

## 15. End-to-End Scenario: Three Cadences for "Resume Lesson"

All milestones and numbers below are **hypothetical scenarios** for learning. The Scrum Team runs two-week Sprints, without requiring deployment or validation to happen only on the last day of the Sprint.

### 15.1. Product problem and hypothesis

Learners returning to a course after a break often waste time finding their unfinished lesson.

**Value hypothesis:**

> "If learners see a 'Resume' action that opens the right most-recent lesson, they will start learning faster and abandon less at the lesson-finding step, provided the feature does not lose progress or grant wrong access."

**Guardrails:**

- Do not increase errors opening the wrong lesson/account.
- Do not allow access to course content with expired entitlements.
- Do not increase progress-loss incidents.
- Do not break keyboard/assistive-technology journeys.
- Do not collect personal data beyond legitimate measurement needs.

### 15.2. Illustrative six-week schedule

| Week | Development cadence | Verification/validation cadence | Release cadence |
| --- | --- | --- | --- |
| **1** | Refinement, pick first slice, incremental code/tests | Observe learners finding lessons; frequent unit, API, and CI tests | New feature not yet enabled |
| **2** | Complete first Increment meeting DoD; Sprint Review/Retrospective | Verify A/B authorization, integration tests; stakeholders try Increment | Code may be deployed behind off flag; feature not yet released |
| **3** | New Sprint, address feedback, prepare next slice | Task testing with eligible learners, check support and logs | Enable feature for small group per policy |
| **4** | Continue developing improvements independently of release | Observe time to start right lesson, errors, and feedback; Sprint Review | Decide whether to expand rollout if guardrails hold |
| **5** | Add next value slice if evidence supports it | Verify multi-device data and new hypothesis; CI/DoD continue | Minor bug fixes can be released independently by risk level |
| **6** | Sprint Review and backlog selection from results | Synthesize usage data and remaining open questions | Keep, adjust, expand, or stop feature based on evidence |

**One week does not necessarily equal one Sprint or one release wave.** The table illustrates loops running in parallel and governed by conditions—not by "day 10 must turn on the feature."

### 15.3. Three-lane timeline diagram

```text
                       Week 1    Week 2    Week 3    Week 4    Week 5    Week 6
Development              [First slice + CI] [Improvements + CI] [Next slice + CI]
Scrum                    |---Sprint 1---|    |---Sprint 2---|    |---Sprint 3---|
Technical verification   continuous tests on PR/commit, integration, risk-based checks
Value validation         early obs.    task tests     usage data       synthesis/learning
Release                                small group   expand by signals  new decision
```

The diagram **does not represent exact day-by-day boundaries** and only illustrates that the lanes operate on different cadences.

### 15.4. End of first Sprint, no broad release yet

Developers complete the chosen slice with DoD evidence. The team can still decide to:

- Continue observing a small group before expanding.
- Hold back releasing a part that has not yet met data standards.
- Respect an agreed business milestone for enterprise customers.
- Release minor bug fixes independently when appropriate.

**Not releasing broadly does not mean the team failed to create an Increment.** Conversely, a broad release occurring does not prove the right user need was solved.

### 15.5. What does the Sprint Review learn?

Suppose at the Sprint Review:

- The Increment opens the right lesson according to account and access rights.
- Stakeholders note that the "Resume" label is still confusing for new learners.
- Support notices users often return from the course-list page rather than the detail page.

The Product Owner updates the Product Backlog to consider how the action is displayed. This is **product feedback**, not a quota forcing Developers to open more PBIs.

### 15.6. Post-small-group release: outcome validation

Once the small group has access:

- Observe the rate at which learners complete the task of finding the right lesson.
- Measure time until actually starting study.
- Watch progress and authorization errors.
- Interview both successful and unsuccessful cases.
- Check differences across devices, user segments, and return frequency.

If the button is clicked frequently but users still land on the wrong lesson, **high click counts are not evidence of success**. The team must investigate the cause and update the hypothesis.

## 16. Numbers Example: Output, Verification, and Outcome Differ

Suppose a task-testing group has 20 participants in each condition:

| Hypothetical signal | Before change | After change |
| --- | ---: | ---: |
| People entering the right lesson without assistance | 12/20 | 17/20 |
| Task completion rate | 60% | 85% |
| Median time to start right lesson | 90 seconds | 42 seconds |
| Authorization errors in mandatory test scenarios | 0 | 0 |
| People reporting wrong progress location | 3 | 1 |

**This is illustrative data, not actual research results.**

The observed difference in completion rate is **25 percentage points**. However, one cannot conclude that all learners will improve by exactly 25 percentage points, because:

- The sample is small or unrepresentative.
- The two groups may differ in experience, devices, and study content.
- Some people may have received slightly different guidance.
- Task-learning effects can make subsequent results look better.
- The timeframe is insufficient to assess long-term effects.
- Zero authorization errors in sample tests does not mean all safety risks are gone.

Teams must **combine quantitative, qualitative, and quality verification**. When results are unclear, the team can investigate further rather than prematurely declaring win/loss.

### 16.1. Output is not outcome

- **Output:** built the Resume button, number of Done PBIs, number of commits.
- **Verification:** right lesson, right permissions, integration checks passed.
- **Outcome:** users start the right lesson faster and get stuck less often.
- **Long-term impact:** possibly improved retention or course completion, but requires time and proper measurement methods.

Do not use **release count** or **velocity** as substitutes for user results.

## 17. Adjusting Cadence Based on Uncertainty and Risk

### 17.1. Low uncertainty, low risk

For example, fixing a typo on a public help page. With checks and policy allowing it, the team can develop, verify, and release quickly and closely together. A long outcome-research campaign is unnecessary when the impact is clear and measurement cost outweighs value.

### 17.2. Value uncertainty

For example, a proposal to "add 12 learning charts." The team should observe users and test prototypes **before heavy development**; phased release happens only after a quality slice exists. The validation cadence may need multiple rounds before expanding the backlog.

### 17.3. High technical risk

For example, changing access permissions, payment data, or multi-device progress migrations. The team can still make small commits and integrate continuously, but **broad release cadence** depends on deep verification, recoverability, and mandatory conditions.

### 17.4. Deadline-driven or seasonal domains

A class-registration system has semester peaks. The team can:

- Develop and verify over multiple weeks.
- Rehearse load and migrations ahead of peak traffic.
- Set suitable rollout windows and restrict high-risk changes during peaks.
- Keep an emergency bug-fix path ready when needed.

**There is no inherent contradiction between Agile and scheduled release windows**, provided the team continues learning and adapting frequently and never lets a big release stop feedback.

## 18. When One Cadence Runs Slower Than Another

### 18.1. Fast development, slow verification

Signs:

- Many "code complete" PBIs waiting for testing.
- Integration tests only run at the end of the Sprint.
- Changes accumulate on long-lived branches.
- Testers receive one large batch at a time.

Consequences: WIP rises, defects are found late, root causes are hard to isolate, and Done becomes unpredictable.

Improvements: slice smaller, co-write acceptance examples early, automate repetitive checks, limit WIP, and swarm on the Verification queue.

### 18.2. Fast technical verification, slow release

Signs:

- CI is green and Increments meet DoD, yet wait weeks for a release.
- Many changes queue up in a release branch.
- Release checks are repeated multiple times because batches are too big.

Distinguish **justified waiting** (compliance, hardware, partners, users) from **non-value-adding waiting**. Teams can improve pipelines, shrink release batches, classify risk, or decouple deployment from release—without arbitrarily bypassing mandatory approvals.

### 18.3. Fast release, slow validation

Signs:

- The team enables many features without knowing if users use them as intended.
- Dashboards show only click counts.
- The Product Owner prioritizes new ideas based on gut feeling.
- There are no baselines or guardrails.

Improvements: before release, write hypotheses and measurement plans; after release, combine metrics with interviews/observation; set evaluation checkpoints and stop-investment criteria when evidence is lacking.

### 18.4. Fast validation, development cannot keep up

Users have confirmed the need, but the team is bottlenecked by environments, reviews, coupling, or single-specialist dependencies. Here, adding more interviews is not the fix; the team must improve **change-delivery capability** via WIP control, tests, CI, knowledge sharing, and evolutionary design.

### 18.5. All three cadences are "fast" yet moving in the wrong direction

Optimizing throughput, CI speed, and deployment frequency can lead a team to **rapidly build a low-value product**. Even with zero incidents, still ask: Are users achieving desired outcomes? Is any group being left behind? Are operational costs and reliability sustainable?

## 19. Using Flow Metrics and Release Metrics Properly

### 19.1. Signals per loop

| Loop | Usable signals | What to interpret accurately |
| --- | --- | --- |
| **Development / workflow** | WIP, work item age, cycle time, throughput, blocked time | Describes workflow, does not by itself measure value |
| **Technical verification** | CI duration, flaky tests, regression defects, build failures, risk-based test coverage | Green builds only reflect checks present in the pipeline |
| **Deployment / release** | Lead time for changes, deployment frequency, change failure rate, time to restore | Requires consistent boundary definitions and release/deploy classification |
| **Validation and value** | Task success, time to goal, user feedback, abandonment-causing errors, guardrails | Outcomes depend on multiple factors and often have latency |

Research-backed DORA metrics can help inspect a **system's software delivery capability**, but should follow consistent organizational definitions, never mixing old/new measurement rules and never ranking individuals.

### 19.2. Set consistent start and end points

Examples:

- **Cycle time** of a PBI: from when the team starts work until it meets the defined Done policy, if the team uses that boundary.
- **Lead time for changes:** typically tracks time from code change committed to running in production, per the chosen measurement definition.
- **Deployment frequency:** number of deployments in a period within the selected system scope.
- **Release frequency:** number of times changes are opened to user groups per organizational definition.

**Deployment frequency and release frequency are not the same metric** when feature flags or phased rollouts are used.

### 19.3. Do not optimize one metric while breaking another

Suppose a team increases deployments from once a week to five times a week, but data errors rise and recovery takes longer. That cannot be called an overall improvement.

Conversely, a team reduces release frequency during a sensitive migration phase while keeping fast CI, thorough verification, and a transparent rollout plan; this does not automatically mean they are "less Agile."

### 19.4. Measure value after release

An appropriate dashboard might combine:

- **Primary outcome:** rate at which learners resume the right lesson and time to start a study session.
- **Quality guardrails:** authorization errors, progress loss, support request rate.
- **Product signals:** share of eligible users exposed to/enabling the feature.
- **Release signals:** rollout percentage, errors by version cohort, recovery time.
- **Development signals:** cycle time of the next slice and CI wait time.

When reading data, account for **user samples, release scope, seasonality, and concurrent activities** before inferring causality.

## 20. Coordinating Roles Without Creating Excessive Gates

### 20.1. Product Owner and value

In Scrum, the Product Owner is accountable for maximizing value and effective Product Backlog management. The PO should clarify:

- Which users need the new capability?
- What is the outcome hypothesis?
- When is data sufficient to decide on expansion?
- How do next priorities change?
- Are there business constraints to factor into the release schedule?

The PO **cannot unilaterally declare a PBI that fails the DoD as Done** just to hit a launch date.

### 20.2. Developers and Increment quality

Developers are accountable for creating Increments that meet quality standards. They need to:

- Slice small enough to integrate and verify.
- Clarify acceptance criteria and suitable tests.
- Keep CI cadence trustworthy.
- Surface release/rollback risks early.
- Collaborate with relevant specialists in operations, data, and security.
- Never mask unfinished work with a "code complete" status.

### 20.3. Scrum Master and Scrum Team effectiveness

The Scrum Master supports the Scrum Team's effectiveness and can help surface impediments such as:

- Sprint Review being turned into a mandatory release approval meeting.
- Testing separated and pushed to the end of the Sprint.
- Slow CI lacking ownership/maintenance.
- Single-signature reviews taking days.
- Lack of post-release user feedback loops.

**The Scrum Master is not automatically the approver for every release or the owner of the pipeline.** Release mechanisms must assign practical responsibilities aligned with the organization and system.

### 20.4. Operations, security, UX, and support

Depending on the product, releases require people with authority and expertise:

- **Operations:** environments, observability, alerting, recoverability.
- **Security / compliance:** data risks, mandatory obligation checks.
- **UX / research:** observation methods and outcome evaluation.
- **Customer support:** common issues and points of user confusion.
- **Users / stakeholders:** feedback and evolving needs.

Collaboration should begin **early when risks exist**, not by summoning every group to sign off on release day.

## 21. Decision Process for Release Cadence

A concise decision framework:

### Step 1 — Identify the change and beneficiaries

"What are we releasing? Which learner group receives the change? Which outcome should be observed?"

### Step 2 — Confirm quality and scope

"Which Increment truly meets DoD? Is any data or integration unverified? Are there legal/operational conditions to satisfy?"

### Step 3 — Choose blast radius

"Can we expose a small group fairly, safely, and representatively? Do we have suitable disable/recovery mechanisms? Are there risks even when the flag is off?"

### Step 4 — Define evidence to proceed or stop

"If errors exceed the threshold, who has authority to stop? If outcomes are unclear, how long will we keep observing? What data must be ready?"

### Step 5 — Monitor, adapt, and update the backlog

"Is the release operating stably? Are users completing tasks better? Should we fix, expand, narrow, or stop investing?"

```mermaid
flowchart TD
    A["Increment/behavior change proposed for release"] --> B{"Meets DoD and applicable safety conditions?"}
    B -->|No| C["Do not release yet; clarify and resolve gaps"]
    B -->|Yes| D["Select cohort, timing, and rollout method"]
    D --> E["Verify observability and stop/recovery plan"]
    E --> F{"Release conditions ready?"}
    F -->|No| G["Fix conditions, adjust plan"]
    G --> D
    F -->|Yes| H["Release within selected scope"]
    H --> I["Observe errors, guardrails, and outcomes"]
    I --> J{"Unacceptable risk?"}
    J -->|Yes| K["Stop/roll back per incident response plan"]
    J -->|No| L["Keep, expand, or learn more"]
    K --> M["Adapt backlog and ways of working"]
    L --> M
```

This is a **thinking diagram**, not a prescription to create a new approval bureaucracy. If a severe safety risk arises, execute incident response immediately rather than waiting for a scheduled review meeting.

## 22. Common Misconceptions and Anti-Patterns

| Misconception | Why it is incomplete or wrong | Appropriate understanding |
| --- | --- | --- |
| "Two-week Sprint means releasing every two weeks." | A Sprint is a timebox, not a single forced release schedule. | Create Increments within the Sprint; release based on conditions and capability. |
| "Sprint Review is a release approval gate." | The Scrum Guide does not treat Review as a release gate. | Review inspects the Increment, direction, and stakeholder feedback. |
| "One Sprint has only one Increment." | Multiple Increments can be formed within a Sprint. | Complete slices to DoD as soon as conditions allow. |
| "Not released means the PBI is not Done." | Done belongs to quality standards; release is a decision to deliver to users. | Distinguish a usable Increment from the schedule for enabling capability. |
| "Code complete means ready to release." | Code complete does not guarantee integration, security, or DoD. | Verify full quality and release readiness. |
| "Green CI means validated." | CI checks what is encoded, not full user needs. | Technical verification and value validation complement each other. |
| "Deployed means all learners see the feature." | Feature flags or entitlements can decouple the two events. | Track which groups actually have access. |
| "Feature flags guarantee zero risk." | Disabled code can still affect schema, load, and data. | Test both states and background effects. |
| "Canary needs no testing since it's only 5% of users." | Data or safety risks may be unacceptable for any group. | Meet mandatory quality first, then run controlled rollouts. |
| "Continuous Delivery = auto-releasing every commit." | Always being releasable differs from automatically pushing to production. | Distinguish CI, Delivery, and Deployment. |
| "More deploys equal more value." | Counting activity does not measure outcomes; it can increase incidents. | Combine delivery efficiency with quality and user outcomes. |
| "Every release must pack many features." | Large batches are harder to diagnose and roll back. | Favor small slices balanced against risk and coordination cost. |
| "Verification and validation must be two rigid phases." | Feedback can and should happen at multiple points. | Validate value early; verify technically continuously. |
| "A good demo proves users will like it." | Stakeholder demos do not replace real-use observation. | Measure tasks and outcomes in an appropriate group. |
| "No uplift after one day means failure." | Outcomes have latency and varying usage patterns. | Pick measurement windows matching product mechanics. |
| "Button-click rollback restores all data." | Migrations and new records may be irreversible. | Have a separate data and recovery plan. |
| "If tests are slow, skip them to release fast." | Reduces ability to detect risks. | Improve the pipeline and choose checks by risk level. |
| "The Product Owner can unilaterally waive DoD." | DoD is the quality commitment for the Increment. | Reduce scope or adjust plans; never legitimize incomplete work. |
| "Kanban has no Sprints so it needs no reviews." | Continuous flow still needs feedback and improvement loops. | Choose inspection cadences fitting needs. |
| "Users tried the new feature so it must be valuable." | Usage does not prove the job was completed better. | Validate outcomes and side effects. |

## 23. Checklist for Coordinating the Three Cadences

### 23.1. When planning development

- [ ] Know the **users, need, Product Goal, or outcome** to achieve.
- [ ] Have small slices producing usable behavior.
- [ ] Distinguish stories/PBIs from technical tasks.
- [ ] Have acceptance criteria and key risks identified.
- [ ] Developers budget time for verification and integration, not just coding.
- [ ] Have WIP policies and blocker-handling practices in place.
- [ ] Do not force merge or Done dates to match a demo day if quality is unmet.

### 23.2. When designing the verification/validation cadence

- [ ] Distinguish **verification** and **validation** with clear questions.
- [ ] Have unit/integration/API/E2E tests proportional to risk.
- [ ] Have mechanisms tying CI results to the exact revision.
- [ ] Do not ignore critical flaky tests by rerunning until green.
- [ ] Have a plan for user observation or outcome data when appropriate.
- [ ] Define baseline, eligible cohort, and guardrails.
- [ ] Consider privacy, accessibility, and sensitive data.
- [ ] Distinguish early-stage evidence from firm conclusions.

### 23.3. When preparing a release

- [ ] Increment meets DoD and mandatory safety conditions.
- [ ] Know clearly which environment the change has been deployed to.
- [ ] Know **who will actually gain access** to the feature after release.
- [ ] If using feature flags, tested enabled/disabled states and planned flag cleanup.
- [ ] If doing partial rollout, defined go/stop conditions.
- [ ] Have observability, alerts, and recovery plans proportional to risk.
- [ ] Data/migrations have separate compatibility and recovery plans when needed.
- [ ] Relevant operations/support personnel know what they need to know.
- [ ] Do not treat release as sufficient proof of value.

### 23.4. Post-release and in the Retrospective

- [ ] Review errors, performance, complaints, and risks per released cohort.
- [ ] Measure primary outcomes and guardrails over an appropriate timeframe.
- [ ] Separate seasonality, cohort differences, and concurrent changes when interpreting.
- [ ] Update the backlog from new feedback.
- [ ] Inspect WIP, cycle time, CI duration, lead time, and recoverability.
- [ ] Pick one or two concrete improvements for the next cycle.
- [ ] Remove feature flags or transition paths no longer needed once safe.

Checklists are **conversation tools**, not mandatory bureaucracy requiring identical detail for every change.

## 24. Applied Exercises

### Exercise 1 — Classify the three cadences

A team has the following events:

1. Developers merge code three times a day.
2. CI runs unit and API tests for each PR.
3. The PO observes learners testing a prototype on Tuesday.
4. Production deploys a new build with the flag turned off.
5. On Friday, the feature is enabled for 10% of learners.
6. The next week, the team measures the rate of starting the right lesson.
7. At the end of the Sprint, the team holds a Sprint Review.

Classify each activity as **development, verification, validation, deployment, or release**. Explain which activities can belong to multiple feedback loops.

### Exercise 2 — Sprint does not equal release

A Scrum Team runs two-week Sprints. Increment A meets the DoD on day four. Increment B fails an authorization check at the end of the Sprint. The business wants to release both A and B on the Sprint Review day.

Answer:

- Can A be delivered before the Sprint Review?
- Can B be presented as completed work?
- How is B handled in the Product Backlog?
- If hitting a business milestone is needed, how can scope be adjusted instead of quality?

### Exercise 3 — Distinguish Continuous Integration / Delivery / Deployment

A company automatically builds and runs tests on every PR, then produces a deployable package. Operations staff click a button to deploy when conditions are met. Feature flags allow turning on the feature afterward.

Identify which step belongs to CI, which reflects Continuous Delivery capability, and which part could be automated into Continuous Deployment. Why does **deploy** not always coincide with **release**?

### Exercise 4 — Design validation

The "Resume lesson" feature has passed unit, API, and E2E tests. Write:

1. One value hypothesis for returning learners.
2. One primary outcome and two guardrail metrics.
3. How to define eligible users in the sample.
4. One pre-release observation method and one post-release observation method.
5. Why click count alone cannot be used to draw conclusions.

### Exercise 5 — Canary and data risk

A team wants to migrate progress storage to a new schema, enable the new version for 5% of users, and rely on a kill switch to roll back on errors. Analyze:

- Why disabling the flag may fail to recover data.
- Which client/schema compatibility checks are needed.
- Which rollout stop conditions must exist.
- When fix forward, data recovery, or incident procedures are needed instead of only turning off UI.

### Exercise 6 — Choosing different cadences

Compare two products:

- A: a news website with frequent copy updates and fast fix capability.
- B: a payment system with sensitive data and partner API changes.

Propose appropriate **development, technical verification, validation, and release cadences** for each; list conditions requiring a cadence change. Do not use a single number for both.

### Exercise 7 — Reading metrics without mis-optimizing

Team A deploys five times/day, CI takes 8 minutes, and has frequent incidents requiring rollback. Team B deploys once/week, CI takes 12 minutes, has few incidents, but bundles 20 features per release and gets late user feedback.

Identify **strengths, risks, and missing data** for each team. Propose one small improvement for each team without concluding solely from deployment counts.

### Exercise 8 — Build a six-week schedule

For the "Resume lesson" feature, construct a three-lane timeline covering:

- Development slices and the team's Sprint/flow.
- Unit/integration tests, user observation, and outcome evaluation milestones.
- Cohort release waves, expand/stop conditions, and accountable owners.

Requirement: **do not force every cadence to align with the last day of the Sprint**, and clearly state when an Increment meets DoD yet remains unreleased.

### Exercise 9 — Handling cadence mismatch

Over three Sprints, a team finishes coding fast but waits for QA integration in the last two days. CI is unstable; after release nobody reviews outcome data. Propose:

1. One experiment to reduce WIP or slice PBIs smaller.
2. One improvement to CI quality and early verification.
3. One mechanism for gathering post-release user feedback.
4. How to measure effectiveness and quality guardrails.
5. Review checkpoints in the Retrospective.

### Exercise 10 — Debating with a stakeholder

A stakeholder says: "Sprint Review is release-approval day. If a feature isn't released, the Sprint has no value." Write a short explanation for them distinguishing **Done Increment, Sprint Review, policy-based release, and outcome validation**. Propose how to use the Sprint Review for better decisions instead of a rubber-stamp approval gate.

## 25. Core Summary

**Development cadence** describes how often the team works and creates integratable changes; **verification/validation cadence** describes how often the team checks correctness/safety and tests value hypotheses; **release cadence** describes when changes reach user groups under chosen conditions. **The three cadences can differ, interact, and be tuned to risk, uncertainty, and product goals.**

In Scrum, **the Sprint is an inspect-and-adapt timebox, not a mandatory release date**. A Sprint can produce multiple Increments, and an Increment meeting the Definition of Done can be delivered before the Sprint Review. **Sprint Review is not a release approval gate.** Conversely, a PBI that has not met the DoD cannot be recognized as an Increment merely because a release date arrived.

**Continuous Integration, Continuous Delivery, and Continuous Deployment** differ in goal: integrating frequently, maintaining on-demand releasability, and deploying automatically when conditions pass. Deploying to production is not necessarily releasing to all users; feature flags or partial rollouts can decouple the two events, without skipping quality checks.

Effective Agile teams do not merely maximize commit counts, green tests, or deployment counts. They **deliver small quality slices, gather early technical feedback, collect real-value evidence, release safely, and continuously adapt the backlog**. This is how the three cadences jointly serve **adaptability and user value**, rather than becoming three disconnected schedules.

## References

1. [Ken Schwaber & Jeff Sutherland — The Scrum Guide](https://scrumguides.org/scrum-guide.html), November 2020 edition — Sprint, Increment, Definition of Done, Sprint Review, and delivering Increments before the end of the Sprint.
2. [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Principles](https://agilemanifesto.org/principles.html) — early feedback, frequent delivery of working software, collaboration, and adaptation.
3. [Martin Fowler — Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — frequent integration and automated feedback.
4. [Martin Fowler — Feature Toggles](https://martinfowler.com/articles/feature-toggles.html) — decoupling deployment and feature release, toggle classification, and lifecycle management.
5. Jez Humble & David Farley, *Continuous Delivery: Reliable Software Releases through Build, Test, and Deployment Automation* (2010) — on-demand releasability through reliable pipelines and controls.
6. [DORA — DevOps Research and Assessment](https://dora.dev/) — research and guidance on software delivery performance, metric groups, and systemic improvement.
7. [Kanban Guide](https://kanbanguides.org/english/) — WIP, work item age, cycle time, throughput, and workflow management.
8. Kent Beck & Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd edition (2004) — XP values, continuous integration, testing, and small releases.
9. Jeff Patton & Peter Economy, *User Story Mapping: Discover the Whole Story, Build the Right Product* (2014) — delivering value slices, learning user journeys, and using feedback to prioritize.
10. Eric Ries, *The Lean Startup* (2011) — Build–Measure–Learn loop, hypotheses, and validating value through small experiments.
11. [Agile Alliance — Continuous Delivery](https://agilealliance.org/glossary/continuous-delivery/) — conceptual description and goal of reliable software releases.
