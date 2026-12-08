# Commitment, Focus, Openness, Respect, and Courage

> **Chapter:** Scrum Foundation  
> **Module:** **AGILE_DEVELOPMENT** — understand Agile values and principles to develop software adaptively through early feedback, incremental delivery, and continuous improvement; practice user stories, backlog management, Scrum, Kanban, XP, and workflow measurement where appropriate.

A Scrum Team can hold every Sprint Planning, Daily Scrum, Sprint Review, and Sprint Retrospective and still fail if everyone hides impediments, takes on too much work to please managers, or avoids discussing hard technical problems. Conversely, a team that understands its goals, speaks candidly about risks, respects expertise, and dares to adjust plans uses Scrum events to **inspect and adapt**, rather than merely going through motions.

According to the **2020 Scrum Guide**, the five **Scrum Values** are:

1. **Commitment**
2. **Focus**
3. **Openness**
4. **Respect**
5. **Courage**

These are **behavior-guiding values**, not five roles, five processes, or five performance metrics. They build the trust needed for the Scrum Team to practice **empiricism**: **transparency, inspection, adaptation**. This lesson explains the meaning of each value, how to recognize them in daily decisions, and misunderstandings that easily turn Scrum into a control mechanism rather than value-creating collaboration.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

1. Accurately explain the five Scrum Values and distinguish them from Agile principles, empirical pillars, and Scrum accountabilities.
2. Identify concrete behaviors reflecting **commitment to goals**, **focus on value**, **openness about reality**, **respect for capability and perspective**, and **courage to address hard issues**.
3. Apply the values when crafting Sprint Goals, refining backlogs, handling defects, communicating with stakeholders, and improving processes.
4. Analyze common tensions: commitment vs. flexibility, focus vs. urgent incidents, openness vs. security, respect vs. critique, and courage vs. recklessness.
5. Propose practices and verification signals that help a team live the Scrum Values rather than merely hanging posters.

## 2. Five Values Are Not Five Independent Slogans

The 2020 Scrum Guide describes how the Scrum Team brings the values to life under a unified logic:

| Value | Core Meaning | One Observable Behavior | Common Misconception |
| --- | --- | --- | --- |
| **Commitment** | Jointly working toward goals and supporting each other to reach them. | Proactively helping a teammate finish a slice serving the Sprint Goal. | “Once a story is accepted, it must finish regardless of new data.” |
| **Focus** | Directing attention to Sprint work to make the best progress toward the goal. | Finishing high-value work before starting lower-value items. | “Priorities cannot be adjusted and incidents cannot be handled.” |
| **Openness** | Being honest about work, risks, difficulties, and unknowns. | Speaking up early when a partner integration does not behave as expected. | “Must disclose all information to everyone, including sensitive data.” |
| **Respect** | Viewing teammates as capable, independent people worth listening to. | Critiquing solutions with evidence without belittling people. | “Respect means always agreeing and never giving candid feedback.” |
| **Courage** | Doing the right thing and facing tough problems even when uncomfortable. | Raising a data-loss risk and refusing to mark Done when below standard. | “Courage means taking everything on or shipping recklessly to hit dates.” |

The five values reinforce one another:

- **Commitment** creates shared responsibility, while **focus** keeps that responsibility from scattering across too many items.
- **Openness** supplies truthful information for adaptation, while **respect** makes it safe for people with bad news to share it.
- **Courage** enables the team to surface problems and act, even when the right choice makes the plan look worse on reports.

There is no formula such as “commitment score + courage score = Scrum level.” What helps is asking: **which value needs to be expressed in this specific decision, and what behavior makes it visible to others?**

## 3. Commitment: Sharing Accountability for Goals

### 3.1. Commitment to What?

In the 2020 Scrum Guide, the Scrum Team **commits to achieving its goals and to supporting each other**. This is a commitment to **purpose and accountability**, not an absolute guarantee that every item forecast at Sprint start will finish exactly as initially estimated.

A team can commit to:

- Understanding the **Product Goal** and checking whether priorities genuinely advance it.
- Crafting a clear **Sprint Goal** to create value in the Sprint.
- Jointly building an **Increment** meeting the Definition of Done without hiding unfinished work.
- Surfacing impediments early and helping teammates rather than optimizing only individual tasks.
- Following through on agreements around feedback, quality, and improvement.

**Example:** The Sprint Goal is “customers can book a valid consultation slot and see confirmation.” Developers forecast completing three user stories: picking a time, confirming, and adding search history. Mid-Sprint, they discover two customers can book the same slot. The team focuses on correctness and confirmation, potentially renegotiating scope with the Product Owner and deferring search history. They still **honor their commitment to the Sprint Goal**, rather than forcing all three stories closed just to “match the plan.”

### 3.2. Three Commitments Attached to Three Scrum Artifacts

The Scrum Guide assigns each artifact a **commitment** to increase transparency and provide a basis for inspection:

| Artifact | Associated Commitment | Role in Decision Making |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | States the long-term objective the Scrum Team pursues. |
| **Sprint Backlog** | **Sprint Goal** | Provides a single objective clear enough for Developers to adapt their plan in-Sprint. |
| **Increment** | **Definition of Done (DoD)** | States the quality condition required for work to be considered complete. |

These are the **three artifact commitments**, not three “promises to deliver every ticket.” The Product Goal, Sprint Goal, and DoD help the team identify **what to hold steady as execution adapts**.

DoD is not an optional piece to trim when schedules tighten. If work does not meet DoD, it **is not part of a Done Increment**; the team must keep status transparent rather than flipping labels to look finished.

### 3.3. Responsible Commitment Is Not Overtime at All Costs

When a team receives a new request mid-Sprint, a manager might say: “You already committed, so you have to do both the old and the new work.” That phrasing turns commitment into personal pressure, hiding risks and creating technical debt.

Better behavior:

1. Verify which goal the new request serves and its true urgency.
2. Check impact on the Sprint Goal, capacity, and quality.
3. Discuss priority, scope, and slicing options with the Product Owner.
4. State clearly what will be deferred or how the forecast changes.
5. Continue supporting one another to create a useful Increment meeting DoD.

A trustworthy commitment is an **honest commitment adaptable as learning grows**, not promising outcomes beyond reasonable control.

### 3.4. Self-Check Questions on Commitment

- “Can the team state the Sprint Goal concisely in one sentence?”
- “When a story is blocked, does everyone look only at their own tasks or help reach the goal together?”
- “Are items short of DoD still called Done to preserve metrics?”
- “When new information surfaces, do we negotiate proactively or hide it out of fear of judgment?”

## 4. Focus: Selecting Fewer Important Things to Finish

**Focus** is directing attention to the work of the Sprint to make the best possible progress toward the Sprint Goal. It is not merely “staying off phones during work hours,” but the discipline to **select, finish, and protect value-creating work** instead of getting pulled by every latest request.

### 4.1. The Sprint Goal Helps Answer “What Comes First?”

Suppose a Sprint includes these requests:

1. Fix duplicate-booking prevention logic.
2. Clarify the confirmation screen.
3. Add a calendar color-theme option.
4. Update documentation unrelated to the current delivery.

If the Sprint Goal is “users book a valid slot and understand the outcome,” the first two directly serve the goal. Changing calendar colors can wait in the Product Backlog absent value evidence or urgent obligation.

**The Sprint Goal does not replace the backlog**: the team still needs to refine items, dependencies, and execution steps. Yet it provides a principle for deciding when everything cannot be done at once.

### 4.2. Focus Differs from “Being Busy”

| Mistaken for Focus | Focus on the Sprint Goal |
| --- | --- |
| Every member always has at least three active tickets. | Finishing open items and helping unblock work before starting new items. |
| Chasing closed ticket count or story points. | Checking whether users receive working behavior. |
| Picking easy tasks for a high completion percentage. | Prioritizing the bottleneck most critical to the Sprint Goal. |
| Daily Scrum only reports individual work from yesterday. | Inspecting progress toward the Sprint Goal and adapting the plan. |
| Every request tagged “urgent” cuts straight in. | Checking urgency by policy and making trade-offs transparent. |

### 4.3. Reducing WIP to Prevent Scattering

**Work in progress (WIP)** is the number of items started but not yet finished. High WIP increases context switching, review queues, and wait times. Scrum does not prescribe a fixed WIP limit, though teams can borrow **Kanban** practices to manage workflow:

~~~text
Ready -> In Progress [WIP 3] -> Review [WIP 2] -> Met DoD
                        |             |
                     Blocked?     Need help?
~~~

The limits in the example are only illustrative; teams pick limits based on context and adjust using data. If Review is full, helping review and finish a story can create value sooner than starting two new stories.

### 4.4. Focus Does Not Mean Ignoring Incidents

A data-loss incident or security vulnerability actively affecting users must be handled under incident response procedures, even if not in the initial Sprint Backlog. The team must be **open about the impact**, align priorities with the Product Owner, and preserve quality. Focus protects **useful objectives**, not excuses for ignoring serious risk.

### 4.5. Self-Check Questions on Focus

- “What are we trying to finish **before** starting the next piece of work?”
- “What item is currently blocking the path to the Sprint Goal?”
- “Is this new request worth trading off something else?”
- “Are people multitasking due to missing priority policies or actual need?”

## 5. Openness: Presenting Reality Accurately, Even When Uncomfortable

The Scrum Team and its stakeholders need to be **open about the work and the challenges**. This surfaces critical information early so everyone can inspect and adapt. If a team shares only good news, the Sprint Review turns into marketing, the Daily Scrum becomes a performance report, and real risks appear only when too late.

### 5.1. Openness in Specific Situations

| Situation | Open Behavior |
| --- | --- |
| Initial estimate was wrong | “Integration is more complex than expected because the API lacks retry support. We're testing two options.” |
| Story has not met DoD | “The flow runs in test, but lacks concurrency tests; it cannot be marked Done yet.” |
| Insufficient data | “Five observed sessions show users misread the confirm button; not enough to extrapolate to all customers.” |
| Customer feedback contradicts expectations | “The new filter sees little use. We need to revisit our value assumption before expanding.” |
| Goal at risk of slipping | “If sandbox access waits another three days, delivery of integration will be impacted; here are our options.” |

**Openness does not mean always knowing the answer.** Saying “we don't know yet, and here is how we'll verify” is usually more trustworthy than asserting certainty without evidence.

### 5.2. Openness Enables the Three Empirical Pillars

Scrum relies on:

1. **Transparency:** significant work and status must be visible and consistently understood.
2. **Inspection:** examining actual progress and outcomes to detect variances.
3. **Adaptation:** adjusting actions or artifacts when new insights emerge.

**Openness** ensures high-quality transparency: it encourages surfacing impediments, weak evidence, and uncertainties. **Respect** and **courage** make openness safe and effective. If data is concealed out of fear of punishment, inspection meetings cannot yield reliable decisions.

~~~mermaid
flowchart LR
    A["Openness about work and risks"] --> B["Transparent information"]
    B --> C["Inspect Increment, goals, data"]
    C --> D["Adapt backlog, plan, practices"]
    D --> E["Deliver next slice and measure outcomes"]
    E --> A
~~~

### 5.3. Openness Does Not Mean Uncontrolled Disclosure

Confidential security details, personal data, security incidents, and personnel matters have **authorized access boundaries**. Openness means truthful reporting to **the right accountable people** and in line with policy. Sensitive customer information must not be posted in public channels to demonstrate transparency.

A balanced statement: “An incident affects customer group X; the response team has been notified, details follow access permissions; next status update at …” The team stays open about needed status without exposing protected data.

### 5.4. Moving from Subjective Claims to Evidence

Instead of “we're almost done,” state:

- What behavior works and meets DoD?
- Which acceptance criteria are not yet met?
- Who are we waiting on and by when?
- What is the biggest risk if released now?
- What needs a small experiment before picking a solution?

A huge dashboard is not always necessary. A trustworthy work board, clear Sprint Goal, and a few outcome/quality signals can be far more helpful than lengthy reports.

## 6. Respect: Treating One Another as Capable, Independent Professionals

The Scrum Guide emphasizes that Scrum Team members **respect each other to be capable, independent people**, and are respected as such by the people with whom they work. This includes trusting expertise, accountability, and the team's self-management, not merely polite phrasing.

### 6.1. How Does Respect Show Up?

- Listening to users, domain specialists, Developers, testers, security, and operations when decisions affect their work.
- Critiquing **solutions, behaviors, or facts**, rather than labeling people “weak,” “slow,” or “not Agile.”
- Letting capable people decide how to execute within their accountability instead of micromanaging.
- Recognizing differences in experience, time zones, language, accessibility, and focus needs.
- Not using retrospectives to assign blame or publicly embarrass whoever reported a bug.
- Resolving disagreements through questions, evidence, and constraints rather than hierarchy or the loudest voice.

**Example:** A junior Developer warns that storing timestamps in local time could cause booking errors across time zones. Respect means asking them to walk through an example, testing the assumption together, and fixing the design if the evidence holds — not dismissing it due to lower seniority.

### 6.2. Respect Does Not Mean Avoiding Critique

In a code review:

**Ineffective:** “This approach is terrible; everyone knows you shouldn't write it like that.”

**Better:** “When two requests arrive close together, UI validation isn't enough to prevent duplicates. Can we add server-side transaction handling and concurrency tests?”

In the second version, the problem is stated **clearly and seriously**, while giving the author room to collaborate on the fix. Respect improves technical critique rather than lowering standards.

### 6.3. Respect Connects to Scrum Accountability Boundaries

In Scrum:

- The **Product Owner** is accountable for maximizing product value and effective Product Backlog management.
- **Developers** are accountable for creating the Sprint plan, adapting the Sprint Backlog, instilling quality, and creating the Increment.
- The **Scrum Master** is accountable for Scrum effectiveness, helping the team and organization understand and apply Scrum.

Respect does not mean every decision requires a vote or everyone holds equal authority on every matter. Respect means **listening to input from the right people, keeping decision rights clear, and not using authority to override expertise**.

A Product Owner may choose not to prioritize a popular feature, yet should explain why based on value and constraints. Developers may choose technical designs, yet must disclose risks and product-goal impacts. The Scrum Master facilitates discussions rather than holding default approval over every ticket or assigning individual tasks.

### 6.4. Psychological Safety and Accountability Can Coexist

Everyone must be able to say “I caused a bug” or “I don't know” without humiliation. At the same time, the team must investigate incidents, fix behavior, and improve processes. **Blamelessness** does not mean **no root-cause analysis or no accountability**.

In a postmortem, ask: “Why did the system allow this bug through? What test or alert was missing? Which decision needs to change?” rather than merely asking: “Who touched this line of code last?”

## 7. Courage: Facing Hard Work and Doing the Right Thing

The Scrum Guide describes courage as having the fortitude to do the right thing and work on tough problems. In software, important decisions are often uncomfortable: stating plainly that a forecast no longer holds, refusing to skip tests, questioning an unsubstantiated requirement, or halting a rollout when user data is at risk.

### 7.1. Courageous Behaviors in a Team

| When This Happens | Courageous Behavior |
| --- | --- |
| Sprint Goal is at risk | Surface facts and negotiation options early, rather than hiding until Sprint Review. |
| Product Backlog has low-value features | Propose validation or deferral, even when the idea comes from a senior leader. |
| Access-control vulnerability found | Report via proper channels, trigger response process, do not hide to save a demo. |
| Legacy code causes recurring defects | Propose investing in tests/refactoring backed by impact evidence. |
| A quieter member is overlooked | Invite their perspective; speak up against disrespectful behavior. |
| Team burns out from constant urgent work | Make WIP transparent and negotiate capacity rather than defaulting to overtime. |

### 7.2. Courage Differs from Recklessness

“We bravely deployed straight to production without testing” is **not** a positive example. Courage must come with **responsibility and evidence**:

1. State the real risk.
2. Assess impact severity and reversibility.
3. Consult accountable roles: Product Owner, security, operations, domain specialists as appropriate.
4. Pick a safe slice, tests, and rollout strategy.
5. Take responsibility for monitoring outcomes and learning from any incident.

For example, when a booking feature risks duplicate appointments on retries, the courageous act may be **pausing the rollout to fix it**, even if that decision feels uncomfortable in a launch meeting.

### 7.3. Speaking Truth Without Attacking

An example phrasing:

> “I noticed submitting twice can create two bookings. Our current tests don't cover that. If we ship now, customers could double-book. I propose concurrency tests and a limited rollout before expanding. This may affect our date, so let's review scope together.”

This statement demonstrates **openness** about current state, **courage** to surface risk, **respect** for listeners, **commitment** to product value, and **focus** on the core issue.

## 8. Five Values Working Together in One Decision

Suppose a team has the Sprint Goal: “Enable customers to book one valid slot and receive a clear confirmation.” Mid-Sprint, they find a partner API returns an unknown status on timeout, risking double bookings if customers retry.

| Value | What the Scrum Team Should Do |
| --- | --- |
| **Commitment** | Keep the goal of valid bookings and help each other solve the problem before marking Done. |
| **Focus** | Dedicate capacity to correctness and confirmation state; defer decorative filters not serving the Sprint Goal. |
| **Openness** | Clearly communicate test results, unknowns, and impact on the Sprint forecast. |
| **Respect** | Listen to Developers, business specialists, QA, and operations; do not dismiss warnings due to rank. |
| **Courage** | Propose changing the approach or delaying risky scope; do not weaken DoD to look good on reports. |

**Desired outcome:** a clear decision on retry deduplication, updated backlog, and tests; users get reliable behavior. The output may differ from the original list, yet still serves the value and quality of the Sprint Goal.

### 8.1. Value – Information – Decision Flow

~~~mermaid
flowchart TD
    A["Commitment to Product Goal and Sprint Goal"] --> B["Focus on the critical slice"]
    B --> C["Deliver Increment and inspect reality"]
    C --> D["Openness about outcomes, variances, and impediments"]
    D --> E["Respect perspectives and accountabilities"]
    E --> F["Courage to make tough decisions"]
    F --> G["Adapt backlog, plan, and practices"]
    G --> B
~~~

The diagram only illustrates relationships; in reality, the five values do not occur in a fixed sequence. They must be present continuously as the team collaborates.

## 9. Connecting the Five Values to Scrum Events

Scrum events create **regular opportunities for transparency, inspection, and adaptation**. The Scrum Values determine the quality of participation, not merely attendance.

| Event | Values Expressed | Example Behaviors |
| --- | --- | --- |
| **Sprint Planning** | Commitment, focus, openness, respect, courage | Jointly craft a meaningful Sprint Goal; share capacity, risks, and dependencies; do not overpromise just to please. |
| **Daily Scrum** | Focus, openness, commitment | Developers inspect progress toward Sprint Goal, surface blockers, and adapt the plan. |
| **Sprint Review** | Openness, respect, courage, focus | Inspect actual Increment; listen to stakeholders including unexpected feedback; adjust product direction. |
| **Sprint Retrospective** | Openness, respect, courage, commitment | Face systemic impediments candidly, avoid blame, and pick verifiable improvements. |
| **Sprint** | All five values | Uphold goal and quality while staying flexible on execution, feedback, and emerging risks. |

### 9.1. Sprint Planning: Do Not Confuse Silence with True Commitment

A Sprint Planning can end with a list of 20 stories while everyone stays silent. If the team has not examined capacity and dependencies, that is not a sign of strong commitment.

Instead, the Scrum Team needs to:

1. Understand **why the Sprint is valuable** and create a Sprint Goal.
2. See which items can serve the goal within current capacity.
3. Let Developers define execution approaches and check dependencies.
4. State assumptions and conditions that could require adjusting scope.

The Scrum Guide calls the Sprint Goal the single objective of the Sprint. It provides flexibility on how to achieve the goal while clarifying shared accountability.

### 9.2. Daily Scrum: Not an Individual Audit

The Daily Scrum is a **15-minute event for the Developers** to inspect progress toward the Sprint Goal and adapt the Sprint Backlog as needed. It is not mandatory to use the exact three questions “What did I do yesterday? What will I do today? What's blocking me?”.

Example of a focused Daily Scrum:

~~~text
Developer A: Sprint Goal needs a valid booking flow. Retry tests still fail.
Developer B: I can review the transaction logic right away this morning.
Developer C: Sandbox API returns inconsistent timeouts; I'll capture evidence.
Team:        Hold off on the new filter; prioritize finishing duplicate protection.
             If the dependency stays blocked, we'll talk with the Product Owner.
~~~

The purpose is not for each person to prove they “worked hard enough,” but to **align on how to advance toward the Sprint Goal**.

### 9.3. Sprint Review: Openness to Outcomes and Market Reality

A stakeholder saying “the feature matches specs yet customers still drop off” is vital information. The team must examine working software, available data, assumptions, and next options — not defend the plan by explaining that “all tickets were closed.”

The Sprint Review is not just a demo or approval gate. It is a working session to inspect Sprint outcomes and new circumstances, then decide product adaptations.

### 9.4. Sprint Retrospective: Responsible Improvement

When many stories wait in review, a good retrospective asks “what in our workflow creates a wait queue?” rather than “who reviews slowest?”. The team might try WIP limits or review-support norms for two weeks, then inspect cycle time, defects, and working experience.

**Openness** brings up issues; **respect** avoids blame; **courage** tackles hard steps; **commitment** sees improvements through; **focus** chooses one or two key changes instead of a list of 20 items nobody follows.

## 10. Connecting the Five Values to Accountabilities and Artifacts

### 10.1. Product Owner

The Product Owner is accountable for maximizing product value and effective Product Backlog management. Behaviors demonstrating the values:

- **Commitment:** clarify the Product Goal; prioritize by value rather than accommodating every request.
- **Focus:** protect product and Sprint goals from excessive low-value interruptions.
- **Openness:** communicate clearly where evidence is weak, priority rationale, and shifting stakeholder expectations.
- **Respect:** listen to engineering, testing, operational expertise, and user needs.
- **Courage:** defer or drop low-value features; renegotiate scope when reality shifts.

The Product Owner is **one person**, not a committee. Management work may be delegated, yet the Product Owner remains accountable for its effectiveness under the Scrum Guide.

### 10.2. Developers

Developers are accountable for creating the Sprint plan, maintaining quality via DoD, adapting plans daily, and creating valuable Increments:

- Committed to the Sprint Goal and shared outcome.
- Focused on completing useful behavior and limiting WIP.
- Open when estimates miss, tests fail, or dependencies slip.
- Respectful of expertise and willing to share reviews and testing.
- Courageous in refusing to call Done below DoD and proposing vital technical improvements.

Developers is a Scrum accountability, **not limited to coders**; everyone with the skills needed to create the Increment shares this accountability.

### 10.3. Scrum Master

The Scrum Master is accountable for Scrum effectiveness, helping the Scrum Team and organization understand and apply Scrum. Depending on context, the Scrum Master may **coach, teach, or facilitate**, helping remove impediments and improve collaboration:

- Do not use the Daily Scrum to force members to report status to the SM.
- Do not by default assign individual tickets or approve every technical decision.
- Create conditions for real difficulties to surface and be resolved.
- Help the team live the Scrum Values through daily behavior, not just posters.

### 10.4. Artifacts Provide a Basis for the Values

| Artifact + Commitment | Commitment / Focus | Openness / Respect / Courage |
| --- | --- | --- |
| **Product Backlog + Product Goal** | Clarify why work is prioritized. | Share order, risks, and assumptions; listen to feedback. |
| **Sprint Backlog + Sprint Goal** | Clarify Sprint goal and plan Developers adapt. | Expose true impediments and renegotiate scope transparently. |
| **Increment + Definition of Done** | Build genuinely complete, verifiable software. | Speak honestly about quality, do not bypass DoD, fix critical bugs. |

## 11. End-to-End Scenario: A Sprint Building a Booking App

Suppose a Scrum Team consisting of a Product Owner, Scrum Master, and Developers is building a consultation booking feature. All events, numbers, and situations below are **illustrative only**, not data from a real project.

### 11.1. Start of Sprint: Picking a Verifiable Goal

The Product Owner presents two groups of requests: users must be able to book a valid time, while sales wants a multi-color filter for showcases.

After reviewing trial session data, the Scrum Team selects:

> **Sprint Goal:** “Customers can pick an open slot, submit a booking request, and receive a clear outcome without creating duplicate bookings.”

Developers build a plan with a UI–API–database slice, integration tests, and duplicate-submission scenarios. The color filter lacks sufficient value evidence and stays in the Product Backlog.

**Values shown:** commitment to a shared goal, focus on user behavior, openness about capacity, and respect for technical input.

### 11.2. Mid-Sprint: New Risk Emerges

A Developer discovers the endpoint can accept two near-simultaneous requests and save two bookings, even though the UI disables the button after the first click.

In the Daily Scrum, Developers discuss:

~~~text
Developer A: The feature looks fine in a demo, but isn't safe on retries.
Developer B: I can help write concurrency tests and check transactions.
Developer C: I'll gather timeout test results and propose handling options.
Team:        Focus on deduplication now; talk with the Product Owner if
             scope negotiation is needed to protect the Sprint Goal and quality.
~~~

After the Daily Scrum, Developers talk with the Product Owner about scope impact; the Scrum Master helps clear environment impediments and coordinate where needed. This keeps the Daily Scrum focused on its purpose as a Developers' event inspecting progress toward the Sprint Goal.

This is a sequence uniting all five values: **courage** to surface a hard defect, **openness** about true state, **respect** for the warning, **focus** on the goal, and **commitment** to helping one another finish the feature properly.

### 11.3. Before Release: A Tough Decision

Initial checks show duplicate bookings are prevented under tested cases, yet when network timeouts occur, it is sometimes unclear whether the previous request completed.

The team sees at least three options:

| Option | Benefit | Risk / Trade-off |
| --- | --- | --- |
| Release broadly now | Feature available before promotional milestone. | Users may see indeterminate outcomes; quality insufficient. |
| Limit release to flows proven safe | Gather early feedback within controlled scope. | User and feature scope smaller than planned. |
| Defer risky part, clarify timeout design, test further | Protects correctness, reduces severe defects. | Must communicate forecast change and adapt plan. |

If the timeout path risks corrupt data, the team must not treat “courage” as choosing broad release. Quality standards, blast radius, and release policy must be checked. **Openness about risk and courage to protect users** can lead to choosing the second or third option.

### 11.4. Sprint Review: Inspecting Value Rather Than Defending Output

The team demonstrates the Increment that truly meets DoD. Stakeholders observe that users still struggle to understand when a booking is confirmed. The Product Owner and team review feedback and update the Product Backlog.

Hypothetical metrics:

| Metric | Before Improvement | After Limited Trial |
| --- | ---: | ---: |
| Valid booking completion rate | 47% | 54% |
| Booking error rate | 2.3% | 1.5% |

These figures are **hypothetical** and do not alone prove the cause of improvement. The team must check sample size, measurement, user source, and remaining bugs. Openness about the limits of evidence is part of sound learning.

### 11.5. Retrospective: Improving Joint Work

The team notes that concurrency defects were only tested right before delivery. Instead of blaming one person, they select actions:

- Add retry acceptance examples during refinement for transactional flows.
- Use integration/CI tests to catch critical scenarios earlier.
- Prioritize reviewing stories close to Done before pulling new work.
- Re-check next Sprint using regression defects and review wait time.

This improvement plan reflects **commitment to doing better**, **focus on root causes**, **openness about shortcomings**, **respect for teammates**, and **courage to change familiar habits**.

## 12. Handling Pairs of Values That Seem to Conflict

### 12.1. Commitment and Adaptation

**Misconception:** “Once committed, the plan cannot change.”

**How to handle:** Commit to goals and quality; adapt scope or approach when new evidence arrives. Per the Scrum Guide, during a Sprint no changes are made that endanger the Sprint Goal, quality does not decrease, the Product Backlog is refined, and scope may be clarified and renegotiated with the Product Owner. Only the **Product Owner** has the authority to cancel a Sprint if the Sprint Goal becomes obsolete.

### 12.2. Focus and Responding to Incidents

**Misconception:** “Focus means accepting nothing outside the Sprint Backlog.”

**How to handle:** Assess urgency. Critical incidents require response per process and authority; make impacts on Sprint Goal, WIP, and forecast transparent. Ordinary ideas belong in the Product Backlog for ordering rather than interrupting mid-Sprint.

### 12.3. Openness and Security

**Misconception:** “Openness means sharing full customer logs in public channels.”

**How to handle:** Share status and risks with authorized people, use redacted data, and comply with access controls and security policies. Openness about issues does not require violating privacy.

### 12.4. Respect and Vigorous Debate

**Misconception:** “Respect means never challenging a teammate's design.”

**How to handle:** Critique assumptions, evidence, and impact; avoid personal attacks. For example: “Which retry scenario makes this design unsafe?” works better than “You always design things wrong.”

### 12.5. Courage and Prudence

**Misconception:** “Courageous people accept risks to hit the date.”

**How to handle:** Courage is doing what is right given current information: reporting risk, trimming scope, testing, or halting rollout when needed. Acceptable risks must be judged by consequences, reversibility, and appropriate authority.

### 12.6. Openness and Psychological Safety

**Misconception:** “We encouraged openness yet people stay quiet, so they lack Scrum spirit.”

**How to handle:** Inspect leadership behavior and the consequences of raising bad news. If every delay reported brings public punishment, silence is a predictable reaction. Change the communication environment and systemic accountability, rather than just telling individuals to “speak up.”

## 13. Common Anti-Patterns and Corrective Measures

| Anti-Pattern | Value Harmed | Concrete Measure |
| --- | --- | --- |
| Product Owner or manager forces “commit to all stories” despite high uncertainty. | Commitment, openness, respect | Focus on Sprint Goal, check capacity and evidence, negotiate scope openly. |
| Daily Scrum turns into reporting who is busiest. | Focus, respect | Ask about goal progress, blockers, and shared plan. |
| Team starts many new tickets whenever someone is free, even while Review is clogged. | Focus, commitment | Prioritize finishing, adjust WIP, and help teammates. |
| Hiding bugs so Sprint Review dashboard stays “green.” | Openness, courage | Record accurate DoD status, surface impact, and plan fixes. |
| Retrospective assigns personal blame, making people afraid to speak. | Respect, openness | Use data to examine the work system; discuss behaviors and conditions, do not humiliate. |
| Senior person dismisses technical input before hearing it out. | Respect, courage | Ask for examples, test assumptions, and keep decision rights clear. |
| Using “courage” to justify deploying without essential tests. | Courage, commitment | Protect DoD, consider limited rollout or deferring risky scope. |
| Stakeholders keep adding work without deciding what to drop. | Focus, commitment | Expose opportunity costs and order the Product Backlog by value. |
| Team closes many stories while users fail to reach their goal. | Commitment, focus, openness | Inspect outcomes, feedback, and adjust Product Goal/backlog if needed. |
| Praising constant overtime as a model of “commitment.” | Commitment, respect | Value sustainable pace, improve forecasting, reduce WIP and systemic risk. |

## 14. Observing Progress Without Turning Values into Distorting KPIs

Scrum Values are not directly measured by lines of code, meeting counts, or story points. If an organization scores individuals on “courage level,” members may perform theater rather than surface useful facts.

Instead, teams should combine **behavioral signals** with **product and work-system outcomes**:

| Question | Reference Signal | Limitation |
| --- | --- | --- |
| Is the team committed to shared goals? | Clear Sprint Goal; collaboration to get stories Done; Increment meets DoD. | Do not infer personal spirit solely from completed item count. |
| Is the team focused? | WIP, review wait time, interruptions, and completion of critical flows. | Low WIP does not automatically prove priorities are valuable. |
| Is the team open? | Impediments raised early, assumptions documented, uncertainties shared in proper channels. | More reported issues can reflect better detection, not declining performance. |
| Is the team respectful? | Multi-directional discussion; evidence-based reviews; minority views examined. | Context matters; do not infer merely from speaking counts. |
| Is the team courageous? | Significant risks raised on time; tough decisions recorded and tracked. | Do not count objections or stopped releases as quotas. |
| Is the product actually advancing? | Task completion rate, user feedback, bugs and stability, experiment results. | Before/after metric shifts alone do not prove causality. |

**Cycle time, throughput, and WIP** help teams see the impact of multitasking and review waits. **DORA** metrics help observe delivery capability and stability. Yet results must be read in context and **never replace product goals**. Never use velocity to rank teams or pressure someone to “commit” to more story points.

### 14.1. Improvement Questions Better Than a Value Scorecard

In a retrospective, a team can ask:

1. “When was the last time we knew something was wrong yet hesitated to say it?”
2. “Is any active work not serving the Sprint Goal that we haven't dared defer?”
3. “What prevented a member from having what they needed to make decisions proactively?”
4. “How did we handle a tough disagreement using evidence?”
5. “What small improvement can we test right away next Sprint, and what will we observe?”

These questions aim to **enable behavioral change**, not hunt for who is least courageous or least committed.

## 15. Case Exercises

### Case A — “Commit to All Ten Stories”

During Sprint Planning, team capacity is uncertain due to upcoming maintenance on a partner test environment. A manager asks Developers to commit to finishing all ten user stories, saying “Scrum values Commitment, so you have to promise.”

**Questions:**

1. What does commitment in the Scrum Guide actually refer to?
2. How do the Product Goal, Sprint Goal, and Definition of Done guide selection?
3. What do Developers and the Product Owner need to discuss?
4. What should the team say if data is insufficient to promise finishing ten stories?

**Reference guidance:** Commitment is to achieving goals and supporting one another, not guaranteeing a fixed number of stories. The Scrum Team crafts a valuable Sprint Goal; Developers select work supporting that goal within current capacity and make dependencies visible. If difficulties arise, scope is clarified and renegotiated appropriately while quality remains intact. Management should not turn Commitment into pressure to hide risk.

### Case B — Bug Hidden for a Pretty Report

Near Sprint Review, a Developer notices the signup flow can create duplicate accounts when two requests arrive concurrently. A teammate suggests “mention it later because stakeholders are waiting for the demo.”

**Questions:**

1. Which Scrum Values are being challenged?
2. How can the issue be raised both clearly and respectfully?
3. If it has not met DoD, can the feature be marked Done?

**Reference guidance:** Openness about risk, courage to protect quality, respect for listeners, and commitment to a usable Increment. Document reproduction steps, impact, and mitigation options; state clearly what has not met DoD. Do not use a polished surface demo to substitute for verified behavior.

### Case C — Daily Scrum “Boosting Productivity” While WIP Swells

Everyone always holds three tickets. The Review column waits two days; items near Done get no help. The Daily Scrum consists only of rounds reporting “what I did yesterday.”

**Questions:**

1. What changes do the values of focus and commitment suggest?
2. How could Developers redesign their Daily Scrum?
3. Which flow metrics help evaluate an improvement experiment?

**Reference guidance:** Start from the Sprint Goal, examine what blocks critical flows, and prioritize reviewing and finishing before pulling new work. Try appropriate WIP limits and track cycle time, wait time, throughput, and defects. Never judge solely by tickets in progress.

### Case D — A Newcomer's Input Is Dismissed

During refinement, a new member warns that an API storing appointment times in local time may cause errors when users change time zones. A senior member says “you haven't worked on large systems, so don't worry.”

**Questions:**

1. Which values does this affect?
2. What alternative conversation protects quality and avoids personal conflict?
3. How do you decide whether a technical spike is needed?

**Reference guidance:** Respect for capability, openness, and courage to listen to dissenting views. Ask for a concrete example, test time-zone scenarios, assess impact, and decide on further checks if uncertainty is high. Design quality is judged by evidence, not the seniority of who raised the point.

### Case E — Choosing Between Demo and Safety

A payment feature has a working UI, yet testing reveals retry handling records transactions twice. A customer showcase happens tomorrow.

**Questions:**

1. Is “courage” deploying on time to show resolve, or stating limitations plainly?
2. Can it be demonstrated safely in a controlled environment while openly stating it is not Done?
3. Who needs to be involved in the release decision, and which conditions cannot be skipped?

**Reference guidance:** Courage is managing risk responsibly, stating status candidly, and choosing a demo/release approach that causes no harm. If quality standards are unmet, do not call it a Done Increment; actual release must follow appropriate processes and authority. Renegotiate scope or dates instead of skipping tests.

## 16. Team Workshop: Turning Values into Behavior

A team can run a 30–45 minute session in a retrospective or workshop:

1. **Pick a recent real situation:** an urgent interruption into the Sprint, a late-discovered bug, a review conflict, or a missed forecast.
2. **Write observable facts**, avoiding personal labels: “Story A waited three days for review,” not “B is irresponsible.”
3. **Map the five values:** which value was demonstrated, which was missing, and what was the systemic cause?
4. **Propose two improvements:** one changing collaboration; one changing engineering or policy.
5. **Choose one small experiment:** owner, trial duration, measurement signals, and review point.
6. **Evaluate results** in the next Sprint; keep or adapt the practice.

### Ready-to-Use Table Template

| Question | Team Answer |
| --- | --- |
| What is the actual problem/condition? | ... |
| How are the Sprint Goal or Product Goal affected? | ... |
| How is commitment being understood or practiced? | ... |
| What is causing the team to lose focus? | ... |
| What information was not shared early enough? | ... |
| Whose perspective has not been respected enough? | ... |
| Which tough decision is the team avoiding? | ... |
| What small change can we try right away? | ... |
| Who owns it, by when, and with what verification signals? | ... |

### Example Workshop Output

**Problem:** Stories routinely finish coding yet wait for review until Sprint end.

**Analysis by values:** Commitment to the Increment had not translated into shared responsibility; focus was scattered by starting too much new work; people hesitated to call out the review bottleneck; skilled reviewers were overloaded.

**Experiment:** Next Sprint, Developers prioritize reviewing items near Done before pulling new work; agree to flag waits over one day; inspect review wait time, cycle time, and regression defects at the next retrospective.

**What to avoid:** Turning the output into “make everyone close more tickets” without addressing the wait queue.

## 17. Checklist for Practicing the Five Scrum Values

### During Planning

- [ ] The Sprint Goal is clear and tied to a valuable outcome, not just a list of tasks.
- [ ] Developers have a real voice regarding capacity, dependencies, and execution approach.
- [ ] There is room to say “we don't know yet” and state assumptions and risks without punishment.
- [ ] Definition of Done and safety constraints are not trimmed by default to boost story counts.

### During the Sprint

- [ ] Everyone understands shared priorities and helps clear blockers toward the Sprint Goal.
- [ ] The team prioritizes finishing key work before opening too much new work.
- [ ] Bugs, difficulties, and forecast changes are surfaced early with verifiable information.
- [ ] Technical discussions critique approaches without belittling participants.
- [ ] Major risks are handled according to authority and policy, not hidden out of fear of bad news.

### During Inspection and Improvement

- [ ] The Sprint Review inspects actual Increments and user feedback, not just progress boards.
- [ ] The Retrospective creates an opportunity for candor, not blame.
- [ ] The team chooses at least one concrete improvement action and reviews its impact.
- [ ] Outcome, quality, and workflow metrics are used to learn, not to rank personal character.

## 18. Core Takeaways

The five Scrum Values answer five interconnected questions:

1. **Commitment:** Which goal do we share accountability for, and how do we support each other?
2. **Focus:** What is the most important work to finish to advance toward the goal?
3. **Openness:** What is really happening, including risks and unknowns?
4. **Respect:** Are we listening to and trusting one another's capabilities within proper accountabilities?
5. **Courage:** What is the right thing that is hard to say or do right now?

A team cannot build effective Scrum simply by memorizing five keywords or holding every event. The values must show up in **daily decisions, communication, quality protection, and responses to new feedback**. They uphold the three pillars of transparency–inspection–adaptation so Scrum genuinely helps deliver useful Increments, learn early, and improve continuously.

Practices such as **Kanban** (visualizing flow, limiting WIP) and **XP** (TDD, CI, refactoring, pair programming) can reinforce focus, collaboration, and courage to change safely. However, they do not replace the accountabilities, artifacts, events, and values defined in Scrum.

### Foundational References

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — official source on the five Scrum Values, three pillars, accountabilities, events, artifacts, and commitments.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — four Agile values emphasizing collaboration, feedback, and working software.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — principles on collaboration, early delivery, quality, and improvement.
- [The Kanban Guide](https://kanbanguides.org/) — reference on viewing workflow and limiting WIP.
- [DORA](https://dora.dev/) — reference on measuring software delivery capability and operational reliability.
