# Designing Increments Small Enough for Early Feedback

A team developing a Java learning platform wants to increase the rate at which learners complete practice exercises. The team proposes a large feature: **"Smart Practice System,"** including a question bank, grading, answer explanations, study recommendations, teacher analytics, leaderboards, and AI personalization. Under the initial plan, the full feature requires eight weeks; only then would the team invite learners to use it.

After four weeks, the UI is nearly complete, APIs are being integrated, and several parts are reported as "90%." Yet not a single learner has completed one question end-to-end. The team does not know whether learners struggle because they **do not understand the answers**, because of the **submission UI**, or because they **lack motivation to review**. The delay is not just slow coding; it is a delay in **learning what truly creates value**.

An alternative is selecting the **first small Increment**: learners with access can open a single Java multiple-choice question, select an answer, submit it, and receive clear right/wrong feedback. This slice is integrated, tested, meets completion standards, and can be given early to a group of real learners. Afterward, the team observes how they work through it, asks about confusing points, and decides whether to add **answer explanations**, **study recommendations**, or address another need.

That is the focus of **"Designing Increments Small Enough for Early Feedback,"** part of the **Feedback and Release** chapter in the **AGILE_DEVELOPMENT** module. It connects Agile values—collaboration, working software, responding to change—with user stories, Product Backlog, Scrum, Kanban, XP, and workflow measurement, helping teams **deliver value incrementally and adapt based on trustworthy feedback**, rather than just completing technical tasks.

After this lesson, you will be able to:

1. Distinguish a **usable Increment** from a task, demo, prototype, MVP, and release.
2. Determine what makes a work slice **small enough yet still meaningful and safe**.
3. Break a large requirement into **end-to-end vertical slices** capable of testing user behavior.
4. Connect each slice to a **hypothesis, target audience, feedback signal, and next decision**.
5. Set acceptance criteria and a Definition of Done to avoid "delivering early" by lowering quality.
6. Organize controlled releases, collect qualitative/quantitative feedback, and avoid over-interpreting weak data.
7. Handle technical dependencies, cohort releases, privacy, and risks when testing with users.
8. Use Scrum, Kanban, and XP to shorten the **build–verify–learn** cycle.
9. Practice designing an Increment sequence for a realistic product scenario.

## 1. Why Increment Size Determines Learning Speed

In Agile, teams do not just need to **build software**—they also need to test assumptions about **need, usability, and value**. A large requirement typically bundles many unverified assumptions at once:

- Do users actually need this capability?
- Can they find it and understand how to use it?
- Is the interaction flow simple enough?
- Does the returned information help them make decisions?
- Is the system accurate, secure, and sufficiently reliable?
- Does this capability improve the outcome the product aims for?

If the team implements every component before observing, they may discover wrong assumptions **after large costs have already been incurred**. When the Increment is small, the team can learn early and decide where to invest next based on evidence.

### 1.1. Two contrasting work cadences

| Approach | What the team does first | When is value feedback available? | Risks |
| --- | --- | --- | --- |
| **Large feature batch** | Build UI, APIs, reports, AI, analytics, and multiple flows simultaneously. | After nearly all integration finishes. | Wrong assumptions found late; high rework and integration cost. |
| **Small usable slices** | Deliver one complete user behavior, then expand based on feedback. | Right after the first slice meets quality standards and is tried by an appropriate group. | Requires discipline in scoping, contracts, quality, and measurement. |

**Smaller is not automatically better.** If a slice is so small that it only "creates database tables" or "draws a Submit button" with no usable behavior, the team cannot gather reliable feedback on user value. Good sizing is the **smallest slice that produces a meaningful and verifiable result**.

### 1.2. Learning fast differs from cutting corners

Early delivery must go hand in hand with **reliability**. A feature with broken access control, miscalculated scores, or lost data can distort feedback and cause harm. Therefore, the goal is to **shorten the time from hypothesis to useful evidence without lowering quality standards**, not to shorten it by skipping testing.

## 2. Distinguishing Increment, User Story, Prototype, MVP, and Release

These concepts are often used interchangeably, leading to an unclear definition of "done."

| Concept | Essence | Must it be used by real users immediately? | Things to note |
| --- | --- | --- | --- |
| **User story** | A way to express a need/behavior from the user's perspective. | No. | A conversation aid, not a mandatory Scrum artifact. |
| **Technical task** | A piece of work to be performed. | No. | Completing a task does not mean users gained a new capability. |
| **Prototype** | A trial version to explore or test assumptions. | No. | May be a mockup screen or an experiment not ready for production operation. |
| **MVP (Minimum Viable Product)** | Minimum version/solution that tests an important product hypothesis in a specific context. | Depends on experiment format and audience. | Not synonymous with "a buggy but cheap product"; must fit learning goals and safety. |
| **Increment in Scrum** | A concrete stepping stone toward the Product Goal, integrated with prior Increments, meeting Definition of Done, and usable. | Does not have to be broadly released, but must be usable. | Multiple Increments can exist within one Sprint. |
| **Deployment** | Placing software onto a running environment. | No. | Can be deployed with a feature flag off or for internal use only. |
| **Release** | Opening a product capability to a defined user audience. | Yes, within the opened scope. | Release decisions and conditions differ from Done status. |
| **Experiment** | A design to test a hypothesis with evidence. | Depends on method. | Can use prototypes, interviews, or a real Increment. |

**Example:** A prototype of an answer-explanation UI helps interview learners on clarity, yet is not an Increment because it is not integrated with grading logic. An Increment meeting DoD can be deployed behind a disabled feature flag, then released to a pilot class when conditions are met. An MVP may consist of **multiple small Increments**, depending on the question being tested.

### 2.1. Do not equate "Done" with "achieved outcome"

- **Output:** the team delivered the ability to answer multiple-choice questions.
- **Outcome:** learners understand their mistakes and continue practicing more effectively.
- **Impact:** over time, learning-goal attainment or study retention improves.

An Increment meeting DoD ensures the software is **usable and up to standard**, but does not by itself prove an outcome. Post-release or trial feedback is a crucial input for validating value.

## 3. Criteria for a "Small Yet Meaningful" Increment

To evaluate a candidate slice, use six questions:

| Criterion | Question | Warning signs |
| --- | --- | --- |
| **Clear user behavior or integrated capability** | Who can do what after this slice? | Only database tables or isolated unused endpoints. |
| **End-to-end within chosen scope** | Does it pass through the necessary layers for the behavior to actually work? | UI uses mock data, API unconnected, data not persisted properly. |
| **Small enough to complete and get fast feedback** | Can it be built, verified, and integrated in a short span matching team capacity? | Many unclarified roles, rules, and dependencies. |
| **Meets quality standards** | Are DoD, authorization, data, testing, and related risks protected? | "We'll check security next Sprint." |
| **Has an audience and observation method** | Who will try it, through what channel, and what signals matter? | "We'll see once it launches," with no testers or metrics. |
| **Has a follow-up decision** | What feedback would make the team continue, fix, narrow, or drop this direction? | Regardless of feedback, the roadmap stays completely fixed. |

A slice does not need every feature of the final polished experience. It must be **complete within its stated scope**, without misleading users or creating risk by "leaving essentials for later."

### 3.1. Test with a single sentence

Try completing this sentence:

> "Once this Increment meets DoD and reaches **[user group]**, they can **[specific behavior]**, enabling us to observe **[signal]** to decide **[next step]**."

Example:

> "Once the first Increment is opened to 20 learners in the pilot class, they can complete one Java question and view right/wrong; we observe completion, where they get confused, and submission errors, to decide whether to prioritize answer explanations before score reports."

If you cannot state **who does what and what will be learned**, the slice may just be a bundle of tasks rather than a feedback-serving Increment.

## 4. The Feedback Loop: From Hypothesis to Decision

Delivering small only matters when the team is **willing to change decisions based on evidence**. A learning loop can be described in six steps:

1. Identify the **user problem** or product result to improve.
2. State a **hypothesis** about behavior and value.
3. Choose a **small slice** sufficient to test an important part of the hypothesis.
4. Build, test, integrate, and provide it to an appropriate audience.
5. Gather **quantitative/qualitative feedback** along with quality signals.
6. Decide to **keep, improve, expand, pivot, or stop**.

~~~mermaid
flowchart TD
    A["User problem / Product Goal"] --> B["Hypothesis to validate"]
    B --> C["Select small, valuable vertical slice"]
    C --> D["Develop + integrate + DoD"]
    D --> E{"Ready to test or release?"}
    E -->|"Not yet"| F["Resolve quality, ops, or authority gaps"]
    F --> E
    E -->|"Yes"| G["Expose to suitable user group"]
    G --> H["Observe behavior + ask why + monitor errors"]
    H --> I{"Evidence supports hypothesis?"}
    I -->|"Yes / sufficient confidence"| J["Expand or pick next slice"]
    I -->|"Unclear"| K["Adjust measurement or test further"]
    I -->|"No"| L["Fix solution, pivot, or stop"]
    J --> B
    K --> B
    L --> B
~~~

This is a **learning model**, not a mandatory workflow or proof of causality. In practice, teams may interview before coding, test prototypes, observe a small group, or roll out in stages. Select feedback channels based on **risk and unknowns**.

### 4.1. Hypotheses should be specific enough

**Vague:** "The AI feature will make learners enjoy studying more."

**More testable:**

> "For new Java learners, if after picking a wrong answer they see a short explanation tied to the concept being studied, then more learners will complete the next practice question compared to a right/wrong-only experience, while response time and display errors stay within acceptable thresholds."

From this hypothesis, the team can first test **short instructor-authored explanations**, without needing an AI system yet. That lowers the cost of testing **the value of explanations**, instead of forcing simultaneous validation of both value and a complex technology.

## 5. Ranking Assumptions Before Splitting Work

A large requirement holds different kinds of assumptions. The slice with the most UI does not always teach the fastest.

### Types of uncertainty

| Assumption type | Question | Appropriate way to gather evidence |
| --- | --- | --- |
| **Desirability** | Do learners actually need detailed explanations after a wrong answer? | Interviews, observation, testing a simple version with learners. |
| **Usability** | Can learners find and understand the view-explanation button? | Task-based usability test, observing errors/misclicks. |
| **Value / outcome** | Do explanations help them do better on the next question? | Measuring behavior and learning quality, combined with qualitative input. |
| **Technical feasibility** | Are grading and feedback logic accurate under load and error cases? | Technical spike, prototype, integration/performance tests. |
| **Operability** | Are monitoring, error handling, and support ready if grading slows down? | Operational testing, suitable recovery drills. |
| **Safety / compliance** | Could private answers leak or data be used without authorization? | Threat modeling and security testing with authorized specialists. |
| **Viability** | Does the cost of creating explanations fit available resources? | Small-scale trial, measuring authoring and operational time. |

### 5.1. Assumption mapping

For each assumption, note:

- **Impact if wrong:** low, medium, high.
- **Current confidence:** backed by real evidence or just guesswork?
- **Verification cost:** interview, prototype, or real Increment?
- **Experiment risk:** who is affected, does audience need limiting?
- **Post-test options:** what result would make the team change plans?

Prioritize assumptions that are **high-impact, uncertain, and relatively cheap to test**, while never skipping mandatory safety controls simply because they are hard to test.

### 5.2. Do not use an Increment to test a question you can ask upfront

If it is unclear whether learners prefer text or video explanations, a few interviews and a prototype can help the team understand how they articulate the need. That does not replace testing working software, but it helps **avoid building the wrong first slice**.

A prototype that has not met the DoD **must never be reported as a Done Increment**. A helpful habit is clearly separating **discovery activities** from **product progress**.

## 6. Vertical Slicing: From User Action to Real Data

A common mistake is splitting requirements along technical layers:

> Database → Backend → Frontend → QA → Integration.

Each group may finish its part, yet at the end there is still no end-to-end behavior. User feedback must wait for full integration.

**Vertical slicing** means splitting by a **small enough complete behavior**, crossing whatever layers are needed: UI, business logic, data, integration, testing, and operational conditions within that slice's scope.

~~~mermaid
flowchart LR
    subgraph H["Horizontal layer split: must wait to assemble"]
      D1["Full DB"] --> D2["Full API"] --> D3["Full UI"] --> D4["End-of-cycle QA"]
    end
    subgraph V["Vertical value split: each slice is usable"]
      S1["Slice 1:\n1 question + submit + feedback"] --> S2["Slice 2:\nexplain wrong answer"]
      S2 --> S3["Slice 3:\ngo to review lesson"]
    end
~~~

The diagram simplifies reality; in practice teams can work on multiple parts in parallel and still need integration. What matters is that the **unit of inspecting results** follows user behavior rather than functional silos.

### 6.1. Comparing splits for one requirement

**Large requirement:** "Build a complete Java knowledge testing system."

**Weak horizontal split:**

- PBI 1: design the entire question database.
- PBI 2: build all grading APIs.
- PBI 3: build all question screens.
- PBI 4: integration testing after the three PBIs finish.

**Testable vertical split:**

- PBI A: authorized learner can answer **one multiple-choice question** and see right/wrong feedback.
- PBI B: on a wrong answer, learner sees **one short context-relevant explanation**.
- PBI C: from the explanation, learner opens **one related review lesson**.
- PBI D: learner reviews **saved results** from a practice attempt.

Each PBI must satisfy **acceptance criteria and DoD** to be considered Done. If these PBIs are delivered as sequential Increments integrated into the product, the team can observe learners after each piece without waiting for D to ask for feedback.

### 6.2. A vertical slice does not mean each story stands completely alone

A new slice can **build upon** the product and previous Increments. PBI B uses the answer-submission capability from PBI A; what must be preserved is that the **integrated product after B is usable and meets DoD**, rather than forcing B to re-implement all of A.

Nor should every slice be forced into a separate microservice, repository, or independent team. **Product and behavioral boundaries** are the focus of slicing.

## 7. Ten Techniques for Splitting Large Requirements

When an epic is too large, try the following slicing directions. None are mandatory rules; choices must preserve **value and safety**.

| Technique | Guiding question | Example on learning platform |
| --- | --- | --- |
| **Workflow steps** | Which initial step is useful to the user? | Submit one question first; later multi-question quizzes and summaries. |
| **Data variations** | Can we start with the most common data type? | Single-choice multiple-choice first; later multi-select or code-fill questions. |
| **Business rules** | Which rule is simple yet creates real behavior? | Grade one exact answer; later partial credit or retake rules. |
| **Channels / interfaces** | Can one channel deliver value first? | Web UI supporting common devices; later offline experience optimization. |
| **Authorized user segments** | Which trial audience is representative and safe? | One authorized pilot class before expanding broadly. |
| **Content scope** | Can we try one exercise type or one topic? | Basic Java questions first, then expand to other topics. |
| **Automation level** | Can a transparent manual step help learn value? | Instructor-written explanations; no AI auto-generation yet. |
| **Experience richness** | Which basic behavior is useful before advanced polish? | Right/wrong feedback before detailed analytics dashboards. |
| **Risk / learning need** | Which slice tests the most critical assumption? | Test explanations with a small group to see if they keep learners going. |
| **External integration paths** | Can we start with one controlled real call path? | Connect one real question set before adding multiple content providers. |

### 7.1. Split common cases before exceptions

For instance, the first version supports **single-correct-answer** questions; later versions add multi-select, partial credit, and free-text. This split can make sense if the first version is **truly complete within single-answer scope** and does not accidentally misgrade or expose unsupported question types.

**Scope limits must be clearly surfaced** to users. If the system silently accepts an unsupported question type and returns a wrong score, that is not a safe small slice.

### 7.2. Splitting by audience must not break access control

Releasing to a pilot class limits scale, but must never be interpreted as **skipping authentication, authorization checks, or data protection** because "there are only 20 people." Essential safety conditions must be right even for a small group.

### 7.3. Splitting by risk does not mean doing only internal experiments forever

A **spike** on a code-grading library can answer a technical question; however, if the team only runs spikes and never creates user behavior, they still have not validated value. After a spike, select a slice small enough to integrate for real and gather appropriate feedback.

### 7.4. Splitting by time is not splitting by value

"Work on this epic in the first three days, middle three days, and final three days" only splits a schedule. If each stage yields no clear capability to inspect, it is not useful Increment slicing.

## 8. How to Identify the Smallest Slice That Learns Something Important

Often multiple slices are reasonable. Choose using a short process:

1. **Pick the learning question:** e.g., "Do learners understand wrong-answer feedback and know what to do next?"
2. **Define the smallest behavior that answers it:** learner answers one question, gets wrong feedback, and sees a short explanation.
3. **Strip features unnecessary for that question:** no leaderboards, AI, or course-wide analytics yet.
4. **Preserve correctness and safety conditions:** auth/permissions, accurate answers, no data leaks, errors handled.
5. **Select trial group and observation plan:** new learners in one Java class, specific tasks, and feedback.
6. **Choose hypothetical decision thresholds:** what indicates continuing vs. pivoting?
7. **Assess ability to finish:** if still too large, split further by rules, data, or behavior without losing completeness.

### Candidate slice decision matrix

| Candidate slice | Immediate receivable value | Learning potential | Cost / risk | Assessment |
| --- | --- | --- | --- | --- |
| Create all question database tables | No learner behavior yet | Low on user value | Locally low, high at late integration | Technical task; should not be called an independent Increment. |
| One question + submit + right/wrong | Clear end-to-end behavior | Reveals usability and submission errors | Suitable with clear testing/DoD | Strong first-slice candidate. |
| Full leaderboard and badges | May create engagement later | Does not test wrong-answer comprehension | Large scope | Should wait for priority evidence. |
| One wrong answer + short explanation | Helps learners see where they erred | Directly tests explanation hypothesis | Needs accurate content and evaluation | High-learning next-slice candidate. |
| AI system auto-generating all explanations | High potential if reliable | Mixes value assumption with AI feasibility | High wrong-content risk / high cost | Validate need using authored explanations first. |

**Do not impose a rigid "fewest days possible" formula.** Appropriate size depends on team capability, risk, dependencies, and feedback mechanisms. What helps is having **an initial slice small enough to finish and observe before committing most of the plan**.

## 9. End-to-End Example: Turning a Practice Epic into an Increment Sequence

**Hypothetical Product Goal:** "Help new Java learners practice consistently, understand mistakes, and complete core review exercises."

**Initial observed problem:** many learners open practice quizzes but abandon after getting a wrong answer. The main cause is unclear.

**Proposed Epic:** "Build a personalized practice and study recommendation system."

### 9.1. Candidate Increment sequence

| Slice | What can learners do? | Hypothesis / signal to learn | Left out to stay small |
| --- | --- | --- | --- |
| **I1 – One real working multiple-choice question** | Open an authorized Java question, pick an answer, submit, and see right/wrong feedback. | Can learners find and use the submission flow? | No dashboard, AI, or multi-question exam. |
| **I2 – Explanation for wrong answers** | After a wrong submission, view a short, accurate explanation not leaked before submission. | Does the explanation help understand the cause and continue to another question? | No AI-generated explanations, no personalization. |
| **I3 – Navigate to related review content** | From the explanation, open a lesson matching the missing knowledge. | Do learners go review instead of leaving the product? | No automated full-course learning path. |
| **I4 – Remember practice state** | Review saved results from completed questions within supported scope. | Does saving progress make returning easier? | No advanced teacher analytics yet. |
| **I5 – Conditional expansion** | Handle more questions/variants prioritized after feedback. | Do improvements maintain good results as scope expands? | Not building all future branches at once. |

This table is a **candidate roadmap**, not a contract requiring all five slices. If after I1 learners cannot understand the result message or the submission flow breaks, the team should **fix the problem before rushing into I2**. If data shows learners need another kind of help besides explanations, the PO can reorder the Product Backlog.

### 9.2. Each Increment must integrate into the product

To call I1 a Done Increment, having only a screen is not enough:

- Questions come from an appropriate real data source.
- Answer submission is processed accurately with clear feedback.
- Users cannot act on or view unauthorized data.
- Necessary error cases are verified.
- The feature works with the existing product and meets DoD.

I2 adds explanations **on top of the working flow** from I1. The team does not need to re-implement I1, but must ensure that after adding I2, the integrated product still meets quality standards.

### 9.3. Post-release learning map

| After slice | What to ask learners | What to observe | Decisions that may arise |
| --- | --- | --- | --- |
| **I1** | "Did you know what to click to submit and understand the result?" | Submission success rate, errors, drop-off point, observation notes. | Fix interaction flow or improve basic feedback. |
| **I2** | "Did the explanation show exactly why your answer was wrong?" | Explanation opens, ability to explain back, continuing to next question. | Revise explanation content/length or prioritize review content. |
| **I3** | "Did the review lesson help resolve what you didn't understand?" | Click-through to lesson, finishing review, returning to practice. | Keep manual links or test better recommendations. |
| **I4** | "Can you easily find the questions you already attempted?" | Return visits, history access, data errors. | Improve return flow or stop expanding unneeded features. |

Do not count clicks alone. A learner opening an explanation multiple times **could mean it is useful or that it is confusing**. Combine behavioral and qualitative questions to interpret.

## 10. Designing User Stories and Acceptance Criteria Narrowly Enough

A user story can follow this template:

> **As** a learner authorized for Java practice, **I want** to submit an answer to a multiple-choice question and receive clear feedback, **so that** I know whether I answered right or wrong and can continue.

This expresses a need; it is not a full specification. Questions to discuss further:

- Can learners edit their selection after submitting?
- Are there time limits or attempt limits?
- When the network fails, how does the UI notify?
- Does the question have one or multiple correct answers?
- Who can see the right answer and when?
- Is the answer saved, or is this an unsaved trial attempt?
- Can other users view this learner's history?

**You do not need to solve every variant to ship I1.** However, you must clearly define the **scope and behavior of supported cases**, especially data and permissions.

### 10.1. Gherkin for Increment I1

~~~gherkin
Feature: Answer a Java multiple-choice question

Scenario: Learner submits a valid answer
  Given the learner is logged in and authorized for "Basic Java" practice
  And the open question allows selecting exactly one answer
  When the learner selects a valid answer and clicks "Submit"
  Then the system evaluates according to the configured grading rule
  And displays clear right or wrong feedback
  And does not expose private data of other learners

Scenario: No answer selected
  Given the learner is authorized to take the question
  And has not selected any answer
  When the learner clicks "Submit"
  Then the system does not record a valid answer
  And guides the learner to select an answer before submitting

Scenario: Unauthorized access to practice exercise
  Given an account has no permission to access the practice exercise
  When that account sends an answer submission request
  Then the system rejects per policy
  And does not disclose answers or private progress without authorization

Scenario: Submission service encounters an error
  Given the learner is authorized and has selected an answer
  And the system cannot process the submission request
  When the learner clicks "Submit"
  Then the UI does not falsely report that the submission succeeded
  And displays an appropriate recovery or retry action

Scenario: Question belongs to an unsupported type
  Given the current Increment only supports single-correct-answer questions
  When the learner opens a question outside supported scope
  Then the system does not misgrade it using single-answer rules
  And displays a status or action matching the product scope
~~~

These scenarios are **discussion templates**; a real product must specify exact answer-persistence policies, attempt limits, retry behavior, and error messages.

### 10.2. Gherkin for Increment I2

~~~gherkin
Feature: Display explanation after a wrong answer

Scenario: Learner answers wrong and explanation exists
  Given the learner is authorized to take question "JAVA-01"
  And the learner has submitted a wrong answer
  And an explanation has been authored and verified for "JAVA-01"
  When the learner views the result
  Then the system displays the short explanation tied to the correct answer
  And the explanation is readable within supported devices

Scenario: Learner has not submitted yet
  Given the learner is authorized to open question "JAVA-01"
  And has not completed a submission per practice rules
  When the learner is selecting an answer
  Then the system does not reveal the explanation before the allowed time

Scenario: Missing explanation content
  Given a question has no approved explanation yet
  When the learner submits a wrong answer and views the result
  Then the system does not generate fabricated explanation content
  And displays feedback consistent with the stated support scope
~~~

In I2, the "short explanation" can be authored by instructors; the team does not need AI if the value to validate is simply **having an explanation or not**. Content accuracy verification remains an essential condition.

## 11. Definition of Done Protects Completeness of Small Slices

**Acceptance criteria** describe the specific behavior of a PBI; the **Definition of Done (DoD)** is the formal quality standard for work to be considered a completed Increment in Scrum.

In the Scrum Guide 2020:

- An Increment is a concrete stepping stone toward the Product Goal.
- Each Increment is additive to all prior Increments and thoroughly verified, ensuring that all Increments work together.
- An Increment must be **usable** and meet the DoD.
- A PBI that **does not meet the DoD cannot be considered part of an Increment**; it may return to the Product Backlog for future consideration.
- **Multiple Increments may be created within a Sprint.**

### Illustrative DoD for I1/I2

| Area | Example completion condition |
| --- | --- |
| **Integration** | UI, grading logic, and data sources work together with the existing product. |
| **Behavior** | Acceptance criteria, error paths, and essential edge cases are verified. |
| **Data** | Does not write/return wrong data or expose other learners' data. |
| **Authorization** | Paths to exercises and result viewing enforce appropriate permission checks. |
| **Testing** | Appropriate automated/manual tests run and pass; regressions are not broken. |
| **Observability** | Ability to detect submission errors or critical incidents per operational needs. |
| **Supporting docs** | Guides, explanation content, and required config changes updated to standard. |
| **Compatibility** | Does not break behaviors of prior versions/Increments. |

This is an **example**, not a universal official DoD for every team. If the organization already has applicable quality standards, those are the minimum floor; otherwise, the Scrum Team builds an appropriate DoD.

### 11.1. "Slicing small" does not mean deferring serious defects

Later slices must not be used to "patch in" things **mandatory from the start**, such as:

- I1 lets users view others' results, promising I3 will add permission checks.
- I1 misgrades concurrent submissions, promising I4 will fix correctness.
- I1 always displays success even when data was not persisted.
- I1 uses real data improperly under the excuse "it's just a trial build."

Deferred items may be **extended capabilities**, never **hiding work that fails the DoD**.

### 11.2. What if it is not Done yet?

If a flow is being integrated and authorization tests fail, that piece **cannot be called a Done Increment**. The team must finish it properly, discuss the impact with the Product Owner, and adapt the plan. Never change the label to Done just because the Sprint Review is approaching.

## 12. From Increment to Feedback: Test with Whom, Where, and When?

A Done Increment **can be delivered before the Sprint ends**. **The Sprint Review is not a mandatory release gate**, though releasing must fit safety, operational, authorization, and product-need conditions.

### 12.1. Ways to bring an Increment to feedback

| Method | Purpose | Pros | What to check |
| --- | --- | --- | --- |
| **Task-based internal trial** | Catch usability defects and initial issues. | Easy to run early. | Internal staff may not represent real learners. |
| **Purposeful pilot learner group** | Test real behavior and value at small scale. | Realistic feedback, limited impact. | Permissions, consent when needed, support, sampling. |
| **Canary / gradual rollout** | Observe reliability and behavior under controlled risk. | Can stop before broad impact. | Stop thresholds, monitoring, rollback capability. |
| **Feature flag** | Enable/disable feature for a defined target group. | Decouples deploy from release; gradual expansion. | Flags do not auto-fix data errors or replace DoD. |
| **Broad release** | Deliver value to all eligible target users. | Larger usage dataset. | Higher risk and support demands. |
| **Prototype / interviews** | Learn about needs, comprehension, or interaction models. | Low cost before building. | Feedback on mockups does not replace real-usage evidence. |

**Not every piece of feedback requires a broad production release.** However, if the question involves operational reliability in live conditions, repeat-usage intent, or real behavior, a static prototype may not suffice.

### 12.2. Release conditions should be explicit

Before opening I1 to a pilot class, ask:

- Which scope **truly meets DoD**?
- Which group gets access, and what limitations are communicated to them?
- What security, privacy, data, contractual, or operational conditions apply?
- Who holds authority to approve the release in the organization?
- Are error monitoring, support, and proportional stop/recovery paths ready?
- Which metrics and feedback will be reviewed post-release?

**Scrum does not prescribe a single job title to approve every release.** The organization must clarify that authority, rather than using Sprint Review as a default sign-off gate when no real constraint requires it.

## 13. Design Feedback Channels Before Coding the Feature

If a team finishes building and only then asks "how do we measure this?", crucial data may go uncollected or users may not know where to give feedback.

### 13.1. Qualitative feedback

Suitable methods:

- **Observe learners performing real tasks:** do they find the right question, understand feedback, and know the next step?
- **Short post-task interviews:** ask what they expected to happen and what confused them.
- **Instructor / support feedback:** uncover content errors, contextual needs, and barriers invisible in metrics.
- **Scripted trial sessions:** have new learners solve a question rather than merely asking if they like the idea.

Useful questions often include:

- "What were you trying to do right when you clicked that button?"
- "Why did you pause at this step?"
- "How do you interpret this message?"
- "Without an explanation, how do you usually handle a wrong answer?"

Avoid leading questions like "The new feature is more convenient, isn't it?", as users may answer politely instead of describing their real experience.

### 13.2. Quantitative feedback

Use meaningful events or metrics:

| Event / metric | Question supported | Interpretation risk |
| --- | --- | --- |
| **QuestionViewed** | How many people actually saw the question? | Can count re-opens/duplicates if session is undefined. |
| **AnswerSubmitted** | Did the learner submit successfully or just click? | Must distinguish request sent from processed successfully. |
| **AnswerFeedbackViewed** | Did the learner see the feedback? | Seeing does not prove understanding. |
| **ExplanationOpened** | Did anyone look for the explanation? | High clicks may reflect usefulness or lack of clarity. |
| **NextQuestionStarted** | Did the learner continue practicing? | Must consider motivation, difficulty, and cohort context. |
| **ReviewLessonOpened** | Are review links being used? | Opening a lesson does not mean finishing it. |
| **SubmissionError** | Are there submission errors or timeouts? | Missing logging can make error counts look artificially low. |

### 13.3. Events must have clear semantics

Do not emit the same **AnswerSubmitted** name for both "user clicked the button" and "system confirmed persistence." Those two events answer different questions. Failing to distinguish them can inflate completion rates.

A minimal definition:

~~~text
Event: AnswerSubmissionSucceeded
Subject: authorized learner within a supported practice exercise
Trigger: system processes and confirms a valid result
Counting unit: one accepted submission, with deduplication handling
Required attributes: question type, experience version, trial group (if valid)
Exclude: unnecessary personal content or sensitive data unrelated to purpose
Serves: submission success rate and error detection by cohort/version
~~~

Events are **observation instruments**, not an excuse to collect every possible datum. Privacy, retention limits, and notice/consent mechanisms must be followed per applicable policy.

## 14. Choose Metrics From Hypotheses, With Guardrails

A team should separate **primary learning metrics**, **non-negotiable quality/safety metrics**, and **diagnostic signals**.

### Example for I2 – wrong-answer explanations

| Type | Example | Purpose |
| --- | --- | --- |
| **Proximal outcome** | Share of wrong-submission users who continue to the next review question within a defined window. | Check whether explanations support continued practice. |
| **Comprehension signal** | Learners can explain why they erred or answer a similar question afterward. | Avoid equating clicks with learning. |
| **Usage signal** | Explanation open rate, reasonable reading time, qualitative feedback. | Diagnose UI/content. |
| **Technical guardrail** | Submission error rate, response latency, authorization and data incidents. | Detect harm caused by the change. |
| **Experience guardrail** | Learners do not get answers spoiled too early, nor encounter confusing extra clicks. | Protect users from a counterproductive improvement. |
| **Maintenance cost** | Time to author/update explanations and content defect count. | Assess viability when scaling. |

### 14.1. Conditional hypothesis template

> "Among new learners who appropriately consented to the trial, showing a short explanation after a wrong answer will increase continuation to the next review question compared to a wrong-only experience. We will monitor errors/latency and evaluate qualitative feedback before deciding to expand."

You do not need to force every hypothesis into a high-precision number before baseline data exists. If current performance is unknown, **measure a baseline or run exploratory trials first**, then set appropriate decision thresholds.

### 14.2. A "North Star Metric" cannot replace the whole system

An aggregate metric like "return-to-study rate" helps set direction, yet often moves due to many factors: exams, content quality, schedules, or promotions. A small slice needs **signals close to the behavior it affects**, while also checking quality and long-term outcomes once enough time passes.

## 15. Reading Feedback Data Without Over-Concluding

Suppose the team tests I2 across two classes with equal learner counts:

| Observed group | Learners who answered wrong | Learners continuing to review question | Observed rate |
| --- | ---: | ---: | ---: |
| **A – wrong notice only** | 100 | 38 | 38% |
| **B – with short explanation** | 100 | 54 | 54% |

The observed difference is:

\[
54\%-38\%=16\ \text{percentage points}
\]

This is purely **illustrative example data**, not real study results, and is **not sufficient to prove the explanation was the cause**. The two classes may differ in skill level, question difficulty, instructors, or motivation. Sample size and grouping method may not support firm conclusions.

### 15.1. Questions to check before deciding

1. How were the two groups chosen? Was it randomized or were there known differences?
2. Were the questions and timing equivalent?
3. Were learners double-counted or excluded in ways that introduce bias?
4. Is "continuing" defined as clicking a button or actually starting the next question?
5. Did errors occur in only one version?
6. Did explanations contain wrong content or accidentally reveal answers before submission?
7. Are there qualitative observations explaining **why** some still dropped off?
8. Is there enough time and sample size to assess stability upon scaling?

If more reliable causal estimation is needed, design a **controlled experiment with appropriate grouping**, considering statistics and experimentation ethics. In many situations, a **small usability test** suffices to reveal design flaws needing fixes before running large-scale comparisons.

### 15.2. Decisions should rest on evidence and risk

A result like the one above may indicate **explanations are worth exploring further**, not automatic permission to open to all users. If submission errors rise or explanation accuracy is lacking, the team must fix those first.

**Do not optimize a metric by harming the experience.** For example, forcing learners to click "Next question" just to close a dialog can inflate clicks without improving comprehension.

## 16. Optimizing Time to Feedback via Workflow Metrics

Small slices can be built faster, yet if they sit waiting for review, testing, or release, user feedback still arrives late.

### 16.1. Four milestones to distinguish

- **Lead time:** time from when a request is recorded/accepted to completion per defined policy.
- **Cycle time:** time from when work begins to completion per the Definition of Workflow.
- **Time from Done to Released:** waiting time after an Increment meets DoD until user groups can use it.
- **Time to feedback:** time from posing a question/deciding to test until sufficient evidence exists to consider the next step.

Teams must **publish measurement boundaries**. A story might be Done on day 4, released on day 6, and yield feedback after day 9; do not report "feedback lead time of 4 days" just because cycle time to Done was four days.

### 16.2. Example flow map of a small slice

~~~mermaid
flowchart LR
    A["Clarify & slice\n0.5 days"] --> B["Wait for content decision\n1 day"]
    B --> C["Code + test\n1.5 days"]
    C --> D["Wait for review\n1 day"]
    D --> E["Integrate, meet DoD\n0.5 days"]
    E --> F["Wait for release readiness\n0.5 days"]
    F --> G["Trial with learners\n1 day"]
    G --> H["Analyze feedback & decide"]
~~~

Illustrative total duration from start of clarification to completion of the trial:

\[
0.5+1+1.5+1+0.5+0.5+1=6\ \text{working days}
\]

In this example, **waiting** accounts for 2.5 days (content decisions, review, and release). Cutting coding time from 1.5 to 1 day while keeping all queues unchanged only brings feedback 0.5 days earlier. Teams should inspect real bottlenecks before pushing coding speed.

These figures are **illustrative assumptions**, not standard durations for every story or individual capacity.

### 16.3. Additional signals to monitor

| Metric | Used to understand | Caution |
| --- | --- | --- |
| **WIP (work in progress)** | Are too many slices half-done? | High WIP usually lengthens queues; thresholds are contextual. |
| **Work item age** | Which slice has been open too long and why? | Supports resolving blockers, not ranking individuals. |
| **Throughput** | How many items does the system finish per period? | Closing more tickets does not by itself prove value. |
| **Blocked time** | How long are items waiting on permissions, content, reviews, or environments? | Record reasons clearly; avoid hiding bottlenecks. |
| **Post-release defects** | Is early delivery reducing quality? | Read alongside severity and affected user count. |
| **Time to useful feedback** | Is the team learning and reprioritizing quickly? | Fast yet biased data can lead to poor decisions. |

### 16.4. Do not use story size to grade individual productivity

If story points are used, points only support team-level conversation and estimation. Never equate "person A did 13 points" with higher productivity than "person B did 8 points." Many vital contributions—testing, helping with reviews, clearing dependencies, and safeguarding quality—are collective efforts.

## 17. Scrum: Using Sprint Goal and Product Backlog to Pick Valuable Slices

In **Scrum**, users and product outcomes connect to purposeful structures:

- **Product Owner:** accountable for maximizing value and effective Product Backlog management, including ordering items.
- **Developers:** select Product Backlog Items for the Sprint during Sprint Planning after discussion and plan the work to create a DoD-compliant Increment.
- **Scrum Master:** supports proper Scrum adoption and Scrum Team effectiveness, helping remove impediments.
- **Product Goal:** long-term product objective.
- **Sprint Goal:** shared objective within the Sprint, allowing plan adaptation while maintaining focus.
- **Increment / DoD:** usable quality standard, not just "partially done."
- **Sprint Review:** inspects Sprint outcomes and collaborates with stakeholders on next adaptations; **not a mandatory release gate**.
- **Sprint Retrospective:** improves collaboration and quality, including slicing and feedback-gathering capability.

### 17.1. A good Sprint Goal is not a ticket list

**Weak list:** "Finish UI, API, database, and three reports."

**More valuable goal:**

> "New learners can complete one Java multiple-choice question and receive reliable right/wrong feedback to continue practicing."

One Sprint can produce **multiple Increments**, though not every PBI needs a separate release. Small slices give the team opportunities to deliver/gather feedback before Sprint Review when appropriate.

### 17.2. When feedback arrives mid-Sprint

If I1 is tried early and learners misunderstand the feedback, Developers and the PO discuss the impact on the Sprint Goal. The Sprint Backlog can be adapted to address important issues while preserving DoD and the shared goal. **Do not force the team to finish all initial tickets regardless of evidence.**

However, receiving new feedback does not mean anyone can drop in tasks directly to alter plans informally. In Scrum, the Product Owner is accountable for Product Backlog ordering, Developers manage the implementation plan, and everyone collaborates transparently.

## 18. Kanban and XP: Reducing Waste Before Speeding Up Releases

### 18.1. Kanban: seeing where a slice waits

An illustrative flow board:

~~~text
Ready -> Develop (WIP <= 3) -> Review (WIP <= 2) -> Verify -> Done
                                                |
                                               blocked

Done -> Release ready -> Released -> Feedback observed
~~~

These columns and WIP limits are only **design examples**, not a mandatory Kanban structure. If small slices repeatedly sit in Review for three days, fix the queue and review capacity rather than pulling more new work so everyone "has a task."

**Useful policy:** when the Review column is full, Developers prioritize helping items waiting to finish or clearing blockers; only pull new work when appropriate. An explicit expedite path for urgent incidents can exist if the product requires it, with strict criteria so not every request becomes urgent.

### 18.2. XP: preserving quality on every slice

**Extreme Programming (XP)** practices support incremental delivery:

- **TDD:** write tests for expected behavior, implement just enough, then refactor.
- **Continuous Integration:** integrate frequently, catch defects early.
- **Refactoring:** preserve adaptability as slices are continuously added.
- **Pair Programming / review:** share domain understanding and reduce oversights.
- **Simple Design:** avoid building AI, dozens of settings, or speculative architecture if the first slice does not need them.
- **Small Releases:** enable feedback at an appropriate scope without treating the Sprint's last day as a default release gate.

These practices do not eliminate the need to understand users. A team can write clean code for a feature **nobody needs**. Therefore, engineering excellence and value feedback must go together.

### 18.3. Lean: optimizing the entire learning loop

A team can release daily yet **never observe users**, or collect hundreds of comments without **changing the backlog**. Lean reminds teams to look across the whole flow from need → Increment → usage → learning → decision, reducing **waiting, handoffs, rework, and WIP**.

## 19. Cross-Team Dependencies Must Not Delay All Feedback

An end-to-end slice may cross **multiple specialist teams**: question content, web app, grading service, Identity, and operations. If each group only completes its layer and hands off sequentially, the product team may not get an Increment on time.

### 19.1. Collaborate by behavior instead of handing off full layers

| Situation | Delay-prone approach | Higher-value collaboration |
| --- | --- | --- |
| Grading API and UI | Backend finishes the whole API, then frontend starts. | Agree on the contract for one question; integrate the first slice early. |
| Explanation content | Wait for instructors to author explanations for the whole course. | Pick a few key questions with verified explanations to test value. |
| Access control | "Ask Identity to review once the feature is done." | Clarify permissions when slicing, with negative tests from the start. |
| Test environment | Wait until end of Sprint for an integration environment. | Set up environments and contract tests early. |
| Release decision | Wait for a recurring meeting with no real obligation. | Publish release conditions, owners, and criteria to trial once ready. |

### 19.2. A contract change needs an owner

If the grading service alters response structure, the UI and progress-saving layer may be affected. Identify **who owns the contract, which consumers depend on it, compatibility tests, and cutover timing**.

Do not fake an "end-to-end" slice by skipping real integration and declaring Done. **Mocks/prototypes** are useful for discovery, but must be labeled accurately with their state and risks.

### 19.3. Value slicing may require cross-functional collaboration

A small learner story may contain several technical tasks. That does not make the story "too big" if the team can coordinate, implement, and verify it within a reasonable timeframe. **Do not turn every task into a story** just to report higher completion counts.

## 20. Early Feedback and Privacy: Do Not Experiment at All Costs

Testing products early on real users brings clear responsibilities for safety and trust.

### 20.1. Practical principles

- **Limit data collection** to the question being validated; do not log personal answers or unnecessary identifying info.
- **Enforce proper permissions** for learners, instructors, and support staff.
- **Disclose purpose and participation mechanisms** for trials per applicable policies/laws; respect user choice.
- **Do not degrade essential learning experiences** or deliberately disadvantage learners just to boost a metric.
- **Do not hide limitations:** trial scope must be described honestly.
- **Provide support when errors occur**, even when open only to a small group.
- **Do not use sensitive data in logs, screenshots, or tests** without appropriate controls.
- **Ensure accessibility** at a necessary level; learners using assistive tech/devices should not be excluded by default without consideration.

### 20.2. Canary does not replace quality

A severe authorization bug affecting 1% of users is still a severe bug. **Small rollouts only limit exposure scope**; they do not legitimize work failing the DoD.

### 20.3. Feature flags do not fix data defects

Turning off a flag can block UI access, but does not automatically undo miswritten data, emitted events, or already executed background jobs. For slices touching exercise history, assess **data consistency and recovery plans**, not just an on/off toggle.

## 21. When to Stop, Expand, or Pivot

The goal of feedback is not to rubber-stamp the team's prior decision, but to **reduce uncertainty and make better decisions**.

### Post-slice decision framework

| Observed result | Question to ask | Suitable actions to choose from |
| --- | --- | --- |
| Users complete the task, quality is stable, value fits. | Should we expand scope or is more confirmation needed? | Expand in stages or pick the next slice. |
| Users find it yet misunderstand the feedback. | Are wording/UI causing confusion? | Fix basic interaction before adding features. |
| Users do not open the feature. | Is it an issue of need, discoverability, permissions, or sampling? | Interview/observe more; possibly change placement or hypothesis. |
| Many click explanations yet still quit. | Is content confusing, inaccurate, or lacking context? | Improve content, test comprehension. |
| Submission errors rise. | Is DoD, infrastructure, or new load violated? | Restrict rollout, fix, run root-cause analysis. |
| Data inconclusive. | Are sample, measurement, or duration appropriate? | Adjust experiment/measurement; do not declare win yet. |
| Value hypothesis unsupported. | Is there a simpler alternative worth trying? | Pivot or stop investment; update Product Backlog. |

Do not apply mechanical thresholds to every product. What matters is **stating decision criteria before looking at numbers**, while staying open to unexpected findings and unforeseen risks.

### 21.1. A "failed" result can save investment

If I2 shows that instructor-authored explanations do not improve continuation, the team can **halt plans to build mass AI explanations** and investigate why. That is a valuable learning result, not necessarily a project-management failure.

The goal is not for every hypothesis to be right, but to **test important assumptions before investing heavily**.

## 22. Anti-Patterns When Slicing Increments

| Anti-pattern | Why it harms | Correction |
| --- | --- | --- |
| **Splitting by database/API/UI** | Isolated parts create no user behavior; feedback waits on integration. | Cut vertical slices with end-to-end flow and DoD. |
| **"MVP" as an unsafe build** | Causes data corruption, permission leaks, or loss of trust. | Reduce feature scope, never lower quality conditions. |
| **Starting all stories at once** | High WIP, lots of nearly-done work, few Done results. | Limit WIP, prioritize finishing small slices. |
| **First feature includes all variants** | High cost and uncertainty, late learning. | Start with one common valuable flow, transparently scoped. |
| **Building only a prototype and calling it Done** | No integrated Increment, insufficient real-behavior evidence. | Distinguish prototypes from DoD-compliant product increments. |
| **Not defining learning questions** | Lots of data collected with no clarity on what to decide. | Tie each slice to a specific hypothesis and signal. |
| **Counting clicks to infer comprehension** | Clicks can rise from confusion or forced steps. | Measure closer outcomes and ask learners. |
| **Running A/B without checking groups/samples** | Distorted by cohorts, seasonality, or measurement changes. | Disclose limits, control key confounders. |
| **Waiting until end of Sprint for anyone to try** | Feedback arrives late even when Increments are Done. | Deliver/release when ready; Sprint Review is not a default gate. |
| **Releasing continuously without observing** | Output increases, yet value or errors remain unknown. | Design telemetry and feedback channels pre-release. |
| **Lowering DoD to report more Increments** | Quality drops; later slices pay heavy debt. | Protect DoD; shrink scope or fix bottlenecks. |
| **Splitting technical work into tiny tickets to boost throughput** | Ticket counts look good while users still receive no value. | Distinguish tasks from PBIs/Increments; use outcomes. |
| **Stuffing multiple hypotheses into one test** | Impossible to tell which change caused the effect. | Test key assumptions with simple enough changes. |
| **Ignoring feedback that contradicts hypotheses** | Roadmap stays unchanged despite warning data. | Update Product Backlog; choose continue/change/stop. |
| **Using canary as an excuse to skip security** | Small groups still contain real users and real data. | Keep mandatory standards; only limit rollout when ready. |
| **Treating story points as individual speed** | Encourages inflated estimates and fragmented tickets. | Use systemic, quality, and value measures. |
| **First slice has no trial users** | Zero feedback even though code is complete. | Identify cohort, release conditions, and feedback channels early. |
| **Waiting for docs/support for all future features** | Can delay value unnecessarily. | Prepare docs/support **matching the opened slice scope**, not the whole roadmap upfront. |

## 23. Quick Workshop: Splitting an Epic Into Feedback Slices

A team can run a workshop with the Product Owner, Developers, and domain/testing specialists. A Scrum Master or flow facilitator can help make the discussion effective.

### Step 1 — State the outcome and user

Write one sentence:

> "We want **[user group]** to achieve **[result]**, because they currently face **[observed problem]**."

Example: "New learners understand why they chose wrong and know how to review next, because many leave the exercise after seeing an error notice."

### Step 2 — List unknown assumptions

Separate assumptions about desirability, usability, technical feasibility, quality, security, data, and operational capacity. Highlight **high-impact and low-confidence** items.

### Step 3 — Sketch the user journey

Example:

> Open question → pick answer → submit → view feedback → understand reason → pick review step → return and continue.

The team looks for **the smallest first segment that can finish end-to-end**. If the segment is still large, constrain question type, user group, content, or rules—without dropping quality standards.

### Step 4 — Write candidate slices

Each slice needs a behavioral name, basic acceptance criteria, explicitly stated out-of-scope limits, dependencies, DoD conditions, and a trial plan.

### Step 5 — Select learning questions and feedback channels

Answer:

- Who will try it and under what conditions?
- What will we observe to know they can perform the task?
- What should we ask to understand root reasons?
- Which quality/safety metrics must be tracked?
- When and who decides the next slice?

### Step 6 — Check capacity to finish

Developers assess feasibility and risks. If a slice cannot be integrated within the desired timeframe, examine further **rules, data, variants, or dependencies** that can be split while retaining usable behavior.

### Step 7 — Commit to re-inspecting after feedback

Do not turn the whole list of candidate slices into an immutable plan. Pick a clear first step; subsequent items are **re-prioritized based on real data and the Product Goal**.

## 24. Case Exercise: Designing Increments for Course Search

An online learning platform team receives a request from the Product Owner:

> "Learners need to quickly find Java courses matching their skill level."

Initial stakeholder proposals include:

- Keyword search.
- Filters by price, language, level, topic, instructor, and rating.
- AI-personalized recommendations.
- Voice search.
- Ranking by behavioral history.
- Advanced filters and saved filters.
- Mobile, tablet, and desktop layouts.
- Admin dashboard for search behavior.

The team does not yet know whether learners usually search by **course title**, **level**, or **problem they want to solve**. Building everything before testing could take many weeks.

### Tasks

1. Write a more specific **outcome** than "build smart search."
2. Identify at least **five assumptions** needing validation.
3. Propose **four vertical slices** in a changeable order, each with clear behavior and audience.
4. Select the **smallest valuable first slice**, explaining what is deferred and what **must not be skipped**.
5. Write at least **three acceptance scenarios**, covering no results, view permissions, and errors.
6. Choose two **value signals**, two **quality guardrails**, and a qualitative feedback method.
7. Propose a controlled release approach for the first slice.
8. Suppose only **5 out of 20** test users find a suitable course in an agreed task. What can and cannot be concluded?
9. After feedback, users say "I don't know which courses are for beginners," while title search works well. Which slice will you prioritize next?
10. If testing reveals search results expose unpublished courses, can you release to gather feedback and fix later?

## 25. Reference Solution Guide for the Exercise

### 25.1. Outcome and assumptions

**Illustrative outcome:**

> "New Java learners can find and open the right course page matching their needs in a clear test task, without being routed to content they lack permission to access."

Some assumptions:

- Learners know course titles or relevant keywords.
- They understand how the system labels skill levels.
- Search result ordering is helpful enough.
- Course titles/descriptions are up to date and matched accurately.
- Users distinguish public courses from restricted courses.
- Search performs fast enough on real data.
- Learners will use level filters if provided.
- Finding the right course leads to opening the course page and starting study.

### 25.2. Four candidate vertical slices

| Slice | Result learners get | Hypothesis to test |
| --- | --- | --- |
| **S1 – Basic title/keyword search** | Learner enters keyword and opens a matching public course page, handling no-results and errors. | Is the basic search flow discoverable and usable? |
| **S2 – Clear level display in results** | Learner sees verified level labels, understanding who the course is for. | Is missing level info the cause of wrong picks? |
| **S3 – Filter by supported level** | Learner narrows results by beginner/intermediate within defined scope. | Do filters help find matching courses faster? |
| **S4 – Order by meaningful criteria** | Learner sees results sorted by a transparent need-based criterion. | Does sorting improve finding the right course? |

**Voice search and AI** are unnecessary before core assumptions are tested. Slices can be reordered: if S1 reveals the main barrier is level info rather than keywords, S2 can be prioritized quickly.

**Must not be skipped:** permissions and course publish status, safe data/URL handling, accurate results within scope, error handling, and DoD.

### 25.3. Gherkin for slice S1

~~~gherkin
Feature: Search public courses by keyword

Scenario: Keyword matches courses
  Given the learner is viewing the catalog of authorized visible courses
  And public course "Basic Java" matches the keyword "Java"
  When the learner enters "Java" and performs a search
  Then the system displays "Basic Java" according to defined search rules
  And the learner can open the authorized detail page

Scenario: No matching course
  Given no authorized visible course matches "QuantumJavaXYZ"
  When the learner searches for "QuantumJavaXYZ"
  Then the system clearly states no results were found
  And does not display unauthorized course data

Scenario: Unpublished course
  Given an unpublished Java course exists
  When an unauthorized learner searches for "Java"
  Then results do not disclose private details of that course
  And direct URLs to the course remain protected by access checks

Scenario: Search service fails
  Given the search service temporarily cannot return results
  When the learner performs a search
  Then the UI does not falsely report that no courses exist
  And displays an appropriate notice or retry option
~~~

Slice S1 still needs checks for injection, authorization, query accuracy, and response times proportional to risk; Gherkin illustrates behavior and does not replace test suites or DoD.

### 25.4. Signals and release

**Value signals:**

- Share of participants completing the task of finding and opening the right course in a defined test.
- How well learners understand why results fit, via observation/interviews; real-world rate of opening suitable course pages can follow once measurement is defined.

**Guardrails:**

- Never expose unauthorized or unpublished course content.
- Search error rate/latency stay within agreed product criteria.

**Feedback:** run task tests with a suitable group of new learners, observe how they enter keywords, and ask what they expected. S1 can be opened to a pilot group under safe release conditions.

**5/20 result:** you can observe that **many participants in the sample did not complete the task**, requiring investigation of UI, keywords, data, and matching rules. It is insufficient to conclude all learners fail or that the algorithm alone is at fault; sample size and selection may be skewed.

**Next priority:** if the issue is knowing who a course is for, test **clear level info (S2)** before AI. If testing exposes unpublished courses, **do not release as a Done Increment** just to "get feedback"; fix permissions and quality first.

## 26. Self-Check Questions

**Q1.** An API works, but no user flow uses it yet. Is it automatically a Done Increment?

**Answer:** No. You must evaluate usable progress, integration, and compliance with the product's DoD. Completing an API task does not guarantee a meaningful Increment.

**Q2.** Why does horizontal splitting by backend/frontend/QA often delay user feedback?

**Answer:** Separate parts create no end-to-end behavior; you must wait for full assembly and end-to-end testing before usable software exists.

**Q3.** Can a small slice skip authorization testing when releasing to 10 users?

**Answer:** No. Limiting user count does not remove obligations for data protection, permissions, and DoD.

**Q4.** Are MVP, prototype, and Increment the same concept?

**Answer:** No. A prototype serves discovery; an MVP is a minimum way to test key hypotheses; a Scrum Increment is an integrated, usable step meeting DoD. An MVP can contain multiple Increments.

**Q5.** If learners click explanations frequently, can we conclude they learn better?

**Answer:** No. You need learning/behavioral signals closer to outcomes and qualitative feedback; clicks can rise because content is confusing.

**Q6.** Does Scrum require waiting for the Sprint Review to release an Increment?

**Answer:** No. A Done Increment can be delivered before the Sprint ends when release conditions fit. Sprint Review is for inspecting results and adapting.

**Q7.** If a story is very large, how should it be split?

**Answer:** Pick a small user behavior passing through necessary layers; constrain variants, rules, or audience when suitable while maintaining usability and quality.

**Q8.** What differs between "released" and "delivered value"?

**Answer:** Releasing delivers capability to users; value must be validated through behavior, results, feedback, and appropriate context.

**Q9.** One version has a 54% practice continuation rate, another 38%. Can we claim the feature caused a 16 percentage-point causal gain?

**Answer:** Not yet. That is an observed difference; sampling, difficulty, timing, measurement, and experiment design must be checked.

**Q10.** Why separate Done, Released, and Feedback Observed on a flow board?

**Answer:** To see work that has met quality standards yet awaits release, or work released without value evidence. Each delay has different causes and improvement paths.

**Q11.** Must split user stories follow a fixed template to be Agile?

**Answer:** No. Story templates are conversation tools; what matters is understanding the need, behavior, verification criteria, and value creation.

**Q12.** If feedback shows the initial assumption was wrong, what should the team do?

**Answer:** Assess evidence quality, clarify causes, and adjust the Product Backlog or solution direction. Stopping a low-value direction can be a positive learning result.

## 27. Checklist Before Choosing and Releasing a Slice

### Value and hypothesis

- [ ] A user problem or product outcome is clearly described.
- [ ] Know which assumption this slice tests and why learning early matters.
- [ ] Target trial/user group and participation conditions are defined.
- [ ] Qualitative or quantitative feedback mechanisms sufficient to answer the question exist.
- [ ] Know which decisions could change after feedback.

### Size and completeness

- [ ] The slice demonstrates **end-to-end** behavior, not just one technical layer.
- [ ] Variant, rule, and pilot-group scope are stated clearly.
- [ ] Small enough for the team to finish and verify in an appropriate cadence.
- [ ] Dependencies and accountable owners are clarified early.
- [ ] Correctness, authorization, and mandatory quality are not deferred.

### Verification and release

- [ ] Acceptance criteria cover main, error, and key risk scenarios.
- [ ] Increment is integrated and meets the Definition of Done.
- [ ] **Done**, **Deployed**, and **Released** are distinguished.
- [ ] Release authority and operational/compliance policies are clear.
- [ ] Error monitoring, support, and stop/recovery mechanisms match risk.
- [ ] Learner data is not collected excessively or outside stated purpose.

### Learning and adaptation

- [ ] Metrics are clearly defined, not confusing clicks with outcomes.
- [ ] Safety, quality, and experience guardrails are in place.
- [ ] Sample limits, recruitment, and inference boundaries are considered.
- [ ] Review point and decision-maker for next steps are identified.
- [ ] Product Backlog/roadmap can be updated from evidence.
- [ ] The team improves both active work time **and waiting time for feedback**.

Checklists serve conversation, not a new bureaucratic approval gate. For very small slices, use a lighter version while **preserving essential safety conditions**.

## 28. Key Takeaways

- **A good Increment is not merely small; it must be usable, properly scoped, high quality, and enable learning something important.**
- **Slice vertically by user behavior**, not into unintegrated backend/frontend/database/QA packages.
- **Tie slices to hypotheses, trial audiences, metrics, and follow-up decisions.** If nobody observes or changes decisions, "shipping small" fails to create a learning loop.
- **Prototype, MVP, Increment, deploy, and release differ.** Name states accurately so demos are not confused with Done products or outputs with outcomes.
- **Split by workflow, variations, rules, data scope, audience, richness, or uncertainty**—never by deferring mandatory quality.
- **Definition of Done protects usability.** Incomplete work must never be logged as an Increment just to hit a date.
- **Sprint Review is not a default release gate.** Increments can be delivered before the Sprint ends when conditions are met.
- **Feedback must be designed upfront:** interviews, observations, telemetry, and guardrails should answer specific questions while protecting privacy.
- **Small-group data is a learning signal, not proof of causality.** Combine quantitative, qualitative, and contextual evidence.
- **Kanban reveals WIP/queues; Scrum maintains goals and inspection cadences; XP supplies engineering discipline so every slice meets DoD; Lean optimizes the whole feedback loop.**
- **Not every candidate slice has to be built.** After each check, the team should have the option to continue, expand, improve, pivot, or stop.
- **The ultimate goal is time from a key assumption to trustworthy understanding and real value**, not closed story counts or release frequency at all costs.

When designing Increments, start with the question: **"What is the smallest thing users can safely experience for real, and what decision does that experience help us make?"** Answering this, finishing the slice to DoD, opening it to the right audience, and actively learning from feedback is how Agile becomes a flow of **incremental value delivery, reduced rework, and continuous adaptation**.
