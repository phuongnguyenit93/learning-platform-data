# The Scrum Team as a Small Cross-Functional and Self-Managing Unit

A team developing an online learning platform commits to helping learners **resume an unfinished lesson** in the upcoming Sprint. Work passes through four separate groups: an analysis group writes requirements, a UI design group creates screens, a backend group implements APIs, and a testing group receives handoffs at the end of the Sprint. When an API fails, each group claims it has “finished its part.” By the end of the Sprint, there is no complete experience for learners to use.

This team may be holding meetings named after Scrum, yet it is **not genuinely operating as a Scrum Team**. Scrum is not designed to optimize how many tickets each department completes. It guides a small group—possessing the necessary capabilities and empowered to self-manage its work—to share accountability for creating a **valuable, usable Increment** every Sprint.

This lesson belongs to the **Scrum Foundation** chapter of the **AGILE_DEVELOPMENT** module. It clarifies why a Scrum Team needs to be small, **cross-functional**, and **self-managing**, while connecting to Agile thinking: collaboration, early feedback, incremental product delivery, continuous improvement, and practicing user stories, backlogs, Kanban, XP, and workflow metrics.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the definition of a **Scrum Team** according to the *2020 Scrum Guide*, including small size, cross-functionality, and self-management.
- Distinguish the three **accountabilities** of Scrum—**Product Owner**, **Scrum Master**, and **Developers**—avoiding viewing them simply as HR job titles.
- Describe **who decides goals, backlog order, Sprint scope, and how work is done**, along with the boundaries of self-management.
- Distinguish a cross-functional team from a collection of departments that still hand off work in silos.
- Describe how to jointly create an Increment aligned with the **Sprint Goal** and **Definition of Done**, rather than each person merely closing individual tasks.
- Propose ways to address skill gaps, dependencies, overload, conflict, and weak transparency without adding extra layers of work-management bureaucracy.
- Recognize signs of operating in the true spirit of Scrum and measure outcomes at the team, product, quality, and workflow levels.

## 2. What Is a Scrum Team?

According to *The Scrum Guide* published by Ken Schwaber and Jeff Sutherland in 2020, **the Scrum Team is the fundamental unit of Scrum**, consisting of:

- **One Scrum Master**.
- **One Product Owner**.
- **Developers** — the people committed to creating any aspect of a usable Increment each Sprint.

Within a Scrum Team, **there are no sub-teams or hierarchies**. It is a cohesive unit of professionals focused on **one objective at a time, the Product Goal**. The team is cross-functional, meaning the members have all the skills necessary to create value each Sprint, and self-managing, meaning they internally decide **who does what, when, and how**.

A brief summary:

> **Scrum Team = a small group jointly accountable for creating product value, with clear accountabilities and without splitting into sub-squads that hand off work and direct each other.**

### 2.1. A Scrum Team Does Not Mean “Only Programmers”

People contributing to creating an Increment may bring expertise in:

- Business analysis and domain clarification.
- User experience design.
- Frontend, backend, and mobile development.
- Data design.
- Testing and quality verification.
- Security, integration, deployment, and operations.
- Product research or experimentation when needed.

In Scrum, **Developers does not mean only coders**. It is the accountability for members committed to creating **any aspect** of a usable Increment within a Sprint. A testing or UX specialist can be among the Developers if they share accountability for creating the Increment, rather than sitting in an independent group that only receives handoffs.

Not every specialty needs a separate full-time headcount on every Scrum Team. What matters is that the team has sufficient capability and coordination authority to finish the product work it takes on and resolve needed dependencies in time.

### 2.2. A Scrum Team Does Not Mean “Everyone Does Everything”

**Cross-functionality** is a property of **the whole team**. One person may excel at testing while knowing enough to discuss APIs; another may specialize in backend while helping write tests or analyze user behavior. No one has to become an expert in every technology.

What must be avoided is a model where:

1. Developers can only code after the analysis department finishes all documentation.
2. The UX group hands off designs and stops participating in feedback.
3. An independent testing group is invited only at the end of the Sprint.
4. Deployment and operations are treated as “someone else's problem.”
5. Each group hits its own KPIs while nobody is accountable for a usable Increment.

In cross-functional collaboration, specialization still matters, yet members **jointly optimize finishing a product slice**, rather than optimizing queues at department boundaries.

## 3. Why Should a Scrum Team Be Small?

The 2020 Scrum Guide describes the Scrum Team as small—**typically 10 or fewer people**—small enough to remain nimble and large enough to complete significant work within a Sprint. This is an **effectiveness design guideline**, not a formula guaranteeing that exactly 10 people automatically succeed.

### 3.1. Small Size Reduces Coordination Overhead

As headcount grows, communication paths can grow rapidly. In a model where everyone might need to coordinate with everyone else, the theoretical number of communication pairs is:

```text
Number of communication pairs = n × (n - 1) / 2

6 people  -> 6 × 5 / 2   = 15 pairs
10 people -> 10 × 9 / 2  = 45 pairs
15 people -> 15 × 14 / 2 = 105 pairs
```

This is only an **illustration of potential complexity**; not every pair communicates in practice and not every relationship carries the same cost. Still, when a team grows too large, maintaining shared understanding, making decisions, and adapting plans becomes heavier.

Small teams typically benefit from:

- Knowing who holds needed information.
- More direct design critique and decision making.
- Better chance of the Sprint Goal becoming a truly shared objective.
- Earlier visibility and handling of impediments.
- Coordination inside the team rather than through multiple approval layers.

### 3.2. “Small” Must Come with “Capable Enough”

A two-person team that must wait on three external departments for every meaningful change is not necessarily more agile than an eight-person team with the needed skills and clear coordination policies.

When designing a team, examine its **ability to create a complete Increment**:

- Is someone able to understand product outcomes, users, and priority order?
- Are there people capable of implementing software behavior?
- Is there a way to verify quality, integration, deployment, and safe operation?
- Can business, access-control, and data risks be clarified?
- When a specialist is busy or absent, does the team have backup or does it stall?

**Optimizing size** means optimizing value-delivery capability, not merely shrinking headcount on an org chart.

### 3.3. When a Team Becomes Too Large

According to the Scrum Guide, if Scrum Teams become too large, they should consider **reorganizing into multiple cohesive Scrum Teams**, each focused on the same product. These teams must **share the same Product Goal, Product Backlog, and Product Owner**.

Do not simply split 16 people into a “frontend Scrum Team” and a “backend Scrum Team” while keeping the same handoff mechanism. Doing so forces a single user experience to cross two teams and finish only at the end of a dependency chain.

A better option is forming teams capable of delivering **vertical slices**—for instance, one team focusing on the learning experience and another on payment transactions within the same product—while keeping integration points clear and upholding shared quality standards.

When multiple Scrum Teams work on the same product, specific responsibilities must be designed so Increments integrate cleanly and do not create conflicting backlog orders.

## 4. Three Accountabilities Inside a Scrum Team

The Scrum Guide uses the term **accountabilities** to emphasize clear responsibility. These accountabilities do not have to map 1:1 to corporate job titles, ranks, or departments.

| Accountability | Primary Responsibility | Contribution to Value |
| --- | --- | --- |
| **Product Owner (PO)** | **Maximizing the value of the product** resulting from Scrum Team work; effective Product Backlog management | Clarifies the Product Goal, backlog content, and ordering; ensures transparency on what needs to be built |
| **Developers** | Creating any aspect of a **usable Increment** each Sprint | Builds the Sprint Backlog, instills quality via DoD, adapts plans daily toward the Sprint Goal |
| **Scrum Master (SM)** | Establishing Scrum as defined in the Scrum Guide and the **Scrum Team's effectiveness** | Helps the team and organization understand/apply Scrum, removes impediments, improves self-management and cross-functionality |

These accountabilities **collaborate rather than forming a chain of command**. The PO should not be viewed as “the boss assigning individual tasks”; the SM is not “the progress-tracker grading everyone”; Developers are not “a feature order-taking department.”

### 4.1. Product Owner: Accountable for Maximizing Value

The Product Owner is **one person, not a committee**. This person may represent the needs of many stakeholders, yet must hold clear accountability for product decisions.

The Product Owner is accountable for effective Product Backlog management, including:

1. Developing and explicitly communicating the **Product Goal**.
2. Creating and clearly communicating **Product Backlog Items**.
3. Ordering **Product Backlog Items**.
4. Ensuring the Product Backlog is transparent, visible, and understood.

The PO may **delegate the execution of these activities**, while remaining ultimately accountable for effective backlog management. For example, a UX specialist may help describe user needs and Developers may help refine items, yet a busy PO does not mean prioritization shifts to an unaccountable committee.

**The PO does not by default decide how code is written, assign tasks, or waive quality standards.** Such decisions must follow established accountabilities and boundaries inside the Scrum Team.

### 4.2. Developers: Accountable for Creating the Increment

According to the Scrum Guide, Developers are always accountable for:

- **Creating a plan for the Sprint**, the Sprint Backlog.
- **Instilling quality** by adhering to a Definition of Done.
- **Adapting their plan each day** toward the Sprint Goal.
- **Holding each other accountable as professionals**.

Here, Developers' responsibility goes beyond “coding assigned parts.” When risks in testing, data, deployment, or user experience appear, the team collaborates to produce an Increment meeting quality standards rather than pushing bugs onto another role.

**Developers size Product Backlog Items**; the Product Owner may influence them by helping the team understand items and trade-offs. This does not require story points or any fixed estimation unit.

For example, when Developers realize a payment item contains too many cases to finish safely, they raise the risk and work with the PO to trim scope or split slices, rather than shrinking point estimates just to make Sprint Planning look clean.

### 4.3. Scrum Master: Leader Who Serves and System Improver

The Scrum Master is a **leader who serves** the Scrum Team and the larger organization—not merely someone who books meetings and facilitates calls.

The Scrum Master helps by:

- Coaching team members in Scrum theory and practice.
- Helping the Scrum Team improve its **effectiveness**.
- Coaching Developers in **self-management and cross-functionality**.
- Helping the team focus on creating high-value Increments that meet DoD.
- Causing the removal of impediments slowing workflow.
- Ensuring all Scrum events take place and are positive, productive, and kept within the timebox.
- Helping the PO find techniques for effective Product Goal definition, Product Backlog management, and empirical product planning.
- Helping the organization adopt Scrum properly and design stakeholder collaboration mechanisms where needed.

**The SM does not approve every line of code or assign tasks to Developers.** If the SM becomes the bottleneck for every decision, the Scrum Team grows more dependent rather than more self-managing.

### 4.4. Distinct Accountabilities Do Not Mean Working Separately

PO, SM, and Developers are all **inside one Scrum Team**, jointly caring about the Product Goal, quality, and outcomes. The PO can join solution discussions with Developers; Developers can share product data; the SM can support better decision making. Accountability boundaries clarify **who is accountable for what**, never blocking collaboration.

## 5. Self-Management: Who Decides What?

**Self-managing** means the Scrum Team internally decides **who does what, when, and how**. This is not a slogan meaning “everyone does whatever they want.” Self-management must operate alongside the Product Goal, quality commitments, organizational policies, and open accountability.

### 5.1. Practical Decision Map

| Decision | Accountable Person/Group | How They Collaborate |
| --- | --- | --- |
| **Product Goal** | PO accountable for developing and communicating | Listens to users, stakeholders, and the whole Scrum Team |
| **Product Backlog order** | PO accountable | Incorporates data on value, risk, dependencies, and feasibility |
| **PBI sizing** | Developers accountable | PO helps clarify items and trade-offs |
| **Sprint Goal** | Whole Scrum Team collaborates during Sprint Planning | PO proposes value; Developers discuss feasibility |
| **PBIs selected for the Sprint** | Developers select through discussion with PO | Considers Sprint Goal, upcoming capacity, past performance, and DoD |
| **Execution plan / Sprint Backlog** | Developers create and adapt | Discusses with PO when clarifying scope |
| **Daily task allocation and coordination** | Self-managing Scrum Team; Developers adapt Sprint plan together | No “dispatcher” needed to hand out every individual task |
| **Definition of Done** | If the organization has a standard, team follows it as minimum; otherwise Scrum Team creates suitable DoD | Developers maintain quality per DoD in every Increment |
| **Improving Scrum adoption** | SM accountable for Scrum Team effectiveness and guiding Scrum | Whole team learns, tests changes proactively, and inspects results |

This table interprets responsibilities in Scrum practice, not a comprehensive RACI chart for every enterprise. Decisions on **budgets, hiring, legal compliance, or security policy** may belong to the organization rather than being unilaterally altered by one Scrum Team.

### 5.2. Is “PO Decides What, Developers Decide How” Enough?

It is an easy-to-remember phrase, yet **oversimplified** if used as a rigid wall:

- The PO is accountable for maximizing value and managing the Product Backlog, yet must understand the value/risk of technical choices.
- Developers are accountable for planning and creating the Increment, yet must understand business rationale and user feedback.
- The Sprint Goal is crafted by the **entire Scrum Team** in Sprint Planning, not unilaterally handed down by the PO as a non-negotiable quota.
- The SM helps the team sustain empiricism and remove impediments that distort decisions.

Thus, it is better to view the Scrum Team as **one group with clear accountabilities and one shared outcome**, not a chain where superiors issue orders and subordinates execute.

### 5.3. Self-Management Requires Clear Information and Boundaries

A team cannot self-manage well if:

- It does not know which goal matters.
- Every small decision requires outside managerial permission.
- Quality standards change without notice.
- Members are evaluated on individual task counts instead of shared outcomes.
- Dependency on a single specialist has no mitigation plan.
- Risk information is kept private or dissenters are punished.

Conditions supporting self-management include:

1. **Sufficiently clear goals:** Product Goal, Sprint Goal, and expected outcomes.
2. **Transparent information:** backlog, progress, quality, risks, and real feedback.
3. **Authority boundaries:** the team knows what it decides autonomously and when other accountable parties are needed.
4. **Execution capability:** necessary skills, tools, and collaboration ability.
5. **Accountable trust:** safe to report impediments early, admit mistakes, and fix them together.
6. **Inspect-and-adapt loop:** decision outcomes are observed and ways of working improve.

## 6. Cross-Functionality: Completing Value Together Instead of Silo Handoffs

### 6.1. Distinguishing “Multiple Functions Present” from “Truly Cross-Functional”

A team with BA, UX, frontend, backend, and tester roles can look cross-functional on an org chart. Yet if everyone works in a fixed sequence and cares only about their own piece, a user story still passes through multiple queues.

**Effective cross-functionality** requires organizing collaboration to fulfill a user need **end-to-end**.

| Silo Handoff Model | Cross-Functional Collaboration Model |
| --- | --- |
| BA writes all docs upfront then hands off to Developers | Domain specialist, Developers, and testers discuss examples early together |
| UX finalizes all screens before coding begins | UX and Developers pick a minimal valuable flow and gather feedback |
| Frontend and backend have separate backlogs disconnected from outcomes | Jointly prioritize a vertical slice, align data contracts, and integrate early |
| Testing starts only after all coding finishes | Testing and acceptance criteria are discussed during PBI refinement |
| Wait on operations at the end of the Sprint | Consider deployability and observability upfront when risk warrants |
| “I finished my task” | “Does our Increment meet DoD and create useful behavior yet?” |

### 6.2. The Vertical Slice as the Unit of Learning

Suppose the team needs to build the capability to **resume an unfinished lesson**. A valuable first slice might include:

- The learner reopens the course and sees the most recent lesson position.
- The system saves and reads progress for the right account.
- The learner accesses only content they are authorized to use.
- Clear behavior exists when no progress exists or the course is finished.
- Related tests, deployment, and error monitoring meet quality standards.

This is a **working experience cutting across UI, business logic, data, and verification**. Splitting tasks inside the slice by specialty remains completely reasonable; the difference is that the whole team shares responsibility for making the slice genuinely usable.

```mermaid
flowchart TD
    A["Product Goal: learners study continuously with minimal friction"] --> B["Scrum Team focuses on one Sprint Goal"]
    B --> C["Slice: resume unfinished lesson"]
    C --> D["UX + business + frontend + backend + data"]
    D --> E["Testing + integration + permissions + operations"]
    E --> F{"Meets Definition of Done?"}
    F -->|No| G["Collaborate to finish and remove impediments"]
    G --> E
    F -->|Yes| H["Usable Increment"]
    H --> I["Sprint Review, user feedback"]
    I --> A
```

The diagram only shows collaboration and feedback relationships. It **does not prescribe a strict linear order** where UX must finish before coding starts; activities can interleave.

### 6.3. Using T-Shaped Skills and Shared Learning

One capability-building approach is **T-shaped skills**: each member has deep expertise in one domain and enough understanding of adjacent domains to collaborate.

Examples:

- A Backend Developer can help write API behavior tests.
- QA understands the domain and knows how to read logs and set up test data.
- A UX designer can clarify error states alongside Developers.
- A Frontend Developer understands API contract risks and access permissions.
- Someone with operations experience shares release checklists and error-tracking guides.

**T-shaped skills are a growth direction**, not a mandatory Scrum rule. Avoid pressuring everyone to become equally expert in every discipline.

### 6.4. Reducing Single-Person Bottlenecks

If only one person can make database changes, the Sprint stalls whenever that person is busy. The team can improve via:

- **Pair programming / pairing** on difficult or risky work.
- **Learning-oriented code reviews**, not just rubber-stamp approvals.
- **Swarming:** several people converging to finish a critical stuck item.
- Runbooks, operational docs, and just-enough test examples.
- Planned knowledge sharing aimed at eliminating single-person dependencies.

Reducing bottlenecks does not mean anyone modifies production databases arbitrarily. Access controls, security processes, and data policies must still be respected.

## 7. Self-Management Does Not Mean Lack of Accountability

A self-managing Scrum Team needs **clear decisions and accountability**, not endless debate until everyone fully agrees.

### 7.1. Working Agreement as a Collaboration Mechanism

A team may agree on a brief *working agreement*:

> **Every Sprint we align around the Sprint Goal and create an Increment meeting DoD.** When hitting a blocker, we surface it early and prioritize unblocking before starting new work. We share information, review according to risk, protect user data, and critique based on evidence. Decisions record an owner and when to revisit as new information emerges.

It can be revised after a retrospective. Avoid writing a thick rulebook that replaces direct collaboration.

### 7.2. Collective Responsibility and Individual Professional Accountability Coexist

A team can share accountability for the Increment while each individual remains professionally accountable for their own behavior and commitments.

Examples:

- Whoever introduces a breaking change must **report early, help fix it, and share what happened**.
- Reviewers must **inspect real risks** per policy rather than blindly approving.
- Environment owners clarify constraints, safety policies, and recovery options.
- The entire Scrum Team inspects why verification let a defect through and improves the system.

Do not use “collective responsibility” to erase accountability after serious violations; nor use individual blame to avoid fixing systemic issues.

### 7.3. Psychological Safety Enables Effective Self-Management

A self-managing team struggles if members hesitate to ask questions or report bad news. Supportive behaviors include:

- Inviting quieter members to share views before locking major decisions.
- Critiquing **ideas, data, and processes**, not attacking people.
- Admitting unknowns and proposing testable experiments.
- Owning one's decisions without attributing personal motives to others.
- Reporting quality or security risks immediately, even when it complicates the schedule.

**Psychological safety does not mean absence of standards.** Members must be free to raise mistakes without humiliation, while still resolving incidents and upholding quality.

## 8. The Scrum Team and Three Commitments Align Around One Outcome

Scrum has three **artifacts** and three accompanying **commitments**:

| Artifact | Commitment | Role for the Scrum Team |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Provides a long-term goal to evaluate choices and work ordering |
| **Sprint Backlog** | **Sprint Goal** | Creates a shared direction in the Sprint, letting the team adapt plans flexibly |
| **Increment** | **Definition of Done** | Makes transparent the quality required for product work to count as complete |

### 8.1. Product Goal: More Than Closing Many Tickets

If the Product Goal is “learners can study continuously across sessions,” the backlog may contain saving progress, showing the latest lesson, fixing sync bugs, or improving navigation.

The PO must weigh order using value, risk, and feedback. Developers contribute feasibility and dependency input; the SM supports collaboration so the goal stays transparent.

**The Product Goal is not solely the PO's job.** The PO is accountable for developing and communicating it; the **Scrum Team** focuses on it and learns from resulting outcomes.

### 8.2. Sprint Goal: The Focal Point of Self-Management

The Sprint Goal is the **single objective for the Sprint**, creating coherence and flexibility over the exact work to perform.

Example:

> “Learners can open an active course and safely resume their most recent lesson.”

A list like “finish 10 APIs, 3 screens, 7 tests” does not itself form a meaningful Sprint Goal. If difficulties arise, the team can clarify and renegotiate scope with the PO as they learn more, **making no changes that endanger the Sprint Goal**.

Everyone does not need to work on the exact same task. Yet everyone should understand **how their task contributes to the Sprint Goal**.

### 8.3. Definition of Done: One Shared Quality Standard

In Scrum, the Definition of Done is a formal description of the state of the Increment when it meets the quality measures required for the product.

An example DoD might include:

- Selected behaviors satisfy relevant acceptance criteria.
- Key automated tests pass and integration cases are verified per risk.
- Data access permissions, logs, and privacy controls pass applicable standards.
- Code is integrated and safely deployable/operable.
- Necessary user or operational docs/guides are updated.

These are **examples**, not a fixed checklist imposed by the Scrum Guide. If an organization has a DoD standard, the Scrum Team must adhere to it as a minimum; if not, the Scrum Team creates an appropriate one. **A PBI that does not meet DoD cannot be considered part of an Increment.**

### 8.4. Do Not Trade Away DoD to “Show Self-Management”

A self-managing team can choose **work items**, **collaboration methods**, and **technical solutions**, yet cannot unilaterally drop security, privacy, or mandatory quality standards merely to report completion.

If the full scope cannot reach Done, the team must be transparent, discuss, and adapt the plan—never turning “coded” into “usable Increment created.”

## 9. How Do Scrum Events Support Collaboration and Self-Management?

The Sprint is the **container** for all other Scrum events; it is the cadence enabling the team to create value, inspect outcomes, and adapt. Events are not reporting schedules for outsiders to direct individuals.

| Event | Collaboration Question | Effect on the Scrum Team |
| --- | --- | --- |
| **Sprint Planning** | Why is this Sprint valuable? What can be Done? How will it get done? | Jointly crafts Sprint Goal, selects work, and forms a feasible plan |
| **Daily Scrum** | How are we progressing toward the Sprint Goal? Should today's plan change? | Developers inspect progress and adapt their own Sprint Backlog |
| **Sprint Review** | What Increment was created? What changed in the environment/product? | Reviews direction with stakeholders; adapts Product Backlog |
| **Sprint Retrospective** | How can we increase quality and effectiveness next Sprint? | Jointly improves collaboration, tools, and practices |
| **Sprint** | What value is created within one month or less? | Consistent empirical rhythm producing at least one valuable Increment when conditions permit |

### 9.1. Sprint Planning Is Not “PO Assigns Work, Developers Take Orders”

The Product Owner discusses value and key items; the whole Scrum Team defines the Sprint Goal; Developers select feasible work and plan execution. If items are unclear or too large, Developers have the responsibility to speak up and find appropriate slices with the team.

**Commitment does not mean pretending everything is already known.** Scrum operates in complex environments; the team must preserve the ability to negotiate scope as new information emerges.

### 9.2. Daily Scrum Is Not Reporting to the Scrum Master

The Daily Scrum is a **15-minute event for Developers** to inspect progress toward the Sprint Goal and adapt the Sprint Backlog as needed. The format does not have to be the three questions “what I did yesterday, what I'll do today, what blockers I have.”

A good Daily Scrum might ask:

- Is our most important slice verifiable yet?
- What is currently blocking us from reaching the Sprint Goal?
- Which work needs several people together to reach Done?
- Did any new dependency or risk emerge that we should discuss with the PO?

The SM can help the team improve the event, yet must not turn it into an individual status submission meeting for the SM.

### 9.3. Sprint Review Is Not a Demo to Score Points

The Sprint Review aims to **inspect the outcome of the Sprint and determine future adaptations** with stakeholders. The team can present working software that **has not yet produced the expected outcome**—for example, progress saving is finished, yet users still struggle to locate their active course.

That insight gives the PO grounds to update the backlog. If every piece of feedback receives “we'll think about it next Sprint,” the team loses its ability to adapt.

### 9.4. Retrospective Builds a Systemic Improvement Environment

In the retrospective, the Scrum Team inspects quality, tools, interactions, and processes to identify helpful changes. A practical improvement could be:

> “Last Sprint four items waited over two days for review. Next Sprint, we will lower WIP in the review column, prioritize finishing open items, and re-check wait times after one Sprint.”

**This is system-based improvement**, not a meeting to find whoever kept a ticket open longest and grade them individually.

## 10. End-to-End Scenario: A Scrum Team Building the Resume-Lesson Feature

Suppose a coding-learning platform has many returning learners who must manually search for their unfinished lesson. The Product Owner wants to improve learning continuity. The team is organized as a small Scrum Team of **seven people** (numbers and specialties are illustrative only):

| Specialist Member | Scrum Accountability | Main Contribution |
| --- | --- | --- |
| 1 product specialist | Product Owner | Product Goal, priorities, and user feedback |
| 1 Scrum coach/facilitator | Scrum Master | Supports understanding Scrum and improving team effectiveness |
| 2 backend/data specialists | Developers | Progress-saving rules, APIs, and data safety |
| 1 frontend specialist | Developers | Learner experience and API integration |
| 1 UX specialist | Developers | Usage flows, research, and experience validation |
| 1 testing/automation specialist | Developers | Behavior examples, system tests, and quality |

**Key point:** members specializing in UX or testing still belong to **Developers** by accountability when jointly creating the Increment; specialty does not determine who gets a voice or shared product responsibility.

### 10.1. Product Goal and Sprint Goal

**Illustrative Product Goal:**

> “Help learners resume smoothly across visits, reducing friction that causes them to abandon courses.”

**Illustrative Sprint Goal:**

> “Learners can reopen a course and resume from their unfinished lesson on the same device, with progress saved accurately and protected per account.”

There is no need to cram “progress analytics,” “study reminders,” and “cross-device sync” into the same Sprint. The team focuses on a usable, verifiable first slice.

### 10.2. Refinement: Asking Questions Together Before Estimating

During backlog discussions:

- **PO:** “Learners complain about searching for lessons; our goal is cutting time to resume.”
- **UX Developer:** “If a learner finished the most recent lesson, should we jump to the next lesson?”
- **Backend Developer:** “If a learner loses course access, can they use an old progress URL?”
- **Testing Developer:** “I'd like an example for logging into a different account on the same device.”
- **Frontend Developer:** “We can slice just lesson position first, without per-second video timestamps.”
- **SM:** “Which risks need verification before the team judges feasibility?”

The discussion clarifies needs and risks. A relative estimate, if used, helps the team spot unknowns—**not a command forcing everyone to finish on a fixed day**.

### 10.3. Sprint Planning: Creating Their Own Plan

Developers choose a set of PBIs to achieve the Sprint Goal and form the Sprint Backlog. A slice-based plan might be:

1. Confirm progress-saving and access-control behavior.
2. Build the flow from selecting a course to resuming a lesson.
3. Add tests for fresh state, completed courses, and switching accounts.
4. Integrate continuously, verifying anonymized real data in test environments when appropriate.
5. Prepare rollout and critical error monitoring.

The team can split tasks by specialty yet **does not wait for each function to finish completely before collaborating**. If an item waits on testing, developers can help build data fixtures or fix tests; if UX is unclear, UX and engineering clarify together rather than bouncing tickets back and forth.

### 10.4. During the Sprint: Handling Dependencies and Changes

Mid-Sprint, the team discovers legacy progress data is inconsistent for some courses. The team must decide **what can be done while protecting the goal and quality**:

- **Developers** analyze impact and propose safe handling, such as ignoring invalid values and showing the first lesson when trustworthy data is missing.
- **PO** evaluates experience impact and clarifies value-based scope options.
- **SM** supports resolving communication impediments and keeps decisions documented without unnecessary delay.
- **The entire Scrum Team** stays focused on the Sprint Goal and quality boundaries.

If the risk cannot be resolved within current scope, the team must be transparent and adjust the plan appropriately. **Unsafe data behavior must not be marked Done** just for a pretty chart.

### 10.5. Sprint Review and Real-World Data

Once an Increment meets DoD, the team presents the experience to stakeholders. Beyond verifying behavior, post-release monitoring can track:

- Share of eligible learners using the resume feature.
- Time from opening a course to starting the lesson.
- Return-to-study rate over a clearly defined window.
- Progress-saving errors, access leaks, and side effects.
- Qualitative feedback on whether the resumed position is accurate.

If many users switch between mobile and desktop, the PO may raise cross-device sync in priority; if the main need is “finding courses,” the team can refine course search rather than assuming a complex sync engine is needed.

**A Scrum Team is not only responsible for closing a PBI list.** The whole team cares about delivering usable product parts, gathering feedback, and creating value.

## 11. Common Obstacles When Forming a Scrum Team

### 11.1. Functional Silos Still Control Workflow

**Symptom:** “Frontend Done,” “Backend Done,” “QA not started,” yet no complete Increment exists.

**Improvement:** choose a small vertical slice, discuss requirements and tests upfront, integrate early, and prioritize finishing shared work before starting more. A Kanban board can visualize waiting queues, though the board is only a tool.

### 11.2. The Product Owner Becomes a Task Manager

**Symptom:** PO assigns individual tasks, dictates technical design, pressures lower story points, or pulls Developers onto new mid-Sprint work without considering the Sprint Goal.

**Improvement:** PO focuses on value, Product Goal, backlog order, and clarifying conditions; Developers own planning and raising risks. Instead of forcing smaller estimates, the team trims scope, splits stories, or runs needed spikes together.

### 11.3. The Scrum Master Only Schedules Meetings

**Symptom:** SM books calls and aggregates status, while the team stays blocked on approvals, overloaded, or driven by one decision maker.

**Improvement:** SM observes **Scrum Team effectiveness**, nurtures self-management, improves impediment handling, makes decisions transparent, and addresses organizational bottlenecks.

### 11.4. Small Team Lacking Critical Skills

**Symptom:** every change waits days on external specialists; nobody can run tests or deploy safely.

**Improvement:** consider adjusting team structure, adding/sharing capabilities, pairing, test automation, and clear collaboration agreements with supporting specialists. Never assume “having all job titles” equals having enough capability.

### 11.5. “Self-Management” Turns into Abandonment

**Symptom:** team does not know the Product Goal, quality policies are vague, management gives no help clearing dependencies, and outcomes are judged without matching decision authority.

**Improvement:** clarify goals and boundaries; ensure the team has needed authority, information, and resources; maintain stakeholder feedback loops and fair accountability.

### 11.6. Everyone Must Be 100% Busy at All Times

**Symptom:** when a PBI gets stuck in testing, others keep starting more new items; WIP rises without increasing completed Increments.

**Improvement:** prioritize **finishing work in progress**, limit context switching, swarm deliberately, and measure wait times. The goal is steady value flow, not maxed-out individual utilization charts.

### 11.7. Strong Expertise Yet Weak Critique

**Symptom:** juniors fear reporting security risks; technical decisions go unchallenged; retrospectives report only good news.

**Improvement:** leaders invite questions, state assumptions, distinguish evidence from opinion, and handle mistakes fairly. Psychological safety **does not remove accountability**, yet helps the team hear bad news earlier.

## 12. Collaborating Outside the Scrum Team

A Scrum Team cannot self-manage well if “self-management” is mistaken for isolation. It must **collaborate with users, stakeholders, and specialists across the organization**.

### 12.1. Role of Stakeholders

Stakeholders can include customers, service operators, business, support, legal, or relevant leaders. They provide needs, data, feedback, and necessary constraints.

In Scrum:

- The PO is accountable for maximizing product value and ordering the Product Backlog.
- Stakeholders can propose or challenge choices, especially at the Sprint Review.
- Developers speak directly when technical or behavioral clarification is needed, without forcing all communication through the PO like a “wall.”
- The SM helps the organization understand Scrum and improves interactions when policies hinder effectiveness.

Avoid letting different stakeholders continuously **assign conflicting tasks directly** to individual Developers, rendering the Sprint Goal meaningless. Channel needs through transparent product mechanisms for joint decisions.

### 12.2. Supporting Specialists Do Not Always Have to Sit Permanently on the Team

A Scrum Team may need advice from security, database administration, or platform operations. This is not necessarily a violation of cross-functionality.

What matters is that the team **can create a usable Increment** and manage dependencies:

- Ask early about security and deployment requirements.
- Maintain clear contacts and response policies.
- Do not wait until Sprint end to throw everything at an external approval gate.
- Seek ways to reduce recurring dependencies through automation, learning, or organizational improvement.

**Cross-functionality is the team's ability to create value, not a requirement that every member hold every specialist certification.**

## 13. When Multiple Scrum Teams Work on One Product

A large product may have several Scrum Teams. Under the Scrum Guide, when a large team reorganizes, teams on the **same product** must share the **Product Goal, Product Backlog, and Product Owner**.

### 13.1. Why Share One Direction?

Suppose a learning platform has two Scrum Teams:

- Team A focuses on **learning journey and progress**.
- Team B focuses on **course discovery and enrollment**.

If each team maintains an unlinked backlog and pursues conflicting objectives, the same learner data could be modified in incompatible ways.

Sharing Product Goal/Backlog/PO keeps trade-offs transparent at the **product** level. Teams still self-manage how they plan execution, while collaborating on dependencies and integration.

### 13.2. One Shared Quality Standard

If multiple Scrum Teams work on one product, they must **mutually define and comply with the same Definition of Done** for the product, in addition to meeting any minimum organizational standards.

This prevents situations where:

- Team A calls “Done” when unit tests pass.
- Team B calls “Done” only after integration and security checks.
- When combining both parts, nobody knows if the whole is releasable.

An Increment must be verified at the product level, not merely the module level.

### 13.3. Avoid Recreating Layer-Based Splits

Splitting Scrum Teams into “frontend” and “backend” is not always impossible, yet **typically increases dependencies** whenever every user experience must traverse multiple teams.

When designing multiple Scrum Teams, ask:

- Which team can build an end-to-end value slice?
- Do they share APIs, data, or release pipelines?
- Are we optimizing local specialization or overall product delivery capability?
- Can we lower dependencies via interface contracts, integration tests, standardized work, or reorganized ownership?

No single team topology fits every product. **Real agility shows in learning speed and value delivery, not department labels.**

## 14. How Does a Scrum Team Differ from Traditional Project Teams and Kanban/XP Teams?

Coordination models should not be framed as mutually exclusive “rivals.”

| Perspective | Characteristics | What Can Be Learned |
| --- | --- | --- |
| **Scrum Team** | Small, cross-functional, self-managing unit; three accountabilities and Sprints as empirical frame | Jointly pursues Product Goal/Sprint Goal and creates usable Increments |
| **Functionally split project team** | Separate specialist departments and sequential handoff mechanisms | Risk of long queues; improved through cross-functional collaboration and end-to-end ownership |
| **Kanban Method** | Method to manage/improve existing workflows with WIP limits, explicit policies, and feedback loops | Helps Scrum Teams observe wait times, work item age, throughput, and bottlenecks |
| **Extreme Programming (XP)** | Development method with engineering practices like TDD, CI, refactoring, pairing | Helps Developers build Increments that stay easy to change, verify, and release safely |
| **Lean thinking / product development** | Focuses on value, value streams, eliminating waste, and user learning | Prevents teams from closing many tasks without useful outcomes |

A Scrum Team can use **Kanban boards, WIP limits, TDD, CI, pair programming, and story mapping** whenever those practices improve its work. Scrum does not dictate one toolset for every environment.

## 15. Assessing Whether a Team Is Truly Cross-Functional and Self-Managing

Do not merely count one PO, one SM, and a handful of Developers and declare success. Observe **behaviors, value flow, and outcomes**.

### 15.1. Observation Questions Across Dimensions

| Dimension | Assessment Question | Signals to Watch |
| --- | --- | --- |
| **Shared goal** | Can members explain why the Sprint Goal matters? | When risk hits, the team adapts together to keep the goal rather than protecting individual tasks |
| **Self-management** | Can the team decide execution order and allocate work within clear limits? | Few needless personal approvals; decisions transparently recorded |
| **Cross-functionality** | Are value slices finished inside the team without long handoff chains? | Short queues across specialties; early test/UX/dev collaboration |
| **Quality** | Does the Increment meet DoD and key risks? | Few regressions, reliable integration, appropriate deployability and observability |
| **Product feedback** | Does the team gather and use feedback to adjust the backlog? | Sprint Review leads to evidence-based decisions on next steps |
| **Workflow** | How are open items, review waits, and dependency waits managed? | WIP, throughput, cycle time, and work item age are used to improve |
| **Learning and collaboration** | Can members admit gaps, critique constructively, and ask for help? | Impediments surface early; retrospectives produce verified changes |

### 15.2. Which Metrics Require Caution?

**Velocity, story points, commit counts, pull request counts, and busy hours** do not directly reflect value delivery and should not rank individuals. They can distort behavior: teams artificially split items smaller or avoid tough tasks.

If using flow data, define clearly:

- **Throughput:** number of items finished in a time period.
- **Cycle time:** time from defined start point to defined completion point.
- **WIP:** number of items currently in progress.
- **Work item age:** how long an unfinished item has been in flow.

Combine these with user outcomes, quality, release capability, and concrete dependency stories. A Scrum Team might increase throughput without helping more learners return; that is a signal to **revisit value**, not just optimize speed.

### 15.3. A Brief Reflection for the Sprint Retrospective

The team can ask itself:

1. The last time someone needed help, did they get it before the task stalled for long?
2. Were any items “done by specialty” without becoming part of an Increment?
3. Were key decisions made by the team with proper information, or did they depend on one outsider?
4. Was any quality standard deferred to hit a progress number?
5. Did Sprint Review feedback change the Product Backlog and future learning?
6. What one small change would make the team better at self-managing and cross-functional work next Sprint?

Answering with real work examples rather than vague impressions makes improvements far more effective.

## 16. A Four-Week Practical Transition Plan

A team currently organized in silos can test the steps below. This is an **illustrative example**, not a mandatory plan for every organization.

| Phase | Experiment | What to Observe |
| --- | --- | --- |
| **Week 1 — Understand current flow** | Map a need from backlog to Increment; spot queues and dependencies | Where are handoffs or decision waits? Who lacks information? |
| **Week 2 — One shared slice** | Pick a small, valuable user story; UX, dev, and test clarify AC and DoD together | Can usable software be built in a short rhythm? Who waits longest? |
| **Week 3 — Increase self-management** | Let Developers craft their own plan and prioritize finishing together; SM helps clear impediments | Does work reach Done faster with less managerial waiting? |
| **Week 4 — Inspect and adjust** | Sprint Review observes outcomes; retrospective selects 1–2 next improvements | Do quality, value, and collaboration genuinely improve? |

Pick one or two metrics and a few qualitative examples rather than building an overly heavy dashboard. More important than “holding every meeting” is **the team's ability to self-coordinate to build quality Increments and learn from feedback**.

## 17. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| “A Scrum Team must have exactly 10 people.” | The Scrum Guide says typically 10 or fewer; the aim is a small, cohesive, capable group. |
| “Cross-functional means everyone must master frontend, backend, UX, and testing.” | The **team** holds the needed skills; individual specialties remain and reinforce one another through collaboration. |
| “Developers only means programmers.” | In Scrum, Developers include everyone creating aspects of the Increment, not just coders. |
| “The Product Owner is the Developers' boss.” | The PO is accountable for value maximization and backlog; Developers are accountable for planning and creating the Increment. |
| “The Scrum Master is a project manager assigning work and tracking progress.” | The SM is a leader who serves, supporting Scrum adoption and Scrum Team effectiveness. |
| “Self-management means anyone does whatever they want.” | Self-management operates within goals, accountabilities, DoD, and mandatory policies. |
| “Just remove managers and the team becomes self-managing.” | Teams also need capability, decision rights, information, collaboration skills, and impediment-removal support. |
| “One backend team and one frontend team is optimal because everyone matches their specialty.” | Layer-based organization increases dependencies; evaluate ability to deliver end-to-end value slices. |
| “QA sits outside the Scrum Team and tests at the end of the Sprint.” | Quality verification is part of creating an Increment; Scrum requires no separate QA group. |
| “Having a Sprint Goal means every item is locked hard.” | The Sprint Goal provides shared purpose and flexibility; scope can be clarified/renegotiated with the PO as learning grows without harming the goal. |
| “Finishing all individual tasks means the Increment is Done.” | The Increment must meet the Definition of Done, be integrated, and be usable. |
| “A Scrum Team needs no outside specialists or stakeholders at all.” | Teams must collaborate and may receive support, while managing dependencies to keep delivering value. |
| “Multiple Scrum Teams on one product should each have their own Product Owner/backlog.” | For one product, the Scrum Guide requires sharing the Product Goal, Product Backlog, and Product Owner. |
| “Highest velocity proves the best cross-functional team.” | Velocity does not directly measure value or quality and must not rank teams. |

## 18. Exercises and Self-Assessment Questions

### Exercise 1 — Determine Whether a Scrum Team Is Truly Cross-Functional

A six-person team has two backend, two frontend, one UX, and one tester. Each Sprint, UX completes all designs upfront, frontend waits on backend APIs, and the tester joins only on the final day.

Answer:

1. Why does the team **have multiple specialties** yet still **not collaborate cross-functionally**?
2. Propose a vertical slice for the “resume unfinished lesson” feature.
3. Propose two collaboration changes to reduce wait times.
4. When an individual task is done yet the Increment does not meet DoD, how should the team report status?

### Exercise 2 — Pick the Right Accountability

For each question, identify the accountable role and necessary collaboration:

1. Who is accountable for ordering the Product Backlog?
2. Who sizes PBIs?
3. Who creates the Sprint Backlog?
4. Who is accountable for ensuring Scrum is understood and enacted?
5. Who collaborates to create the Sprint Goal?
6. Who is accountable for maximizing product value?
7. When an unpassed security check is found, what should the team do to protect Increment quality?

### Exercise 3 — Self-Management Within Boundaries

Suppose Developers want to skip access-control testing to meet the Sprint Goal. The PO agrees because a launch campaign is near. Distinguish:

- Decisions **open to negotiation**: scope, slicing, implementation choices.
- Decisions **not to be skipped**: security requirements, mandatory quality, and DoD.
- Transparent conversation needed to uphold product objectives without compromising user data.

### Exercise 4 — Fixing an Ineffective Sprint Planning

A Sprint Planning follows this process: the PO brings 15 PBIs, assigns a Developer's name to each PBI, and asks everyone to accept the tasks without discussing capacity or dependencies.

Redesign the meeting so that:

1. There is a clear answer to **why this Sprint is valuable**.
2. Developers can determine feasible work.
3. The entire Scrum Team crafts the Sprint Goal.
4. Risks, dependencies, and quality conditions surface early.

### Exercise 5 — Large Group Building One Product

A product has 17 developers, one Product Goal, and heavy data dependencies. Propose considerations for splitting into two Scrum Teams:

- Which teams could create relatively independent value slices?
- Which information and standards must be shared?
- Why should both teams share the Product Goal, Product Backlog, and Product Owner?
- Which split pattern must be avoided if it only increases frontend-to-backend handoffs?

### Exercise 6 — Measuring Improvement

After the team adopts pairing and WIP limits, review wait time drops, yet individual closed task counts do not rise. State:

1. Why you should not immediately conclude productivity dropped.
2. Which workflow and quality metrics should be examined.
3. Which user outcomes prove the Increment is useful.
4. What questions you would ask in the retrospective to decide whether to keep or adjust the new practices.

## 19. Core Knowledge Summary

**The Scrum Team is a small, cross-functional, self-managing unit focused on creating product value.** Under the 2020 Scrum Guide, the team is **typically 10 or fewer people**, consisting of **one Product Owner, one Scrum Master, and Developers**, with **no sub-teams or hierarchies within the Scrum Team**.

**Cross-functional** means the team holds the collective skills needed to bring a product slice to a usable state; it does not mean every member knows how to do everything. **Self-managing** means the team proactively decides who does what, when, and how within clear boundaries, goals, and quality standards—not license to abandon accountabilities or mandatory policies.

The **Product Owner** is accountable for maximizing value and effective Product Backlog management. **Developers** are accountable for creating the Increment, planning the Sprint, adhering to DoD, and adapting plans daily. The **Scrum Master** is accountable for establishing Scrum and the Scrum Team's effectiveness. The three accountabilities **complement one another within one cohesive team**, never creating a boss-assigns / employee-reports hierarchy.

When the whole team aligns around the **Product Goal, Sprint Goal, and Definition of Done**, collaborates across disciplines, gathers early feedback, and improves continuously, Scrum genuinely enables **adaptive** product development rather than merely chopping a project into short Sprints.

## References

1. [Ken Schwaber & Jeff Sutherland — The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — authoritative source on Scrum Team, Product Owner, Developers, Scrum Master, self-management, cross-functionality, artifacts, commitments, and events.
2. [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — values of interaction, collaboration, delivering useful software, and self-organizing teams.
3. [Kanban University — The Official Guide to the Kanban Method](https://kanban.university/kanban-guide/) — visualizing work, managing WIP, explicit policies, and improving flow.
4. [Agile Alliance — Extreme Programming (XP)](https://agilealliance.org/glossary/xp/) — engineering practices, continuous integration, testing, and shared knowledge for frequent change delivery.
5. [Scrum.org — What is Scrum?](https://www.scrum.org/resources/what-is-scrum) — reference material on Scrum and how its elements collaborate to create value.
