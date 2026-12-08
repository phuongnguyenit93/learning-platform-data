# Relationship Between Agile, Scrum, Kanban, Lean, and Extreme Programming

In software development, five terms—**Agile, Scrum, Kanban, Lean, and Extreme Programming (XP)**—frequently appear together. They share many goals, yet they are not synonymous, do not sit in a simple hierarchy, and are not mutually exclusive. A team can think in Agile and Lean terms, operate with Scrum, use Kanban to visualize workflow, and apply XP engineering practices at the same time.

This lesson belongs to the **Orientation** chapter of the **AGILE_DEVELOPMENT** module. Its goal is to put these approaches in their proper places before diving into user stories, backlogs, Scrum, Kanban, XP, and flow metrics. The common thread to remember is **delivering value through usable product increments, gathering early feedback, adapting to what was learned, and improving continuously**.

## 1. After This Lesson, What Will You Be Able to Do?

- Distinguish value systems, management philosophies, frameworks, workflow management methods, and software development methods.
- Explain relationships and overlaps among Agile, Lean, Scrum, Kanban, and XP without conflating them.
- Recognize what problem each approach solves, what mechanisms it provides, and which decisions it leaves open to the team.
- Illustrate how Scrum, Kanban, and XP can work together in an incrementally delivered product.
- Choose an appropriate starting point based on work nature, feedback capability, technical quality, and practical constraints.

## 2. Distinguishing the Five Concepts at the Right Level

| Concept | Nature | Core question | Representative mechanisms or examples |
| --- | --- | --- | --- |
| **Agile** | System of values and principles for adaptive development | How do we collaborate, learn from feedback, and create value? | Incremental delivery, frequent communication, willingness to adapt plans |
| **Lean** | Management philosophy focused on value and whole-system efficiency | What creates value, where is waste, and where is the value stream blocked? | End-to-end value-stream view, reducing waiting and WIP, continuous improvement |
| **Scrum** | Lightweight framework for complex work, grounded in empiricism | How does the team organize accountabilities, goals, and inspect-and-adapt cadence? | Scrum Team, Product Backlog, Sprint, Sprint Review, Sprint Retrospective |
| **Kanban** | Flow-based method for managing and improving work | Where is work right now, how much is piled up, and how do we finish more steadily? | Workflow visualization, WIP limits, flow management, explicit policies |
| **Extreme Programming (XP)** | Software development method emphasizing fast feedback and engineering discipline | How do we change code frequently while preserving quality? | TDD, pair programming, continuous integration, refactoring, small releases |

**Scope note:** Scrum and Kanban are not merely task boards; XP is not just a bag of coding tips. Each approach carries its own philosophy and practices. The table highlights the clearest distinctions rather than enforcing rigid boundaries.

### A Relationship Map, Not a Superior–Subordinate Hierarchy

~~~mermaid
flowchart TB
    A["Agile<br/>Values, adaptive principles"]
    L["Lean<br/>Value, flow, whole-system improvement"]
    S["Scrum<br/>Sprint-based framework"]
    K["Kanban<br/>Workflow management method"]
    X["XP<br/>Software development method and practices"]

    A <-->|"Shared focus on value,<br/>learning, and improvement"| L
    A -. "Can be expressed via" .-> S
    A -. "Can be expressed via" .-> K
    A -. "Can be expressed via" .-> X
    L -. "Strongly shapes flow thinking" .-> K
    S <-. "Can be combined" .-> K
    S <-. "Can be combined" .-> X
    K <-. "Can be combined" .-> X
~~~

The diagram illustrates **possible practical relationships**, not that Agile owns Scrum, Lean encompasses Kanban, or all must be used to count as Agile. A team can use a method without living its intended values; conversely, a team can embody Agile spirit without using Scrum.

## 3. Agile Is a Mindset Orientation: Creating Value and Learning Through Feedback

Agile grew out of the recognition that in complex work, customer needs, business context, and technical solutions evolve. The **Agile Manifesto (2001)** states four priorities: individuals and interactions; working software; customer collaboration; and responding to change. These priorities do not discard processes, documentation, contracts, or plans—they highlight what carries greater weight when trade-offs occur.

Agile principles typically lead to these behaviors:

1. Divide the product into small parts that **can be tested and deliver value**, rather than waiting until everything is finished to discover whether users need it.
2. Collaborate frequently among people who understand the business problem, builders, and stakeholders.
3. Welcome new information; adjust priorities and solutions from evidence rather than sticking to an outdated plan.
4. Build technical quality and a sustainable pace so the team remains able to adapt in future cycles.
5. Periodically inspect outcomes and collaboration, then make concrete changes to improve.

**Iterative** and **incremental** are distinct ideas that often travel together. Incremental means each batch adds usable functionality; iterative means revisiting an idea or feature to improve it from what was learned. For example: first let learners save lesson progress (incremental), then simplify the "Continue learning" button after observing behavior (iterative).

Agile **does not prescribe** two-week Sprints, column boards, Daily Scrums, or TDD. Those are choices at more specific levels.

## 4. Lean Is a Mindset Optimizing Value and the Whole Workflow

Lean originated in manufacturing management thinking and was adapted to software development. In software, Lean asks: **What value does the customer actually receive? Which steps slow down getting that value to the customer?**

Key perspectives include:

- **Define value:** finishing code for a feature is not enough; check whether it solves a user need.
- **View the whole value stream:** trace from intake, clarification, design, coding, testing, and deployment through to actual use. Optimizing coding speed alone may fail to speed up delivery if testing waits too long.
- **Eliminate waste:** curb approval queues, excessive handoffs, unneeded features, constant context switching, rework from defects, and oversized work in progress.
- **Enable flow and pull:** finish active work and pull new work only as real capacity allows, rather than pushing excess tasks into the system.
- **Respect people and improve continuously:** those doing the work should participate in spotting issues, testing changes, and evaluating results.

Example: a team takes three days to code a small change yet waits ten days for testing and approval. Simply telling developers to code faster misses the primary bottleneck. Seen through Lean, the team should clarify test criteria earlier, shrink handoff queues, or automate suitable checks.

Lean and Agile overlap heavily: both value learning, value delivery, and improvement. Still, **Lean is not another name for Agile**; Lean also applies to operations, services, and management outside software development. Nor should "eliminating waste" mean cutting every activity that does not directly produce code: discovery research, training, and testing can be essential investments.

## 5. Scrum Provides a Coordination Framework to Inspect and Adapt

Scrum is a **framework** grounded in empiricism and the pillars of **transparency, inspection, and adaptation**. Scrum is useful when teams tackle complex work where clarity emerges only by building product increments and inspecting results.

### Core Components

| Component | Role in Scrum |
| --- | --- |
| **Scrum Team** | A small, cross-functional, self-managing team collectively accountable for creating valuable Increments; consists of Product Owner, Scrum Master, and Developers |
| **Product Owner** | Accountable for maximizing product value and effective Product Backlog management |
| **Scrum Master** | Accountable for Scrum's effectiveness, helping the team and organization understand and apply Scrum |
| **Developers** | People in the Scrum Team committed to creating a usable Increment each Sprint; not restricted to the programmer job title |
| **Product Backlog** | Ordered list of what is needed to improve the product; anchored to the **Product Goal** |
| **Sprint** | Fixed-length cycle of one month or less, containing Scrum events and creating a rhythm of inspection and adaptation |
| **Sprint Planning** | Clarifies why the Sprint is valuable, what can be done, and how it will be done; produces the **Sprint Goal** and Sprint Backlog |
| **Daily Scrum** | A 15-minute event for Developers to inspect progress toward the Sprint Goal and adjust plans |
| **Sprint Review** | Inspects Sprint outcomes with stakeholders and discusses product adaptations |
| **Sprint Retrospective** | Inspects and improves quality and effectiveness of the Scrum Team's way of working |
| **Increment** | Product work meeting the **Definition of Done**, usable and cumulative with prior Increments |

The three **commitments** tied to Scrum's three artifacts are **Product Goal** (Product Backlog), **Sprint Goal** (Sprint Backlog), and **Definition of Done** (Increment). They provide transparency on destination, near-term focus, and quality standards.

Scrum **does not dictate** programming languages, testing techniques, user story syntax, or Kanban board layouts. Those are team decisions. The Sprint Review is also not just a demo or sign-off gate; it is a working session to learn from outcomes and feedback. Increments can be released whenever ready without waiting for Sprint end.

### Scrum Example

A team building an online learning platform selects two-week Sprints. The Product Goal is helping learners finish self-paced paths more easily. The team sets a Sprint Goal: **"Learners resume their active lesson in one action."**

The Product Owner orders items such as saving progress and displaying a "Continue learning" button. Developers scope the work to deliver an Increment meeting the Definition of Done, including tests and realistic usability. Mid-Sprint, the team updates the Sprint Backlog as discoveries arise while keeping the Sprint Goal intact. At the Sprint Review, feedback shows learners want to see the lesson title they will resume; the team brings that back into the Product Backlog. At the Retrospective, the team improves test–design handoffs.

This establishes a clear **plan → build → inspect → adapt** rhythm through Scrum.

## 6. Kanban Makes Workflow Explicit and Limits Work in Progress

In knowledge work, **Kanban** usually refers to the **Kanban Method**: starting from the current process and evolutionarily managing and improving service delivery using **flow** data. A board with "To do / Doing / Done" columns is merely a visualization tool; putting up a board does not yet mean managing with Kanban.

Common practices of the Kanban Method include:

1. **Visualize work and workflow:** clarify work types, start points, steps, and completion states.
2. **Limit work in progress (WIP):** cap active items to cut context switching, backlog buildup, and abandoned tasks.
3. **Manage flow:** spot bottlenecks and help active work finish rather than constantly starting new items.
4. **Make policies explicit:** agree on criteria for pulling work, moving columns, handling urgent items, and considering work done.
5. **Implement feedback loops:** hold necessary conversations on priorities, delivery capability, and workflow.
6. **Improve collaboratively through experiments:** make controlled changes, observe effects, then keep or adjust.

Example of a board describing workflow:

| Awaiting priority | Ready | Developing — WIP 2 | Verifying — WIP 2 | Done |
| --- | --- | --- | --- | --- |
| New requests | Clear start criteria | At most 2 items at once | At most 2 items at once | Meets completion criteria |

Suppose "Verifying" already holds two items and one is blocked lacking a test environment. Rather than opening another feature, the team collaborates to clear the blocker, finish verification, and pull new work only when capacity opens. **WIP limits aim for steady completion, not forcing everyone to stay 100% busy.**

### Seeing Workflow Through Metrics

| Metric | Practical meaning | Supporting question |
| --- | --- | --- |
| **WIP** | Number of items started yet unfinished at a moment in time, within agreed boundaries | Is too much work in progress? |
| **Throughput** | Number of items completed within a time window | How many items is the team finishing per week? |
| **Cycle time** | Time an item takes from **active start** to **defined completion** | How long does an item take once picked up? |
| **Lead time** | Time from **request intake/commitment** to delivery, per published boundaries | How long does the requester wait? |
| **Work item age** | Elapsed time an open item has spent in the system since measurement began | Which item is aging and at risk of slipping? |

Cycle time and lead time are often mixed up; **state start and end boundaries explicitly** before comparing numbers. A team can use historical cycle time distributions to forecast completion with confidence levels rather than promising a single exact date. When a system is relatively stable, the average relationship **WIP ≈ throughput × cycle time** (Little's Law) highlights the impact of excess WIP; avoid applying it mechanically when arrivals are spiky, teams face heavy interruptions, or measurement boundaries shift.

Kanban **does not require** fixed-length Sprints, Scrum roles, or a single release cadence. Teams still must manage capacity, prioritization, and customer feedback; continuous flow never means "just grab any ticket off the board."

## 7. Extreme Programming (XP) Preserves Changeability Through Engineering Discipline

**Extreme Programming** is an Agile software development method emphasizing short feedback cycles, collaboration, and code quality so teams can change direction frequently at sustainable cost. XP centers on the values of **communication, simplicity, feedback, courage, and respect**.

Representative XP practices include:

| Practice | Purpose | Illustration |
| --- | --- | --- |
| **Test-Driven Development (TDD)** | Use tests to guide small design and coding steps | Write a test for progress-saving rules, see it fail, write minimal code to pass, then refine design |
| **Refactoring** | Improve code structure without changing external behavior | Separate progress persistence logic from UI once tests protect behavior |
| **Pair programming** | Solve problems together and share knowledge continuously | Two engineers alternate writing and reviewing code for complex logic |
| **Continuous Integration (CI)** | Integrate changes frequently and catch conflicts/bugs early | Every change runs automated checks on the shared branch or integration pipeline |
| **Small releases** | Put small pieces of value in front of users early for feedback | Ship a basic "Continue learning" button before adding smart recommendations |
| **Simple design, collective code ownership** | Keep design straightforward and avoid single-person knowledge bottlenecks | Multiple team members can improve any area while respecting shared tests and conventions |
| **Sustainable pace, close collaboration** | Maintain repeatable speed and reduce requirement misunderstandings | Clarify acceptance criteria with product partners and avoid relying on chronic overtime |

The TDD **red → green → refactor** loop can be illustrated as:

~~~text
Write one small failing test (Red)
             ↓
Write minimal code to make it pass (Green)
             ↓
Improve design while tests keep passing (Refactor)
             ↓
Proceed to the next behavior
~~~

TDD does not replace integration tests, performance tests, or understanding requirements; it is one layer of technical feedback. Similarly, pair programming does not force two people onto one keyboard at all hours, and effective CI relies on trustworthy tests and reasonable feedback speed.

Scrum specifies **when** the team inspects goals and the product, yet intentionally leaves out full guidance on building safely changeable code. XP fills that gap. XP can also be practiced inside a Kanban-managed team; Scrum is not a prerequisite for XP.

## 8. Comparing by the Problem to Be Solved

| Perspective | Agile | Lean | Scrum | Kanban | XP |
| --- | --- | --- | --- | --- | --- |
| Primary focus | Value and adaptability | Value and whole-system efficiency | Goals, accountabilities, empirical cadence | Flow and limiting unfinished work | Technical feedback and quality under change |
| Common unit of observation | Product and customer value | End-to-end value stream | Product Goal, Sprint Goal, Increment | Work items, workflow, wait time | Code, tests, small releases, collaboration |
| Mandatory cadence | None prescribed | None prescribed | Sprints of one month or less | Sprints not required; use suitable feedback loops | Encourages short feedback and release cycles |
| Mandatory roles | None | None | Three accountabilities: Product Owner, Scrum Master, Developers | No requirement to copy Scrum roles | Collaboration roles tailored to XP context |
| Question when issues arise | What did we learn, and how should we adapt? | Where is the system-wide bottleneck? | How have Sprint/product goals shifted? | What is stuck, and are WIP limits appropriate? | Is this change safely tested and integrated? |

Never select an approach by name alone. An organization can run Sprints, keep a backlog, and hold Daily Scrums while still shipping software very late, gathering minimal feedback, and constantly reworking. Performing ceremonies does not prove adaptive product development.

## 9. How Can They Combine?

Consider a six-person team building a **"Continue learning"** feature for an online learning platform. Many learners abandon courses because finding where they left off is cumbersome. The team needs an early solution yet does not know which button placement truly helps.

### Step 1 — Agile: Set a Value Hypothesis and Gather Feedback

The team states a hypothesis: "If learners see their latest lesson and can reopen it in one action, return-to-study rates will increase." Instead of designing a complete learning-recommendation engine, the team picks a thin slice: save progress and place a "Continue learning" button on the course page. Once real users try it, the team observes usage before deciding whether further tweaks are needed.

Example user story:

> **As a** learner partway through a course, **I want** to reopen my unfinished lesson **so that** I can resume studying without searching manually.

Sample acceptance criteria: when a learner has viewed part of a lesson and returns to the course page, the system displays the active lesson; clicking "Continue learning" opens it at the saved position. The team must still clarify edge cases like completed lessons, multiple devices, or dropped connections.

### Step 2 — Scrum: Create a Rhythm of Delivery and Learning

The Product Owner orders needs by value; the Scrum Team picks the Sprint Goal "Restore an interrupted study session in one action." Developers slice the work to create a complete Increment, including appropriate tests and deployment readiness. At the Sprint Review, the team invites users/stakeholders to inspect the result, ask about real experience, and adapt the Product Backlog. At the Retrospective, the team looks for ways to shorten design-feedback wait times.

Scrum provides a **goal-inspection cadence**; it does not automatically ensure smooth delivery if requirements remain vague or code resists testing.

### Step 3 — Kanban: Spot Queues and Finish Before Pulling More

The team uses a **Ready → Developing → Review/Test → Done** workflow right inside the Sprint Backlog and places WIP limits on active stages. When cards pile up in Review/Test, members swarm on testing, bug fixes, or environment issues before pulling new items. They monitor cycle time and work item age to spot bottlenecks.

**Scrum and Kanban can coexist:** Sprints still provide goals and Scrum events; Kanban exposes flow within or across Sprints. Adding a board and WIP limits does not automatically replace Scrum accountabilities, artifacts, or goals.

### Step 4 — XP: Keep Changes Small and Safe

While building the progress-saving service, Developers write automated tests for critical behavior, integrate frequently, and refactor confusing code. On tricky edge-case logic, two engineers pair program. Engineering quality allows the team to tweak the "Continue learning" behavior from feedback without repeatedly breaking existing functionality.

### Step 5 — Lean: Evaluate Total Time from Idea to Value

After the first release, the team notices waiting for sample data confirmation and test environments takes longer than writing code. They try clarifying sample data early, automating checks, and lowering concurrent open items. They evaluate results by completion time and user feedback while protecting quality.

In this example, the five concepts play **complementary, overlapping roles**: Agile guides learning; Lean focuses on the full value stream; Scrum provides a collaboration framework; Kanban improves workflow; XP raises the ability to change software safely.

## 10. Picking a Starting Point by Situation

| Observed context | Approach worth trying | What to confirm |
| --- | --- | --- |
| New product, high uncertainty around needs, cross-functional team able to align on goals | Agile mindset; consider Scrum for clear goals and learning cadence | Is there a real Product Owner making priority calls and stakeholders giving feedback? |
| Operations, support, maintenance; irregular arrivals hard to bundle into stable Sprint Goals | Consider Kanban, explicit handling policies, and WIP limits | Are start/end boundaries and urgent-work priority rules defined? |
| Slow delivery due to handoff waits, approval queues, manual testing | Lean perspective combined with Kanban flow metrics | Is the bottleneck system-wide or just a local department perception? |
| Product changes constantly yet regressions rise and deploys feel risky | Add XP: automated tests, suitable TDD, CI, refactoring, small releases | Is the test suite reliable and does the team have room to improve design? |
| Team uses Scrum yet ends Sprints with lots of half-done work | Keep Scrum goals; try visualizing workflow and limiting WIP via Kanban | Are backlog items small enough and is the Definition of Done genuinely enforced? |
| Work involves regulations, security, or audit requirements | Combine suitable methods, embedding compliance checks into process and DoD | Is required verification, traceability, and approval evidence produced in every Increment? |

Several helpful decision rules:

1. **Start from the current problem.** Do you need to curb regressions, queue delays, or missing customer feedback? Each problem calls for a different mechanism.
2. **Distinguish principles from tools.** You can use user stories without Scrum, a visual board without full Kanban, or run Sprints while still lacking agility.
3. **Do not adopt every ceremony at once.** Pick a small experiment, define success signals, inspect after a few cycles, and adjust.
4. **Evaluate both outcomes and workflow.** Finishing many cards does not prove value; valuable features full of bugs are not sustainable either.
5. **Respect constraints and team capability.** A framework cannot replace engineering skill, product decision authority, or organizational support.

## 11. Common Misconceptions to Avoid

**"Agile = Scrum."** Scrum is one way to realize some Agile principles. Agile does not mandate Scrum for every team, and Scrum can be practiced mechanically without real feedback.

**"Scrum means two-week Sprints and Daily meetings."** Sprints can last up to one month; Scrum's value comes from goals, Done Increments, transparency, inspection, and adaptation. Holding meetings alone is insufficient.

**"Kanban is just a To do / Doing / Done board."** A board is a starting point to see work. Managing flow also requires clear boundaries, WIP limits, policies, feedback, and improvement.

**"Kanban needs no planning and cannot forecast."** Kanban still requires prioritization, capacity management, and service expectations; historical data supports probabilistic forecasting.

**"Lean means cutting headcount or deleting all documentation."** Lean seeks to reduce non-value-adding activities across the whole system. Investing in skills, necessary docs, testing, and safety can reduce total cost.

**"XP means coding fast with no design."** XP prizes simple design and frequent refinement driven by feedback from tests, integration, and collaboration. Engineering discipline enables sustainable change.

**"Scrum and Kanban are opposites; you can only pick one."** Teams can apply Kanban practices inside Scrum or choose Kanban as their primary operating method. What matters is keeping rules coherent and understanding each mechanism's purpose.

**"Velocity or ticket count is individual productivity."** Velocity is mainly useful for internal planning within one Scrum team if estimation is used. Throughput and cycle time describe workflow; all require context. Never use these figures to rank people or substitute for product outcomes.

**"Agile means changing anything at any time."** Adaptation requires transparency on cost and goals. In Scrum, Sprint scope may be clarified and adjusted with the Product Owner as new learning emerges, while protecting the Sprint Goal and Definition of Done.

## 12. Self-Check Questions

1. A team runs Sprints regularly yet only delivers usable software at the end of the quarter. Which Scrum signs does the team have, and which Agile signs are missing?
2. A support team has dozens of requests stuck waiting for Review while developers keep starting new items. Which Kanban practices and Lean perspectives could help?
3. A team gets rapid user feedback yet every change causes regression bugs. Which XP practices should be considered?
4. Why can a Scrum Team use a Kanban board and WIP limits while keeping the Sprint Goal, Sprint Review, and Sprint Retrospective?
5. When reducing cycle time, why must the team still verify quality and user value rather than merely counting completed items?

**Reference answers:** (1) Scrum ceremonies alone are insufficient; usable Increments and early feedback are missing. (2) Visualize queues, limit WIP, swarm on Review/Test, inspect system-wide bottlenecks. (3) Appropriate automated tests, TDD, CI, refactoring, technical collaboration. (4) Scrum and Kanban target complementary mechanisms as long as Scrum commitments remain intact. (5) Finishing low-value or buggy work quickly does not improve the product.

## 13. Glossary and Further Reading

- **Increment:** a cumulative, usable piece of product meeting the Definition of Done.
- **Sprint Goal:** the single objective providing direction for a Sprint, guiding decisions when detailed scope shifts.
- **Backlog:** a recorded list of work or needs; in Scrum, Product Backlog and Sprint Backlog carry specific meanings, accountabilities, and commitments.
- **Flow:** how work moves through steps from start to completion.
- **WIP (Work in Progress):** the amount of work started yet not finished.
- **Feedback loop:** a mechanism for observing results, discussing, and adapting based on what was learned.
- **Definition of Done:** a formal description of the state of the Increment when it meets required quality measures.

For original definitions and to verify easily confused points, consult the [Agile Manifesto](https://agilemanifesto.org/), [Scrum Guide](https://scrumguides.org/), [Kanban Guides](https://kanbanguides.org/), and Kent Beck's works on **Extreme Programming**. These sources focus on different scopes; when applying them in a real team, define terminology and active rules explicitly.

**Carry forward to upcoming lessons:** Agile explains *why* feedback and adaptation matter; Lean asks about *value and the whole system*; Scrum supplies a *Sprint-based framework for collaboration and inspection*; Kanban reveals *how work flows*; XP keeps *software safely changeable while preserving quality*. Select and combine them around the problem at hand, then measure, learn, and improve.
