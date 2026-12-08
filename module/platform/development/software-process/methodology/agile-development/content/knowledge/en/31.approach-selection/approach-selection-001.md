# Assessing Uncertainty in Demand and Solution

## 1. Before Choosing a Development Approach, Ask What Is Still Unknown

An online learning platform receives a request: **"Let's build an AI lesson recommendation system so learners come back to study more."** A manager assumes the way to proceed is to write a complete requirements document and hand it to the engineering team to implement over three months. A Developer wants to experiment with a recommendation model right away. The Product Owner wonders: learners might be dropping off simply because **they cannot find the next lesson**, rather than lacking smart recommendations.

Here there are **two different uncertainties**:

1. **Demand uncertainty:** Do learners actually need a recommendation system? What problem is causing them to drop off? Who experiences the problem, how often, and what outcome is valuable?
2. **Solution uncertainty:** Once the demand is understood, can we build a solution that works correctly, is fast enough, keeps data safe, is compatible with the system, and is operable?

If the team does not yet know **whether it is solving the right problem** and invests heavily in technology, it risks delivering very well **something few people need**. Conversely, if the demand has been confirmed but the progress synchronization mechanism carries a risk of data loss, additional learner interviews **will not by themselves solve** the data consistency problem.

**Assessing uncertainty in demand and solution** is the process of clarifying **unverified assumptions**, the impact if they are wrong, the existing evidence, and **the cheapest, fastest, and safest way to learn** before committing to a solution or a delivery approach.

In the **AGILE_DEVELOPMENT** module, the goal is to use Agile values to learn through early feedback, deliver software incrementally, and continuously improve. User stories, the Product Backlog, Scrum, Kanban, XP, discovery, testing, and flow metrics are all useful, but **a practice should not be chosen merely because of a framework's name**.

> **Core principle:** Choose the approach based on **the type of uncertainty to reduce and the consequences of guessing wrong**. Do not assume by default that every piece of work needs a Sprint, every problem needs a prototype, or every technical solution must be designed completely up front.

## 2. Distinguishing Commonly Confused Concepts

**Uncertainty** is when available information is insufficient to predict or decide reliably within the scope under consideration. It is not synonymous with irresponsibility, nor does it mean the team must eliminate every unknown before starting.

| Concept | Typical Question | Example |
| --- | --- | --- |
| **Demand uncertainty** | Do users have this problem; how important is the problem? | Do learners drop out because they forget the next lesson or because the content is too difficult? |
| **Solution uncertainty** | What approach works, is feasible, and is safe? | Does the progress cache sync properly between mobile and web? |
| **Ambiguity** | Do stakeholders understand a concept/rule the same way? | Does "enrolled" mean PENDING or ACTIVE? |
| **Volatility** | Do demand, regulations, the market, or the system change frequently? | Course approval policy changes by curriculum |
| **Complexity** | Are there many interactions making behavior hard to predict? | Identity, Progress, Enrollment, and Cache interact with each other |
| **Risk** | If an assumption is wrong, what are the adverse impact and likelihood? | Opening the wrong lesson is an inconvenience; granting unauthorized access can be severe |
| **Dependency** | Does the outcome require action/decisions from another party? | Waiting for a partner to confirm an API contract |
| **Mandatory constraint** | What must not be crossed, even during an experiment? | Personal data, content permissions, DoD, contractual obligations |

### One Unknown Can Belong to Multiple Categories

"Can a PENDING learner view trial content?" can be **business ambiguity** if the rule has not been finalized. If the rule is already clear that they must not view it, but the API is not yet guaranteed to block it properly, that is **solution/technical uncertainty**. If the organization is considering changing the access policy, there are also **risks regarding product, data permissions, and decision authority**.

### Risk and Uncertainty Must Be Handled Differently

An uncertain hypothesis that is **easily reversible with low impact** can be tested early. A change with very low technical uncertainty that could **expose data** still requires strict controls. Never use "we already know how to code this" to conclude that a release is safe.

### Do Not Treat Uncertainty as a Team Weakness

Saying **"we do not yet know whether learners actually want this feature"** is valuable information. A team that pretends to know in order to protect a plan can cause the organization to invest in the wrong direction for months. The goal is to turn unknowns into **testable questions**.

## 3. Two Assessment Axes: Demand and Solution

To choose a direction, you can use a **two-axis matrix**:

- **Demand axis:** level of confidence about users, the problem, value, context, and acceptance conditions.
- **Solution axis:** level of confidence about how to implement it, technical feasibility, integration, data, safety, operations, and scalability.

This is a **qualitative thinking tool**, not an official Agile scoring standard. "High" and "low" must always be explained in terms of evidence and scope.

| Demand Uncertainty | Solution Uncertainty | Typical Situation | What to Learn First |
| --- | --- | --- | --- |
| **Low** | **Low** | Fixing a reproduced display bug with a known fix and existing tests | Deliver a small slice, check regression and effectiveness; avoid unnecessary ceremony |
| **High** | **Low** | Easy to build a quick suggestion button, but unknown whether learners need it | Observe users, test ideas/flows, measure behavior |
| **Low** | **High** | Need for progress sync is clear, but cross-device consistency is hard | Technical spike, integration tests, technical prototype, reduce architectural risk |
| **High** | **High** | Personalized AI recommendations with unconfirmed demand, hard data and technical challenges | Test the smallest value assumption, check feasibility and security in parallel with limits |

### Decision Pathway Diagram

~~~mermaid
flowchart TD
    A["An opportunity / request / problem"] --> B["Is the demand understood with evidence?"]
    B -->|"Not yet"| C["Discovery: observe, interview, prototype, and measure demand"]
    B -->|"Sufficient for current decision"| D["Does the solution have evidence of feasibility and safety?"]
    C --> D
    D -->|"Not yet"| E["Spike, POC, integration/security tests, verify dependencies"]
    D -->|"Sufficient for first slice"| F["Delivery: small value slice meeting DoD"]
    E --> F
    F --> G["Use in practice, watch outcomes and guardrails"]
    G --> H{"Does the hypothesis still hold?"}
    H -->|"Yes"| I["Expand/continue based on data"]
    H -->|"No"| J["Adjust, narrow, or stop"]
    I --> B
    J --> B
~~~

The diagram **does not require moving sequentially through every box**. Discovery and delivery can happen in parallel at an appropriate cadence. For active security or data-loss issues causing harm, the team must **respond immediately**, without waiting for a product experiment cycle.

## 4. Demand Uncertainty: Do Not Only Ask "Do Users Like It?"

Demand is not a feature poll. You need to look at **who the users are, what outcome they want to achieve, in what context the problem occurs, and the value of solving it**.

### Six Groups of Questions About Demand

1. **Right users?** New learners, returning learners, instructors, administrators, or support staff?
2. **Right problem?** Do they struggle to find lessons, lack time, lack motivation, or lack access permissions?
3. **Frequency and impact?** Does the problem happen once or repeatedly; does it cause drop-off or only minor inconvenience?
4. **Current behavior?** How do users handle it today, what workarounds exist, and what is the cost of those workarounds?
5. **Value of the change?** What outcome improves, who bears the cost, and is there a risk of disadvantaging other users?
6. **Rules and acceptance conditions?** What counts as "successfully continuing study," who has permission, and what cases must not be allowed?

### "Requested by a Stakeholder" Does Not Necessarily Mean "Needed by Users"

A stakeholder might request a dashboard with 20 charts because they lack the ability to spot at-risk learners. The real need might be **a reliable alert and timely support action**. Asking only "which charts do you want?" easily locks in the solution too early.

### Desirability, Usability, Viability, and Ethics

Demand uncertainty can include:

- **Desirability:** do users want this outcome?
- **Usability:** can they understand and use the solution in their real context?
- **Viability:** does the outcome fit the operating model, economics, product policy, and organizational goals?
- **Impact and fairness:** does the feature overlook or disadvantage any group of learners?

A solution many people find attractive may **not be economically viable**, or may create unintended impacts on privacy. Therefore, **"users like it" is not enough to commit to a release**.

### Demand May Be Clear in a Narrow Scope but Unclear at Broader Scope

The platform may know for sure that learners in **linear courses** want to open uncompleted lessons, while not knowing whether that feature fits **elective courses, offline learning, or scheduled live classes**. Do not declare demand validated for the entire product based on a single segment.

## 5. Solution Uncertainty: Feasible Does Not Just Mean "Can Write the Code"

Once demand is understood, the team needs to evaluate the ability to realize the outcome within **technical and operational constraints**.

| Aspect | Question | Verification Example |
| --- | --- | --- |
| **Algorithm/logic** | Can the rules be implemented accurately for edge cases? | Unit tests for selecting the next lesson when a lesson is completed |
| **Integrated systems** | Do services exchange data according to the contract? | Contract tests between Learning and Identity |
| **Data** | Is data complete, accurate, up-to-date, and consistent? | Write progress on mobile, read on web |
| **Concurrency** | Can two simultaneous requests create an invalid state? | Integration test with two concurrent enrollment requests |
| **Security and permissions** | Can an unauthorized user access the API route directly? | API/security integration tests |
| **Performance/availability** | Does the flow meet load and agreed targets? | Cohort load/latency checks, monitoring |
| **Operations** | Are there ways to detect, roll back, recover, and support? | Canary, feature flag, runbook, restore drill |
| **Compatibility** | Will existing clients break when contracts/schemas change? | Consumer contract tests, migration plan |
| **Skills/dependencies** | Does the team have the capability, permissions, and environment to deploy? | Technical spike, stakeholder alignment |
| **Cost** | Are infrastructure, licensing, and operations within limits? | Cost estimates with assumptions, small load test |

### Weak Evidence: "We Have Done a Similar Project Before"

Experience helps form hypotheses, but it is not enough to guarantee external APIs, legacy data, or real load on a new system. When the consequences of being wrong are high, **prove a small capability** under conditions close to the risk being addressed.

### Stronger Evidence: Test Exactly Where It Could Break

If you are worried that two devices will read inconsistent progress, a polished UI prototype does not reduce the core uncertainty. An integration test that writes on device A and reads in session B, verifying the consistency contract and conflict scenarios, will be far more valuable.

### New Technology Can Increase Both Axes of Uncertainty

AI recommendations might not even be desired by learners, while also raising questions about training data, recommendation quality, cost, bias, and privacy. "The library ran a demo" only proves **partial feasibility**, not that the product has value or can be deployed safely.

## 6. Requirements Ambiguity and Demand Uncertainty Are Not Identical

Sometimes you do not need market research; you simply need **someone with authority to confirm a rule**.

Example:

> "Enrolled learners can enter the lesson."

This statement is not clear enough: some courses enroll as **ACTIVE immediately**, while others require review and stay in **PENDING** status. If the business contract already exists, the problem is **clarifying and sharing the right rule**, not running an A/B test to see whether authorization checks should be removed.

### Four Ways to Reduce Ambiguity

- Write acceptance examples for **main, rejection, and boundary cases**.
- Use **Three Amigos/ATDD**: business, Developers, and a testing perspective confirm together.
- Use a **decision table/state machine** for permissions and states.
- Record **who holds decision authority, the decision itself, and conditions for change**.

### Illustrative Decision Table

| Enrollment Status | Course Requires Approval? | Permitted to Open Restricted Content? | What UI Should Explain |
| --- | --- | --- | --- |
| Not enrolled | Yes or no | No, except public content per policy | Not enrolled |
| PENDING | Yes | No | Pending approval |
| ACTIVE | Yes or no | Yes, if other conditions are met | Studying / enrolled |
| REJECTED | Yes | No | Request rejected |
| EXPIRED | Per policy | No if access has expired | Renewal required or contact support |

**This table is only a learning model.** Each organization must confirm its actual rules; never use an example to alter an access-permission contract on your own.

### Distinguish "Not Knowing the Rule" from "The Rule Might Change"

If a rule has already been issued but documentation is missing, fix the **source of truth and clarification flow**. If the organization is considering changing the policy, the demand and feasibility of the change must be assessed with the authorized decision-makers, risks, and data.

## 7. Types of Evidence That Help Assess Demand Uncertainty

No single data source reflects demand perfectly. Interviews can be rich in context but small in sample size; analytics have larger volume but do not by themselves explain **why** users act that way.

| Source | What Can Be Learned? | Limitations to Remember |
| --- | --- | --- |
| **Contextual interviews on real situations** | Motivations, workarounds, and context | Participants misremember or say what they think they should do |
| **Task observation** | Where users struggle step by step | Test scenarios may differ from real habits |
| **Support tickets** | Cases causing clear frustration | Only includes people who proactively report and reflects support categorization |
| **Product analytics** | Frequency, completion rates, and drop-off points in journeys | Requires clear event definitions, denominators, cohorts, and data protection |
| **Surveys** | Priority signals and perceptions across a broader sample | Leading questions, self-selection bias, response rate |
| **Usability tests** | Whether users understand a prototype | A prototype does not prove long-term demand or real-world behavior |
| **Cohort/pilot experiments** | Observed behavior when a feature is usable | Needs guardrails, proper sampling, and suitable duration |
| **Market/competitor evidence** | Other existing ways to solve the problem | What competitors do is not necessarily what your users need |

### Good Interviews Ask About Specific Past Events

Instead of **"If there were AI recommendations, would you use them?"**, try:

- "The last time you came back to study after a few days away, what did you do first?"
- "Did you remember where you left off, and how did you find the next lesson?"
- "What took up most of your time?"
- "What method did you use to remember or save your study position?"
- "Why did you decide to stop or continue studying?"

These questions **do not automatically eliminate bias**, but they are much less likely to nudge users into agreeing with an idea that was just pitched to them.

### Counting Clicks Is Different from Counting Users

A learner might click "Continue Learning" five times because the app is unresponsive. If you only count clicks, you might think the feature is loved. Choose the **right unit**: valid requests, unique learners, study-return sessions, or completed journeys.

### Do Not Use Personal Data Beyond Permitted Scope

Demand testing must comply with privacy policies, have a proper legal/data-processing basis, minimize storing raw data, and protect vulnerable users. Never copy the entire learner history onto a personal laptop just for discovery.

## 8. Ways to Reduce Solution Uncertainty Without Building the Whole Product

If a technical assumption is unproven, the team can choose **evidence smaller than a complete production feature**.

### Distinguishing Prototype, Spike, Proof of Concept, and Increment

| Form | Main Question | Output and Limits |
| --- | --- | --- |
| **Experience prototype** | Do users understand the flow, wording, and interactions? | Paper/Figma/simulated UI model; usually does not prove operational engineering |
| **Technical spike** | What is unknown and how should we learn it? | Timeboxed technical investigation/test results; not production code by default |
| **Proof of concept (POC)** | Can a specific technical capability work? | Proves partial feasibility; may omit production hardening |
| **Vertical slice** | Do components collaborate to produce a small, correct end-to-end result? | An integrated slice across UI/API/data with appropriate quality |
| **Experiment/pilot** | Do users or the system behave as expected within a controlled scope? | Evidence from a real cohort/conditions, accompanied by guardrails |
| **Increment meeting DoD** | Does the product piece meet the shared quality standard and is it usable? | A verified part of the product, not an ad-hoc demo |

### A Spike Needs a Question and a Stop Point

Good spike:

> "Within at most two working days, check whether a versioned progress mechanism can prevent returning stale data when two devices update close together; conclude with tests, trade-offs, remaining risks, and a recommendation."

Weak spike:

> "Research sync technology until it looks okay."

A spike does not necessarily produce mergeable code. If experimental code is brought into the real product, it **must be reviewed, finished, and meet the appropriate DoD/engineering standards**. Never call technical test results a ready-to-use Increment just because a demo ran.

### A Prototype Can Confirm Usability but Not Yet Adoption

In a usability test, learners open the right lesson through a clear button. That reduces the uncertainty **"do users understand the UI?"** It does not yet prove that learners will return more often in real life, or that the solution will sync reliably across thousands of devices.

### Design Tests So They Can Fail

A test that only logs **"demo succeeded"** with easy data and operators who already know every click may not reduce uncertainty. Set **failure conditions or acceptance boundaries** up front, such as two concurrent requests still creating only one ACTIVE enrollment.

## 9. Assessing Strength of Evidence and Confidence in Conclusions

A chat comment, an interview, and an integration test do not carry the same meaning. You must assess **whether the evidence answers the right question**.

### A Qualitative Discussion Scale

| Illustrative Evidence Level | Example | What Can Be Cautiously Concluded |
| --- | --- | --- |
| **Untested assumption** | "Everyone probably wants AI recommendations" | Only enough to formulate a discovery question |
| **Opinions and experience** | Two stakeholders think learners need AI | Provides a hypothesis; learner behavior is unknown |
| **Preliminary observations** | Several learners report trouble finding old lessons | Signs of a problem; prevalence is unknown |
| **Targeted verification** | Usability tests across multiple cases with clear behavioral data | Reduces uncertainty for the tested task/flow |
| **Pilot with guardrails** | Target cohort uses real feature; outcomes and errors observed | Stronger evidence within the pilot scope |
| **Repeated observation in relevant contexts** | Behavior and quality remain stable across multiple waves/cohorts | Increases confidence, but does not guarantee every future context |

This is **not a fixed scientific scale**; its value depends on **relevance**. A rigorous API test is strong evidence for authorization, but weak evidence for whether learners want AI recommendations.

### Evidence Quality Checks

- **Right target group?** Did the sample consist of real learners or mostly internal staff?
- **Right context?** Does testing on linear courses represent elective courses?
- **Right behavior?** Did users say they liked it or actually complete the task?
- **Right environment?** Did the POC run locally or under load and data conditions similar to production?
- **Right denominator?** Do we know who was eligible but did not use it?
- **Enough time?** Is the first week different from term start?
- **Is there disconfirming evidence?** How were failure cases recorded?

### "No Evidence of Failure" Does Not Equal "Proven Success"

If a pilot has 10 learners and nobody hits a bug, you cannot claim the system has eliminated all rare bugs. If a POC runs with a few records, you cannot extrapolate performance to hundreds of thousands of records or intermittent networks.

## 10. Choosing Validation Depth Based on Impact and Reversibility

**High/low uncertainty** is not enough. You must weigh **the impact if the assumption is wrong**, recoverability, cost of change, and mandatory obligations.

| Situation | Uncertainty | Impact if Wrong | Prudent Choice |
| --- | --- | --- | --- |
| Change "Continue Learning" button label for a small cohort | Demand/usability still unclear | Low if easily reversible and permissions unaffected | Prototype or controlled pilot |
| Sync progress across two devices | Medium/high technical uncertainty | Could overwrite/lose progress | Integration tests, data strategy, and rollback |
| AI recommendations based on personal history | Both demand and solution may be high | Privacy, recommendation quality, cost | Confirm problem, data, and authority before scaling |
| Change PENDING policy to grant study access | May be clear in code but ambiguous in authority | Unauthorized content access | Do not test on your own; confirm business/security policy |
| Refactor a private method with existing tests | Low demand, low technical uncertainty | Low with proper regression tests | Proceed with normal engineering; no large workshop needed |
| Hard-to-reverse historical data migration | Technical uncertainty may be high | Data loss and commitment breach | Migration plan, backup/restore, procedural verification |

### Distinguish Easily Reversible from Hard-to-Reverse Decisions

A UI experiment behind a feature flag with an immediate kill switch is usually easier to reverse than deleting historical data. **The harder a decision is to reverse, the stronger the evidence and safeguards needed before acting.**

### Guardrails Are Not Variables to Optimize

Never test relaxing permission checks on a group of learners to see if conversion rises. You may test different experiences **within safe and permitted boundaries**, but access permissions, data protection, and the Definition of Done are not things to trade off for growth KPIs.

### Escalation When Exceeding Decision Authority

Developers can choose how to organize code and tests. The Product Owner is accountable for value and the Product Backlog. Legal/data rules or safety exceptions require **the corresponding decision authority**. No 2×2 matrix grants extra authority to a team.

## 11. Turning Questions into Falsifiable Hypotheses

To reduce uncertainty, the team should state **what it believes, the expected outcome, how to test it, and what would make it change its decision**.

### Demand Hypothesis Template

~~~text
We believe that:
  <user group> faces <problem> in <context>.

If we provide:
  <solution slice or experience change>,

then:
  <observable behavior/outcome> will change.

Current evidence:
  <real observations, counts, timeframe, limits>.

Smallest safe test:
  <prototype/observation/pilot>.

We will reconsider if:
  <unexpected outcome, side effect, or sample limitation>.
~~~

**Example:** "Learners in linear courses who have completed at least one lesson often spend time finding the next lesson when returning; a 'Continue Learning' button can help them open the right lesson in fewer steps."

This hypothesis can be tested through journey observation, usability testing, and cohort usage data. It does not assume AI is the solution.

### Solution Hypothesis Template

~~~text
Technical risk:
  <mechanism that may fail or unknown limit>.

Candidate solution:
  <design/algorithm/mechanism>.

Evidence needed:
  <tests/POC/benchmark/contract and data conditions>.

Safety conditions:
  <invariants, DoD, data, authority, recovery>.

Stop point:
  <unmet outcome that triggers choosing another option>.
~~~

**Example:** "Progress versioning can prevent reading stale cache. An integration test writing on mobile and reading on web must open the right lesson according to the consistency contract; if regression writes or wrong reads are detected, do not roll out."

### Distinguish What Is Being Measured

An experiment may **fail to falsify a hypothesis** because the sample size is too small, not because the hypothesis is definitely true. Record statuses as **supported within scope**, **refuted**, or **inconclusive**, instead of forcing every experiment into "success/failure."

## 12. Quick Assessment Using an Assumption – Evidence – Action Table

To reduce opinion-based debates, each key assumption can be placed in a table:

| Assumption | Uncertainty Axis | Current Evidence | Impact if Wrong | Appropriate Test |
| --- | --- | --- | --- | --- |
| Learners want a button to open the next lesson | Demand | Support feedback from several learners | Medium | Journey observation, small prototype |
| Learners want AI to recommend new courses | Demand | Stakeholder idea, no behavioral evidence | Medium/high due to cost and data | Interviews/value check before building a model |
| API returns the right lesson from current progress | Solution | Unit tests for linear rules | Medium | Vertical slice + integration tests |
| Cache syncs across devices | Solution | No multi-session tests yet | High due to progress data | Spike and data consistency testing |
| PENDING is granted study access | Business/compliance | Conflicts with current policy | High | Authorized owner clarification; access-denial tests |
| AI model can use learner data per policy | Solution/governance | Data usage not yet reviewed | High | Data scope assessment, privacy/security review |

### A Priority Table Is Not a Tech Voting Sheet

Prioritize **assumptions where a wrong choice is costly or dangerous**, not the feature that sounds most exciting. For example, an authorization-leak risk may require immediate handling even if customer feedback frequency is low.

### Be Very Careful When Quantifying Confidence

Teams may use a qualitative scale **Low – Medium – High** or a 0–3 scale for discussion. However, **"confidence = 87%"** means nothing without a proper estimation method or data. If scores are used, publish **the definition of each level and its evidence**; do not confuse internal rating scores with statistical probability.

## 13. Uncertainty Matrix and Choosing Next Steps

### Quadrant 1: Clear Demand, Clear Solution

**Example:** fixing a reproduced button alignment bug where both requirements and testing approach are clear.

Priorities:

- Deliver a small change, integrate, and run risk-based regression tests.
- Use a sufficiently transparent board/workflow without adding unnecessary layers of discovery.
- Verify the symptom is fixed in an appropriate environment.
- Monitor a few guardrails and side effects if the fix touches a critical flow.

**Mistake:** forcing prototypes and multi-week hypothesis workshops just to fix an already well-understood bug.

### Quadrant 2: Unclear Demand, Solution Looks Simple

**Example:** adding a "Learn Now" button in many UI locations is very easy to code, but it is unknown why learners leave the page.

Priorities:

- Behavioral interviews, flow observation, and learner segment checks.
- Use prototypes or limited tests to clarify usefulness and usability.
- Frame an outcome hypothesis instead of "we must add a new button."
- Do not invest in scaling without appropriate value signals.

**Mistake:** deploying broadly because "it only takes two days to code" without observing attention cost, user experience, or consequences.

### Quadrant 3: Clear Demand, Uncertain Solution

**Example:** syncing progress across two devices is confirmed as needed, but how to keep data consistent when offline and during conflicts is still unclear.

Priorities:

- Clarify invariants and quality conditions: no backward progress overwrites, no unauthorized access.
- Run a technical POC/spike with a specific question and timebox.
- Use contract, integration, concurrency, and recovery tests.
- Carve technical slices that prove out the risk, without calling a POC a Done Increment.

**Mistake:** interviewing dozens more users to solve a known transaction limitation.

### Quadrant 4: Both Demand and Solution Are Uncertain

**Example:** personalized AI learning recommendations from historical data, with unclear demand, model quality, cost, and data policy.

Priorities:

- Reduce the biggest risk first: verify a real problem exists and assess whether the data use is permissible.
- Use experience prototypes **without processing real sensitive data** if possible.
- Pick a narrow feasibility spike to check basic capability.
- Define clear **stop-investment conditions** if value or safety is not confirmed.
- Only expand scope when evidence is sufficient for the next decision.

**Mistake:** signing a large platform contract and designing the full architecture before knowing whether learners even need that outcome.

### Uncertainty Levels Can Change in a Single Day

A new integration test can uncover additional risk; a good interview can refute a user hypothesis. The matrix is a **snapshot at decision time** that must be updated with evidence, not a permanent label for the team.

## 14. A Single-Session Assessment Workshop: From Idea to Test Decision

You do not need to start with a multi-month survey program. For a concrete product opportunity, you can run a **short 60–90 minute workshop**.

### Preparation

- Choose **one real decision** to make: for example, should we build AI lesson recommendations this quarter?
- Invite the right perspectives: Product Owner, Developers, tester, business representative, security/data if relevant, support or user representative.
- Bring a few existing sources: feedback, journey examples, bugs, permission rules, usage data.
- State clearly that **this is not evaluating individual competence**, and do not pressure anyone to sound certain.

### Six Facilitation Steps

1. **Write the user outcome to achieve:** do not start with a technology name.
2. **List assumptions:** about users, value, engineering, data, operations, and decision authority.
3. **Mark known/unknown:** record evidence, sources, and scope; separate facts from opinions.
4. **Estimate impact if wrong:** permissions, data loss, cost, rework, and reversibility.
5. **Select at most a few questions to answer first:** do not create a backlog of 100 research tasks.
6. **Assign tests and review checkpoints:** owner, expected outcome, guardrails, decision-maker.

### Output Table

| Question | Status | Next Step | Collaborators |
| --- | --- | --- | --- |
| Do learners actually struggle to find the next lesson? | Support signals exist, scope unmeasured | Observe several journeys and analyze events | PO, UX, support |
| Does a simple Continue Learning button help? | Candidate solution | Usability prototype for linear courses | UX, Developers, tester |
| Can two devices sync safely? | High technical risk | Integration spike and no-rollback-overwrite tests | Developers, operations |
| Is the data used for AI aligned with permitted purpose? | Not yet reviewed | Clarify with authorized owner | PO, privacy/security |
| When can rollout be enabled? | Depends on release policy | Define cohort, DoD, and guardrails | Developers, operations, PO |

**The best output of an assessment session** may be the decision **"do not build AI yet; test a simple Continue Learning slice first."** That is not a failure if it avoids heavy investment in an unknown.

## 15. End-to-End Example: "Continue Learning" from Demand to Solution

### 15.1. Product Context

The platform serves a three-lesson linear course. Learners can study on mobile and reopen on the web. The team receives feedback:

> "I finished the first lesson on my phone, and the next day on my computer I didn't know where to click to continue."

There are at least three assumptions:

- **Assumption N1 (demand):** many learners spend time finding their uncompleted lesson when returning.
- **Assumption N2 (experience solution):** a clear "Continue Learning" button helps them open the right lesson in fewer steps.
- **Assumption S1 (technical solution):** the system can determine the latest progress across devices without breaking permissions.

### 15.2. Do Not Rush to Turn Feedback into a Large Epic

A team might propose **AI learning-history analysis, offline sync, reminder system, progress dashboard**. Yet if hypothesis N1 is not confirmed, a small product investigation can be far more useful than estimating the entire epic.

### 15.3. Risk-Ordered Learning Plan

| Stage | Uncertainty Question to Reduce | Verification Check | Review Condition |
| --- | --- | --- | --- |
| **Demand discovery** | What difficulties do learners face when returning? | Behavior-focused interviews, support, analytics | Evidence by scenario and segment |
| **UI prototype** | Do they find and understand the button? | Usability test in the linear course flow | Observe success/failure, not just opinions |
| **Vertical slice** | Are permission and progress logic accurate? | Unit + API/security + integration tests | Meets DoD/guardrails |
| **Pilot** | Do real learners open the right lesson more easily? | Cohort with metrics and stop path | Outcomes and side effects |
| **Expansion** | Does evidence hold for other devices/courses? | Monitor by segment and contract | Evidence-based expansion decision |

### 15.4. Acceptance Criteria Clarifying Agreed Behavior

~~~gherkin
Feature: Continue learning with proper permissions and progress

  Scenario: Eligible learner opens the next lesson
    Given a learner has an ACTIVE enrollment for a linear course
    And the course has three sequential lessons
    And the learner has completed the first lesson
    When the learner selects "Continue Learning"
    Then the system opens the second lesson

  Scenario: Learner has completed the course
    Given an authorized learner has completed all three lessons
    When the learner opens the course page
    Then the system displays the completed status
    And does not navigate to a fourth lesson

  Scenario: Unapproved user cannot open restricted lessons
    Given a learner only has a PENDING enrollment request
    When the learner calls the API directly to open a restricted lesson
    Then the system denies access to the content

  Scenario: Progress updated on another device
    Given an eligible learner has completed the second lesson on device A
    And the system has confirmed the new progress per the sync contract
    When the learner selects "Continue Learning" from device B
    Then the system opens the third lesson
~~~

**Note:** Sync examples must be clearly confirmed by business and Developers regarding **when progress is considered synced**. If the product allows offline mode and eventual consistency, do not write "always instantaneous" criteria if that does not match the actual contract.

### 15.5. Boundary Between Uncertainty and DoD

Not knowing which button color is easier to spot is an uncertainty open to experimentation. However, when delivering a usable Increment, **DoD, study permissions, data integrity, and testing must all be satisfied**. Never leave safety gaps under the label "Agile experiment."

## 16. Case Study of Four Opportunities: Choosing Different Approaches

An organization has the same product team handling four types of work:

| Opportunity | Demand | Solution | Impact if Wrong | Initial Step Proposal |
| --- | --- | --- | --- | --- |
| **A. Fix wrong label on enrollment status** | Clear: PENDING must display pending approval | Clear: fix mapping, with tests | Medium, can mislead learners | Implement and run quick regression tests |
| **B. Daily study reminder button** | Unclear: some people do not want to be disturbed | Technically fairly clear | May increase annoyance, causing opt-outs | Discovery/check notification opt-in rules, pilot |
| **C. Cross-device progress sync** | Clear for multi-device learner segment | Unclear due to cache and conflicts | Could corrupt/lose progress | Technical spike + vertical slice, integration tests |
| **D. AI personalized path recommendations** | Unclear what users need | Unclear quality, data, cost | High for privacy, trust, and investment | Confirm demand, review data rules, narrow POC if valid |

### Opportunity A: No Need for Agile Theatre

The PENDING bug has a clear reproduction, confirmed rule, and understood fix. The team should handle it in the appropriate flow, run relevant tests, review/CI, and check the outcome. Forcing a multi-week discovery meeting series adds no value.

### Opportunity B: Ask the Right Audience

If you only interview active learners, the team may conclude **everyone wants more notifications**. Yet people easily annoyed or who already disabled notifications do not show up in that sample. You must look at learner segments, notification channels, opt-in preferences, and experience/privacy guardrails.

### Opportunity C: Learn Engineering Before Scaling

You cannot solve cache conflicts with a satisfaction survey. Define **data invariants**, test multi-session flows, network errors, and recovery strategies. You can deliver a first slice that only supports online sync with confirmation, instead of promising full offline support immediately.

### Opportunity D: Two Independent but Related Learning Tracks

While the Product Owner validates whether learners have a real pathfinding problem, Developers can evaluate **the ability to solve a non-sensitive part** using synthetic data. Still, authorized approval is needed for data processing if continuing. If demand lacks sufficient value, a very successful technical POC is still no reason to build the product.

## 17. Choosing Scrum, Kanban, XP, Lean, and Discovery by Problem

The uncertainty matrix suggests **what kind of learning is needed**; it **does not automatically dictate** which framework the team must use. The organizing structure also depends on work type, software delivery capability, demand cadence, and constraints.

| Prominent Situation | Potentially Useful Practice/Approach | What It Does Not Solve on Its Own |
| --- | --- | --- |
| Complex product, value-bearing solution unknown, regular inspection cadence needed | **Scrum**: Product Goal, Sprint Goal, Increment, Review, and Retrospective | Does not automatically provide user research, CI, or technical tests |
| Continuous incoming requests, multiple priority streams, queues, and blockers | **Kanban**: visualization, WIP limits, work item age, cycle time, SLE | Does not automatically confirm right demand or safe design |
| High-risk technical changes, slow tests, late integration | **XP**: TDD, CI, refactoring, pairing, small releases | Does not automatically clarify Product Goal or data permissions |
| Many handoffs, local optimization, high wait times | **Lean/VSM**: look at value stream, reduce batch size and rework | Does not replace quality boundaries or decision authority |
| Unknown what users need or whether value is real | **Product discovery**: interviews, observation, prototypes, pilots | Does not create a DoD-compliant Increment from slides and surveys alone |
| Unknown whether the system can do it | **Spike/POC, evolutionary architecture, integration tests** | Does not prove users need the outcome |
| Mandatory contracts/compliance, hard-to-reverse risks | **Risk-based governance** combined with Agile | Does not allow skipping mandatory approvals or standards |

### Scrum Is Not Only for Uncertain Demand

Scrum is useful for solving **complex problems requiring empiricism**. However, operational workstreams responding request-by-request do not necessarily benefit from fixed Sprints. Teams can use Kanban or combine flow practices with Scrum depending on context, while adhering to Scrum rules when claiming to use Scrum.

### Scrum Has Commitments, Not Just a Meeting Cadence

In Scrum, **Product Goal attaches to Product Backlog; Sprint Goal attaches to Sprint Backlog; Definition of Done attaches to Increment**. These commitments distinguish **what outcome to deliver**, **why the Sprint is valuable**, and **when the Increment is truly complete**.

### Kanban Helps Expose What Is Waiting

If the Review/Test queue is large, a team can try a policy of **finishing before starting more**, WIP limits, and watching Work Item Age. Flow metrics do not replace finding root causes in requirements; if stories constantly require re-asking business rules, you need **refinement/acceptance examples**, not just changing WIP numbers.

### XP Reduces Technical Uncertainty Through Short Feedback

TDD and CI cannot predict everything in production, but they turn understood rules into **executable evidence**. Pairing and refactoring reduce concentrated-knowledge risk. Practices must be evaluated alongside test quality and maintainability, not by count of tests or commits.

## 18. Learning Loop Length and Ability to Deliver an Increment

**Iterative** means learning and adjusting over multiple cycles. **Incremental** means adding useful, integrated parts of the product. The two characteristics can combine, but they are not synonymous.

### When Demand Uncertainty Is High

Prioritize learning loops short enough to test **major assumptions** before building too much. A prototype can change across several iterations; a real Increment provides usable capability, enabling more valuable behavioral observation for certain questions.

### When Solution Uncertainty Is High

Prioritize exploring technical risks **early in small slices**: synchronization, permissions, migrations, concurrency, or performance. Use spikes if needed, but **do not accumulate an entire Sprint of only POC documents and call them Done Increments**.

### When Both Are Low

Reduce batch size and deliver changes safely. There is no need to invent extra research cycles that generate no new information.

### A Fixed Sprint Cadence Is Not the Optimal Length for Every Experiment

An interview can happen within a day, an integration test can take a few hours, while observing retention may take weeks. Learning activities **have their own cadences**, yet they need coordination within product planning and team policies to avoid unbounded WIP.

### Do Not Trade Away DoD

If a slice does not meet DoD, it is not a Done Increment. You may **keep a technical experiment in a safe environment**, but never treat unprotected prototype code as product ready for users.

## 19. Planning by Level of Understanding: Rolling-Wave and Conditional Decisions

When uncertainty is high, a task-level plan for six months easily becomes **beautifully written assumptions**. You can plan at multiple levels:

- **Far-term:** strategic goals and constraints, major assumptions to reduce.
- **Mid-term:** candidate opportunity, technical, and risk slices to test.
- **Near-term:** work clear enough to execute, acceptance criteria, quality conditions, and feedback.

### Example for "Continue Learning"

| Decision Point | Scope That Can Be Locked | What Should Not Be Locked Rigidly Yet |
| --- | --- | --- |
| **Start** | Learner problem continuing study, permission and data guardrails | Entire AI recommendation solution |
| **After discovery** | Linear courses as priority segment, clear button shows usage signal | Offline sync for all devices |
| **After technical spike** | Which sync slice can meet the data contract | Comprehensive architecture for all future clients |
| **After pilot** | Whether to expand cohort or adjust UX | Absolute outcome guarantees for all segments |

### Forecasts Are Not Certain Promises

When work types are known and lead/cycle time distributions are relatively stable, a team can give **conditional forecasts**. However, a PBI carrying AI risk, legacy integration, or new data cannot be forecast like a known UI bug.

**The higher the uncertainty, the more transparent you must be about scope, assumptions, and ability to change decisions**, rather than fabricating false precision on delivery dates.

### Cost of Delay and Cost of Learning

One experiment may be worth doing early because guessing wrong costs months of investment; another test may be too expensive relative to the decision's impact. Ask:

1. If we wait another learning loop, what value do users/the organization lose?
2. If we build now and the assumption is wrong, what is the cost to fix or discard?
3. Can a small test significantly reduce risk or will it just create more paperwork?
4. Are there safety limits or mandatory deadlines that prevent delay?

You do not need an **exact cost-of-delay dollar figure** when data is lacking; a conditional comparison with transparent assumptions is still helpful.

## 20. Roles, Decision Rights, and Boundaries When Learning Under Uncertainty

More team autonomy does not mean permission to alter policies unilaterally. Make clear **who is accountable for value, who decides technical matters, and who accepts risk**.

### In Scrum

- The **Product Owner** is accountable for maximizing product value and effective Product Backlog management; clarifying goals and weighing discovery evidence.
- **Developers** are accountable for creating an Increment that meets DoD and self-managing how to accomplish work within the Sprint; raising technical risks and proposing ways to reduce uncertainty.
- The **Scrum Master** supports Scrum adoption and Scrum Team effectiveness, helping parties remove impediments and increase transparency.
- **Stakeholders/users** provide feedback, business constraints, and context; they do not by default have authority to direct every task inside a Sprint.

### Illustrative Decision-Rights Matrix

| Decision | Primary Driver | What Must Be Coordinated |
| --- | --- | --- |
| Next product question to verify | Product Owner with Scrum Team and stakeholders | Demand, value, risk, and Product Goal |
| How to slice, test, and design internally | Developers | DoD, contracts, study permissions, and dependencies |
| Changing PENDING/ACTIVE policy | Business/product authority | Security, API, user impact |
| Using learner data for a new purpose | Data/privacy authority per policy | Product Owner, Developers, applicable obligations |
| Enabling or stopping a production pilot | Authorized release/incident owner | Cohort, guardrails, Product Owner, operations |
| Cross-team API changes | Developers on both sides and contract owners | Compatibility, contract tests, transition plan |

The matrix must **be tailored to the organization**, not treated as a legal standard. An "experiment" must still satisfy active access-control and data-protection constraints.

### When Evidence Is Lacking but a Decision Must Still Be Made

If term start arrives, the Product Owner and stakeholders can choose **the safest slice with the best evidence**, clearly documenting unserved scope and the plan to keep learning. Never claim all uncertainty is gone or lower DoD just to hit an unsubstantiated date.

## 21. Measuring Uncertainty Reduction and Approach Effectiveness

Choosing the right way to learn does not mean always doing lots of research. Check whether **decisions improve, users receive value, and the system becomes safer**.

### Three Groups of Metrics

| Group | Examples | Traps to Avoid |
| --- | --- | --- |
| **Learning/decision** | Number of key assumptions tested, decisions changed due to data, time from question to evidence | Counting experiments or reports as an end in itself |
| **Value/outcome** | Rate of eligible learners opening the right lesson, task completion time, real feedback | Counting clicks alone and treating them as value |
| **Flow/quality** | Lead time by boundary, work item age, escaped defects, permission and data incidents | Reducing lead time by pushing bugs into production |

### Outcome Definition Example

~~~text
Correct-lesson continuation rate
  = Number of eligible learners returning and opening the right next lesson
    / Number of eligible learners returning within the measurement window
    × 100%
~~~

Suppose before the test **80/200 = 40%** of eligible learners opened the right lesson in one observation window, and after the test **99/180 = 55%** did so in the next measurement window. The observed difference is **15 percentage points**; the relative increase is **(55 − 40)/40 = 37.5%**.

These are **illustrative numbers** and do not prove the UI change caused the entire increase. The two groups may differ in activity level, course content, academic season, sampling, or concurrent changes.

### Measuring Technical Uncertainty Reduction by Ability to Detect Faults

If a cache spike produces an integration test that fails when reading stale progress and passes with the new sync mechanism, that is concrete evidence of a better-understood risk. Still, you must check **production guardrails, load scenarios, and recovery**, rather than claiming "all cases are solved."

### Metrics Do Not Replace Decisions

A dashboard may show rising throughput, yet a single severe authorization bug is still sufficient reason to halt a rollout. **Never allow average metrics to mask non-negotiable risks.**

## 22. Data Analysis Example: Two Investment Options with Different Blind Spots

Suppose the Product Owner weighs:

- **Option A:** "Continue Learning" button for linear courses.
- **Option B:** Personalized AI recommendations across all courses.

A table recording **illustrative assumptions and data**:

| Criterion | Option A | Option B |
| --- | --- | --- |
| Demand source | Repeated feedback on finding next lesson; several journeys observed | Mostly a stakeholder proposal |
| Learner scope | Linear courses with clear progress | Multiple course types, heterogeneous data |
| Demand uncertainty | Medium, frequency still needs confirmation | High, unknown who truly needs it |
| Solution uncertainty | Medium: permissions and sync need tests | High: model, quality, data, cost |
| Risks | Could open wrong lesson or wrong permission if poorly designed | Adds privacy, recommendation bias, and cost |
| Useful first test | Usability test + vertical slice with API tests | Validate problem + check data policy; then narrow POC if suitable |
| Decision actionable now | Can test linear-course slice within guardrails | Insufficient evidence to commit to full system |

### Do Not Fabricate Fake ROI from Two Tables

You can qualitatively conclude that A is easier to learn from early and lower risk in scope than B, but **never invent ROI = 217%** without cost, revenue, impact data, or an appropriate comparison baseline.

### Questions That Change Priority

If you discover all learners only struggle because of an existing progress bug, the first priority may be **fixing data and permissions**, not building a new button. If there is an obligation to support accessibility for a learner group, risk and priority can also shift despite small market share. The assessment table must **stay updatable when new information arrives**.

## 23. Situations Where Approach Selection Easily Goes Wrong

### 23.1. "The customer wrote a 100-page spec, so demand is clear"

Long documents can still miss user context or contain conflicting rules. Check **consistency, confirmation authority, and acceptance examples**, rather than inferring confidence from page count.

### 23.2. "Just run a survey to validate the solution"

If a survey asks "Would you like a great AI system that helps you learn more effectively?", results are leading. Check **recent behavior, real tasks, and alternatives**, not just how many click "Yes."

### 23.3. "The team is strong, so every solution is certain"

Even a strong Developer can lack information about external APIs, legacy data, regulations, or real load. Confidence must be paired with **context-appropriate evidence**.

### 23.4. "Spike finished means Done"

A spike can confirm a technical option, but **does not create a usable Increment** if code is not integrated and meeting DoD. Clarify research output versus product state.

### 23.5. "A good pilot means full rollout"

A small cohort, active users, or specially supported users may not be representative. Check **similarity, load limits, recoverability, and impact on other segments** before expanding.

### 23.6. "Demand is unclear so security bug fixes can wait"

Wrong. If unauthorized access or affected data exists, apply the security/incident process immediately. Never use insufficient discovery as an excuse to neglect current protection duties.

### 23.7. "If we don't know, just build a lot and see"

Delivering a valuable Increment early aids learning, but **building an entire architecture to test a small hypothesis** is disproportionate investment. Pick a slice small enough to get a signal with proper guardrails.

### 23.8. "To be Agile, remove all approval steps"

Certain data, contract, and safety controls are mandatory. Distinguish valuable approvals from unnecessary waiting; you can **move checks into the pipeline or delegate by risk** rather than deleting everything.

## 24. Guarding Against Anti-Patterns in Uncertainty Assessment

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| **Equating demand with a feature list** | Locks in solution early, misses real problem | Ask what outcome users need to achieve |
| **Assessing only technical uncertainty** | Builds a great solution for a nonexistent need | Discovery and behavioral checks before major investment |
| **Only asking users, ignoring technical risk** | Promises features hard to integrate or unsafe | Feasibility spikes, tests/CI, and guardrails |
| **Treating one stakeholder's answer as market proof** | Biased toward whoever holds authority | Triangulate with users, data, and journeys |
| **Confidence scales with arbitrary decimals** | Creates false precision | Define levels and publish evidence sources |
| **Not distinguishing ambiguity from new demand** | Wastes discovery on rules that just need finalizing | Clarify business owner and acceptance examples |
| **Treating a pretty prototype as proven demand** | Confuses usability with demand/adoption | Behavioral observation, cohort pilot |
| **Treating a local POC as production ready** | Skips integration, safety, operations | DoD, integration/performance tests, and rollout |
| **Unbounded spikes** | Prolonged research with no decision | Timebox, specific question, stop criteria |
| **Unfalsifiable experiments** | Always concludes "success" | State falsification criteria and safety thresholds up front |
| **Omitting negative permission cases** | Ships happy path while leaking data | API/security tests for PENDING and unauthorized actors |
| **Changing baseline after seeing results** | Metrics become untrustworthy | Lock milestone, cohort, and window definitions beforehand |
| **Counting only clicks or feature count** | Fails to measure user value | Journey metrics with proper denominators |
| **Treating all defects alike** | A severe permission bug is masked by minor bugs | Track severity, scope, detection, and recovery |
| **Assuming every team needs the same framework** | Adds ceremony misaligned with work type | Choose Scrum/Kanban/XP/Lean based on the problem |
| **Starting many experiments at once** | Increases WIP, hard to tell what worked | Prioritize big assumptions, run few tests with owners |
| **Optimizing velocity to prove the choice right** | Encourages story-point inflation and cutting quality | Use outcomes, flow, quality, and learning |
| **Treating a small pilot as certain causal proof** | Scales prematurely | Check sample, confounders, and representativeness |
| **Using under-protected user data** | Creates new privacy risks | Minimize data and verify authority |
| **Having no stop point when hypothesis fails** | Continues investing to defend an old plan | Continue/pivot/stop decisions based on evidence |
| **Not recording who has final decision authority** | Feedback and risks stall | Decision log, owner, and escalation path |
| **Demanding absolute certainty before acting** | Delays even small safe changes | Choose tests based on impact and reversibility |

## 25. Practice Exercise: Choosing Handling Approaches for Four Learning Platform Requests

### 25.1. Prompt

A Scrum Team is planning improvements to the learning journey. The Product Owner receives four requests:

1. **A – Bug fix:** the UI shows "Enrolled" even though the learner's enrollment is PENDING. Policy has already confirmed PENDING has no access rights.
2. **B – Study reminder:** a stakeholder wants to send daily notifications to all learners. There is no data yet on why they drop off, and some learners turn off notifications.
3. **C – Progress sync:** many learners study on both web and mobile; cross-device flow is a confirmed demand in this segment, but caching risks returning stale data.
4. **D – AI recommendations:** a group proposes building a personalized learning-path recommender using personal history; demand, data-use purpose, and model quality are unconfirmed.

The organization wants early results while complying with **DoD, study-permission rules, data limits, and rollout stop capability**.

Additional data from a "Continue Learning" trial flow:

~~~text
In the pre-trial period:
  200 eligible returning learners
  80 learners opened the right next lesson

In the post-trial period:
  180 eligible returning learners
  99 learners opened the right next lesson

In 14 recent engineering stories:
  8 stories had to re-ask business rules after starting

A current PBI:
  Demand confirmed by PO
  Unit tests for selecting next lesson are all green
  Cross-device integration tests do not exist yet
  Direct lesson-opening permissions need API verification
~~~

### 25.2. Tasks

1. Place requests A–D into the **demand/solution uncertainty matrix** and briefly explain.
2. State what evidence to gather first for B and D; why not start with full development?
3. Write **one demand hypothesis** and **one solution hypothesis** for C or "Continue Learning."
4. Propose a **technical spike** with clear scope and stop point.
5. Write at least **three acceptance examples**, including one permission-denial case.
6. Calculate pre/post correct-lesson opening rates, percentage-point difference, and relative increase; state conclusion limits.
7. Calculate the percentage of stories blocked by business ambiguity in the 14-item sample.
8. List **guardrails that must not be experimented away** merely to increase outcomes.
9. Choose Scrum, Kanban, XP, or a combination for C, with reasoning grounded in the real problem.
10. State decision rights of the Product Owner, Developers, data/security authority, and operations.
11. If the pilot raises outcomes but an unauthorized-access incident occurs, what must the team decide?
12. Write a **one-learning-cycle plan**: owner, question, test, evidence, review checkpoint, and keep/change/stop criteria.

### 25.3. Reference Answer – Classifying the Four Requests

| Request | Demand Uncertainty | Solution Uncertainty | Proposal |
| --- | --- | --- | --- |
| **A** | Low: rule and bug are already clear | Low if fixing mapping and adding proper tests | Fix bug, verify UI and API do not grant wrong permissions; no large discovery needed |
| **B** | High: unknown whether notifications help or annoy | Fairly low to send notifications, but depends on opt-in/opt-out rules | Discovery, observe behavior, consider controlled pilot |
| **C** | Low within the confirmed segment | High due to cross-device cache/consistency | Timeboxed spike, integration tests, vertical slice with guardrails |
| **D** | High: demand unclear | High: model, data, cost, and operations | Validate problem, review data permissions, narrow POC if warranted |

**Note:** "Low/high" levels depend on the prompt's assumptions. If real checks show A's rule was not confirmed or C was only one stakeholder's opinion, **adjust the classification** rather than keeping the table just to match a fixed answer key.

### 25.4. Reference Answer – Hypotheses

**Demand:**

> "For eligible learners returning to a linear course, not knowing the next lesson causes extra steps; a clear shortcut can increase the rate of opening the right lesson within a return session."

**Solution:**

> "If the progress service uses a data-version confirmation mechanism per contract, once mobile updates and the system confirms sync completion, web can open the right lesson without overwriting progress backward."

The two hypotheses **answer two different questions**, so they require two types of evidence: learner behavior and data-integration testing.

### 25.5. Reference Answer – Spike and Acceptance Examples

**Sample spike:**

~~~text
Question: Can the cache return stale progress after an update from another device?
Scope: Linear course, two online sessions, one progress service
Timebox: Two working days (example, agreed by team)
Evidence: Test suite writing on A / reading on B and conflict conditions
Pass criteria: Does not open wrong lesson after committed sync point,
               does not overwrite progress backward, does not grant wrong permissions
Output: Proposed solution, trade-offs, remaining risks
Out of scope: Building full offline sync or committing to production-ready
~~~

**Acceptance criteria examples:**

~~~gherkin
Feature: Safely continue learning

  Scenario: ACTIVE learner opens next lesson
    Given an ACTIVE learner in a three-lesson linear course
    And the learner has completed lesson one
    When the learner requests to continue learning
    Then the system opens lesson two

  Scenario: Course already completed
    Given an ACTIVE learner who has completed all three lessons
    When the learner opens the course page
    Then the system shows the completed status
    And does not navigate to a nonexistent lesson

  Scenario: Unapproved user attempts direct API call
    Given a learner with only a PENDING enrollment
    When the learner calls the API to open restricted content
    Then the system denies access to the content
~~~

The Gherkin statements are only **examples to confirm together with the business**, not a substitute for executing tests at the appropriate layer and meeting DoD.

### 25.6. Reference Answer – Calculations and Limits

~~~text
Before trial = 80 / 200 × 100% = 40%
After trial  = 99 / 180 × 100% = 55%
Change       = 55% - 40% = 15 percentage points
Relative increase = 15 / 40 × 100% = 37.5%

Stories needing rule clarification after starting:
  8 / 14 × 100% ≈ 57.1% of the observed sample
~~~

**Interpretation:** rates across two periods differ due to the solution, learners, content, study season, other changes, or sampling. Do not declare **"the feature definitely increased retention by 37.5%"**; the calculation concerns **the right-lesson opening rate in the measured window**, not directly long-term retention.

### 25.7. Reference Answer – Framework and Guardrails

For C, **XP practices** such as TDD/CI/contract and integration tests help reduce technical uncertainty; **Kanban** exposes blocked time/WIP in the workflow; if the team uses Scrum, it can place an appropriate slice into the Sprint Goal and inspect the Increment in Sprint Review. **There is no need to change the entire framework** just because one technical area is hard.

Guardrails: no unauthorized access, no backward overwrites/progress loss, no use of data beyond permitted scope, Increment must meet DoD, and capability to detect and stop rollout when needed.

**Decision rights:** The Product Owner decides Product Backlog order and value; Developers choose implementation and testing within boundaries; data/security authorities review changes affecting permissions and data purpose; operations executes release/incident authority per policy. No single role may unilaterally waive mandatory obligations.

**If a permission incident occurs:** respond immediately, restrict rollout, protect users, verify impact, and remediate per process. Improved outcomes **do not compensate** for granting unauthorized access.

### 25.8. A Sample Learning Plan

| Element | Content |
| --- | --- |
| **Question** | Do learners need a faster way to open lessons, and is progress data safe enough? |
| **Owner** | Product Owner tracks demand; lead Developer for solution; tester/operations collaborate |
| **Demand test** | Journey observation and prototype for linear courses |
| **Technical test** | Multi-session integration tests and API authorization tests |
| **Required evidence** | Task completion behavior, failing tests reproducing the bug, safe logs |
| **Guardrails** | DoD, proper permissions, no backward progress overwrite, minimal data |
| **Review point** | Once agreed test results are available, without extending research indefinitely |
| **Keep/change/stop** | Keep if value and safety are supported within scope; change if still hard to use; stop rollout if guardrails are violated |

A good answer **does not have to pick a single framework**. It demonstrates **why the choice fits what is unknown and how the team will know what it has learned**.

## 26. Template for Recording Uncertainty Before Committing to a Solution

The short template below can be used during refinement, discovery, approach-selection workshops, or in a decision record.

~~~text
OPPORTUNITY / PBI NAME:
Users, context, and related Product Goal:
Desired outcome, not just solution:

A. DEMAND UNCERTAINTY
  - Assumptions about users/problem:
  - What was observed, source, and scope:
  - Business rules still ambiguous:
  - Counter-examples and unexamined segments:

B. SOLUTION UNCERTAINTY
  - Feasibility, integration, data, performance assumptions:
  - Permission/quality invariants to preserve:
  - Organizational dependencies and constraints:
  - What is proven by test/POC:

C. RISK-BASED DECISION
  - Relative uncertainty per axis and evidence:
  - Consequences if wrong, reversibility:
  - Decision rights / who must be consulted:
  - Any risk requiring immediate handling?

D. SMALLEST APPROPRIATE LEARNING PLAN
  - Question to answer before committing further:
  - Prototype / interview / spike / vertical slice / pilot:
  - Owner, deadline, data source:
  - Supported / inconclusive / refuted criteria:
  - Guardrails and stop/recovery mechanism:

E. LEARN AND UPDATE
  - Results, limitations, disconfirming data:
  - Which assumptions were strengthened or refuted?
  - Decision to continue, narrow, adjust, or stop:
  - Product Backlog / tests / DoD updates needed:
~~~

### Using This Template Proportionately

A small alignment bug **does not require filling out pages of forms**. A new feature using personal data or a hard-to-reverse change needs clearer documentation. The template helps **leave a decision trail**, and should not become a new approval layer for everything.

## 27. Checklist for Assessing Demand and Solution Uncertainty

- [ ] Have **users, the problem, and desired outcome** been described before locking in a solution?
- [ ] Have you separated **unproven demand** from **technically unfeasible solution**?
- [ ] Have business ambiguity, volatility, and dependencies been identified **separately** from the two uncertainty axes?
- [ ] Does every major assumption have **evidence, source, scope, and what remains unknown**?
- [ ] Were users asked about **real past behaviors/situations**, not merely whether they like a feature?
- [ ] Do demand metrics have appropriate **denominators, cohorts, and measurement windows**?
- [ ] Were user groups absent from the sample or with different accessibility needs considered?
- [ ] Was the solution reviewed across **API, data, concurrency, security, performance, operations, and cost** where relevant?
- [ ] Do hard-to-reverse changes have proportionate **verification and recovery mechanisms**?
- [ ] Are **DoD, authorization, data, and mandatory obligations** kept out of optional experimentation?
- [ ] Is it clear **who holds decision rights** and when consultation/escalation is required?
- [ ] If demand uncertainty is high, were appropriate **discovery/prototype/pilot** options considered?
- [ ] If solution uncertainty is high, were **spike/POC/integration tests** with clear questions considered?
- [ ] Do spikes/POCs have a **timebox, stop point, and research output** separate from a Done Increment?
- [ ] Can the test **refute the hypothesis**, not only look for confirming evidence?
- [ ] Are pretty prototypes, green local tests, or small pilots not treated as **absolute proof**?
- [ ] Was uncertainty weighed alongside **impact if wrong and reversibility**?
- [ ] When demand and solution are both clear, did you avoid adding unnecessary discovery ceremony?
- [ ] When both axes are high, was the **biggest assumption** reduced before committing broad investment?
- [ ] Are the Product Backlog and user stories adjusted with **new evidence**, rather than defending an old plan at all costs?
- [ ] Were Scrum, Kanban, XP, Lean, and discovery selected based on **real problems**, not buzzword labels?
- [ ] Does every Increment delivered to users **meet DoD**, rather than equating a research demo with production readiness?
- [ ] Are **learning, outcome, flow, and quality** tracked, not just feature count or velocity?
- [ ] When metrics improve while guardrails worsen, is there a mechanism to **stop and respond immediately**?
- [ ] After each test, does the team clearly record **supported, refuted, or inconclusive**, then decide the next step?
- [ ] Does incremental Increment delivery still yield **early, useful, and safe feedback**?

**Remember:** **Demand uncertainty asks whether we are solving the right problem; solution uncertainty asks whether we can solve it properly, feasibly, and safely.** Weigh both axes alongside impact, reversibility, business rules, and available evidence. When demand is unclear, prioritize learning from users; when engineering is unclear, prioritize feasibility evidence and tests; when both are clear, deliver small DoD-compliant Increments instead of adding extra procedure. Scrum, Kanban, XP, Lean, and discovery are only truly valuable when they help a team **choose what to learn next, get early feedback, adapt, and deliver reliable incremental product value**.
