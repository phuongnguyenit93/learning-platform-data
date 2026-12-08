# Linking Vision, Product Goal, and Short-Term Work

In an Agile project, teams typically work in short cycles: refining user stories, selecting backlog items, building, testing, and delivering working software. However, **completing many items does not guarantee getting closer to what the product needs to achieve**. Without seeing the link between current work and desired value, a team easily turns into a "feature factory": shipping steadily yet struggling to explain why a feature was worth building.

To avoid this trap, everyone involved in development must connect decision levels:

1. **Product vision:** What meaningful change does the product exist to create, and for whom?
2. **Product Goal:** What is the next major outcome the team should strive toward?
3. **Strategy and Product Backlog:** Which problems, hypotheses, and opportunities are prioritized to achieve that goal?
4. **Short-term goals and work:** In the next Sprint or period, what capability will the team create to move closer to the goal?
5. **Increment and feedback:** Does the completed product piece meet quality standards, enable validation, and clarify the next step?

This lesson belongs to the **Product and Value** chapter of the **AGILE_DEVELOPMENT** module. We connect Agile concepts, user stories, the Product Backlog, Scrum, Kanban, and workflow metrics into a planning approach capable of **inspection and adaptation**, rather than turning long-term goals into a static to-do list.

## 1. Why Connect Goal Layers?

Consider two situations for a medical appointment booking app:

- **Scenario A:** The team finishes three new screens, one API, and eight user stories within a month. The report reads "100% of planned work completed." Yet patients still keep calling to ask about open slots and do not trust that their appointments are confirmed.
- **Scenario B:** The team delivers fewer features, yet test users can find suitable slots, book, and receive clear confirmation on their own. The team measures task completion rate, drop-off steps, and double-booking errors; the findings tell them where to invest next.

Both teams produced **outputs**. Scenario B also established a basis for evaluating **outcomes**: whether users can accomplish what they need and whether behavior moves toward the product goal.

| Concept | Question | Example in the booking app |
| --- | --- | --- |
| **Activity** | What did the team spend effort doing? | Analyzing booking flow, coding, testing |
| **Output** | What was built or delivered? | Slot-picker page, reservation API, confirmation notification |
| **Outcome** | What changed in user behavior or capability? | More people self-book successfully, fewer calls needed |
| **Impact** | How do outcomes contribute to broader organizational or community goals? | Less coordination overhead, better access to care |

A good outcome often requires **several supporting outputs**; meanwhile, an output may fail to produce the assumed outcome. Linking goals is therefore a **hypothesis relationship to verify**, not a promise that finishing a feature list automatically yields value.

## 2. Product Vision: A Steady Direction Amid Change

The **product vision** expresses the future state the product aims to help create. It should be clear enough to guide tough choices, concise enough for team members to restate in their own words, and durable enough not to change simply because one Sprint hit turbulence.

A helpful vision usually answers:

- **Beneficiaries:** Who are the primary users or customers?
- **Problem:** What significant difficulty exists?
- **Desired change:** What will become easier, safer, or more valuable?
- **Differentiation and boundaries:** Which situations does the product choose to serve, and what is currently out of focus?

Hypothetical vision example:

> Help people seeking medical care find and book suitable appointments clearly and reliably, without needing multiple confirmation phone calls.

This statement states **the destination and whom it serves**, without prescribing a mobile app, chatbot, or specific architecture. The team retains room to pick solutions supported by evidence.

### Vision Is Not a Feature List

| Statement | Assessment |
| --- | --- |
| "Build an AI chatbot, voice booking, and add five screens" | A list of solutions; states no user outcome |
| "Become the #1 booking app" | Too broad; unclear target users and distinct value |
| "Patients independently select and confirm reliable appointments in a few steps" | Identifies audience, capability, and value the team can steer toward |

Vision should rest on understanding needs and context; it should not be treated as immutable dogma. When evidence shows the team is solving the wrong problem, those accountable for strategy can revisit the vision. Still, **never change the vision merely to justify every incoming request**.

## 3. Product Goal: Turning Vision into a Concrete Target to Pursue

In the **Scrum Guide 2020**, the **Product Goal** describes a future state of the product that serves as a long-term objective for the Scrum Team to plan against. The Product Goal is the **commitment associated with the Product Backlog**. The Scrum Team must fulfill or abandon one Product Goal before taking on the next. A product vision can help orient the team, but it is **not a mandatory artifact prescribed by the Scrum Guide**.

A Product Goal should clearly answer: **"If over the next few months we make major progress in only one product direction, what is it?"**

A practical phrasing:

> For **[user group and context]**, the product must reach **[value-creating state or capability]** in order to **[solve problem]**; the team will assess progress via **[appropriate signals]**.

**Example Product Goal** for the booking system:

> Patients at pilot clinics can independently find available time slots, book, and receive reliable appointment confirmations without calling staff.

This goal is concrete enough to guide prioritization. For instance, changing homepage color schemes may be less urgent than preventing double bookings or clearly explaining confirmation status.

### Distinguishing Target State from Success Metrics

The Product Goal states the **target state to achieve**. Metrics help evaluate progress, yet a single number should not be confused with the entire purpose of the product.

For example, the team might propose **hypothetical measurement targets for a pilot program**:

| Signal | Sample interpretation |
| --- | --- |
| Self-booking success rate | User-initiated booking sessions resulting in valid confirmation / sessions starting the booking flow as defined |
| Time to confirmation | Duration from user submission to seeing an effective confirmation status |
| Confirmation support inquiries | Inquiries in that category per 100 valid bookings |
| Guardrail metrics | Double-booking rate, reservation errors, schedule data incidents, complaint levels |

If the team says "raise self-booking rate from 42% to 55%," both **42% and 55% are illustrative figures only** for this lesson: in practice, measure the baseline, define the sample and observation window, and evaluate reliability before locking targets. Increasing booking rate by hiding confirmation errors or causing double bookings **fails the value goal**.

### One Product Goal, Many Ways to Reach It

Multiple hypotheses may support one Product Goal:

- Users drop off because open slots are hard to find.
- Users cannot tell whether their booking succeeded.
- Guests must register accounts too early and leave.
- Out-of-sync schedule data causes repeated confirmation failures.

These are **possibilities to test**, not a guaranteed list of features to build. When one hypothesis is refuted, the team changes approach while still keeping the Product Goal.

## 4. From Vision to Sprint: A Verifiable Link Chain

The relationship across levels can be pictured as follows:

~~~mermaid
flowchart TD
    A["Product vision: why and for whom?"] --> B["Product Goal: next value state"]
    B --> C["Product Backlog: opportunities, hypotheses, ordered items"]
    C --> D["Sprint Goal or short-term goal: meaningful step forward"]
    D --> E["Selected backlog items and action plan"]
    E --> F["Increment meeting Definition of Done"]
    F --> G["User, software, operational feedback"]
    G --> H["Inspect progress and adapt"]
    H --> C
    H -. "Major evidence shifts direction" .-> B
    H -. "Strategic context shifts" .-> A
~~~

Every downward arrow asks **"Why is this work worth doing?"** Every upward feedback arrow asks **"Does what we just learned change priorities or goals?"**

| Decision layer | Typical horizon | Key collaborators | Check question |
| --- | --- | --- | --- |
| Vision | Long-term, revisited when major context shifts | Product leadership and stakeholders | Is the product solving the right problem for the right people? |
| Product Goal | Longer than one Sprint; until achieved or abandoned | Product Owner accountable for value, whole Scrum Team contributes | What product state are we trying to reach? |
| Product Backlog | Updated continuously | Product Owner accountable for content and order; Developers help refine | What is the most valuable thing to examine next? |
| Sprint Goal | Within one Sprint | Whole Scrum Team collaborates to craft it in Sprint Planning | What Increment or capability makes this Sprint worthwhile? |
| Daily plan and tasks | Hours, days, weeks | Developers self-manage execution | What needs doing today to meet the Sprint Goal? |
| Validation | Continuously and when suitable data arrives | Product, users, engineering, operations | Does new evidence confirm our direction? |

The horizons in the table are **relative**, not rigid rules. Agile does not require a Product Goal to finish in a fixed number of Sprints or every Product Backlog Item to be written as a user story.

## 5. Product Backlog: Bridge Between Goals and Investment Choices

The **Product Backlog** is an ordered, emergent list of what is needed to improve the product. In Scrum, the Product Owner is accountable for effective Product Backlog management; stakeholders and Developers contribute information for decisions.

The backlog can contain features, bug fixes, usability improvements, security work, system stability, research, and other work types. What matters is **knowing why an item needs to be done**, which goal it affects, and the current level of certainty.

### Write Items Around Problems or Desired Outcomes

Suppose the team uncovers the problem "patients do not know whether their booking is confirmed." It can be expressed as:

**User story:**

> As a patient who just submitted a booking request, I want to know whether my request is processing, confirmed, or cannot be confirmed, so that I do not have to call or submit duplicate bookings.

**Illustrative acceptance criteria:**

1. While the request is pending, the screen shows *confirming* status and how to check back.
2. When the system receives a valid confirmation, it displays the booking code, time, and clinic location.
3. If the slot cannot be held, the screen notifies clearly and lets the user pick another time.
4. Never display *confirmed* before the system has confirmed evidence.
5. Network errors or slow responses are handled clearly to avoid encouraging duplicate submissions.

A user story describes **user and value**; acceptance criteria clarify **expected item behavior**. Neither replaces the **Definition of Done**, which is the shared quality standard for an Increment to be considered complete.

### Prioritize by Value and Unknowns

The Product Owner can weigh several dimensions:

| Lens | Questions guiding order |
| --- | --- |
| User value | How big a problem does this solve? How many people are affected? |
| Contribution to Product Goal | Does this help reach the desired product state? |
| Uncertainty and learning | Which critical assumption lacks evidence? Is there a cheaper test? |
| Technical / operational risk | If delayed, what are the quality, safety, or stability consequences? |
| Cost and complexity | What are the estimated effort, dependencies, and operating costs? |
| Timing | Are there time constraints, policies, or business windows? |

An item **can be prioritized because it reduces risk or enables valuable work**, even if users see no direct UI change. For example, fixing schedule locking to avoid double-booking two patients into one slot directly supports the goal "reliable self-booking." Avoid filling the backlog exclusively with UI features.

### Do Not Turn the Roadmap into a Promise of a Feature List

A **product roadmap** can communicate value themes, goals, hypotheses, and expected review points. It helps stakeholders understand investment direction without treating every item as unchangeable.

Example outcome-oriented roadmap:

| Intended phase | Focus question | Possible experimental directions |
| --- | --- | --- |
| First | Can patients find suitable times? | Display open slots, run usability tests |
| Next | Are booking requests confirmed reliably? | Verify schedule sync, confirmation states |
| After evidence is gathered | Can we cut steps and support load safely? | Streamline flow, notifications, self-service |

A roadmap communicates direction; the Product Backlog is the continuously refined source of work. When new data arrives, the team should update approaches and order to keep pursuing value.

## 6. Sprint Goal: A Meaningful Short-Term Step

In Scrum, the **Sprint Goal** is the **single objective for the Sprint** and the **commitment associated with the Sprint Backlog**. Crafted during Sprint Planning, the Sprint Goal creates coherence and flexibility for Developers to adjust their plan during execution.

A good Sprint Goal expresses the **shared outcome the team aims to create in the Sprint**. It should not merely copy a list of backlog items, story point targets, or individual tasks.

| Wording | Problem / Value |
| --- | --- |
| "Complete stories #21, #22, #23, and #24" | Only lists tasks; hard to make trade-offs when something changes |
| "Complete 30 story points" | Measures work volume, indicates no value |
| "Enable first-time patients to pick open slots and receive clear confirmation at pilot clinics" | Expresses a valuable capability and keeps the team focused |
| "Improve user experience" | Too broad, hard to tell whether achieved |

### What Does the Sprint Backlog Contain?

Per the Scrum Guide, the **Sprint Backlog** consists of the **Sprint Goal (why)**, the set of Product Backlog Items selected (**what**), and an actionable plan for delivering the Increment (**how**). Developers can adapt work and plans as they learn more; when scope changes, they negotiate with the Product Owner **without affecting the Sprint Goal**.

To reach the Sprint Goal in the example, the team might select:

| Selected Product Backlog Item | Why needed for Sprint Goal? | Example short-term tasks |
| --- | --- | --- |
| Patients view open time slots | Enables self-selection of suitable times | Clarify availability rules, build API & UI, test |
| Conflict-safe booking confirmation | Booked appointments must be reliable | Check concurrency, handle slot holds and confirmations |
| Display confirmation status | Users understand request outcome | Craft messaging, integrate status states, test flows |
| Measure booking funnel steps | Produces feedback data for next decisions | Define events, verify tracking, inspect pilot signals |

If Developers find a task is unnecessary for the Sprint Goal, they can propose adjusting the plan. If double-booking risk proves worse than expected, they may focus on resolving that risk first while discussing goal impacts.

**Note:** A Sprint does not have to end with a release to all users. However, the team must work toward a **valuable, usable Increment meeting the Definition of Done**; to validate real-world value, plan how changes reach an appropriate environment and audience.

## 7. Keeping Alignment in Daily Work

Alignment does not happen only in planning meetings. It appears in small daily choices: which bug to fix first, whether to add a new condition, whom to invite to clarify business rules, and when work is complete enough to review.

### Three Questions Before Starting a Piece of Work

1. **Why?** How does this work serve the Sprint Goal or Product Goal?
2. **What?** What observable behavior proves it is built and meets required quality?
3. **What to learn?** Once finished, what can the team verify via tests, user experience, or operational data?

For example, "write schedule status API" is an activity; "patients see trustworthy booking request status" is the desired capability. The API should be tested against that behavior, not merely for returning HTTP 200.

### Keep a Lightweight Alignment Record

A backlog item does not need a lengthy strategy doc, yet a brief note helps:

~~~text
Product Goal:
  Patients at pilot clinics self-book and receive reliable confirmations.

Sprint Goal:
  First-time patients can pick a slot and clearly know booking outcome.

Backlog item:
  Clearly display confirming / confirmed / failed states.

Assumption:
  Lack of clear status causes users to submit duplicate requests.

Evidence to gather:
  Users correctly identify status; duplicate booking count;
  errors and status update latency.

Post-validation decision:
  Continue expanding, refine wording, or fix confirmation mechanism.
~~~

This captures **decision traceability**, not a mandatory schema for every tool. Use links to the Product Goal or Sprint Goal and acceptance criteria where your backlog tool supports them.

### Daily Scrum and Day-to-Day Collaboration

In Scrum, the **Daily Scrum** is a 15-minute event for Developers to inspect progress toward the Sprint Goal and adapt the Sprint Backlog as necessary. The core question is not "how many hours did everyone work yesterday?" but "what needs to change in our plan to achieve the Sprint Goal?"

Outside Daily Scrum, the team should clarify business uncertainties, coordinate testing, and discuss risks promptly. Asking early and sharing evidence shortens wait times better than a long status meeting.

## 8. From Increment to Feedback: Measuring Product Progress

In Scrum, an **Increment** is a concrete stepping stone toward the Product Goal. Each Increment must **meet the Definition of Done**; an Increment created during a Sprint may be delivered to stakeholders prior to Sprint Review if appropriate. **Definition of Done is the commitment associated with the Increment.**

The three commitments in Scrum relate as follows:

| Artifact | Commitment | Focus |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Long-term product target |
| **Sprint Backlog** | **Sprint Goal** | Shared Sprint purpose |
| **Increment** | **Definition of Done** | Transparent quality and completeness |

**Sprint Review** lets the Scrum Team and stakeholders inspect Sprint outcomes, discuss changes in the environment, and decide future adaptations. It is a learning opportunity, **not a mandatory gate blocking an Increment from release**.

### Validating Outcomes Differs from Accepting Outputs

For a booking screen:

- **Functionally correct:** Tests show the system displays available slots according to agreed rules.
- **Meets Definition of Done:** Required quality and integration standards are satisfied.
- **Usable:** Test users can complete the task with acceptable difficulty.
- **Creates outcomes:** Real data shows more people self-book successfully in the observed group.

These four statements **do not follow automatically from one another**. A thoroughly tested interface can still confuse patients. A pilot with positive signals still needs checks on user mix, volume, and operational risks before scaling.

### Measure True Outcomes Instead of Volume Alone

| Metric | Answers | Limitations |
| --- | --- | --- |
| Number of completed stories or features | What outputs did the team produce? | Does not directly prove value |
| Velocity / story points | Supports internal estimation and forecasting when used | Should not compare teams or substitute for outcomes |
| Lead time / cycle time | How long does work take to flow? | Faster flow does not guarantee solving the right problem |
| Self-booking success rate | Are users achieving self-service goals? | Requires consistent sample and metric definitions |
| Confirmation errors, double bookings | Are quality and reliability protected? | Must inspect rare edge cases and severity |
| Support contacts per booking | How is assistance demand changing? | Can be affected by support channels and logging practices |

Measuring **primary outcomes** alongside **guardrail metrics** prevents skewed optimization. For example, self-booking rate might jump by removing confirmation steps while errors spike; such trade-offs must stay visible.

## 9. End-to-End Example Across Three Hypothetical Sprints

The figures and milestones below **illustrate thinking patterns only**, not real survey data or a prescribed Scrum schedule.

### Initial Context

A clinic has a website, yet most appointments are still confirmed by phone. In a hypothetical baseline observation, **42%** of started online bookings ended in valid self-service confirmations. The Product Goal is enabling patients at the pilot clinic to self-book and receive reliable confirmations.

The team sets an **illustrative stretch threshold of 55%** for the upcoming learning phase while requiring zero increase in double-booking incidents. The Product Goal remains about the target state; metrics quantify progress and should be revisited as more data arrives.

| Sprint | Priority hypothesis | Illustrative Sprint Goal | Increment / validation |
| --- | --- | --- | --- |
| **1** | Users drop off because they cannot tell which slots are free | Patients can view and choose suitable available time slots | Slot-picker slice, availability rule tests, task observation on trial build |
| **2** | Users do not trust their request is confirmed | Patients can submit requests and receive accurate confirmation status | Confirmation handling, double-booking prevention, status UI, error-case tests |
| **3** | Unnecessary input steps drive abandonment | First-time patients complete booking with fewer steps while retaining required info | Streamlined measured flow, limited test, monitor completion and errors |

After Sprint 1, the team discovers users can pick slots, yet some slots cannot actually be booked due to sync lag. Instead of rushing into every planned feature, the Product Owner can **prioritize schedule data reliability** in the backlog. That reflects learning and serves the Product Goal better than blindly sticking to the original roadmap.

After Sprint 2, once the system confirms reliably and users understand status, the team has grounds to test Sprint 3's hypothesis. If confirmation errors remain high, they fix reliability before raising traffic.

### Interpret Numbers Cautiously

Suppose self-booking success rises from 42% to 49% in a pilot group. That may be a **signal of progress**, yet it does not automatically prove the changes caused the 7-percentage-point gain. Check sample size, tracking consistency, traffic source shifts, days of week, visit types, and concurrent changes.

Where feasible, use a control group or suitable measurement design to strengthen causal inference. Even without definitive causal proof, the team can **record confidence levels and design the next check**.

### Looking Back at the Alignment Spine After Sprints

~~~text
VISION
  Clear, reliable appointment booking with minimal phone dependence
        ↓
PRODUCT GOAL
  Pilot clinic patients self-book and receive trustworthy confirmations
        ↓
PRIORITIZED BACKLOG PROBLEMS
  Unknown open slots → missing confirmation → excessive steps
        ↓
SPRINT GOAL
  Each Sprint creates a verifiable product step forward
        ↓
BACKLOG ITEMS + PLAN
  Business rules, UI, concurrency handling, testing, instrumentation
        ↓
INCREMENT + EVIDENCE
  Usable slice, meeting DoD, verified by users and system
        ↺
  Adapt Product Backlog and short-term plan
~~~

The ultimate goal is not "finishing three Sprints," but **reducing uncertainty about how the product creates value** and having a better Increment after each cycle.

## 10. Connecting Goals When Using Kanban or Without Sprints

Not every Agile team operates with Scrum. A product support team facing continuous demand may use **Kanban** without Scrum's Sprint Goals. Even so, the team still needs a **product target or service goal** to decide what to work on first.

For example, the team may align on a **four-week short-term goal**: reduce patient phone calls caused by unconfirmed appointments. They manage work by flow:

~~~text
Idea / Problem → To Clarify → Ready → In Progress → Testing → Delivered → Observing
                                         ↑               |
                                         └── Blocked / Feedback ──┘
~~~

In Kanban, **visualizing flow**, **limiting WIP**, and **making policies explicit** expose waiting. For instance, if many items pile up in "To Clarify" waiting for business decisions, cutting wait time delivers value earlier than asking engineers to code faster.

Guiding questions remain unchanged:

1. Which product goal or service goal does this item serve?
2. Can we deliver partially to get feedback sooner?
3. What do flow metrics and outcome metrics say?
4. Which item should be pulled next based on value, risk, and current capacity?

Do not call every short-term target a "Sprint Goal" if the team does not run Scrum Sprints. Clear terminology prevents confusion across methods.

## 11. Managing Change Without Losing Direction

Agile accepts that understanding shifts after every feedback loop. **Keeping direction does not mean keeping the same solution.**

### When Backlog Items Change

If an experiment shows patients do not struggle with form fields, the team can drop plans to rebuild the registration form and shift effort toward improving booking confirmation. The Product Goal does not need to change because the value problem remains reliable self-booking.

### When Urgent Work Arises During a Sprint

Suppose a serious double-booking defect appears. The team must assess and handle it according to risk severity; in Scrum, Developers work with the Product Owner to negotiate Sprint Backlog scope, protecting the Sprint Goal whenever feasible. If the Sprint Goal becomes obsolete, **only the Product Owner has the authority to cancel the Sprint**.

Never pretend a safety or security issue is unimportant just because it "isn't in the Sprint Goal." Such risks can directly destroy the product's ability to create value.

### When the Product Goal Is No Longer Appropriate

If evidence shows target patients rarely book online due to barriers outside the software, or clinic strategy changes fundamentally, the team must evaluate whether to **continue, adjust, or abandon the Product Goal**. This decision should be discussed transparently with product owners and stakeholders rather than quietly swapping backlog items.

### When Multiple Teams Develop One Product

Avoid situations where each team optimizes local KPIs at the expense of shared outcomes. A shared Product Goal and transparent outcome targets help teams align priorities, coordinate dependencies, and preserve integration quality. When multiple Scrum Teams work on one product, the Scrum Guide states they share **one Product Goal, one Product Backlog, and one Product Owner**.

## 12. Anti-Patterns That Break the Value Chain

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| "Vision" is just marketing fluff | Team cannot use it to make trade-offs | State users, problem, and desired change clearly |
| Product Goal is a feature list | Hard to pivot approach when new evidence arrives | Express target product state / value |
| Every backlog item is "highest priority" | Multitasking, half-done work, long feedback loops | Order clearly and limit work in progress |
| Sprint Goal is a sum of tickets | When one ticket shifts, the shared goal collapses | Write Sprint Goals around meaningful capabilities or outcomes |
| Reporting story points as value created | Incentivizes doing more work instead of solving problems | Track outcomes and quality metrics |
| Accepting features only when the whole project ends | Flawed assumptions discovered too late | Deliver usable slices and validate early |
| Changing goals after every minor comment | Team lacks direction and systematic learning | Check evidence quality; hold goals steady long enough to test |
| Ignoring tech debt, data errors, security | Outcomes look good briefly while reliability erodes | Treat risk reduction as a contribution to value and shippability |
| Good direction but builders lack the "why" | Work fragments across silos and drifts off goal | Link Product Goal, Sprint Goal, backlog items, and evidence proportionately |
| Review is only showing finished screens | No new learning, backlog never adapts | Inspect Increment with stakeholders, discuss outcomes and next decisions |

## 13. Practice: Connect a Product Goal to Two Weeks of Work

**Scenario:** An online learning platform sees many learners enroll in courses yet fail to complete the first lesson. The team wants to increase the likelihood that learners genuinely start studying in their first week.

### Step 1 — Build the Goal Chain

Fill in the template:

~~~text
Vision:
  [Who is helped, in what way, to create what value?]

Product Goal:
  [Next key product state to reach]

Outcome metric:
  [Behavior definition, sample, observation window]

Guardrail metrics:
  [Quality, safety, satisfaction, or risks that must not rise]

Priority hypothesis:
  [What is believed to block users from achieving the result?]

Sprint Goal / short-term goal:
  [Meaningful, verifiable step in the next cycle]

Backlog items:
  [Usable slices or small experiments]

Evidence and decision:
  [What to observe? When? Who decides next steps?]
~~~

### Step 2 — Reference Solution

| Component | Illustrative solution |
| --- | --- |
| Vision | New learners can begin a fitting learning journey without feeling overwhelmed |
| Product Goal | Newly enrolled learners can easily start and finish their first lesson |
| Primary outcome | Percentage of new learners completing the first lesson within 7 days of enrollment |
| Guardrail metrics | Content load error rate, reports of unsuitable lesson difficulty, progress-saving incidents |
| Hypothesis | Learners do not know where to start right after enrolling |
| Illustrative Sprint Goal | New learners can enter a suitable first lesson and see saved progress upon completion |
| Backlog items | Starter lesson prompt, entry flow, save completion status, status tests, completion event tracking |
| Validation | Usability test, progress-saving failure tests, monitor start and completion rates by cohort |

In the next cycle, if data shows learners find the lesson yet quit because it is too long, the team can prioritize splitting lessons or adjusting content instead of expanding the recommendation UI. **Changing solutions based on evidence keeps the Product Goal intact.**

### Step 3 — Check Traceability

Ask yourself:

1. Does an item "replace all dashboard icons" serve the Product Goal? What evidence is needed before prioritizing it?
2. If lesson start rate rises while completion rate stays flat, which hypothesis should be revisited?
3. If testing shows progress saving frequently fails, should fixing it take precedence over releasing new features?
4. Does the Sprint Goal stay valid if the team adjusts how the starter lesson is suggested mid-Sprint?
5. If after several validation cycles the Product Goal appears misaligned with real needs, who should join the decision to change it?

### Planning Session Checklist

- [ ] Participants can articulate the **vision and target users** in concrete terms.
- [ ] Product Goal describes a **value state** rather than listing features.
- [ ] Backlog is **ordered** by value, risk, uncertainty, and feasibility.
- [ ] Short-term goal represents a **meaningful step** toward the Product Goal.
- [ ] Selected items have enough detail and **clear acceptance criteria** to begin.
- [ ] Team agrees on **Definition of Done** and quality assurance practices.
- [ ] Plan exists to **gather feedback and measure outcomes** after delivery.
- [ ] Learnings have an **explicit owner responsible for feeding them back into the backlog**.

## 14. Review Questions and Discussion Prompts

1. Why can completing an entire feature plan still fail to achieve the product goal?
2. What are the differences among product vision, Product Goal, and Sprint Goal?
3. In Scrum, which artifact is the Product Goal tied to? Which artifact is the Sprint Goal tied to? Which artifact is the Definition of Done tied to?
4. When should technical work invisible to users still be prioritized to create value?
5. Why is "complete 30 story points" not a good Sprint Goal?
6. If an experiment refutes the top hypothesis in the Product Backlog, what should the team keep and what should it change?
7. Is an Increment meeting Definition of Done enough to prove the Product Goal has been achieved?
8. When an urgent bug must enter a Sprint, how should the Scrum Team clarify trade-offs and responsibilities?
9. How can a Kanban team without Sprint Goals keep daily work aligned with value goals?
10. Which metrics help distinguish "steady delivery" from "users actually benefiting"?

**Takeaway:** **Vision** defines *why the product exists and for whom*; **Product Goal** defines *the next value state to pursue*; **Product Backlog** helps choose *what is worth doing next*; **Sprint Goal or short-term goals** keep the team focused on *a meaningful step forward*; **Increments and feedback** reveal *which assumptions held and how to adapt*. This alignment gives Agile both long-term direction and the flexibility to learn and adjust after every delivered piece of product.
