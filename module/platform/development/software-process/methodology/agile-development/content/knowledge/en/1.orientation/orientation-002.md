# Distinguishing Agile, Methods, Frameworks, and Engineering Practices

One team says they "do Agile" because they have a task board, hold daily meetings, and split work into Sprints. Another team does not use Sprints, yet continuously ships useful software, gathers customer feedback, improves how they work, and maintains technical quality. Which team is truly working in the spirit of Agile?

The answer does not lie in meeting names or tools. **Agile guides how decisions and adaptations are made; methods and frameworks help organize work; engineering practices turn decisions into reliable software.** These layers are closely connected, yet they are not synonymous.

In software development, properly distinguishing these concepts helps teams choose Scrum, Kanban, Extreme Programming (XP), user stories, backlogs, or quality techniques intentionally, rather than applying them mechanically just because they carry the "Agile" label.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Explain Agile as a system of values and principles aimed at delivering value early, learning from feedback, and adapting to change.
- Distinguish **method**, **framework**, **process**, **practice**, and **tool**.
- Identify the distinct roles of Scrum, Kanban, XP, user stories, backlog, TDD, and CI.
- Recognize when a team "follows the ceremonies" without achieving Agile outcomes.
- Propose a combination suited to the product context, workflow, and quality requirements.

## 2. What Is Agile and What Is It Not?

### 2.1. Agile Starts with Values and Principles

The Agile Manifesto for Software Development (*Manifesto for Agile Software Development*, 2001) states four priorities:

| Higher priority | Still valuable, though not the highest priority |
| --- | --- |
| Individuals and interactions | Processes and tools |
| Working software | Comprehensive documentation |
| Customer collaboration | Contract negotiation |
| Responding to change | Following a plan |

The easiest point to misunderstand is that the right-hand side **is not rejected**. Agile still requires tools, documentation, contracts, and plans; it simply prevents them from obscuring the need for collaboration and real outcomes. For instance, a security compliance document may be critical; the Agile question is how that document helps create and verify value.

The twelve principles accompanying the Manifesto emphasize delivering valuable software early and frequently, welcoming beneficial change, close collaboration between product and technical people, a sustainable pace, attention to technical excellence and good design, simplicity, self-organization, and regular reflection to improve.

From this, **Agile can be understood as a mindset and a set of working guidelines**: reducing wait time before receiving reliable feedback, using what is learned to adjust priorities, and preserving the ability to keep evolving the product. Agile does not prescribe a uniform meeting schedule, role names, or work-management software for every team.

### 2.2. Three Core Mechanisms: Incremental Delivery, Iterative Learning, Continuous Improvement

- **Incremental delivery:** adding usable and verifiable pieces of functionality with each delivery. Every delivery adds value to the existing product.
- **Iterative development:** revisiting or refining a solution based on what was just learned. An experience may be revised across multiple cycles before it fits users well.
- **Feedback and adaptation:** observing how users interact with the product, defects that arise, operational metrics, and stakeholder input; then adjusting the backlog, design, or coordination.

These three mechanisms reinforce one another. A team can ship many releases without learning anything from feedback; in that case, high release frequency does not guarantee adaptability. Conversely, a team that meets constantly without working software to test assumptions can hardly tell whether its hypotheses are right or wrong.

**Example:** A team developing a checkout feature initially ships a streamlined payment flow. After observing users drop off at the address-entry step, the team revises the display and tests again. The first release is an *increment*; revising the experience based on data is an *iteration*; making decisions from feedback demonstrates an Agile mindset.

## 3. Concepts Often Confused with One Another

In practice, terminology overlaps. A document might casually call Scrum a "method," whereas **the Scrum Guide explicitly defines Scrum as a *framework***. When precision is needed, use each approach's own definition and clarify which layer you are discussing.

| Concept | Question it answers | Characteristics | Examples |
| --- | --- | --- | --- |
| **Mindset, values, principles** | Why and by what criteria do we make decisions? | Guides behavior; does not prescribe a single process | Agile values and 12 principles |
| **Method, methodology** | What approach do we use to pursue goals and manage work? | Has relatively cohesive principles, policies, and practices | Kanban Method; Extreme Programming (XP) |
| **Framework** | What minimal coordination structure helps the team operate and learn? | Defines components and relationships; leaves room for the team to choose detailed execution | Scrum |
| **Process, workflow** | What steps and conditions does a specific piece of work pass through? | Describes sequence, inputs, outputs, states, or handoff rules | Requirement → analysis → build → verify → deploy |
| **Practice** | What concrete action do we repeat to achieve a purpose? | A technique or habit that can be learned, applied, measured, and adjusted | Writing user stories; TDD; pair programming; WIP limits; retrospective |
| **Tool** | What medium do we use to support our work? | Software or infrastructure; by itself does not guarantee the right behavior | Jira, Trello, Git, Jenkins, GitHub Actions |

**Do not treat this table as a rigid hierarchy.** A method often includes many practices; a practice can be used across multiple frameworks; a tool can serve different processes. "Methodology" is also sometimes used more broadly than "method." What matters is **identifying the role a term plays in context**, rather than arguing over labels.

### 3.1. Diagram from Direction to Outcome

```mermaid
flowchart TB
    A["Product goals and context"] --> B["Agile values and principles"]
    B --> C["Organizing and managing work<br/>Scrum / Kanban / other coordination"]
    B --> D["Product and engineering practices<br/>User story / TDD / CI / refactoring"]
    C --> E["Working software and delivered value"]
    D --> E
    E --> F["Customer feedback, quality,<br/>workflow data"]
    F --> C
    F --> D
```

The diagram shows why a good management framework still needs engineering practices, and why solid engineering needs to connect to customer goals. Agile is demonstrated through **feedback loops that influence decisions**, not a certificate proving a team uses a complete toolset.

## 4. Where Do Scrum, Kanban, and XP Fit?

These three names frequently appear together in Agile literature, yet they emphasize different problems.

### 4.1. Scrum: A Framework for Creating Value in Complex Environments

According to the Scrum Guide, Scrum is a **lightweight framework** that helps people, teams, and organizations generate value through adaptive solutions for complex problems. Scrum is founded on empiricism and lean thinking: making reality transparent, inspecting regularly, and adapting based on what is observed.

Scrum defines these core elements:

- **Accountabilities:** Product Owner, Scrum Master, and Developers within a Scrum Team.
- **Events:** Sprint, Sprint Planning, Daily Scrum, Sprint Review, and Sprint Retrospective. A Sprint has a fixed length of one month or less under the 2020 Scrum Guide.
- **Artifacts and commitments:** Product Backlog tied to the Product Goal; Sprint Backlog tied to the Sprint Goal; Increment tied to the Definition of Done.

Scrum provides a coordination cadence and opportunities to inspect and adapt, but it does not dictate how to write code, test, or deploy. The Scrum Team still needs to select suitable engineering practices to produce an Increment that meets the Definition of Done. If a group merely holds all five events without producing a usable Increment or changing course based on what was learned, Scrum ceremonies have not delivered the intended outcome.

### 4.2. Kanban Method: Managing Workflow and Evolving Improvements

**The Kanban Method is an evolutionary approach to managing work and improving service delivery.** The six general practices in Kanban University's guide are: visualize, limit work in progress (*WIP*), manage flow, make policies explicit, implement feedback loops, and improve collaboratively through experimentation.

A Kanban board with columns `To do → In progress → Review → Done` is merely **one way to visualize**. To manage flow, the team also needs to know when new work can be pulled, how many items are allowed in progress, how blocked items are handled, and how completion times are tracked.

The Kanban Method does not prescribe Sprints or Scrum's role set by default. It is especially useful when work arrives continuously, item sizes vary, or unplanned requests such as production bugs and operational support must be handled. Even so, a Scrum product team can also apply Kanban practices to improve workflow inside a Sprint.

### 4.3. Extreme Programming (XP): A Software Development Method Focused on Technical Discipline

**XP is an Agile software development method** that pairs close collaboration and rapid feedback with mutually reinforcing engineering practices. Commonly cited practices include test-first development / TDD, pair programming, continuous integration, code refactoring, simple design, collective code ownership, and small releases.

A central idea of XP is that to welcome frequent change, the team must keep the codebase easy to understand, test, and modify. Pushing for fast delivery while neglecting technical quality drives up the cost of bug fixes and changes in later cycles.

XP is a strong example of how a **method can encompass many practices**; individual practices such as TDD or pair programming can also be adopted on their own in Scrum or Kanban teams where appropriate.

### 4.4. Pragmatic Comparison Table

| Criterion | Scrum | Kanban Method | XP |
| --- | --- | --- | --- |
| Original classification | Framework | Method | Software development method |
| Primary focus | Coordination, inspection, and adaptation when solving complex work | Managing and improving service delivery flow | Delivering frequent software changes while preserving code quality |
| Common mechanisms | Sprint Goal, Sprints, events, and artifacts | Visualization, WIP limits, pull policies, feedback loops | TDD/test-first, pair programming, CI, refactoring, small releases |
| Roles and cadence | Defined accountabilities; timeboxed Sprints | Does not impose fixed roles or Sprints | Emphasizes close customer collaboration and engineering discipline; not tied to a Scrum cadence |
| What is missing if used alone? | Does not prescribe detailed engineering practices | Boards and metrics alone do not create code quality or product direction | Good coding practices alone do not determine business priorities |

You do not have to pick strictly **one** column in the table. For example, a product team might use Scrum to set short-term goals, apply Kanban WIP limits to reduce bottlenecks, and adopt TDD/CI from XP to safeguard quality. Combining practices is useful when it solves an observed problem, not for collecting method labels.

## 5. What Are User Stories, Backlogs, and Engineering Practices?

### 5.1. User Story: Expressing Needs from the User's Perspective

A *user story* is a technique for discussing needs and desired value, often written in the form:

> As a **[user group]**, I want **[capability]** so that **[benefit]**.

Example:

> As a returning customer, I want to reuse a saved shipping address so that I can complete my next order faster.

A story by itself is not a complete specification. The team needs to discuss rules—for example, when addresses are selectable, required fields, how deleted addresses are handled, data access permissions, and *acceptance criteria*. A story is helpful when it leads to **a small, verifiable piece of value**.

User stories are a **requirement management and discovery practice/technique**; Scrum does not require every Product Backlog Item to be written in user story format. Likewise, a Kanban team can use user stories if they help clarify work.

### 5.2. Backlog: A Managed and Ordered List of Work

A *backlog* in general is a collection of unfinished or pending items, typically refined and ordered by value, risk, dependencies, and feasibility.

In **Scrum**, the *Product Backlog* is an **official artifact**: an emergent, ordered list of what is needed to improve the product; the Product Owner is accountable for maximizing value and effective Product Backlog management. The *Sprint Backlog* is another artifact, representing the Sprint Goal, selected items, and the execution plan.

Not every to-do list named `backlog` is a Scrum Product Backlog; nor does every team using a backlog practice Scrum. What matters is that each item has a reason to exist, is clear enough for the next decision, and has a mechanism to be updated when feedback arrives.

### 5.3. Engineering Practices: Turning Changes into Reliable Software

Common practices include:

| Practice | Purpose | Signs of proper use |
| --- | --- | --- |
| **TDD / test-first** | Clarify expected behavior before implementing; create a safety net when editing code | Failing test → minimal code to pass → improve code and rerun tests (*red–green–refactor*) |
| **Continuous Integration (CI)** | Integrate changes frequently and run automated checks to catch defects early | Every change runs reliable build/test checks and failures are addressed promptly |
| **Refactoring** | Improve internal structure while preserving observable behavior | Code becomes clearer and existing tests continue to pass |
| **Pair programming / code review** | Share understanding, catch risks, improve design decisions | Produces meaningful technical feedback rather than rubber-stamping |
| **Automated testing** | Verify behavior and limit regressions | Tests are stable, risk-focused, and run when code changes |
| **Continuous Delivery** | Keep the software in a state ready to deploy qualifying versions to release environments | Building, testing, packaging, and releasing software are repeatable |

A small example of TDD thinking for the rule: orders of 500,000 VND or more qualify for free shipping. Before building the logic, a developer might write a unit test like this:

```java
@Test
void freeShippingStartsAtFiveHundredThousand() {
    ShippingPolicy policy = new ShippingPolicy();

    assertFalse(policy.isFreeShipping(499_999));
    assertTrue(policy.isFreeShipping(500_000));
}
```

*This snippet illustrates a JUnit test; the `ShippingPolicy` class is the object to be implemented.* The developer gets the test passing, then refines how the rule is expressed and adds related edge cases. **TDD is an engineering practice**, not the name of a work-management framework. CI can run that test automatically, while Scrum or Kanban helps the team decide and track when to work on the requirement.

**A tool is not the practice:** using GitHub Actions does not automatically mean a team has effective CI; a pipeline that skips critical tests or is routinely ignored when failing only creates a false sense of security. Likewise, a Jira board does not equal the Kanban Method.

## 6. End-to-End Scenario: Improving the Checkout Experience

Suppose a team responsible for an e-commerce app notices users frequently abandon checkout. The team does not yet know whether the main cause is page load speed, the address form, or shipping fee visibility.

### Step 1: Agile Mindset Defines How to Learn

Instead of locking requirements for months, the team selects a testable hypothesis: **showing total cost earlier will reduce abandonment**. They prioritize a small releasable change while planning to measure order completion rates and listen to customer support feedback.

This choice is driven by **Agile values and principles**: deliver early, make hypotheses transparent, and stay ready to pivot based on data. It does not yet dictate whether the team uses Scrum or Kanban.

### Step 2: Work Organization Clarifies Accountability and Flow

If the product team needs to align around a short-term objective, they might use **Scrum**: the Product Owner orders the Product Backlog, the Scrum Team crafts a Sprint Goal around reducing checkout abandonment, and uses the Sprint Review to inspect results with stakeholders.

If the team simultaneously receives unpredictable operational requests, they might use the **Kanban Method** to visualize work types, set a WIP limit on testing, make urgent-work policies explicit, and track completion times. Both approaches can coexist as long as policies are clear and do not distract the team from outcomes.

### Step 3: Concrete Techniques Help Deliver a Safe Change

- **User story:** "As a shopper, I want to see the total amount including shipping fees before confirming so that I can make an accurate decision."
- **Acceptance criteria:** the total displays accurately with all fees, updates when the address or shipping method changes, and matches the final charged amount.
- **TDD and automated testing:** verify fee calculation rules, boundary cases, and price updates.
- **CI and code review:** verify every change early; share awareness of transaction risks.
- **Feedback practices:** release within a controlled scope, monitor errors and completion rate, and then revisit the hypothesis.

Suppose the data reveals users still drop off because editing the address is awkward. The team reorders the backlog to prioritize address-form improvements. **This act of learning and changing decisions is what demonstrates adaptability**, whereas Sprints, Kanban boards, user stories, and tests are the mechanisms that enable the team to execute it.

### Step 4: Distinguish Output from Outcome

| Signal | Question answered | Note |
| --- | --- | --- |
| Number of completed stories, number of deployments | How much output was produced? | Necessary for tracking progress, but does not prove value by itself |
| Order completion rate, task completion time | Are users getting the expected benefit? | Must be compared against baseline, context, and data quality |
| Regression bugs, incidents, recovery time | Is changing fast eroding reliability? | Signals when to adjust engineering and release policies |
| WIP, throughput, lead time, cycle time | Where is work waiting or blocked? | Start/end measurement boundaries and work types must be agreed upon |

For instance, **lead time** is commonly measured from when a request enters a commitment point in the flow until completion; **cycle time** is commonly measured from when work actively begins until completion. Exact definitions vary across teams and tracking tools; publish the measurement points clearly before making comparisons. **Throughput** is the number of items completed per unit of time; **WIP** is the number of items currently in progress. Metrics should help surface bottlenecks and improve predictability, not serve as a single number to judge individual performance.

## 7. Common Misconceptions

| Common statement | Necessary correction |
| --- | --- |
| "Agile is Scrum" | Scrum is one framework that can help apply Agile thinking; Agile is broader than Scrum. |
| "No Sprints means not Agile" | Agile does not require Sprints; teams managing continuous flow can still work adaptively. |
| "Using a Kanban board means using the Kanban Method" | A board only visualizes work. The method also includes WIP limits, flow management, policies, feedback, and improvement. |
| "Agile needs no planning or documentation" | Agile values the ability to update plans and maintain useful, right-sized documentation. |
| "Higher story points or velocity means more Agile" | Estimates and velocity can help a single team plan, but do not directly measure value or quality; do not use them to rank teams against each other. |
| "Holding Daily and Retro meetings is enough" | Meetings are only useful when they help the team see reality, resolve blockers, and actually change how it works. |
| "Quality can be added later because Agile needs speed" | Technical quality and good design are the foundation for long-term adaptability; unchecked technical debt slows feedback loops down. |
| "Every requirement must be a user story" | User stories are one way to discuss needs. Bugs, experiments, foundational work, or compliance items may suit other formats. |
| "CI, TDD, and Scrum are the same kind of method" | Scrum organizes coordination; TDD is a development practice; CI is a continuous integration practice that automated tools can support. |

An important warning sign is **a team optimizing ceremonial compliance over outcomes**: pushing through the committed count of stories even when they are no longer needed, hiding bugs to keep charts looking clean, or working constant overtime to meet Sprint targets. Such habits run counter to learning, transparency, and sustainable development.

## 8. How to Choose and Combine Approaches

There is no universal combination for every team. Start from real impediments in the working system:

| Observed context | Approach to consider | Verification questions |
| --- | --- | --- |
| Multiple stakeholders, complex product, need alignment on short-term goals | Scrum mechanisms: Product Goal, Sprint Goal, review, and retrospective | Is there a valuable Increment, shared goal, and adaptive decision after feedback? |
| Continuous inflow of requests, work piling up in waiting steps, hard to forecast completion | Kanban Method: visualization, WIP limits, pull policies, flow measurement | Have WIP and wait times decreased? Has predictability improved? |
| Small changes frequently cause regressions, slow integration, fear of modifying design | XP practices: test-first/TDD, CI, refactoring, pair programming | Can we modify and release safely with shorter feedback cycles? |
| Many features built without knowing what users truly need | Interviews, user stories, hypothesis testing, incremental releases, outcome measurement | Does the product solve the right problem and can the team drop wrong assumptions? |
| Strict regulations or audit requirements | Combine Agile feedback loops with traceability, DoD, and appropriate verification evidence | Can we demonstrate both value and compliance with each delivery? |

A simple decision sequence:

1. **State the concrete problem:** for example, "work waits too long on average for code review," not "the team isn't Agile enough."
2. **Pick the guiding principle:** make workflow transparent, shorten feedback loops, improve quality, or collaborate with customers.
3. **Choose the minimal coordination structure:** do you need Sprint Goals and periodic reviews, or continuous flow management for incoming requests?
4. **Select practices with clear impact mechanisms:** WIP limits to curb unfinished work, CI to catch integration errors, user stories to clarify value.
5. **Define verification criteria:** observe quality, value, wait times, and sustainability; adjust if results do not improve.

Do not assume every good practice must be adopted at once. Each addition needs a clear purpose, an operational cost, and a signal showing whether it helps. At the same time, avoid arbitrarily stripping core elements from a framework while still claiming to run that framework faithfully; when adapting, describe your team's actual process honestly.

## 9. How to Identify the Right Concept Layer in a Meeting

When you hear a proposal, ask:

- **"Why?"** If the answer talks about customer value, collaboration, transparency, adaptability, or sustainability, that is the **values/principles** layer.
- **"How does the team coordinate and decide?"** If the answer refers to Scrum accountabilities, Sprint Goals, pull policies, or WIP limits, that is the **framework/method/process** layer.
- **"What specific action do practitioners perform?"** If the answer is writing tests first, pairing, refining a story, or reviewing code, that is the **practice** layer.
- **"What medium is used?"** If the answer is a ticketing system, Git repository, pipeline, or charting tool, that is the **tool** layer.
- **"What evidence shows this way of working helps?"** If the only answer is "we held all the meetings," look for data on the product, quality, and workflow.

### Concept Summary

**Agile is an orientation around value, feedback, and adaptability. Scrum is a coordination framework. Kanban is a workflow management method. XP is a software development method rich in engineering practices. User stories and TDD are practices at different stages; a backlog is a work-management list (and in Scrum, a formally defined artifact); Jira or a CI server are supporting tools.**

A team does not become Agile merely by renaming roles or meetings. A team moves closer to Agile when it consistently delivers verifiable value, uses feedback to adjust course, and improves how software is built while preserving quality, collaboration, and a sustainable working pace.

## References

1. [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — original values and principles.
2. [The Scrum Guide](https://scrumguides.org/scrum-guide.html) — definition of Scrum, accountabilities, events, artifacts, and commitments (current official edition published November 2020).
3. [The Official Guide to the Kanban Method — Kanban University](https://kanban.university/kanban-guide/) — principles and the six Kanban practices.
4. [What is Extreme Programming (XP)? — Agile Alliance](https://agilealliance.org/glossary/xp/) — purpose and XP practices.
