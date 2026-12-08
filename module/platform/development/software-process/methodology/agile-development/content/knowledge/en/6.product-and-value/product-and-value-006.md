# Distinguishing Prototype, Minimum Viable Product (MVP), and Usable Increment

A team building an online learning platform wants to check whether learners need a "resume in-progress lesson" feature. Three proposals emerge:

- The designer creates clickable screens to observe whether learners spot the "Continue" button.
- The product manager proposes opening one real course to a small cohort, just enough to see if learners return and finish lessons.
- The engineering team finishes saving progress reliably, integrates it with the existing system, and satisfies quality standards before making it available.

The three proposals are closely related yet **serve different purposes**. The first leans toward a **prototype**, the second describes a **minimum viable product (MVP)** approach, and the third describes a **usable increment**.

Understanding the difference prevents two common mistakes: investing heavily before knowing whether users need the solution, or pushing an unfinished, poor-quality trial to users just to label it an "MVP."

This lesson sits in the **Product and Value** chapter of the **AGILE_DEVELOPMENT** module. Agile emphasizes early feedback, incremental product delivery, and continuous improvement. Prototypes, MVPs, and increments therefore act as complementary lenses helping teams decide **what to learn, what value to validate, and what software can be shipped**. Practices around user stories, backlogs, Scrum, Kanban, XP, and flow metrics all support those choices.

After this lesson, you will be able to:

1. Explain the purpose, audience, fidelity/completeness, and evidence produced by a prototype, an MVP, and an increment.
2. Distinguish **testing an idea**, **validating value**, and **putting software into use**.
3. Pick the right form based on unanswered risks and validation cost.
4. Write a user story, acceptance criteria, and feedback plan for a small incremental slice.
5. Spot misconceptions such as "MVP means buggy software," "prototypes always require code," or "an increment only exists once released."

## 1. Three Questions Leading to Three Concepts

A fast way to separate them starts with **the question that needs answering**:

| Concept | Core question | Desired outcome |
| --- | --- | --- |
| **Prototype** | "Is this idea or interaction clear, feasible, or likely to address the problem as expected?" | Catch flawed assumptions early; learn about the solution before full investment. |
| **MVP (minimum viable product)** | "Does a smallest useful, reliable version generate meaningful behavior or value outcomes with target users?" | Evidence of value, demand, behavior, or product direction viability in a real context. |
| **Usable increment** | "Is the new capability integrated, meeting completion standards, and usable alongside the current product?" | A quality-compliant product step forward, ready to inspect or release as decided. |

Avoid ranking these three into rigid "quality tiers." A prototype can look visually polished yet process no real data. An MVP may serve a small cohort yet must be safe enough for its test purpose. An increment can be technically complete while still having validated no business hypothesis.

**Key point:** Prototypes and MVPs primarily concern **learning and validation goals**, whereas an Increment in Scrum emphasizes **the state of software being complete, integrated, and usable**.

### Comprehensive Comparison Table

| Criterion | Prototype | MVP | Usable increment |
| --- | --- | --- | --- |
| Primary purpose | Explore ideas, design, interactions, or technical feasibility. | Validate value hypotheses with real users via a product or service form usable in practice. | Deliver a product step meeting completion standards. |
| Central question | "Should and can we build it this way?" | "Do users receive enough value to use or keep using it?" | "Is this piece finished to standard and properly integrated?" |
| Test audience | Representative users, experts, teammates—depending on hypothesis. | Target users under conditions real enough to observe meaningful behavior. | Development team, stakeholders, and possibly users when deployed. |
| Completeness | Ranges from paper sketches to working technical models. | Minimum in **scope**, usable and trustworthy enough for the test scenario. | Satisfies Definition of Done or equivalent completion standards. |
| Real systems & data | May be simulated; limits must be stated explicitly. | Usually requires real experience or real value delivery; may include controlled manual steps. | Integrated changes verified against product quality standards. |
| Feedback methods | Task observation, interviews, interaction trials, technical checks. | Usage tracking, retention, user outcomes, demand signals. | Testing, usability checks, operational monitoring; live feedback if released. |
| Possible outcomes | Revise design, change hypothesis, discard idea, run another test. | Continue investing, pivot direction, shift target audience, or stop. | Accumulates into a fuller product; candidate for release. |
| Broad release | Not the default goal. | Broad release not required; often limited for learning. | Releasable, though **Done does not automatically mean released**. |
| Common mistake | Mistaking a mockup for production-ready commitment. | Calling a broken or unsafe feature "minimum." | Treating "coding finished" as an Increment before integration or DoD. |

These columns reflect **typical purposes**, not prohibitions against combining them. An MVP test may start with a prototype, or be realized through one or more Increments meeting completion standards.

## 2. Prototype: Clarifying Ideas Before Building in Full

A **prototype** is an artifact helping participants visualize, interact with, or test a solution hypothesis. It can be a hand-drawn sketch, wireframe, clickable screen, business-flow simulation, technical model, or experimental code.

Prototypes bring two major advantages:

1. **Low cost of change:** a layout can be revised in minutes rather than updating UI, APIs, databases, and production test suites.
2. **Surfacing what is hard to explain verbally:** users can try interacting, show what they expect, and let the team observe where confusion occurs.

### 2.1. Levels of Prototype Fidelity

| Form | Example | When to use |
| --- | --- | --- |
| **Low fidelity** | Flow diagrams, paper sketches, grayscale wireframes. | Interaction flow, concepts, labels, or step order remain unclear. |
| **Medium fidelity** | Linked clickable screens with clear example data. | Testing navigation, message clarity, and workflow steps. |
| **High fidelity** | Realistic interactive simulation with state transitions and realistic content. | Observing detailed experience before committing to implementation. |
| **Technical prototype** | Experimental code testing API integration, sync models, or algorithms. | Unclear whether technical solution is feasible, fast enough, or compatible. |

*Fidelity* describes how closely it resembles the expected product, **not** production readiness. A very realistic mockup may still lack persistence, authentication, authorization, monitoring, or error handling.

### 2.2. How to Run a Prototype Test

Suppose a team is designing "resume learning." They compare two layouts: a "Continue" card at the top of the home page vs. a "Continue from 12:35" button inside the course list.

They invite several people matching the target learners and assign a task:

> "You watched part of a video yesterday. Open the exact lesson to pick up where you left off."

Observers note:

- Do learners figure out how to start the task?
- Which item do they try first, and do they misread any labels?
- Do they understand what clicking "Continue" will do?
- Where do they hesitate or ask for help?

Afterward, the team asks why learners chose as they did, refines the prototype, and tests again. Do not immediately jump from "three out of five preferred A" to a firm conclusion for all users. Small samples excel at **uncovering usability problems**, not estimating population-wide percentages accurately.

### 2.3. Prototypes Do Not Need Release and Are Not Increments

A prototype need not meet operational production standards. What matters is clarity about **what it includes and what it omits**. If data is mocked, say so. If clicking "Pay" merely changes screens without processing money, never present it as a live transaction.

A prototype may be discarded once learning is complete. Occasionally parts of the idea or code are reused, but only after evaluation, integration, testing, and meeting applicable quality standards.

**Further distinction:** A *Proof of Concept (PoC)* typically focuses on **"can a technical approach work?"** A PoC may be an experiment or technical prototype, whereas UI prototypes examine how users understand and interact with a solution. Organizations use these terms flexibly, so always state the exact hypothesis under test.

## 3. MVP: The Minimum Version Enough to Learn About Real Value

**MVP — Minimum Viable Product** is an approach to creating the smallest version or experience **sufficient to test an important product value hypothesis through meaningful behavior or feedback from target users**.

MVP is a widely used product development and Lean Startup concept, not a mandatory Scrum artifact. Wording varies across organizations, yet the shared aim is **learning early enough to lower the risk of building something nobody needs**.

### 3.1. "Minimum" Means Minimum Investment Scope

A strong MVP strips out features not serving the hypothesis under test. It does not require polished visuals, dozens of settings, or handling every future product edge case.

However, "minimum" never means:

- Skipping data security and access permissions.
- Accepting silent data loss or incorrect billing without controls.
- Hiding the limitations of the trial version.
- Publishing unverifiable success metrics.
- Exposing users to harm without appropriate safeguards.

**Viable** must be understood within the **trial context and target audience**: reliable enough, accurate in core function, and safe enough for target users to receive real value within the defined scope.

### 3.2. An MVP Needs a Falsifiable Hypothesis

Example of a weak hypothesis:

> "If we build an online learning platform, users will like it."

It leaves unclear how "like" is observed, for whom, and under what conditions.

A stronger example:

> "Among Java beginners given a three-mini-lesson track with exercises and resume progress, a large enough share will finish lesson two in week one to justify continuing investment."

Define decision criteria upfront grounded in real context, for example:

- **Target user group:** Java beginners enrolled in the pilot program.
- **Minimum value:** ability to start, study, do exercises, and resume progress.
- **Signals:** learning activation count, lesson-two completions, friction feedback.
- **Thresholds and timeframe:** agreed by the team based on product context, expected sample, and experiment cost; there is no universal "standard MVP percentage" across projects.
- **Decision:** expand, adjust the solution, or stop if the hypothesis is unsupported.

An MVP does not answer every question about a market. It reduces uncertainty **for the chosen hypothesis**.

### 3.3. Common Forms of MVP

| Form | How it works | Types of hypotheses tested |
| --- | --- | --- |
| **Bounded live product flow** | Enable one complete capability for a small user group. | Will users adopt, complete tasks, and return? |
| **Concierge MVP** | Team members manually deliver part of the service transparently. | Is the need real; what support creates value? |
| **Wizard of Oz MVP** | Front-end looks automated while humans execute behind the scenes with safeguards. | Do users want the service outcome before automating? |
| **Signup or interest flow test** | Present value proposition and observe real commitment actions; full product may not exist yet. | Is there initial signal of demand or messaging resonance? |

An interest signup page usually gives only an **early demand signal**; it does not prove users will be satisfied, pay, or stay long-term. Some teams therefore call it a *smoke test* or pre-MVP check. When using the "MVP" label, state explicitly what product or experience was actually delivered.

With Concierge or Wizard of Oz approaches, avoid creating false expectations about capacity, scale, safety, or data handling. Manual execution must have real capacity, volume caps, and proper protections.

### 3.4. An MVP Changes Shape According to the Learning Question

To test whether learners want scheduled reminders, a team can send manual reminders on an opted-in schedule. To test whether learners complete lessons when given short videos and exercises, the team needs a real learning flow with content and progress tracking. Two different hypotheses yield two very different MVPs.

A good MVP is shaped **by what needs to be learned**, not by a fixed checklist of "login + two screens + one API."

## 4. Usable Increment: A Quality-Compliant Product Step

An **Increment** in Scrum is a concrete stepping stone toward the **Product Goal**, additive to prior Increments and thoroughly verified to ensure everything works together. An Increment must be **usable** and satisfy the **Definition of Done (DoD)**.

If an item does not meet the Definition of Done, it cannot yet be considered part of an Increment in Scrum. **Saying "coding is done" is not synonymous with "an Increment is complete."**

### 4.1. Usability and Completeness Matter

"Usable" means more than "the screen opens." It implies the increment meets required quality standards and works cohesively with the current product. For a progress-saving feature, the team may need:

- Accurate saving and reading of progress within supported scope.
- Access control checks: learners cannot view or alter someone else's progress.
- Agreed handling for no prior progress or interrupted connections.
- Key behaviors tested with suitable automated coverage.
- Integration with existing features and regression checks.
- Configuration, monitoring, and error handling needed for operations.
- Compliance with other criteria placed into DoD by the organization and Scrum Team.

**Definition of Done** is a quality commitment for the Increment, distinct from a user story's **acceptance criteria**. Acceptance criteria describe specific story behavior; DoD defines the overall quality state required for work to be considered complete.

### 4.2. Multiple Increments Can Be Created Within One Sprint

Scrum does not restrict a team to exactly one Increment at the end of a Sprint. Multiple Increments may be created within a Sprint; each Done Increment stands as a usable step forward. **Sprint Review is not a mandatory release gate**: teams can ship earlier when release conditions are met, or hold a finished Increment back for business or operational reasons.

Therefore, distinguish three states:

| State | What can be concluded? | What cannot yet be concluded? |
| --- | --- | --- |
| **Code written** | Initial technical implementation exists. | Not yet sufficient to claim DoD or usability. |
| **Increment meets DoD** | Change is integrated, meets completion standards, and is usable. | Not necessarily released to all users yet. |
| **Released to users** | Capable of yielding real-world feedback depending on rollout scope. | Does not guarantee value creation or business goal success. |

A build may be finished while the feature remains off for customers. *Feature flags* or staged rollouts help govern distribution while still requiring sound operational practices.

### 4.3. An Increment Need Not Be a "Big Feature"

An Increment can be small: adding a valuable filter case, improving an interaction, fixing a user-impacting bug, or upgrading systems to serve a product goal. What matters is **an integrated product step meeting DoD**, not screen count.

Outside Scrum, teams may use "usable increment" more loosely. When discussing **Scrum Increments**, preserve the requirements for integration, usability, and DoD.

## 5. How Do the Three Concepts Relate?

They may appear in the same journey, yet **they are not a mandatory three-step sequence**. Sometimes no prototype is needed because the problem is clear. Sometimes multiple prototypes precede an MVP. A software MVP may be delivered across multiple Increments; other Increments simply improve quality without testing a new market hypothesis.

~~~mermaid
flowchart TD
    A["Uncertain need or hypothesis"] --> B{"What is riskiest?"}
    B -->|"Usability, interaction, technical feasibility"| C["Test prototype or PoC"]
    B -->|"Demand, value, usage behavior"| D["Design MVP experiment"]
    B -->|"Building well-understood product work"| E["Build small Increment per DoD"]
    C --> F["Learn from trial"]
    D --> G["Observe target users"]
    E --> H["Verify integrated, usable Increment"]
    F --> I{"Need adjustment?"}
    G --> I
    H --> J["Decide whether to release and gather feedback"]
    J --> I
    I -->|"Yes"| A
    I -->|"Not yet"| K["Proceed along value direction"]
~~~

Branches in the diagram can combine. For instance, a team tests prototypes to pick a UI, then builds an MVP across two Done Increments and opens it to a learner cohort.

### Overlapping Relationships to Remember

1. **Prototypes can lead to MVPs:** prototypes clarify UI/solutions; MVPs validate value with users in real enough scenarios.
2. **An MVP can consist of one or more Increments:** when an MVP is working software, delivered parts must satisfy suitable completion standards; in Scrum, that is DoD.
3. **Not every Increment is an MVP:** bug fixes, security hardening, or extending an existing product are still Increments even when not testing a brand-new MVP value hypothesis.
4. **Not every prototype becomes production code:** sometimes mockups serve discovery and are discarded.
5. **One release can serve multiple roles:** a Done piece of product opened to early users is both an Increment and the realization of an MVP if designed to validate a specific value hypothesis.

Hence, the right question is not "are we at stage 1, 2, or 3?" but "which uncertainty are we reducing, and which standard does this artifact meet?"

## 6. End-to-End Example: "Continue Learning" on an Online Platform

A team sees many learners start a lesson and stop mid-video. They want to raise the rate of learners returning and finishing lessons.

### 6.1. Step 1 — Investigate the Problem and Hypothesis

Initial signal: learners drop off mid-lesson and return rates are low. From that data alone, **we cannot confirm** the cause is trouble finding the video; it could also be overly long lessons, personal schedules, or video quality.

Solution hypothesis:

> "If learners can easily find and reopen the exact timestamp where they stopped, more will return to continue learning."

The team can interview users, inspect consented journeys, and test a prototype to check whether the UI hypothesis holds water.

### 6.2. Step 2 — Prototype to Test Interaction

The designer builds two clickable interfaces:

- **A:** home page displays a "Continue learning" card with thumbnail and button.
- **B:** learners open the course list, open the lesson, and find a "Continue from 12:35" button.

Test participants perform the task: "You stopped partway yesterday. Open the exact spot to resume." The team notes where users look first, wrong turns, and label comprehension.

**Output:** choice of clearer layout and open follow-up questions. The prototype does not prove progress data saves accurately in production or that completion rates will rise.

### 6.3. Step 3 — Define an MVP to Validate Value

The team selects a small group of new learners, scoped to:

- One real course with video and exercises.
- Learners log in, open lessons, and save last playback position on the same account across supported devices.
- Home page clearly shows the "Continue learning" action.
- Common errors and access permissions are properly handled.
- Behavior tracking, feedback collection, and user support are in place.

Excluded for now: leaderboards, AI study recommendations, multi-tier gamification, and deep UI customization. None are needed directly to test "easy resumption increases returns."

**MVP hypothesis:** Within the target learner group, a large enough share uses "Continue learning" and resumes studying the following week to justify wider investment.

Agree beforehand on metric formulas, timeframes, participant count, and decision rules; avoid treating an arbitrary percentage as a universal benchmark.

### 6.4. Step 4 — Build Usable Increments

Instead of opening a massive backlog of platform features, the team slices work into DoD-compliant Increments:

| Planned Increment | Usable behavior once done | Checks required |
| --- | --- | --- |
| **I1 – Save and restore position** | Logged-in learners watch video, return, and resume from saved position. | Test save/load progress, permissions, errors, and compatibility with existing player. |
| **I2 – "Continue learning" entry** | Learners see in-progress lesson and open it directly from home. | Test navigation, status display, and no-progress edge cases. |
| **I3 – Feedback and telemetry** | Team captures proper usage signals; learners see clear error messages. | Verify telemetry leaks no sensitive info and signals are reliable. |

Each Increment must truly integrate with prior work and satisfy DoD; the table illustrates scope slicing and does not automatically imply completion.

An MVP tested with users can combine I1, I2, I3 with real course content and operational readiness. Individual increments may need to be combined into one test if one increment alone cannot answer the value hypothesis.

### 6.5. Step 5 — Learn from Evidence

Suppose after the trial, many users click "Continue learning," yet few finish lesson two. Interviews reveal lesson content is too long. A grounded conclusion is that **the resume path is being used**, yet the learning completion outcome was missed. The team should test content-length hypotheses before investing heavily in personalization.

If the team tracked only clicks on "Continue learning," it might mistake **feature usage** for **product value**. Pair behavioral metrics with actual learning outcomes.

### 6.6. Summary Journey Table

| Question | Appropriate artifact | Decision reached |
| --- | --- | --- |
| Do learners spot the "Continue" button? | Interactive prototype. | Pick clearer flow and labels. |
| Do learners return to study thanks to it? | MVP with real experience for target cohort. | Continue investing, pivot, or stop. |
| Is progress saving integrated and DoD-compliant? | Software Increment. | Qualifies as Done and eligible for release. |

## 7. Turning Hypotheses into User Stories and Acceptance Criteria

A **user story** is a conversation tool about value for a user group. It is not automatically a prototype, MVP, or Increment; the team specifies which test or scope the story belongs to.

Example:

> **As a** learner taking a video course, **I want** to resume at my most recently watched position, **so that** I do not have to scrub through the video every time I return.

Clarify before building: what "most recent" means, zero-progress cases, permissions, offline drops, and multiple devices. MVP scope may restrict certain scenarios; make those limits transparent to test participants.

Illustrative **acceptance criteria**:

~~~gherkin
Feature: Resume watching in-progress video

Scenario: Reopen video with saved progress
  Given the learner is logged in and entitled to view the lesson
  And the latest playback position was saved successfully
  When the learner selects "Continue learning"
  Then the system opens the exact in-progress lesson
  And the video resumes at the saved position within agreed tolerance

Scenario: Never watched lesson before
  Given the learner is entitled to the lesson with no saved progress
  When the learner opens the lesson
  Then the video starts from the beginning
  And no false message claims progress was restored

Scenario: Unauthorized access
  Given the learner is not entitled to view the lesson
  When the learner tries opening a resume link for that lesson
  Then the system denies access per policy
  And discloses no progress belonging to other learners
~~~

These criteria describe behavior; to become a Scrum Increment, the implementation must also meet **DoD** such as test standards, integration, operability, and agreed quality conditions.

### Table Connecting Three Decision Layers

| Layer | What the team records | Example |
| --- | --- | --- |
| **Product / MVP hypothesis** | Who needs what value; what signals show value. | Learners return and keep studying during the week. |
| **Story and acceptance criteria** | Concrete behavior, happy paths, and error cases. | Restore right lesson, right position, right permissions. |
| **Definition of Done / Increment** | Quality standards, integration, completion evidence. | Tests pass, change integrated, ops and data protection meet DoD. |

These three layers complement each other; measuring user behavior never replaces verifying software correctness, and passing tests never proves market demand.

## 8. Selecting the Right Form Based on Risk to Reduce

Before every investment decision, identify **the highest-impact unknown**.

| Situation | Open question | Best first step |
| --- | --- | --- |
| Users do not understand booking flow in mockups. | Is the interaction flow clear? | Clickable prototype and task testing. |
| Unsure whether payment gateway integration meets technical needs. | Is integration feasible? | PoC / technical prototype with appropriate test data and controls. |
| Unsure whether small shops will pay for inventory tracking. | Is demand and willingness to pay sufficient? | MVP / bounded service to observe real behavior, commitments, or usage. |
| Users clearly need order filtering; team is adding it to the product. | Is the new part built to standard? | Small, integrated Increment meeting DoD. |
| Product is live but task completion is low. | Is the cause usability, quality, or value? | Analyze feedback first, then pick prototype / MVP experiment / improvement Increment accordingly. |

### Four-Step Practical Rule

1. **Write down a single assumption or tightly linked set.** Example: "Learners do not return because they lose their place."
2. **Estimate consequences if wrong.** If wrong, will the team waste weeks or put users at risk?
3. **Pick the cheapest test that is trustworthy enough.** Prototype if only navigation needs checking; working software if return behavior must be observed.
4. **Set transition conditions.** What evidence justifies investing more, changing course, or stopping?

Here "cheapest" means **reasonable validation cost relative to reliability and risk**, not always the lowest dollar option. For changes touching payments, health data, or security, tests must never drop required safety controls.

## 9. Feedback and Metrics: Each Form Measures Something Different

An experiment produces learning value only when the team knows **what it measures** and **which decision depends on it**.

### 9.1. Metrics Suited to Prototypes

Useful observations:

- Share of participants **completing assigned tasks accurately**.
- Time to locate a button or complete a flow, when tasks and measurement are consistent.
- Number of wrong turns, moderator assists, or misunderstood labels/messages.
- Verbal explanations of what users expected and what confused them.
- For PoCs: technical feasibility under defined test conditions.

**Do not conclude:** "80% finished the prototype task, so the MVP will definitely succeed." Small usability tests do not prove users have motivation to return, pay, or change habits.

### 9.2. Metrics Suited to MVPs

Pick metrics tied to the product hypothesis:

- **Activation:** share of users performing the first core action.
- **Retention:** share continuing to return and receive value over an appropriate window.
- **Task success:** rate of completing core tasks in live usage contexts.
- **Demand signals:** trial signups, repeat usage, referrals, or paid commitments where applicable.
- **Experience quality:** task-blocking errors, support contacts, complaints.

No single metric fits every MVP. If the hypothesis is willingness to pay, landing page visits are insufficient. If the hypothesis is learning comprehension, lesson opens cannot substitute for learning outcomes.

### 9.3. Metrics Suited to Increments and Delivery Flow

Trackable signals:

- Share of items **meeting DoD**, not just marked code-complete.
- Post-deployment severe defects and recovery time.
- **Lead time** from request to completion per team conventions.
- **Cycle time** from work start to Done.
- **Throughput:** items finished per unit of time.
- **WIP:** items in progress and wait bottlenecks.

Flow metrics expose delivery obstacles, yet **higher throughput does not prove the product is useful**. Read them alongside quality and user outcomes.

### 9.4. Beware of Weak Evidence

For instance, after launching an MVP, 30 out of 100 pilot learners return within a week. That 30% figure needs context: how were participants recruited, how was return defined, what was the prior baseline, what decisions can that sample size support, and was there a comparison group?

Interviews explain *why* users act; behavioral data estimates *what and how much* happens. Combining both is usually more trustworthy than relying on either alone.

Never use a pretty prototype as proof of paying customers, or an MVP with high interest as proof the software already meets DoD.

## 10. Connecting to Scrum, Kanban, and XP

### 10.1. Scrum: Increment Has a Formal Definition

In Scrum, the **Product Backlog** orders work by value, risk, and new information. The **Sprint Goal** provides short-term focus, while the **Increment** is a DoD-compliant, usable product outcome. **Sprint Review** inspects results and discusses Product Backlog adaptations.

Prototypes and MVPs can serve as product discovery techniques supporting the Product Owner and Scrum Team, yet **neither is a mandatory Scrum event or artifact**. A team need not finish "one prototype, then one MVP" before every Sprint.

For example, in Sprint Planning the team selects clear, deliverable functionality. During the Sprint, they produce a Done Increment. In parallel, the Product Owner and relevant members may test prototypes for future needs; findings help reorder the Product Backlog, while an unintegrated prototype failing product standards must never be declared an Increment.

### 10.2. Kanban: Visualizing Work from Hypothesis to Value

Kanban helps visualize work, limit WIP, and manage flow. A team can track work types such as research, prototyping, building, testing, releasing, and feedback review.

This reveals problems such as:

- Many prototypes built with nobody synthesizing learnings.
- MVPs stuck awaiting approval so long that market hypotheses go stale.
- Many stories "in progress" with few capabilities actually finished.
- Frequent releases whose user feedback never returns to the backlog.

**WIP limits** and explicit stage transition policies reduce bottlenecks. Do not force identical Definitions of Done onto every experiment type: prototypes need experiment-exit criteria, whereas product Increments require technical DoD.

### 10.3. XP: Engineering Quality Keeps Small Software Reliable

XP emphasizes rapid feedback through **test-driven development (TDD)**, continuous integration (CI), refactoring, pair programming, and simple design where appropriate.

When turning an MVP into real software, these practices help each small change avoid breaking existing systems. If a prototype exists strictly for rapid exploration and will be discarded, lighter implementation makes sense; any code carried into production must be reviewed, tested, and brought up to shared quality standards.

**Key takeaway:** Teams can *learn fast* through prototypes/MVPs and *deliver safely* through Increments. Both goals reinforce each other when plans and standards are clear.

## 11. Common Misconceptions and Fixes

| Misleading statement | Why it is inaccurate | Better phrasing / adjustment |
| --- | --- | --- |
| "MVP means fewest features possible, bugs are fine." | Few features alone do not create value; bugs or risks can invalidate trial data. | An MVP has the **minimum scope needed to test a hypothesis**, while meeting safety and usability needs for the scenario. |
| "Prototype looks just like real UI, so ship it." | Mockups may lack logic, persistence, permissions, or error handling. | Verify real capabilities and complete production standards before offering as a product. |
| "A story's code is done, so we have an Increment." | It may lack integration, testing, or DoD compliance. | Count it as an Increment only once it satisfies DoD and works with the existing product. |
| "Increments are only created at Sprint end." | Scrum allows multiple Increments within a Sprint. | Create Done Increments frequently; release timing is a separate decision. |
| "An MVP must automate the entire backend." | Value can be delivered manually to learn before automating. | Pick the test matching the hypothesis, transparently and with controlled risks. |
| "Users praised the prototype, so the MVP will succeed." | Opinions about mockups differ from real usage behavior. | Validate real behavior with an MVP or appropriate value test. |
| "A Done feature definitely has value." | Technical completeness and market need are two distinct questions. | Pair DoD/Increments with user feedback and outcome metrics. |
| "Every product has only one MVP in its lifetime." | New hypotheses arise as products and markets evolve. | MVP thinking can validate new value bets, just name it clearly to avoid confusion with initial launch. |

## 12. Trade-Offs, Boundaries, and Safety Requirements

### Quality Should Not Be Dropped Because "We're Testing"

An internal prototype touching no real data can be built rapidly. Yet if an experiment touches personal data, payments, health records, or irreversible actions, safeguards and applicable compliance rules apply. "Just an MVP" never lowers those duties.

Data reliability also matters: if test software breaks constantly, the team cannot tell whether users leave because **they do not want the value** or because **the experience is broken**.

### Do Not Confuse Usability Feedback with Value Feedback

A prototype shows whether users **find** the "Continue learning" button. An MVP tests whether they **actually return to study**. An Increment verifies the feature is **built and integrated to standard**. Questions relate, yet cannot substitute for one another.

### Do Not Drag Discovery Out Forever

Prototypes cost far less than full engineering, yet still cost effort. Drawing endless mockups without hypotheses or next decisions merely shifts waste into discovery.

Similarly, avoid releasing small "MVP" versions continuously without collecting data or using findings to adapt. Every experiment needs a clear question and exit criteria.

### Do Not Lock In a Rigid Development Sequence

For mandatory, well-understood, low-risk capabilities, a team can build an Increment directly without separate prototypes or MVPs. For novel products, multiple prototypes and MVP experiments may precede major investment. Pick **the shortest learning path that meaningfully reduces risk**.

## 13. Practical Workflow for a New Idea

Below is a suggested flow, not a mandatory Agile or Scrum ceremony set:

| Step | Decision question | Artifact or outcome |
| --- | --- | --- |
| **1. Define outcome** | What user problem needs solving, and what signals success? | Problem statement, user segment, measurable target. |
| **2. Identify top risk** | Is the uncertainty around UX, feasibility, demand, or build quality? | List of hypotheses and uncertainty levels. |
| **3. Pick experiment** | Which prototype, PoC, MVP, or Increment gives reliable evidence at fair cost? | Test plan with audience, scope, and stop rules. |
| **4. Slice scope** | What is mandatory to validate, and what can wait? | User stories, ordered backlog. |
| **5. Execute & assure quality** | Which standards must pass before real users touch it? | Prototype with disclosed limits, or DoD-compliant Increment. |
| **6. Collect & evaluate feedback** | Do observations support the hypothesis; what are data limits? | Qualitative/quantitative data, test results. |
| **7. Decide next step** | Continue, adjust, expand, or stop? | Evidenced decision and backlog updates. |

If step 3 points to a software MVP, step 5 may span **multiple Increments**. If step 3 is a UI prototype test, code or mockups may be discarded after learning.

## 14. Case Exercise

A company wants to build an inventory app for small shops. Stakeholders propose:

- Barcode scanning for stock in/out.
- Viewing remaining quantities per item.
- Low-stock alerts.
- AI demand forecasting.
- Dozens of custom reports.
- Syncing with five accounting systems.
- Role permissions and inventory adjustment history.
- Offline mobile support.

The company does not yet know **whether shop owners will actually use the app daily**. Some also worry staff might scan in/out quantities mistakenly.

Complete the following:

1. **Write two distinct hypotheses:** one about how staff operate it and one about business value.
2. **Choose a prototype:** describe the smallest mockup to test scanning and quantity adjustment; list participants and tasks.
3. **Propose an MVP:** choose one shop or suitable group, one usable live flow, metrics to track, and features to defer.
4. **Split the MVP into Increments:** define two or three valuable slices with example DoD or quality constraints.
5. **Design conclusions:** what evidence would make the team invest further, change the solution, or stop?
6. **Identify risks:** if wrong stock counts cause overselling, what controls are needed before real-user trials?

### Suggested Solution Approach

**Interaction hypothesis:** staff can scan barcodes and confirm stock changes with fewer errors than manual paper logs. The team tests a scan/entry screen prototype with sample data and observes participants completing tasks.

**Value hypothesis:** shop owners can check stock fast enough to make restock decisions and sustain daily update habits. The MVP limits scope to one shop's item catalog, basic stock in/out, and a stock-view screen. AI forecasting, advanced reports, and multi-accounting integrations await evidence.

**Illustrative Increments:** (I1) item catalog and permissioned stock view; (I2) confirmed stock in/out recording with history; (I3) low-stock alerts. Each slice satisfies DoD and data integrity tests, especially under concurrent staff edits. Depending on goals, slices may combine before the MVP yields value for users.

**Feedback to collect:** accurately recorded transaction rate, time to check stock, repeat daily usage, and error reports. Prototype results on usability do not replace MVP value evidence; finishing Increments alone does not prove users will keep using the app.

## 15. Quick Self-Check

**Q1.** A team builds clickable Figma screens with sample data that saves no changes. Which concept fits best?

**Answer:** Interactive prototype. It tests flows and comprehension, not an integrated live product or long-term value.

**Q2.** A team opens a limited software version to 20 target users to test whether they keep using the service after week one. Is this an MVP?

**Answer:** It can be an MVP if it is useful enough, safe within test scope, and tied to a clear hypothesis, metrics, and decision rules. "20 users" alone does not define it.

**Q3.** A developer finishes coding a feature, not yet integrated, lacking required tests and DoD. Is there a Scrum Increment?

**Answer:** No. An Increment must be integrated, meet the Definition of Done, and be usable.

**Q4.** An Increment is Done but not broadly released yet. Does that contradict Scrum?

**Answer:** No. The Increment is usable; releasing is a separate choice. Multiple Increments can be created in a Sprint.

**Q5.** An MVP is tested and users return often, yet a personal data leak defect is discovered. Can this be considered a success?

**Answer:** Usage signals alone cannot declare success. The team must resolve risks and data protection requirements; viability in trial products includes quality and safety.

**Q6.** A team does a prototype, then an MVP, then multiple Increments. Is this mandatory order for all Agile features?

**Answer:** No. Forms are selected based on unknowns and goals. A real-software MVP can itself be composed of one or more Increments.

**Q7.** Why are button click counts in an MVP insufficient to prove the feature helps learners succeed?

**Answer:** They show only a usage interaction. Check whether learners achieve outcomes such as resuming study, grasping lessons, or finishing courses.

## 16. Key Takeaways

- **Prototypes explore solutions:** test UI, experience, or feasibility before committing to full implementation.
- **MVPs validate value:** the smallest version or experience sufficient to learn about real needs, behavior, and benefits with target users.
- **Usable Increments deliver compliant software:** integrated growth meeting Definition of Done and usable; not necessarily released yet.
- **Three concepts are not three rigid phases.** They can overlap or apply independently based on hypotheses and context.
- **Measure the right kind of evidence:** prototypes measure comprehension and usability; MVPs measure value in real usage; Increments measure completion status, quality, and delivery capability.
- **Small scope never trades off uncontrolled risk.** MVPs and Increments still require accuracy, safety, and operational readiness.
- **User stories, backlogs, Scrum, Kanban, and XP** help clarify value, slice scope, deliver quality increments, and learn from feedback.

Understanding the difference lets teams use **prototypes to ask early**, **MVPs to learn from real outcomes**, and **Increments to deliver usable software reliably**. Combining them flexibly embodies true Agile development: reducing uncertainty, delivering incrementally, and adapting continuously on feedback.
