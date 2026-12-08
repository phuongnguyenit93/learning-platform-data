# Distinguishing Scrum Rules from Team-Added Practices

## Learning Objectives

After this lesson, you will be able to:

- Read the **2020 Scrum Guide** to distinguish what belongs to the definition of Scrum from what is merely **how one team chooses to enact Scrum**.
- State the core components accurately: **the Scrum Team with three accountabilities**, **five events**, **three artifacts**, and **three commitments attached to artifacts**.
- Distinguish common practices that are **not mandated by the Scrum Guide**, such as story points, Planning Poker, velocity, burndown charts, Jira, Definition of Ready, fixed-schedule refinement meetings, and XP techniques.
- Identify whether an internal rule **supports** Scrum, is merely an **optional convention**, or **conflicts** with the Scrum framework.
- Build suitable collaboration practices for an online learning platform team while still protecting the **Sprint Goal**, **Definition of Done**, and creation of **usable Increments**.
- Select and evaluate complementary practices based on real outcomes, responsiveness, and quality rather than following mechanical rituals.

## 1. Two Easily Confused Questions: “What Does Scrum Mandate?” and “What Does My Team Do?”

In practice, we often hear:

> “According to Scrum, every story must have story points, the burndown must be updated daily, and work can only enter a Sprint when it meets Definition of Ready.”

This statement bundles three potentially useful practices into **mandatory Scrum rules**. Yet the Scrum Guide prescribes neither story points, nor burndown charts, nor a separate Definition of Ready (DoR).

That does not mean teams cannot use them. A team may choose them because they help with planning, clarifying requirements, or making workflow transparent. The mistake is **equating local conventions with the structure defined in Scrum**.

According to the **2020 Scrum Guide**, Scrum is a **lightweight framework** that helps people, teams, and organizations generate value through adaptive solutions for complex problems. Scrum has a defined structure; inside that structure, teams can employ various techniques and methods.

Therefore, three categories must be distinguished:

| Category | Identification Criterion | Examples |
| --- | --- | --- |
| **Scrum component, rule, or accountability** | Defined in the Scrum Guide as part of the framework; must be respected when stating the team is using Scrum. | Sprint; Sprint Goal; Product Owner; Increment; Definition of Done. |
| **Team-added practice** | Not mandated by the Scrum Guide; the team chooses, modifies, or drops it based on need. | Planning Poker; story cards; Jira boards; WIP limits; TDD; burndown charts. |
| **Internal rule risking conflict with Scrum** | Can defeat an event's purpose, distort accountability, or prevent creating compliant Increments. | Management forcing daily Sprint Goal changes; declaring an Increment “Done” before meeting DoD. |

A policy may be **mandatory by organization or law** yet **not prescribed by Scrum**. For example, a personal-data review process may be legally or corporately mandatory. When teaching or assessing Scrum, clearly state **the source of the requirement** instead of attributing every external constraint to Scrum.

> **Practical principle:** When someone says “Scrum requires doing X,” look for X in the Scrum Guide; if it isn't there, ask what problem X solves and whether it preserves Scrum's purpose, accountabilities, and commitments.

## 2. The Core to Preserve: Empiricism, Values, and the Scrum Framework

Scrum is founded on **empiricism** and lean thinking. In the Scrum Guide's framing, decisions rest on what is observed, and practices must help reduce waste to focus on essentials.

Three empirical pillars:

1. **Transparency:** the state of work, product, and commitments must be clear enough that everyone understands the same thing.
2. **Inspection:** frequently examining artifacts and progress toward goals to detect undesirable variances or problems.
3. **Adaptation:** adjusting practices or expected outcomes promptly when information reveals an unacceptable state.

The five Scrum Values are **Commitment, Focus, Openness, Respect, and Courage**. These values guide behavior when the team makes decisions and collaborates; they are not a personality scorecard for rating individuals.

### 2.1. Structural Overview of Scrum

| Component Group | Components Defined by the Scrum Guide | Meaning |
| --- | --- | --- |
| **Scrum Team** | One **Product Owner**, one **Scrum Master**, and **Developers**. | A small, cross-functional, self-managing team focused on the Product Goal. |
| **Events** | **Sprint**, **Sprint Planning**, **Daily Scrum**, **Sprint Review**, **Sprint Retrospective**. | Create a cadence of transparency, inspection, and adaptation; the Sprint contains all other events. |
| **Artifacts** | **Product Backlog**, **Sprint Backlog**, **Increment**. | Represent work and value in an inspectable manner. |
| **Commitments** | **Product Goal** for Product Backlog; **Sprint Goal** for Sprint Backlog; **Definition of Done** for Increment. | Clarify objectives and quality standards to measure progress. |

A vital rule: **never treat Scrum components as optional like complementary techniques**. The Scrum Guide presents Scrum as a framework of interconnected parts; removing core parts alters what is called Scrum.

Conversely, **Scrum purposefully does not prescribe detailed software development practices**. Teams choose design techniques, programming languages, testing tools, and deployment processes suited to their product.

### 2.2. Diagram of Relationships Across Goals, Work, and Useful Software

```mermaid
flowchart TD
    P[Product Goal] --> PB[Product Backlog]
    PB --> SP[Sprint Planning]
    SP --> SG[Sprint Goal]
    SP --> SB[Sprint Backlog]
    SG --> E[Sprint: implement, inspect, and adapt]
    SB --> E
    E --> INC[Increment meeting Definition of Done]
    INC --> SR[Sprint Review: inspect product and context]
    SR --> PB
    E --> DS[Daily Scrum: inspect progress toward Sprint Goal]
    DS --> SB
    E --> RET[Sprint Retrospective: improve way of working]
    RET --> E
```

The diagram only illustrates information loops, **not a strict sequential process**. The Sprint Review is not a mandatory release gate; multiple Increments can occur within a Sprint and releases can happen before the Sprint Review. Events follow Scrum rules, yet collaboration and improvement are not confined strictly inside events.

## 3. Accountabilities: Three Accountabilities, Not a Chain of Departments

The 2020 Scrum Guide calls **Product Owner**, **Scrum Master**, and **Developers** **accountabilities** inside a Scrum Team. These are not simply three corporate job titles, much less three departments handing work back and forth.

### 3.1. Product Owner

**Per the Scrum Guide:**

- Accountable for maximizing product value resulting from Scrum Team work.
- Accountable for effective Product Backlog management, including developing and communicating the Product Goal, creating/communicating Product Backlog Items, ordering them, and ensuring the backlog is transparent, visible, and understood.
- May **delegate parts of backlog management work**, while remaining accountable for the outcome.
- The Product Owner is **one person**, not a committee. People wanting to change the Product Backlog need to convince the Product Owner.

**Not mandated by Scrum:**

- The Product Owner must personally write every user story.
- The Product Owner must approve every commit, line of code, or assign tasks to each Developer.
- The Product Owner must hold an official “Product Manager” title on the HR org chart.
- Every Product Owner decision must use a multi-tier sign-off form.

**Example:** on an online learning platform, the Product Owner prioritizes “Resume learning” ahead of “Custom certificates” based on learner behavior evidence. The team can collaborate on writing stories and acceptance criteria; ordering the backlog remains the Product Owner's accountability.

### 3.2. Developers

**Per the Scrum Guide:** Developers are the people in the Scrum Team committed to creating any aspect of a **usable Increment** each Sprint. They are accountable for creating the Sprint plan (Sprint Backlog), instilling quality via DoD, adapting their plan daily toward the Sprint Goal, and holding each other accountable as professionals.

**Common misconceptions:**

- “Developers” in Scrum **does not mean only programmers**. Testers, UX, data analysts, designers, security, or operations members can be Developers when directly contributing to creating the Increment.
- Developers **do not receive a fixed detailed plan handed down by management**; they self-manage how selected items become an Increment.
- One person may lean toward backend and another toward testing. **Cross-functional** means the team collectively holds the skills, not that everyone must master everything.

**Example:** to deliver course enrollment, Developers collaborate on design, APIs, UI, access-control testing, and integration. Nobody can declare the Increment finished simply because their own specialty task is done while the enrollment flow cannot yet be used.

### 3.3. Scrum Master

**Per the Scrum Guide:** The Scrum Master is accountable for establishing Scrum as defined in the Scrum Guide and for the **Scrum Team's effectiveness**. The Scrum Master serves the Scrum Team, Product Owner, and organization through coaching, support, impediment removal, and ensuring Scrum events are positive, productive, and within timeboxes.

**Not mandated:**

- The Scrum Master must be a project manager assigning tasks, scoring individual KPIs, or approving timesheets.
- The Scrum Master must chair and speak for Developers in every Daily Scrum.
- The Scrum Master must personally solve every technical issue; the Scrum Master helps remove impediments, while the team stays proactive over how work is done.

### 3.4. One Scrum Team, Not Competing Sub-Squads

According to the Scrum Guide, **a Scrum Team has no sub-teams or internal hierarchies as a mechanism to divide Scrum accountabilities**. The team focuses on a shared goal, typically **10 or fewer people**; if it grows too large, consider reorganizing into cohesive Scrum Teams on the same product sharing the Product Goal, Product Backlog, and Product Owner.

This does not forbid an organization from having tech leads, mentors, or specialists. Yet those titles **must not distort self-management or Developers' and the Product Owner's accountabilities** inside the Scrum Team.

## 4. Scrum Events: What Is Prescribed vs. Optional Facilitation

The Scrum Guide defines **five events**. Events create formal opportunities to **inspect and adapt**; teams can still coordinate work outside events whenever needed.

| Event | Content / Limit Belonging to Scrum | What the Team Chooses Freely |
| --- | --- | --- |
| **Sprint** | Fixed-length cadence of **one month or less**; a new Sprint starts immediately after the previous one; all work toward the Product Goal occurs within Sprints. | Choosing one- or two-week Sprints, progress visualization style, technical implementation. |
| **Sprint Planning** | Initiates the Sprint; whole Scrum Team collaborates on why the Sprint is valuable, what can be Done, and how; timeboxed to **8 hours max** for a 1-month Sprint, usually shorter for shorter Sprints. | Planning templates, slicing techniques, tools, forecasting methods, task recording. |
| **Daily Scrum** | **15-minute** event for Developers focusing on progress toward Sprint Goal and adapting Sprint Backlog; same time and place every working day of the Sprint to reduce complexity. | Walking the board, goal-based discussion, how blockers are recorded. |
| **Sprint Review** | Inspects Sprint outcome and determines next adaptations with stakeholders; timeboxed to **4 hours max** for a 1-month Sprint, usually shorter for shorter Sprints. | Demo format, user groups invited, usage data, discussion structure. |
| **Sprint Retrospective** | Scrum Team plans ways to increase quality and effectiveness; concludes the Sprint; timeboxed to **3 hours max** for a 1-month Sprint, usually shorter for shorter Sprints. | Start/Stop/Continue, 4Ls, dot voting, how improvement actions are logged. |

### 4.1. Sprint: Fixed Timeframe, Not a Freeze-Everything Contract

During a Sprint:

- No changes are made that would **endanger the Sprint Goal**.
- **Quality does not decrease**.
- The Product Backlog is **refined as needed**.
- Scope may be clarified and renegotiated with the Product Owner as more is learned.

Therefore, saying “Scrum forbids any change to work mid-Sprint” is **false**. Conversely, saying “whenever a new request arrives, immediately change the Sprint Goal” is also **false**. The Sprint Goal provides focus; scope details can adapt within that boundary.

**Cancelling a Sprint:** only the **Product Owner** has the authority to cancel a Sprint if the Sprint Goal becomes obsolete, per the Scrum Guide. This is not a routine scope-management tool for changing minds mid-way.

### 4.2. Sprint Planning: Three Topics, Not a Mandatory Story Point Form

Sprint Planning addresses three topics:

1. **Why is this Sprint valuable?** The Scrum Team collaborates to define a meaningful Sprint Goal.
2. **What can be Done this Sprint?** Developers select Product Backlog Items through discussion with the Product Owner, considering past performance, capacity, and DoD.
3. **How will the chosen work get done?** Developers plan execution to create an Increment meeting DoD.

The Scrum Guide notes breaking Product Backlog Items into smaller work items of one day or less, yet **how to decompose is up to Developers**, not a rule requiring exact eight-hour tasks.

There is no requirement to lock story points, fill an Excel sheet, or allocate exact hours per person. Forecasting techniques can make plans transparent, yet never replace crafting a Sprint Goal and an adaptable plan.

### 4.3. Daily Scrum: A Developers' Event, Not a Management Status Call

The purpose is to **inspect progress toward the Sprint Goal** and adapt the plan as needed. The Scrum Guide **does not require** everyone to answer the three questions “what I did yesterday, what I'll do today, what impediments I have” in a circle.

An effective facilitation approach can walk the Sprint Backlog from the goal to blocked items. If the PO or Scrum Master is **actively working on items in the Sprint Backlog as Developers**, they participate in the Daily Scrum as Developers; otherwise this event must not turn into Developers reporting status to a manager.

If a topic requires deep discussion, relevant members can follow up right after the Daily Scrum to preserve its purpose and timebox.

### 4.4. Sprint Review: Inspecting Product, Context, and Next Steps

The Scrum Guide describes the Sprint Review as a working session with stakeholders, not merely a **demo to request sign-off**. The team discusses goals, accomplishments, environmental changes, new insights, and adjusts the Product Backlog if needed.

**Releasing does not have to wait for the Sprint Review.** A usable Increment may be delivered to stakeholders before the Sprint concludes. The Review is not a gate deciding whether software may be released.

### 4.5. Sprint Retrospective: Practical Improvement, Not Only Sharing Feelings

The Scrum Team inspects how the last Sprint went with regards to individuals, interactions, processes, tools, and DoD, then picks the most impactful improvements. They may add improvements to the next Sprint's Sprint Backlog, though the Scrum Guide **does not prescribe** a specific meeting format, vote count, or template.

Example: if items repeatedly wait for testing, the team tries writing acceptance criteria earlier, pairing on tests, and reducing open work; next Sprint they inspect cycle time and late-found defects to evaluate.

## 5. Artifacts and Commitments: Never Confuse DoD with DoR

Scrum has **three artifacts**, and each artifact contains **one commitment** to clarify what is inspected and focus on goals.

### 5.1. Product Backlog and Product Goal

The **Product Backlog** is an emergent, ordered list of what is needed to improve the product; it is the **single source of work** undertaken by the Scrum Team. The **Product Goal** is a long-term objective for the Scrum Team in the Product Backlog, giving direction to ordering decisions.

Teams may express Product Backlog Items as user stories, bugs, technical experiments, or other meaningful forms; Scrum does not mandate the template:

> “As a [role], I want [feature], so that [value].”

The user story format encourages conversation, yet **is not a Scrum requirement**. The Product Owner is accountable for ordering; refining the Product Backlog happens continuously as new understanding emerges.

**Backlog refinement** is an activity described in the Scrum Guide—**not one of the five Scrum events** and carrying no separate mandatory timebox like the Daily Scrum. A team can spend 45 minutes weekly, discuss on demand, or refine continuously. What matters is keeping the backlog transparent and clear enough to select work appropriately.

### 5.2. Sprint Backlog and Sprint Goal

The **Sprint Backlog** comprises the **Sprint Goal (why)**, **selected Product Backlog Items (what)**, and **Developers' actionable plan (how)**. Developers create and update the plan as more is learned during the Sprint.

The **Sprint Goal** is the single objective for the Sprint, helping the team focus and giving flexibility to negotiate work details to reach the outcome. A task board can support the Sprint Backlog, yet **a task board does not replace the Sprint Goal**.

Example:

- Sprint Goal: “Learners enrolled in a free course can open the first lesson.”
- Candidate items: handle valid enrollment, grant access after enrollment, UI to open first lesson, check duplicate cases.
- Execution tactics such as splitting backend/frontend tasks, pairing, or tool allocation are decided by Developers.

### 5.3. Increment and Definition of Done

An **Increment** is a concrete stepping stone toward the Product Goal. It is additive to all prior Increments, verified to work together, and must be **usable**. Multiple Increments may be created within a Sprint; every Increment must meet the **Definition of Done**.

The **Definition of Done (DoD)** is a formal description of the state of the Increment when it meets the quality measures required for the product. If an organization has a minimum DoD, Scrum Teams must follow it; otherwise the Scrum Team creates an appropriate DoD. When multiple Scrum Teams work on one product, they must **mutually define and comply with the same DoD**.

If a Product Backlog Item does not meet DoD, it **cannot be part of an Increment**, cannot be presented at Sprint Review as complete under that standard, and returns to the Product Backlog for future consideration.

DoD is not a “box-checking exercise.” For example, with an enrollment feature:

- Enrollment behavior is verified against acceptance criteria.
- No duplicate enrollments are created under defined rules.
- Access permissions and learner data are tested proportionally to risk.
- Code is integrated, relevant tests pass, and the software build is usable.
- Required operational and observability standards are met.

Specific conditions depend on product and organization. Scrum **mandates the concept of DoD**, without prescribing one identical technical test checklist for every system.

### 5.4. Definition of Ready Differs from Definition of Done

Some teams define a **Definition of Ready (DoR)**—for instance, items must state clear value, include acceptance examples, have few unresolved dependencies, and be small enough to consider in Sprint Planning.

- **DoD is a commitment defined by the Scrum Guide** for the Increment.
- **DoR is not an artifact, commitment, or mandatory gate in Scrum**.
- A readiness checklist can help spot vague requests; yet if turned into rigid bureaucracy stopping the Product Owner from collaborating, blocking Developers from deciding, or locking the backlog for weeks, it can **hinder adaptability**.

DoR can never substitute for DoD: a story clear enough to start does not prove it has the quality to be considered complete.

## 6. Comparison Table: “Mandated by Scrum” or “Team Choice”?

The table below helps prevent spreading local conventions as Scrum rules.

| Commonly Heard Claim | Accurate Classification | Brief Explanation |
| --- | --- | --- |
| “Must have Product Owner, Scrum Master, and Developers.” | **Belongs to Scrum** | The three accountabilities inside a Scrum Team. |
| “Must have Product Goal, Sprint Goal, and Definition of Done.” | **Belongs to Scrum** | The three commitments attached to the three artifacts. |
| “Sprints must be exactly two weeks long.” | **Optional within Scrum bounds** | Sprints have a fixed length of **one month or less**; two weeks is a common choice. |
| “Must hold Daily Scrum.” | **Belongs to Scrum** | One of the five events, **15 minutes** for Developers. |
| “Daily must answer three questions.” | **Optional** | Purpose is inspecting Sprint Goal progress and adapting plan; Scrum prescribes no three questions. |
| “Must use Jira/Azure DevOps/Trello.” | **Optional** | Scrum does not prescribe tool vendors. |
| “Must write every item as a user story.” | **Optional** | User stories help express needs, yet are not mandatory. |
| “Must use story points and Fibonacci.” | **Optional** | Scrum prescribes no point scale or estimation method. |
| “Must use Planning Poker to estimate.” | **Optional** | Discussion technique that can help, not a Scrum event. |
| “Must track velocity across Sprints.” | **Optional** | Can assist forecasting, yet not a rule; do not compare velocity across teams with different scales. |
| “Must maintain a burndown/burnup chart.” | **Optional** | Can aid transparency; does not replace real inspection and adaptation. |
| “Must have a Definition of Ready.” | **Optional** | Not a commitment in the Scrum Guide. |
| “Refinement is the sixth event with a fixed timebox.” | **Incorrect about Scrum structure** | Refinement is an ongoing activity, not one of the five Scrum events. |
| “Must hold Sprint Review.” | **Belongs to Scrum** | Inspects outcomes and adapts with stakeholders. |
| “Release only after Sprint Review.” | **Not a Scrum rule** | Increments may be released prior to Review; Review is not a release gate. |
| “Must deploy to production at the end of every Sprint.” | **Not a Scrum rule** | Must create a **usable Increment meeting DoD**; releasing is a product-appropriate decision. |
| “Must hold Sprint Retrospective.” | **Belongs to Scrum** | Event to improve quality and effectiveness. |
| “Must use TDD, pair programming, CI/CD.” | **Optional** | Engineering practices can help build quality Increments, not mandated by the Scrum Guide. |
| “Must limit WIP numerically on every column.” | **Optional** | Kanban technique that can complement when helpful. |
| “No scope adjustments allowed during a Sprint.” | **Incorrect** | Scope can be clarified and renegotiated with the Product Owner as learning grows, without endangering Sprint Goal. |
| “Scrum Master assigns tasks to individual Developers.” | **Not a rule; risks conflict** | Developers self-manage execution and own the Sprint Backlog. |
| “A story below DoD still counts as a completed Increment.” | **Contradicts Scrum** | Failing DoD means it is not part of an Increment. |
| “Product Owner is an approval committee.” | **Contradicts Scrum definition** | PO is one person, not a committee. |

**How to use the table:** when adopting a complementary practice, ask whether it helps the team improve transparency, inspection, and adaptation—or merely generates reports without raising value and quality.

## 7. Three Decisions: Preserve, Tailor, or Remove

Not all added practices have equal effect. Categorizing avoids random changes.

### 7.1. Preserve Scrum's Core Elements

Example: the **Sprint Goal** is a required commitment. A team should not delete the Sprint Goal because “we already have a Jira board,” or turn the Daily Scrum into a weekly status call because it feels faster. Doing so breaks the integrity of the Scrum framework.

The team can flex **how goals are phrased and which tool records them**, yet the **purpose and existence of the commitment** must remain.

### 7.2. Tailor Supporting Practices

Example: a team uses Planning Poker to estimate; after several Sprints, they discover items are already small and pointing wastes time without improving forecasts. They can try **simple size bucketing** or throughput forecasting. Scrum does not mandate keeping Planning Poker.

Likewise, a team can replace a burndown chart with a workflow board and cycle time analysis if that exposes bottlenecks better. What matters is that artifacts stay **transparent** and the team keeps **inspecting and adapting** per Scrum.

### 7.3. Remove or Fix Conflicting Rules

Example: a rule stating “every story must be signed off by management before Developers can start, and management may change the Sprint Goal anytime” creates queues, weakens self-management, and conflicts with the Sprint Goal.

The team must clarify decision boundaries. If the enterprise has mandatory steps for audit, legal, or risk compliance, the team cannot skip them. Yet they can **bring required checks earlier**, automate appropriate parts, or design approval paths that do not obstruct Scrum accountabilities.

## 8. Real-World Example: An Online Learning Platform Team

Suppose a Scrum Team consists of a Product Owner, Scrum Master, and Developers with frontend, backend, testing, UX, and operations capabilities. The current Product Goal is:

> **Enable new learners to find, enroll in, and start an introductory Java course on their own.**

### 8.1. Parts Belonging to Scrum Structure

| Element | Illustration |
| --- | --- |
| **Product Goal** | New learners complete the onboarding-to-first-lesson journey independently. |
| **Product Backlog** | Ordered items such as browsing courses, viewing prerequisites, enrolling, opening first lesson, error handling, and UX improvements. |
| **Sprint** | Team picks two-week Sprints, within the one-month limit. **Two weeks is a choice**, while the Sprint is a Scrum component. |
| **Sprint Goal** | “Learners who select a free course can enroll validly and open the first lesson.” |
| **Sprint Backlog** | Sprint Goal + selected items + Developers' plan to reach an Increment. |
| **Daily Scrum** | Developers inspect progress toward the goal and adapt their plan. |
| **Increment and DoD** | Enrollment flow works, is integrated, tested, and enforces appropriate access controls. |
| **Sprint Review** | Discusses the working build and needed adjustments with users and stakeholders. |
| **Sprint Retrospective** | Team examines why integration testing lagged and selects improvements for next cycle. |

A Sprint Goal **is not a list of every task**. If the team finds it must adjust how enrollment confirmations are displayed to achieve the goal, they can negotiate details with the Product Owner. Yet they cannot mark software with broken access controls “Done” just to keep a burndown chart looking good.

### 8.2. Team-Added Practices

The team decides to try for two Sprints:

- **User stories** to express learner needs instead of bare feature titles.
- **Given–When–Then** to clarify enrollment and duplicate-prevention behavior.
- **Planning Poker** for hard-to-compare items, without forcing points on every item.
- **Jira** to store the Product Backlog and Sprint Backlog because the company uses it.
- **WIP limits** on the in-progress column to curb starting too many items at once.
- **Automated testing and CI** to catch regressions and maintain Increment quality.
- **Burndown or flow charts** only if they genuinely help spot bottlenecks.

These choices **do not become Scrum rules** just because the team uses them. The team can keep, modify, or drop them after observing their effect, provided core Scrum elements and purposes stay intact.

### 8.3. Two Policies Prone to Conflict

**Policy A:** “If UI is complete yet tests haven't run, mark the story Done; QA will handle it next Sprint.”

Issue: if testing standards are part of DoD, that work **has not met DoD** and cannot count as a completed Increment. The team must fix status reporting and collaborate to finish end-to-end value slices.

**Policy B:** “Every morning, the Scrum Master assigns who works on each task, then asks each person to report hours to management in the Daily Scrum.”

Issue: the Daily Scrum turns into status reporting and Developers lose self-management over their plan. Developers should own creating and adapting work toward the Sprint Goal; if the business needs hours tracked for accounting, use an appropriate mechanism **separate from the purpose of the Daily Scrum**.

### 8.4. Feedback Loop from Release

After the first Increment, the team observes learners can enroll yet many miss the “Start learning” button. The Product Owner reorders the Product Backlog to prioritize improving entry into the lesson; Developers clarify criteria and select a suitable technical fix.

The team may use story mapping or quick interviews to investigate root causes. These are **optional practices supporting empiricism**, not new Scrum events. The core value is **evidence leading to better product decisions**.

## 9. Common Confusions When “Adopting Scrum”

### “Scrum = Meetings”

False. Scrum is a framework of accountabilities, events, artifacts, and commitments grounded in empiricism and values. Holding every scheduled meeting without a Product Goal, usable Increments, or DoD does not mean a team is practicing Scrum properly.

### “Every Team Must Have Higher Velocity Than Last Sprint”

Velocity is an optional metric built on team-specific point conventions. Pressuring higher velocity can cause **point inflation** or cherry-picking easy items for prettier charts. Scrum focuses on **value and the ability to create usable Increments**, not cross-team point scores.

### “Without DoR, You Cannot Hold Sprint Planning”

False. DoR can serve as a helpful checklist, yet is not a Scrum commitment. Product Backlog Items are ready when transparent enough for the team to select and execute with acceptable risk. Refinement remains continuous and Developers decide their own execution plan.

### “Sprint Review Is a Mandatory Sign-Off Meeting to Release”

False. Scrum requires Sprint Review to inspect outcomes and adapt. An Increment may reach users before the Review if it meets DoD and release prerequisites. Organizations may have compliance approvals of their own, yet should never call those rules of the Scrum Guide.

### “Scrum Master Is a Tech Lead and Project Manager”

Not the Scrum definition. One person may carry a corporate management title, yet the Scrum Master accountability is ensuring **Scrum is understood and enacted properly and the team is effective**. Assigning tasks, choosing technical designs, and planning belong to Developers; deciding value and ordering the Product Backlog belong to the Product Owner.

### “If Scrum Doesn't Mandate TDD, We Can Skip Testing”

False. Scrum does not dictate one **specific testing technique**, yet Increments must meet **DoD** and quality must not decrease during a Sprint. Teams must pick suitable methods to assure quality, safety, and usability for their context.

### “Every Scrum Team Must Have Exactly Three HR Job Titles”

Scrum defines **three accountabilities**, not a requirement that companies delete UX, QA, security, or DevOps job titles. One person may carry multiple skills; members participating in creating the Increment belong to Developers in the Scrum sense. What matters is transparent accountability and a cross-functional, self-managing team.

## 10. Choosing Complementary Practices Without Breaking Scrum

A team can run a short improvement cycle for a practice—for instance, testing a **WIP limit** to shrink test wait times:

1. **State the concrete problem:** stories linger in testing while the team starts too much new work.
2. **Check affected Scrum elements:** Sprint Goal, Developers, DoD, and Increment stay intact.
3. **Propose an optional practice:** cap active stories and prioritize finishing started work.
4. **Bound the experiment:** run for one or a few Sprints under observable conditions.
5. **Define evaluation signals:** cycle time, open item count, escaped defects, and Sprint Goal attainment.
6. **Inspect and adapt:** in Sprint Retrospective, see if the practice added value; keep, adjust, or drop.

```mermaid
flowchart TD
    A[Identify real problem] --> B{Belongs to Scrum Guide?}
    B -->|Yes| C[Preserve Scrum purpose and rules]
    B -->|No| D{Supports Scrum and constraints?}
    D -->|No| E[Do not apply or modify to remove conflict]
    D -->|Yes| F[Trial as optional practice]
    F --> G[Measure outcomes, quality, and coordination overhead]
    G --> H{Helpful?}
    H -->|Yes| I[Keep and tune with data]
    H -->|No| E
    I --> A
    C --> A
```

Complementary methods include **Kanban** techniques (visualizing flow, WIP, cycle time) or **XP** (TDD, pair programming, refactoring, CI). View these as **supporting practices inside the Scrum framework**, never excuses to drop the Product Owner, Sprint Goal, DoD, or Sprint Review.

### 10.1. Team Policies Should State the Source of Requirements

An example of writing clear policy boundaries:

```text
MANDATED BY SCRUM:
- Clear Sprint Goal in the Sprint Backlog.
- Developers adapt their plan to achieve the Sprint Goal.
- Increments must meet the Definition of Done.
- Conduct Scrum events for their intended purpose and within timeboxes.

TEAM PRACTICES CURRENTLY TRIALED:
- Use an electronic board to visualize the Sprint Backlog.
- Limit WIP in the active development column.
- Use Given–When–Then for tricky business rules.
- Track cycle time and regression bugs to evaluate improvements.

ORGANIZATIONAL / PRODUCT CONSTRAINTS:
- Protect learner data and access permissions per applicable policies.
- Gate deployments when changes affect production systems.

REVIEW POINT:
- After every Sprint, the team inspects whether added practices remain genuinely helpful.
```

This text **illustrates categorization**, not a Scrum config file or universal policy template.

## 11. Practical Audit Table: Is the Team Confusing Conventions with Scrum?

Use these questions in a lightweight review. The goal is spotting improvement opportunities, not scoring or blaming individuals.

| Question | What to Inspect |
| --- | --- |
| Is the Product Backlog clearly ordered and tied to the Product Goal? | Distinguish a task list from value-based decisions. |
| Does the Product Owner have real authority over backlog ordering? | If a committee overrides every choice, is accountability blurred? |
| Do Developers create and adapt the Sprint Backlog? | Or is a rigid daily plan handed down by management? |
| Does the Sprint have a guiding Sprint Goal? | Or just a pile of unrelated tasks? |
| Does the Daily Scrum help Developers inspect and adapt? | Or is it mainly reporting to managers? |
| Are usable Increments meeting DoD produced? | Or does “Done” mean code-complete with testing pushed to next cycle? |
| Does the Sprint Review generate feedback that adapts the backlog? | Or is it just a one-way showcase? |
| Does the Sprint Retrospective select and verify improvements? | Or does the team repeat the exact same problems Sprint after Sprint? |
| Are story points, burndown, Jira, or DoR treated as optional conventions? | Are they solving real issues or becoming empty obligations? |
| Are organizational constraints attributed to their actual source? | Or are compliance/sign-off steps misattributed to Scrum? |

A team can hold every event and still be ineffective if artifacts lack transparency, quality goes unprotected, or feedback never changes behavior. Conversely, a team strong in engineering, Kanban, or XP that intentionally drops core elements **should not call it full Scrum**; they may be practicing another valuable Agile approach.

## 12. Applied Exercises

### Exercise A — Classify 12 Statements

Label each statement:

- **S:** belongs to Scrum structure/rules.
- **T:** optional team practice.
- **X:** contradicts Scrum definition or misattributed to Scrum.

| No. | Statement |
| ---: | --- |
| 1 | A Sprint lasts one month or less. |
| 2 | Every Product Backlog Item must have story points. |
| 3 | A Scrum Team consists of a Product Owner, Scrum Master, and Developers. |
| 4 | Every Daily Scrum must go through three questions. |
| 5 | Definition of Done is the commitment attached to the Increment. |
| 6 | Sprint Review is a mandatory gate before every release. |
| 7 | A team may use Jira to manage its backlog. |
| 8 | The Product Owner is a committee of business and IT department heads. |
| 9 | Backlog refinement is a Scrum event with a mandatory 2-hour weekly timebox. |
| 10 | Developers proactively create and adapt the Sprint plan. |
| 11 | A team may add TDD and CI to protect quality. |
| 12 | An item failing DoD still counts as a completed Increment if management agrees. |

**Reference answers:** 1–S, 2–T, 3–S, 4–T, 5–S, 6–X, 7–T, 8–X, 9–X, 10–S, 11–T, 12–X.

Note on statements 2 and 4: story points and the three questions themselves are **optional practices**, yet if someone asserts “Scrum mandates them,” the **attribution** is wrong. In the exercise, label T highlights the practice's nature; learners should note that claiming it is mandatory is incorrect.

### Exercise B — Fixing an Internal Policy

A team has the policy:

> “The Scrum Master assigns tasks at the start of the Sprint. The Daily Scrum is a status report to management each morning. Every story must have at least one story point value. Code checked by a programmer suffices to move to Done; system testing happens next Sprint.”

Rewrite the policy so that:

1. Developers own creating and updating the Sprint Backlog and coordinating toward the Sprint Goal.
2. The Daily Scrum is a Developers' progress inspection, not individual upward reporting.
3. Estimation is used where helpful, not mislabeled as a Scrum rule.
4. DoD and the Increment protect testing, integration, and product-level quality.
5. If the organization requires financial or time tracking, the team keeps that process **separate from the Daily Scrum's purpose**.

### Exercise C — “Un-Done Product” Scenario

Sprint Goal: “Learners enroll in a free course and open the first lesson.”

By Sprint Review, the enrollment UI works, yet an access-control bug occasionally lets **unenrolled** users open course content. The current DoD requires access-control tests to pass.

Answer:

1. Can this buggy work count as a Done Increment?
2. How must the Scrum Team present product status transparently?
3. What accountabilities must the Product Owner, Scrum Master, and Developers exercise?
4. Which complementary engineering practices can reduce this risk going forward?
5. What resolution preserves **Scrum** and avoids hiding quality issues for pretty reports?

**Guidance:** work below DoD cannot count as a completed Increment; Developers must resolve and verify quality, Product Owner adjusts backlog/priorities based on value and risk, Scrum Master helps the team uphold Scrum and improve. Practices such as automated authorization tests, continuous integration, and clearer acceptance criteria can raise quality.

### Exercise D — Propose a Complementary Practice

A Scrum Team notices **integration testing repeatedly happens late**, leaving many stories unfinished near Sprint end. Propose one practice not mandated by the Scrum Guide, such as:

- WIP limits.
- Dev–test pairing.
- TDD or automated API tests.
- Creating business examples before coding.

For your chosen practice, document:

1. The concrete problem to solve.
2. Why the practice fits Scrum's core elements.
3. How to trial it over an appropriate period.
4. Two signals measuring benefit and one quality guardrail signal.
5. Criteria to continue, adjust, or stop using it.

Grading depends not on picking a “trendy” tool, but on **explaining decisions and using evidence to adapt**.

## 13. Core Takeaways

1. **Scrum is a defined framework**, not a grab bag of work-management tips. Check the Scrum Guide before calling any activity mandatory.
2. **Three accountabilities, five events, three artifacts with three commitments** are the Scrum elements to keep aligned with their purpose.
3. **Story points, Planning Poker, user stories, Jira, burndowns, Definition of Ready, fixed refinement meetings, WIP limits, TDD, and CI/CD** are optional practices or tools teams may add—not Scrum Guide mandates.
4. **Product Goal, Sprint Goal, and Definition of Done** keep direction and quality anchored so teams stay flexible on solutions without turning adaptability into undisciplined thrashing.
5. **Refinement is an ongoing activity**, not a “sixth Scrum event” with a mandatory timebox.
6. **Increments must be usable and meet DoD**; you do not have to wait for Sprint Review to release, nor may work below quality standards be called Done.
7. Add practices only when they **aid transparency, inspection, adaptation, value creation, or risk reduction**. When data shows a practice no longer helps, change the practice without breaking the Scrum framework.

The most practical question is: **“Does this rule come from the Scrum Guide, an organizational requirement, or a team choice—and is it helping or hindering our ability to create valuable Increments?”**

## References

- [The Scrum Guide — Official 2020 Edition](https://scrumguides.org/scrum-guide.html): primary source for checking Scrum definitions, Scrum Team, events, artifacts, commitments, and empiricism.
- [Scrum Guides — Official Translations](https://scrumguides.org/): reference for Scrum terminology across languages when working in teams.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/): four values emphasizing collaboration, working software, customer collaboration, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html): principles on frequent delivery, communication, technical quality, and continuous improvement.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/): reference on workflow, WIP, throughput, and cycle time when adding flow-management practices.
