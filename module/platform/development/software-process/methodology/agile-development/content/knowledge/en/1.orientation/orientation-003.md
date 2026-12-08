# The Relationship Between Need for Change, Feedback, and Adaptability

In software development, initial requirements rarely capture everything users truly need. Markets shift, regulations get updated, new technologies emerge, and users often only recognize what is convenient or awkward after experiencing the product. Consequently, even a carefully crafted plan can still lead to an ill-fitting product if the team does not test its assumptions along the way.

**Agile** treats change as a normal part of software development. Rather than trying to guess every requirement upfront, the team delivers usable software in small pieces, gathers early feedback, and adjusts decisions based on what was learned. The three concepts **need for change**, **feedback**, and **adaptability** form a continuous cycle rather than three independent activities.

After this lesson, you will be able to:

- Distinguish the causes driving the need for change from the feedback signals that surface that need.
- Explain why incremental software delivery and early feedback reduce the risk of building the wrong product.
- Describe how an Agile team turns feedback into prioritization and work-adjustment decisions.
- Identify the role of Scrum, Kanban, XP, and selected flow metrics in strengthening adaptability.

## 1. Why Does the Need for Change Always Exist?

A project starts with assumptions: what problem users face, which features solve it, what value the business will gain, and how the team can build the solution. Some assumptions are confirmed in initial conversations, while many can only be tested with a real version of the product.

The need for change typically comes from four sources:

| Source of change | Example | Question to consider |
| --- | --- | --- |
| **Users** | Customers abandon registration because the form is too long. | Does actual behavior differ from what the team predicted? |
| **Business and market** | A competitor launches a new payment method; quarterly goals shift. | What currently creates the highest value for the product? |
| **Technical and operational** | The system slows down as traffic grows; a library loses support. | What constraint hinders safe value delivery? |
| **Legal and external environment** | Personal data regulations are updated. | What must change, and what are the deadline and risk level? |

Not every change is a new feature. Sometimes the team needs to *remove* a low-value feature, fix a defect, improve accessibility, change a deployment procedure, or clarify a business rule. Likewise, not every new request should be built: the team must weigh the goal, evidence, cost, and risk before deciding.

### The Later a Change Is Discovered, the Higher the Adjustment Cost Can Be

Suppose a team spends three months building a ten-step booking workflow before letting users try it. If users only need three core steps, the team may have to discard substantial UI, business logic, and tests they just completed. Conversely, if the team releases a basic booking version in the first week and observes users, assumptions about the number of steps can be corrected before complex parts are built.

This does not mean *every* late change is equally expensive. Cost depends on architecture, test automation coverage, established dependencies, and deployment scope. The core point is that **detecting misalignment early usually gives the team more options and reduces rework**.

## 2. How Does Feedback Connect the Need for Change to Adaptability?

A need for change may already exist without the team seeing it. **Feedback** is information that helps the team notice the gap between what it expected and what is actually happening. **Adaptability** is the capability to use that information to adjust near-term goals, priorities, design, or coordination while maintaining quality and delivery capability.

The learning cycle can be visualized as follows:

```mermaid
flowchart TD
    A["Context and potentially changing needs"] --> B["Define problem and hypothesis"]
    B --> C["Build small, usable increment"]
    C --> D["Observe and gather feedback"]
    D --> E["Compare with goal, test hypothesis"]
    E --> F{"Adjustment needed?"}
    F -->|Yes| G["Change priorities, solution, or way of working"]
    F -->|Not yet| H["Continue and expand in a controlled way"]
    G --> B
    H --> B
```

This cycle contains three vital relationships:

1. **The need for change poses the question to learn.** If the goal is to increase booking completions, the team needs to understand why users drop off; simply adding requested features may not address the root cause.
2. **Feedback supplies the evidence for adjustment.** Observing interactions, usage data, and direct input can confirm or refute a hypothesis. Feedback does not automatically become a mandatory work request.
3. **Adaptability turns learning into action.** The team can reorder the backlog, test a smaller solution, improve architecture, or stop pursuing an approach that no longer adds value.

Without feedback, teams easily make changes based on guesswork. With feedback but no ability to adjust plans, teams see the problem yet keep building the wrong thing. When changing constantly without checking results, teams are merely reacting to every new opinion rather than genuinely learning.

> **Distinction:** "The customer wants a call button added" is a proposed solution. "Customers cannot find a way to contact support when something goes wrong" is the problem to understand. Agile encourages clarifying the problem and desired value before committing to a solution.

## 3. What Feedback Is Useful and When Should It Be Collected?

Useful feedback comes from multiple sources at multiple cadences. Relying solely on gut reactions from a single meeting or looking at a single metric can lead to wrong conclusions.

| Type of feedback | Examples | What the team can learn |
| --- | --- | --- |
| **User experience** | Usability test observations; customer interviews; support tickets. | Where do users struggle, and what outcome are they trying to reach? |
| **Product behavior** | Task completion rate, completion time, drop-off step. | How widespread is the issue; is the change moving in the right direction? |
| **Technical quality** | Automated tests, production errors, logs, performance alerts. | Does the increment work correctly and safely? |
| **Workflow** | Cycle time, work backlog, bottlenecks at review. | What is lengthening the time from idea to value? |
| **Team collaboration** | Daily syncs, Sprint Retrospective, process improvement sessions. | Which practices should we keep, experiment with changing, or stop? |

Teams typically combine two lenses:

- **Qualitative** explains *why* something happens: what users say, how they interact, what confuses them.
- **Quantitative** shows *scale and trends*: how many users hit the problem, and whether behavior shifts over time.

For instance, a rising form abandonment rate is a signal to investigate, though the number alone does not prove the form is too long. User interviews, consented session recordings, or testing an alternative layout can provide additional evidence. Small sample sizes, non-representative users, or differing measurement windows can all skew results.

### Building Multiple Feedback Loops with Different Latencies

**Fast loops (minutes to days):** developers run tests, review code, run continuous integration (CI), inspect errors, and discuss blockers. These loops catch technical defects and execution obstacles before they accumulate.

**Medium loops (days to weeks):** complete a functional slice, put it in front of users, review usage data, demo the product, and assess near-term goals. These loops test hypotheses about product value.

**Long loops (weeks to months):** evaluate business impact, user retention, operating costs, and market trends. These loops inform product direction or investment levels.

Not all feedback has to wait until the end of a Sprint or a major release. Teams should design ways to obtain the earliest reliable signal suitable for the decision at hand. For high-risk changes, add appropriate testing, controls, or approvals before deployment.

## 4. Which Practices Create Adaptability?

Adaptability does not mean changing everything instantaneously. A truly adaptive team must **change direction at a reasonable cost** while protecting the current goal, software quality, and team coordination.

### 4.1. Break Down Work and Deliver Increments

Instead of building a complete booking system before testing it, the team can deliver user-facing end-to-end slices sequentially: view available slots, choose a slot, confirm booking, and later add reminders or cancellations. Each small slice needs enough integration to validate real value, rather than being a mock screen lacking backend handling.

Reducing batch size yields three benefits: users see the product sooner, defects and flawed assumptions surface earlier, and the team carries less unfinished work when priorities need to shift. However, technical quality must hold; breaking work down by skipping testing or security creates debt that makes future changes harder.

### 4.2. Maintain the Backlog Based on Value and Evidence

The **Product Backlog** is an ordered list that adapts as the team learns more about the product. A backlog item should express the problem, beneficiary, desired outcome, and verification criteria, rather than merely listing a feature name.

One way to write a **user story**:

> As a repair-booking customer, I want to see available time slots before entering my contact details, so that I immediately know whether I can book a suitable time.

Example acceptance criteria for this story:

```gherkin
Scenario: Selecting an available time slot
  Given the customer has selected the service and desired date
  When the system displays the time slots
  Then the customer can only select slots with remaining capacity
  And the system clearly notifies the customer when no slots remain on that day
```

User stories spark conversation; acceptance criteria define correct behavior. Both can be refined when new information arrives. Moving a story to the top of the backlog still requires weighing value, urgency, risk, dependencies, and effort.

### 4.3. Protect Changeability Through Technical Quality

If every small change breaks existing features, the team becomes reluctant to adapt. Therefore, practices such as appropriate automated testing, continuous integration, code reviews, modifiable design, and regular **refactoring** keep the learning pace sustainable.

Quality engineering does not eliminate risk, but lowers the cost of testing and deploying new options. A clear **Definition of Done** also prevents the team from equating "code written" with "a usable increment."

### 4.4. Empower the Team to Adjust How It Works

Product feedback guides *what to build*; process feedback improves *how to work*. The team needs visibility into how work is progressing, where bottlenecks sit, and who holds decision authority. Candid discussions about failed hypotheses accelerate learning far better than hiding unfavorable metrics to preserve an initial plan.

A process improvement should be small, have an owner, and have a review point. For example: "For the next two weeks, cap items waiting for review at two; then check whether review wait time drops." In this way, continuous improvement itself becomes a feedback-driven experiment.

## 5. How Do Scrum, Kanban, and XP Support This Cycle?

Agile is a system of values and principles; **Scrum, Kanban, and Extreme Programming (XP)** are practices with distinct areas of focus. Teams can choose or combine practices suited to their context, rather than assuming adopting a method's name makes them agile.

| Approach | Mechanisms supporting feedback and adaptability | Things to watch |
| --- | --- | --- |
| **Scrum** | Sprints establish short working cadences; Sprint Review inspects outcomes and next direction; Retrospective improves collaboration; Product Backlog can be reordered. | Keep the **Sprint Goal** as the shared anchor. When new information emerges mid-Sprint, collaborate to adjust scope without sacrificing the Sprint Goal. |
| **Kanban** | Visualizes workflow steps, limits work in progress (WIP), monitors wait times, and continuously improves workflow. | Do not just count completed cards; look at completion time, blocked items, and predictability. |
| **XP** | Automated tests, test-driven development (TDD), continuous integration, pair programming where appropriate, and refactoring create fast technical feedback. | Engineering discipline must be maintained; sacrificing quality to "go fast" typically undermines future adaptability. |

For example, a Scrum team can inspect customer feedback in the Sprint Review and reorder the Product Backlog for the next Sprint. An operations team using Kanban can prioritize urgent incidents while controlling WIP so the whole flow does not stall. Either way, the aim remains **seeing reality, learning from reality, and adjusting actions**.

## 6. Practical Scenario: Evidence-Based Change

A team is developing an equipment repair booking app. The product goal is to help customers complete bookings quickly and self-serve. The initial plan prioritizes account creation and a repair history page.

**Cycle 1 — deliver a minimal usable slice:** The team releases a basic booking flow to a pilot group. In the first week, 80 people visit the booking page, 32 start filling in information, and only 12 complete the booking. The overall completion rate across visits is `12 / 80 = 15%`. The data signals a problem, though it does not yet explain the cause.

**Cycle 2 — gather feedback and form a hypothesis:** The team interviews eight people who used the booking flow; six say they do not want to enter personal details before knowing whether suitable slots are open. The team forms a hypothesis: **showing available slots earlier will reduce drop-offs**. This is initial evidence to prioritize an experiment, not a definitive conclusion for all customers.

**Cycle 3 — adapt:** The Product Owner moves the user story "view available slots before entering personal info" above the repair history page in the Product Backlog. The team verifies schedule accuracy constraints, implements a small increment, and measures user behavior again.

**Cycle 4 — evaluate the change:** In a subsequent observation period of 100 visits, 30 bookings are completed, or `30%`. That is an encouraging signal compared to the initial `15%`. However, sample size, traffic sources, or timing could differ. The team needs to keep monitoring, compare segments, or design an appropriate experiment before concluding the UI change *caused* the entire gain.

| Element | Before receiving feedback | After learning from feedback |
| --- | --- | --- |
| Assumption | Users are willing to enter details before picking a slot. | Users likely need to view open slots earlier. |
| Priority | Account creation and repair history. | Test showing open slots before entering details. |
| Delivery style | Follow the predefined feature list. | Ship a small change to test the hypothesis. |
| Observation criterion | How many features were completed. | How many users succeed in booking and why they drop off. |

Notably, the team did not pivot simply because one customer voiced an opinion. They combined behavioral data, interviews, the product goal, and delivery capability to select a testable experiment.

## 7. Measuring Adaptability Through Outcomes and Workflow

Claiming "we are agile" is not enough. Teams must observe both **value generated** and **the ability to turn feedback into working software**.

### Value and Quality Metrics

- **User outcomes:** task completion rate, execution time, feature adoption, or return rate, depending on real goals.
- **Operational quality:** defects escaping to production, stability, incident recovery time, support feedback.
- **Learning speed:** time from receiving a signal to forming a clear hypothesis; time from experiment to sufficient evidence for a decision.

Delivered feature counts, completed story points, or closed tickets only reflect activity. They do not by themselves prove users received added value. Metrics must be interpreted in context and should never become targets that teams game to look good.

### Workflow Metrics

| Metric | Interpretation | When the metric worsens, what should you ask? |
| --- | --- | --- |
| **Lead time** | Time from when a request is logged to completion across agreed start/end points. | Where are requests waiting for prioritization, dependencies, or approval? |
| **Cycle time** | Time from when work starts on an item until completion. | Is a step bottlenecked or is too much work running in parallel? |
| **Throughput** | Number of work items completed within a period. | Did item sizes change and skew the comparison? |
| **WIP (work in progress)** | Number of items in progress and not yet finished. | Is the team starting more work than it can finish? |

For instance, a team routinely opens eight items simultaneously yet only completes two per week. Once they spot code review as the bottleneck, they test capping work in progress and collaboratively clearing items awaiting review before starting new work. After two weeks, they compare cycle time distribution, throughput, and aging items against the prior period; if metrics improve while quality holds, the team has evidence to keep the rule. Lowering WIP *can* smooth flow, though it must be measured in the specific context.

In Kanban, flow metrics reveal responsiveness to new demand. In Scrum, teams can track these metrics alongside the Sprint Goal and product outcomes. No single metric captures "how Agile" a team is.

## 8. When to Change and When to Stay the Course

Welcoming change does not mean shuffling work order on every suggestion. Constant, ungrounded pivots erode focus, inflate WIP, and stall goals. Before acting on a new signal, walk through these questions:

1. **What problem does the signal point to?** What has been observed versus merely guessed?
2. **Does the issue relate to the current goal?** Who benefits, how big is the impact, and are there deadlines or risks?
3. **What extra evidence is needed?** Can we interview users, analyze data, prototype, or run a small test?
4. **What is the cost of changing direction?** What work pauses, which dependencies are affected, and what quality checks are needed?
5. **Who decides and when do we re-evaluate?** Record the decision, success criteria, and next review checkpoint.

In Scrum, new information may prompt scope discussions between the Product Owner and Developers, yet **must not arbitrarily undermine the Sprint Goal**. In a Kanban flow, teams can establish transparent priority rules for urgent work and assess impacts on active items. In all cases, intentional change must answer: *"What do we expect to learn or improve?"*

Typical scenarios:

- **Critical security vulnerability:** address promptly according to risk level, even if outside the planned feature roadmap.
- **A UI request from a single user:** log it and gather corroborating evidence before making major priority shifts.
- **An experiment showing a solution did not lift completion rate:** revisit the hypothesis, user segment, and measurement; consider halting that direction.
- **A team repeatedly missing targets due to review dependencies:** improve the process and limit WIP before committing to more work items.

## 9. Practice: Design a Short Feedback Loop

Suppose you join a team building an online learning platform. Many learners start a lesson, yet few finish it. One team member immediately suggests adding reward badges after every lesson.

Try working through four steps:

1. **Reframe the problem:** "Where and why do learners drop off during a lesson?" instead of assuming "badges are missing."
2. **Select signals:** inspect completion rates by lesson length, exit points, video playback errors, and interview several learners.
3. **Form a testable hypothesis:** for example, "breaking long lessons into short segments with progress milestones will help more learners finish."
4. **Run a small experiment:** apply it to a subset of lessons, pick completion and learning-quality metrics, set a review date, and compare against suitable baseline data before scaling up.

As you work through it, ask: what feedback can arrive within a day, what takes weeks, and which engineering practices allow the team to swap solutions without breaking working features? The answers clearly illustrate the link between **speed of insight**, **decision quality**, and **cost of change**.

## 10. Key Takeaways

- **Need for change** stems from shifting contexts and assumptions tested progressively during development.
- **Feedback** exposes gaps between expectations and reality; combine qualitative, quantitative, technical, and process signals.
- **Adaptability** is the capability to turn information into controlled decisions and actions, not chasing every new request.
- **Incremental delivery, an evolving backlog, technical quality, and continuous improvement** make each learning loop shorter and less costly.
- **Scrum, Kanban, and XP** offer distinct practices to establish feedback cadence, protect workflow, and keep software easy to change.

An Agile team does not have to get everything right on day one. It needs to build the capability to **validate early, learn from real data, adapt intentionally, and keep delivering value** as conditions evolve.
