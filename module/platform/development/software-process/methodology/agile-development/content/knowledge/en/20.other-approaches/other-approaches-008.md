# Comparing the Focus of Scrum, Kanban, XP, Lean, and Related Approaches

## Learning Objectives

After this lesson, you can:

- Distinguish **Agile as a system of values and principles**, whereas Scrum, Kanban, Extreme Programming (XP), Lean, and related approaches carry **different focuses and scopes of application**.
- Explain that Scrum focuses on **creating value empirically within a framework**, Kanban focuses on **managing workflow**, XP focuses on **engineering and feedback for safe software change**, and Lean focuses on **value and eliminating waste at the system level**.
- Compare meaningfully across **work cadence, accountabilities, rules, change management, engineering quality, metrics, and fitting contexts**.
- Identify complementary roles of **Lean Startup, DevOps/Continuous Delivery, Scrumban, Crystal, Feature-Driven Development (FDD), DSDM**, and discovery activities.
- Select a suitable combination for an **online learning platform product team** or operations/maintenance team, without claiming one best approach for all contexts.
- Propose a small improvement experiment specifying **goal, hypothesis, workflow signals, quality metrics, and review criteria**.

## 1. Why Compare Before Choosing a Way of Working?

Inside a team building a Java learning product, members voice differing proposals:

- Product Owner: "Let's use two-week Sprints so we align around completing one learner journey."
- Support lead: "Bug tickets arrive daily and can't wait for the next Sprint; pull work by urgency and capacity."
- Developer: "We can run great meetings and still ship bugs. We need automated tests, pairing, and continuous integration."
- Operations manager: "Everyone looks busy yet requests wait across departments. Inspect the whole value stream and cut pointless queues."
- Product lead: "Maybe we don't even know if learners want that feature. Test the hypothesis before building big."

These views **do not necessarily conflict**. They address **different problems**:

| Real-World Problem | Perspective That Helps |
| --- | --- |
| Missing shared goals; hard to inspect outcomes and adapt on cadence. | **Scrum** defines accountabilities, events, artifacts, and commitments. |
| Long wait times, heavy unfinished work, unpredictable completion. | **Kanban** defines and manages workflow, WIP, pull, and flow metrics. |
| Expensive code edits, regressions, late integration. | **XP** supplies engineering practices enabling safe change. |
| Too many handoffs, low-value features, local optimization. | **Lean** optimizes the end-to-end value stream, cuts waste, and improves continuously. |
| Unclear whether a problem is worth building into a product. | **Lean Startup** supports hypotheses, experiments, and validated learning. |
| Software works on dev machines yet takes ages to reach users safely. | **DevOps and Continuous Delivery** improve dev–ops collaboration, automation, and production feedback. |

Picking a label like "Scrum," "Kanban," or "Lean" fixes nothing by itself. Ask: **what are we trying to improve, what constraints exist, and what evidence will prove the new approach helps?**

## 2. Concept Map: Values, Frameworks, Methods, and Practices

### 2.1. Agile Is Not a Fixed Meeting Calendar

The Agile Manifesto (2001) states four values:

1. **Individuals and interactions** over processes and tools.
2. **Working software** over comprehensive documentation.
3. **Customer collaboration** over contract negotiation.
4. **Responding to change** over following a plan.

Items on the right still hold value; the manifesto values items on the left more. Agile principles also champion early, frequent software delivery, direct communication, technical excellence, sustainable pace, and continuous improvement.

Agile **does not require every team to use Sprints, story points, Kanban boards, or TDD**. Those are concrete options supporting Agile values in distinct ways.

### 2.2. Classify by Scope, Not "Higher vs. Lower" Tiers

| Approach | Primary Viewpoint | Do Not Misunderstand As |
| --- | --- | --- |
| **Agile** | Values and principles on collaboration, delivering software, feedback, and adaptation. | A single certified process or tool suite. |
| **Scrum** | Lightweight framework to solve complex problems empirically and deliver incremental value. | A list of meetings or assigning individual tasks. |
| **Kanban** | Strategy to manage and optimize workflow via explicit policies, WIP, and flow metrics. | Simply three columns: To Do / Doing / Done. |
| **XP** | Software development method emphasizing engineering practices, collaboration, and rapid feedback. | Only pair programming or only TDD. |
| **Lean** | Management mindset focused on value, value streams, cutting waste, and improvement. | Cutting headcount or skipping tests to move faster. |
| **Lean Startup** | Testing customer/product hypotheses via validated learning loops. | "Build sloppy MVPs" or "only for startups." |
| **DevOps / Continuous Delivery** | Culture and technical capability to build, deploy, operate, and learn from live systems. | Merely a CI/CD toolset or a job title. |

One team can combine **multiple layers**: Scrum provides cadence and product inspection, Kanban controls flow inside the Sprint, XP guards code quality, Lean improves end-to-end flow, and DevOps shortens the path from verified code to users.

### 2.3. Diagram of Complementary Relationships

```mermaid
flowchart TD
    A["Agile Values and Principles"] --> B["Choose how to collaborate and create value"]
    B --> S["Scrum: accountabilities, Sprint, empiricism"]
    B --> K["Kanban: workflow, WIP, flow"]
    B --> X["XP: software engineering, feedback"]
    B --> L["Lean: value, value stream, waste"]
    B --> U["Lean Startup: hypotheses and learning"]
    S --> P["Increment / value reaching users"]
    K --> P
    X --> P
    L --> P
    U --> P
    D["DevOps / Continuous Delivery: bring software safely into operations"] --> P
    P --> F["Usage and operational evidence"]
    F --> B
```

This diagram **does not mean one method is an official component of another**. It simply illustrates lenses that coordinate toward shared product goals.

## 3. Scrum: Focus on Empiricism, Goals, and Useful Increments

### 3.1. What Problem Does Scrum Solve?

Scrum fits teams needing **shared focus around a product goal in complex environments**, regularly inspecting real results and adapting direction. Scrum offers clear structure so roles do not chase disconnected task lists without knowing whether the product creates value.

Per *The Scrum Guide 2020*, Scrum defines:

- **Three accountabilities:** Product Owner, Scrum Master, and Developers.
- **Five events:** Sprint, Sprint Planning, Daily Scrum, Sprint Review, and Sprint Retrospective.
- **Three artifacts:** Product Backlog, Sprint Backlog, and Increment.
- **Three commitments:** Product Goal, Sprint Goal, and Definition of Done, paired with the three artifacts.

The **Product Owner** is accountable for maximizing value and effective Product Backlog management. **Developers** create aspects of a usable Increment each Sprint. The **Scrum Master** ensures Scrum is understood and enacted while supporting Scrum Team effectiveness.

### 3.2. How Does Scrum's Cadence Work?

A **Sprint has a fixed length of one month or less**. The next Sprint begins immediately after the previous one concludes.

- **Sprint Planning:** clarifies why the Sprint is valuable, selects work, and plans how to build the Increment.
- **Daily Scrum:** Developers inspect progress toward the Sprint Goal and adapt the Sprint Backlog.
- **Sprint Review:** inspects outcomes with stakeholders, reviews changing context, and discusses next steps.
- **Sprint Retrospective:** the Scrum Team plans ways to increase quality and effectiveness.

Events are **structured moments to inspect and adapt**, never the only time people may talk or adjust plans.

### 3.3. What Scrum Prescribes vs. Does Not Prescribe

| Part of the Scrum Guide | Not Mandated by the Scrum Guide |
| --- | --- |
| Sprint Goal, Product Goal, DoD, Increment. | Story points, Planning Poker, velocity. |
| Scrum Team with three accountabilities. | Titles like "Business Analyst," "QA Lead," or Project Manager inside the Scrum Team. |
| Five events with defined purposes and timeboxes. | Daily Scrum restricted to three status questions per person. |
| Ordered Product Backlog, Sprint Backlog by Developers. | Using Jira, Azure DevOps, or burndown charts. |
| Increment meeting DoD; multiple Increments possible per Sprint. | Releasing only after Sprint Review or Sprint end. |

**Strengths:** transparent goals and accountabilities, disciplined inspection cadence, well-suited to product teams needing regular feedback.

**Challenges:** if events degrade into status reporting, Product Owners lack authority, Sprint Goals become plain task lists, or Increments ignore DoD, teams merely "hold Scrum meetings" without empirical value creation.

### 3.4. Scrum Example on an Online Learning Platform

Product Goal: **help new learners start learning Java without manual support**.

Sample Sprint Goal:

> "Learners enrolled in a free course can open lesson one with accurate access rights."

Developers select and organize enrollment, access granting, lesson opening, and end-to-end testing. Sprint Review inspects running software to gather journey feedback. Sprint Retrospective examines why integration testing started too late.

**Scrum prescribes no testing tools.** That is where technical practices like XP step in.

## 4. Kanban: Focus on Workflow, WIP Limits, and Predictability

### 4.1. Kanban Views Products Through Value Flow

Kanban helps teams see **how work moves from start to completion**, what stalls, and where delivery capability can improve.

*The Kanban Guide* describes Kanban as a strategy for optimizing value flow through a process, centered on:

1. **Defining and visualizing the workflow**.
2. **Actively managing items in progress (WIP)**.
3. **Improving the workflow** based on observation.

A **Definition of Workflow (DoW)** specifies work item types, Started/Finished boundaries, workflow states, WIP control, explicit policies, and **Service Level Expectation (SLE)**.

### 4.2. Workflow Example

```text
Unpulled requests  |  Ready  |  Developing  |  Testing  |  Done
                                     Total workflow WIP ≤ 4

Illustrative policies:
- Pull work into the workflow only when capacity and readiness conditions hold.
- Keep blocked cards visible; never hide them outside WIP.
- Prioritize finishing active work before starting new items.
- Done must satisfy product quality policies.
```

**The limit of 4 is purely an illustrative starting point.** Teams design policies fitting their context; Kanban supplies no universal WIP number.

**Pull** means downstream stages accept work only when capacity and rules permit, instead of endlessly pushing items into overloaded queues.

### 4.3. Four Core Flow Metrics

| Metric | Question It Answers | Common Misconception |
| --- | --- | --- |
| **WIP** | How many items are started yet unfinished? | Not the headcount of busy people. |
| **Throughput** | How many items finished over a period? | Does not automatically equal user value. |
| **Work item age** | How long has an active item been in the workflow? | Not remaining time left. |
| **Cycle time** | How long did a finished item take from Start to Finish? | Not total active coding hours. |

For instance, a team finishes items with cycle times of **3, 5, 8, and 12 calendar days**. The sample average is **7 calendar days**. That does not prove the next item finishes in seven days; inspect distributions, item types, and dependencies.

An item **open for 14 days** is not yet in completed cycle-time stats, yet its **work item age of 14 days** signals immediate inspection.

### 4.4. How Does Kanban Differ from Scrum?

Kanban **requires no Sprint**, defines no Product Owner/Scrum Master/Developers roles, and prescribes no five-event Scrum set. Teams handle continuous arrivals through pull, prioritization, and expedite policies.

Yet **having no Sprints never means zero planning**. Teams still decide value, order, capacity, and constraints—nor may every new ask cut straight into active work.

**Strengths:** excels for continuous request streams, heavy queues/dependencies, and raising visibility and predictability.

**Challenges:** a nice board lacking WIP rules, measurements, or improvement actions never fixes flow. Maximizing closed cards while ignoring quality or value misses the goal too.

## 5. Extreme Programming (XP): Focus on Engineering for Safe Software Change

### 5.1. What Question Does XP Answer?

A team can plan cleanly and still find **every small change breaks unrelated features**. Then the main problem is not meeting cadence, but the technical ability to build and modify software safely.

XP highlights values like **communication, simplicity, feedback, courage, and respect**, paired with practices that catch errors early, evolve design, and preserve changeability.

Practices commonly linked to XP:

| Practice | Purpose | Learning Platform Example |
| --- | --- | --- |
| **Test-Driven Development (TDD)** | Use test–code–refactor loops to guide design and catch bugs. | Test enrollment rules before writing implementation. |
| **Pair programming** | Two people collaborate on one task to spread insight and catch mistakes. | Backend dev and rule expert pair on access conditions. |
| **Continuous Integration (CI)** | Integrate frequently with automated checks. | Every access-control edit triggers related tests. |
| **Refactoring** | Improve code structure without intentionally changing observable behavior. | Extract permission rules from an oversized UI class. |
| **Simple design** | Design cleanly for current needs without speculative complexity. | Build "resume unfinished lesson" cleanly before generalizing. |
| **Collective code ownership** | Whole team owns and improves code without personal silos. | Any Developer can fix a progress test upon finding a defect. |
| **Coding standards** | Preserve consistency for easy collaboration. | Consistent API naming and error handling. |
| **Small releases / frequent feedback** | Put useful software out early to learn. | Release enrollment slice and inspect learner behavior. |
| **Sustainable pace** | Maintain steady rhythm without chronic overtime. | Never rely on crunch hours as default defect insurance. |
| **System Metaphor / shared language** | Use shared concepts and terminology to align design. | Separate enrollment, access rights, and study progress. |

Not every XP edition groups or names practices identically. What matters is **how practices reinforce each other to deliver fast feedback and quality**.

### 5.2. Business-Grounded TDD Example

User story:

> "As an enrolled learner, I want to open lesson one; unenrolled accounts must not view private content."

Behavioral criteria expressed as examples:

```gherkin
Feature: Private lesson access rights

  Scenario: Validly enrolled learner
    Given Lan has an ACTIVE enrollment for "Java Basics"
    When Lan requests a private lesson in the course
    Then Lan is allowed to view the lesson

  Scenario: Unenrolled account
    Given Nam is not enrolled in "Java Basics"
    When Nam requests a private lesson in the course
    Then the system denies access to private content
```

Developers write tests at suitable levels, implement minimal rules, run tests, refactor design, and integrate. Having Gherkin **does not automatically mean practicing TDD**, and prose Gherkin alone does not execute; it helps **align on expected behavior**.

**XP Strengths:** cuts cost of change, improves quality, spreads knowledge, shortens technical feedback loops.

**Challenges:** requires genuine skill investment, testing discipline, communication, and integration habits. Calling a team "XP" while merging late and skipping tests yields little benefit.

### 5.3. XP and Scrum Are Not Mutually Exclusive

Scrum defines **empirical inspection and adaptation at the product-team level**; XP contributes **how to build high-quality Increments**. The Scrum Guide does not mandate TDD, pairing, or CI, yet Developers remain accountable for Increments meeting **Definition of Done**.

Thus a Scrum Team can keep Scrum intact while **adopting XP practices to protect quality**. Likewise, Kanban teams routinely use TDD and CI.

## 6. Lean: Focus on Value and System-Wide Optimization

### 6.1. Where Does Lean Thinking Begin?

Lean originated in lean manufacturing and was adapted to product and software development. The goal is not "keeping everyone busier," but **delivering value with less waste, higher quality, and continuous learning**.

Five classic ideas in *Lean Thinking*:

1. **Specify value** from the customer/user viewpoint.
2. **Identify the value stream** creating that outcome.
3. **Make value flow** with minimal unnecessary obstruction.
4. **Pull** based on real demand and capacity.
5. **Pursue perfection** through continuous improvement.

In software, Lean principles adapt to knowledge work rather than copying factory rules mechanically onto programming.

### 6.2. Examples of Waste in Software Development

| Symptom | Why It Can Be Waste | What Useful Activity Not to Confuse It With |
| --- | --- | --- |
| Building rarely used features | Burns effort without meaningful user outcomes. | Small learning experiments remain highly valuable. |
| Queues between coding and testing | Stretches elapsed time from start to finish. | Necessary testing protects quality; cut waiting, not tests. |
| Multi-tier handoffs | Loses context and forces rework. | Justified safety reviews or legal checks serve real purposes. |
| Unfounded priority whiplash | Increases context switching, WIP, and opportunity cost. | Adapting to new evidence is essential. |
| Late defect discovery | Triggers broad fixes and delays value. | Investing early in automated tests and quality reduces waste. |
| Overly detailed yet stale documentation | High upkeep cost helping neither users nor team. | Essential ops, safety, and domain-rule records remain vital. |

**Lean never means cutting every activity that doesn't directly write feature code.** Testing, learning, training, security, and operations can be essential to safe, sustainable value.

### 6.3. Viewing the Value Stream from Need to Impact

For an enrollment feature:

```text
Discover need → Select opportunity → Clarify → Build & verify
              → Integrate → Release → Observe users
```

If coding finishes quickly yet waits **two weeks for deployment**, feedback stays slow. If deployment is instant yet builds the wrong thing, pipeline speed creates zero value.

Lean inspects **the whole value stream**—queues, quality, user outcomes, and rework alike.

### 6.4. How Do Lean and Kanban Differ?

Both value **flow, pull, lowering WIP/waste, and improvement**, at different levels:

- **Lean** is a broad lens on value and whole-system management.
- **Kanban** supplies concrete practices to **define, control, and improve workflow** via explicit workflows, policies, WIP, SLE, and flow metrics.

Teams can apply Kanban as part of Lean thinking, yet **Lean is far more than a Kanban board**, and Kanban does not require declaring full enterprise Lean transformation.

## 7. Lean Startup: Focus on Demand Uncertainty and Product Learning

When unsure **whether a new feature should even be built**, building fast is not the core challenge. First test hypotheses about customers, behavior, and value.

**Lean Startup** emphasizes the **Build – Measure – Learn** loop:

1. **Build:** create the smallest way to test a hypothesis with clear signal—product experiment, prototype, or suitable research.
2. **Measure:** track pre-defined signals to see what actually happens.
3. **Learn:** evaluate the hypothesis and decide to **persevere, adjust, or pivot**.

A **Minimum Viable Product (MVP)** here means the minimal vehicle to **learn what is needed** about a hypothesis—not a large buggy release stripped of quality standards.

### 7.1. Hypothesis Example on an Online Learning Platform

The team suspects learners drop courses because they lack **achievement badges**.

Instead of building multi-tier badges, leaderboards, and rewards immediately, they state a hypothesis:

> "With timely encouraging prompts, started learners will return and finish the next lesson more often."

A fitting experiment tests a simple progress prompt on a chosen cohort, tracking return rate and guardrails like annoyance/opt-outs. Results may **support, refute, or prove inconclusive**.

If data shows learners actually **couldn't find their unfinished lesson**, the backlog pivots toward helping them resume. Learning the badge hypothesis failed is **not a learning failure**; building the whole badge system first would have been waste.

### 7.2. What Does Lean Startup Add to Scrum, Kanban, and XP?

| Question | Approach Lens |
| --- | --- |
| "Should we invest in this need at all?" | Lean Startup: hypotheses, experiments, validated learning. |
| "How does the team build Increments and adapt together?" | Scrum: goals, events, artifacts, accountabilities. |
| "How do we curb waiting and unfinished work?" | Kanban: workflow management. |
| "How do we change software fast without breaking it?" | XP: engineering practices and feedback. |
| "Why is our end-to-end delivery slow or low-value?" | Lean: whole-system optimization and waste reduction. |

A team can apply all lenses together. Still, never treat positive comments on a prototype as proven truth—inspect **evidence collection methods and data limits**.

## 8. DevOps and Continuous Delivery: Focus on the Path from Code to Users

An item verified by Developers yet stuck in a multi-day deployment queue leaves the product feedback loop incomplete.

**DevOps** fosters collaboration across development, testing, security, and operations alongside practices delivering software **quickly, safely, and reliably**. **Continuous Delivery** keeps software perpetually in a releasable state; whether to release immediately depends on business needs and controls.

Practices may include:

- CI, automated tests, and risk-matched change checks.
- Repeatable build, packaging, and deployment pipelines.
- Version-controlled configuration and infrastructure.
- Observability: logs, metrics, tracing, and alerts matched to need.
- Safe deployment strategies, rollback/recovery, and incident response.
- Production feedback feeding back into product and design.

Never reduce DevOps to a single tool or treat a "DevOps engineer" as absorbing every operational headache for developers.

### 8.1. Software Delivery Metrics and Usage Limits

DORA research and practices examine **delivery capability and stability** metrics—deployment frequency, lead time for changes, change failure rate, and time to restore/resolve incidents per consistent definitions.

These metrics **differ from story points or Kanban board throughput**. Clarify measurement boundaries, context, and definitions; never use them for individual grading or pushing unsafe deploys.

**Example:** shipping smaller slices with automated tests can raise deployment frequency, yet if authorization defects rise, that is **not an overall improvement**.

### 8.2. Relationship with Scrum and Kanban

Scrum clarifies **what creates value and how Increments are inspected**; Kanban highlights **where work stalls**; DevOps/Continuous Delivery speeds the path from verified change to **safe production operation**.

There is no inherent conflict between **Sprints** and **deploying multiple times inside a Sprint**. The Scrum Guide never requires waiting until Sprint end to release an Increment—while mandatory safety release policies still apply.

## 9. Related Approaches: Scrumban, Crystal, FDD, DSDM

These names appear across literature and organizations; distinguish **approach, implementation variant, and actual formal rules**.

### 9.1. Scrumban — Purposeful Combination, Not a Second Scrum Standard

**Scrumban** labels combinations of Scrum elements and Kanban techniques, such as:

- Keeping goal/priority review cadences while pulling work via **pull and WIP limits**.
- Tracking cycle time and item age rather than planned scope alone.
- Holding feedback sessions and replenishing work by real capacity.

**Scrumban has no single official rulebook replacing the Scrum Guide and The Kanban Guide.** Teams must specify which Scrum parts stay, which Kanban policies apply, who decides what, and how effectiveness is judged.

Dropping Sprint Goal, Scrum events, or Scrum accountabilities while still claiming "full Scrum" just because a board exists is inaccurate. Another model may fit well—**name it honestly and make rules explicit**.

### 9.2. Crystal — Focus on People, Communication, and Context Adaptation

**Crystal**, associated with Alistair Cockburn, is an Agile methodology family emphasizing **people, communication, frequent delivery, and tailoring practices by team size and project criticality/risk**.

A small low-risk team needs lighter coordination than a safety-critical or regulated system. The core lesson is **never forcing one heavy process onto every team**, keeping controls proportional to context.

Crystal is not "Scrum without Daily Scrum." These methodology families carry distinct histories, structures, and emphases.

### 9.3. Feature-Driven Development (FDD) — Building by Client-Valued Features

**FDD** centers on a domain model and **designing/building feature by feature**, producing small, visible functional increments contributing business value.

Its strength is **clarifying domains, slicing features, and building incrementally**. Never equate an FDD feature with any technical task, nor assume FDD uses Scrum's events.

FDD suits teams needing structured domain design and feature tracking, especially where clear feature hierarchies matter.

### 9.4. DSDM — Structured Agile Delivery and Timeboxing

**Dynamic Systems Development Method (DSDM)**, presented today through the Agile Business Consortium, is a structured Agile project-delivery approach emphasizing active collaboration, deadlines, quality, and scope prioritization.

**MoSCoW** (*Must have, Should have, Could have, Won't have this time*) is famously paired with DSDM. Teams outside DSDM can use MoSCoW too, though **the Scrum Guide does not mandate MoSCoW**.

Teams facing strict legal or contractual deadlines can apply scope prioritization and timeboxing—without abusing "Must" labels to skip validating true necessity.

### 9.5. Brief Comparison Table

| Approach | Signature Focus | Question a Team Should Ask |
| --- | --- | --- |
| **Scrumban** | Pairing cadence/goals with flow management. | Which elements stayed, and are pull policies clear? |
| **Crystal** | Collaboration and scaling rigor by people, size, and risk. | Does our process match the product's failure consequences? |
| **FDD** | Domain modeling plus managing and building small valuable features. | Do features carry business meaning and small deliverable slices? |
| **DSDM** | Structured delivery, timeboxing, and scope prioritization. | How do we protect goals and quality bars under fixed deadlines? |
| **Design Thinking / Product Discovery** | Understanding users, framing problems, prototyping and testing options. | Did we understand the right problem before building? |

**Design Thinking** and **Product Discovery** are exploratory lenses complementing delivery approaches; never treat them as replacing software engineering and operations practices.

## 10. Deep Comparison: What Does Each Approach Optimize?

This table is a **learning synthesis**, not a ranking or exhaustive spec of all variants.

| Criterion | Scrum | Kanban | XP | Lean |
| --- | --- | --- | --- | --- |
| **Focus** | Framework to create value empirically. | Defining, managing, and optimizing flow. | Engineering and collaboration for safe code change. | System-wide value and flow; cutting waste. |
| **Primary unit** | Product Goal, Sprint Goal, Increment. | Work item inside a defined workflow. | Small changes, tests, design, working software. | Value reaching users across the system. |
| **Main cadence** | Fixed Sprint, max one month; purposeful events. | Continuous flow/pull; review cadences chosen by team. | Short engineering feedback loops; small integrations/releases. | Continuous improvement and value-stream stewardship. |
| **Roles / rules** | Three accountabilities, five events, three artifacts + commitments. | Imposes no Scrum structure; requires DoW and explicit policies. | Stresses collaboration across product and tech plus XP practices. | No single fixed software role set everywhere. |
| **Priority adjustment** | Product Owner orders Product Backlog; Sprint Goal guides Sprint. | Via pull/intake policies, capacity, risk, and urgency. | Welcomes change via clean code and fast tests. | Weighs value, opportunity cost, and system waste. |
| **Quality** | Increment must meet Definition of Done. | Quality policies explicit in workflow; never treat Scrum DoD as a Kanban rule. | Testing, TDD, refactoring, CI, simple design. | Built-in quality; prevent defects/rework rather than cutting checks. |
| **Useful metrics** | Progress toward goals, Increments, outcomes; team-chosen metrics. | WIP, throughput, work item age, cycle time, SLE. | Test coverage/health, regressions, feedback time, changeability. | End-to-end lead time, wait times, rework, value/outcomes. |
| **Misuse risk** | Ceremonial meetings lacking goals/quality. | Crowded board with unmanaged WIP. | Relying on one technique without disciplined collaboration. | Local cost-cutting ignoring quality and users. |

### 10.1. Avoid Asking "Which One Is Fastest?"

Different methods measure **different things**. Two-week Scrum Sprints do not mean every item takes two weeks; a four-day median Kanban cycle time does not guarantee any project finishes sooner.

To compare fairly, align on:

- Delivered product outcome and quality level.
- Work size, mix, and uncertainty.
- Time boundaries measured.
- Team capability, dependencies, and environment.
- Real user impact.

Never judge method quality solely by **meeting counts, story points, or closed tickets**.

### 10.2. Nor Is It a Contest for "Fewest Rules"

Scrum defines clear framework structure; Kanban demands explicit workflows and policies; XP demands engineering discipline; Lean demands systems thinking. A method **light on paperwork** can still require **high accountability and execution skill**.

Never cite "Agile" to drop verified security, data, compliance, or testing requirements.

## 11. Choose Approaches by Problem, Not Trend

Instead of asking "what are other teams using?", diagnose at least six dimensions.

### 11.1. Six Diagnostic Questions

1. **Demand profile:** exploratory product work or continuous support/incident arrivals?
2. **Value uncertainty:** do we know what users need, or only hold hypotheses?
3. **Technical risk:** is the codebase easy to change, or do edits break unrelated areas?
4. **Current flow:** where do items wait, how high is WIP, which handoffs waste effort?
5. **Collaboration & authority:** is there an empowered Product Owner, cross-functional team, and accessible stakeholders?
6. **Quality, ops, & compliance:** what security, legal, release, expert-availability, or partner constraints apply?

### 11.2. Matrix for Choosing Initial Improvement Priorities

| Observed Situation | First Direction to Consider | Why? | What Else to Check |
| --- | --- | --- | --- |
| Product team with shifting goals needing regular Increment checks | **Scrum** plus suitable quality practices | Goals and empirical cadence focus coordination | Does PO hold real authority? Can team build DoD-compliant Increments? |
| Bug/support team facing uneven daily arrivals | **Kanban** on current workflow | Flow rules and pull policies adapt better than fixed batch plans | Are incident priorities and WIP limits explicit? |
| Code changes break things; late integration; sparse tests | **XP** and CI/test capability, regardless of org frame | Safe code modification is the core bottleneck | Are tools, skills, and engineering time invested? |
| Many approvals and handoffs; value reaches users slowly | **Lean + Kanban** to inspect the whole stream | Cut systemic waste and queues | Which checks are mandatory controls that cannot drop? |
| Unsure if users want the feature | **Lean Startup / Product Discovery** | Learn before heavy investment | Which hypothesis needs testing? What signals are trustworthy? |
| Software is Done yet deployment takes days with high prod errors | **DevOps / Continuous Delivery** | Improve path from code to ops and feedback | Are testing, observability, rollback, and deploy rights ready? |
| Fixed deadline needing governance and flexible scope | Explore **DSDM/MoSCoW** or timeboxing | Frames evidence-based Must/Should/Could trade-offs | Are true essentials separated from preferences? |

These are **signal-based starting suggestions**, never rigid laws. Most teams **combine** approaches—for example Kanban to manage support queues, XP to cut bugs, Lean to remove handoffs, and DevOps for safe deployment.

## 12. Scenario A: Building a New Feature for an Online Learning Platform

### 12.1. Context

The Java Learning product team hears many learners drop out mid-course. Proposals include new certificates, badges, reminders, or a "Continue Learning" button.

Hypothetical Product Goal:

> **Increase the likelihood that active learners return and complete the introductory Java course.**

Unknowns:

- Do learners drop out because **finding lessons is hard**, content is **too tough**, motivation fades, or multiple reasons?
- Can the team alter the flow without losing saved study progress?
- Can a small slice ship and measure impact instead of building a giant feature suite?

### 12.2. Applying Each Lens to One Problem

| Lens | Decision or Practice | Expected Value |
| --- | --- | --- |
| **Lean Startup** | Observe behavior, interview learners, test "hard to find lesson" via a small change. | Cuts risk of building the wrong feature. |
| **Scrum** | Align on Product Goal, set Sprint Goal for "Continue Learning," deliver Done Increment. | Unites team around shared outcome and review cadence. |
| **Kanban** | Track active stories, cap WIP, clear integration-test blockers early. | Cuts queues and unfinished work. |
| **XP** | Write permission/progress behavior tests, pair, refactor, integrate often. | Enables safe changes. |
| **Lean** | Cut pointless handoff docs and redundant approval queues. | Shortens end-to-end value stream while keeping quality. |
| **DevOps** | Release small slice with observability and rollback readiness. | Captures early feedback with low deployment risk. |

A **user story**:

> "As an active learner, I want to reopen my most recent unfinished lesson so I can resume without searching from the start."

Sample acceptance scenarios:

```gherkin
Feature: Continue learning

  Scenario: Has unfinished lesson and valid access
    Given Lan is logged in and has access to the Java course
    And Lan has an unfinished lesson per agreed rules
    When Lan opens the course page
    Then Lan sees the "Continue Learning" option
    And selecting it opens the exact unfinished lesson

  Scenario: Expired access rights
    Given Lan is logged in yet no longer holds private course access
    When Lan tries opening the unfinished lesson via an old link
    Then the system denies access to private content
```

The team must still clarify multiple unfinished lessons, multi-device usage, inconsistent progress data, and brand-new learners. **Gherkin expresses examples**, not live test execution or a substitute for DoD.

### 12.3. Illustrative Combined Flow

```mermaid
flowchart TD
    A["Feedback: learners drop out"] --> B["Discovery: uncover causes and hypotheses"]
    B --> C["Product Goal and backlog priorities"]
    C --> D["Sprint Goal and value slice selection"]
    D --> E["XP: tests, simple design, integration"]
    E --> F["Kanban: watch WIP, unblock, finish"]
    F --> G["Increment meets DoD"]
    G --> H["Safe release and behavior tracking"]
    H --> I["Learn from data and feedback"]
    I --> C
```

This is a **conceptual flow**. In reality, discovery overlaps development, XP runs continuously, and Kanban manages all stages at once—nothing waits for one box to freeze completely before the next moves.

### 12.4. Defining "Success" Before Measuring

| Signal Type | Example | Warning |
| --- | --- | --- |
| **Learner outcome** | Share of learners returning to unfinished lessons in target window. | Do not claim sole causation from simple before/after changes. |
| **Experience** | Time spent locating the unfinished lesson drops. | Segment learner cohorts and usage contexts. |
| **Flow** | Shorter QA wait queues; steadier cycle time. | Cycle time alone does not prove feature value. |
| **Quality** | Zero progress-corruption or unauthorized-access bugs. | Never trade quality for speed. |
| **Delivery** | Time from verified Increment to live availability; post-release incidents. | Fast shipping with rising errors is no improvement. |

If "Continue Learning" makes locating lessons easier yet completion rates stay flat, investigate **other dropout causes** instead of blindly investing more.

## 13. Scenario B: Maintenance and Support Team Facing Frequent Unplanned Requests

### 13.1. Work Differs from a Feature Team

Another team owns:

- Learner login errors.
- Post-enrollment permission problems.
- System spikes during peak online exams.
- Instructor support requests.
- Small configuration and content fixes.

Requests arrive daily with varying urgency. Locking a rigid two-week plan without incident capacity makes forecasts unrealistic.

**Kanban** fits naturally for continuous workflows and pull rules—while still requiring **service goals, engineering capability, quality, and priority ownership**.

### 13.2. Illustrative DoW for Maintenance

```text
Intake → Triage → Ready → In Progress → Verify → Done
                        WIP explicitly managed

Policies:
- Severe incidents follow confirmed incident-response procedures.
- Standard asks pull by priority order and capacity.
- Blocked items stay visible with assigned unblock owners.
- Done only after passing quality standards and notifying requesters.
```

The team tracks **work item age** to catch stale tickets, **cycle time** to sharpen forecasts, and **reopened bugs** to guard quality. XP/CI reduces hotfix regressions; DevOps supports safe deploys and post-change monitoring.

### 13.3. Why Not Simply Say "Use Kanban Instead of Scrum"?

If a maintenance team also owns **advancing a long-term Product Goal**, they may run distinct lanes or pair Scrum with explicit interrupt policies. The issue is never the label, but:

- Who owns product goals?
- What policy prioritizes unplanned work?
- Is buffer capacity realistically reserved?
- How are commitment and risk impacts communicated?
- How does the team measure both incident resolution and product improvement?

An operational system can blend practices as long as **active rules stay explicit and never contradict stated commitments**.

## 14. Comparing Across Common Decision Situations

### 14.1. New Requirement Arrives Mid-Work

- **Scrum:** Product Owner reviews Product Backlog. Inside the Sprint, preserve the Sprint Goal; Developers negotiate scope and adapt plans without cutting quality. Only the Product Owner can cancel a Sprint if the Sprint Goal becomes obsolete.
- **Kanban:** apply intake/pull, WIP, and urgency policies; new items do not automatically jump every queue.
- **XP:** build small changes backed by tests and modifiable design to keep response cost low.
- **Lean:** weigh opportunity cost and end-to-end value-stream impact.
- **Lean Startup:** if rooted in shaky assumptions, run an experiment before large commitment.

### 14.2. Work Stalls at Testing

- **Kanban** exposes queued cards and age while WIP limits stop flooding the bottleneck.
- **Lean** asks why handoffs and queues exist and fixes system-level bottlenecks.
- **XP** contributes pairing, early testing, CI, TDD, or automation cutting regressions.
- **Scrum** enables Developers to adapt Sprint plans toward the Sprint Goal; Retrospective tackles root causes.

**Never** solve this by stripping needed tests from DoD or relabeling "code complete" as "Done."

### 14.3. High Output Yet Dissatisfied Users

- **Lean** asks whether completed output equals user-valued outcome.
- **Lean Startup** re-examines hypotheses and evidence quality.
- **Scrum Review** brings stakeholders together to inspect results and pivot the Product Backlog.
- **Kanban** checks whether the team optimized card counts over time-to-value.
- **XP** lowers the technical cost of changing direction.

Prioritize **outcomes** over output metrics: cards, points, and releases do not prove value.

### 14.4. Fixed Deadline with Oversized Scope

Combine **timeboxing, scope prioritization, value slicing, and forecasting**: DSDM/MoSCoW offers useful framing, Scrum supplies Sprints and goals, Kanban supplies flow data.

However, **never cut security, data integrity, or compliance bars** to meet dates. If total scope cannot fit, expose trade-offs honestly and negotiate a compliant, useful slice.

## 15. Measurement: Avoid Turning Each Method into an Isolated Scorecard

To assess ways of working, separate **value, flow, quality, learning, and operational capability**.

| Metric Group | Question | Examples |
| --- | --- | --- |
| **Product outcome** | Are users receiving value? | Course completion rate, time to locate lesson, enrollment success rate. |
| **Flow & forecasting** | How smoothly does work move? | WIP, throughput, work item age, cycle time, wait times. |
| **Quality** | Does software meet standards? | Severe bugs, permission defects, regression tests, rework rate. |
| **Learning** | Does the team test hypotheses and adapt? | Experiments with criteria, validated/refuted results, follow-up decisions. |
| **Delivery & ops** | Do changes reach users fast and safely? | Deployment frequency as fitting, change lead time, deploy failures, recovery time. |
| **Sustainability** | Can the team sustain pace and collaboration? | Interrupt load, support burden, collaboration health, sustained overtime signs. |

### 15.1. Interpreting Metrics Responsibly

Suppose a team finishes **12 items in three weeks**. Average throughput in that period is **4 items/week** under that Done definition. You still cannot conclude:

- 20 new items will definitely finish in five weeks.
- Team A is twice as productive as Team B because Team B closed four stories.
- Every feature should split into tiny tickets solely to boost throughput.
- Dropping tests helps the company create value faster.

Check item sizing, weekly variance, quality rules, urgent interrupts, and product outcomes. Probabilistic forecasts via SLE or simulation require **clean historical data and explicit assumptions**.

### 15.2. Which Metrics Can a Hybrid Team Use?

A **Scrum Team using Kanban and XP practices** can:

- Use **Sprint Goal** to anchor daily decisions.
- Watch **work item age** to spot which items need help first.
- Enforce **Definition of Done** and automated tests to guard quality.
- Track **cycle time** to identify wait-reduction opportunities.
- Use **Sprint Review feedback and usage data** to choose what comes next.

What matters is not collecting every chart, but **using data to make better decisions** without hiding risks or dodging product accountability.

## 16. Practical Roadmap to Trial Combined Practices in One Team

Controlled improvement never needs a proclamation that "next month the whole company switches frameworks." Use small improvement loops.

### Step 1. Diagnose the Current Bottleneck

Write a specific statement:

> "Stories finish coding yet wait days for integration testing; access-control bugs surface late, slowing learning-feature delivery."

Never write vague claims like "our Scrum is broken" or "we need Kanban."

### Step 2. Identify What Must Stay Protected

- Product goals and priority authority.
- Quality standards, access controls, and compliance duties.
- Mandatory Scrum components if claiming Scrum.
- Operational capabilities needing protection.
- Data sources for flow and release telemetry.

### Step 3. Pick a Few Practices Targeting Root Causes

For example:

- Kanban: expose **Awaiting Testing** and cap active work WIP.
- XP: add **early API tests** and dev–QA pairing.
- Lean: remove empty handoff steps adding zero new information.
- Scrum: use **Daily Scrum to adapt plans toward Sprint Goal** and Retrospective to inspect results.

Avoid changing ten variables at once so cause and effect stay discernible.

### Step 4. Record Policy and Hypothesis

```text
Problem:
  Stories stall in testing queues; integration defects surface late.

Hypothesis:
  Lowering WIP and running early API checks cuts queues without raising defects.

Experiment:
  Apply team-agreed WIP limits, finish open stories before pulling new ones,
  and automate core API checks.

Unchanged guards:
  Sprint Goal, DoD, security rules, and current Scrum accountabilities.

Signals to watch:
  Blocked story age, cycle time, severe bugs, Increment readiness, learner outcomes.

Review point:
  After enough cycles for initial evidence, distinguishing short-term noise
  from real shifts.
```

This is an **illustrative template**, not a mandatory Scrum, Kanban, or XP ritual.

### Step 5. Observe Impacts and Feedback

If cycle time shrinks while permission bugs climb, **re-examine quality**. If low WIP drops throughput sharply due to tester scarcity, inspect capacity bottlenecks and collaboration instead of forcing people to wait idle.

If nothing improves, revise the hypothesis. An added practice **never becomes sacred** just because it sits in a wiki.

### Step 6. Document Long-Term Agreements Clearly

Record transparently:

- **What belongs to Scrum** (if used).
- **What are Kanban workflow policies**.
- **What are XP engineering practices**.
- **What are product/organizational constraints**.
- **What remains an active experiment** with review triggers.

This helps new joiners understand the system without misattributing every local rule to a framework.

## 17. Common Misconceptions When Comparing Methods

### "Scrum is better than Kanban because it has Sprints and clear roles"

No general rule says so. Scrum creates empirical structure; Kanban optimizes flow. Product teams needing shared goals often benefit from Scrum; continuous support streams often benefit from Kanban. **Context and execution skill** matter far more than labels.

### "Kanban is just Scrum without meetings"

False. Kanban centers on workflow, pull, WIP, explicit policies, flow metrics, and improvement. Deleting Scrum events does not create Kanban.

### "XP just means writing unit tests"

False. XP integrates **mutually reinforcing practices**, from communication and simple design to testing, CI, refactoring, pair programming, and small releases. A handful of unit tests rarely protects full behavior and quality.

### "Lean means cutting staff and deleting steps"

False. Waste is **anything creating no value or causing needless delay** across the whole system. Needed testing, security, and discovery preserve value and lower long-term risk.

### "An MVP lets us ship a buggy release"

MVP in Lean Startup means **validated learning with proportional investment**, never excusing data corruption, broken permissions, or unsafe software.

### "Scrum mandates story points; Kanban forbids estimation"

Both are false. The Scrum Guide requires no story points; Kanban does not ban estimation. Teams choose forecasting methods fitting their data and decisions.

### "Kanban always pulls the newest urgent item first"

Kanban requires **explicit selection and pull policies**. Letting every ask cut ahead regardless of WIP and opportunity cost destabilizes flow.

### "DevOps means everyone must deploy continuously"

DevOps/Continuous Delivery strengthens safe delivery capability and operational learning; **release decisions** still weigh product, risk, and policy. Continuous Delivery does not mandate Continuous Deployment.

### "More practices equals more Agile"

A team can stack Scrum, Kanban, XP, OKRs, Lean Startup, DORA, and dozens of charts while delivering **zero usable software or customer feedback**. Pick practices **sufficient to solve real problems**, not ceremonial clutter.

### "Quality issues can be traded for speed"

Buying speed by skipping needed tests or lowering DoD triggers rework, incidents, and lost trust. Real improvement inspects **flow, quality, and outcomes together**.

## 18. Applied Exercises

### Exercise A — Match Problems to Suitable Lenses

An organization observes:

1. The team doesn't know the Product Goal or who orders the backlog.
2. Support tickets sit for days merely waiting on testers.
3. Editing one API repeatedly breaks unrelated features.
4. Users ignore new features even though the team hit planned dates.
5. Verified software waits nearly two weeks to deploy.
6. Teams optimize separate KPIs, causing constant handoffs and rework.

Pick **the first approach lens to explore** for each observation, explain why, and name one concrete action:

| Observation | Suggested Primary Lens | One Concrete Action |
| --- | --- | --- |
| 1 | Scrum or clarifying product ownership. | Define Product Goal, priority authority, and clear accountabilities. |
| 2 | Kanban / Lean. | Visualize testing queue, track work item age, cap WIP. |
| 3 | XP. | Regression tests, CI, refactoring, stronger technical collaboration. |
| 4 | Lean Startup / Discovery. | Re-validate the problem and value hypothesis via experiments. |
| 5 | DevOps / Continuous Delivery. | Examine pipeline, release policy, testing, and recovery. |
| 6 | Lean. | Map value stream, eliminate empty handoffs, measure shared outcomes. |

These are **diagnostic starting points**. Real root causes often span multiple lenses.

### Exercise B — Compare Across Six Criteria

Fill out this table for **Scrum, Kanban, XP, and Lean**:

| Criterion | Scrum | Kanban | XP | Lean |
| --- | --- | --- | --- | --- |
| Core problem addressed | ... | ... | ... | ... |
| Work cadence | ... | ... | ... | ... |
| Signature rules or practices | ... | ... | ... | ... |
| Quality assurance | ... | ... | ... | ... |
| Fitting metrics | ... | ... | ... | ... |
| Common misuse | ... | ... | ... | ... |

**Requirement:** never write "Scrum requires story points," "Kanban is just a board," or "Lean is cutting costs." Anchor every entry in **actual goals, rules, and real evidence**.

### Exercise C — Design Collaboration for a Product Team

A Scrum Team building an online learning platform observes:

- Sprint Goals are fairly clear.
- User-flow completion rates lag because integration testing happens late.
- Code changes often cause regressions.
- Learners are rarely asked about new features.

Propose a plan for **a few work cycles**:

1. Which **Scrum elements must stay**?
2. Which two **Kanban practices** expose and shrink bottlenecks?
3. Which two **XP practices** protect quality?
4. What **Lean Startup / Discovery experiment** validates learner demand?
5. Which **outcome, flow, and quality metrics** will evaluate progress?
6. What triggers **stopping or adjusting** the experiment?

### Exercise D — Choices for Support and Maintenance

A maintenance team handles daily bugs and asks with frequent urgent incidents. They lack a separate product-feature Product Goal yet hold service commitments.

Answer:

- Why does a Kanban workflow with explicit pull policies help?
- How does an SLE differ from a contractual SLA?
- How can urgent work be handled without turning everything into "expedite"?
- How can XP or DevOps cut repeat bugs and recovery times?
- When should the team add periodic goal or priority reviews?
- Why **shouldn't the team be forced into Sprints just to prove they are "Agile"**?

### Exercise E — Evaluating an Experiment with Data

A team trials WIP limits and automated API tests. After a period, they see:

- Median cycle time fell.
- Throughput barely moved.
- One permission-defect type keeps recurring.
- Learners receive updates earlier, yet course completion rates barely changed.

Write a **cautious analysis avoiding premature causation**:

1. What may have improved in flow?
2. What remains **unproven** about quality and outcomes?
3. What further evidence is needed?
4. What should the next experiment target?
5. How do you communicate results fairly to stakeholders?

**Guidance:** better flow can still help even with flat throughput, yet defects persist and user impact remains unclear. Check item mix, sizes, staffing, work types, and measurement consistency; never credit one tool solely from before/after differences.

### Exercise F — Distinguish Rules from Optional Choices

Tag each statement as **true of the source**, **true if treated as optional**, or **false / misconception**:

1. The Scrum Guide requires a Sprint Goal and Definition of Done.
2. Every Scrum Team must use Planning Poker and Fibonacci numbers.
3. Kanban can be layered onto existing workflows.
4. A Kanban team never estimates or plans.
5. XP includes techniques like TDD, pair programming, refactoring, and CI.
6. Lean emphasizes value and cutting waste, not reducing quality.
7. Lean Startup applies only to startup companies.
8. DSDM pairs with MoSCoW, yet the Scrum Guide does not mandate MoSCoW.
9. Sprint Review is the sole release gate in Scrum.
10. DevOps simply means using a CI/CD pipeline tool.

**Guidance:** 1, 3, 5, 6, 8 hold within their respective scopes; 2, 4, 7, 9, 10 are misconceptions. Explain **why** rather than memorizing answers.

### Self-Assessment Table

| Question | Sign of Sound Understanding |
| --- | --- |
| Distinguish Agile from specific methods? | Treats Agile as values/principles without forcing one ceremony set everywhere. |
| Explain Scrum accurately? | Cites goals, accountabilities, events, artifacts, and commitments. |
| Explain Kanban accurately? | Cites DoW, WIP/pull, flow metrics, improvement, and explicit policies. |
| Explain XP accurately? | Cites technical quality and feedback practices, not a single test type. |
| Explain Lean accurately? | Cites value and whole-stream view, not cutting arbitrary steps. |
| Understand related approaches? | Separates discovery, delivery, flow, and operations. |
| Choose by context? | States problem, hypothesis, constraints, metrics, and verification plan. |
| Protect quality? | Refuses to use methods to excuse bugs, lower DoD, or skip compliance. |

## 19. Core Takeaways

1. **Agile is a foundation of values and principles**, not mandatory meetings, tools, or charts.
2. **Scrum** centers on an empirical framework creating value through Product Goal, Sprint Goal, and DoD-compliant Increments with defined accountabilities, events, and artifacts.
3. **Kanban** centers on workflow: explicit workflow definition, policies, WIP, pull, work item age, throughput, cycle time, and continuous improvement.
4. **XP** centers on building high-quality, easily changeable software: TDD, pair programming, CI, refactoring, simple design, and fast feedback.
5. **Lean** asks what value is and where the whole stream wastes effort—never skipping tests or slashing headcount.
6. **Lean Startup** tests **what is worth building**, while **DevOps/Continuous Delivery** brings verified changes safely to users with operational feedback.
7. **Scrumban, Crystal, FDD, DSDM, and Product Discovery** add useful lenses; never confuse local conventions or hybrid labels with official Scrum Guide rules.
8. **No single approach fits every team.** Choose based on problem type, uncertainty, work profile, capability, quality policies, dependencies, and user goals.
9. **Combine purposefully:** protect real commitments of adopted methods, add practices fixing real bottlenecks, and measure outcomes.
10. **Value, quality, and learning capability** are the real goal; meeting counts, story points, throughput, or deploy numbers are supporting signals, never the destination.

When facing "Scrum vs. Kanban vs. XP vs. Lean?", reframe the question:

> **"Where are we struggling—understanding needs, deciding value, building software, getting it to users, or learning from feedback—and what is the smallest practice that improves it with clear evidence?"**

## References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — Agile values and principles.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — official definition of Scrum Team, Sprint, events, artifacts, and commitments.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/) — Kanban strategy, Definition of Workflow, WIP, SLE, and flow metrics.
- [Kanban University](https://kanban.university/) — Kanban Method materials on starting from current workflows and evolutionary change.
- Kent Beck, *Extreme Programming Explained: Embrace Change* (1999), Addison-Wesley; Kent Beck and Cynthia Andres, 2nd ed. (2004) — XP values, principles, and practices.
- [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/) — foundational XP overview.
- James P. Womack and Daniel T. Jones, *Lean Thinking* (1996) — value, value streams, flow, pull, and perfection.
- Mary and Tom Poppendieck, *Lean Software Development: An Agile Toolkit* (2003) — translating Lean principles to software development.
- Eric Ries, *The Lean Startup* (2011) — Build–Measure–Learn, hypothesis testing, and validated learning.
- [DORA / Google Cloud — DevOps Research and Assessment](https://dora.dev/) — research on software delivery and operational performance.
- Jez Humble and David Farley, *Continuous Delivery* (2010) — releasing software changes frequently and safely.
- Alistair Cockburn, *Crystal Clear: A Human-Powered Methodology for Small Teams* (2004) — Crystal mindset, collaboration, and context-driven methods.
- Stephen R. Palmer and John M. Felsing, *A Practical Guide to Feature-Driven Development* (2002) — domain modeling and feature-by-feature development.
- [Agile Business Consortium — DSDM](https://www.agilebusiness.org/) — foundational DSDM and MoSCoW prioritization resources.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/) — expressing business examples with Given–When–Then.
