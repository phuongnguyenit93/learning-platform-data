# Evaluating Team Decisions Against the Four Agile Values and Twelve Principles

> **Key message:** Agile is not a set of ceremonies certified merely by running Sprints, writing user stories, or putting up a Kanban board. A software development team practices Agile when it **makes deliberate decisions, checks impacts on people and user value, delivers reliable software, learns from feedback, and changes its approach when new evidence arrives**. The four values and twelve principles of the *Manifesto for Agile Software Development* serve as a **lens for examining choices and trade-offs**, not a mechanical checklist for scoring.

## 1. Learning Objectives

After this lesson, you can:

1. Accurately explain the spirit of the **four Agile values**: individuals and interactions; working software; customer collaboration; responding to change—while understanding that the items on the right **still have value**.
2. Interpret the **twelve Agile principles** by theme: delivering value, early feedback, collaboration, motivation, communication, measuring progress, sustainable pace, technical quality, simplicity, self-organization, and continuous improvement.
3. Distinguish **observations/facts, interpretations, assumptions, options, mandatory constraints, decisions, and outcomes** when reviewing a team decision.
4. Use a **four values × twelve principles matrix** to ask the right questions and spot tensions rather than arbitrarily declaring a team "Agile or not Agile."
5. Evaluate common decisions: locking the backlog, changing the Sprint Goal, splitting user stories, cutting tests to meet a deadline, handling incidents, prioritizing documentation, code reviews, and user feedback.
6. Apply Scrum, Kanban, and XP at the **appropriate level of purpose**, avoiding equating Agile with a single framework or tool.
7. Write a **concise decision record** stating the product goal, options, evidence, relevant values/principles, risks, decision authority, experiment, and review milestone.
8. Select appropriate measures across **outcomes, Increment/DoD, WIP, throughput, cycle time, work item age, quality, and work pace**, without treating metrics as goals in themselves.
9. Analyze an end-to-end scenario on a **lesson save-and-resume flow** involving users, Product Owner, Developers, operations, and stakeholders across time zones.
10. Propose a verifiable change when a current decision **contradicts values/principles** or fails to produce expected results.

## 2. Opening Scenario: "We Followed Scrum by the Book"

A Scrum Team building an online learning platform declares:

> "We are Agile: full attendance at Sprint Planning, regular Daily Scrums, story points in the backlog, slides at Sprint Review, and rising velocity on our dashboard."

Yet over the last three Sprints:

- The Product Owner receives feedback that learners **are unsure whether progress was saved** on unstable networks, but the backlog still prioritizes changing UI colors because the quarterly plan was locked.
- An API status change was discussed on a call, yet a Developer in another time zone could not attend and never saw updated **acceptance criteria**.
- Many PBIs are reported "code done" at Sprint end; integration tests wait on environments, so they fail to meet the **Definition of Done**.
- The team skips refactoring and error-path testing to "protect velocity," leading to regression bugs and production incidents.
- Developers repeatedly work overtime; the Retrospective notes "we need better communication" without changing any practice.

One side says "the team isn't following Scrum," while another says "Agile allows flexibility so that's fine." Both claims **fail to evaluate concrete decisions and outcomes**.

Evaluating against the Agile Manifesto requires asking:

1. Which **actual decisions** produced those outcomes?
2. What did they prioritize, what did they trade off, and were there mandatory constraints?
3. Is there evidence that the software creates value and users are heard?
4. Which **values and principles** do the decisions align or conflict with?
5. If we change how we work, **what will be verified**, when, and by what indicators?

**A team's agility cannot be judged merely by meeting counts, ticket counts, velocity, or tool names.**

## 3. Understanding the Manifesto Correctly Before Using It for Decisions

### 3.1. The Four Values Are Relative Priorities, Not Bans

In 2001, the Manifesto for Agile Software Development stated four pairs of values. They can be summarized alongside decision questions:

| Higher Priority | Still Has Value | Question When Deciding |
|---|---|---|
| **Individuals and interactions** | Processes and tools | Are tools/processes helping people coordinate, or forcing people to serve the tools? |
| **Working software** | Comprehensive documentation | Do we have a working Increment and quality evidence, or only progress reports? |
| **Customer collaboration** | Contract negotiation | Are we learning from users/stakeholders while respecting real obligations? |
| **Responding to change** | Following a plan | Is the plan treated as an adjustable hypothesis, or a rigid chain even when evidence shifts? |

The Manifesto explicitly states that **there is value in the items on the right**, though we value the items on the left more. Therefore:

- Do not use "people over processes" to skip security controls or reduce decisions to untraceable verbal chats.
- Do not use "working software over documentation" to omit acceptance criteria, API contracts, runbooks, or mandatory compliance evidence.
- Do not use "collaboration over contracts" to ignore signed terms or approval authorities.
- Do not use "responding to change over following a plan" to alter Sprint Goals arbitrarily or ignore the consequences of changes.

### 3.2. The Twelve Principles Add Depth to the Four Values

Remembering only four pairs could let a team invoke "flexibility" to abandon planning or invoke "people" to meet nonstop. The **twelve principles** clarify what Agile aims for: **early customer value, working software, welcoming change, continuous collaboration, trusted people, sustainable pace, good technical design, and regular self-adjustment**.

The sections below **paraphrase by meaning** rather than quoting the Manifesto verbatim. Numbering **P1–P12** is retained for cross-reference with the [12 Principles](https://agilemanifesto.org/principles.html).

### 3.3. Values Guide, Principles Question, Practices Are Choices

| Layer | Example | Do Not Mistake It For |
|---|---|---|
| **Value** | Prioritizing meaningful interaction over formal bureaucracy | "All processes are bad" |
| **Principle** | Business and engineering collaborate regularly; deliver working software early | "Must hold a two-hour meeting every day" |
| **Practice** | Three Amigos, pair programming, user story mapping, CI | "Every practice is mandatory to be Agile" |
| **Framework / Method** | Scrum, Kanban, XP | "Doing Scrum automatically achieves all 12 principles" |
| **Tool** | Backlog board, Git, CI, video calls, dashboards | "Installing a tool changed culture and outcomes" |
| **Evidence** | Learners successfully resume lessons; PBIs meet DoD | "Moving tickets to Done equals real value" |

A sound choice may **combine different practices** to serve the same value, depending on the product and team conditions.

### 3.4. How to Read a Controversial Agile Statement

Take the statement: "Working software over documentation means we don't need to update the API contract."

Check:

1. **Purpose:** Is the aim to cut time spent on documentation that creates no value?
2. **Consequence:** Does lacking an API contract cause frontend/backend divergence and integration failures?
3. **Who is affected:** Users getting wrong alerts, reviewers unable to verify?
4. **Constraints:** Are there mandatory security/contract requirements to record?
5. **Alternative:** Update a **concise, versioned, tested contract** instead of writing lengthy prose docs.

Conclusion: **eliminating unnecessary documentation** fits Agile's spirit; **omitting essential information so software stops working reliably** contradicts the very value prioritizing working software.

## 4. The Four Values as Four Questions When Deciding

### 4.1. V1 — Individuals and Interactions Over Processes and Tools

**Situation:** A backend Developer needs to understand a timeout edge case. The team requires filing a long ticket and waiting through three approval levels before asking the Product Owner, even though the PO and Tester are available.

**Issue to examine:** Does the current procedure truly protect quality/decision rights, or merely create wait time?

**Options to try:**

- A short conversation among the Product Owner, Developers, and Tester to clarify examples.
- Then update acceptance criteria and the API contract where absent members can read them.
- Keep mandatory controls/authorities intact; do not use verbal calls to replace formal approvals.

**Good signals:** fewer clarification loops, lower work item age, shared examples across roles, no increase in quality defects.

**Pitfall:** turning "need interaction" into nonstop meetings or deferring to whoever speaks loudest. Valuable interaction must **enable others to act** and leave an appropriate record.

### 4.2. V2 — Working Software Over Comprehensive Documentation

**Situation:** At Sprint end, a report claims "85% of progress-saving is complete," yet E2E tests do not run and there is no Increment meeting DoD.

**Issue:** Percentages on a dashboard do not prove learners can safely save and resume lessons.

**Options to try:**

- Split PBIs into small vertical slices with verifiable user behavior.
- Integrate and run tests frequently instead of pushing testing to the final day.
- Update documentation that **genuinely supports operations, handoffs, and user safety**.
- Never mark Done while mandatory checks are missing.

**Good signals:** usable Increment, real feedback, DoD met, fewer regression bugs.

**Pitfall:** "runs on my laptop" does not automatically mean **working software** integrated to product quality requirements.

### 4.3. V3 — Customer Collaboration Over Contract Negotiation

**Situation:** The initial contract says "save progress," yet feedback reveals learners care most about **not losing progress on weak networks**.

**Issue:** Does the team understand user intent and collaborate with stakeholders to verify it, or merely tick off a feature checklist?

**Options to try:**

- The Product Owner discusses findings with appropriate stakeholders/learners.
- Clarify what can change within contract bounds and what requires approval.
- Trial a slice clarifying **CONFIRMED/FAILED/UNKNOWN** statuses and check its effect.
- Use results to adjust the Product Backlog and transparently communicate risks/opportunity costs.

**Good signals:** fewer misunderstood needs, early feedback, learner outcomes trending upward once enough data exists.

**Pitfall:** collaboration does not allow stakeholders to unilaterally waive legal, security, or contractual commitments.

### 4.4. V4 — Responding to Change Over Following a Plan

**Situation:** The team planned to build animations for a "Resume" button, but learner testing uncovers a critical bug in the progress-saving flow.

**Issue:** Is the plan updated based on new information and value goals?

**Options to try:**

- Present evidence and learner impact.
- Product Owner re-orders the backlog; Developers assess engineering and Sprint Goal impact.
- Adjust scope to protect quality and the goal without arbitrarily swapping the Sprint Goal.
- If an active incident exists, follow incident-response policy.

**Good signals:** proportional response to signals, not shipping critical bugs just to preserve an old baseline; stakeholders understand trade-offs.

**Pitfall:** switching tasks on every "urgent" ping is not smart adaptation; it often signals **high WIP and lacking prioritization**.

### 4.5. One Decision Can Serve Multiple Values

Example: **building API contract tests and jointly clarifying save-state examples**.

| Value | Connection |
|---|---|
| **V1** | Helps PO, frontend, backend, and Tester discuss around shared examples |
| **V2** | Turns decisions into executable behavior checks on the build |
| **V3** | Grounds UI states in real learner experience |
| **V4** | When API contracts shift, tests surface diffs early for adjustment |

An action need not "score all four values" to be chosen; what matters is **knowing its goal, consequences, and limits**.

## 5. Principles P1–P3: Early Value, Adaptation, and Frequent Delivery

### 5.1. P1 — Highest Priority Is Satisfying Customers Through Early and Continuous Valuable Delivery

**Interpretation:** The goal is not shipping a massive feature bundle after months without testing demand. The team seeks to build **something useful, usable, and feedback-ready** early.

**Illustrative decision:**

- Option A: spend three months building a complete "smart study notification system" before exposing anything to users.
- Option B: first deliver reliable progress saving in one lesson flow, measure errors and return rates, and only then expand study reminders.

If B satisfies value and mandatory controls, it usually reduces uncertainty sooner. Still, **delivering small never permits shipping unsafe software, missing DoD, or harming learner data**.

**Evaluation question:** "What **verifiable value** do users receive earliest, where, and with what evidence?" Do not ask only "how many tickets closed?"

### 5.2. P2 — Welcome Changing Requirements, Even Late in Development

**Interpretation:** New insight about customers, technology, or context can emerge late. The team preserves the ability to **evaluate and respond to valuable changes** instead of rejecting them solely because "the plan was locked."

Example: the Product Owner learns learners frequently drop connections:

- Weak response: "No changes allowed—the sprint is locked."
- Also weak response: "Stop all other work immediately without assessing impact."
- Better response: verify the signal, impact, and urgency; see which change serves the Product Goal; negotiate scope, forecast, and maintain quality.

**Distinction:** late changes may cost extra effort or affect contracts/obligations. **Welcoming change does not mean immediately accepting everything**, but *staying open to valuable information and deciding responsibly*.

### 5.3. P3 — Deliver Working Software Frequently, Preferring Shorter Timescales

**Interpretation:** The longer the feedback loop, the longer wrong assumptions survive. The team strives to **integrate and produce quality Increments** at a fitting cadence rather than waiting until every piece is finished before checking.

Example of two teams:

- Splitting UI, API, and database into three sequential phases each ending in a report → no complete learning flow until quarter-end.
- Or slicing **vertically**: save one valid checkpoint, read it back, handle timeouts, then expand across devices.

Cadence can be days or weeks depending on product and risk. **There is no single mandatory production release frequency for all products**; yet teams should actively shorten assumption-testing and integration loops.

### 5.4. P1–P3 Comparison Table

| Principle | Signs of Fit Decisions | Anti-Pattern Signals | Evidence to Check |
|---|---|---|---|
| **P1** — Early & continuous value | Slices create user benefit and feedback | Only reporting output; no idea how learners benefit | Outcomes, feedback, Increments meeting DoD |
| **P2** — Welcome change | Policy exists to assess new data and adapt order/scope | Plan frozen regardless of incidents or strong signals | Decision logs, reasoned backlog changes |
| **P3** — Deliver frequently | Continuous integration, verifiable slices | Integration/testing pushed to end; long time to feedback | Increment cadence, build quality, cycle time |

### 5.5. Trade-Off Scenario: Release Early or Wait for Verification?

If a learning-data feature lacks full authorization testing, the answer is **not** "P3 demands early delivery so ship anyway." Options include:

- Narrow scope to a slice **without uncontrolled risk**.
- Use a test environment to verify with authorized participants.
- Complete tests/DoD and release controls before exposing to users.
- Re-forecast delivery timing and communicate the evidence.

P1 and P3 apply within **reliable working software**; never trade unauthorized risk onto learners for speed.

## 6. Principles P4–P6: Collaboration, Motivation, and Effective Communication

### 6.1. P4 — Business People and Developers Must Work Together Daily / Regularly

**Interpretation:** Business truth cannot be written once and "thrown over the wall" to engineering. As understanding evolves, frequent enough coordination reduces rework.

An appropriate decision:

- Product Owner, Developers, and Tester clarify **saved / unsaved / unknown** examples before coding.
- Questions needing decision-makers are explicitly assigned; conclusions update acceptance criteria.
- Unclear items stay visible in the backlog rather than Developers guessing.

This does not mandate **a long meeting every day**; interaction can occur via live conversation or structured async as needed. In Scrum, the Product Owner is accountable for the Product Backlog, yet **collaboration is more than "sending tickets for PO approval."**

### 6.2. P5 — Build Projects Around Motivated Individuals, Give Support and Trust Them

**Interpretation:** Teams need **clear goals, support, environments, suitable authority, and trust** to determine how to execute. Micromanaging minutes online or commit counts erodes motivation and transparency.

Illustrative decision:

- Weak approach: manager dictates each person close five tickets/day; every PR needs manager sign-off regardless of technical authority.
- More helpful approach: Product Owner clarifies value, Developers self-plan engineering and uphold DoD, Scrum Master helps clear impediments; the organization supplies needed environments, permissions, and time.

**Trust does not mean zero verification:** the team still relies on Done criteria, reviews, security controls, user outcomes, and open accountability. Trust pairs with **transparency and self-management**, not immunity from responsibility.

### 6.3. P6 — Face-to-Face Conversation Is the Most Efficient and Effective Method of Conveying Information

**Interpretation:** When ambiguity is high, dialogue is needed to explain and verify shared understanding fast. The Manifesto highlights **direct conversation** as rich communication, yet that does not mean **every team must sit in one office** or every update demands a video call.

In distributed teams:

- Use video/audio for high-trade-off decisions and pairing/debugging when genuinely helpful.
- Use docs, chat/PRs, and decision logs so colleagues in other time zones can read them.
- Before a meeting, share **problem, options, examples**; afterward record **decided/undecided, owners, current source of truth**.
- Respect working hours and participants' accessibility.

**Anti-pattern:** "P6 says face-to-face, so anyone turning off their camera on a midnight call isn't collaborating." That ignores accessibility, sustainable pace, and the principle's true intent.

### 6.4. P4–P6 Comparison Table

| Principle | Good Question | Distortion to Guard Against | What the Team Can Do |
|---|---|---|---|
| **P4** | Are business-savvy people engaged when Developers need decisions? | Business and engineering operate like two handoff assembly lines | Continuous refinement, Three Amigos, sourced decisions |
| **P5** | Does the team have capability, authority, and trust to execute? | Micromanagement, approval bottlenecks on routine actions | Clarify decision rights, support environments, pairing |
| **P6** | Does communication build shared understanding without excluding other time zones? | Long status meetings, lost conclusions, or 24/7 availability expectations | Sync when ambiguous, async when clear, document outcomes |

### 6.5. Accountability Does Not Vanish When "Everyone Collaborates"

A group can discuss openly while still knowing:

- Who is accountable for **Product Backlog ordering**?
- Who creates the Increment and holds the **Definition of Done**?
- Who supports Scrum effectiveness and removes impediments?
- Who holds authority over security/legal/operational controls where applicable?

In Scrum, those are **Product Owner, Developers, and Scrum Master** for Scrum-defined accountabilities, while the organization may hold **additional authority** over risk and obligations. Collaboration does not turn every decision right into an equal majority vote.

## 7. Principles P7–P9: Measuring by Software, Sustainable Pace, and Technical Quality

### 7.1. P7 — Working Software Is the Primary Measure of Progress

**Interpretation:** Hours logged, story points, or code-completion percentages cannot replace **proving a capability actually runs and meets quality criteria**.

Examples:

- A PBI marked "Done" because code merged while integration checks fail **is not an Increment meeting DoD**.
- A demo using mock data unrepresentative of real learner conditions must state its scope rather than masquerading as a complete shipped feature.
- One small usable release passing proper tests and receiving feedback informs more than ten pages claiming "90% complete."

**Do not misread** P7 as "outcomes don't matter"; working software proves product-building progress, while **whether users achieve desired results** still requires separate measurement.

### 7.2. P8 — Agile Processes Promote Sustainable Development at a Constant Pace Indefinitely

**Interpretation:** Agile does not accelerate via endless overtime. Sponsors, Developers, and users should aim for a **maintainable pace**, because exhaustion increases defects and technical debt.

Anti-pattern decision:

> "Skip Retro, skip error-path tests, and have the whole team work nights until the committed ticket count is hit."

An alternative:

- Limit WIP and slice smaller to raise completion reliability.
- Clarify opportunity costs when incidents occur.
- Plan around **real capacity**, accounting for leave, reviews, support, and dependencies.
- Fix root causes of recurring incidents rather than firefighting alone.
- Never treat worker silence as proof they are not overloaded.

**Sustainable** does not mean emergencies never happen, but that **emergency handling and recovery do not rely on chronic burnout**.

### 7.3. P9 — Continuous Attention to Technical Excellence and Good Design Enhances Agility

**Interpretation:** Ability to respond to change depends on architecture, tests, and quality. If every change causes regressions, the team grows less Agile regardless of how flexible the backlog looks.

Supporting practices:

- **TDD** for small rules; do not treat unit tests as sufficient for all risks.
- **Continuous Integration** to quickly see whether changes integrate.
- **Pairing/code review** to share knowledge and catch bad assumptions.
- **Refactoring and simple design** to keep change costs reasonable.
- **Contract/integration tests** to guard UI–API boundaries.
- **Real incident observation** to update verification.

A smart choice may **dedicate capacity to foundational engineering** instead of always adding new features. State desired effects: fewer bugs, early integration, shorter lead time for future changes—not merely "raise test coverage" for vanity.

### 7.4. P7–P9 Comparison Table

| Principle | Good Evidence | Anti-Pattern | Practices to Consider |
|---|---|---|---|
| **P7** | Working, integrated Increment meeting DoD | Rising velocity with nothing usable | Vertical slices, risk-based E2E checks |
| **P8** | Steady delivery pace, reasonable load, little chronic overtime | Using overtime as a permanent "buffer" | WIP, real capacity, defined on-call policy |
| **P9** | Reliable CI, regressions prevented/caught early | Skipping refactoring/tests for feature count | Targeted XP/TDD/CI, reviews, refactoring |

### 7.5. P7 and P9 May Tension on the Surface Yet Reinforce Each Other

A team might worry that spending a Sprint fixing flaky tests **reduces immediate feature count**. Yet when flaky tests force every change to rerun repeatedly, continuing feature work can cost even more:

1. Analyze root causes, evidence, and actual impact of flaky tests.
2. Identify a small improvement, such as **isolated test data**.
3. Note opportunity cost and expected benefit: fewer false red builds, higher CI trust.
4. Trial, measure, and assess effect instead of assuming all internal work automatically adds value.

**Working software** and **technical quality** are not opposing choices; quality is what enables software to keep working as it changes.

## 8. Principles P10–P12: Simplicity, Self-Organization, and Continuous Improvement

### 8.1. P10 — Simplicity: Maximizing the Amount of Work Not Done

**Interpretation:** Value does not scale with feature count, lines of code, document count, or meetings. The team seeks the **smallest solution sufficient to create and verify value** within required quality/constraints.

Example:

- Hypothesis: learners drop out because they do not know whether progress saved.
- Option A: build an AI study recommendation engine, badges, gamification, and a new dashboard.
- Option B: first display accurate save status and verify whether drop-offs decline.

If data indicates the main issue is save status, B **avoids building unneeded parts**. Yet "simplicity" must never drop mandatory logging, access controls, or essential data recovery.

**P10 does not mean sloppy minimum-effort work**. It means **avoiding work that creates no value**, while keeping sufficient verification and design.

### 8.2. P11 — Best Architectures, Requirements, and Designs Emerge from Self-Organizing Teams

**Interpretation:** People closest to technical problems and users need authority to coordinate and choose within their responsibilities. Good design often emerges through **experimentation, dialogue, and adaptation**, not purely top-down decrees from a title.

Example:

- Product Owner states **needed learner outcomes**, risks, and priorities.
- Developers jointly evaluate API contracts, test strategies, simplicity, and changeability.
- Stakeholders/specialists supply information, mandatory controls, or decisions per authority.
- The team learns from real Increments rather than mandating a massive "right upfront" architecture.

In the Manifesto, the principle uses **self-organizing teams**. The Scrum Guide 2020 uses **self-managing Scrum Team** for deciding who does what, when, and how within Scrum. Each term carries its own context and should not be assumed identical everywhere.

**Self-organizing does not mean zero constraints** or everyone ignoring necessary policies.

### 8.3. P12 — Regularly Reflect on Effectiveness, Then Tune and Adjust Behavior

**Interpretation:** Agile is not finished once the team "installs Scrum." The team inspects data, interactions, quality, and outcomes to **change concrete behaviors**, then checks the effect.

A weak Retrospective:

> "Need better communication. Need more tests."

A verifiable improvement:

> "For the next two Sprints, PBIs modifying the save-status API will have accepted examples and contract tests before merge; track clarification loops and late-detected contract bugs; guardrails are unchanged DoD and production quality."

Every retro need not spawn ten tasks. **Picking few improvements, executing them for real, and reviewing** matters more.

### 8.4. P10–P12 Comparison Table

| Principle | Question When Deciding | Common Distortion | Sign of Effectiveness |
|---|---|---|---|
| **P10** — Simplicity | Is there work we don't need yet to verify value? | Expanding scope because "it was in the plan" | Small slices, little rework, clear outcomes |
| **P11** — Self-organizing teams | Who holds the info and accountability to pick how? | Remote technical decrees lacking reality, or individuals violating policy | Team ownership, adaptive design, quality |
| **P12** — Reflect & adjust | What did we learn, what behavior changed, and did it work? | Ceremonial retros never revisiting old actions | Small experiments, evidence, keep–adjust–stop |

### 8.5. Keeping Simplicity Does Not Mean Rejecting Decision Records

A one-page ADR explaining **why the API includes an UNKNOWN state** can save days of clarification loops. It is **just-enough documentation** preventing misunderstanding costs, not waste to delete in P10's name.

Conversely, writing a 200-page spec for three states before running one small test may signal **optimizing document output rather than learning from software behavior**.

Judge by **whether others can safely continue and software is verified**, not page counts.

## 9. Before Evaluating: Separate Facts, Assumptions, Goals, and Decisions

### 9.1. A Decision Can Be Reasonable at the Time Yet Wrong When Context Changes

Suppose at Sprint start the team chose the "Resume lesson" UI. At that moment the Product Owner lacked data showing weak-network learners often lost progress. Mid-Sprint, new support data points to a high-impact bug.

To evaluate fairly:

- **Information available at decision time:** goals, data, limits, and assumptions then.
- **Information emerging later:** user feedback, new tests, incidents, contract changes.
- **Action once more was known:** did the team inspect and adapt?

Do not use hindsight to conclude people earlier **acted in bad faith**. Equally, do not treat an old decision as unchangeable merely because it made sense then.

### 9.2. Six Information Blocks to Distinguish

| Component | Definition | Example |
|---|---|---|
| **Fact / Observation** | Verifiable source or clearly recorded experience | Three progress-loss reports with reproduction steps |
| **Interpretation** | How the team makes sense of facts | Bug may relate to timeout state |
| **Assumption** | Unverified belief currently shaping choices | Most learners have stable internet |
| **Goal / Constraint** | Desired result and non-negotiables | Raise lesson-resume rate; uphold data permission controls |
| **Options / Trade-offs** | Viable courses of action and opportunity costs | Fix timeout first vs. finish animation first |
| **Decision + review trigger** | Who chose what, why, and what evidence reverses it | Trial timeout fix in a small slice; watch bugs and learner behavior |

If someone says "we failed because the Product Owner didn't listen," ask for **facts, timing, decisions, and impact** before turning perception into blame.

### 9.3. One-Page Decision Description Template

~~~text
ID / date / scope:
Product Goal or service objective:
Affected users / stakeholders:
Facts and evidence sources:
Unverified assumptions:
Mandatory constraints and decision authorities:
Options A/B/C:
What each option produces / trades off:
Relevant Agile values:
Relevant principles P1–P12:
Decision and rationale:
Who is responsible for execution and verification:
Evaluation signals (value, flow, quality, sustainability):
Guardrails / non-negotiables:
Review checkpoint and keep–adjust–stop choices:
~~~

For small decisions, condense to a few lines in a PBI/PR. **Detail should match risk, cost of reversal, and number of people affected.**

### 9.4. Decisions Differ from Actions and Outcomes

Example:

1. **Decision:** add contract tests for UNKNOWN state before merge.
2. **Action:** Developers implement tests, wire CI, update contract.
3. **Output:** a new test suite and CI report.
4. **Operational effect:** fewer contract-misinterpretation bugs caught late.
5. **User outcome:** fewer false "Saved" alerts; learners trust lesson resume more.

A team can **execute the right action yet outcomes don't move** due to incomplete hypotheses. Adjust accordingly rather than concluding solely from "we added tests."

### 9.5. Controlling Decision Rights

The Manifesto encourages collaboration, yet a team cannot unilaterally waive:

- Confirmed legal/contractual obligations.
- Mandatory permission, data, and security controls.
- Product Backlog decisions under the Product Owner's accountability in Scrum.
- Emergency/rollout/on-call authorities per organizational policy.

In decisions, specify **who is consulted, who executes, who decides, and who needs informing**. Open collaboration does not turn every authority into majority vote.

## 10. Six-Step Process for Evaluating a Decision Against Agile

### 10.1. Step 1 — Identify the Real Decision and Timing

Do not examine abstract questions like "is the team Agile?" Pick a concrete decision:

> "In Sprint 14, the team kept the backlog unchanged despite reports of learners losing progress."

Record **decision-maker, timestamp, scope, and evidence at the time**. You may need to separate **keeping the Sprint Goal** (reasonable in Scrum if the goal stays valuable) from **ignoring an active severe incident** (potentially harmful).

### 10.2. Step 2 — Clarify Purpose, Constraints, and Affected Parties

Ask:

- What does the Product Goal / Sprint Goal serve?
- Who receives value, and who bears risk if we wait?
- Which obligations, quality limits, and decision rights apply?
- Are there other safe options?

Do not compare options before knowing **mandatory conditions**; speeding up by dropping data-permission checks may be **invalid to choose**.

### 10.3. Step 3 — Check the Four Values, Noting Both Gains and Losses

For each value, ask at least one question:

1. **V1:** Who needs to interact to understand and execute? Are processes/tools helping or blocking?
2. **V2:** When do we get working software and quality evidence? Which docs are truly needed?
3. **V3:** Is there real feedback from customers/appropriate representatives? Are contract obligations upheld?
4. **V4:** Is the decision driven by new info or merely protecting an old plan? Are changes triaged?

Note **expected benefits and potential downsides**, rather than marking "Yes/No" and tallying scores.

### 10.4. Step 4 — Pick the 2–5 Most Relevant Principles and Scan the Full Set

Not every decision needs a separate essay on all 12 principles. Yet to prevent **cherry-picking**:

- Select principles with direct causal relevance to the issue.
- **Quickly scan all P1–P12** to catch principles at risk of violation.
- State why a principle is **not directly material** in this decision, if helpful.
- When apparent conflicts appear, inspect **constraints, alternatives, and long-term impact**.

For instance, skipping tests to ship early looks supportive of P3 while clashing with P7, P9, and even P1's goal. Never use one **convenient principle** as a license for a risky choice.

### 10.5. Step 5 — Select a Small Option That Generates Evidence

A sound option:

- Serves a clear product/user goal.
- Satisfies constraints and the Definition of Done.
- Yields early feedback within manageable scope.
- Has clear **collaborators/authority**.
- Does not trade sustainable pace for endless overtime.
- Can be **adjusted or stopped** if the hypothesis proves wrong.

Sometimes the best decision is **not building another feature**, but gathering missing evidence, cutting WIP, fixing flaky tests, or awaiting necessary legal authority.

### 10.6. Step 6 — Measure Outcomes and Update the Decision

The team sets:

- **One or two value signals:** learners completing, returning, fewer progress-loss events.
- **Delivery signals:** Increment meeting DoD, time to feedback, defects.
- **Flow signals:** WIP, work item age, cycle time, blockers.
- **Guardrails:** security, privacy, permissions, quality, overtime.
- **Review checkpoint:** after one or two Sprints or enough feedback time; not all metrics share the same horizon.

If results deviate from predictions, ask **"Which hypothesis was wrong, which condition shifted?"** rather than hunting a scapegoat when a reasonable trial fails.

### 10.7. Decision Flow

~~~mermaid
flowchart TD
    A["Concrete decision + timestamp"] --> B["Facts, goals, constraints, stakeholders"]
    B --> C["Compare four values: support and trade-offs"]
    C --> D["Scan P1–P12: aligned, in tension, unknown"]
    D --> E{"Violates mandatory conditions?"}
    E -->|"Yes"| F["Reject option / seek authorized clarification"]
    E -->|"No"| G["Pick small action with evidence and guardrails"]
    F --> B
    G --> H["Execute; observe outcome, flow, quality"]
    H --> I{"Achieves purpose?"}
    I -->|"Yes"| J["Keep and standardize useful parts"]
    I -->|"No / unclear"| K["Revise hypothesis, change scope, or stop"]
    J --> B
    K --> B
~~~

This diagram is a **recommended lesson practice**, not a new ceremony or mandatory Manifesto standard.

## 11. Evaluation Matrix: 4 Values and 12 Principles

### 11.1. Four Values Table — Behaviors and Evidence

| Value | Diagnostic Question in Decision Meetings | Evidence to Inspect | Warning Signals |
|---|---|---|---|
| **V1 — People & interactions** | Do people with info and authority share understanding? | Example-driven talks, decisions shared broadly, clear handoffs | Repeated clarification loops, lost chat messages, excluded authorities |
| **V2 — Working software** | When is real behavior verified against DoD? | Integrated Increment, risk-based CI/tests, trial feedback | Green slides with red builds, Done claimed untested |
| **V3 — Customer collaboration** | Which user feedback/outcomes shape decisions? | Usage data, sourced feedback, adjusted Product Backlog | "Contract says so, no need to ask users" |
| **V4 — Responding to change** | Which assumptions were challenged; can we adapt safely? | Decision log, evidence-adapted backlog/plan | Clinging to harmful plans, or thrashing on every message |

**Note:** the table grants no authority to override legal obligations, contracts, mandatory approvals, or the Definition of Done.

### 11.2. Twelve Principles Table — Framing Questions and Signals

| Principle | Evaluation Question | Relevant Signals / Evidence |
|---|---|---|
| **P1 — Early value** | What useful benefit do users get and when? | Outcomes, feedback, valuable Increment |
| **P2 — Welcome change** | Is new information evaluated responsibly? | Sourced ordering/scope decisions |
| **P3 — Frequent delivery** | Is there a working slice to check early? | Feedback cycle, integration, DoD |
| **P4 — Business–tech collaboration** | Are business assumptions clarified before entering code? | AC/examples, answered questions, rework |
| **P5 — Trust motivated people** | Does the team have needed authority, resources, and support? | Impediments cleared, responsible self-management |
| **P6 — Effective communication** | Do parties truly understand the same decision? | Context handoffs, clarification loops, sourced decisions |
| **P7 — Working software measures progress** | Is there Increment quality evidence beyond reports? | DoD, builds/tests, usage behavior |
| **P8 — Sustainable pace** | Is the pace maintainable without chronic overtime? | Overtime, interruptions, on-call load, quality |
| **P9 — Technical excellence** | Do design and tests make changes safer? | CI stability, regressions, rework |
| **P10 — Simplicity** | What work can wait while still verifying value? | Small scope, tested hypotheses, low rework |
| **P11 — Self-organizing teams** | Do people near the work decide how to execute? | Team ownership, trade-off talks, adaptive design |
| **P12 — Reflect & improve** | Did the team trial a behavior change and inspect it? | Executed actions, before–after signals and limits |

**Do not assume every cell must "pass" in every decision.** A UI-copy decision may directly involve P1/P4/P10; a quality-gate decision directly engages P7/P9/P8. Record **what has evidence, what remains assumed, and where conflict risks lie**.

### 11.3. Three-Level Review Sheet, Not Total Scoring

Labels you can use:

| Label | Meaning | Action |
|---|---|---|
| **Supporting** | Choice has plausible mechanism and evidence serving value/principle | Record tracking signals |
| **Tension** | Involves trade-offs or risks needing management | State impact and guardrails |
| **Unknown** | Insufficient data to conclude | Gather evidence or run small trial |
| **Not material** | Very weak link to the decision under review | Avoid forcing artificial answers |

Do not count "Supporting" labels and declare **"9/12 so the decision is right."** Principles have no official weights, and **one severe data-permission breach cannot be offset by many green boxes**.

### 11.4. Example Filled Sheet for a Decision

**Proposal:** drop integration tests to release progress-saving in time for the demo.

| Criterion | Assessment | Rationale |
|---|---|---|
| **V2, P7** | **Tension** | No evidence feature works reliably across UI–API–DB |
| **P3** | **Unknown** | Release might be earlier, yet raises risk of bad feedback/user harm |
| **P8** | **Tension** | Likely post-demo bug fixes and emergency support |
| **P9** | **Tension** | Removes checks at risky boundary, reducing safe changeability |
| **P1, V3** | **Tension** | Learners may lose data and trust; no real feedback gathered |
| **V4** | **Unknown** | Plan shifted for a deadline rather than value insight |
| **Mandatory constraint** | **Fails if integration tests are in DoD** | Cannot report Done or release as meeting quality |

**Alternative decision:** narrow demo scope to an already-verified slice, or demo clearly disclosing environment/limits without claiming Increment Done; keep needed integration tests and state forecast dates transparently. Handle any active incidents per response policy.

## 12. Handling Apparent Conflicts Between Values and Principles

### 12.1. Do Not Use "More Agile" to Pick an Invalid Option

When mandatory constraints exist—security controls, privacy, safety, confirmed contracts—they bound **the feasible decision space**. Compare only valid options inside those bounds; if unclear, ask the proper authority.

For example, **"early release"** never means **dropping access control checks**. Alternatives include narrowing scope, testing earlier, or phased rollout via approved controls.

### 12.2. Working Software (V2/P7) and Essential Documentation

| Polarized Extremes | Right Question | Suitable Option |
|---|---|---|
| "Write full specs before any code" | Which docs reduce misunderstanding and operational risk? | AC, API contracts, concise runbooks/ADRs updated with code |
| "Write zero docs to code fast" | Can others integrate, review, and support safely? | Keep minimal needed decision records and evidence |

The issue is not **more or less documentation**, but whether documentation serves **working software, coordination, and key controls**.

### 12.3. Adaptation (V4/P2) and Protecting the Sprint Goal

In Scrum, when a new request arrives:

- Product Owner evaluates value and Product Backlog order.
- Developers evaluate impact on plan, capacity, and quality.
- Scrum Master supports effectiveness, clarifies Scrum, and clears impediments.
- Be transparent if a real incident demands immediate action.
- **Do not endanger the Sprint Goal or lower quality during the Sprint**; scope may be clarified and negotiated with the Product Owner.

Do not equate **keeping the Sprint Goal** with **changing zero tickets**. Neither treat **welcoming change** as permission for any stakeholder to shove urgent tasks into a Sprint arbitrarily.

### 12.4. Collaboration (V1/V3/P4/P6) and Decision Rights

A new proposal may invite broad discussion without giving everyone **approval power**:

- Users provide context and feedback.
- Product Owner decides Product Backlog order in Scrum.
- Developers decide execution respecting DoD and engineering.
- Control specialists may hold authority over specific obligations per policy.

**Good collaboration** makes decisions rich in info and transparent; it does not erase accountability.

### 12.5. Simplicity (P10) and Technical Excellence (P9)

A small change may still require tests, logging, and minimal architecture to avoid data loss. That **is not "overengineering" merely because it's invisible in the UI**.

Conversely, designing a complex microservices infrastructure upfront when a small module suffices to test a hypothesis can add dependencies without value.

How to balance:

1. Name the risks and quality **genuinely required**.
2. Pick the **simplest design addressing those risks**.
3. Create tests and safe modification seams.
4. Use feedback to decide when to expand/refactor.

### 12.6. Frequent Delivery (P3) and Sustainable Pace (P8)

Frequent delivery can come from **small slices, CI, and lower WIP**, not necessarily overtime or after-hours deployments.

If a team repeatedly stays up all night to hit "daily releases," that optimizes one metric while breaking **P8** and breeding technical defects. Look at safe automation, smaller batches, release/on-call policies, and risk-appropriate schedules.

### 12.7. Adapting Plans to Feedback Without Being Driven by Every Request

Customer signals can be:

- **High-impact incidents** needing immediate response.
- **Grounded usage feedback** for backlog consideration.
- **Personal ideas** lacking value evidence.
- **Confirmed contractual deadlines** with distinct constraints.

Do not treat all four identically. **Intake and triage** let teams listen while keeping priority focus.

## 13. Evaluating Decisions in Scrum

### 13.1. Scrum Supports Empiricism Without Guaranteeing Agility

Scrum provides **accountabilities, events, artifacts, and commitments** for creating value in complex environments. They help organize **transparency, inspection, and adaptation**. Still:

- A Sprint Review can devolve into a slide deck instead of inspecting an Increment with stakeholders.
- Daily Scrum can turn into a roll call instead of Developers adapting their plan toward the Sprint Goal.
- Retrospectives can list 15 actions nobody executes.
- The Sprint Backlog can freeze despite new info.
- Definition of Done can be bypassed to inflate velocity reports.

When evaluating, ask **"is the practice's true purpose being achieved?"** rather than "did the meeting happen?"

### 13.2. Product Goal and Product Backlog: P1, P2, P4, P10

**Decision:** The Product Owner keeps prioritizing new UI screens because of a roadmap, even as users repeatedly report confusing progress-save statuses.

Evaluation:

| Principle / Value | Question |
|---|---|
| **P1/V3** | Is the roadmap creating value learners need, or only shipping outputs? |
| **P2/V4** | Does new feedback invalidate earlier demand assumptions? |
| **P4/V1** | Have PO and Developers clarified what "saved" means with users/specialists? |
| **P10** | Is there a small slice fixing notifications before building extensions? |

An appropriate choice may be **re-ordering the Product Backlog** to verify the priority issue first and making the opportunity cost of deferring animations explicit. This is a **value decision**, not something an automated ticket-sorting tool decides.

### 13.3. Sprint Planning: P1, P3, P5, P8

Sprint Planning works when:

- Product Owner presents **Sprint value** and an ordered Product Backlog.
- Developers weigh **real capacity**, dependencies, quality work, and uncertainty.
- The team crafts a focused Sprint Goal without turning it into a rigid ticket list.
- Testing, reviews, integration, and improvement work are not treated as "outside the Sprint."

**Anti-pattern:** stuffing 50 story points into a Sprint just because the past average was 50, despite leave, incidents, and unready test environments.

**P8 check:** plan around real capacity and sustainable pace, without using overtime to hide bad forecasts.

### 13.4. Daily Scrum: P4, P5, P6, and Adaptation

Daily Scrum is **15 minutes for Developers** to inspect progress toward the Sprint Goal and adapt the Sprint Backlog. It is not a status report for the Scrum Master or managers.

Useful questions:

- "What threatens the Sprint Goal?"
- "Which PBIs are aging, waiting on review/test, or dependent?"
- "Who should sync right after to clear blockers?"
- "Did new info make today's plan unsuitable?"

**Do not force everyone into "yesterday/today/blockers"** as the sole format. Teams may pick any structure that fits purpose and timebox.

### 13.5. Sprint Review: P1, P3, P4, P7

Sprint Review is a **working session inspecting Sprint outcomes and changing context**, collaborating with stakeholders on next steps. It is not merely a final sign-off ceremony.

To check:

| Question | Good Sign | Anti-Pattern |
|---|---|---|
| Is there a real Increment? | Feature meets DoD and runs within presented scope | Mock demo hiding limits; unfinished PBIs reported complete |
| Is there feedback? | Stakeholders question impact, value, priorities | Slides only, applause, meeting ends |
| Is there adaptation? | Product Backlog updates if new info emerges | All feedback deferred because roadmap is frozen |

Never use Sprint Review as an excuse to **run tests only at Sprint end**; quality verification runs throughout the Sprint.

### 13.6. Sprint Retrospective: P8, P9, P11, P12

The Retrospective inspects **quality and effectiveness of how the Scrum Team works**, seeking useful changes.

Example:

- Event: progress-saving integration tests failed at Sprint end three times.
- Condition: UI and backend integrated only on the last day; shared test data.
- Hypothesis: early contract tests and isolated test data will reduce wait times/rework.
- Trial: add two suitable CI checks and slice PBIs vertically for two Sprints.
- Signals: late contract mismatch bugs, work item age, CI stability, production bugs.
- Guardrails: no lowering DoD, no rising overtime.

**P12 is not "force one token change every Sprint"**; it is building learning capacity, running meaningful improvements, and checking outcomes.

### 13.7. When the Sprint Goal Is Threatened

If a real incident causes data loss:

1. Respond and protect users per applicable policy.
2. Expose diverted capacity and affected parts of the Sprint Goal.
3. Developers and Product Owner clarify/adjust scope; quality does not drop.
4. Scrum Master helps remove impediments and support Scrum effectiveness.
5. If the **Sprint Goal becomes obsolete**, only the Product Owner has authority to cancel the Sprint per the Scrum Guide.

Do not distort **P2 welcoming change** into letting any stakeholder inject tasks into a Sprint. Nor cite **"Sprint locked"** to ignore ongoing user harm.

## 14. Evaluating Decisions in Kanban and Workflow Management

### 14.1. What Problems Does Kanban Solve Differently from Scrum?

Kanban helps **define and visualize workflow, control WIP, measure flow, and improve policies**. It can stand alone for a service or complement Scrum.

Do not treat "drawing a three-column board" as proof a team has:

- Controlled work in progress.
- Clear pull policies.
- A product/service goal.
- Work item age tracking and blocker resolution.
- Quality checks when items move to Done.

### 14.2. Example Decision on WIP: P8, P9, P10, and V2

**Observation:** a five-person team has 18 open PBIs, many stuck awaiting review and integration testing. The team keeps pulling new features to "keep everyone busy."

**Proposal:** trial lowering WIP, prioritize finishing near-Done items, clarify Blocked/Review policies, review after two cycles.

| Check | Why Relevant? |
|---|---|
| **P10** | Reduces starting unneeded work; focuses on outcomes |
| **P8** | Reduces context switching and overtime pressure |
| **P9/V2** | Leaves time for review/integration so software truly works |
| **P11** | Developers jointly decide assignment and mutual support |
| **P12** | Checks whether the WIP limit works rather than treating it as eternal law |

**Trade-off:** overly low or mechanical WIP limits can stall independent work or urgent incidents. Hence **there is no universal WIP number**; inspect throughput, cycle time, work item age, quality, and real needs together.

### 14.3. Distinguishing the Four Kanban Metrics

| Measure | Meaning | Decision Question |
|---|---|---|
| **WIP** | Number of started, unfinished items | Have we started too much work? |
| **Throughput** | Items Done in a period | Is finished delivery steady? |
| **Cycle time** | Start-to-Done duration of completed items | How long does outcome feedback take? |
| **Work item age** | Time an open item has existed | Which work has waited too long and needs attention? |

**SLE** (Service Level Expectation) is a probabilistic completion expectation derived from flow data; it does not equal a **contractual SLA** or guarantee. State item type, boundaries, and historical data.

### 14.4. Identifying True Expedites and Limiting Arbitrary Reprioritization

A platform operations team receives two tickets:

- **A:** Production issue causing widespread learner progress loss.
- **B:** A stakeholder wants smooth animation added to the "Resume" button today.

If both A and B receive **Expedite**, the team can disrupt the Sprint Goal/flow while still failing to address the real incident promptly. Base policy on **impact, urgency, risk, and triage authority**, not who complains loudest.

**Classes of service** like Expedite, Fixed Date, Standard, and Intangible are helpful practices to reference, **not four mandatory classes in The Kanban Guide**.

### 14.5. Kanban and P1: Good Flow Still Needs Value

If a team boosts throughput by closing many minor copy-edit tickets while learners still lose progress, **P1 is poorly served**.

Appropriate practice:

- Maintain a product/service goal.
- Order work by value and risk.
- Inspect flow metrics alongside outcomes and quality.
- Reserve capacity to fix root causes of recurring incidents.

**No Sprints does not mean no planning or no customer dialogue.**

## 15. Evaluating Decisions in XP and Technical Quality

### 15.1. XP Supports P7–P9, Without Replacing Value Direction

**Extreme Programming (XP)** includes practices like TDD, pair programming, continuous integration, refactoring, simple design, and small releases. These help **catch mistakes early and preserve changeability**.

Yet XP alone does not decide:

- Which user problem needs solving?
- Which Product Backlog items come first?
- Which legal obligations apply?
- Which incident takes priority?

Combine XP with **product discovery and appropriate workflow management**.

### 15.2. TDD as P9 Evidence, Not a Trophy Metric

For save-progress states, a team might write tests for a rule:

~~~java
// Standalone Java illustration of a small rule; does not represent
// the full save capability or security controls.
enum SaveResult { CONFIRMED, FAILED, UNKNOWN }

final class SaveMessage {
    static String forResult(SaveResult result) {
        return switch (result) {
            case CONFIRMED -> "Đã lưu";
            case FAILED -> "Không thể lưu";
            case UNKNOWN -> "Chưa xác định kết quả lưu";
        };
    }
}
~~~

Unit tests can prove **UNKNOWN never returns the string "Đã lưu"**, yet cannot prove the backend wrote data accurately, the API leaks no info, the UI is accessible, or production runs smoothly.

A P9-aligned engineering decision **selects verification layers by risk**, rather than claiming "90% test coverage suffices for everything."

### 15.3. Continuous Integration: P3, P7, and P9

If UI and API integrate only at Sprint end:

- Contract mismatches surface late.
- PBIs miss DoD despite "finished" code.
- Developers rework under time pressure.

**CI** catches discrepancies early at specific commits/builds, yet **green CI proves only the checks executed within that scope**. Contract/integration tests must be chosen and kept reliable; investigate flaky tests rather than rerunning until green.

### 15.4. Pair Programming: P5, P6, P9, and P11

Pairing helps when:

- Knowledge of a module sits with only one person.
- Debugging complex issues.
- Onboarding a member onto unfamiliar code/tests.
- Evaluating multiple technical options rapidly.

**Two people do not need to pair on every ticket.** If pairing forces a distributed team onto midnight calls regularly, inspect P8. Use **short pairing sessions, async handoffs, and test/decision logs** to keep costs low.

### 15.5. Refactoring: P9 and Responding to Change (V4)

A system taking days to alter one small state due to tangled code can be less agile than one with good tests and modularization. Continuous, targeted, safe refactoring is an **investment lowering the cost of change**.

However, proposing **"rewrite the entire system for six months"** may clash with P1/P3/P10 unless risks and benefits are proven. Choose refactoring **in verifiable slices**, prioritizing areas blocking value or causing incidents.

### 15.6. Small Releases and Feature Flags

The team can:

- Integrate small changes frequently.
- Use feature flags to decouple integrated code from user-exposed functionality when risk warrants.
- Test key toggle states and manage flag lifecycles.
- Roll out gradually, monitor, and recover appropriately.

**Feature flags are not a license to skip testing or data controls**, and rollback does not automatically restore lost data.

## 16. Evaluating Decisions on User Stories, Backlog, and Product Goal

### 16.1. A User Story Is Only One Format for Discussing Needs

A common user story:

> "As a learner, I want to resume my lesson where I left off so I don't repeat finished parts."

It centers **who needs what value and why**, yet alone leaves unclear:

- When does the system confirm saved?
- If the network drops, which status displays?
- Can another user view that progress?
- What verification and Definition of Done apply?
- What stays out of scope in the first slice?

**A user story is not a complete specification contract.** It invites dialogue paired with acceptance examples and tests.

### 16.2. Acceptance Criteria Example in Gherkin

~~~gherkin
Feature: Resume lesson with reliable save status

  Scenario: Receiving confirmed save
    Given a learner is studying a valid lesson
    When the service confirms progress was saved
    Then the UI displays "Đã lưu"
    And the learner can read back authorized progress

  Scenario: Lacking evidence of successful save
    Given a learner submitted a save request
    When the connection drops before receiving reliable confirmation
    Then the UI does not assert "Đã lưu"
    And displays an unknown status per product rules
~~~

Scenarios are **behavioral examples**, not executable tests until backed by step definitions, data, environments, and test code. **Retry/reconciliation rules after timeout** need separate decisions if outside scope.

### 16.3. Evaluating a Story-Splitting Decision

**Option A:** split "save progress" into "build frontend" → "build backend" → "build database," marking each Done independently even though learners can do nothing yet.

**Option B:** split into vertical slices:

1. Authenticated learner saves and reads back one progress point, with permission checks.
2. UI clearly indicates failed or uncertain save results.
3. Post-interruption recovery/reconciliation per clarified policy.
4. Expand to multiple devices or segments after feedback.

| Principle | Evaluation |
|---|---|
| **P1/P3** | B yields valuable Increments and earlier feedback if each slice meets DoD |
| **P4** | B requires clarity across UI–API–DB rather than contextless layer handoffs |
| **P7** | Demonstrates real working slices rather than isolated specialty completions |
| **P10** | Avoids building extensions before demand is known |
| **P9** | Frequent tests and integration protect changes |

Not every independent technical task is useless: **enablers, spikes, or refactoring** create indirect value when outcomes, risks, and Product Goal links are clear. The key is **never equating layered code with usable Increments**.

### 16.4. Backlog Ordering Must Target Outcomes

Suppose the Product Owner has three PBIs:

| PBI | Value Hypothesis | Risk / Trade-Off |
|---|---|---|
| Fix progress-save bug losing data | Reduces trust loss and learner drop-off risk | Verify impact and respond urgently if active |
| Add animation to resume button | May improve perceived experience | Unclear impact on completion |
| Add contract tests and isolated test data | Cuts integration bugs/rework; enables safe delivery | Consumes short-term feature capacity |

Ordering cannot rely automatically on story points or whoever shouts loudest. Weigh **Product Goal, user signals, risks, obligations, and verifiability**.

### 16.5. Distinguishing Output, Outcome, and Impact

- **Output:** added three screens, 12 endpoints, 25 tests.
- **Outcome:** learners resume lessons with fewer errors; lesson completion rises in measured context.
- **Long-term impact:** product creates sustained value for learners and the organization.

Do not infer outcomes/impact from **output counts** without data. Equally, slow-to-measure outcomes do not make **Increment/DoD** unimportant; both **software capability evidence** and **usage value evidence** are needed.

## 17. Distributed Teams: Evaluating Communication Decisions with V1, P4, P6, and P8

### 17.1. Situation: A Decision Exists Only Inside a Call

A team has its Product Owner in Vietnam, Developers across multiple time zones, and an SSO partner in Europe. On a video call, some members decide the API will support **CONFIRMED, FAILED, UNKNOWN**.

However:

- A Developer absent from the call sees only the old contract.
- Chat shows a 👍 reaction, unclear who decided and approved what.
- Tickets move to Done after merge while integration tests wait.
- People in later hours routinely join late-night calls.

**V1 and P6** do not demand maximizing video calls. They demand **high-quality exchange and shared understanding**.

### 17.2. Choosing Synchronous vs. Asynchronous

| Issue | Typically Suitable Coordination | Evidence of Shared Understanding |
|---|---|---|
| Quick question on an already-contracted API field | Async in PR/spec | Sourced answer with link |
| Disagreement on timeout rules and data risk | Short prepared discussion; then document decision | Updated AC + API contract + tests |
| Reviewing small PR with description/tests | Async in PR | Diff-anchored comments, CI checks |
| Debugging hard-to-reproduce race condition | Targeted, timeboxed sync pairing | Logs, repro test, root-cause note |
| Routine work status | Board/tickets; direct sync when blocked | Clear workflow and Done criteria |
| User-impacting incident | Severity-based response channel with valid on-call | Incident log and containment decisions |

**Async-first** protects focus time without eliminating conversation during ambiguity. **Sync-first** speeds debate without treating absent members as consenting.

### 17.3. An Agile-Spirited Handoff

~~~yaml
# Illustrative sample; can live in ticket/PR without a separate file.
work_item: "LEARN-42"
product_goal: "Learners reliably resume lessons from where they stopped"
current_state: "Backend merged; PBI has not yet met Definition of Done"
decisions:
  - "UNKNOWN must never display 'Đã lưu'"
source_of_truth:
  acceptance_criteria: "AC-07"
  api_contract: "progress-api-v2"
evidence:
  - "Unit and contract tests attached to build"
not_yet_verified:
  - "Integration test with database"
blocker: "Shared test environment unavailable"
next_step: "Restore environment, run checks, verify UI handles UNKNOWN"
receiver: "Assigned person with fitting authority and skill"
quality_note: "Do not mark Done before DoD"
~~~

This template does not replace PO/Developer decision rights. It lets the recipient **act safely** the moment their workday begins.

### 17.4. P8: Time-Zone Fairness and Sustainable Pace

Scheduling a sync call is not inherently wrong, yet if the same region stays up late daily, the team should assess:

- Can routine updates move async?
- Does the remaining sync portion genuinely require multi-way dialogue?
- Can inconvenient hours rotate and pre-reads go out beforehand?
- Can absentees comment before major decisions lock?
- Are private channels and proper processes used for sensitive matters?
- Are accommodations provided for assistive tech or weak connections?

**Meaningful communication** is not hours spent present; it is enabling people to align, decide, and continue work without unfair human cost.

### 17.5. Measuring Collaboration Improvements

Measure at workflow level:

- **Clarification loops** caused by missing context.
- **Work item age** waiting on reviews/decisions.
- Late-detected API contract misunderstandings.
- Share of product-impacting decisions linked to current sources of truth.
- Perceived fairness and meeting load **respecting privacy**.
- Post-release quality and work continuity.

Avoid measuring "messages per person" or "minutes online" as proxies for Agile effectiveness; they encourage performative activity and invade privacy.

## 18. Governance, Constraints, and Deadlines: Evaluating Against the Four Values

### 18.1. Agile Does Not Eliminate Law, Security, or Contracts

A learning platform may face constraints on:

- Access permissions for learner progress.
- Personal data processing, retention, and deletion per confirmed sources.
- Security, accessibility, and operational requirements.
- Verification evidence and pre-release approval authority.
- Contractual deadlines or vendor requirements.

**Never assume an obligation or deadline applies universally to every product.** When citing one in a decision, state **source, version, scope, and interpreting authority**.

### 18.2. V3 Scenario: Collaborating with Customers Without Dropping Contracts

A partner wants a new admin role able to read all learners' progress, arguing "an Agile team should be flexible and collaborative."

Evaluation:

| Aspect | Analysis |
|---|---|
| **V3** | Listen to the business need: how are they supporting learners? |
| **V1/P4** | Bring data/permission specialists, PO, and Developers together |
| **P10** | Is there a smaller solution, like scoped access to authorized cohorts/learners? |
| **P9/P7** | Verify authorization on the API, not just UI |
| **Constraint** | Does the role fit real data/contract policy and authority? |

**Collaboration does not permit granting broad permissions simply to please a partner.** Clarify the need, shape a compliant solution, and stay transparent if part of the request cannot be fulfilled.

### 18.3. V4 Scenario: Real Deadlines and Forecast Uncertainty

A launch has a confirmed binding date. A manager wants every PBI treated as an "absolute commitment," even if CI lacks full testing.

The team should distinguish:

- **Real deadline:** sourced, authorized, with concrete consequences.
- **Mandatory scope:** what is truly indispensable to meet it?
- **Delivery forecast:** depends on capacity, risk, verification, and external factors.
- **Valid adaptation options:** cut scope, phase rollout, re-order, increase early feedback.
- **Guardrails:** DoD, mandatory controls, user data, sustainable pace.

**Never use "Agile responds to change" to promise a known-unachievable date**, nor ignore real obligations simply because you prefer a flexible plan.

### 18.4. Attaching Verification Evidence to Increments

A test result is useful when it answers:

1. Which **requirement/control** is verified?
2. Which **commit/build and environment** produced it?
3. Did checks run and show **PASS / FAIL / NOT RUN**?
4. What is the **scope and limit of the evidence**?
5. Who holds evaluation/approval authority if policy requires?
6. When APIs, config, or policies change, is re-verification needed?

A green CI badge on an old commit does not prove a new release artifact meets controls. **Sourced, contextual evidence** is how documentation supports working software rather than opposing V2.

### 18.5. Responsible Exception Management

If a mandatory check **did not run because an environment was down**, the team:

- Never converts NOT RUN into PASS.
- Never marks the PBI Done if related DoD fails.
- Surfaces the blocker and impact.
- Restores the environment or uses an authorized verification alternative.
- If policy allows exceptions, submits to the proper authority with scope, rationale, expiration, and mitigations.
- Never assumes all obligations allow waivers.

This aligns with **P7/P9** and Agile transparency—it is not "anti-Agile" just because evidence is required.

### 18.6. When Should You Say "Unknown"?

A high-risk technical decision lacking data should often be recorded as **"unverified"** with an owner and review date, rather than pressuring team consensus.

"Unknown" can become a **timeboxed research spike**, specialist review, or small trial. Agile demands **learning faster through evidence**, not pretending certainty.

## 19. Measuring Decision Outcomes Without Turning Metrics into Targets

### 19.1. Separating Questions of Value, Delivery Capability, and System Health

| Question | Signal Group | Example |
|---|---|---|
| **Creating value?** | Outcomes / users | Accurate lesson-resume rate, lesson completion, save-error reports |
| **Working software?** | Increment / DoD | PBIs meeting DoD, required tests, usable features |
| **Effective workflow?** | Kanban metrics | WIP, throughput, cycle time, work item age, blocker duration |
| **Safe changeability?** | Engineering quality | CI stability, regressions, rework, defect detection time |
| **Sustainable?** | People & operations | Overtime, incident load, meeting time, context switching |
| **Learning & adapting?** | Decision / experiment evidence | Tested hypotheses, executed & reviewed retro actions |

There is **no single composite Agile score**. Velocity or story points cannot replace all these signals, and teams using different estimation conventions cannot be directly compared.

### 19.2. Example: Throughput Rose, Yet Did Value Rise?

Suppose across two hypothetical Sprints:

| Indicator | Sprint A | Sprint B |
|---|---:|---:|
| PBIs started | 12 | 10 |
| PBIs meeting DoD | 7 | 9 |
| API contract bugs found late in Sprint | 3 | 1 |
| PBIs waiting on review > 3 days | 4 | 1 |
| Learner progress-loss bugs post-release | Insufficient data | Insufficient data |

Sprint B shows better flow and completion signals, yet **user outcomes cannot yet be declared improved**. Work types, difficulty, participants, and incidents may differ; more data and feedback are needed.

### 19.3. Avoiding Goodhart's Law and Gaming Metrics

If you target **10 closed tickets per Developer per day**, people may split tiny tickets, claim Done early, and skip hard checks.

If you target **100% green CI runs**, people may delete or disable flaky tests instead of fixing root causes.

If you target **zero incidents**, people may relabel incidents as defects or hesitate to report them.

If you target **zero backlog changes**, the team may stop logging critical feedback.

Metrics must **surface improvement opportunities** alongside guardrails and evidence-based dialogue—never become individual report cards.

### 19.4. An Experiment Must Have Stop Conditions

Example:

~~~yaml
# Illustrative experiment card; not a mandatory configuration.
experiment_id: AGILE-DECISION-05
decision: "Trial early contract tests for PBIs modifying progress-save API"
hypothesis: >
  If Product Owner, frontend, backend, and Tester align on examples
  before implementation and contract checks run pre-merge,
  contract mismatch bugs will be caught earlier.
scope: "PBIs changing the progress-save API over two Sprints"
actions:
  - "Clarify success/fail/unknown examples"
  - "Record decisions in active API contract"
  - "Integrate contract tests into CI"
values: ["V1", "V2", "V3", "V4"]
principles: ["P1", "P3", "P4", "P7", "P9", "P10", "P12"]
signals:
  - "Contract bugs found post-integration"
  - "Work item age in review/integration"
  - "Clarification loops due to missing contract"
guardrails:
  - "Do not drop Definition of Done"
  - "Do not increase chronic overtime"
  - "Do not put personal data in tests/reports against policy"
review_point: "Retrospective after trial"
decision_options: ["Keep", "Adjust", "Stop"]
~~~

These V/P codes are **learning-analysis tags**, not proof by themselves. If metrics do not budge afterward, the team is responsible for **investigating the hypothesis, not hiding data**.

### 19.5. Before–After Comparisons Can Be Confounded

Fewer bugs in one Sprint may stem from:

- Smaller feature scope.
- Absence of external incidents.
- More experienced members participating.
- More stable integration environments.
- Changed bug logging/definitions.
- Insufficient user exposure to surface issues yet.

When reading results, document **changed conditions and sample limits**. Not every improvement needs a complex scientific trial, yet avoid claiming causation unsupported by data.

### 19.6. Do Not Ignore Qualitative Signals

Beyond numbers, listen for:

- Do users understand the save status?
- Can support reproduce and explain errors faster?
- Do Developers trust CI results or frequently rerun due to flakiness?
- Can distributed members access post-meeting decisions?
- Do team members feel safe raising risks before it's too late?

**Real experience deserves respect** even when dashboards cannot capture everything. Still, distinguish feelings from facts to avoid unfounded conclusions.

## 20. Integrated Case Study: Choosing Between Roadmap, Quality, and Learner Feedback

### 20.1. Product Context

A Scrum Team develops an online learning platform with a Product Owner, Scrum Master, and Developers across frontend, backend, testing, and operations. The team works with business stakeholders, a security specialist, and an SSO identity provider.

**Illustrative Product Goal:**

> "Learners can start and resume their first lesson reliably, steadily raising first-week lesson completion."

**Initial Sprint Goal:**

> "Learners reopen unfinished lessons at the exact saved position, with clear feedback on save status."

The team prepared three Product Backlog Items:

| PBI | Purpose | Status |
|---|---|---|
| **LEARN-201** | Save and read back progress for the same account | Backend code merged; integration tests incomplete |
| **LEARN-202** | Display CONFIRMED/FAILED/UNKNOWN statuses | Frontend in development; API contract disputed |
| **LEARN-203** | Animation and personalization for the "Resume" button | Mockup positively reviewed by stakeholders |

Mid-Sprint, support reports weak-network learners saw **"Đã lưu"** yet found no saved progress upon returning. An integration test finds the API can timeout before the client receives confirmation.

### 20.2. Permitted Evidence

Suppose during a **purely hypothetical** observation window:

- There are **12 reports** involving progress saving, with **5 cases** having valid reproduction steps.
- A controlled-environment test scenario shows a **false success message** upon request timeout.
- The Product Owner has data showing learners drop out after losing progress, though insufficient basis to attribute the entire drop-out rate to this bug.
- CI integration tests are **unstable** due to shared test data.
- A backend Developer in another time zone missed the API contract-change meeting.
- Stakeholders still want the animation in the announced scheduled demo.
- Team DoD requires **integrated features and relevant checks passing** before marking Done.

**Data boundary:** this is a hypothetical learning case, not a real company incident. Numbers do not prove causation or legal severity.

### 20.3. Decision History Before Evaluation

| Time | Event / Decision | Remaining Unknown |
|---|---|---|
| Sprint start | Selected three PBIs aiming for lesson-resume experience | Lacked acceptance examples for timeouts |
| Day 3 | Stakeholder asked to keep demo roadmap unchanged | Strictness of demo schedule and opportunity cost |
| Day 4 | Learners sent feedback on lost progress | Affected rate and scope |
| Day 5 | Tester reproduced false "Đã lưu" status | Error-path scope and contract |
| Day 6 | Backend proposed treating timeouts as FAILED | Data may have written without client knowing |
| Day 7 | Frontend proposed adding UNKNOWN | Product Owner has not finalized user copy |
| Day 8 | Manager proposed skipping integration tests to hit demo | Conflicts with DoD and user risk |

The timeline shows **genuinely new information arrived**. Do not dismiss this as merely "undisciplined scope creep."

### 20.4. Four Contested Decisions

**D1 — Keep backlog order unchanged and build animation first because of the roadmap.**

**D2 — Change save-status presentation, clarify API contract, and verify errors early.**

**D3 — Drop integration tests or mark PBIs Done despite failing quality to make the demo.**

**D4 — Establish incident triage policy, cut WIP, and use contract tests/CI so similar bugs don't recur.**

These are not strictly mutually exclusive: the team can **prioritize D2 and D4**, reject D3, and re-order D1 after evaluating the new information.

### 20.5. Who Has Decision Authority for Which Part?

| Area | Allocation |
|---|---|
| **Product Backlog value & order** | Product Owner holds accountability in Scrum, consulting stakeholders |
| **Technical execution, Sprint plan & Increment quality** | Developers self-manage within Scrum and DoD |
| **Scrum effectiveness & organizational impediments** | Scrum Master supports and drives improvement |
| **Permission/privacy controls or special releases** | Authorized functions per organizational policy |
| **Demo schedule / stakeholder expectations** | Clarify real commitments, allowed adjustments, and communication |
| **Response to active harmful incidents** | Contacts/channels per incident policy, coordinating with Scrum Team |

**V1/V3/P4** encourage input from everyone, yet never allow the highest-ranking voice on a call to **waive DoD or grant data access**.

### 20.6. Quick Check of the Four Values Across D1–D4

| Decision | V1 — Interactions | V2 — Working Software | V3 — Customers | V4 — Adaptation |
|---|---|---|---|---|
| **D1 Keep roadmap despite error signals** | Risks ignoring engineering/testers | Animation does not fix failed saves | Ignores new feedback | Clear tension |
| **D2 Clarify contract & fix status** | Requires PO/UI/API/Tester talk | Behavior verifiable by tests | Solves a learner-reported problem | Adjusts to evidence |
| **D3 Skip tests to make demo** | Creates pressure, hides concerns | Clashes with DoD and product risk | May harm users | "Fast" does not equal smart adaptation |
| **D4 Triage, WIP, CI contract tests** | Cuts misunderstanding, aids alignment | Helps Increments reach DoD sooner | Reduces value-blocking bugs | Builds responsiveness for future changes |

This is a **hypothetical assessment needing real verification**, not a claim that people favoring D1/D3 acted maliciously. Decisions may carry **unstated constraints** requiring clarification first.

## 21. Analyzing D1–D4 Through the Twelve Principles

### 21.1. Principle Matrix Across Decisions

| Principle | D1 — Keep Roadmap | D2 — Fix Status/Contract | D3 — Skip Checks | D4 — Improve Flow/CI |
|---|---|---|---|---|
| **P1 Early value** | Tension if preferring effects over user bugs | Chance to deliver reliable value | Risk of shipping harm | Supports steadier value |
| **P2 Welcome change** | Unresponsive to new signals | Targeted adjustment | "Plan change" driven by pressure, not value | Improves future adaptability |
| **P3 Frequent delivery** | Demo may be quick, value unclear | Slicing with DoD | Unverified build misses the spirit | CI supports delivery cadence |
| **P4 Business–tech collab** | Risks one-way decrees | Needs Three Amigos and clear decisions | Fails to resolve business ambiguity | Standardizes timely dialogue |
| **P5 Trust team** | Risks imposing order lacking tech input | Empowers Developers to verify | Pressures dropping professional standards | Team co-designs policies |
| **P6 Effective comm** | Relies on stale roadmap | Sourced API contract/AC and dialogue | Fails to build shared clarity | Traceable handoffs/PRs |
| **P7 Working software** | Animation runs while save bug stays | Tests verify accurate save behavior | Direct conflict with DoD | Increases Increments with evidence |
| **P8 Sustainable pace** | Risk of post-demo crunch | Requires capacity replanning | Raises on-call production firefighting risk | Helps cut rework if effective |
| **P9 Technical excellence** | Leaves flaky tests unaddressed | Fixes tests/contracts per risk | Strips quality barriers | Appropriate CI/TDD/refactoring |
| **P10 Simplicity** | May add unneeded work | Small slice targeting real issue | "Dropping tests" is not cutting waste | Cuts rework loops |
| **P11 Self-organizing** | Risks demo-schedule dictation | Developers pick technical solutions | Forces team past quality gates | Jointly selects WIP/policies |
| **P12 Reflect & improve** | Must revisit why plan held | Testable and measurable | Fails to learn from found bugs | Evaluable improvement trial |

**Do not count "supportive" cells** to pick an option. D3 violates **mandatory DoD**, so a few schedule-friendly cells can never legitimize it.

### 21.2. Most Directly Affected Principles

The team can prioritize deep inspection on:

- **P1:** what value do learners get from the new build?
- **P2:** does new bug info invalidate initial assumptions?
- **P4:** who needs to align on CONFIRMED/FAILED/UNKNOWN meanings?
- **P7:** does the Increment actually work and meet DoD?
- **P8/P9:** will incidents and skipped tests trigger an overload–bug–rework spiral?
- **P10:** must animation finish before fixing save errors?
- **P12:** what practice trial prevents repeating contract mismatches?

Other principles are still scanned to avoid missing cues like **missing self-management** or **info failing to reach other time zones**.

### 21.3. Choosing a Valid Alternative Decision

After clarifying constraints and data:

1. Product Owner prioritizes **reliable progress-saving behavior** and discusses the cost of deferring animation.
2. Product Owner, Developers, and Tester clarify **UNKNOWN status** and how the UI informs learners.
3. Developers slice vertically, update contracts, and write risk-appropriate tests.
4. Features report **Done only upon meeting DoD**. A build missing integration tests is never considered a quality Increment.
5. For the demo schedule, be transparent about **what is verified vs. unverified**, or adjust demo scope; never fake results.
6. Scrum Master helps clear test-environment blockers and facilitates collaboration improvements.
7. Organization-specific decision authorities remain respected.

**This is a reasonable path for the hypothetical data**, not a universal recipe. If other confirmed obligations/deadlines exist, re-evaluate valid options.

### 21.4. Smaller Trial Slices Than the Old Plan

**Slice A:** authenticated learners save and read back progress points, with permission controls and needed integration tests.

**Slice B:** UI/API share CONFIRMED/FAILED/UNKNOWN meanings; never display "Đã lưu" when outcome is unknown.

**Slice C:** when connectivity returns, learners are notified/reconciled per confirmed policy; add matching tests.

The team can measure **learners accurately resuming lessons**, save-status errors, and message comprehension after each slice. If a slice **fails DoD**, it cannot be called Increment Done.

### 21.5. Technical Decision: Not Picking "System Rewrite"

During Retrospective, a Developer proposes **rewriting the entire progress-saving API** because old code is hard to change.

Evaluate:

- **P9:** is there technical evidence the old architecture blocks safe changes?
- **P10:** is there a small refactoring slice reducing risk before rewriting everything?
- **P1/P3:** how long would a full rewrite delay learner value?
- **P8:** would a rewrite alongside firefighting cause overload?
- **V4:** can we test fixing one part and evaluate, rather than committing big upfront?

A suitable approach may be **adding characterization tests, refactoring status handling, verifying integration, and reviewing**, rather than rejecting all technical improvements or accepting an emotional rewrite.

### 21.6. Collaboration Decision: Meetings Are Not the Only Source

With a Developer in another time zone and an SSO specialist:

1. Send problem statement and examples ahead of time.
2. Hold a short meeting to resolve ambiguity needing sync discussion.
3. Document **decided/undecided**, owners, and updated API contract/AC version.
4. Link inside PBI/PR alongside behavioral checks.
5. Absent members have a channel to ask/respond during their workday.

This serves **V1/P4/P6** without requiring 24/7 availability, while raising the odds of **working software aligned to one shared contract**.

## 22. Experimenting on Decisions, Reviewing Outcomes, and Adjusting

### 22.1. Writing a Decision Record Instead of Merely Claiming "We're Agile"

~~~yaml
# Illustrative decision template, not evidence from a real project.
decision_id: DEC-LEARN-016
date: "Decision date recorded in team tool"
product_goal: "Learners reliably save and resume lessons"
problem: "UI can display Đã lưu when write outcome is undetermined"
observations:
  - "Learner reports of lost progress with reproduction steps"
  - "Integration test identified timeout case causing wrong state"
  - "Current API contract does not specify UNKNOWN"
uncertainties:
  - "Actual share of affected learners lacks sufficient data"
  - "Cost of post-timeout resync handling unclear"
constraints:
  - "Keep access controls and Definition of Done"
  - "Do not falsify test results or approvals"
options:
  - "Keep animation and old roadmap"
  - "Fix status and contract first"
  - "Drop tests to hit demo"
decision: "Prioritize save-status slice and appropriate verification"
accountabilities:
  product_backlog: "Product Owner"
  implementation_quality: "Developers"
  scrum_effectiveness: "Scrum Master"
values: ["V1", "V2", "V3", "V4"]
principles: ["P1", "P2", "P4", "P7", "P8", "P9", "P10", "P12"]
actions:
  - "Clarify business examples with Product Owner/Developers/Tester"
  - "Update AC and active API contract version"
  - "Run risk-based contract/integration checks"
  - "Defer animation if needed to protect Sprint Goal and DoD"
  - "Trial reducing WIP and clarifying handoffs"
signals:
  - "Save bugs with reproduction steps"
  - "Contract mismatch bugs found before/after integration"
  - "Work item age in review and integration"
  - "PBIs meeting DoD; learner resume rate once sufficient data exists"
guardrails:
  - "Do not drop mandatory controls"
  - "Do not treat NOT RUN as PASS"
  - "Do not increase chronic overtime"
review_point: "Sprint Retrospective after two trial Sprints"
decision_options: ["Keep", "Adjust", "Stop"]
~~~

**Value/principle tags do not prove a decision is right.** They simply help readers understand **rationale and evaluation criteria**.

### 22.2. Planning a Two-Sprint Experiment

**Sprint A — Establishing an Early Feedback Loop**

- Product Owner confirms acceptance examples for save outcomes.
- Developers slice PBIs vertically and handle the UNKNOWN branch.
- API contract tests run in CI before merge.
- One high-risk integration test verifies authorized save/read.
- Contract reviews and decisions link to current sources of truth.
- CI/test-environment blockers are visible; never mark Done before criteria pass.
- Retrospective checks impact on review times and end-of-Sprint pressure.

**Sprint B — Checking Effectiveness, Reducing Repetition**

- Monitor user errors and hard-to-reproduce cases.
- Improve test data isolation if CI flakiness persists.
- Trial a WIP limit or prioritize helping near-Done PBIs awaiting review.
- Verify members in other time zones receive updated contracts clearly.
- Reassess plan costs and opportunities for animations/other proposals.
- Update the decision record when new evidence arrives rather than closing the file after Sprint A.

This is an **illustrative plan**. In real projects, duration, authority, and capacity must fit product conditions; nobody guarantees success just because two Sprints were tried.

### 22.3. Producing Evidence Without Excessive Bureaucracy

| Decision | Evidence Already Generated by Work | What to Add If Missing |
|---|---|---|
| Meaningful UNKNOWN status | Acceptance examples, API contract, test report | Verify UI copy and effect on learners |
| Software meets DoD | Build-linked CI, integration tests, suitable review | Check if mandatory checks were skipped |
| Fewer cross-region misunderstandings | PR/handoff notes and contract bugs | Clarification loop count, recipient experience |
| Shorter wait times | Work item age/cycle time per workflow | Separate work types and blocker causes |
| Better outcomes | Lesson-resume counts, progress-loss reports | Adequate sample and interpretation limits |

Avoid taking **duplicate screenshots** for every meeting when links to trusted sources suffice. Yet avoid saying just "CI is green" without knowing **which build, which tests, and what scope**.

### 22.4. Annotated Before–After Data Example

**All numbers in this table are hypothetical.** Sprints may contain different work mixes; do not draw absolute conclusions.

| Signal | Before Trial | After Sprint A | After Sprint B |
|---|---:|---:|---:|
| Feature PBIs started | 12 | 9 | 9 |
| PBIs meeting Definition of Done | 7 | 8 | 8 |
| Contract mismatch bugs found after mid-Sprint | 4 | 2 | 1 |
| PBIs open > 5 days | 5 | 3 | 2 |
| Test failures from shared test data | 8 | 4 | 1 |
| People reporting end-of-Sprint overtime needed | 4 | 3 | 2 |
| Production progress-save bugs | Insufficient data | Insufficient data | Insufficient data |
| Learner lesson-resume rate | Insufficient data | Insufficient data | Insufficient data |

The team may note **better operational/flow signals**, yet must still say:

> "We have evidence that checks ran earlier and fewer items waited long in a small sample. We lack enough evidence to claim learners achieved better outcomes or that the experiment alone caused the changes."

### 22.5. One Worse Sprint Does Not Prove a Decision Wrong

Suppose Sprint B sees more real incidents:

- Feature PBIs meeting DoD may drop because the team is protecting users.
- Recorded production bugs may rise due to **better observability**, not necessarily a worse system.
- Work item age may rise due to a partner outage outside team control.
- Quality must not be lowered just to "keep charts pretty."

The team needs to separate **new conditions, effects of choices, and degree of control**, avoiding blaming one action for an entire outcome.

### 22.6. Keep–Adjust–Stop Decisions

| Observed Outcome | Decision to Consider | Boundary |
|---|---|---|
| Contract tests reliable, mismatches caught earlier, no load spike | **Keep** checks and standardize handoffs | Continue tracking long-term quality/outcomes |
| Reviews still slow because PRs stay huge despite clear contracts | **Adjust** PR size, review permissions, pairing | Do not skip needed reviews |
| Brittle test suite makes CI untrustworthy | **Fix** test data/design; do not delete key checks for green builds | Identify which risk each test guards |
| Long calls fail to reduce misunderstanding | **Stop/change** format; try pre-reads and concrete examples | Do not cut dialogue needed for hard decisions |
| Outcomes unimproved despite clearer UI statuses | **Re-explore user hypothesis** | Do not assume more new features are the answer |
| WIP policy delays real incidents | **Adjust** priority and escalation policies | Protect urgent responses by impact |

**Changing a decision after seeing evidence is not leadership failure.** It is operating by V4/P12 transparently and responsibly.

### 22.7. If Stakeholders Object to Deferring Animation

A constructive dialogue:

> "We understand animation matters for the demo. New data shows progress-saving can produce false success notices, directly threatening the Product Goal. The team proposes prioritizing the status-fix and verification slice first. The Product Owner will revisit animation based on value and capacity. We will update the demo with DoD-complete scope and not present unverified parts as finished."

This message **respects stakeholder goals** while upholding quality truth, Product Owner authority, and user signals—applying **V1, V2, V3, and V4** together.

## 23. Misconceptions and Anti-Patterns When "Evaluating Agile"

| Misconception / Anti-Pattern | Why It Is Wrong | Helpful Counter-Argument |
|---|---|---|
| "Our team uses Scrum so we're definitely Agile." | Running events may miss their purpose | Inspect Increments, feedback, collaboration, and improvement |
| "Agile needs no processes or tools." | The right side still holds value | Use policies/tools to serve value, not as goals themselves |
| "Agile needs no documentation." | Missing contracts, tests, and decision logs breed bad code | Just-enough docs for coordination and verification |
| "Agile needs no contracts." | Obligations cannot change arbitrarily | Collaborate within constraints and negotiate transparently |
| "Agile means always changing plans." | Untriaged changes spawn WIP and chaos | Change on signals, weighing goals and consequences |
| "If a stakeholder says urgent, do it now." | Value differs from urgency | Triage impact and priority authority |
| "Keeping the Sprint Goal means never adjusting scope." | Goal and scope are not identical | Negotiate scope, keep DoD, aim at the Goal |
| "Scrum Master bosses Developers and approves every PBI." | Misunderstands Scrum accountabilities | PO, Developers, and SM have distinct accountabilities |
| "Working software means code runs on my laptop." | May lack integration, safety, or DoD | Risk-based evidence and Increment status |
| "Slide decks suffice for Sprint Review." | Fails to inspect Increment and context | Collaborate with stakeholders and adapt backlog |
| "Many retro actions mean good improvement." | Unexecuted/unmeasured actions mean nothing | Pick few changes, set guardrails and review dates |
| "Everyone must attend every meeting for P6." | Causes waste and time-zone unfairness | Sync when needed, async with context and decisions |
| "Trusting the team means skipping reviews." | Trust never removes quality responsibility | Self-management pairs with transparency and Done criteria |
| "Higher velocity proves happier customers." | Velocity does not measure outcomes | Distinguish output, Increment, and outcomes |
| "P3 demands daily releases even untested." | Frequent delivery must be reliable working software | Small batches and CI while holding DoD |
| "Incidents happen only because Developers were careless." | Ignores process, design, environment, dependencies | Timelines, condition analysis, systemic fixes |
| "Skipping tests simplifies via P10." | Removing vital protection is not cutting waste | Simplify scope/design; keep quality gates |
| "All unit tests green means zero risk." | Unit tests have limits and may miss production reality | Risk-based integration/security/ops checks |
| "XP is technical, unrelated to user value." | Technical agility enables feedback and outcomes | Show mechanisms cutting bugs/lead time and verify |
| "Kanban only needs To Do/Doing/Done." | Lacks workflow policies, WIP, and metrics | Define flow and improve via evidence |
| "More Done tickets is better." | Tickets may be artificially split or closed early | Combine flow, DoD, and outcomes |
| "Self-organizing means anyone does whatever they want." | Drops shared goals and authority | Self-manage within accountability and constraints |
| "Must agree with every opinion to collaborate." | Evidence-based dissent fuels learning | Clarify data, trade-offs, and decision-makers |
| "Scoring 10/12 principles equals passing Agile." | Principles carry no official weights/test | Analyze real links rather than adding points |
| "Deviating from the roadmap shows indiscipline." | Changes can reflect vital new information | Check constraints, assumptions, and evidence |
| "A good decision never needs revisiting." | Conditions and data evolve | Set triggers and review checkpoints |
| "Can't ship anything without full outcome metrics." | Can trial small quality slices to learn | State limits; start with feasible evidence |
| "More docs/tests is always more Agile." | Quantity does not equal quality | Focus on value, risk coverage, and cutting rework |
| "Laws and controls can be waived because Agile puts customers first." | Collaboration never excuses obligations | Verify authority and compliant options |
| "A busy team means good progress." | High WIP raises waits with few Done items | Inspect flow, DoD, and outcomes |
| "Zero overtime means the system must be healthy." | Quality may still be poor or goals unclear | Inspect full value, quality, sustainability |
| "If outcomes look bad, whoever picked the option is at fault." | Ignores uncertainty and decision-time info | Learn from hypotheses, accountability, system conditions |

**How to use the table:** pick an anti-pattern truly occurring, cite a **concrete event and one behavior change**. Never use the table to label colleagues "not Agile."

## 24. Self-Assessment Checklist for Team Decisions

This checklist serves **discussion and decision-making**, not Agile certification, and does not require running every decision through all questions.

### 24.1. Goals, Data, and Decision Rights

1. **Concrete decision:** are we evaluating a real choice rather than debating "Agile culture"?
2. **Timing:** do we know what info was available when the decision was made?
3. **Product Goal:** what user/organizational outcome does the choice serve?
4. **Sprint Goal or service objective:** what is the short-term impact?
5. **Facts and sources:** can we check feedback, tests, PBIs, incidents, or usage data?
6. **Unverified assumptions:** have we clearly noted what is merely speculation?
7. **Affected parties:** which users, Developers, ops, partners, or stakeholders need a voice?
8. **Authority:** who holds accountability for backlog, engineering, controls, or release?
9. **Constraints:** are there confirmed legal/contractual/quality obligations?
10. **Options:** is there at least one other feasible, valid option to compare?

### 24.2. The Four Values

11. **V1:** do current interactions help collaborators share understanding and act?
12. **V1:** are processes/tools blocking feedback or adding needless waits?
13. **V2:** is there a working Increment and DoD evidence, not just docs/reports?
14. **V2:** which docs/contracts are truly needed for quality and handoffs?
15. **V3:** are customers/users or informed representatives involved at the right time?
16. **V3:** are contract scope, safety, and data permissions respected?
17. **V4:** can new info trigger controlled priority/scope changes?
18. **V4:** are real feedback signals distinguished from random thrashing?

### 24.3. The Twelve Principles

19. **P1:** what value do users get early and continuously?
20. **P2:** are change requests welcomed and judged by evidence?
21. **P3:** is there a quality delivery loop fast enough to learn early?
22. **P4:** do business experts and Developers collaborate regularly when needed?
23. **P5:** does the team have motivation, environment, and trust to execute?
24. **P6:** is communication rich without excluding other time zones?
25. **P7:** is progress grounded in working software meeting DoD?
26. **P8:** is the pace sustainable for the team, stakeholders, and users?
27. **P9:** do design, tests, and CI protect safe changeability?
28. **P10:** is there unneeded scope we can defer while still verifying value?
29. **P11:** do people near the problem hold autonomy fitting their accountability?
30. **P12:** has a concrete improvement been trialed and inspected?

### 24.4. Trade-Offs, Evidence, and Review Path

31. **Tensions:** which values/principles seem in tension? Are rationale and guardrails explicit?
32. **No cherry-picking:** did we scan all P1–P12 instead of grabbing only convenient ones?
33. **Quality:** does the choice drop DoD, tests, or mandatory controls?
34. **Handoffs:** do people in other teams/time zones have enough context to proceed?
35. **Capacity:** are emergencies, reviews, testing, and focus time accounted for?
36. **Flow:** how will WIP, work item age, cycle time, or blockers change?
37. **Value:** are outcome signals tracked alongside outputs?
38. **Sustainability:** were overtime, on-call, and psychological safety to flag risks considered?
39. **Evidence:** are verification methods, sources, scope, and limits clear?
40. **Review point:** when will the hypothesis be checked?
41. **Reversal triggers:** do we know which signals tell us to keep, adjust, or stop?
42. **Communication duty:** who communicates decisions, trade-offs, and limits to stakeholders?

### 24.5. Minimum Output of an Evaluation Session

A short discussion can conclude with **five answers**:

1. **Problem:** which concrete decision needs fixing or testing?
2. **Basis:** which facts are verified, and what remains assumed?
3. **Values/principles:** where does the choice support and where does it create tension?
4. **Action:** what small change has an owner, proper authority, and intact DoD?
5. **Re-evaluation:** when and by which signals/guardrails will we inspect?

If a long session ends only with **"we need to be more Agile,"** there is not yet an actionable operational decision.

## 25. Integrated Practice Exercises

### Exercise 1 — Reading the Four Values Accurately

For each statement, determine whether it is **accurate, a misinterpretation, or needs more context**, and explain using both sides of the value:

1. "Collaboration matters, so every technical decision requires calling the whole team into a meeting."
2. "Working software matters more than docs, so we don't need an API contract."
3. "Customers matter, so we can drop a security requirement they haven't mentioned."
4. "Change is welcomed, so any urgent task a stakeholder wants goes straight into the Sprint."
5. "We should condense bulky specs into AC and test links to catch errors faster."
6. "With reliable feedback, the Product Owner must revisit backlog order even if a roadmap was published."

**Bonus task:** pick two incorrect statements and rewrite them into **actionable rules**. For example, rules must state **when to hold live dialogue, when to record decision sources, and what cannot be traded off**.

### Exercise 2 — Mapping Situations to the Twelve Principles

Match each situation to **two or three most relevant principles** and explain:

| Situation | Principles to Pick |
|---|---|
| A. At Sprint end, UI and API discover they used two different contracts | ? |
| B. Team starts 18 PBIs but rarely finishes an Increment Done | ? |
| C. Learner feedback shows the problem shifted, yet the roadmap stays frozen | ? |
| D. One member stays up late daily for reviews due to time zones | ? |
| E. Team insists on building 12 features before running one user test | ? |
| F. Every Retrospective notes "better communication" without changing actions | ? |

**Hint:** multiple reasonable answers exist if linked clearly to facts; do not force every situation into exactly one P code.

### Exercise 3 — Separating Facts, Assumptions, and Conclusions

A team says:

> "Users dislike the product because Developers didn't finish enough story points. Last Sprint had 12 open PBIs, 7 met Done, and two progress-loss bug reports."

**Tasks:**

1. Split the quote into **verifiable sourced facts, interpretations, and assumptions**.
2. Identify what data is missing to conclude on **user satisfaction**.
3. Explain why PBI/story-point counts do not directly measure outcomes.
4. Propose a privacy-safe way to investigate progress loss.
5. Name at least three Agile principles to inspect when deciding next steps.

### Exercise 4 — Evaluating a Decision to Skip Testing

A manager wants to drop integration tests and security reviews to make a demo. Learner-data access tests have not run; the frontend can report "Đã lưu" on API timeout.

**Tasks:**

- Pick relevant values and describe how the choice affects each.
- Assess P1, P3, P7, P8, P9, P10, and at least two more principles.
- State **mandatory constraints** blocking the invalid option.
- Propose two **valid** alternatives meeting demo/feedback needs with appropriate scope.
- Draft a stakeholder message covering Done parts vs. unverified parts.

**Hint:** never "mark PASS" on a NOT RUN test; you can **narrow demo scope and disclose limits** without presenting unverified work as a finished Increment.

### Exercise 5 — From User Story to Verifiable Slices

User story:

> "As a learner, I want to resume my lesson so I don't have to start over."

**Tasks:**

1. Write three acceptance examples, including an undetermined save outcome.
2. Split into at most four vertical slices capable of creating Increments.
3. Indicate which tests fit unit/component, contract, integration, or E2E.
4. State non-negotiable access-control constraints.
5. Link choices to P1/P3/P4/P7/P9/P10.
6. Describe how to gather learner feedback after the first slice.

### Exercise 6 — Threatened Sprint Goal and Late Changes

On day six of the Sprint, production suffers a real progress-loss bug. Simultaneously, a stakeholder wants all UI colors changed. The Sprint Goal targets reliable progress saving/resuming.

**Tasks:**

1. Classify what is an **incident** vs. a **routine backlog request**.
2. State responsibilities of Product Owner, Developers, Scrum Master, and response channels.
3. Explain why P2/V4 do not allow changing the Sprint Goal arbitrarily.
4. Explain how to adjust scope **without lowering DoD**.
5. Propose one P12 improvement to cut recurring incidents.
6. Explain who holds authority to cancel the Sprint if the Sprint Goal turns obsolete.

### Exercise 7 — Scrum Events: Going Through Motions vs. Achieving Purpose

A team shows these signs:

- Daily Scrum lasts 45 minutes daily for a manager to grill each person.
- Sprint Review is a slide show lacking any Increment meeting DoD.
- Retrospective produces 20 action items, none ever revisited.
- Sprint Planning locks fixed story points based on past velocity.

**Task:** for each sign, fill out:

~~~text
Purpose of the activity:
Relevant Agile values and principles:
Facts/evidence to inspect:
Concrete adjustment:
Signal confirming the adjustment works:
~~~

**Hint:** adding another meeting is rarely required; you can **cut ceremony and raise conversation/Increment quality**.

### Exercise 8 — Kanban, WIP, and User Value

A team has 15 open PBIs, five awaiting review, and weekly throughput rises from closing small support tickets. Learners still report lost progress.

**Tasks:**

1. Define WIP, work item age, throughput, and cycle time.
2. Explain why higher throughput **does not prove P1**.
3. Propose a WIP-limit experiment and policies supporting near-Done work.
4. State how real incidents should use a dedicated priority policy.
5. Pick three flow/quality/outcome signals to check post-trial.
6. Evaluate against P7/P8/P9/P10/P12.

### Exercise 9 — XP, Refactoring, and Time Trade-Offs

A team wants to build five more features. Yet flaky CI forces repeated PR reruns, and only one Developer understands a progress-saving module.

**Tasks:**

- Compare at least three options: continue features, fix CI/tests, rewrite the whole module.
- Evaluate against V2/V4 and P3/P5/P7/P8/P9/P10/P11.
- Pick one small technical change **verifiable early**.
- Explain why dropping tests or rewriting everything emotionally carries risks.
- Draft an experiment card with guardrails and a review milestone.

### Exercise 10 — Time Zones and Direct Communication

The Product Owner is in Vietnam, backend in Europe, frontend in North America. Sync calls often land outside one group's hours; API decisions sit inside chats/recordings.

**Tasks:**

1. Explain P6 by its goal of **shared understanding** rather than meeting form.
2. Design a sync/async policy with agendas and post-meeting decisions.
3. Write a handoff with real status, AC, contract, tests, blockers, and next steps.
4. Describe how to protect P8 and accessibility.
5. Propose two indicators of fewer clarification loops **without tracking personal online time**.

### Exercise 11 — Building a Decision Evaluation Matrix

Three options for a development team:

- **A:** keep old roadmap due to internal commitments.
- **B:** prioritize fixing progress-save bugs and contract tests for two Sprints.
- **C:** pause all features for six months to rewrite the entire backend.

**Tasks:**

1. Build a table across the **four values**.
2. Scan all **P1–P12**, picking directly relevant principles and spotting tensions.
3. State mandatory constraints and sources to verify.
4. Pick an option to **trial first**, combining/adapting if valid.
5. Note three open assumptions, two outcome signals, and two guardrails.
6. Explain why **scoring 12 principles should not decide**.

### Exercise 12 — Evaluating a Real Team Decision of Your Own

Pick a recent decision regarding backlog, collaboration, quality, releases, workflow, or incident handling **you are permitted to share**. If lacking real data, use a hypothetical case.

Fill out the template:

~~~text
Decision name and timestamp:
Product Goal / service objective:
Verified facts and sources:
New information emerging post-decision:
Unverified assumptions:
Affected users / teams / stakeholders:
Mandatory constraints and decision rights:
Possible options:
V1 — supporting / tension / unknown:
V2 — supporting / tension / unknown:
V3 — supporting / tension / unknown:
V4 — supporting / tension / unknown:
P1–P12 — directly relevant principles:
P1–P12 — conflict risks to guard:
Small choice/experiment to execute:
Collaborating roles and accountabilities:
Backlog / workflow / test / DoD changes:
Evidence and data limits:
Outcome and flow metrics:
Quality, permission, sustainability guardrails:
Review timing and conditions:
Keep, adjust, or stop based on what results:
~~~

**Self-assessment:** could someone else read this and understand **why the decision made sense in context, which values/principles it supported or strained, what stayed unknown, and when you would change your mind**?

## 26. Summary

**Evaluating decisions against the four values and twelve Agile principles** checks whether a team is prioritizing what truly matters in real circumstances rather than just "performing rituals":

1. **Four values are relative priorities:** placing people, working software, customer collaboration, and responding to change ahead, while **processes/tools, documentation, contracts, and plans still have value**.
2. **P1–P3** target **early value, welcoming change, and frequent delivery**, not shipping sub-quality software.
3. **P4–P6** emphasize **business–tech collaboration, trusting motivated people, and effective communication**, not nonstop meetings or erasing decision rights.
4. **P7–P9** remind us **working software is primary progress evidence, pace must be sustainable, and technical quality enables adaptability**.
5. **P10–P12** require **simplifying unneeded work, enabling self-organizing teams, and regularly inspecting–adjusting**, not dropping controls or changing processes for show.
6. **Start from a concrete decision:** record timing, facts, assumptions, goals, options, opportunity costs, constraints, and authorities.
7. **Evaluation is not scoring:** examine the four values and scan the twelve principles for **supporting mechanisms, tensions, and evidence gaps**; a severe risk breach cannot be "offset" by green cells.
8. **Options must be valid before optimizing:** never invoke Agile to drop Definition of Done, user data safety, security, privacy, or confirmed contract obligations.
9. **Scrum, Kanban, and XP serve different questions:** Scrum creates an empirical cadence around Product Goal/Sprint Goal/Increment; Kanban governs flow and WIP; XP supports safe technical change. Choose and combine them by **evidence of need, work types, and delivery capability**.
10. **Measure across dimensions:** user outcomes, Increment/DoD, work item age, cycle time, throughput, quality, dependency health, and sustainable pace **cannot be replaced by a single KPI**.
11. **Improvement demands real action:** trial a small enough change with collaborators, signals, guardrails, and review points; **keep, adjust, or stop** as understanding evolves.
12. **Be transparent on data limits:** a small before–after sample, a pretty dashboard, or a demo does not automatically prove causation or customer satisfaction.

### Quick Reference Table When Deciding

| Question | Typically Related Values/Principles | Next Action |
|---|---|---|
| What do users actually need? | V3, P1, P4 | Verify demand, Product Goal, and feedback |
| Is there usable value/Increment yet? | V2, P3, P7 | Slice, verify, and uphold DoD |
| Why was the decision misunderstood? | V1, P4, P6, P11 | Talk with right people and record decision source |
| Does new info change the plan? | V4, P2, P10 | Triage, compare options, adjust valid scope |
| Why is code hard to change with recurring bugs? | P7, P9, P12 | CI, tests, refactoring, and check impact |
| Why is the team burning out despite higher throughput? | P5, P8, P10 | Cut WIP, inspect capacity and interruption causes |
| Are we doing much unneeded work? | P1, P10 | Trial a minimal yet quality slice |
| Is the new process creating value? | P11, P12 and four values | Decision record, signals, guardrails, review |

> **Most important takeaway question:** "If we had to explain an Agile decision to users, Developers, and stakeholders, can we point out **which values it serves, which principles support or strain it, what evidence is trustworthy, what must not be traded off, and when we will revisit the decision**?"

### References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — source of the **four Agile values**; read both sides of each value.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — official **twelve principles**; paraphrased in this lesson while preserving P1–P12 numbering for reference.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Scrum accountabilities, events, artifacts, Product Goal, Sprint Goal, Increment, and Definition of Done; reference when applying principles in Scrum.
- [The Kanban Guide](https://kanbanguides.org/) — Definition of Workflow, WIP, throughput, cycle time, work item age, and Service Level Expectation in workflow management.
- [Scrum.org — Kanban Guide for Scrum Teams](https://www.scrum.org/resources/kanban-guide-scrum-teams) — how Kanban practices can complement Scrum.
- [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/) — overview of XP and technical practices like TDD, pairing, CI, refactoring.
- [Martin Fowler — Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — frequent integration and early technical feedback.
- [Martin Fowler — Feature Toggles](https://martinfowler.com/articles/feature-toggles.html) — distinguishing integration from feature exposure, and trade-offs when managing feature flags.
- [DORA](https://dora.dev/) — research and perspectives on software delivery performance; interpret metrics by context, never as mechanical individual rankings.
