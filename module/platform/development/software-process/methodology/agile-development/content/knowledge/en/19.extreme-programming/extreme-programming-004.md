# Collaborative Planning and Small-Increment Releases

A team building an online learning platform receives a requirement: "Learners must continue studying from where they left off across all devices." If the team creates a detailed three-month plan and waits until all features are complete before reaching users, they may discover too late that learners needed an easy-to-find "Resume Learning" button far more than a complex sync engine. Conversely, if the team merely tries to push a release every day without tests or completion criteria, they risk losing learner progress.

**Extreme Programming (XP) champions planning alongside those who understand product value and delivering small, working, sufficient-quality software to get early feedback.** Those who understand business needs decide what has value and priority; those doing the work explain cost, technical capability, and risks; the whole team negotiates scope rather than turning estimates into commands. Technical practices such as **test-first, continuous integration, simple design, refactoring, and pair programming** make small changes safe to execute.

This lesson belongs to the **Extreme Programming** chapter of the **AGILE_DEVELOPMENT** module. It focuses on **collaborative planning and releasing in small increments**, while connecting with user stories, backlogs, Scrum, Kanban, and workflow metrics to choose appropriate coordination. The goal is not memorizing a rigid release schedule, but building a **short learning loop**: choose value → plan just enough → build reliable software → deliver/release safely → gather feedback → adjust the plan.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how the **Planning Game** and planning cycles in XP help domain experts and Developers make joint decisions.
2. Distinguish responsibilities for **value, priority, and scope** from responsibilities for **estimation, design, implementation, and quality**.
3. Turn a large requirement into **vertical-slice user stories**, each testable and feedback-generating.
4. Build an incremental release plan with **goals, scope, risks, acceptance criteria, and adjustment checkpoints**.
5. Distinguish **iteration, Increment, deployment, release, and outcome**; avoid confusing planning cadence with release schedule.
6. Use capacity data, flow metrics, and product feedback to reprioritize rather than defending initial forecasts at all costs.
7. Apply TDD, CI, refactoring, pair programming, and acceptance testing to protect quality when releasing frequently.
8. Spot anti-patterns: "planning on the customer's behalf," "every feature must ship all at once," "shipping fast by cutting tests," or "measuring productivity by story points."

## 2. Why Does XP Connect Planning with Small Releases?

Software carries uncertainty on at least three fronts:

- **Value uncertainty:** do users need this solution? What is their biggest problem?
- **Implementation uncertainty:** which technologies, architecture, data, and dependencies might impede us?
- **Delivery uncertainty:** how much quality-compliant work can the team actually finish in the coming period?

A long-term plan must assume answers to all three upfront. When assumptions prove wrong, rework cost grows with the amount of unverified work already built. XP responds by **shrinking the distance from a decision to receiving evidence**.

| Operating Mode | When Does Feedback Arrive? | Typical Risks |
|---|---|---|
| Design everything then build all at once | After months of development | Wrong need discovered late, hard integration, huge fix cost |
| Split schedule into iterations without usable software each round | Frequent progress reports, yet user feedback still arrives late | Mistaking short meetings for short learning loops |
| Collaborative planning and delivering quality-compliant small slices | As soon as software is safe enough to try and use | Shrinks size of each bet; priorities can adjust |

**Small releases do not mean half-baked systems or skipping security.** A slice can be narrow in features and target audience yet must be faithful to what it promises. For example, a first release might support resuming only on the same device, yet must still enforce access control and save progress accurately per account.

## 3. XP Mindset Foundation: Values, Feedback, and Technical Discipline

XP is commonly introduced with the values **Communication, Simplicity, Feedback, Courage, Respect**. They apply well beyond coding:

| Value | Expression in Planning | Expression in Releases |
|---|---|---|
| **Communication** | Domain experts state desired outcomes; Developers state risks, capacity, and options | Stakeholders see what is Done, feedback, and feature boundaries |
| **Simplicity** | Pick the least complex slice that still creates real value | Avoid pre-building unvalidated variants |
| **Feedback** | Plans are tested against new learning each cycle | Automated tests, integration, and users respond quickly |
| **Courage** | Report unfeasible scope early; propose dropping wrong assumptions | Fix design, refactor, or halt release when risk is too high |
| **Respect** | Never force implementers into baseless promises; listen to other roles | Never trade away user safety or blame people when an experiment disproves a hypothesis |

XP combines **collaborative practices** and **technical practices**. Holding Planning Game sessions without frequent integration, testing, and release capability leaves feedback loops slow. Having CI and TDD without asking what users need lets a team rapidly build the wrong solution.

## 4. Planning Game: Bringing Value and Feasibility into One Conversation

In classic XP, the **Planning Game** is how business and engineering collaborate to choose scope for a release or work cycle. It is not a game to score wins over the other side, but a **continuous negotiation between what is desired and what is feasible**.

### Two Decision Types to Distinguish

| Decision Group | Who Holds Primary Info & Responsibility? | Typical Questions |
|---|---|---|
| **Product value and priorities** | Customer / empowered domain representative, with needed stakeholders | Which users need this behavior? Which story matters more? What can wait? |
| **Feasibility and technical solution** | Programmers / Developers, coordinating with testing, ops, and specialists | How big is the story? What risks exist? Can it be tested and shipped safely when? |

"Customer" in XP practice means **someone able to make timely business decisions**, not necessarily one person representing every user. In real organizations, this role may be filled by a product manager/Product Owner supported by users, domain specialists, design, support, and stakeholders.

**Never read this as the customer writing a wishlist while Developers are forced to promise dates.** Both sides trade off to select a valuable work set fitting capacity and visible risk.

### A Typical Dialogue Cycle

1. Domain experts express **goals** and **stories** in terms of user behavior.
2. Developers ask about examples, boundaries, test standards, and risks.
3. Developers provide relative estimates/forecasts and highlight unknowns.
4. Business decision-makers **prioritize** by value, urgency, dependencies, and learning opportunities.
5. Both sides negotiate the story set completable within the cycle or release wave.
6. As the team delivers software and gets feedback, **revisit** those decisions.

The Planning Game does not end planning responsibility. **A plan is an updatable forecast**, not a guarantee that every selected story will perform as expected.

## 5. Long-Term Direction and Short-Term Commitment: Two Planning Horizons

XP practice descriptions may mention **release planning / iteration planning** in classic accounts, or **quarterly cycle / weekly cycle** in later editions. Do not turn labels or example lengths into rigid laws: the common thread is **setting product direction over a wider horizon** and **selecting and adjusting immediate work over a near horizon**.

| Horizon | Key Questions | Useful Outputs | What Not to Pretend Is Certain |
|---|---|---|---|
| **Release direction / multi-week** | Which value comes first? What meaningful increments exist? Where are big risks? | Goals, slice order, assumptions, release approach, review points | Exact dates for individual stories weeks away while needs still shift |
| **Short-cycle planning** | With current capacity, which stories go next and can reach Done? How to coordinate? | Prioritized story set, acceptance criteria, actionable plan, blockers to clear | Every task unfolding on the exact predicted hour |
| **Daily coordination** | Where are we blocked? What needs pairing to finish? | Reordered tasks, review/test help, technical feedback | Treating the short-term plan as immutable |

For instance, one team chooses a **one-week** planning cycle while reviewing product direction every **few weeks**. Another uses a different cadence when work types, dependencies, and evidence-gathering times differ. **The right frequency must deliver useful feedback, not just extra meetings.**

### Set Review Checkpoints, Do Not Lock Every Detail

A release plan might mark:

- **Milestone 1:** Learners can resume an unfinished lesson on the same device.
- **Milestone 2:** Learners switch to another device and progress stays accurate.
- **Milestone 3:** Safe handling of offline gaps and update conflicts.

The sequence is merely a **value and risk hypothesis**. If feedback reveals users mostly switch devices, Milestone 2 may move earlier. If data-loss risk is severe, sync mechanics must be verified **before releasing** potentially harmful parts.

## 6. From Large Need to Value-Creating User Stories

A user story expresses a need for shared team discussion, often structured as:

> "As a **[role]**, I want **[behavior/capability]** so that **[benefit]**."

This opens conversation; it does not replace business examples, acceptance criteria, or solution design.

**Large requirement:**

> "As a learner, I want to resume from my latest position across all devices, even on poor connections, so I never lose progress."

This request spans multiple flows, rules, and risks. The team can split it into slices:

| Small Story | Independent Benefit | Not Yet Supported |
|---|---|---|
| **S1 — Resume online on same device** | No scrolling lists to find unfinished lessons | No promise of instant cross-device sync |
| **S2 — Resume from a second device** | Switch devices without manual searching | No promise of offline mode |
| **S3 — Handle two near-simultaneous progress updates** | Prevent data loss from overwrite races | May not cover extended multi-session offline edits |
| **S4 — Resume after connection drops** | More stable experience on weak networks | Scenarios outside published scope still follow policy |
| **S5 — Guidance when lesson finished or access expired** | Users understand next action | Polished UI is not a precondition for enforcing basic access control |

**Important note:** **Mandatory conditions for authorization, data correctness, and safety** must exist in every released slice. S5 may refine helpful messages, yet **access checks cannot be deferred** until S5. If S1 risks corrupting progress across multiple open tabs, fix that risk before opening to affected users.

## 7. A "Small Release" Is a Vertical Slice, Not Splitting Technical Layers

A common mistake is splitting a feature into:

~~~text
Wave A: Create database
Wave B: Write API
Wave C: Build UI
Wave D: Test
Wave E: Users finally try it
~~~

That splits **technical tasks** that may be needed for coordination, yet Waves A–D rarely produce software ready for users. Product learning only starts at E.

A vertical slicing approach:

~~~mermaid
flowchart LR
    A["Learner need:<br/>find unfinished lesson"] --> B["Slice 1<br/>UI + logic + data + tests"]
    B --> C["Small compliant Increment<br/>safe to try"]
    C --> D["Observe learners<br/>and real errors"]
    D --> E["Pick Slice 2<br/>from what was learned"]
    E --> F["Next Increment<br/>still compliant"]
    F -. "Feedback" .-> D
~~~

| Layer-Based Breakdown | Behavior-Based Breakdown |
|---|---|
| "Create progress-read endpoint" | "Learner reopens the exact unfinished lesson" |
| "Create button component" | "Learner finds and uses the Resume action" |
| "Write test scripts" | "Story meets acceptance criteria with needed tests" |

**Technical tasks do not vanish**; they become tasks inside a valuable story executed toward early end-to-end integration. Some standalone technical backlog items or risk experiments still make sense; what to avoid is **calling each technical task a user-value release**.

## 8. Choosing Release Order: Value, Risk, and Dependencies

The easiest story does not automatically go first. The team balances:

1. **User value:** which slice resolves a clearly observed pain point?
2. **Risk of wrong assumptions:** which area could force heavy rework or cause severe consequences?
3. **Learning speed:** which story returns reliable feedback quickly?
4. **Dependencies:** which story needs external APIs, data, access permissions, or decisions?
5. **Cost of delay:** what loses value if not delivered in time?
6. **Safe delivery capability:** does the team have required testing, deployment, and monitoring?

| Slice | Value | Uncertainty / Risk | Illustrative Decision |
|---|---|---|---|
| Same-session Resume button | Easy to verify if learners find lessons faster | Must persist progress to right account | Can prioritize early for suitable user scope |
| Multi-device sync | Vital if users switch devices often | Update conflicts, consistency, access control | Verify risks early; may outrank cosmetic features |
| Custom colors and illustrations | Might make UI look nicer | Low technical risk | Defer if finding the right lesson remains the main problem |
| Prevent data loss offline | Protects experience and trust | High operational risk | Mandatory before promising true offline support |

**Prioritizing a high-consequence unknown** can beat finishing many low-impact stories. Still, avoid turning every unknown into an endless "research until certain" project; run **timeboxed narrow checks** and specify the decision they inform.

## 9. Planning a Small Release: Practical Template

A release plan needs enough clarity for joint decisions, not hundreds of pages.

~~~text
VALUE GOAL
  Which users need what outcome? Why does it matter?

RELEASE SCOPE
  Selected user stories/slices and acceptance criteria.
  Unsupported behaviors must be stated explicitly.

QUALITY STANDARDS
  Testing, data, security, operations, needed documentation.
  Which conditions are mandatory before Done/release?

RISKS AND ASSUMPTIONS
  What could go wrong? What evidence is needed upfront?

CAPACITY AND FORECAST
  Historical data, timeframe, dependencies, uncertainty level.

DELIVERY AND FEEDBACK APPROACH
  Target audience, feature flag/canary if appropriate,
  metrics/observation, rollback plan, support contacts.

NEXT DECISION POINT
  When and who evaluates results to keep, adjust, or stop?
~~~

### First Release Example

**Goal:** Learners with unfinished lessons return to the right lesson faster.

**Scope:** Signed-in learner, course with active access, one unfinished lesson, online on same device; "Resume Learning" button opens the valid saved spot.

**Quality:** Account-level authorization, invalid data handled properly, automated and integration tests, suitable error detection and recovery.

**Not supported:** No claim of offline or real-time multi-device sync.

**Evidence to learn:** Do learners find the button and land on the right lesson? How does navigation time from course page to lesson change? Are there progress-loss bugs?

**Post-feedback decision:** Expand to multi-device, improve usability, or revise product hypothesis.

## 10. From Release Planning to Short Execution Cycles

One XP setup uses one-week cycles; another picks a different rhythm so long as it ships software and creates real learning. An iteration **does not automatically equal a production release**, and one iteration may finish several slices if they meet criteria.

### Before the Cycle

- Business representative presents top-priority stories and rationale.
- Developers state available capacity, in-flight work, risks, and dependencies.
- The team clarifies acceptance criteria and quality boundaries.
- Both sides select a reasonable story set without packing every minute full.

### During the Cycle

- Developers collaborate, integrate continuously, and apply test-first/refactoring where suitable.
- Domain experts answer questions and supply acceptance examples promptly.
- Everyone spots integration failures, blocked tasks, and scope clarifications early.
- Do not wait until cycle end to raise something threatening the release.

### End of the Cycle

- Confirm which stories truly meet acceptance criteria and quality standards.
- Run integration tests, inspect working software, and gather relevant feedback.
- Explicitly note unfinished items, remaining risks, and confirmed/disproved assumptions.
- Business decision-makers update priorities; Developers update estimates and plans.

**A short cycle is a truth checkpoint, not a mechanism that automatically turns sub-standard work into Done.**

## 11. Acceptance Tests and Domain Expert Presence

A core part of collaborative planning is **clarifying what lets users/business accept a story**. Developers can implement technical specs cleanly yet solve the wrong problem if business examples stay vague.

### Story Example

> "As a signed-in learner with active access, I want to reopen my unfinished lesson from the course page so I do not have to hunt for it manually."

**Acceptance criteria discussed through examples:**

~~~gherkin
Feature: Resume unfinished lesson

  Scenario: Learner resumes an in-progress lesson
    Given the learner is signed in and has access to course K
      And the learner has unfinished lesson B with a valid saved position
    When the learner opens course K page and selects "Resume Learning"
    Then the system opens lesson B at the saved position
      And displays no progress data from other accounts

  Scenario: User no longer has access
    Given the learner no longer has access to course K
    When the learner requests to reopen lesson B
    Then the system refuses to return protected content
      And displays an appropriate inaccessible status
~~~

These examples can be **automated as acceptance tests** where helpful, yet more importantly they align business and engineering on **one shared view of behavior**. They do not replace performance, security, resilience, or general quality checks.

### Example Outside the Initial Scope

Domain experts and Developers record together:

> "This release does not support offline resume; when connectivity drops, the system must respond safely and never claim saved if persistence failed."

Stating clear boundaries is **honesty about product capability**, not a lack of agility. Users need to know which behaviors are dependable and which will expand later.

## 12. Technical Discipline Makes Small Releases Safe

XP does not just say "release often." It supplies practices that keep **each small change fast to verify and unlikely to break existing parts**.

| XP Practice | Feedback Loop Created | How It Supports Small Releases |
|---|---|---|
| **Test-first / TDD** | Write small behavioral test before implementing, code, then refactor | Catches misunderstood rules early and cuts regression bugs |
| **Continuous Integration (CI)** | Frequent integration and automated checks on changes | Avoids piling UI/API conflicts until release end |
| **Refactoring / incremental design** | Improve structure while tests hold behavior steady | Avoids designing every future variant upfront before expanding |
| **Pair programming** | Real-time feedback between two people while working | Catches bugs and design choices early; spreads knowledge |
| **Shared code / coding conventions** | Members can safely edit needed areas following rules | Cuts waiting on a single "owner" of a code block |
| **Small releases** | Software reaches users/pilots early | Tests value hypotheses against reality |
| **Energized work / sustainable pace** | Maintainable working rhythm | Avoids endless crunch that erodes long-term quality |

These practices must adapt to real systems and operational demands. Pair programming does not mean two people glued to one keyboard every minute; CI does not assure business correctness if tests miss key cases.

### TDD at the Business-Rule Level

~~~text
Red:
  If learner already finished lesson B, "Resume Learning"
  must not jump to a stale unfinished position inside B.

Green:
  Write minimal code to pick the valid lesson per agreed rules.

Refactor:
  Clarify lesson-selection method, remove duplication,
  keep all prior behavioral tests passing.

Next:
  Add no-progress or locked-lesson cases
  according to agreed priority, quality, and scope.
~~~

Sound engineering practices make **changing ideas less costly**, which makes updating plans from feedback practical.

## 13. Deployment, Release, and Value Feedback Are Not One Milestone

Terms often get conflated:

| Concept | Question | Example |
|---|---|---|
| **Build / integration** | Are changes merged and technically verified? | Green CI for the resume flow |
| **Compliant Increment** | Does software have useful behavior and required quality? | Same-device flow passes acceptance and security tests |
| **Deploy** | Which environment has the build reached? | Code runs in production behind an inactive flag |
| **Release / expose** | Which users may experience the new capability? | Feature turned on for a pilot learner cohort |
| **Outcome** | Did users actually receive benefit? | Correct-lesson reopen and continuation rates improve |

**Frequent deployment does not automatically mean frequent release**, especially with feature flags. A team can deploy to production yet enable features gradually for cohorts to observe and contain risk. Conversely, never claim user value was delivered if the feature sits only on staging.

### Safe Delivery Chain

~~~mermaid
flowchart LR
    A["Small story + acceptance criteria"] --> B["Code, test-first,<br/>CI and review"]
    B --> C["Quality checks<br/>and security gates"]
    C --> D["Safe deploy"]
    D --> E["Release to target audience<br/>/ enable feature"]
    E --> F["Observe users,<br/>errors, and impact"]
    F --> G["Negotiate priority<br/>for next story"]
    G -.-> A
~~~

Products with compliance rules or high risk require extra evidence and approvals. Small increments **limit change blast radius** without permitting safety shortcuts.

## 14. Controlled Incremental Delivery Techniques

| Technique | Purpose | Conditions for Responsible Use |
|---|---|---|
| **Feature flag** | Decouple code deployment from feature activation | Access control, flag cleanup, test both on/off states, error monitoring |
| **Canary / progressive rollout** | Test with small percentage/cohort then expand | Monitoring, stop criteria, rollback capability, avoid harming pilot users |
| **Vertical slice** | Deliver one complete behavior before adding variants | Acceptance criteria, tests, data, security, clear boundaries |
| **Backward-compatible changes** | Evolve APIs/schemas step-by-step without breaking running versions | Compatibility tests and data migration plans when needed |
| **Observability** | Know if feature works and how users are affected | Sufficient logs/metrics, privacy protection, alert responders |
| **Rollback / roll-forward** | Limit impact when a release triggers an incident | Assess cases not easily rolled back, especially data |

Not every story needs a feature flag or canary; pick controls matching risk. An internal tool differs from a payment system. Still, **a release plan must answer "If something breaks, how do we detect and handle it?"**.

### Data Issues Cannot Be Solved by Code Rollback Alone

If a release alters data schemas or writes corrupted progress, reverting application code **does not automatically restore data**. Safe small planning considers migrations, compatibility, backups, bad-data detection, and recovery plans. These can be release prerequisites, not "for next Sprint."

## 15. Forecasting Capacity and Negotiating Scope in XP

The Planning Game needs feasibility data, yet **estimates are not contracts forcing the team to deliver everything at all costs**.

### How to Use Historical Data?

Teams can consult:

- **Done stories** per cycle when item size/type stays fairly consistent.
- **Throughput** and **cycle time** to see workflow variability.
- **WIP / work in progress** to see how much capacity is tied up unfinished.
- **Available capacity** given leave, incidents, user support, dependencies, or learning.
- **Quality and rework:** is the pipeline stable, or are production bugs and rework spiking?

| Illustrative Data | Helpful Interpretation | Misuse to Avoid |
|---|---|---|
| Last three cycles completed 4, 5, 3 small stories | Variability exists; consider realistic capacity and small scope | "Next cycle must do 4 stories, no exceptions" |
| One story waiting in test for 8 days | Need to clear bottleneck instead of pulling more work | "Developers must type faster" |
| Probabilistic range forecast with 80% confidence | Factor risk into priority and timing choices | "Promised that exact date for sure" |
| Small release receives low value feedback | Learn hypothesis failed; consider pivoting | "Already started, must finish whole roadmap anyway" |

Numbers are **examples**. There is no universal story-point or throughput standard. Story counts help only when items are roughly similar; story points, if used, are an internal convention and **must never compare individual productivity**.

### Fixed Time, Responsible Scope Negotiation

With fixed short cycles, the healthy approach is **keeping the feedback cadence and re-selecting scope by value and risk**, rather than working endless overtime to finish everything initially listed. Quality and mandatory obligations remain intact.

When a **true contractual deadline** exists, business authorities and Developers must clarify trade-offs early: trim optional variants, switch approaches, add support, or renegotiate timing. Legal, safety, or security conditions cannot be dropped just to protect a calendar date.

## 16. End-to-End Scenario: Three Releases for "Resume Learning"

The scenario below is a **teaching example**. Hypothetical times, capacities, and outcomes are neither universal standards nor real project metrics.

### 16.1. Initial Conversation

**Product owner:** "We want learners to resume lessons from any device so they don't abandon courses. I hope we can get a usable version early."

**Developer:** "We can deliver a single-device flow early. Multi-device sync risks overwrites, so it needs parallel verification. Access checks and accurate progress saving must be in from release one."

**Tester:** "I'll work with everyone to define examples for in-progress, completed, expired access, and invalid data. We need clarity on which branches are promised in release one."

**Product owner:** "Then release one prioritizes helping learners find their unfinished lesson; after observing, we'll evaluate device switching and decide expansion."

The core point is both sides **jointly selecting a buildable, verifiable outcome**, rather than just asking each person how many days the whole epic takes.

### 16.2. Illustrative Release Roadmap

| Release | Learner Value | Key Stories & Risks | Evidence to Decide Next |
|---|---|---|---|
| **R1 — Narrow-scope resume** | Unfinished learners find their lesson immediately on same device | End-to-end UI–API–data; mandatory auth and correctness | Task observation, right-lesson open rate, progress incidents |
| **R2 — Resume on second device** | Learners switch devices and see accurate progress | Auth, consistent read/write progress, concurrent update tests | Cross-device success rate, sync errors, latency |
| **R3 — Disrupted-network experience** | Learners know save state and recover when reconnected | Retries, data conflicts, error observability, offline limits | Data-loss incidents, recovery reliability, weak-network feedback |

Order can change if data reveals new priorities. **R1 must not ship if it breaches permissions or risks losing data within its promised scope.** R2 likewise cannot skip conflict testing merely to hit a date.

### 16.3. Planning R1

**Goal:** Learners return to their active lesson without manual searching.

**Selected small stories:**

1. Authorized learner opens exact unfinished lesson from the course page.
2. When no progress exists, system shows a valid start action if within R1 scope.
3. System logs needed events and errors to gauge effectiveness with privacy controls.

**Execution:** Confirm acceptance examples → build minimal API–UI path → run integration and security tests → observe in suitable environment → limited release if safe.

**Boundaries:** No promise of offline or multi-device sync in R1. Must enforce access control and fail safely on invalid data.

### 16.4. New Information Mid-Cycle

On day three, Developers discover that switching lessons quickly lets an older session overwrite newer progress. This is a **correctness issue in what is being built**, not an "edge case for later."

The team decides to:

1. Pause decorative UI work to reproduce the bug.
2. Add anti-overwrite tests matching an agreed data mechanism.
3. Pair Developers on the API and run CI.
4. Update the R1 forecast and inform product decision-makers if optional variants need trimming.
5. Release only once required quality standards are met.

This is **adaptive collaborative planning**: business prioritizes value, Developers handle technical resolution, and both negotiate scope when new evidence arrives.

### 16.5. After R1: Do Not Over-Infer from "Shipped"

Suppose in a small trial cohort, many learners find the button faster, yet some are unsure exactly where "Resume Learning" will land them. The team should:

- Check whether the trial sample represents target users.
- Separate **usability** gains from claims that **long-term retention** jumped.
- Keep/adjust design based on grounded observation.
- Evaluate whether R2 is genuinely the next highest need.
- Audit data errors, privacy, and performance before expanding rollout.

Never treat "R1 shipped" as proof users want everything left on the roadmap.

### 16.6. When R2 Proves Harder Than Expected

If concurrent-update tests show sync logic risks losing progress, an appropriate response is **narrowing the trial or keeping the feature flag off**, completing tests, and revising forecasts. Never mark R2 complete simply because two devices render identical screens.

### 16.7. Story Summary

Three releases are **three opportunities to learn and manage risk**, not three equal slices of a coding checklist. Value comes from used behavior, reliable quality, and better-informed next priorities.

## 17. Reducing Organizational Dependencies to Keep Feedback Loops Short

Even when Developers practice TDD and CI, delivery stays slow if they wait on environments, approvals, or answers from other departments. Collaborative planning must inspect the **end-to-end value chain**.

### Dependencies That Commonly Lengthen Learning Loops

| Dependency | Signs | Coordinated Action |
|---|---|---|
| **Domain answers** | Developers wait days to learn a rule | Arrange frequent participation by empowered decision-makers; use clear acceptance examples |
| **Design & user research** | Unusable flow discovered only after feature is built | Discuss prototypes early; run task observations with suitable users |
| **Test environments** | Days lost each week waiting for staging | Improve safe access, test data, and environment provisioning |
| **Other APIs / systems** | Integration breaks right before release | Agree on contracts early, run compatibility checks, maintain cross-team links |
| **Security / compliance** | Safety reviewed only after code is finished | Bake mandatory policies into design, tests, and plans from the start |
| **Deployment / observability** | Code runs yet nobody knows who uses it or what fails | Suitable CI/CD, observability, rollback, and clear ops ownership |

Organizational managers act to **protect team capacity, clear dependencies, and enable safe delivery**—never to hijack technical solution picks or business priorities.

### Do Not Confuse "Cross-Functional Team" with "Everyone Does Everything"

To ship small increments, the team needs **access** to skills spanning an end-to-end slice: domain insight, development, testing, design, and operations. One person need not master all of them. Pair programming, reviews, and working alongside specialists cut wait times while preserving quality.

## 18. Measuring to Learn: Does Delivering Fast Actually Create Value?

A team can raise deploy counts while simultaneously raising bugs. Another closes more tickets by chopping work tiny while users still wait for one usable flow. Hence measure **flow, quality, and value**, not just release counts.

| Metric Group | Examples | Questions to Answer | Pitfalls to Avoid |
|---|---|---|---|
| **Workflow** | Throughput, cycle time, WIP, work item age | Where is work blocked? Do slices reach Done faster? | Comparing ticket counts when slicing granularity changed |
| **Delivery capability** | Lead time to usable environment, deploy frequency | How fast are technical/release feedback loops? | Forcing deploy counts up by skipping safety |
| **Quality** | Regressions, production bugs, data incidents, recovery time | Do small changes keep software reliable? | Closing bugs prematurely to pretty up metrics |
| **Product feedback** | Task completion, right-lesson open rate, time-to-find, qualitative feedback | Does the solution help learners reach goals? | Treating click counts as certain proof of value |
| **Team health** | Interruptions, overtime, overload, learning time | Is the planning and release pace sustainable? | Treating "100% busy" as optimal |

### Example of Contextual Metrics Reading

Suppose over four weeks:

- Deploys rise from once/month to several times/week.
- Small-story cycle time drops.
- Yet user reports of lost progress jump noticeably after release.

You cannot conclude "XP succeeded because deploys are frequent." Investigate sync tests, rollout practices, data, and release gates. **Quality is part of fast delivery capability**, not a goal tradeable for speed.

### Distinguish Metrics by Work-Item Granularity

If one story previously held the whole "Resume Learning" flow and is now split into ten technical tickets, ticket-based throughput can surge while **time to user value stays flat**. Keep work-item and Done definitions consistent when measuring, and disclose any counting changes.

## 19. How Does XP Relate to Scrum and Kanban?

XP, Scrum, and Kanban can complement one another, yet **are not interchangeable labels**.

| Aspect | Extreme Programming (XP) | Scrum | Kanban |
|---|---|---|---|
| **Focus** | Close customer–tech collaboration to build, test, deliver small changes | Scrum Team creates value per Sprint via goals and inspect/adapt | Define, operate, and improve workflow |
| **Planning style** | Planning Game, business–tech story negotiation, short cycles | Sprint Planning (Why–What–How), Product Backlog, Sprint Goal | Pull/replenishment policies, priorities, WIP limits |
| **Feedback style** | Test-first, CI, domain engagement, small releases | Daily Scrum, Sprint Review, Sprint Retrospective, intra-Sprint learning | Flow metrics, WIP, SLE, feedback cadences |
| **Quality** | Explicit engineering practices: TDD, refactoring, pair programming, CI | Increment must meet Definition of Done; framework does not mandate TDD | Quality expressed via standards, Done policies, and flow signals |
| **Cadence** | Weekly or chosen planning cycle | Fixed Sprint, one month or less | Continuous pull, review cadence as needed |

### Combining Inside a Scrum Team

A team can use **Sprint Planning** to agree on a Sprint Goal, have Developers select PBIs with the Product Owner, and apply **TDD, CI, pair programming, and refactoring** from XP to craft small Done Increments. Inside the Sprint, Kanban **WIP limits and work item age** prevent opening too much work and expose bottlenecks.

Using XP **does not erase** Product Owner, Developer, and Scrum Master accountabilities in Scrum. Kanban practices likewise do not replace the Sprint Goal. Each practice answers a specific question: **what value, how safely, how is work flowing, and what do we learn next?**

### A Kanban Team Needs No Sprint to Use XP

A product-support team can pull work continuously via Kanban while still building every change test-first, integrating continuously, and releasing in small pieces. The team needs a way to clarify value and business ownership; **Sprint Planning is unnecessary if not doing Scrum**.

## 20. Common Anti-Patterns

### 20.1. Fixing Release Date Upfront, Then Forcing Estimates to Fit

**Consequence:** Developers hide risks, drop tests, or conceal unfinished work.  
**Fix:** Clarify whether dates are targets or obligations, present conditional forecasts, negotiate scope by value, and protect quality standards.

### 20.2. Business Writes Full Solutions; Developers Just Take Tickets

**Consequence:** Missing early technical feedback and missed simple-slice options.  
**Fix:** Business defines problems and priorities; Developers co-analyze feasibility, solution choices, and risks.

### 20.3. Developers Pick Priorities Because They "Know Tech Better"

**Consequence:** Backlog drifts toward fun or easy engineering away from user needs.  
**Fix:** Discuss with evidence, keep costs transparent; business authority owns value decisions.

### 20.4. Splitting Releases into UI/API/Database Layers

**Consequence:** Tasks finish each wave while users get zero usable behavior.  
**Fix:** Split into **vertical slices** spanning needed layers and passing acceptance tests.

### 20.5. Over-Detailing Months Ahead Before Feedback Exists

**Consequence:** False certainty and high plan-maintenance overhead.  
**Fix:** Keep goals, learning milestones, and relative order at distant horizons; detail only near-term work.

### 20.6. Calling Every Daily Deploy a Valuable Small Release

**Consequence:** Counting builds/deploys as success even when features sit disabled or unused.  
**Fix:** Distinguish build, deploy, release, Increment, and outcome; measure what actually informs learning.

### 20.7. Cutting Tests to Boost Release Frequency

**Consequence:** Regressions and data incidents mount, eventually slowing learning loops.  
**Fix:** Test-first, CI, reviews, valuable automation, suitable rollout and recovery mechanisms.

### 20.8. Picking Easy Stories Just to Inflate "Velocity"

**Consequence:** Major value and technical risks sit unresolved.  
**Fix:** Order by value, uncertainty, dependencies, and impact; never use story points to rank individuals.

### 20.9. Everything Is "Urgent," Leaving Zero Room for Quality

**Consequence:** Plans get constantly disrupted; technical debt and bugs pile up.  
**Fix:** Clear priority policies, reserved capacity for incidents/improvement, WIP limits, transparent trade-offs.

### 20.10. Gathering Feedback Yet Keeping the Roadmap Unchanged

**Consequence:** Shipping many small pieces without learning; merely slicing the wrong build smaller.  
**Fix:** Tie each release to value questions, metrics/observation, decision owners, and priority updates.

### 20.11. Using Spikes for Open-Ended Research

**Consequence:** Lots of technical docs, scarce usable software.  
**Fix:** Set timeboxes, explicit questions, and sufficient-evidence criteria; afterward decide to build a slice, narrow-test further, or stop.

### 20.12. Treating a Narrow Pilot as License to Harm Users

**Consequence:** Shipping to "just a few users" with data leaks or billing errors.  
**Fix:** Narrow feature scope and pilot audience while still guarding safety, correctness, and privacy.

## 21. Workshop: Building an XP Plan in 60 Minutes

This is an **illustrative group exercise**, not an official mandatory XP timebox.

| Stage | Suggested Time | Activity | Output |
|---|---:|---|---|
| **1. Goal & audience** | 10 min | Product owner explains need, value, and constraints | Product goal, hypotheses to learn |
| **2. Rapid story mapping** | 10 min | Map main flow, alternate branches, edge conditions together | Map of deliverable behaviors |
| **3. Vertical slicing** | 10 min | Developers and business split by flow, rule, risk | List of verifiable vertical stories |
| **4. Feasibility** | 10 min | Developers share estimates, capacity, dependencies, quality gates | Risks and conditional forecast |
| **5. Pick first release** | 10 min | Business prioritizes; group negotiates scope | Usable behavior story set with clear boundaries |
| **6. Feedback plan** | 10 min | Define tests, deployment, metrics, adjustment checkpoints | Execution and user-learning plan |

**Evaluating the workshop:** Success is not the most index cards. The team must answer:

- What **complete behavior** do users receive after release one?
- Which quality conditions are mandatory and who verifies them?
- What is the biggest risk, and how will we detect it early?
- If capacity falls below forecast, which **variants** can defer while keeping core value?
- Once release one is used, **what evidence** guides the next release?

## 22. Case Exercises and Hints

### Exercise A — Who Should Decide What?

In the Planning Game:

1. Business wants reminder emails first, yet interviews show learners mostly struggle to find their lesson again.
2. Developers discover offline sync risks overwriting data.
3. A manager demands taking 30% more story points because "last cycle was too light."
4. A tester notices missing expired-access scenarios.

Classify decisions into **value/priority**, **technical solution/estimate**, **mandatory quality**, and **organizational decision**, then propose how to discuss them.

**Hint:** The product value owner must revisit priorities based on user data; Developers evaluate risks and propose approaches; authorization is mandatory, not optional; story-point targets cannot substitute for real capacity.

### Exercise B — Splitting an Epic into Three Releases

Epic: "As a shopper, I want to apply promo codes during checkout to pay the right discounted amount."

Propose **three valuable slices**, for example:

1. Apply one valid code type under basic rules, displaying accurate discounted total.
2. Add a second discount-rule group and helpful error messages.
3. Add single-use enforcement or concurrent-checkout conflict protection **if those cases cannot occur inside release one's scope**.

**Critical condition:** If single-use codes or miscalculation risks already exist in release one, **do not defer those controls**. State allowed pilot conditions, correctness safeguards, and why slice one is safe to ship.

### Exercise C — Choosing a Release Under Tight Capacity

A team has six priority stories; the past three cycles finished 3, 5, and 4 small stories, yet next cycle two people must handle incident support. One story has an uncertain API dependency.

Tasks:

- Select a **valuable story set** for the upcoming release/cycle.
- Explain why a 3, 5, 4 history does not guarantee finishing four stories.
- Propose how to handle the dependency or run a timeboxed spike with specific questions.
- Describe how to negotiate if the Product Owner still faces a business deadline.

**Hint:** Forecast from actual capacity, favor small Done slices, protect quality time, and adjust with fresh data.

### Exercise D — Writing Acceptance Criteria and a Safe Delivery Plan

Story: "Signed-in learners can resume an unfinished lesson from the course page."

Write at least three Given–When–Then examples covering:

1. Active access and valid saved position.
2. Expired access.
3. Invalid or stale progress data.

Then identify additional technical tests, release gates, monitoring metrics, and user-feedback methods. Avoid relying on one passing UI test to claim the system is safe.

### Exercise E — When Feedback Disproves an Assumption

R1 shipped safely to a small group. Results: learners find lessons faster, yet seven-day return rates show no clear gain; many mention trouble finding the right *next* lesson.

What do you do with the R2/R3 plan?

**Hint:** Check data reliability and observation windows, research real behavior, and evaluate whether the new need outweighs multi-device sync. Value owners and Developers renegotiate priorities instead of sticking to the roadmap just because it was scheduled. Do not infer from a small sample that all users behave identically.

## 23. Checklist for Collaborative Planning and Small Releases

- [ ] Identified **users, problem, and value to validate**, not just a feature list.
- [ ] Someone makes **timely business decisions**, backed by real user feedback.
- [ ] Developers can openly share estimates, risks, dependencies, capacity, and technical options.
- [ ] Value and feasibility choices are **negotiated**, not dictated one-way.
- [ ] Large needs are split into **vertical user stories**, not isolated UI/API/database tickets.
- [ ] Every initial release delivers **usable behavior** and teaches something new.
- [ ] Unsupported scope is stated explicitly; no generic promises when only one case works.
- [ ] Mandatory rules on **authorization, data, security, correctness, and compliance** are never wrongly deferred.
- [ ] **Acceptance criteria** and tests exist to verify behavior.
- [ ] CI, test-first/TDD, review/pairing, refactoring, and integration are treated as delivery capacity.
- [ ] Deploy/release plans include monitoring and incident recovery conditions.
- [ ] Distinguished **Increment, deploy, release, and outcome**.
- [ ] Users interact with software early within safe bounds to provide feedback.
- [ ] Multi-week plans note **assumptions and learning checkpoints**, while near-term plans are actionable.
- [ ] Throughput/cycle time are read in context; story points are never forced into individual KPIs.
- [ ] Mechanisms exist to adjust **priority, scope, approach, or timing** based on evidence.
- [ ] Never declare Done or release if mandatory tests fail.
- [ ] Ways exist to keep a sustainable pace and cut dependencies that slow feedback loops.
- [ ] After each release, make a **next decision**: expand, refine, investigate further, or stop.

## 24. Further Reading and Summary

- [Manifesto for Agile Software Development](https://agilemanifesto.org/): values and principles for early delivery, customer collaboration, feedback, and adaptation.
- Kent Beck and Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd ed. (2004): XP values, Stories, Weekly Cycle, Quarterly Cycle, Test-First Programming, Continuous Integration, Pair Programming, and Incremental Design.
- Kent Beck, *Extreme Programming Explained: Embrace Change* (1999): early XP practices and thinking, including the Planning Game, Small Releases, and testing.
- [The Scrum Guide](https://scrumguides.org/): Product Backlog, Sprint Goal, Sprint Backlog, Increment, and Definition of Done when pairing XP with Scrum.
- [The Kanban Guide](https://kanbanguides.org/): workflow, WIP, throughput, cycle time, work item age, and Service Level Expectation.
- Jeff Patton, *User Story Mapping* (2014): mapping user journeys to identify valuable release slices.
- Jez Humble and David Farley, *Continuous Delivery* (2010): testing, integration, deployment, and risk-management capabilities keeping software releasable.

**Core takeaway:** Collaborative planning in XP brings **value owners** and **implementers** into one evidence-based selection process. Small releases put **real, quality-compliant behavior** in front of users early to test assumptions. The two truly serve Agile only when linked by **technical discipline, transparent scope, trustworthy feedback, and willingness to adapt plans**. The goal is not maximizing release counts or Done tickets, but **delivering sustainable value and learning fast at controlled risk**.
