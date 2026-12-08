# Defining the Problem, User Segments, and Value to Create

## 1. Why Start from the Problem Instead of Features?

In **Agile** software development, delivering early, incrementally, and gathering continuous feedback only works well when the team is solving a problem worth solving. Building many features does not automatically mean creating value: users might not use them, an originally simple task might become more complicated, or the organization might have to maintain an expensive solution for a rare need.

For example, a clinic asks a team to build a doctor filter with 20 criteria. If the team implements it immediately, the product may match the specification yet fail to improve appointment booking. Through real-world observation, the team might discover that the biggest obstacle is that **patients do not know which time slots are still available and have to call repeatedly to confirm**. A reliable available-slot view and direct booking flow could solve the problem far better than a complex filter.

Before writing user stories, ordering the backlog, or choosing Scrum, Kanban, or XP to collaborate, the team should answer three questions:

1. **What problem is happening?** Who is struggling, in what situation, with what consequences, and supported by what evidence?
2. **Which user group needs to be served?** What are their goals, behaviors, usage conditions, and constraints? Who buys, who decides, and who is affected?
3. **What value needs to be created?** What will improve for users and the organization, and how will we know the improvement happened?

These three questions tie directly to the objectives of the **AGILE_DEVELOPMENT** module: adaptive development through early feedback, incremental delivery, and continuous improvement. Defining problems and value is not a one-off activity at project kickoff; the team needs to revisit it whenever new evidence emerges.

**Learning outcome:** After this lesson, learners can distinguish problems from solutions, identify and segment user groups, gather evidence, describe desired value, formulate testable hypotheses, and turn discovery findings into Product Backlog work.

## 2. Distinguishing Problem, Need, Symptom, Solution, and Value

Many product discussions get tangled because participants use the same word for different concepts.

| Concept | Question to answer | Example in an appointment booking product |
|---|---|---|
| **Context** | What is the user doing, where, and under what conditions? | Booking on a phone in the evening after the call center has closed. |
| **Goal / Need** | What result does the user want to achieve? | Get a suitable appointment with a clear confirmation. |
| **Problem** | What blocks the goal or causes harm/cost? | Not knowing which slots are open, forcing retries or repeat calls. |
| **Symptom** | What visible signs are being observed? | High volume of calls asking for open slots; many abandoned booking sessions. |
| **Suspected root cause** | Why might that situation be happening? | Slot availability data is not synchronized across channels. |
| **Solution** | What change are we proposing? | Display synchronized open slots and confirm bookings directly. |
| **Value** | Who benefits, in what way, and how? | Patients save time; staff handle fewer follow-up calls; the clinic has fewer double bookings. |

**"Add a doctor filter" is a proposed solution, not a problem description.** That solution could still be useful, but the team must check which user goal it serves and whether it is the right immediate priority.

A single symptom can also stem from multiple causes. Rising booking abandonment could result from a confusing UI, lack of available slots, overly tedious authentication, technical errors, or unclear pricing. The team must not turn the first suggested cause into a conclusion before checking.

### 2.1. User Needs Differ from Tasks Assigned to the Development Team

A client may say: "We need a mobile app." The deeper need might be: "Customers want to track their orders without calling the hotline." In some situations, improving the existing website, sending status notifications, or integrating with an existing channel creates value faster than building a new app.

Useful discovery questions:

- What job is the user trying to accomplish, and what outcome would satisfy them?
- How are they doing it today, and which steps take too long or frequently fail?
- Where does the problem appear, how often, and with what consequences?
- What workarounds are they using? What are the drawbacks of those workarounds?
- If the problem decreases, what observable behavior or result will change?
- What constraints exist around cost, privacy, safety, accessibility, or operations?

Questions set research direction; **one person's answer does not automatically constitute representative evidence for all users**.

## 3. Identifying the Right User Segments

A product often serves multiple roles with differing goals and constraints. Saying "the product is for everyone" is too broad to support design, research, or backlog prioritization decisions.

### 3.1. Distinguish Users, Buyers, and Stakeholders

| Role | Meaning | Example |
|---|---|---|
| **End user** | Person who directly interacts with the software to get work done. | Patients choosing appointment times; receptionists confirming schedules. |
| **Customer / buyer** | Individual or organization purchasing or paying for the product. | Clinic management buying the booking system. |
| **Decision-maker** | Person with authority to select, deploy, or continue investing in a solution. | Operations director approving the vendor. |
| **Stakeholder** | Anyone who influences or is affected by the product. | Doctors, call center staff, security team, operations team. |
| **Beneficiary** | Person who benefits without necessarily operating the software directly. | Family members helped with scheduling under granted permissions. |

In B2B products, **the buyer is not necessarily the user**. Software might satisfy management's procurement checklist while forcing staff through excessive steps. Conversely, a feature loved by end users that fails security requirements or cannot be operated at an acceptable cost is unlikely to last.

The team should clarify who provides input on **usefulness**, who verifies **workflow fit**, who assesses **risks**, and who makes **investment decisions**. These perspectives matter and cannot completely substitute for one another.

### 3.2. Segment by Goals, Behavior, and Context

User segmentation helps uncover needs different enough to require different product decisions. Beyond demographics, useful criteria in software include:

- **Job to be done:** booking a first visit, booking a follow-up, rescheduling, or confirming for someone else.
- **Behavior and frequency:** first-time users, regular users, one-off users.
- **Usage context:** mobile phone outside business hours vs. desktop at a reception desk; weak vs. stable network.
- **Proficiency level:** familiar vs. unfamiliar with the workflow and technology.
- **Accessibility constraints:** need for keyboard navigation, screen readers, larger text, or language support.
- **Business risk:** read-only browsing differs from booking, payment, or editing personal details.

For example, three initial segments in an appointment booking system might be described as:

| Hypothetical segment | Primary job | Obstacles to verify |
|---|---|---|
| First-time booking patients | Find the right specialty and suitable time slot. | Unsure which service to choose or unclear slot availability. |
| Returning patients | Book follow-ups or reschedule conveniently. | Re-entering personal details and repeating many steps. |
| Reception staff | Coordinate schedules accurately and handle changes promptly. | Desynchronized schedules across channels, many confirmation calls. |

These are **segmentation hypotheses**, not research conclusions. The team needs real data and interviews to test them.

### 3.3. Prioritize a Segment Without Overlooking Affected Groups

It is not necessary to solve every scenario in the first version. A team can select a target segment based on problem severity, frequency, size, strategic value, research accessibility, impact of inaction, and product constraints.

**The easiest segment to interview is not necessarily the highest-priority segment.** Users less comfortable with technology or needing accessibility support may rarely show up in online analytics yet suffer severely if a new workflow completely replaces an old channel.

Personas can help a team remember user goals and contexts when **synthesized from evidence**. Avoid inventing fictional characters packed with made-up details and treating them as data. A concise profile usually needs only primary jobs, context, behaviors, obstacles, and supporting observation sources.

## 4. Discovering and Validating Problems with Evidence

**Product discovery** aims to reduce uncertainty about users, problems, value, and solutions. In Agile, discovery can run in parallel with delivery; the team tests small pieces, learns from feedback, and adjusts what comes next.

### 4.1. Distinguish Assumptions from Observations

| Statement | Nature | Next action |
|---|---|---|
| "Patients dislike making phone calls." | Assumption about sentiment. | Interview about their last booking experience and why they called. |
| "Many calls during the week ask about appointment times." | Verifiable observation if data exists. | Check numbers, sample, timeframe, and reasons for calling. |
| "Everyone will use the open-slots screen." | Hypothesis about future behavior. | Test with a prototype or minimal feature and observe interactions. |
| "After the change, completion rate rose." | Measured result requiring evaluation review. | Verify consistent measurement, user mix, and concurrent changes. |

Useful evidence needs **source, timing, scope, and limitations**. A single piece of individual feedback is still valuable for discovering an issue, even though it does not prove prevalence across the entire population.

### 4.2. Choose Appropriate Research Methods

| Method | Good for understanding | Common limitations |
|---|---|---|
| **User interviews** | Motivations, goals, experiences, and current workarounds. | Self-reported accounts can differ from actual behavior; leading questions introduce bias. |
| **Task observation / usability testing** | Interaction steps, sticking points, and UI issues. | Test environment may not reflect real-world context. |
| **Product data analysis** | Frequency, flows, completion rates, trends. | Knowing *what* happens is rarely enough to know *why*. |
| **Support and incident logs** | Recurring problems, impact, urgency. | Support contactors may not represent all users. |
| **Surveys** | Prevalence of experiences within a defined sample. | Sampling, question wording, and response rates affect conclusions. |
| **Prototype testing** | Comprehension, operability, and initial expectations. | Success in a test does not guarantee sustained real-world use. |

Combining **qualitative** and **quantitative** methods usually creates a fuller picture. Analytics may show many users stopping at time-slot selection; observation reveals they cannot tell whether displayed slots are already taken.

### 4.3. Ask About Real Behavior Rather Than Promises

Instead of asking "Would you like a smart filter?", ask:

> "How did your last appointment booking go? What steps did you take, what slowed you down, and how did you resolve it in the end?"

Follow up with "What made that step difficult?", "Did you try another way?", "What happens if this isn't solved?", "Who else is involved in the decision?" Questions anchored in concrete past events reduce the risk of interviewees politely agreeing with a new idea.

When recording, observing, or analyzing product data, follow rules on participant consent, purpose limitation, access control, and personal data protection. In healthcare examples, do not collect sensitive health data just to test a UI when synthetic or anonymized data suffices.

### 4.4. Look for Root Causes Without Confusing Hypotheses for Conclusions

Techniques like "5 Whys," journey mapping, or cause-and-effect diagrams help the team look beneath symptoms:

1. Patients call the hotline repeatedly. **Why?** Maybe they are unsure which slots are free.
2. They are unsure which slots are free. **Why?** Maybe the website does not show updated schedules.
3. The website is out of date. **Why?** Maybe booking channels use different synchronization mechanisms.

This chain is a **hypothesis to verify**, not a definitive diagnosis. The team must observe the experience, inspect sync data, and talk to operators before changing system architecture.

## 5. Writing a Clear Problem Statement

A **problem statement** describes the problem, who is affected, and the desired outcome, while keeping solutions open. A usable template:

> **[User group]**, when **[context/task]**, encounters **[specific obstacle]**, leading to **[consequence]**. Current evidence is **[observations/data and scope]**. The team needs to improve **[desired outcome]** while ensuring **[key constraints]**.

**Hypothetical example:**

> Patients booking outside office hours, when choosing a suitable visit time, cannot see reliable available slots and must retry or call the hotline the next day. Exploratory usability observations and early support feedback indicate confusion at the slot-selection step. The team needs to help them complete a valid booking faster while preventing double bookings and protecting personal data.

In real work, phrases like "early observations" must be replaced with actual sources and figures when data exists. This example is not real research data.

A good problem statement has these traits:

- States clearly **who** faces the problem and **in what context**.
- Names the **obstacle** and **consequence** without locking into a specific feature.
- Marks what is **already known** versus what **needs verification**.
- Includes an observable desired outcome and essential constraints.
- Is narrow enough that the team can attempt improvements across a few deliveries.

Saying "We need to build an AI dashboard to increase engagement" is still mostly a **solution idea**. Clarify who lacks what information to decide, what obstacles exist in the current process, and why a dashboard is likely to help.

## 6. Defining Value from Multiple Perspectives

**Value** is a meaningful improvement for users, the organization, or affected parties when a problem is resolved. Value is not solely revenue and cannot be inferred directly from the count of released features.

### 6.1. Common Types of Value

| Perspective | Value of interest | Measurable signals |
|---|---|---|
| **User** | Saves time, reduces effort, completes tasks more easily, increases trust. | Task completion rate, time to complete, number of retries. |
| **Business** | Increases service capacity, retains customers, lowers avoidable costs. | Cost per request handled, repeat customer rate, valid booking rate. |
| **Operations** | Reduces manual work, reduces repeat support, improves stability. | Manual handling volume, double-booking rate, incident count. |
| **Safety and compliance** | Protects data, reduces risk, meets mandatory obligations. | Control failures, security incidents, accessibility conformance. |
| **Long-term** | Preserves modifiability, technical quality, and organizational learning. | Regression bugs, safe change lead time, incident recovery time. |

Always clarify **value for whom**, because improving things for one party can burden another. For instance, cutting counter check-in time by forcing patients to type massive amounts of data may simply shift workload from staff to patients. Evaluate the overall impact.

### 6.2. Output, Outcome, and Impact

- **Output:** what the team delivers, such as a slot-selection screen, an availability API, or a release.
- **Outcome:** changes in behavior or experience—for example, users complete bookings more easily, call less, or encounter fewer errors.
- **Impact:** broader improvements such as better access to care, lower operating costs, or sustained satisfaction.

~~~mermaid
flowchart LR
    A[Evidenced problem] --> B[Solution hypothesis]
    B --> C[Output: delivered software]
    C --> D[Outcome: behavior and results]
    D --> E[Impact: long-term value]
    D --> F[Feedback and data]
    F --> B
~~~

"Released the booking screen" is an output. "Patients book appointments without calling" is an outcome. "The clinic serves patients more conveniently without raising operational burden" is an expected impact that requires time and evidence to confirm.

**Measuring output tells whether the team delivered; measuring outcome checks whether what was delivered solved the problem.** Both are useful, but they are not interchangeable.

### 6.3. Define Metrics Before Implementation

| Metric role | Illustrative metric | Meaning and conditions |
|---|---|---|
| **Primary outcome** | Proportion of started booking sessions leading to valid confirmations. | Define "session," "started," and "valid confirmation" precisely. |
| **Supporting outcome** | Time from selecting a service to successful booking. | Compare across similar user groups and contexts. |
| **Supporting outcome** | Number of slot-inquiry calls per equivalent request volume. | Account for traffic changes and intake channels. |
| **Guardrail** | Double-booking rate, abnormal cancellations, system errors, personal data incidents. | Do not improve speed by sacrificing reliability and safety. |

Example formula:

~~~text
Booking completion rate (%)
  = Validly confirmed booking sessions
    / Sessions starting the booking flow
    × 100
~~~

**Measurement units must be clear.** One person may start multiple sessions; depending on the goal, the team may measure by session, by user, or by request. Changing definitions mid-period makes metrics no longer directly comparable.

When choosing metrics, document:

1. **Baseline:** initial value before the change, measured identically.
2. **Desired direction:** increase, decrease, or stay within an acceptable range.
3. **Target segment:** user group and context being evaluated.
4. **Timeframe:** when evaluation starts and ends.
5. **Guardrails:** quality and safety conditions that must not degrade.

Quantitative targets need grounding; do not invent an arbitrary percentage gain and assume hitting it automatically proves feature success.

## 7. Building a Testable Value Hypothesis

Once a worthwhile problem is identified, the team must still test **which solution can produce the desired outcome**. A value hypothesis should link user segment, proposed change, expected result, and verification method.

Template:

> We believe that for **[user group]** doing **[specific task]**, providing **[proposed change/solution]** will lead them to **[achieve better behavior or result]**. We will test this via **[experiment]**, tracking **[metrics and feedback]**, while ensuring **[guardrails]**.

Example:

> For patients booking outside business hours, if we display synchronized available slots and allow direct booking confirmation, we expect booking completion rate to rise and slot-inquiry calls to drop. The team will pilot this in a limited scope, track completion rate, booking time, and patient feedback, while monitoring for double-booking errors.

A hypothesis is truly useful only when the team can state what will be observed and **what result would cause the team to change or reject the idea**. "Create an amazing experience" is a good aspiration, but too vague to test.

### 7.1. Four Critical Assumption Categories

| Assumption type | Question | Ways to reduce uncertainty |
|---|---|---|
| **Value** | Do users truly need and will they use the solution? | Behavioral interviews, prototype tests, measuring real usage. |
| **Usability** | Can they understand, access, and complete the task? | Usability testing, edge-case and accessibility checks. |
| **Feasibility** | Can the team build it reliably with current tech and resources? | Technical spikes, data and integration checks. |
| **Viability** | Does the solution fit costs, strategy, operations, and organizational constraints? | Cost, risk, and regulatory analysis; alignment with decision-makers. |

Assumption categories interact. A useful feature that cannot synchronize schedules accurately will not deliver lasting value. A technically feasible feature that leaks sensitive data should not be deployed that way either.

### 7.2. Choose the Smallest Experiment to Learn the Most Important Thing

Not every hypothesis requires writing code:

- **Interviews or observation:** verify problem, context, and severity.
- **Interactive prototypes:** check whether users understand the flow and can perform steps.
- **Controlled manual trials:** learn about demand before automating fully.
- **Technical spikes:** verify integration feasibility, data accuracy, or performance limits.
- **Pilot / limited release:** examine real behavior and operational effects at small scale.
- **Well-designed comparative experiments:** assess impact of alternatives when reliable comparison conditions exist.

An **MVP (Minimum Viable Product)** can be a version small enough to deliver value or test core assumptions via real feedback. "Minimum" never means omitting safety, privacy, or essential quality. For medical booking, a limited version still must prevent double bookings, wrong times, and unauthorized access.

When analyzing results, examine sampling bias, sample size, seasonality, and concurrent changes. Early data usually informs the **next decision**, rather than always permitting firm causal conclusions.

## 8. Connecting Discovery to the Product Backlog

Agile creates value in small increments. The team brings prioritized problems and hypotheses to test into the **Product Backlog**, refining them into items small enough to build and evaluate.

~~~mermaid
flowchart TD
    A[Product Goal] --> B[Priority user segment]
    B --> C[Problem and evidence]
    C --> D[Outcome and metrics]
    D --> E[Solution hypothesis]
    E --> F[Prioritized backlog]
    F --> G[Small experiment or Increment]
    G --> H[Feedback and adaptation]
    H --> C
~~~

A backlog should not be just a list of requested features. It can hold research tasks, technical spikes, bug fixes, quality improvements, and feature development; priority order reflects value, urgency, uncertainty, and relative cost.

### 8.1. Writing User Stories from Real Needs

Common format:

> As a **[user]**, I want **[capability]** so that **[benefit/outcome]**.

Example:

> As a patient booking outside office hours, I want to see available slots for a chosen specialty so that I can complete my booking without calling the hotline.

A user story is a reminder for **conversation**, not a complete technical specification. The team must clarify acceptance criteria and necessary constraints, such as:

1. Show only slots currently available to book.
2. If two people choose the same slot simultaneously, the system creates no duplicate bookings; the later person is notified and chooses again.
3. After successful booking, the user receives confirmation with accurate location, date, and time.
4. When schedule data fails to load, the system does not show a fake confirmation.
5. Personal data is handled according to agreed access controls.

The example above must be checked against real business rules and architecture, not copied verbatim as an implementation spec for every clinic.

### 8.2. Slice by Value and Risk

| Stage | Deliverable or experiment | Question learned |
|---|---|---|
| 1 | Prototype for selecting specialty and slot; user test. | Do users understand how to find a slot? |
| 2 | Reliable available-slot flow in a limited scope. | Does data sync accurately across channels? |
| 3 | Book and confirm valid appointments, handle conflicts. | Do users finish without calling? |
| 4 | Expand scope and track real behavior. | Does value hold as usage grows? |
| 5 | Prioritize rescheduling, reminders, or search from feedback. | What is the next most important problem? |

Some stages are discovery experiments, while others produce a usable **Increment**. The team should distinguish their statuses and count only software meeting the **Definition of Done** as complete.

### 8.3. Prioritize Work by Value and Constraints

The team should jointly examine:

- **Expected value:** how much is the problem reduced, for whom, and is the impact significant?
- **Evidence:** how reliable is what is known versus what remains an assumption?
- **Urgency:** timing, mandatory obligations, or cost of delay.
- **Effort and dependencies:** development effort, needed skills, and integrations involved.
- **Risks:** security, data, accessibility, quality, operations, and maintenance.

Value-vs-effort matrices or scoring models can aid discussion. Scores depend on input assumptions, so they should never become automated decisions.

## 9. End-to-End Scenario: Appointment Booking Product

**All examples below are hypothetical to illustrate methodology, not real research findings.**

### 9.1. From Initial Request to the Right Question

Management says: "Build a smart filter so patients can find doctors faster." The team clarifies the outcome management wants: reduce booking abandonment and lower call center volume. The team does not dismiss the filter idea, but checks whether the main bottleneck is finding a doctor, picking a time slot, or confirming the appointment.

### 9.2. Identify Target Segment and Evidence

The team tentatively prioritizes patients booking on mobile outside office hours, combining observation of trial journeys, analysis of booking sessions with proper access governance, and conversations with receptionists.

| Hypothetical observation | Implication to verify |
|---|---|
| Users frequently navigate back from the slot-selection step. | Slot availability status may be confusing or untrustworthy. |
| Many callers ask the hotline which slots are open. | Schedule publication or data quality may be poor. |
| Some booking requests are not confirmed immediately. | Need to inspect synchronization and notification flows. |

These observations suggest problems, though they do not prove a filter is unnecessary.

### 9.3. Align on Problem and Value

**Problem statement:** Patients booking after hours struggle to see and confirm available slots; they retry multiple times or call the next day, costing both them and receptionists extra effort.

**Outcome:** Patients complete valid bookings, understand confirmation status, and need support less often.

**Organizational value:** Fewer manual confirmation tasks and higher appointment reliability.

**Guardrails:** No double bookings, no personal data exposure, and no confirmation sent before recording success.

### 9.4. Experiment and Adapt the Backlog

Hypothesis: "Displaying consistent open slots and direct confirmation helps patients finish bookings more easily than adding a doctor filter alone at the outset."

The team tests a prototype with the target group, verifies schedule sync approaches, and releases a limited booking flow with clear acceptance criteria. They track completion rate, booking time, slot-inquiry calls, and double-booking errors. Metric definitions, evaluation window, and decision rules are agreed upfront.

If feedback still shows users do not know which doctor or specialty to pick, the team can prioritize guidance or better search next. **Feedback can confirm, refute, or reshape a hypothesis**: that is the value of the Agile loop.

## 10. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Starting from a feature suggested by a senior stakeholder. | Investing in a solution that may not fit the real problem. | Ask for goals, context, and evidence; explore multiple options. |
| Treating a few interviews as representative of all users. | Missing groups with different needs. | Document sample scope, segment, and cross-check with data. |
| Creating overly detailed fictional personas. | Decisions based on stories without evidence. | Clearly label research data vs. unverified assumptions. |
| Equating buyer with end user. | System may sell well yet be painful to use. | Research end users alongside buyer/decision-maker requirements. |
| Measuring feature counts or story points as value. | Output rises while outcomes stay flat. | Track real behavior, outcomes, and quality. |
| Optimizing only immediate internal cost. | Shifting burden onto users and creating long-term risks. | Assess value across stakeholders, quality, and operations. |
| Defending the initial idea regardless of feedback. | Continuing to invest in weak assumptions. | Define success/failure signals and adapt the backlog. |
| Waiting for "perfect research" before shipping software. | Real feedback arrives too late. | Pick small controlled experiments and learn iteratively. |
| Skipping safety or privacy because "it's just an MVP." | Solution may cause harm or be unusable. | Embed essential constraints into experiments and Definition of Done. |

## 11. Working Template for an Agile Team

A team can use a short table like this when clarifying a product; each cell should separate **what has evidence** from **what remains an assumption**.

| Field | Question |
|---|---|
| **Priority user segment** | Who is facing the problem? In what context? |
| **Job to be done** | What result do they want? How do they do it today? |
| **Problem and impact** | What obstacle occurs and with what consequences? |
| **Existing evidence** | What data, feedback, or observations support this? What are the limits? |
| **Desired value** | What improves for users, the organization, and stakeholders? |
| **Outcomes and guardrails** | How will improvement be measured? What must not degrade? |
| **Hypotheses to test** | Which causes or solutions are uncertain? |
| **Small experiment / Increment** | What action reduces uncertainty at reasonable cost? |
| **Next decision** | Based on what data will we continue, change, or stop? |

Practical workflow:

1. **Clarify the product goal:** choose a key outcome before listing features.
2. **Select the focus user segment:** describe their job, environment, and affected parties.
3. **Gather enough evidence to decide:** combine observation, feedback, and data, noting limits.
4. **Write the problem statement and value hypothesis:** separate observed facts from things to test.
5. **Define outcomes, baseline, and guardrails:** align on measurement before changing anything.
6. **Pick a small experiment or Increment:** clarify acceptance criteria and prioritize into the backlog.
7. **Gather feedback and improve:** review actual behavior, quality, and cost, then adjust direction.

This workflow mandates no separate meeting or fixed form. In **Scrum**, discovery findings shape the Product Goal and refine the Product Backlog. With **Kanban**, the team can visualize both discovery and delivery work, track wait times, and limit WIP. With **XP**, technical experiments, automated tests, and small releases help validate solutions safely. Collaboration frameworks support delivery; **problems and value** remain the basis for choosing what to build.

## 12. Conclusion

In Agile, defining the problem, user segments, and value to create is a continuous learning loop. The team starts from **user goals and context**, verifies problems with data and observation, identifies affected parties, and defines **desired outcomes** before investing heavily in solutions.

Value should be judged by meaningful improvements for users and the organization while safeguarding quality, safety, and maintainability. High-priority hypotheses become small experiments or product slices placed in the Product Backlog, delivered, measured, and learned from via feedback. In doing so, incremental development and continuous improvement help produce **software that solves the right problem for the right users**.
