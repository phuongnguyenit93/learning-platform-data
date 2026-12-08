# Welcoming Changing Requirements During Development

## Learning Objectives

After this lesson, you can:

- Explain why Agile treats the ability to welcome changing requirements as an advantage in software development.
- Distinguish **controlled adaptation to change** from constantly changing one's mind, breaking commitments, or unlimited scope creep.
- Describe how to intake, evaluate, split, and prioritize a new requirement in the **product backlog**.
- Apply this principle across **Scrum, Kanban, and XP engineering practices** while protecting quality and a sustainable pace.
- Select signals and metrics to evaluate whether a change truly creates value, rather than merely counting processed requests.

## 1. The Agile Principle: Why Welcome Change?

Among the **12 principles behind the Agile Manifesto (2001)**, the second principle emphasizes **welcoming changing requirements, even late in development**, and harnessing adaptability to create customer advantage. This principle operationalizes the Agile Manifesto value **"responding to change over following a plan."**

The reason is practical: software development is a process of **simultaneously building, discovering the problem, and validating the solution**. A requirements document written at project kickoff reflects only what was known at that moment. Once the team has working software, runs tests, observes users, or receives market news, they often learn critical things that could not be predicted initially.

For example, an e-learning platform was asked to add PDF certificates. After the first trial release, users reported they could not find the lesson they had left in progress, leading to low course completion rates. This new information can shift priority order: **solve resuming study** before investing fully in certificates.

Welcoming change here does not mean abandoning business goals. The team still pursues the outcome *helping learners complete courses*. What can change is the hypothesis about **which feature produces that outcome most effectively**.

> **Core mindset:** A plan is the best decision based on current data; when reliable data changes, the team needs the ability to adjust decisions.

### When Can Requirements Change?

| Source of Change | Example in an Educational Product | What the Team Needs to Learn or Confirm |
| --- | --- | --- |
| User feedback | Learners want to resume from their most recently viewed lesson. | How many people does the issue affect? How long does it take to find the lesson again? |
| Market shifts | A competitor launches a more convenient mobile learning feature. | Do users truly need a better mobile experience right now? |
| Regulations or policies | Learner data retention policy is updated. | Which clauses take effect, and what scope of data is impacted? |
| New business insight | Training department discovers certain courses have prerequisites. | Which rules are mandatory before allowing enrollment? |
| Technical discovery | Current payment integration does not meet security requirements. | What is the specific risk, and what mitigation options exist? |
| Post-release metrics | Many learners start a course but drop off in the first lesson. | Is the cause content, UX, or a technical defect? |

Not every piece of new information leads to changing the product. A proposed requirement needs **validation, weighing, and a decision**. Agile encourages evidence-based response, not automatic agreement with every request.

## 2. Distinguishing Adaptation From Arbitrary Change

A team lacking direction might change features daily, open too much work in progress, skip testing to meet deadlines, and call it "agile." That is not a healthy expression of Agile.

| Deliberate Adaptation to Change | Arbitrary Change or Uncontrolled Scope Creep |
| --- | --- |
| Tied to product goals and a clearly understood problem. | Chasing the latest idea without evaluating value. |
| Clear accountability for prioritization decisions. | Multiple stakeholders assign conflicting work directly to developers. |
| Weighs value, urgency, effort, and risk. | Adds features without dropping, deferring, or adjusting other work. |
| Clarifies acceptance criteria and impact on already built parts. | Starts work immediately while the requirement remains vague. |
| Preserves quality, safety, and operability. | Skips testing and reviews to keep up with frequent pivots. |
| Records decisions, communicates changes, and verifies outcomes. | Nobody knows why scope changed or what success looks like. |

Therefore, **"welcoming" means being ready to examine and learn from change**; it does not mean **"accepting every change for immediate implementation."** Sometimes the best decision is to defer, run a small experiment, or decline a proposal because its value does not justify the opportunity cost.

### Three Things to Keep Appropriately Stable

1. **Desired goal or outcome:** for example, increasing course completion rate, rather than committing upfront to build every proposed feature.
2. **Essential constraints:** security, compliance, budget, deadlines, operability, and minimum quality levels do not disappear when requirements shift.
3. **Transparent decision-making:** who evaluates, who decides priority order, when to collaborate with the team, and how impact is verified.

Meanwhile, **specific solutions, priority order, and distant-future plans** should remain open to adjustment. Plan detail should also increase gradually as implementation nears (*progressive elaboration* or *rolling-wave planning*).

## 3. Where Does the Cost of Change Come From?

Change can be easy or hard depending on timing and system structure. Before code is written, modifying a business rule is usually cheaper than after that rule has permeated the database, APIs, UI, documentation, and operational procedures. However, cost **does not increase by a fixed formula across all projects**: a system with good design, automated testing, and safe deployment can accommodate late changes at acceptable cost.

Factors that often make change expensive:

- **Widespread dependencies:** a rule duplicated across multiple services or modules communicating via rigid contracts.
- **Slow feedback:** a wrong requirement discovered only after many other features were built on top of that assumption.
- **Lack of regression tests:** the team cannot tell whether modifying one behavior breaks another.
- **Work-in-progress buildup:** many open code branches, unfinished features, or items waiting for testing make reprioritizing harder.
- **External constraints:** partner integrations, regulations, and contracts may require notice or approval prior to changes.

Agile does not promise "every change is free." Instead, Agile encourages **shortening feedback loops** and technical practices that reduce the cost of learning and adjustment.

```mermaid
flowchart LR
    A[Assumption about a need] --> B[Build a small testable slice]
    B --> C[Get early feedback]
    C --> D{Does the assumption still hold?}
    D -->|Yes| E[Continue delivering value]
    D -->|No or uncertain| F[Adjust priorities or run an experiment]
    F --> B
    E --> C
```

The loop above must be short enough to catch mistakes while the blast radius is still small. It also needs enough **engineering discipline** so each modification keeps the product trustworthy.

## 4. End-to-End Process for Handling a Change Request

There is no single process for every team, but the following model turns the principle into repeatable action.

### Step 1. Intake the Problem Before Locking In a Solution

When someone suggests "add an Excel export button," ask:

- Who needs this capability, what task are they performing, and what obstacle do they hit?
- Are there workflow examples, feedback, metrics, or real cases showing this obstacle exists?
- What *outcome* does the user need? Is there a simpler option than an Excel export button?
- If we do not build this now, what cost or risk does the organization incur?

Sometimes users ask for Excel because they cannot view filtered data on screen. Fixing the filter or providing a scheduled report might solve the need better. Grasping the underlying problem prevents turning every suggested solution into a mandatory requirement.

### Step 2. Clarify Value, Timing, and Constraints

Evaluate the proposal using suitable criteria:

| Criterion | Guiding Questions |
| --- | --- |
| Value | Who benefits? Which outcome improves and how will it be measured? |
| Urgency | If delayed by a week or a month, how does loss or risk change? |
| Strength of evidence | Is there user observation, a reproducible bug, or only personal opinion? |
| Effort and dependencies | Which components must change, and which teams are affected? |
| Risk | Does it affect security, data, operations, or backward compatibility? |
| Opportunity cost | By choosing this item, which important item gets pushed back? |

Assigning exact numerical scores is not mandatory. A conversation grounded in these criteria is often more useful than a scoring table that creates false precision.

### Step 3. Add to the Backlog, Split Small, and Define Acceptance Criteria

If the need is valid, the product owner/manager puts it into the **product backlog** or equivalent intake mechanism. The goal is to turn the need into one or more items that can be refined, verified, and prioritized.

Example user story:

> As an enrolled learner, I want to reopen my most recently incomplete lesson so I can resume studying without searching from the beginning.

An initial set of acceptance criteria:

```gherkin
Feature: Resume most recent lesson

Scenario: Learner returns to an active course
  Given the learner is logged in
  And the learner has a started but incomplete lesson
  When the learner opens the course page
  Then the system displays a "Continue learning" option
  And that option navigates to the most recent in-progress lesson

Scenario: Learner has not started the course
  Given the learner is enrolled but has not started any lesson
  When the learner opens the course page
  Then the system displays a "Start learning" option
```

These criteria are examples only. The team still needs to clarify what "most recent" means across multiple devices, multiple active courses, delayed progress sync, or revoked access. Split complex cases into valuable pieces the team can test early.

### Step 4. Decide Priority and Execution Timing

Do not hand new work straight to developers simply because the requester holds a senior title. The person responsible for product prioritization (in **Scrum**, the **Product Owner**) weighs it against existing items.

Common outcomes:

- **Do first:** critical defect, mandatory obligation taking effect soon, or high-value opportunity requiring quick response.
- **Order for next cycle:** useful change, but not urgent enough to disrupt current work.
- **Small experiment:** insufficient evidence; prototype or interviews needed before large investment.
- **Defer or decline:** low value, misaligned with goals, or opportunity cost is too high.

**Make trade-offs explicit:** adding new work within fixed time and capacity means other work shifts out, shrinks in scope, or requires renegotiation. Never silently expect the team to absorb all new work alongside the old plan.

### Step 5. Implement in Small Slices, Test, and Integrate Continuously

Choose a slice that can be used or validated. When changing existing behavior, re-run appropriate tests, update required documentation, and assess compatibility. If a change carries high risk, consider a feature flag, limited user rollout, or a tested rollback plan.

**Definition of Done** (if used by the team) must remain consistent: changing requirements does not permit skipping security, testing, observability, or agreed quality standards.

### Step 6. Observe Outcomes and Keep Learning

After release or trial, ask: do learners use the "Continue learning" feature; does it take less time to return to a lesson; do return or course completion rates improve; are there progress sync bugs?

If results fall short of expectations, adjust the hypothesis or solution. **Completing a user story does not automatically prove value was created.** Working software is a necessary condition to validate value, not the sole proof of success.

## 5. Running Example: Requirement Change Mid-Cycle

Suppose a team builds an online learning platform with a quarterly goal of helping learners stay on track and finish courses. The team is currently building study-reminder notifications. After trying the latest release, many learners report wanting a **"Continue learning"** button right on the home page.

**Deliberate handling:**

1. **Verify:** product synthesizes feedback, observes trial learners, and checks whether this feature solves the problem of returning to lessons.
2. **Compare:** the team estimates technical impact of saving progress, checking course access, and surfacing the latest lesson; compares benefit against the reminder work in progress.
3. **Slice:** rather than promising "seamless resume across every device and edge case" immediately, the team picks a first version for one active course with clear progress-saving rules.
4. **Decide:** the product owner prioritizes an early experiment. The team weighs keeping the current cycle's goal and scheduling the item for the next cycle, or renegotiating scope if practical.
5. **Evaluate:** after a limited release, track button usage rate, time to return to a lesson, and error feedback; then decide whether to expand multi-device support.

What matters is not *changing order fastest*, but **changing order for the right reasons, making costs explicit, and knowing how to verify outcomes**.

### What If a Request Arrives While Other Work Is Half-Done?

Suppose the team is nearly done with study-reminder notifications. Stopping everything in flight can create stalled inventory and hurt delivery capability. Check:

- How much remains for the in-progress item to reach Done quality?
- Does the new request have a real deadline, or only perceived urgency?
- Can an experiment or refinement happen without interrupting the main flow?
- Who has authority to change priorities, and have affected people been informed?

These questions reduce **context-switching cost** and prevent the team from starting many items while finishing very few.

## 6. Welcoming Change in Scrum, Kanban, and XP

Agile is a system of values and principles. Specific methods offer different mechanisms to practice welcoming change.

| Approach | How Changes Are Intaken and Handled | Pitfalls to Avoid |
| --- | --- | --- |
| **Scrum** | Product Owner manages Product Backlog priority order; through Sprint Review and other interactions, the team receives new information to adapt. Within a Sprint, scope can be clarified and renegotiated with the Product Owner as more is learned, provided the Sprint Goal is not endangered. | Treating the Sprint as a contract freezing every detail; or changing the entire Sprint Goal for daily incoming requests. |
| **Kanban** | Clarify intake and ordering policies, visualize states, limit work in progress (WIP), and monitor flow. New work can be pulled when capacity frees up; genuinely urgent items require transparent expediting policies. | Pushing new requests mid-flow regardless of WIP, leaving many items unfinished or constantly "cutting the line." |
| **XP** | Use engineering practices like automated testing, TDD, continuous integration, refactoring, and simple design to lower the risk of changing software behavior. | Welcoming new requirements while dropping tests or accumulating technical debt that makes the next change harder. |

### 6.1. Scrum: Change Is Possible, Anchored by the Sprint Goal

In Scrum, **the Product Backlog can always be adjusted** as new understanding emerges. A Sprint has a **Sprint Goal** that keeps the team focused on a shared outcome over a short period. According to the *Scrum Guide 2020*, during the Sprint no changes are made that would endanger the Sprint Goal, quality does not decrease, the Product Backlog is refined as needed, and scope may be clarified and renegotiated with the Product Owner as more is learned.

Therefore, when a new request appears mid-Sprint:

1. Product Owner and Developers clarify meaning, urgency, and impact together.
2. If not urgent, prioritize updating the Product Backlog for consideration in upcoming planning.
3. If aligned with the Sprint Goal, Developers and Product Owner can renegotiate Sprint scope to reflect new knowledge.
4. If the Sprint Goal has become obsolete, only the Product Owner has authority to cancel the Sprint per the Scrum Guide; this is a serious decision, not the default response to every change.

**Example:** the Sprint Goal is "Learners can easily return to active courses." Adding a "Continue learning" button may support the goal. However, a request to immediately build an entire certificate system—unrelated to the goal—should be evaluated for the Product Backlog rather than injected simply because it arrived.

### 6.2. Kanban: Reprioritizing While Protecting Workflow

Kanban helps the team see where items sit in the workflow, how much work is in flight, and what is blocked. Teams can use explicit policies such as:

- Prioritize items close to completion before pulling new work.
- Start work only when capacity is available under the relevant stage's WIP limit.
- Define a clear policy for truly urgent requests, such as a critical security incident, and review the consequences when that policy is invoked.
- Periodically review completion times and aging items to tune the work system.

Kanban does not require fixed Sprints. Depending on the operating model, a new item can be pulled when ready and capacity allows. This suits product support teams where new requests arrive steadily yet a **stable flow** is still needed.

### 6.3. XP: Adaptability Grounded in Technical Quality

A small business change sometimes touches multiple parts of a codebase. XP practices give teams confidence to modify software:

- **Automated testing:** provides fast feedback on previously working behavior.
- **Test-Driven Development (TDD):** expresses expected behavior through tests before or while implementing a change, in small cycles.
- **Refactoring:** improves internal structure without altering observable behavior to reduce entanglement.
- **Continuous integration:** catches conflicts and integration errors early via frequent merging and checks.
- **Simple design:** avoids building capabilities with no proven need yet.

A team does not have to adopt all of XP to benefit from these techniques. The takeaway is that **responsiveness to change is directly shaped by the system's quality and testability**.

## 7. Decision-Making Practice: Is a New Request Worth Prioritizing?

Suppose the team receives three proposals in the same week:

| Proposal | Evidence and Expected Value | Risk if Delayed | Initial Handling Direction |
| --- | --- | --- | --- |
| Fix bug where learners are enrolled twice and double-charged | Reproducible bug directly harming money and user trust | High | Address promptly via incident workflow and audit affected data. |
| Add "Continue learning" on home page | Feedback and data suggest learners struggle to return to content | Medium | Clarify value, slice small, and prioritize appropriately; can experiment early. |
| Add decorative transitions between lessons | No evidence yet of impact on learning experience | Low | Put into idea list or small test only if cost is very low. |

This is an **illustrative assessment**, not a verdict for every product. An organization must weigh actual impact, customer commitments, and capacity. For instance, a severe billing bug may require service restoration and incident response before normal prioritization.

A concise decision template helps alignment:

```text
Change request: [Name/context]
User problem: [Who faces what difficulty?]
Evidence: [Interviews, metrics, defect, or regulation]
Desired outcome: [Measurable or observable change]
Smallest testable slice: [One value slice]
Impact: [Engineering, data, security, dependencies, operations]
Priority & decision-maker: [Decision, rationale]
Opportunity cost: [Work deferred or reduced in scope]
Review point: [When more data arrives or post-release]
```

This template is not a mandatory Agile Manifesto procedure. It is a lightweight tool to reduce misunderstandings and record why a change was made.

## 8. Measuring Adaptability and Value Created

Counting changed requirements or closed user stories is **not enough** to conclude a team adapts well. A team constantly pivoting without finishing product increments may produce very little value. Combine signals aligned to goals:

| Signal Group | Examples | Things to Watch |
| --- | --- | --- |
| User outcomes | Course completion rate, return rate, time to locate in-progress lesson | Compare before/after and check external confounding factors. |
| Response speed | Time from signal appearing to decision or experiment | Faster is not always better if decisions lack evidence. |
| Workflow | **Lead time**, **cycle time**, WIP, work item age, and throughput | Use consistent measurement definitions, segmented by work type. |
| Quality | Escaped production defects, change-related incidents, meaningful regression coverage | Never sacrifice quality to hit speed metrics. |
| Learning capability | Explicit hypotheses, post-release data, follow-up decisions based on results | An experiment that disproves expectations is still valuable if it yields useful insight. |

In Kanban contexts, **lead time** is typically measured from when a request enters the system as defined by the team until delivery, while **cycle time** is typically measured from when active work begins until completion. Both milestones must be agreed for the specific workflow to avoid invalid comparisons. **Throughput** is the number of items completed in a period, and **WIP** is the amount of work currently in progress.

These metrics reveal bottlenecks, but do not automatically prove business value. For example, delivering "Continue learning" quickly when nobody uses it means the team must revisit its product hypothesis. Conversely, a change with long lead time due to audit or safety compliance can be completely justified.

## 9. Common Mistakes and How to Handle Them

### "The customer changed their mind, so do it immediately"

The principle encourages welcoming and evaluating change; customers must be heard, yet a clear prioritization mechanism is still needed. Make **value, cost, risk, and ordering** transparent instead of turning every request into an instant order.

### "Scope is locked, so all change is bad"

Keeping scope fixed can simplify short-term administration, but a low-value feature still wastes time even if it was in the original contract. Distinguish mandatory commitments from product hypotheses that can change when evidence emerges.

### "Adapting means abandoning plans and deadlines"

Teams still need plans and accountability for commitments. Choose a flexible variable deliberately: scope, ordering, timing, capacity, or solution. When multiple factors are tightly constrained, present impacts clearly so stakeholders decide together.

### "Work on more things in parallel to handle changes faster"

Context switching and unfinished inventory can lengthen time to value. Limiting WIP, finishing started work, and handling urgent items only under clear policies usually produce steadier responsiveness.

### "With automated tests, any change is safe"

Tests only protect behaviors that were tested; they do not automatically guarantee user fit, data safety, or all integration constraints. Combine testing with risk reviews, post-release monitoring, and rollback capability.

## 10. Practice Exercise

**Scenario:** The team is building an end-of-course certificate feature. During the latest demo, an instructor proposes adding a condition: "learners must pass all mandatory quizzes" before receiving a certificate. At the same time, another stakeholder asks to change the certificate's colors and background image.

Answer for yourself:

1. Which request directly affects **business correctness**, and which is mainly visual presentation? Do they share the same priority?
2. Who else should you ask, and what evidence is needed to confirm the certificate issuance rule?
3. Which components does the new rule affect: scores, quizzes, completion status, certificate issuance, already-issued certificates?
4. How can the requirement be split into slices for early testing?
5. If the change arrives mid-Sprint, how will you discuss with the Product Owner and Developers to protect the Sprint Goal?
6. Post-release, what signals will confirm the system issues certificates accurately under the new rule?

**Guiding direction:** clarify and verify the rule first; assess impact on already-issued certificates; prioritize by business risk; add test cases for met/unmet conditions; negotiate scope and rollout timing transparently; continue checking real data post-release. Color changes can be logged separately and ordered appropriately unless evidence shows higher urgency.

## 11. Core Takeaways

- Agile welcomes changing requirements, even late, because new information helps the product better satisfy needs and create customer advantage.
- **Change must pass through learning and decision-making**, not automatically become immediate work.
- Product backlogs, user stories, and acceptance criteria help clarify needs and choose small value slices to validate.
- Scrum protects the Sprint Goal and allows scope negotiation as understanding evolves; Kanban uses workflow policies and WIP limits; XP provides engineering practices that make modifying software safe.
- Evaluate change through **user outcomes, value delivery capability, and quality**; avoid optimizing request-processing speed at the expense of product goals.

When a new requirement appears, ask: **"What did we just learn, and does it justify changing our priority order or solution?"** That is the central question of welcoming change in Agile software development.

## References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — the four values of the Agile Manifesto (2001).
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — the 12 principles, especially Principle 2 on welcoming changing requirements.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — definitions of Product Backlog, Sprint Goal, adaptation, and Sprint rules.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/) — defining and managing workflow, WIP, and flow metrics.
