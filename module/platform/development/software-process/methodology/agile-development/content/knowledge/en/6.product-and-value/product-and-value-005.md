# Identifying the Smallest Product Slice to Validate an Assumption

> **Core message:** In Agile, building less is meaningful only when what is built helps the team **learn something important about product value early**. Minimum scope is not a low-quality version of a large product; it is the smallest piece sufficient to observe real behavior, test a specific assumption, and decide the next step.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **user problem, assumption, testable hypothesis, experiment, Increment, and product outcome**.
2. Select high-risk assumptions to validate before building extensive features.
3. Identify the **smallest product slice** with enough usable flow and measurability to produce reliable evidence.
4. Write a **user story, acceptance criteria, and success criteria** for a bounded experiment.
5. Choose suitable validation methods such as interviews, prototypes, controlled manual execution, limited-group releases, or A/B tests.
6. Interpret early feedback, metrics, and evidence limits to **continue, change direction, or stop** an idea.
7. Combine Scrum, Kanban, and XP engineering practices to deliver value incrementally while protecting quality.

## 2. Why Look for the "Smallest Piece"?

Imagine a team building a consultation booking platform. Customers frequently miss their appointments, leaving specialists with empty time slots. The team proposes a large system featuring email reminders, SMS, a chatbot, two-way calendar sync, a mobile app, and a no-show prediction engine.

The proposal sounds reasonable yet rests on many untested assumptions:

- Users **forgetting appointments** is actually the main reason they miss them.
- A reminder message before the session will get more of them to attend.
- Email is a channel the target user group regularly reads.
- Users can reschedule or cancel without live support.
- The drop in no-shows is large enough to justify implementation and operating costs.

If the team builds the whole system first and measures later, it may spend months solving a problem whose **root cause it never understood**. The Agile approach clarifies the need, picks high-impact assumptions, and creates the **shortest reliable feedback loop**.

Sometimes an interview or prototype suffices to refute an assumption about usability. Other times, **a working slice of the product** is needed to see whether users behave as expected. The aim is not minimizing lines of code at all costs; it is **reducing effort and time to useful evidence**.

## 3. Concepts Not to Confuse

| Concept | Question it answers | Example in the booking product |
|---|---|---|
| **Problem** | What difficulty is the user or organization facing? | Many appointments are missed; specialists struggle to utilize schedules |
| **Assumption** | What do we believe is true without proof yet? | Most no-shows happen because people forget their appointments |
| **Hypothesis** | What falsifiable prediction can be tested by observation? | Sending a reminder 24 hours prior will reduce no-show rates in the test group |
| **Experiment** | What do we do to gather evidence? | Send notifications to eligible appointments and monitor attendance |
| **Output** | What did we build or deliver? | Reminder email sending capability |
| **Outcome** | What behavior or condition changed? | On-time attendance rises; no-show rate falls |
| **Impact / value** | Why does that outcome matter? | Users are served on time, fewer idle slots and rebooking overhead |
| **Increment** | What integrated, DoD-compliant, usable piece of product was created? | Reliable reminder email flow integrated into the system |

An **assumption** is a belief requiring testing; a **hypothesis** expresses that belief so it can be judged true or false in a specific context.

**Minimum Viable Product (MVP)** is commonly understood as the version allowing a team to gain the maximum validated learning about customers with the least effort. It comes from Lean Startup thinking; **MVP is not a mandatory event, role, or artifact in Scrum**. In practice, some organizations call an MVP their first public release, while others use it for a tiny experiment. Therefore, whenever using the term, specify **which assumption is being validated and what evidence is accepted**.

**Minimum Marketable Product (MMP)**—or a broadly shippable release—answers a different question: "What is the minimum scope valuable enough to release to the target market?" An initial test slice may **not yet** meet criteria for broad public launch.

A **Prototype** checks comprehension, design, or usability; it may lack real data or full business logic. A **Spike** is typically timeboxed exploratory work to reduce technical uncertainty, such as testing whether a notification API meets latency needs. Prototypes and spikes generate useful evidence, yet **neither automatically counts as a releasable Increment**.

## 4. "Smallest" Must Still Be Enough to Answer One Question

A slice that is too large slows down learning; one that is too small prevents users from completing the behavior we need to measure. Apply three criteria together:

1. **Enough for the critical behavior to occur:** users can perform the core action in an appropriate context.
2. **Enough to observe:** the system or researcher can capture real results, not merely that a button rendered.
3. **Safe and trustworthy enough:** delivered software meets corresponding quality, privacy, security, and operational constraints.

### Example: Too Small, Just Enough, and Too Large

| Scope | What is learned? | Limitations |
|---|---|---|
| Adding only a "Remind me" button that does nothing | May show whether users notice or explore it, if tracked properly | **Cannot** confirm whether reminders actually help users show up on time |
| Actually sending a reminder email 24 hours prior for eligible appointments | Can observe delivery success, user reactions, and attendance rates | Does not yet test SMS, chatbot, or optimal send timing |
| Building an entire multi-channel ecosystem, predictive analytics, and a new app | Can validate many capabilities once finished | Long delay and high cost before first feedback; hard to isolate what caused any effect |

**Key takeaway:** if the question is "Do users understand the reminder toggle?", a prototype may suffice. If the question is "Do reminders reduce no-shows?", real booking behavior—or an experiment capable of representing that behavior—must be observed.

## 5. Start with the Highest-Risk Assumption

Do not reflexively pick the easiest feature to code. First list what **must be true** for the idea to create value.

### 5.1. Four Assumption Categories to Review

| Category | Question | Initial validation methods |
|---|---|---|
| **Value** | Do users need the solution and will they use or pay for it? | Behavior observation, real-flow trials, example-anchored interviews |
| **Usability** | Can users understand and operate the solution? | Usability tests with prototypes or simple functionality |
| **Feasibility** | Can the system satisfy technical, data, and integration demands? | Spikes, API trials, load tests, or bounded integration tests |
| **Viability** | Are costs, operations, regulations, and business model acceptable? | Verified cost estimates, small operational trials, stakeholder alignment |

These categories interact. A feature users love that violates privacy or carries unsustainable operating costs is not yet an appropriate solution.

### 5.2. Uncertainty vs. Consequence Matrix

Simple ratings exist only to **prioritize conversation**, not as exact math:

| Assumption | Uncertainty | Consequence if wrong | Validate when |
|---|---|---|---|
| Users miss appointments mainly because they forget | High | High | **First** |
| Emails land in the right inbox and are read on time | Medium | High | Early, before scaling |
| UI needs large custom illustrations | Medium | Low | Later or quick prototype check |
| API can send 100,000 messages/day | High | Medium if early volume is 100 appointments/day | When actual scale demands it |

An assumption that is both **highly uncertain** and **high-consequence if wrong** is the top candidate for the next validation step. There is no need to build the entire product to test every assumption simultaneously.

### 5.3. Distinguish Evidence from Opinion

A customer saying "I love this feature" signals interest, not proof they **will use it regularly**. Someone saying "I would definitely pay" is not equivalent to an actual transaction.

Evidence can be viewed by relevance to the question:

- **Opinions or predictions:** participants state what they think they would do.
- **Observed task execution:** can they complete tasks on a prototype or trial build?
- **Actual behavior:** do they use it, return, complete tasks, or pay in real contexts?
- **Sustained results:** does the effect persist beyond first use, across the right segment, under normal operations?

There is no rigid hierarchy across all questions. A load test is appropriate evidence for **technical feasibility**, yet cannot replace evidence that **users actually want the feature**.

## 6. Write a Testable Hypothesis

A practical template:

> **We believe that** [specific user group] faces [problem], and if [small change], then [measurable behavior/outcome] will change in [expected direction] within [context/timeframe]. **We will test this via** [method], while monitoring [risks/guardrail signals].

Example:

> "For users who booked a consultation at least two days in advance, sending a reminder email 24 hours prior may reduce no-show rates compared to comparable bookings receiving no email. The team will measure no-show rates under an agreed definition while monitoring send errors, cancellation requests, complaints, and opt-out respect."

This hypothesis beats **"Build a reminder system to improve experience"** because it names users, intervention, outcome, and observation method. However, **specific target lift and sample size** still require checking baseline data, meaningful effect size, and tracking capability.

### 6.1. Plan Before Looking at the Data

Before launching, align on:

| Element | Decision required |
|---|---|
| **Audience** | Who is eligible? Are any cases excluded? |
| **Target behavior** | What change must occur for the hypothesis to warrant continuing? |
| **Measurement** | What are the events, data sources, timing, and denominators? |
| **Comparison baseline** | Compare against historical baseline, equivalent group, or randomized split? |
| **Guardrail signals** | Are delivery errors, annoyance, security issues, cost, or support load rising? |
| **Evaluation checkpoint** | When will enough observations exist to review? |
| **Possible decisions** | What will we do if results are positive, negative, or inconclusive? |

Never inspect data first and invent a threshold afterward to declare "success." Likewise, avoid treating clicks or opens as the goal when what truly matters is **on-time attendance rate**.

## 7. Pick the Least Expensive Test Able to Answer the Question

Not every assumption needs code. Choose tests according to the **unknown**, risk level, and needed strength of evidence.

| Test | Good for learning | Insufficient to conclude |
|---|---|---|
| **Situation-anchored interviews** | Problems, context, motives, current workflows | Whether users will definitely use or pay |
| **Sketches or clickable prototypes** | Whether users understand UI and find the next step | Stability, performance, or long-term usage outcomes |
| **Transparent Wizard of Oz / concierge** | Whether users value the service outcome when backend work is manual | Automated scalability at high volume |
| **Honest landing page / waitlist signup** | Whether users show genuine interest by signing up or requesting access | Whether they will use it regularly post-launch |
| **Technical spike** | Whether APIs, integrations, processing costs, or tech limits are feasible | Real user demand |
| **Vertical slice Increment for a small group** | Whether users perform the core behavior on working software | Untested edge cases or unserved segments |
| **Comparative / A-B experiment** | Whether a change relates to an outcome shift under proper controls | Causal impact if grouping, tracking, or sample size are flawed |

**Ethics and trust note:** tests like "fake doors" (showing an option before the feature exists) should be used only if they do not deceive users into believing an action succeeded, respect data agreements, and cause no harm. State clearly when a feature is coming soon or an interest signup. Never simulate completed transactions, confirmed bookings, or sensitive data processing when the system did not actually perform them.

### Simple Decision Tree

~~~mermaid
flowchart TD
    A["What do we still not know?"] --> B{"Must we observe a real running product?"}
    B -->|"No"| C["Choose appropriate interview, prototype, or spike"]
    B -->|"Yes"| D{"Can the behavior appear in a small flow?"}
    D -->|"Yes"| E["Build a compliant vertical slice, test in narrow scope"]
    D -->|"Not yet"| F["Split assumptions or find an intermediate test"]
    C --> G["Gather evidence and record limits"]
    E --> G
    F --> G
    G --> H{"Enough info for the next decision?"}
    H -->|"Not yet"| A
    H -->|"Enough"| I["Continue / adjust / stop"]
~~~

"Smallest" means **smallest to support the next decision**, not smallest to fit on a slide.

## 8. Designing a Testable Vertical Slice

When working software is needed, **slice scope end-to-end along the value flow** rather than finishing entire technical layers one by one.

### 8.1. Slice by User Behavior

For a booking system, a technology-layer split might look like:

1. Build the entire notification database schema.
2. Build all APIs.
3. Build every admin screen.
4. Finally send a real notification.

The team must wait until the last step to learn if users benefit. A vertical slice validates value sooner:

> **For confirmed appointments with a valid email address, the system sends one reminder email 24 hours ahead, logs delivery status, and lets the user view booked appointment details.**

This slice traverses data, timing logic, email delivery, and event logging, yet serves only **one channel, one timing rule, and one clear set of cases**.

### 8.2. User Story and Acceptance Criteria

**User story:**

> As a user with a booked consultation, I want to receive a notification ahead of my appointment so that I do not accidentally forget the time and location.

**Illustrative scenarios:**

~~~gherkin
Feature: Send appointment reminder email

Scenario: Confirmed appointment eligible for reminder
  Given an appointment is confirmed
  And the user has consented to email reminders
  And the appointment is 24 hours away per agreed timing rules
  When the notification job executes
  Then the system sends an email with accurate time and location
  And records the delivery result

Scenario: Cancelled appointment
  Given an appointment was cancelled before the send time
  When the notification job executes
  Then the system sends no reminder email for that appointment

Scenario: Retry on transient mail service error
  Given an appointment is eligible to send
  And the mail service returns a retryable error
  When the system retries per agreed policy
  Then duplicate unnecessary notifications are avoided
  And status is logged for operational monitoring

Scenario: User opted out of reminders
  Given the user disallowed reminder emails
  When the appointment job runs
  Then the system sends no reminder email to that user
~~~

Rules on timing, notification consent, error handling, and privacy must align with the real product. These scenarios confirm **whether this small slice works accurately**; they do not by themselves prove the hypothesis that **users will miss fewer appointments**.

### 8.3. Definition of Done Does Not Shrink with Experiment Ambition

**Feature scope** can shrink, yet an Increment must still satisfy an appropriate Definition of Done and applicable quality standards. For instance:

- Main flow and critical failure cases are tested.
- Never send reminders for wrong appointments, to wrong people, or against user consent.
- Logs/events record send success or failure without storing unnecessary sensitive data.
- Ability to disable the feature or halt the test rollout if negative effects appear.
- Operators know the scope, owner, and incident response path.

**"An MVP is allowed to be buggy" is unacceptable as a general principle.** Even a narrow test can lose data, leak information, or annoy customers. Experiment limits should be disclosed openly and risks controlled.

## 9. End-to-End Example: From Assumption to Product Decision

### Phase A — Clarify the Problem

The booking team tallies completed vs. missed appointments. Data shows a portion are missed, without explaining why. Interviews with users who missed sessions and support staff reveal some forgot, while others had sudden conflicts or found location details unclear.

**Learning:** forgetting is a plausible assumption to test, yet **not the sole cause**. Reminders may help one group, while another needs easy rescheduling/cancellation.

### Phase B — Choose One Hypothesis

> "For consultations confirmed at least two days in advance, one reminder email sent 24 hours beforehand can lower no-show rates without noticeably increasing complaints or support requests."

The team selects **email** because users already provide email addresses and a sending service exists. This is a context-dependent choice, not a claim that email always beats SMS.

### Phase C — Build the Minimal Slice

Initial scope:

| Included in experiment | Excluded for now |
|---|---|
| One short email template with clear time and location | Promotional templates or complex personalization |
| Single send under one timing rule | Multi-step, multi-channel reminder sequences |
| Checks for active status and notification consent | Chatbot, automated slot re-suggestion |
| Tracking send errors and attendance status | AI no-show prediction engine |
| Bounded appointment group and kill switch | Broad rollout to all users |

The team still handles send failures, cancellations, and time accuracy. **Trimming unneeded capabilities** differs from **ignoring harmful edge cases**.

### Phase D — Plan the Measurement

As an illustrative design, the team randomly splits **eligible appointments** into two groups where business and ethical rules allow: one receiving the reminder email and one receiving standard support. Each appointment belongs to only one group; definitions of "no-show" and result cutoffs are agreed upfront.

**Primary metric:** share of eligible appointments where the user does not attend within the agreed attendance-confirmation window.

**Guardrail signals:** email send failures, user complaints, cancellation/reschedule requests, and handling costs.

**Context variables:** appointment type, booking lead time, new vs. returning users, and service changes that might affect results.

**What not to do:** compare a week with reminders against an arbitrary prior week and claim emails caused the shift; differences could stem from seasonality, customer mix, or operational changes.

### Phase E — Read the Evidence

Suppose the team obtains these **purely hypothetical** figures:

| Group | Eligible appointments | Missed appointments | No-show rate |
|---|---:|---:|---:|
| Without new reminder email | 60 | 18 | 30% |
| With new reminder email | 60 | 13 | About 21.7% |

Observed difference is roughly **8.3 percentage points**, or about a **27.8% relative reduction** compared to the no-email group. Those two expressions differ; never write "a 27.8 percentage-point reduction."

This is only an **early signal**, insufficient to declare guaranteed impact for all users. With 60 appointments per group, random noise can be substantial; check group balance, allocation method, excluded appointments, negative feedback, and minimum practically meaningful effect.

If differences remain inconclusive, the team can extend the test, improve tracking, or examine relevant segments **under a transparent plan**, rather than fishing across subgroups for flattering numbers. If risks such as misdirected emails or user annoyance emerge, fix them before scaling.

### Phase F — Next Decision

| Observed result | Reasonable decision to consider |
|---|---|
| Signal of fewer no-shows, acceptable risk, sufficient evidence for current choice | Continue testing more broadly or roll out with control |
| Emails rarely opened/read or no behavior change | Revisit assumptions on root cause, timing, channel, or wording |
| Users engage yet many need to reschedule | Prioritize validating reschedule/cancel flows instead of adding more reminders |
| Data unclear or groups imbalanced | Improve test design and collect better evidence |
| Serious defects, wrong recipients, or privacy breach | Halt affected test scope, fix, and reassess risk |

Every decision should record **what was learned, data limits, and remaining assumptions**. That is how early feedback drives incremental development instead of blindly following an unchanging feature list.

## 10. Techniques to Narrow Scope Without Losing Learning Value

Reducing lines of code or screen count does not automatically make a better test. These slicing techniques preserve the learning question:

| Technique | How to apply | What to avoid |
|---|---|---|
| **Single user segment** | Pilot with consultations at one clinic or one eligible group | Immediately generalizing results to all clinics and segments |
| **Single primary scenario** | Remind only confirmed, uncancelled appointments booked far enough ahead | Skipping error handling that could send wrong info |
| **Single communication channel** | Start with email before integrating SMS and chatbot | Concluding one channel works for every user |
| **Simple rule** | Remind 24 hours prior under an agreed rule | Building a complex scheduling rules engine before knowing if needed |
| **Vertical slice** | Store rule → send email → log result → measure outcome | Building many APIs before users can experience anything |
| **Controlled manual execution** | Specialists handle part of the backend transparently during pilot | Pretending it is fully automated or dropping data controls |
| **Capped time/volume** | Limit appointments or days to revisit decisions early | Cutting tests so short that signals vanish into noise |

### Slice End-to-End, Not Just by Technical Layer

A slice shaped **backend first → frontend second → ops last** produces technical output with no validated learning. When verifying whether customers can complete a task, find a **minimal path from user action to observable feedback**.

Still, foundational capabilities like access control or mandatory integrations must sometimes come first. Label them clearly as **required technical enablers** or uncertainty-reducing spikes, rather than calling them user-validated value.

### Never Confuse "Simple" with "Sloppy"

Desired simplicity applies to **the number of assumptions tested at once**, **behavioral scope**, and **cost of learning**. Result quality and measurement reliability still require protection.

## 11. Write the Backlog Around Questions to Learn

A Product Backlog can hold features, enhancements, bugs, and risk-reduction work. When picking next steps, rather than creating dozens of tasks for a full system, link each item to an assumption:

| Product Backlog Item | Value or learning question | Completion indicator |
|---|---|---|
| Clarify no-show causes via structured interviews | Is forgetting truly a real problem for the target group? | Documented real scenarios, assumptions, and knowledge gaps |
| Test email service integration | Can we send reliably on schedule and track errors? | Spike yields technical evidence and risk list |
| Send reminder emails for eligible bookings | Are users notified and results logged accurately? | Slice meets acceptance criteria and DoD |
| Set up cohort no-show tracking | Can we observe outcome shifts and side effects? | Defined metrics, events, verified data completeness |
| Decide to expand or adjust idea | Which direction does evidence support? | Recorded conclusion, limits, and decision |

Not all of these items are **Increments**. Interviews and spikes create knowledge, whereas an Increment is an integrated piece of product meeting DoD. Distinguishing them keeps progress reporting honest about the type of value produced.

In Scrum, the Product Owner is accountable for maximizing product value and effective Product Backlog management; Developers decide how to execute work within the Sprint. Together the Scrum Team tests assumptions and adapts the Sprint Backlog as understanding grows, without endangering the Sprint Goal or lowering quality.

## 12. Leveraging Scrum, Kanban, and XP for Short Learning Loops

| Approach | Role in validating assumptions | Practical question |
|---|---|---|
| **Scrum** | Organizes incremental delivery across Sprints; Sprint Review engages stakeholders on the Increment and learnings | "Which key outcome or assumption does this Sprint Goal address? What does this Increment help test?" |
| **Kanban** | Exposes wait times, active work, bottlenecks between idea and evidence; controls WIP | "How many experiments are open? Which assumption is stalled because we started too much in parallel?" |
| **Extreme Programming (XP)** | TDD, CI, refactoring, and engineering practices enable small, testable slices and safe change | "When an assumption fails, will changing behavior break the system? How fast do we spot defects?" |

### 12.1. Use the Sprint Goal to Protect Learning Purpose

Instead of "Complete 10 email tickets and 8 chatbot tickets," a more workable goal in our example might be:

> "Deliver a safely operating email reminder Increment for the pilot group with enough telemetry to begin checking impact on no-shows."

The end-of-Sprint result may be **the working capability and tracking needed to start observing**, before enough time has passed to conclude on no-show rates. Distinguish **achieving the Increment delivery goal** from **confirming the outcome hypothesis**.

### 12.2. Watch Lead Time from Idea to Evidence

Kanban helps teams track work through **To Clarify → Ready to Test → Building/Executing → Observing → Decided**.

Limiting work in progress (**WIP**) prevents launching dozens of experiments with nobody synthesizing results. Do not treat a particular multi-column board as mandatory; workflows must fit the work types, have explicit policies, and mirror reality.

### 12.3. Engineering Discipline Enables Repeated Small Tests

A small slice lacking tests can cost more in bug fixes than it saves in learning. Practices such as:

- **Automated testing:** cover main paths and high-risk conditions.
- **Continuous integration:** integrate and get technical feedback early.
- **Feature flags and cohort releases:** control test exposure when appropriate.
- **Targeted telemetry:** record needed behaviors and errors without over-collecting.
- **Refactoring:** keep code flexible enough to adapt when hypotheses fail.

Not every test needs heavy new infrastructure. Reuse existing mechanisms while maintaining safety and observability so results can be trusted.

## 13. Evaluating Evidence and Deciding After the Experiment

A good experiment report does not just say "feature done" or "people liked it." It clarifies:

1. **Initial hypothesis** and why it mattered.
2. **Audience, scope, and changes** deployed.
3. **Actual data** and collection quality: sample size, timeframe, metric definitions.
4. **Guardrail signals** and side effects.
5. **Alternative explanations:** what else could have produced the results?
6. **Next decision:** scale, keep learning, pivot, or stop, with rationale.

### Result Recording Template

~~~text
Assumption:
  Users miss appointments mainly because they forget.

Tested hypothesis:
  Reminder email 24h prior lowers no-show rate in eligible group.

Scope:
  One group of confirmed bookings, single channel and timing rule.

Evidence gathered:
  Attendance/no-show rates under agreed definition,
  send failures, user feedback, and exceptions.

Remaining uncertainties:
  Sample size, segment differences, seasonal effects,
  whether change persists long term.

Decision:
  Continue / change / stop (record rationale and owner).

Next step:
  Controlled expansion or test a new assumption.
~~~

### Avoid Common Inference Pitfalls

- **Clicks are not the end value:** users can open an email and still miss the session.
- **Correlation is not always causation:** falling no-shows during the same week emails ran does not prove emails caused it.
- **Averages hide segments:** effects may differ between new and returning users.
- **Tiny samples create false certainty:** a few compliments do not prove market-wide demand.
- **Changing criteria after seeing results invites bias:** document measurement changes clearly and separate exploratory findings from pre-planned conclusions.
- **A disproved hypothesis still has value:** learning that forgetting is not the problem saves building useless reminder systems.

## 14. Mistakes When Identifying the Smallest Slice

| Mistake | Why it hurts | Fix |
|---|---|---|
| "MVP is the full product with fewer features." | Still builds too much before testing core assumptions | Write down the learning question; pick what suffices to answer it |
| "Less code is always better." | A dead button without a real flow yields no behavioral evidence | Choose an end-to-end slice when behavior matters |
| "Customers saying they like it proves the idea." | Self-reported intent diverges from real action | Add observed behavior or real commitment |
| "Every idea requires an A/B test." | Costly or infeasible at low volume or technical risk | Match method to question and evidence threshold |
| "Test release means skipping testing." | Severe bugs destroy data, trust, and measurement validity | Maintain DoD, security, kill switches, and risk controls |
| "Worked for a small group, so it works for everyone." | Impact may depend on segment or operating conditions | State limits and expand step by step |
| "Metrics missed, so add more features." | Risks solving the wrong problem for longer | Revisit root assumptions and user evidence |
| "Finished many stories, so demand is validated." | Story count measures output, not outcome | Link Product Backlog to learning goals and behavior |
| "One good metric is enough." | Misses errors, cost, or side effects | Pair primary signal with guardrails |
| "We started it, so see it through." | Sunk cost slows adaptation | Pre-define decision criteria and be ready to stop |

## 15. Practice Exercises

### Exercise 1 — Pick the Riskiest Assumption

A team wants to add AI course recommendations to an online learning platform. They list four assumptions:

1. Learners struggle to pick suitable courses due to too many choices.
2. Automated recommendations will make learners start studying more often.
3. The model can handle one million requests per minute.
4. The recommendation UI needs complex animations to feel engaging.

**Task:** choose which assumption to test first, justify using **uncertainty and consequence if wrong**, and propose a small test.

**Hint:** usually clarify the selection problem and learning behavior before building massive AI infrastructure. Try manually curated recommendations by content specialists for a small group, be transparent about how they are chosen, and measure start and continuation rates; do not assume AI is necessary upfront.

### Exercise 2 — Find the Minimal Vertical Slice

A team wants to build a **weekly newsletter subscription** feature. Initial scope includes subscribing, unsubscribing, personalized topic suggestions, AI-written content, an analytics dashboard, SMS reminders, and multiple email templates.

**Tasks:**

1. Write one testable hypothesis about newsletter demand.
2. Select the scope for the first usable trial slice.
3. List at least three acceptance criteria, including email consent and unsubscribe handling.
4. Pick behavioral signals tied to value; do not merely count emails sent.

**Hint:** test opt-in signup, sending via one channel, and clear unsubscribing. Depending on the question, tracking signup rate, replies, and return-to-study rate may be far more informative than total emails sent.

### Exercise 3 — Distinguish Output and Outcome

In one Sprint, a team completes 12 story points on the search page. After release, users still frequently fail to find the products they want.

**Task:** identify output, desired outcome, untested assumptions, and two types of evidence to collect. Propose one small Product Backlog adjustment.

**Hint:** story points do not show whether users find what they need. Track zero-result queries, right-product selection rate, or run task-based search usability tests.

### Exercise 4 — Read Experiment Numbers Appropriately

Suppose the reminder-email group has 13/60 missed appointments; the comparison group has 18/60 missed appointments.

**Task:** compute both rates, difference in **percentage points**, and **relative** reduction; then list at least three reasons you still cannot claim guaranteed impact for all users.

**Hint:** about 21.7% vs. 30%; difference about 8.3 percentage points and relative reduction about 27.8%. Inspect sample size, randomization method, segments, measurement window, and side effects.

### Exercise 5 — Write an Experiment Card

Fill in the template for a feature you are building:

~~~text
User problem:
High-risk assumption:
Testable hypothesis:
Eligible user group:
Smallest product slice needed:
What is intentionally left unbuilt:
Relevant acceptance criteria and Definition of Done:
Primary outcome signal:
Guardrail signals:
Review timing and evidence limits:
Next decision if positive / unclear / negative:
~~~

**Self-check:** if removing a secondary feature still lets you gather evidence on the hypothesis, consider deferring that feature. Conversely, if you cannot observe what the hypothesis predicts, the test scope may be **too small or measuring the wrong audience**.

## 16. Summary

Finding the **smallest product slice to validate an assumption** is a core skill of Agile development driven by early feedback and incremental value delivery.

Remember the sequence:

1. **Start from user problems and value**, not a list of technologies or features.
2. **List assumptions** and pick the one that is both uncertain and costly if wrong.
3. **Write a testable hypothesis**, stating target behavior and evidence limits.
4. **Pick the minimal test capable of answering**; interviews or prototypes where suitable, working vertical slices when real behavior must be observed.
5. **Protect quality and trust**: DoD, privacy, transparency, and error handling are never skipped for small tests.
6. **Read data in context**, comparing outcomes against outputs and checking side effects.
7. **Make a fresh decision** from what was learned: scale, test the next assumption, pivot, or stop.

Scrum helps inspect Increments on a cadence, Kanban exposes flow from idea to evidence, and XP enables safe code changes. No method replaces the central question:

> **"What is the most important thing we do not yet know, and what is the smallest slice sufficient to make our next decision responsibly?"**

### References and Further Reading

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Principles](https://agilemanifesto.org/principles.html): delivering value early, welcoming change, and adapting through feedback.
- [The Scrum Guide](https://scrumguides.org/scrum-guide.html): Product Goal, Product Backlog, Increment, Definition of Done, inspection and adaptation.
- [The Lean Startup — Eric Ries](https://theleanstartup.com/): hypothesis-driven testing, validated learning, and the MVP concept.
- [The Kanban Guide](https://kanbanguides.org/): workflow management and metrics supporting predictability.
- [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/): engineering practices supporting small changes and rapid feedback.
