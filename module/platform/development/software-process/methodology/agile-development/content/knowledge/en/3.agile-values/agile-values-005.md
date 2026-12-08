# Properly Valuing Both Sides of Each Agile Value Pair

In the **Agile Manifesto**, all four value pairs share the exact same structure: **prioritizing what is stated on the left over what is stated on the right**, while affirming that the right side **still has value**. This is very easy to misunderstand. Agile does not demand abandoning processes, writing zero documentation, avoiding contracts, or skipping planning. Agile asks teams to think carefully about how to use those things so they serve people, working software, collaboration, and adaptability.

This lesson belongs to the **Agile Values** chapter of the **AGILE_DEVELOPMENT** module, where learners explore adaptive software development through early feedback, incremental delivery, and continuous improvement. Understanding both sides properly helps teams apply user stories, backlogs, Scrum, Kanban, XP, and workflow metrics toward value creation rather than turning methods into rituals.

## 1. Learning Objectives

After this lesson, you will be able to:

- State all four value pairs of the Agile Manifesto accurately and explain the meaning of the closing sentence shared by all four pairs.
- Point out the practical value of **both the left side and the right side** in each pair.
- Distinguish between **relative priority when making trade-offs** and **absolute elimination** of one side.
- Spot extreme decisions labeled "Agile" that increase risk, lower quality, or break coordination.
- Use a practical question framework to adjust processes, documentation, contracts, and plans based on context, feedback, and accountability.

## 2. Reading the Full Statement of the Agile Manifesto

The Agile Manifesto (2001) sets forth four priorities:

| Valued More | Still Has Value |
| --- | --- |
| **Individuals and interactions** | Processes and tools |
| **Working software** | Comprehensive documentation |
| **Customer collaboration** | Contract negotiation |
| **Responding to change** | Following a plan |

The crucial insight lies in the manifesto's closing sentence:

> That is, while there is value in the items on the right, we value the items on the left more.

This is a **choice of priority**, not a binary split between "right" and "wrong." When both sides support a goal, leverage both. When excess on the right side impedes essential outcomes on the left side, review and reduce or adjust the impediment. Conversely, never invoke the left-side values to skip mandatory obligations, safety, quality, or reliability.

### Three Layers to Distinguish

1. **Values** answer "when weighing options, what deserves greater emphasis?" The four pairs above sit at this layer.
2. **Principles** explain how to turn values into behavior—for example, delivering valuable software frequently, close collaboration, and attention to technical excellence.
3. **Practices/tools** make them concrete in the team's context: user stories, Product Backlog, Sprint Review, Kanban boards, WIP limits, automated testing, CI, API docs, release plans, and more.

No tool or ceremony guarantees a team is working by Agile values. You must look at **how the team makes decisions** and **outcomes for users**, not merely which meetings the team holds or which tools it uses.

## 3. General Principle: "Over" Does Not Mean "Instead Of"

Compare two phrasings:

- **Misconception:** "Agile values people, so processes are unnecessary."
- **Accurate understanding:** "Processes should help people coordinate effectively; if a mechanical process is blocking conversation and problem-solving, the team must revisit it."

The right side usually addresses completely legitimate needs:

| Need to Safeguard | How the Right Side Usually Helps |
| --- | --- |
| Stable coordination among many people | Processes and tools clarify status, accountability, and handoffs |
| Preserving knowledge, operations, and maintenance | Documentation records decisions, interfaces, limits, and incident recovery guides |
| Clear rights, duties, and risk limits | Contracts define legal scope, payment, security, and acceptance criteria |
| Direction for resource use and fulfilling commitments | Plans define goals, priority order, budgets, milestones, and dependencies |

Without these elements, work can become dependent on a few individuals, lose track of decisions, trigger disputes, or fail to coordinate with partners. On the other hand, **overly heavy processes, documentation written just to check boxes, rigid contracts, or unmaintained plans** can slow delivery and starve feedback.

A helpful reading is: **each item on the right should support something on the left, at a level sufficient for current risk and context**. "Sufficient" has no universal number; healthcare systems, banking systems, and experimental games require different levels of control.

~~~mermaid
flowchart TD
    A["Value creation goal and real constraints"] --> B{"Can both sides support each other?"}
    B -->|"Yes"| C["Keep right-side mechanisms<br/>that effectively help the left side"]
    B -->|"Conflict exists"| D["Identify what causes delay,<br/>waste, or missing feedback"]
    D --> E["Preserve mandatory requirements:<br/>safety, legal, quality, commitments"]
    E --> F["Adjust process/documentation/<br/>contract/plan"]
    C --> G["Inspect outcomes, gather feedback"]
    F --> G
    G --> A
~~~

The diagram illustrates **how to weigh trade-offs**, not a rigid decision algorithm. If a security obligation is mandatory, the team cannot use "delivering early" as an excuse to bypass it. The team can still find ways to test, automate, and gather feedback earlier **within mandatory requirements**.

## 4. Pair 1 — Individuals and Interactions over Processes and Tools

### What Value Does the Left Side Hold?

Software development requires building shared understanding of an evolving problem. People need to talk, surface assumptions, share knowledge, and coordinate decisions. A conversation among the right people at the right time can resolve ambiguity that dozens of ticket comments never clear up.

Example: the requirement "learners resume the lesson at their previous position" leaves unclear what happens if someone studies on mobile and then opens a laptop. Developers, product people, and testers discuss directly to agree on expected behavior, then record the necessary decision. Interaction reduces misunderstanding before code is written.

### What Value Does the Right Side Hold?

Processes and tools enable repeatable coordination, especially when teams are large, remote, onboarding new members, or needing traceability:

- Kanban boards and WIP limits show everyone where work stands and which items are blocked.
- The Product Backlog keeps priority order and items awaiting refinement transparent.
- Code review rules, CI checks, and completion criteria prevent defects from slipping through when many people edit the system.
- Brief decision notes help absent members understand why a choice was made.

**Over-indexing on the right:** a team forces six approval layers even for tiny fixes; members merely push tickets around without talking to one another; tools dictate the workflow even when reality differs.

**Over-indexing on the left:** all decisions stay verbal and unrecorded so others lack visibility; missing checkpoints let critical bugs slip through; only meeting attendees know what to do.

**Practical balance:** prioritize conversation to resolve ambiguity and complex problems, then store essential info in shared places. Use minimal yet clear processes to support accountability and quality. A distributed team may favor asynchronous written discussion over live calls in many cases; the value remains **effective human interaction**.

### Decision Scenario

A login bug is impacting many users. Normal workflow requires opening a ticket, waiting through three approval tiers, and then assigning work. The team can open an immediate coordination channel across engineering, operations, and decision-makers, trigger the pre-approved incident response procedure, log the change, and run a postmortem. Thus, **fast interaction and safe process reinforce each other**.

## 5. Pair 2 — Working Software over Comprehensive Documentation

### What Value Does the Left Side Hold?

Software produces far more reliable feedback when users or stakeholders **see and experience real behavior**. A requirement description may sound reasonable, yet only while using the feature do learners notice the "Continue Learning" button is too hard to reach or progress displays inaccurately.

"Working" does not mean a fragile demo running only on a developer's laptop. For any given product, the team must define quality standards such as testing, integrability, security, usability, and deployment readiness. In Scrum, an Increment must meet the **Definition of Done** before being considered complete. A usable Increment also does not necessarily have to be released immediately.

### What Value Does the Right Side Hold?

Documentation helps knowledge outlive conversations and supports people who do not write code directly:

| Document Type | Value When Written for Real Needs |
| --- | --- |
| User stories with acceptance criteria | Clarifies expected behavior and scope boundaries |
| Run, deployment, and recovery guides | Supports operations and incident response |
| API docs or data contracts | Enables teams to integrate accurately |
| Architecture Decision Records | Helps future maintainers understand rationale and trade-offs |
| Testing, security, and traceability records | Provides evidence when regulations, contracts, or risk levels demand it |
| User guides | Helps users actually adopt and use features |

The right level of detail depends on the audience, knowledge lifespan, and risk level. For financial services or regulated systems, certain documents and control evidence are **mandatory conditions for safe product use**, not excess baggage to discard.

**Over-indexing on the right:** the team spends weeks perfecting detailed specs for unverified assumptions without creating a single usable feature to gather feedback.

**Over-indexing on the left:** the team ships code with no deployment instructions, wrong API docs, and missing mandatory test evidence; the feature runs in demos yet cannot be operated or maintained.

**Practical balance:** write documentation to support understanding, operations, and compliance; update it alongside meaningful software changes. Consider executable examples, automated tests, and schemas to keep part of the spec close to the product, while still providing human explanations where needed.

### Decision Scenario

A team receives a request to build a "Continue Learning" feature. Two options are proposed:

1. Immediately write an 80-page specification covering every use case for a full year.
2. Clarify the goal, record acceptance criteria for the first slice, build usable software, test it, document key decisions, and gather feedback before detailing capabilities that may not be needed.

Under uncertain requirements, option 2 usually accelerates learning. However, if the application must comply with data retention or audit standards, mandatory documentation must still be produced and verified. Agile does not make every document optional.

## 6. Pair 3 — Customer Collaboration over Contract Negotiation

### What Value Does the Left Side Hold?

Product builders need to understand problems, verify solutions, and communicate when priorities shift. **Customer collaboration** includes clarifying needs, making trade-off decisions together, reviewing running software, discussing feedback, and adjusting direction.

Here, "customer" can mean the buyer, product representative, or authorized stakeholders; the team should also engage **actual end users** whenever possible. The contract signer is not always the daily user. To avoid conflict, clarify who supplies feedback, who orders the backlog, and who holds authority over scope, cost, or acceptance.

### What Value Does the Right Side Hold?

Contracts establish a trustworthy framework for partnership, especially across independent organizations. They may specify:

- Service goals or initial scope and how changes are managed.
- Budget, payment terms, liability limits, and intellectual property.
- Security, data protection, legal requirements, and quality standards.
- Acceptance methods, dispute resolution, timelines, and termination clauses.

These provisions cannot be brushed aside simply by saying "we are Agile." When contracts or legal obligations apply, every change must follow **authorized and recorded mechanisms**. Ongoing collaboration surfaces changes needing negotiation early rather than removing the need for negotiation.

**Over-indexing on the right:** the contract is treated as an immutable feature checklist; the customer sees the product only at final acceptance; communication occurs mainly during disputes or formal change requests.

**Over-indexing on the left:** parties continually add requests in casual conversations without aligning on budget, timeline, data, or acceptance criteria impact; eventually nobody knows what the official commitments are.

**Practical balance:** agree on transparent principles for goals, responsibilities, limits, quality, and change mechanisms; maintain a cadence of inspecting real outcomes and deciding together. In fixed-price contracts, teams can negotiate **priority scope within agreed bounds**, or invoke formal change procedures when exceeding limits.

### Decision Scenario

A company hires a vendor to build a course enrollment portal. After the first trial build, users ask to register via phone number rather than email only. An Agile-minded approach is to evaluate benefits, risks, and costs together; check whether features can be reordered within contractual bounds; record the agreement; and implement an appropriate slice. It does not mean the vendor must build every new request for free, or that the customer can never adjust anything.

## 7. Pair 4 — Responding to Change over Following a Plan

### What Value Does the Left Side Hold?

In complex products, initial assumptions can be wrong or quickly become outdated. User feedback, newly discovered defects, business shifts, and technical findings are inputs worth considering. **Responding to change** means deliberately updating decisions when stronger evidence appears.

Adaptability does not appear by magic: splitting the product into small Increments, reliable testing, frequent integration, modifiable design, a prioritized backlog, and short feedback loops allow teams to adjust at lower cost.

### What Value Does the Right Side Hold?

Plans help teams:

- Know the goal, projected scope, and success criteria.
- Coordinate budgets, capacity, release schedules, and cross-team dependencies.
- Proactively prepare testing, deployment, training, communications, and operational support.
- Make assumptions, risks, mandatory milestones, and review points explicit.

Planning remains important in Agile, yet plans should be **treated as forecasts and context-aware commitments**, distinguishing what is certain from what is assumed. When information changes, the team communicates impacts and updates the plan transparently. Not every proposed change is valuable or worth approving.

**Over-indexing on the right:** building a feature users no longer need just because it sits in the quarterly plan; seeing new risks without updating priority order.

**Over-indexing on the left:** constantly pivoting on the latest opinion without verifying benefits, repeatedly interrupting active work, and failing to meet any goal or key milestone.

**Practical balance:** keep goals and constraints transparent, test assumptions periodically, and refine details based on evidence. Distinguish **changing the goal** from **changing the approach to reach the goal**. In Scrum, the Sprint Goal provides focus; when new findings emerge, Developers and the Product Owner can clarify and renegotiate Sprint scope without undermining the Sprint Goal. Changes affecting external commitments must be discussed with authorized stakeholders.

### Decision Scenario

The plan schedules PDF report export right after "Continue Learning." Usage data from the initial build shows learners drop off often due to poor readability on small screens. The team and product decision-makers can prioritize improving the mobile experience next, defer the PDF report, and update forecasts. If the PDF report is a fixed-deadline legal obligation, the team must protect that deadline and find a solution fitting remaining capacity.

## 8. The Four Pairs Support Each Other in a Single Decision

Each pair should not be treated as an isolated slogan. They frequently interact simultaneously:

| Emerging Issue | Value Pair to Examine | Guiding Question for Decisions |
| --- | --- | --- |
| Requirements stay vague; parties keep interpreting differently | Individuals & interactions / Processes & tools | Who needs to talk directly? Which decisions need recording? |
| Lots of docs finished, yet no software users can try | Working software / Comprehensive documentation | What is the smallest verifiable slice? Which docs help build and operate it safely? |
| Customer appears only at final acceptance | Customer collaboration / Contract negotiation | How can early feedback be structured within contractual mechanisms? |
| Major feedback contradicts the quarterly plan | Responding to change / Following a plan | Is evidence strong enough? Who decides, and what are the switching costs and commitments? |

Thus, "valuing the left more" is **an action-guiding priority**. It never excuses neglecting quality, work management, financial discipline, or risk control. If a choice labeled "Agile" leaves users unable to use the product, teams misaligned, or commitments broken arbitrarily, the interpretation needs correcting.

## 9. End-to-End Example: Building the "Continue Learning" Feature

Suppose an e-learning platform team notices learners struggle to return to an in-progress lesson. The team includes a Product Owner, Developers, testers, a designer, and a learner support representative. The goal is to increase learner return rates, though it is not yet clear which interface works best.

### Phase A — Clarify the Problem, Choose the First Increment

The team invites product specialists and support representatives to discuss with Developers. They write a user story:

> **As** a learner mid-course, **I want** to jump back to the exact lesson and position I was studying, **so that** I can continue without searching manually.

They define acceptance criteria: the system saves progress after study actions, surfaces the right next lesson, and never exposes another account's progress data. The case where a user has not started any lesson must be handled intentionally. Decisions are captured concisely in the backlog so absent members stay aligned.

- **Pair 1:** the conversation surfaced assumptions; the backlog and acceptance criteria preserve shared understanding.
- **Pair 2:** the team did not wait to finish documentation for an entire recommendation engine; they still recorded behavior specs, data rules, and needed tests.
- **Pair 3:** the Product Owner confirms priority with customers/stakeholders; if an external contract applies, the team verifies permissible scope.
- **Pair 4:** the team holds steady on helping learners resume study, while allowing UI details to adjust as data arrives.

### Phase B — Build and Verify Real Software

The team pulls a small enough slice from the Product Backlog and implements the UI and progress-saving service. Developers write suitable tests, integrate changes frequently, and apply the agreed completion criteria. With Scrum, the Increment must satisfy the Definition of Done; with Kanban, the team can visualize and limit work in progress to curb half-finished work. XP practices like automated testing and refactoring lower the cost of pivoting.

After the trial build, learners comment that the "Continue Learning" button is hard to spot on mobile. The team records the feedback alongside usage data instead of arguing based on the initial specification. They refine the UI in the next cycle and update relevant documentation.

### Phase C — Adapt the Plan Responsibly

If raising the priority of the mobile improvement delays another planned feature, the Product Owner transparently explains the trade-off to stakeholders and updates the backlog/forecast. If the delayed feature carries a committed deadline, the team assesses dependencies, agrees on changes, or finds ways to keep the date. The team measures real outcomes like return-to-study rates and usability errors, rather than treating closed ticket counts as proof of value.

Across all three phases, all four right-side items **were actively used**: backlog tools, behavioral docs, accountability agreements, and plans. The difference is that they were designed to **support collaboration, working software, feedback, and adaptation**.

## 10. Question Framework When Balancing Both Sides

When someone says "Being Agile means dropping this step," do not jump to conclusions. Use six questions:

1. **What value needs to be created?** Who benefits, and what signal proves a better outcome?
2. **What is getting in the way?** Where are processes, docs, negotiation, or plans causing delay? Are there concrete data or examples?
3. **What need is the right side protecting?** Knowledge, safety, compliance, accountability, budget, quality, or a key dependency?
4. **What is mandatory versus flexible?** Identify legal/contractual obligations and quality standards; do not assume every rule is arbitrary.
5. **What small change can we try?** Streamline approval, automate checks, focus docs on purpose, add product reviews, trim scope, or update forecasts?
6. **How and when will we verify?** Use customer feedback, running software, defect counts, cycle times, and commitment fulfillment to decide whether to keep or adjust the experiment.

Applied examples:

| Observation | Avoid Knee-Jerk Conclusion | Reasonable Experiment |
| --- | --- | --- |
| Waiting four days for manual approval on every tiny fix | "Agile needs no approvals" | Classify by risk, automate tests, apply fast-track approval for qualifying changes |
| API documentation always drifts from the live system | "Stop writing docs altogether" | Generate schemas/API references from source code where fitting; validate docs in CI and keep usage guides |
| Customers often request changes near project end | "Customers don't know what they want" | Hold early, frequent Increment reviews; clarify decision rules; update relevant agreements |
| Sprint plan keeps getting disrupted | "Welcoming change means switching immediately" | Clarify Sprint Goal, expedite policy, capacity, priorities, and interruption costs |

Look beyond the execution speed of one isolated step. For example, removing all code reviews may cut short-term wait time yet increase post-release bugs and rework. Evaluate the **entire value stream**, quality, and ability to learn from outcomes.

## 11. Common Misconceptions

### "Valuing the left means the right has no value"

This directly contradicts the closing sentence of the Agile Manifesto. The statement explicitly declares both sides have value and sets relative priority. Completely discarding processes, documentation, contracts, or plans usually adds risk.

### "Agile opposes processes and tools"

No. Scrum defines accountabilities, events, and artifacts; Kanban defines workflow policies and WIP limits; XP prescribes highly disciplined engineering practices. The real question is **whether processes and tools actually help people collaborate and build better products**.

### "If code runs, nothing needs to be written"

Running a demo does not guarantee security, operability, testing, or legal compliance. Required documentation can be part of completion criteria and product usability. Prioritizing working software means documentation must serve real outcomes, not just check boxes.

### "Customer collaboration means fulfilling every request"

Collaboration includes explaining constraints, offering critique, discussing trade-offs, and deciding together. Not every idea is worth building; not every change fits within agreed scope. Good collaboration requires clear authority and expectations.

### "Working Agile means no planning"

Without direction, forecasts, or dependency management, coordination becomes very hard. Agile encourages right-sized planning that updates as knowledge grows, avoiding treating initial guesses as immutable truth.

### "The left side must always win in every situation"

"Valuing more" does not allow dropping mandatory obligations. Quality, legal, security, accessibility, safety, and committed obligations still apply. When genuine conflicts occur, adjust design, scope, timing, or negotiate with authorized roles; never unilaterally break constraints.

### "Reciting the right slogans makes us Agile"

What matters is behavior: whether the team willingly communicates with the right people, delivers usable Increments, gathers early feedback, makes transparent decisions, and improves continuously. Those answers must be demonstrated through practice and results.

## 12. Check Your Understanding

### Question 1

A team uses a Kanban board and a code-review checklist. A member says: "Agile prioritizes individuals and interactions, so we should delete both." How would you respond?

**Hint:** Ask how those two tools currently serve coordination and quality. Keep what helps; fix what creates friction. Left-side values do not require deleting the right side.

### Question 2

One team wrote 100 pages of design specs yet has not verified core behavior with users; another team shipped a feature with zero incident recovery capability. Where is each team off balance?

**Hint:** The first team may be over-investing in documentation before validating software; the second lacks operational readiness and essential knowledge. Both need balance between delivering working software and maintaining docs that support usage, maintenance, and safety.

### Question 3

A customer asks to add two-factor authentication, whereas the initial contract specified password login only. Should the vendor immediately say yes or no?

**Hint:** Review security benefits, mandatory obligations, cost, scope, timeline, and decision authority together; then agree and record the change per agreed mechanisms. Collaboration and contracts support each other.

### Question 4

The quarterly plan states Feature A must precede Feature B. Trial testing shows B solves a more pressing user problem, yet A carries a legal compliance deadline. What should the team do?

**Hint:** Verify data on B's value, confirm exact deadline and scope of A's obligation, evaluate capacity and slicing options. Adjust what is flexible, protect what is mandatory, and share updated forecasts transparently.

### Question 5

Which statement is most accurate?

A. "Agile picks the left side and therefore eliminates the right side."  
B. "The four value pairs show both sides matter, with the left side prioritized when weighing how to work."  
C. "Agile mandates Scrum and removes the need for contracts and plans."  
D. "Using the right tools removes the need to measure user outcomes."

**Answer:** **B**. The remaining options turn value guidance into absolute rules or confuse methods with outcomes.

## 13. Summary and Application

| If You Want To... | Value More... | And Use the Right Side To... |
| --- | --- | --- |
| Coordinate fast and cut misunderstandings | **Individuals and interactions** | Let processes and tools create transparency and maintain quality |
| Verify value early | **Working software** | Let documentation support accurate behavior, operations, maintenance, and compliance |
| Understand and meet needs responsibly | **Customer collaboration** | Let contracts clarify boundaries, duties, and change mechanisms |
| Keep the product fit as info shifts | **Responding to change** | Let plans guide direction, forecasts, coordination, and commitment management |

When putting these values into practice, teams can use **user stories and backlogs** to clarify value, **Scrum** to inspect and adapt in Sprints, **Kanban** to spot workflow bottlenecks, **XP** to build technical quality, and appropriate metrics to evaluate delivery capability. No practice replaces the central question: **are we building useful software, learning early enough, and collaborating better over time?**

Original guiding references:

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — the four value pairs and the statement affirming value on the right.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — principles on software delivery, collaboration, change, quality, and improvement.
- [The Scrum Guide](https://scrumguides.org/) — further reference on the Scrum Team, Increment, Definition of Done, and adaptation within a Sprint.

**Key takeaway:** Agile does not replace one extreme with the opposite extreme. Agile reminds teams to put people, real products, collaborative relationships, and adaptability **first**, while organizing processes, documentation, contracts, and plans **well enough to make those four priorities real**.
