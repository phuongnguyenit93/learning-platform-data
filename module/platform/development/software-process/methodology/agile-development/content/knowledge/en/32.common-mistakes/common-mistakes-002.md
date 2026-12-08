# Equating Agile with Scrum or a Set of Tools

## Learning Objectives

After this lesson, you can:

1. Distinguish **Agile** as a set of values and principles from **Scrum** as a framework, **Kanban/XP** as practices with specific focuses, and **tools** as supporting media.
2. Explain why **having Sprints, Daily Scrums, task boards, story points, or project management software** does not prove a team is creating value with an Agile mindset.
3. Recognize mistakes such as **mechanical Scrum, Scrum in name only, Scrumfall, chasing velocity, and using tools to monitor individuals**, along with their impact on feedback, quality, and adaptability.
4. State **Scrum’s accountabilities, events, artifacts, and commitments** accurately when a team genuinely chooses Scrum, rather than arbitrarily calling a status meeting a Daily Scrum.
5. Analyze how **Kanban, XP, and engineering practices** complement or replace certain coordination habits depending on work type without labeling everything Scrum.
6. Propose ways to select and test methods based on **work type, uncertainty, dependencies, risk, user feedback, and decision authority**.
7. Design signals measuring **workflow, quality, user outcomes, and learning** for improvement without turning Agile into a performance-scoring scorecard.

## 1. Mistake: “Having Scrum or Jira Means We Are Agile”

A team developing an online learning platform was told to “switch to Agile.” They rolled out work-management software, divided the project into two-week Sprints, started holding morning meetings, and assigned story points to every ticket.

After three months:

- The Product Owner still only received requirements locked at the start of the quarter; users had not tried a single genuinely usable Increment.
- UI, API, and QA groups worked separately and integrated only at Sprint end; many tickets were “Done” while features did not run.
- The Daily Scrum became a session where each person read status to a manager.
- Story points turned into a quota to hit; members avoided difficult items that risked not finishing.
- Learner feedback was logged on a separate board and never influenced the Product Backlog.

The team had the **form** of Scrum and tools, yet key decisions stayed unchanged: requirements were locked, feedback arrived late, quality was checked at the end, and risks stayed hidden.

> **Core misconception:** Confusing **method names, meetings, roles, status labels, and software features** with the ability to organize early feedback, deliver incremental value, and improve from reality.

The fix is not deleting all Sprints or throwing away tools. Ask **which behaviors help the team learn and adapt**, and which rituals merely make old ways of working look like Agile.

### Opening Question

If the organization turned off its work-management software tomorrow for one day, would the team still:

1. Know the **user/product goal** to achieve?
2. Be able to explain **which parts run and meet quality standards**, and which do not?
3. Receive and act on **reliable feedback**?
4. Coordinate to resolve **blockers and dependencies**?
5. Have the authority and ability to **adapt the plan** when learning something new?

If the answer is “no” to most questions, adding charts or automation may only mask underlying problems.

## 2. Conceptual Map: Agile, Frameworks, Practices, and Tools

Many people use **Agile, Scrum, Kanban, XP, DevOps, Jira, and Sprint** as synonyms. In reality, they operate at different conceptual levels.

| Level | Content | Key Question | Examples |
| --- | --- | --- | --- |
| **Agile values and principles** | How people, value, feedback, and adaptation are prioritized | Why do we organize work this way? | Collaborating with users, delivering working software, continuous improvement |
| **Coordination frameworks/methods** | Structure of accountabilities and coordination mechanisms | How does the team organize decisions, work, and feedback? | Scrum, Kanban Method, and other context-appropriate arrangements |
| **Technical and product practices** | Concrete behaviors supporting quality, learning, and flow | How do we build, test, integrate, and discover better? | XP, TDD, CI, pairing, refinement, slicing, user story mapping |
| **Tools** | Systems, boards, and automation supporting behaviors | Where are data, collaboration, and verification executed? | Physical boards, Jira, Trello, GitHub Issues, CI servers |
| **Real outcomes** | Evidence of value creation and adaptability | How are users and the work system improving? | Task success, Increment quality, feedback time, early defect detection |

**One tool can support many ways of working**; Jira can manage Scrum, Kanban, traditional plan-driven work, or support queues. A software name does not certify its users’ Agile mindset.

### A Thinking Diagram

~~~mermaid
flowchart TD
    A["Agile values and principles"] --> B["Decisions on collaboration and learning"]
    B --> C["Scrum if appropriate"]
    B --> D["Kanban if appropriate"]
    B --> E["Other verified coordination"]
    C --> F["Technical, product, and feedback practices"]
    D --> F
    E --> F
    F --> G["Tools and automation as needed"]
    G --> H["Evidence: value, quality, flow, learning"]
    H --> B
~~~

The arrows express **choice and feedback relationships**, not a claim that Agile officially has only three branches. Compatible practices can be combined, provided the **structure and obligations** of any claimed framework are understood.

## 3. Agile Is Values and Principles, Not a Meeting Schedule

The Agile Manifesto states four values meaning **items on the left are valued more**, without denying value in the items on the right:

| Valued More | Still Has Value |
| --- | --- |
| **Individuals and interactions** | Processes and tools |
| **Working software** | Comprehensive documentation |
| **Customer collaboration** | Contract negotiation |
| **Responding to change** | Following a plan |

### Practical Interpretation

**Individuals and interactions over processes and tools:** If a review is blocked, a direct conversation between the right people can help more than adding a “Pending Escalation” status. Mandatory access controls and audit trails must still be preserved.

**Working software over comprehensive documentation:** A demo verifying real behavior provides strong evidence of progress. Yet API contract, migration, and security documentation may remain mandatory quality components.

**Customer collaboration over contract negotiation:** Frequent feedback clarifies needs and priorities. It does not mean breaking contractual commitments or unilaterally ignoring legal obligations.

**Responding to change over following a plan:** A plan is a current hypothesis adjustable with new information. It does not mean “no planning needed” or changing goals daily without explanation.

### Checking Whether a Behavior Follows the Agile Spirit

Ask:

- Does it help uncover unknowns earlier?
- Does it increase the ability to deliver **usable software** with quality?
- Does it foster substantive dialogue with value recipients?
- Does it allow evidence-based adjustment without losing accountability?
- Does it reduce waiting times, large batches, and unnecessary dependencies?

**Agile does not mean eliminating structure.** Structure should simply help people coordinate and respond, rather than becoming an end in itself.

## 4. Agile Principles and the Error of “Performing Rituals Correctly”

The twelve Agile principles are not merely about meetings or backlog management. They can be grouped into dimensions to help learners inspect their practices:

| Dimension | Spirit of the Principle | Signs Something Is Missed |
| --- | --- | --- |
| **Value and feedback** | Satisfy users through early and continuous delivery of valuable software | A whole year measures % tasks completed with no user trials |
| **Adaptation** | Welcome changing requirements for customer advantage, even late | Backlog frozen just because “the quarterly plan is set” |
| **Working software** | Deliver frequently, using actual operation as evidence | Green slides, unintegrated code, short of DoD |
| **Collaboration** | Business and developers work together continuously | Requirements pass through layers without dialogue |
| **People and trust** | Build supportive environments and trust motivated individuals | Doers merely receive task-by-task orders |
| **Effective communication** | Prefer direct conversation when helpful | Every question needs a long form even when decision-makers sit nearby |
| **Measuring progress** | Working software is a primary measure | Story points treated as user value |
| **Sustainable pace** | Maintain a pace sustainable indefinitely | Every Sprint requires overtime to hit velocity |
| **Technical excellence** | Attention to technical excellence and good design enables agility | Dropping CI/tests and calling it flexibility |
| **Simplicity** | Maximize the amount of work not done | Building every feature “just in case later” |
| **Self-organization** | Teams participate in deciding how work gets done | Manager assigns every work hour in Daily Scrum |
| **Regular reflection** | Periodically reflect and tune behavior | Retrospectives happen but actions are never tried |

Do not turn this table into an audit checkbox for “are we Agile yet?” It is meant to help teams **examine the link between activities and purpose**.

### An Important Test

If a ritual is kept solely because **“Scrum says we have to,”** ask what that event’s real purpose is within the framework. If an intentional session fails its goal, improve **how it is used** rather than concluding the method is wrong or discarding structure without investigation.

## 5. Scrum Is a Specific Framework, Not All of Agile

**Scrum** is a lightweight framework helping people, teams, and organizations generate value through adaptive solutions for complex problems. Scrum is grounded in empiricism and lean thinking; its structure comprises **accountabilities, events, artifacts, and commitments**.

### Elements of Scrum

| Group | Core Elements | Meaning to Preserve |
| --- | --- | --- |
| **Accountabilities** | Product Owner, Scrum Master, Developers | Clear authority and responsibility; a Scrum Team has no internal sub-teams or hierarchies |
| **Events** | Sprint, Sprint Planning, Daily Scrum, Sprint Review, Sprint Retrospective | Purpose-driven mechanisms for transparency, inspection, and adaptation |
| **Artifacts** | Product Backlog, Sprint Backlog, Increment | Make inspected work objects transparent |
| **Commitments** | Product Goal, Sprint Goal, Definition of Done | Long-term direction, Sprint objective, Increment quality |

### Why “Having Sprints” Is Not Enough

A Sprint is **the container for Scrum events and work creating a purposeful Increment**. A management unit can use “two-week batches” to group tasks without a Product Goal, Sprint Goal, Increment, or feedback; that **does not prove proper Scrum or effective Agile**.

### Two Truths to Hold Together

1. **Scrum is not all of Agile:** Teams can use Kanban, XP, or other adaptive approaches without using Scrum.
2. **If claiming to use Scrum, do not arbitrarily strip core parts and still call it complete Scrum:** Scrum’s parts reinforce one another. Arbitrarily changing or dropping parts hides problems and breaks empiricism.

Not every team has to pick Scrum. Yet **choosing Scrum means understanding and operating Scrum**, rather than renaming old meetings.

## 6. Do Not Turn Scrum Accountabilities into Reporting Titles

### The Product Owner Is Not Just a Ticket Clerk

The Product Owner is accountable for maximizing product value and effective Product Backlog management. This person needs ability to clarify product direction, ordering, goals, and collaborate with stakeholders.

**Misconception:** “The Product Owner enters management’s requests into Jira; priority belongs to some unknown committee.”

**Consequence:** The backlog becomes an order queue; new feedback cannot alter decisions; accountability for value disappears.

### The Scrum Master Is Not a Secretary, Process Cop, or Renamed Project Manager

The Scrum Master is accountable for the Scrum Team’s effectiveness and establishing Scrum as defined in the Scrum Guide. They serve the Scrum Team, Product Owner, and organization in improving Scrum capability.

**Misconception:** “The Scrum Master reads everyone’s tickets, pushes story-point updates, and reports who didn’t do enough.”

**Consequence:** The Daily Scrum turns into an interrogation; blockers and risks stop being shared honestly.

### Developers Are Not Passive Recipients of Line-by-Line Orders

Developers are accountable for planning work in the Sprint, instilling quality via the Definition of Done, adapting their plan toward the Sprint Goal, and holding each other accountable as professionals.

**Misconception:** “Managers must specify who codes what and for how long; Developers just execute.”

**Consequence:** The team struggles to self-adjust when dependencies, bugs, or new discoveries emerge.

### An Example Behavioral Shift

Instead of:

> “Manager splits tickets, Scrum Master asks % complete, Product Owner signs off at Sprint end.”

Aim for:

> “Product Owner states goals and value ordering; Developers co-create the plan and coordinate to build a DoD-compliant Increment; Scrum Master helps surface impediments to Scrum effectiveness.”

This is a shift in **accountability and decision rights**, not merely job titles.

## 7. Do Not Turn Scrum Events into Status Meetings

| Event | Core Purpose | Common Misuse |
| --- | --- | --- |
| **Sprint Planning** | Define why the Sprint is valuable, what can be Done, and how; form Sprint Goal | Manager pre-assigns all tasks and demands point commitments regardless of uncertainty |
| **Daily Scrum** | Developers inspect progress toward Sprint Goal and adapt Sprint Backlog | Everyone reports yesterday/today/blockers to a boss without changing the plan |
| **Sprint Review** | Inspect Sprint outcome with stakeholders, adapt product direction | Slide demo for “sign-off” without feedback or a working Increment |
| **Sprint Retrospective** | Plan ways to increase quality and effectiveness | Everyone complains; old actions are never revisited |
| **Sprint** | Value-creation cadence containing work and events | Splitting projects into “Analysis Sprint,” “Coding Sprint,” “Testing Sprint,” integrating at the end |

The **Daily Scrum** is a 15-minute event for Developers. Asking “What did I do yesterday?” may help in some contexts, but it is **neither the goal nor a mandatory reporting template** of the Daily Scrum.

### Sprint Review Is Not an Approval Gate to Call Software Done

An Increment meeting the **Definition of Done** can be delivered before the Sprint Review; the Review is an opportunity to inspect and adapt, not necessarily the release-permission moment. Organizational release rules may exist separately and must be followed, yet nobody should claim **“Scrum forbids releasing until after Review.”**

### A Value-Focused Daily Scrum

Example Sprint Goal: “Learners open the right most-recent lesson they still have access to.”

- Which story threatens the Sprint Goal because API/tests are not passing?
- Can we prioritize reviewing or integrating started items before opening new ones?
- What new facts did we learn about authorization or retry behavior?
- Does the Sprint Backlog need adjusting to produce a usable Increment?

Not everyone needs to read a scripted report if it does not help move closer to the Sprint Goal.

## 8. Do Not Misunderstand Product Backlog, Sprint Backlog, and Increment

The **Product Backlog** is not simply a dump of tickets from every department. It is an emergent, ordered list of what is needed to improve the product, anchored by the **Product Goal**.

The **Sprint Backlog** is not merely tickets frozen at Sprint start. It consists of the **Sprint Goal**, selected Product Backlog Items, and an actionable plan adaptable during the Sprint.

An **Increment** is not the sum of tasks or commits. An Increment is a concrete stepping stone toward the Product Goal that is usable, verified, and meets the **Definition of Done**.

### Example

Three closed tickets:

- “Resume Learning button UI” — runs only on mock data.
- “Progress API” — lacks real permission checks.
- “Session cache” — does not handle stale responses from prior accounts.

These may represent technical work progressing, yet **no product slice qualifies as a completed Increment** if usability conditions and DoD are unmet.

### Avoid the KPI “Many Done Tickets = High Value”

A Sprint closing 40 small tasks with nothing usable may yield less value than a Sprint closing 5 PBIs delivering one key user-validated improvement. **Item count does not replace impact and quality.**

## 9. Kanban Is Not Just a Three-Column Board

Many people think:

> “We use Kanban because we have To Do, Doing, Done.”

A visual board is a helpful start, yet **insufficient to genuinely manage workflow**. Kanban encourages making workflow transparent, managing WIP, making policies explicit, managing flow, feedback loops, and incremental improvement.

### Key Kanban Questions

- Which items count as **work in progress** when started, and when are they counted Done?
- Does the Review column reflect active work or a hidden queue?
- Where are WIP limits placed, and what does the team do **when hitting a limit**?
- Which items are aging or blocked and need help finishing?
- What do throughput and cycle time distributions actually show?
- Do routine work and urgent incidents have different policies?
- Is there a regular cadence to inspect data and test improvements?

### Same Board, Two Behaviors

| “Board-Only” Kanban | Flow-Focused Kanban |
| --- | --- |
| Everyone pulls new work whenever free | Consider WIP and prioritize finishing before starting more |
| Old items sit in Review unasked | Aging WIP and blockers are visible; team actively clears them |
| Columns mirror department silos | Workflow reflects actual flow and transition policies |
| Count tickets per individual | Measure system flow: WIP, throughput, cycle time, work item age |
| Change column colors when issues arise | Test policy changes, inspect impact and guardrails |

### Kanban Does Not Automatically Replace Scrum

A Scrum Team can use Kanban practices to improve flow **while keeping the Scrum framework**, including accountabilities, events, artifacts, and commitments. Another team may choose a **flow-first** approach without Sprints. Both cases should be named accurately to avoid false expectations.

## 10. XP Is Not a Sprint-Management Plugin

**Extreme Programming (XP)** emphasizes software engineering practices that yield early technical feedback and sustainable quality of change.

Commonly cited practices:

| Practice | Problem It Can Address | What Not to Misunderstand |
| --- | --- | --- |
| **Test-Driven Development (TDD)** | Logic bugs caught late, poor testability | Writing a few unit tests after code does not prove TDD |
| **Pair programming** | Slow feedback, siloed knowledge, hard modules | Does not require sitting side-by-side every hour to be “Agile” |
| **Continuous Integration** | Integration errors surface late, long-lived branches | A green build does not replace behavioral and contract tests |
| **Refactoring** | Hard-to-change design, duplication, technical debt | Not arbitrary restructuring without test protection |
| **Simple design** | Building unneeded complexity, hard to grasp or modify | Does not mean skipping existing quality requirements |
| **Small releases/feedback** | Waiting too long to learn if changes help | Small releases must still meet quality and access controls |
| **Collective ownership / shared code understanding** | One individual becomes a single bottleneck | Does not mean anyone edits production uncontrollably |

XP is not just “writing code faster.” Good engineering makes changing course from feedback **lower-risk with less rework**. A team with clean Sprints but unreliable tests may still struggle to adapt.

### Can Scrum and XP Be Combined?

Yes. Scrum structures empiricism around **value, accountabilities, and Increments**; XP practices help Developers **integrate and meet DoD**. Using XP is not mandatory to be called Agile; nor should necessary engineering be skipped because “we only do Scrum.”

## 11. Lean, DevOps, and Other Method Labels

Other ways of thinking and working can support Agile, yet should not all be lumped into interchangeable labels:

| Concept | Typical Focus | Relationship to Agile |
| --- | --- | --- |
| **Lean** | Value creation, waste reduction, system and flow improvement | Many ideas reinforce Agile/Scrum/Kanban |
| **DevOps** | Dev–Ops collaboration, delivery automation, reliability, production feedback | Supports safer value delivery; not merely CI/CD tools |
| **Product discovery** | Understanding user problems, validating value hypotheses | Complements delivery; not synonymous with running Sprints |
| **Agile coaching** | Helping organizations observe systems and build practice capability | Not renaming roles or forcing a board template |
| **Traditional project management** | Can fit low-uncertainty scopes/conditions and concrete commitments | Not a “moral enemy”; choose governance suited to context |

Do not claim **“DevOps = Agile”** merely because a deploy pipeline exists. If dev and ops still blame each other, a pipeline will not fix coordination boundaries on its own.

## 12. Tools Only Have Value When Raising Collaboration and Learning

Tools can support well:

- Displaying the Product Backlog, Sprint Backlog, or flow board.
- Storing discussions, acceptance criteria, and links to tests/PRs.
- Surfacing aging items, blockers, WIP, cycle time, and integration status.
- Connecting user feedback to prioritization decisions.
- Automating checks, quality evidence, and release info.

Yet they can also create an **illusion of good management** when fields and charts hide the fact that a team is not making decisions.

### Before Adding Another Required Field

Ask:

1. Who actually uses this information to make a **decision**?
2. When must it be updated, and to what accuracy?
3. Can data be pulled from existing sources instead of manual re-entry?
4. Will filling this field push teams to hide blockers or fake status transitions?
5. Is unnecessary personal data or technical secrets being collected?
6. If we removed this field, which decision would suffer?

### A Paper Board Can Still Support Agile

A small team using a physical board, a clear Product Goal, frequent user dialogue, DoD-compliant software delivery, WIP limits, and evidence-based improvement can **respond better** than an organization with dozens of dashboards that fails to ship an Increment.

That does not make digital tools bad; only that **tools must serve behavior**, not define behavior.

## 13. Mistake: Confusing Tool Workflows with How Work Actually Moves Through the System

A board may display:

~~~text
To Do -> In Progress -> Done
~~~

While work actually moves through:

~~~text
Idea
  -> Waiting for requirement clarification
  -> Developing UI
  -> Waiting for another team's API
  -> Code review
  -> Waiting for test environment
  -> Fixing integration bugs
  -> Verifying permissions and data
  -> Integrated meeting Definition of Done
  -> Release decision per policy
~~~

If all waits are collapsed into a single **In Progress** state, dashboards fail to show why cycle time rises. If managers demand flipping status to Done as soon as code merges, metrics look **prettier while losing true signal**.

### How to Fix

- Map the workflow **from a real item** instead of starting from a software template.
- Clearly define **start point, finish point, and state-transition policies**.
- Make impactful queues visible, even without creating columns for every micro-step.
- Record blockers with causes and duration under policy; never use blocked status for blame.
- Tie Done to **real quality conditions**, not just when one person finishes coding their part.
- Inspect WIP, work item age, cycle time, and throughput in one coherent frame.

### When Is Changing Tools Needed?

Only when the current tool **genuinely cannot support coordination or verification needs** and benefits outweigh switching costs. Never start by buying a new tool when the problem lies in priority authority, work slicing, or unagreed API contracts.

## 14. Mistake: “Scrum Without Any of the Hard Parts”

Some organizations say they use Scrum while:

- The Product Owner lacks authority to order the Product Backlog.
- Sprints lack a Sprint Goal, functioning only as a ticket list to finish.
- No DoD-compliant Increment exists before project end.
- No genuine Sprint Review occurs with stakeholders.
- Retrospectives are skipped for “lack of time.”
- Developers cannot adapt their plan; every change waits for manager reassignment.

This is not merely “imprecise terminology.” **Core empirical mechanisms are lost**: transparent objects to inspect, shared goals, decision accountability, feedback, and adaptation.

### Two Responsible Paths

**Path A – Actually practice Scrum:** Clarify why Scrum was chosen; restore accountabilities, events, artifacts, commitments, and DoD; build coordination/engineering capability so an Increment emerges each Sprint.

**Path B – Choose a better-fitting coordination approach:** If work consists mostly of continuous arrivals, rapidly shifting urgent incidents, and difficulty forming Sprint Goals, consider a **flow-first** Kanban approach or another context-evaluated model.

**Not every way of working needs to be called Scrum.** Nor should teams drop parts of Scrum and cite remaining struggles as proof “Scrum doesn’t work” when the framework was never fully operated.

### “ScrumBut” as an Investigation Signal

“We use Scrum, but we can’t do X because of Y” is an invitation to ask:

1. Is X an official part of Scrum?
2. Is Y a **real constraint, an assumption, or an organizational habit**?
3. Can the barrier be addressed while still meeting the framework’s intent?
4. If X cannot be done responsibly, should the team **switch models** instead of keeping the label?

Do not use “ScrumBut” as a derogatory label for other teams. Regulatory, dependency, and operational contexts can impose real limits needing resolution.

## 15. Mistake: Scrumfall – Mini-Waterfall Inside Sprints

**Scrumfall** is an informal term for organizations running Sprints while still operating internally or across Sprints in large sequential phases:

~~~text
Sprint 1: Analyze all requirements
Sprint 2: Design entire system
Sprint 3: Code UI
Sprint 4: Code Backend
Sprint 5: Integration testing
Sprint 6: Bug fixing and handover
~~~

A project may have discovery, design, or integration tasks with dependency order. The mistake is **producing usable software only very late while counting earlier Sprints as delivering Increments**.

### Why Is This Dangerous?

- User needs are validated only after heavy spend.
- API/data assumptions are not jointly verified early.
- Rework balloons when layers finally meet.
- Task “completion” rates hide the rate of usable software.
- Practitioners struggle to adapt plans because dependencies surface right before deadlines.

### Designing Early Integrated Slices

For “Resume Learning,” an initial slice might include:

1. A logged-in user opens **one valid lesson** of their own.
2. UI calls an API with a confirmed contract.
3. API checks permissions using the authoritative identity source.
4. Data is read under consistent business rules.
5. Relevant quality checks pass; Increment meets DoD.

Capabilities like second-accurate video sync, next-lesson recommendations, or offline mode can be considered in later slices if justified by value. **Smaller slices never mean skipping permission checks or corrupting data.**

### One Note

Not every item must independently yield full user value—for instance, a discovery spike yielding knowledge. Yet when a Scrum Team declares a Product Backlog Item Done and part of an Increment, **DoD conditions must be met**.

## 16. Mistake: Agile Only Means “Go Fast” and “Plan Little”

Many organizations start transitions expecting:

> “After adopting Scrum, every developer must finish more tickets each week.”

This expectation confuses **local activity speed** with the ability to **deliver stable value**. A team can write code fast while spending weeks fixing integration bugs, working overtime, waiting on approvals, or fighting prolonged production incidents.

### Three Crucial Distinctions

| Easily Confused | What to Inspect in Reality |
| --- | --- |
| **Busy time** – everyone always occupied | **Flow** – does work move steadily to Done? |
| **Output** – number of tasks/features built | **Outcome** – do users solve their problems? |
| **Single-period speed** – closing many items | **Sustainable delivery** – can quality and pace be maintained? |

### Planning in Agile

Agile does not ban long-term plans. Teams can maintain:

- A **Product Goal** or longer-term outcome direction.
- A **Backlog ordered** by value, risk, and current knowledge.
- **Rolling-wave planning**: detailing near-term work while keeping distant work open under high uncertainty.
- A **Sprint Goal** if using Scrum, keeping a focused Sprint direction.
- **Forecasts** grounded in flow data or real capacity, stating assumptions and uncertainty explicitly.

The difference is that plans are **inspected and adapted through feedback**, never treated as immutable truth.

### The Cost of “False Speed”

If a team skips tests to finish three extra stories and then spends two Sprints fixing production defects, early metrics may look good while total time-to-value grows. Therefore, measure **quality and rework alongside speed**.

## 17. Mistake: Story Points and Velocity Measure Individual Productivity

**Story points** are typically a relative estimation unit some teams use to discuss size, complexity, uncertainty, or effort under internal conventions. **Scrum does not require story points.**

**Velocity** is typically calculated by a team as the sum of estimates of completed items in a Sprint. It can help **internal forecasting under suitable conditions**, yet is neither a measure of value nor individual performance.

### Clarifying Example

| Sprint | Story Points Completed | Other Signals |
| --- | ---: | --- |
| A | 30 | One user flow met DoD; several API bugs caught early |
| B | 42 | Smaller tasks, some re-estimated upward; production defects rose |
| C | 26 | Team resolved a major dependency and stabilized CI |

From this table alone, you cannot conclude **B is better than A and C**. The team may have shifted scoring, work types, item sizes, risk, or incident load.

### Distortions When Pressured to Raise Velocity

- Inflating story point estimates to “hit targets.”
- Splitting tickets into valueless fragments to raise Done counts.
- Picking easy work while avoiding refactoring, security, or hard bugs.
- Closing items at code-complete before meeting Definition of Done.
- Skipping help with another team’s reviews because it doesn’t “earn my points.”

### Using Estimation Responsibly

- State the **purpose of estimating**: forecasting, slicing, surfacing uncertainty, or prioritizing.
- Let doers discuss together; avoid enforcing a fixed point-to-hours conversion table as truth.
- Use historical data from the **same team under comparable conditions** when forecasting.
- Never turn points into reward/punishment KPIs or inter-team leaderboards.
- Combine throughput, cycle time, quality, and user outcomes when they genuinely aid decisions.

If a team needs no story points to make decisions, **that does not make it less Agile**. Some teams forecast better using throughput or work-item size/class.

## 18. Mistake: Every Team Must Use the Exact Same Framework

Three teams on the same online learning platform have very different work:

| Team | Characteristics | Risk of Forcing One Approach | Options to Consider |
| --- | --- | --- | --- |
| **Product feature team** | Needs to create Increments, partner with PO, explore priorities | Sprints become task buckets with no user feedback | Complete Scrum if fitting; add Kanban/XP |
| **Operations & incident team** | Continuous arrivals, urgent incidents needing immediate response | Sprint Goals constantly broken by incidents or incidents delayed | Flow-first Kanban with expedite policies and service quality |
| **Partner integration team** | Heavy contract dependencies and external decisions | Only local Done reported; API errors pile up at Sprint end | Contract tests, frequent integration, blocked visibility, context-fit coordination |

**There is no automatic answer from a team’s name.** An ops team can still practice Scrum if it has a product/goal and suitable conditions; a feature team can also use Kanban. What matters is **whether the way of working helps the team fulfill accountabilities and deliver value more safely**.

### What Should Be Consistent Across the Organization

- Data protection and access control.
- Shared product-level quality/DoD standards where applicable.
- Cross-system contracts, compatibility rules, and decision rights.
- Applicable legal, operational, and contractual obligations.
- Transparent dependency and feedback practices across multiple teams.

### What Can Be Tailored

- Using Sprints vs. flow-first where conditions allow.
- WIP limits, flow review cadence, story slicing, and estimation techniques.
- Board tools, status update habits, and pairing formats.
- Internal reports needed to support decisions.

Respecting context **does not mean each team drops shared controls arbitrarily**. Autonomy operates within **confirmed guardrails**.

## 19. Case Study A: “We Have Scrum, Why Are We Still Not Producing Increments?”

### 19.1. Context

A Scrum Team builds the “Resume Learning” feature. They hold two-week Sprints, Planning, Daily, Review, and Retrospective. Yet three specialist subgroups work sequentially: UI builds mocks, API develops separately, and testers receive a build only on the final day.

**Hypothetical data after three Sprints:**

| Sprint | Technical Tasks Closed | PBIs Actually Meeting DoD | Useful User Feedback |
| --- | ---: | ---: | --- |
| 1 | 23 | 0 | No usable flow to try |
| 2 | 31 | 1 | Limited feedback from internal demo |
| 3 | 27 | 1 | One task test with learners |

Looking at task count, Sprint 2 appears “most productive.” Yet the team still fails to deliver multiple usable slices.

### 19.2. Diagnosis

- Sprint Planning focuses on “how many tickets each person takes,” with little shared Sprint Goal.
- PBIs are split into UI/API/test silos, lacking end-to-end product behavior.
- DoD is checked only when every subgroup reports done.
- Stakeholders see demos late; feedback fails to reorder the backlog early.
- Dashboards count code merge as Done, hiding items short of quality standards.

### 19.3. Changes to Try

1. Product Owner and Developers clarify a **user-behavior** Sprint Goal.
2. Slice one UI–API–permission flow verifiable within the Sprint.
3. Align on AC and DoD, including relevant permission/integration checks.
4. Write contract tests early and integrate small changes during the Sprint.
5. Use the Daily Scrum to clear dependencies and finish slices first.
6. Let users or appropriate representatives test DoD-compliant Increments, feeding findings into the Product Backlog.

### 19.4. Grounded Evaluation

After several Sprints, inspect **PBIs truly Done, cycle time, rework, critical defects, test reliability, and user feedback**. Do not declare victory just because ticket count rose or meetings got shorter.

If the reorganization coincided with adding headcount or a partner fixing an API, note **confounding factors** instead of attributing everything to a “textbook Scrum ritual.”

## 20. Case Study B: “A Pretty Kanban Board That Fails to Reduce Waiting”

### 20.1. Context

An API integration support team uses columns To Do, Doing, Review, Done. The team pulls new work into Doing whenever someone is free; older items wait on contract approvers and environments. They report “Kanban works because all tickets stay updated.”

### 20.2. Illustrative Metrics

One snapshot shows four open items:

| Item | Work Item Age | Status | Recorded Blocked Duration | Signal |
| --- | ---: | --- | ---: | --- |
| A | 12 days | Waiting on API contract | 6 days | Decision dependency |
| B | 9 days | Review | 2 days | Reviewer overload or oversized PR |
| C | 4 days | Doing | 0 days | Check whether progressing steadily |
| D | 2 days | Doing | 0 days | Newly started |

**Age** is elapsed time from start point to snapshot for an item not yet Done. **Blocked duration** only tracks actual blocked periods under recording policy, not all routine queue waiting.

### 20.3. Improvements to Try

- Clarify when items start, finish (Done), and which wait states must be visible.
- Set experimental WIP limits grounded in reality rather than copying a universal number.
- When Review is full, prioritize swarming/reviewing before pulling new work.
- Record blocker cause, decision owner, and review milestone.
- Separate urgent work from routine work under responsible policies.
- Track aging WIP, throughput/cycle time, and quality to assess impact.

### 20.4. Lesson

**A Kanban board does not manage flow by itself.** Changing **how the team prioritizes, lowers WIP, resolves dependencies, and inspects results** is what creates improvement.

## 21. Case Study C: “Switched Tools Three Times and Still Slow”

### 21.1. Context

A team moved from spreadsheets to task-management software, then to another tool featuring velocity charts and automation. After each switch, leadership hoped for an “Agile process.” Yet:

- User needs still arrived in long documents nobody clarified.
- Another team’s API still waited on a single responder.
- Integration tests still ran only after end-of-Sprint merges.
- Coordinators only asked how many tasks closed without addressing dependencies.
- Retrospectives listed many actions with no owners or review dates.

### 21.2. Mechanism Diagnosis

The issue is not missing software features. Key queues stem from **decision authority, work slicing, missing integration tests, and broken learning loops**.

### 21.3. Improvements to Try Before Buying Another Tool

1. Take three recent items and reconstruct a **timeline from request to Done**.
2. Classify active work time, API waiting, review waiting, rework, and testing.
3. Identify who holds authority to lock contracts and who backs up absent specialists.
4. Pick one small slice, write AC, and test risks early.
5. Inspect unfinished items rather than only Done reports.
6. Improve workflows and policies inside the current tool before deciding to switch.

### 21.4. When Is a New Tool Worth Considering?

When evidence proves the current tool **truly cannot provide needed capabilities**—such as multi-version contract management, policy traceability, or data protection—and real benefits outweigh learning/switching costs.

There is no need to reject tools. Simply **avoid delegating thinking and decision-making to software**.

## 22. Scrum Can Combine Kanban and XP Without Becoming “Framework Soup”

A Scrum Team can:

- Uphold **Sprints, Scrum accountabilities, Product Goal, Sprint Goal, Product Backlog, Sprint Backlog, Increment, and DoD**.
- Use **Kanban visualization, WIP limits, work item age, and cycle time** to see flow and help finish PBIs.
- Use **TDD, CI, refactoring, pairing, or contract tests** to raise capability for quality Increments.
- Use **product discovery, prototypes, and user feedback** to validate value hypotheses.

### An Accurate Framing

> “We use Scrum for accountabilities and product inspect-and-adapt cadence; we apply Kanban practices to improve flow; we use several XP practices to strengthen technical quality.”

This is much clearer than:

> “We do ScrumbanXPDevOps, so every method is fully adopted.”

### Principles for Combining Practices

1. State the **problem to solve** before picking a practice.
2. Stay **consistent** with the claimed framework.
3. Never duplicate events just because you borrowed from another method.
4. Avoid conflicting metrics—for instance, rewarding new task starts while limiting WIP.
5. Inspect impact on **DoD, quality, feedback, and sustainability**.

More frameworks do not automatically mean better results. **Fewer practices that work and are understood** usually outperform a massive glossary.

## 23. Context-Based Criteria for Choosing How to Work

Do not ask “Scrum or Kanban, which is better?” like a contest. Ask about **the team’s problems and conditions**.

### Seven Evaluation Dimensions

| Dimension | Question to Ask | Design Implication |
| --- | --- | --- |
| **Work type** | Goal-driven product development or continuous arrival requests? | Sprint cadence or flow-first may fit differently |
| **Uncertainty** | Are value/solutions known or needing heavy discovery? | Needs rapid feedback, slicing, spikes, or discovery |
| **Urgency** | Are there incidents that cannot wait? | Clear expedite policies and response authority |
| **Dependencies** | Can the team integrate independently or wait on many parties? | Contracts, coordination, blocked visibility, review capacity |
| **Quality** | Data/operational risk level and test availability? | DoD/quality policy, CI, XP practices |
| **Value recipients** | Who can provide frequent feedback? | Sprint Review, demos, usability tests, or service feedback |
| **Decision rights** | Who orders work, adjusts scope, and handles risk? | Avoid adopting frameworks before granting necessary accountability |

### Conditional Discussion Matrix

| Observation | Approach to Consider | What to Avoid |
| --- | --- | --- |
| Complex product with a Product Goal and cadence-based outcome inspection | Full Scrum if accountabilities and Increments can operate | Using Sprints to hold large non-DoD phases |
| Continuous support demand with urgency-driven priority shifts | Flow-first Kanban with service policies | Delaying incidents just to preserve a Sprint plan |
| Low quality, integration bugs, heavy rework | Risk-based TDD/CI/contract tests, pairing, refactoring | Buying a new dashboard before fixing technical feedback |
| Large backlog with unclear user needs | Product discovery, user story mapping, hypotheses, experiments | Estimating every ticket instead of validating demand |
| Multiple teams blocked on API contracts | Dependency management, small contracts, frequent integration | Adding status boards with no decision authority |

These directions can be blended; final choices must respect **legal, quality, and product obligations**.

## 24. A Diagnostic Process Before Changing Frameworks or Tools

Before buying software or renaming teams, run a short diagnostic cycle.

### Step 1 – Define a Meaningful Problem

Insufficiently clear: “The team isn’t Agile.”

Testable: “API-related stories wait days for review and leave no usable Increment by Sprint end.”

### Step 2 – Clarify Users, Value, and Quality

Who needs the outcome? What conditions qualify software as usable? Which DoD or quality policies apply?

### Step 3 – Inspect Three Real Items, Not Just Aggregate Charts

For each item, trace from request to Done/snapshot:

- When did it start?
- Which states did it pass, waiting on whom and why?
- Was there rework, and why?
- When did testing/feedback occur?
- Who had authority to reprioritize or resolve dependencies?

### Step 4 – Form Mechanism Hypotheses

For instance, “Long review waits may stem from huge PRs, lack of backup reviewers, or excessive WIP,” rather than stopping at “the team lacks discipline.”

### Step 5 – Test One Small Change

Try smaller PRs, WIP limits, cross-reviews, clearer AC, contract tests, or early user previews of Increments.

### Step 6 – Protect Guardrails

Do not lower DoD, skip permission tests, force overtime, or hide aging items to make dashboards pretty. Uphold organizational rights and obligations.

### Step 7 – Measure and Reflect

Inspect flow, quality, outcomes, and team feedback; check confounding changes. Keep, adjust, or drop hypotheses based on evidence.

### Cycle Diagram

~~~mermaid
flowchart TD
    A["Real product/team problem"] --> B["Evidence from items and users"]
    B --> C["Hypotheses on systemic causes"]
    C --> D["Choose fitting practice/framework"]
    D --> E["Test small and protect DoD"]
    E --> F["Observe flow + quality + outcome"]
    F --> G{"Signal helpful and safe?"}
    G -- "Yes" --> H["Keep/adjust, share applicability conditions"]
    G -- "No" --> I["Revise hypothesis or stop trial"]
    H --> A
    I --> A
~~~

## 25. How Do You Measure Whether “Agile Is Working”?

There is no **universal Agile score** proving one team outperforms another. Signals should help teams make decisions about **value delivery, feedback, quality, and sustainable pace**.

### A Balanced Measurement Table

| Dimension | Reference Signals | Helps Answer | Limitations |
| --- | --- | --- | --- |
| **User value** | Task success, feature usage, qualitative feedback | Does the Increment solve real needs? | Bad event tracking or biased user samples |
| **Working software** | Increments/PBIs meeting DoD, user behavioral checks | Are changes usable or merely code-complete? | Counts miss item size and impact |
| **Workflow** | Throughput, cycle time, WIP, work item age | Does work reach Done steadily? | Depends on start/finish rules and item types |
| **Waiting time** | Blocked time, aging WIP, Review/Test duration | Where is the system bottlenecked? | Not all waits get flagged blocked |
| **Rework/quality** | Defect rework, reopens, production bugs, test stability | Are errors caught early and shipped safely? | More early bugs found can reflect better testing |
| **Feedback & learning** | Time from hypothesis to validation, experiment results | Is the team learning and adapting decisions? | Workshop or demo counts do not prove learning |
| **Sustainability** | Overtime, recurring incidents, single-specialist dependency | Is the approach maintainable long term? | Surveys and data require privacy protection |

### Example Calculating Cycle Time and Throughput

Suppose five similar items finished in an observation window, with cycle times in calendar days:

~~~text
3, 4, 5, 8, 12 days
~~~

- **Window throughput:** 5 Done items, not “5 items/day.”
- **Median cycle time:** 5 days.
- **Mean cycle time:** (3 + 4 + 5 + 8 + 12) / 5 = 6.4 days.
- **Observed range:** 3 to 12 days.

If three open items currently have ages 2, 9, and 14 days, **do not fold those ages into the completed cycle-time sample as if finished**. However, the 14-day open item is vital for immediate risk investigation.

**A sample of five items is too small for reliable forecasting.** Use an adequate window, item types, active work count, and workflow stability checks.

### Do Not Turn Metrics Into Ends in Themselves

Rewarding throughput can lead teams to split tickets smaller without adding value. Rewarding short cycle time can lead teams to pause clocks while blocked. Rewarding velocity can inflate point estimates.

Hence, **keep measurement definitions consistent, audit data, and watch multiple guardrails together** rather than judging “Agile maturity” by one KPI.

## 26. A Four-Week Trial Program

A team calls itself a “Scrum team” yet delivers no integrated Increment and leaves many stories waiting in Review. Instead of running a glossary workshop and declaring transformation complete, try a small improvement.

### Week 1 – Observe and Frame the Problem

- Clarify the Product Goal or target user outcome.
- Trace three to five real items from start to present/Done.
- Log wait sources, rework, integration tests, and when users could test.
- Compare Scrum elements currently used against their **intended purpose**.
- Record an appropriate baseline: WIP, aging items, cycle time, PBIs meeting DoD, quality, and feedback.

**Output:** A concrete problem, e.g., “Reviews and integration happen too late to produce an Increment within the Sprint.”

### Week 2 – Choose a Hypothesis and Intervention

Hypothesis:

> “If each Sprint focuses on one user slice with a clear Sprint Goal, breaks work down small, brings testing/integration earlier, and limits Review WIP, the team can deliver DoD-compliant Increments more consistently without increasing defects.”

Interventions:

- Product Owner and Developers craft a meaningful Sprint Goal.
- Align on AC and DoD so “coding finished” is never called Done.
- Write contract/integration tests for error-prone boundaries.
- When Review overloads, prioritize finishing over pulling new items.
- Use Sprint Review for genuine Increment feedback instead of ticket status slides.

### Week 3 – Observe and Respond

- Check which items are truly Done, which are aging, and what dependencies exist.
- Investigate root causes whenever pipelines turn red or tests flake.
- Gather qualitative feedback from developers, testers, Product Owner, and stakeholders.
- Uphold authorization checks, data correctness, DoD, and sustainable pace.
- Adjust immediately when serious risks arise; do not wait for period end.

### Week 4 – Evaluate and Decide Next Steps

| Question | Evidence to Inspect |
| --- | --- |
| Did the Sprint Goal aid prioritization? | Reasoned decisions on reordering or narrowing scope |
| Are Increments meeting DoD and testable by users? | Real behavior demos, tests, feedback |
| Is flow more predictable? | Cycle time, WIP, aging items, and throughput by item type |
| Was quality compromised? | Critical defects, rework, test stability, incidents |
| Does the team have authority to adapt? | Blocker handling and Product Backlog decisions |
| Does anything conflict with Scrum? | Work type, urgent priorities, ability to form Sprint Goals |

**Responsible conclusion:** “Signs of improvement appeared in this window; not all can be credited to one intervention because testing and item slicing changed together.” Keep, adjust, stop, or pivot based on evidence.

### Trial Guardrails

- Do not lower Definition of Done to inflate Done counts.
- Do not expose learner data outside permissions during trials.
- Do not push overtime to hit velocity.
- Do not delete aging items or alter start/finish timestamps for prettier dashboards.
- Do not use the trial to rank individuals.

## 27. A Short Workshop Distinguishing Values, Frameworks, and Tools

This workshop helps teams recognize **what value a ritual serves**, rather than memorizing method names.

### Preparation

Pick one real change, e.g., “Learners resume the right most-recent eligible lesson.” Include Product Owner/business contact, developer, tester, and stakeholders who understand risks.

### Part A – Card Sorting

Given cards:

~~~text
1. Early feedback from users
2. Sprint Goal
3. Review column in Jira
4. Continuous Integration
5. Product Backlog
6. WIP limit
7. TDD
8. Sprint Retrospective
9. API authorization checks
10. Counting tickets per developer
~~~

**Task:** Sort into:

- Value/principle.
- Specific framework component.
- Technical/flow practice.
- Tool or tool configuration.
- Metric/behavior risking side effects.

### Part B – Trace the Mechanism

For each card, ask:

1. What **problem** does it solve?
2. What happens if performed formally without achieving its purpose?
3. What evidence shows the activity works?
4. What context would require changing this practice?
5. What quality or authorization constraints must hold?

### Part C – Pick One Experiment

The group selects **one real bottleneck** (e.g., slow Review) and designs just **one small intervention**. Output: hypothesis, collaborators, metrics to watch, guardrails, and review date.

### Sample Sorting Output

| Card | Proper Understanding |
| --- | --- |
| Early feedback from users | Principle/behavior aligned with Agile mindset |
| Sprint Goal | Commitment of the Sprint Backlog in Scrum |
| Review column in Jira | Tool configuration representing part of a workflow |
| Continuous Integration | Technical practice enabling early feedback |
| Product Backlog | Scrum artifact |
| WIP limit | Flow-management policy, often linked with Kanban |
| TDD | Technical practice, commonly associated with XP |
| Sprint Retrospective | Scrum event aimed at improvement |
| API authorization checks | Risk-based quality/safety control |
| Counting tickets/developer | Measurement activity risking misuse as individual KPI |

## 28. Common Misconceptions Reference Table

| Misleading Statement | Why It Is Incorrect | Better Understanding / Response |
| --- | --- | --- |
| **“Agile = Scrum.”** | Scrum is one framework within a wider adaptive family | Pick Scrum when fitting; Agile does not mandate Scrum for every team |
| **“Using Jira = Agile.”** | Tools do not establish authority, feedback, or quality | Evaluate behaviors and outcomes |
| **“A 15-minute Daily means we do Scrum.”** | One event does not replace the framework | Understand purposes, accountabilities, artifacts, and commitments |
| **“Scrum = lots of meetings.”** | Events create inspect-and-adapt opportunities | Fix sessions that only read status |
| **“Product Owner just enters tickets.”** | PO is accountable for value and Product Backlog | Grant genuine authority and accountability |
| **“Scrum Master manages everyone’s progress.”** | SM is not a point-score cop | Support Scrum Team effectiveness and remove impediments |
| **“Sprints lock all work rigidly.”** | Sprint Backlog adapts as learning happens | Keep Sprint Goal, adjust plans appropriately |
| **“Code merge means Done.”** | Increments must meet DoD and be usable | Integrate and verify shared quality |
| **“Sprint Review is release approval.”** | Review is not a Scrum release gate | Separate DoD from release policy |
| **“Kanban is a three-column board.”** | A board alone does not manage flow | Make workflow/WIP/policies/feedback transparent |
| **“No Sprints means not Agile.”** | Kanban/flow-first can fit well | Choose cadence based on work and feedback |
| **“XP is only for ultra-fast coders.”** | XP stresses engineering practices and feedback | Use risk-appropriate TDD, CI, pairing, refactoring |
| **“Story points = work hours.”** | Points are team-relative estimation conventions if used | Do not convert mechanically or use for reward/punishment |
| **“Higher velocity means higher value.”** | Points can inflate and item types shift | Inspect real Done, quality, and outcomes |
| **“Every team should share one WIP limit.”** | Capacity and work types differ | Experiment with suitable limits and manage exceptions |
| **“Agile needs no documentation.”** | Documentation has value when supporting quality, coordination, and obligations | Write just enough for real users and maintain it |
| **“Agile needs no planning.”** | Direction and forecasting remain essential, with adaptation | Use rolling-wave planning and feedback |
| **“Change is always good.”** | Every change carries cost and risk | Adapt purposefully while preserving quality and obligations |
| **“Every team must use the same framework.”** | Work types and conditions vary | Align on guardrails, tailor methods |
| **“More ceremonies equal higher maturity.”** | Rituals yield zero value without decisions | Keep feedback loops effective |
| **“Retro only needs to list problems.”** | Improvement requires change and verification | Small actions, owners, review dates |
| **“A framework fixes all technical problems.”** | Tests, CI, design, and quality still need concrete engineering | Invest in technical excellence and early feedback |
| **“Only engineering owns Agile.”** | Value depends on product, operations, and organization | Clarify authority, alignment, and feedback across boundaries |
| **“Agile allows skipping security for speed.”** | Speed never cancels safety obligations | Protect DoD, permissions, and risk-based verification |

## 29. Practice Exercises

### Exercise 1 – Layering the Terms

Given: Agile Manifesto, Scrum, Kanban WIP limit, XP, TDD, Sprint Goal, Jira, GitHub Issues, CI, Product Goal, cycle time, usability test.

**Task:** Categorize into values/principles, frameworks, commitments/artifacts, practices, tools, and metrics/evidence. Explain three items that span multiple layers or shift meaning by context.

### Exercise 2 – Is This Team “Agile”?

A team uses Jira, two-week Sprints, and 15-minute Dailies. All requirements remain locked at quarter start; no Increment meets DoD until quarter end.

**Task:** Identify at least four gaps in responsiveness, accountability, and quality; propose two small changes before buying another tool.

**Hint:** Ask about the Product Goal, truly Done PBIs, and user feedback.

### Exercise 3 – Daily Scrum or Status Meeting?

A team lead calls each developer in turn to report yesterday/today, notes who didn’t update tickets, and ends the call. Nobody discusses the Sprint Goal or unblocking items.

**Task:** Rewrite the event’s purpose and a 15-minute agenda for Developers to inspect progress toward the Sprint Goal and adapt the plan.

### Exercise 4 – Is the Product Owner Accountable for Value?

A person titled Product Owner cannot reorder the backlog, cannot meet users, and only enters management requests.

**Task:** Explain missing accountabilities, impact on the Product Goal, and ways to establish decision rights without violating organizational constraints.

### Exercise 5 – Checking Scrum by Core Elements

A team holds Sprint Planning, Daily Scrum, and keeps a board. They lack a Sprint Goal, Sprint Review, DoD, and a value-ordered Product Backlog.

**Task:** List missing accountabilities/events/artifacts/commitments, explain their impact, and propose either full Scrum adoption or a better-fitting model.

### Exercise 6 – Scrumfall

A project divides work into: Sprint 1 analysis, Sprint 2 design, Sprint 3 UI, Sprint 4 API, Sprint 5 testing, and Sprint 6 integration.

**Task:** Explain why renaming phases fails to create Agile feedback. Slice “Resume Learning” into three verifiable integrated slices protecting data permissions.

### Exercise 7 – Is a Kanban Board Enough?

A team uses To Do/Doing/Done. WIP is unlimited; items wait weeks in Review while everyone keeps pulling new tasks.

**Task:** Propose workflow/WIP/aging-review policies, three flow-review questions, and two quality signals to protect.

### Exercise 8 – Diagnosing a Misused Metric

Team A reaches 40 velocity points, Team B reaches 22; a department head wants to rate A “nearly twice as productive.”

**Task:** Explain at least five reasons the comparison is invalid; propose alternative evidence to assess whether each team truly improves.

### Exercise 9 – Do Estimates Need Story Points?

An operations team faces continuous arrivals, many small tickets, and urgent incidents; they want to try throughput forecasting instead of points.

**Task:** Propose item definitions, start/finish boundaries, service classes, data windows, and uncertainty reporting. Explain why not using points does not mean “not Agile.”

### Exercise 10 – Combining Scrum/Kanban/XP

A Scrum Team has a Product Goal, Sprint Goal, DoD, and Increments, yet routinely stalls in Review and hits integration bugs.

**Task:** Pick two Kanban practices and two XP practices to add; state mechanism hypotheses, metrics, and guardrails. Explain why no extra mandatory Scrum events are needed.

### Exercise 11 – Why Buying a New Tool May Not Help

A company changed task tools three times, yet teams still wait on one API approver, lack integration tests, and ignore learner feedback.

**Task:** Identify systemic causes, one small experiment, and what signs would genuinely justify switching tools.

### Exercise 12 – Distinguishing Output from Outcome

In one Sprint, a team finished 16 PBIs meeting DoD and released “Resume Learning” to eligible users. Yet very few learners use it.

**Task:** Propose two qualitative feedback sources and two quantitative metrics with clear denominators; distinguish quality/completion from value while protecting privacy.

### Exercise 13 – Picking Frameworks for Three Teams

There is a feature team, a 24/7 incident team, and a partner-integration team requiring contract reviews. The company orders all three to run two-week Sprints with identical story-point targets.

**Task:** Build a matrix of work types, dependencies, urgency, risk, coordination mechanisms, and shared quality standards; propose safe tailoring without dropping obligations.

### Exercise 14 – Reading Flow Data

Five Done items have cycle times of **3, 4, 5, 8, 12** days; three open items have ages of **2, 9, 14**.

**Task:** Compute period throughput, median, and mean cycle time; identify which open item to investigate first and explain why open ages must not be mixed into Done cycle-time distributions.

**Answer hint:** Throughput **5 items in window**, median **5 days**, mean **6.4 days**; the 14-day open item signals risk/context investigation without blaming an individual.

### Exercise 15 – Designing a Guardrailed Experiment

A team wants to drop code reviews to “go Agile faster.” They currently have huge PRs and too few reviewers.

**Task:** Identify the control objective reviews protect, likely causes of waiting, and two safer changes. Measure effects alongside product defects, rework, and quality.

### Exercise 16 – Writing an Explanation for Stakeholders

An executive says: “Roll out Jira and run one-week Scrum training, then the whole company must be Agile.”

**Task:** Write a 180–250 word explanation structured as:

1. What tools and training can support.
2. Why changing behaviors, accountabilities, and feedback matters.
3. Two improvement hypotheses to test in a specific context.
4. Quality guardrails and outcome measures.
5. When to review the next decision.

### Exercise 17 – Analyzing Mixed Feedback

A team trials WIP limits and strengthens CI. Over four weeks, cycle time falls while production defects do not; meanwhile a partner changed APIs and item types shifted.

**Task:** Write an assessment covering observed facts, unproven claims, confounders, further checks needed, and a cautious decision.

## 30. Checklist for Recognizing Genuine Agile

Before declaring a team “has transitioned to Agile,” check:

- [ ] Is there a **product or service goal** clearer than hitting ticket counts?
- [ ] Are value recipients and feedback sources identified?
- [ ] Is it understood that **Agile is values/principles**, not synonymous with one specific framework?
- [ ] If Scrum is chosen, are **accountabilities, events, artifacts, and commitments** properly understood?
- [ ] Does the Product Owner hold real authority and accountability for value and the Product Backlog within Scrum?
- [ ] Is the Scrum Master used to support effectiveness rather than interrogating individuals?
- [ ] Are Developers accountable for creating and adapting plans toward quality Increments?
- [ ] Is there a meaningful Sprint Goal, or another coordination model chosen for clear reasons?
- [ ] Does the Daily Scrum inspect progress toward the goal rather than reading status?
- [ ] Does the Sprint Review inspect the Increment and gather feedback instead of serving as an approval ceremony?
- [ ] Does the Retrospective test and revisit improvement actions?
- [ ] Is the Product Backlog ordered by value/risk and continuously refined?
- [ ] Is the **Definition of Done** protected rather than diluted to inflate Done rates?
- [ ] If multiple Scrum Teams share one product, is there a **shared DoD** and integrated Increment?
- [ ] Are small slices genuinely integrated rather than deferred to an end “integration Sprint”?
- [ ] If using Kanban, are workflow/WIP/policies transparent and flow tracked?
- [ ] Is there a policy for blockers and aging items rather than only pulling new work?
- [ ] Are risk-appropriate engineering practices such as CI, tests, reviews, or pairing in place?
- [ ] Do tools support decisions and collaboration instead of merely multiplying report fields?
- [ ] Are **merge, Done, deployment, release, and outcome** clearly separated?
- [ ] Are story points/velocity kept out of individual or inter-team productivity rankings?
- [ ] Do flow metrics specify clear start/finish points, item types, windows, and limits?
- [ ] Are open work item ages and quality defects watched alongside closed tickets?
- [ ] Are critical bugs, privacy, and organizational obligations preserved rather than skipped for “speed”?
- [ ] Does framework choice reflect work type, urgency, dependencies, and uncertainty?
- [ ] Are organization-wide standards separated from team-level choices?
- [ ] Is there timely opportunity for real user feedback to reshape the Product Backlog?
- [ ] Are improvements treated as testable hypotheses rather than empty formalities?
- [ ] Are confounders and uncertainty noted before/after drawing conclusions?
- [ ] Are practices keeping a sustainable pace rather than masking overtime as “Agile velocity”?
- [ ] Are lessons shared with context so other teams adapt rather than blindly copy?

This checklist is not a percentage score of “Agile maturity.” Use it to **find a few high-leverage decisions to improve**, not to build another certification or grading bureaucracy.

## 31. Summary

- **Agile does not mean Scrum.** Agile states values and principles around collaboration, working software, feedback, and adaptation; Scrum is one specific framework for empiricism and Increment delivery under suitable conditions.
- **Scrum is not just Sprints and Daily Scrums.** Accountabilities, five events, three artifacts, and three commitments reinforce one another. If choosing Scrum, understand and practice that structure instead of renaming old meetings.
- **Kanban is not just a board.** Workflow transparency, WIP limits, active flow management, policies, and feedback loops reveal bottlenecks and drive improvement.
- **XP is not just coding fast.** TDD, pairing, CI, refactoring, and engineering practices provide early feedback, protect quality, and enable safe change.
- **Tools are means, not an Agile certificate.** A paper board can support a strong team; an enterprise tool can merely digitize old queues and habits.
- **No single formula fits every team.** Feature teams, incident operations, and partner integrations may need different coordination rhythms under shared mandatory quality standards.
- **Measure value, quality, and flow instead of counting activity.** Story points, velocity, merge counts, meeting counts, or ticket counts help only when answering the right questions, never for individual blame.
- **Meaningful transformation changes behaviors and decision rights.** Clarify the Product Goal, deliver DoD-compliant slices, gather feedback, remove blockers, and test improvements against reliable evidence.

**The most important question is not “Which Scrum rituals or tools did we deploy?”, but: “Does our current way of working help us deliver value safely earlier, learn new things, and make better decisions?”**
