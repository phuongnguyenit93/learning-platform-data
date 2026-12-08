# Identifying Value from the User's Perspective

An online learning platform development team was asked to add a **learning progress dashboard with 12 charts**. After three Sprints, all charts were built, the interface looked great, and every user story was marked Done. Yet learners still spent several minutes finding the lesson they had paused each time they returned to a course. In interviews, they said: "I don't need to see that many statistics. I just want to reopen and continue learning right away."

The team delivered the exact list of requested features, yet **did not necessarily create the value users actually needed**.

**Lean** thinking begins with identifying what **value** means from the **value recipient's perspective**, and then examining all activities that produce that value. In software development, a feature, design, or line of code does not have value just because the team spent great effort creating it. Value emerges when the product helps a person or group **accomplish an important goal, reduce an obstacle, lower risk, or achieve a desirable outcome** under appropriate conditions.

This lesson belongs to the **Lean** chapter of the **AGILE_DEVELOPMENT** module. Its content connects value identification with adaptive product development: understanding needs, writing user stories, prioritizing backlogs, delivering software incrementally with Scrum or Kanban, applying XP engineering practices, receiving early feedback, and measuring work flow for continuous improvement.

## 1. Learning objectives

After this lesson, you can:

- Explain why **value in Lean must be viewed from the value recipient's perspective**, rather than solely from internal activities or output volume.
- Distinguish **end users, buyers, payers, decision-makers, and indirectly affected people**.
- Identify user **goals, context, pain points, gains, and constraints** through observation and interviews.
- Distinguish **delivered features (*output*)**, **usage results (*outcome*)**, and **broader effects (*impact*)**.
- Express a **testable value hypothesis** and select metrics suited to the problem.
- Connect **user value** with the **value stream**, waste, and quality assurance activities.
- Use real needs to improve **user stories, backlogs, product slicing choices, and prioritization decisions**.
- Avoid common mistakes such as asking users "which feature do you like?" and treating that opinion as solid proof, chasing click counts, or optimizing only short-term conversion rates.
- Practice analyzing two product scenarios and building a feasible value-discovery and validation plan.

## 2. Lean starts with value, not with solutions

### 2.1. What is "value" in Lean?

In the **Lean Thinking** approach of James P. Womack and Daniel T. Jones, the opening step is **specifying value from the end customer's perspective** for a specific product or service in a concrete context. From the identified value, the organization then proceeds to examine the value stream, create flow, operate on pull demand, and pursue continuous improvement.

Five ideas commonly presented in Lean Thinking:

1. **Specify Value:** what result does the value recipient actually need?
2. **Identify the Value Stream:** which steps contribute to creating that result and which steps cause waste?
3. **Create Flow:** reduce waiting, handoffs, and bottlenecks.
4. **Establish Pull:** work in alignment with real demand and system capacity, avoiding overproducing ahead of time.
5. **Pursue Perfection:** observe results, learn, and keep reducing waste.

In software, "end customer" needs careful interpretation: **the direct user may differ from the buyer or payer**. Therefore, the core question should be: **Who is trying to do what, why does that outcome matter to them, and does the product actually help them?**

### 2.2. Example: users want to be faster, not have more screens

A stakeholder requests:

> "We need to build a dashboard with 12 charts for store managers."

The team can ask different questions:

- What **decisions** does the manager have to make each morning?
- What facts do they use when deciding to reorder stock?
- What causes them to lose time or make wrong decisions?
- Is there a small piece of information that must **be seen immediately**?
- Would a list of "5 items about to run out" help more than 12 charts?
- How will we know reordering decisions are being made faster and more accurately?

Suppose after observation, the main problem is that **managers do not know which items risk running out within the next 48 hours**. A reliable alert list showing current stock and lead time to restock may create value earlier than a large dashboard.

This does not claim dashboards are always useless. It shows that **a solution must be evaluated by the job to be done and the outcome required**, rather than treating the initial request as sufficient proof of value.

### 2.3. Value depends on context

The same functionality can carry different value:

| Context | What the user values | Potentially useful solution |
| --- | --- | --- |
| Learner returning to an in-progress lesson | Resume quickly, keep position, accurate access rights | Clear "Continue learning" button and reliable progress saving |
| Customer support agent handling an urgent ticket | Find accurate enough information to answer right away | Search by ticket ID and contact history |
| Buyer at the checkout step | Know the exact total and delivery address before confirming | Timely updated total, easy-to-verify address |
| System administrator during an incident | Pinpoint the failing service and cut recovery time | Contextual alerts, linked logs, and safe rollback actions |
| User with visual impairment | Complete tasks independently without UI barriers | Keyboard navigation flow, clear labels, assistive technology support |

A single universal value ranking cannot be drawn for all users and all situations. **Identifying the right group of people, usage moment, and real conditions** is a prerequisite for identifying value.

## 3. Users, customers, and stakeholders are not always the same

### 3.1. Roles that frequently differ

In a B2B product or multi-sided platform, the payer, contract signer, and daily user often do not overlap.

| Role | What do they care about? | Example with a learning platform |
| --- | --- | --- |
| **End user** | Complete tasks with minimal friction, reliably | Learner finds lessons, continues learning, does exercises |
| **Buyer/customer** | Is the solution worth paying for and does it deliver results? | Enterprise buying an employee training package |
| **Payer** | Cost, payment terms, and budget control | The enterprise's finance department |
| **Decision-maker** | Risk, outcomes, strategy, and fit | Training director selecting a vendor |
| **Administrator/operator** | Configurability, monitoring, support, and recovery | Admin managing learner accounts |
| **Indirectly affected party** | Privacy, fairness, added burden, or side benefits | People whose learning progress is reported, support staff |

In Lean thinking, **starting from the user** does not mean **ignoring the payer and business constraints**. A solution that only pleases learners while leaking data, incurring unsustainable costs, or preventing the school from operating is not yet a good value-creating system.

### 3.2. Whose value is being optimized?

For example, a company wants a feature to **auto-enroll employees into mandatory courses**:

- HR needs completion count reports.
- Employees taking the course need to understand the content and complete it in reasonable time.
- Administrators need access control.
- The company needs to meet training obligations and protect data.

If only optimizing "number of enrolled accounts," the system might make reports look good without increasing **the ability to learn or complete the course**. It is necessary to identify **value across multiple relevant groups**, handle trade-offs transparently, and not project one role's benefit onto all roles.

### 3.3. Users are not a homogeneous group

Segmentation should be based on **context and behaviors affecting the problem**, for instance:

- First-time learners differ from returning learners.
- Mobile learners on spotty networks differ from desktop learners on stable networks.
- Keyboard/assistive-tech users differ from mouse users.
- A learner with one active course differs from one taking many courses.
- Self-paying individual learners differ from employees in a corporate program.

Behaviors should not be assumed solely from age, gender, or personal traits. **Segmentation must help understand needs and ensure fair access**, not create stereotypes.

## 4. Distinguishing jobs to be done, pains, and expected gains

### 4.1. Users want outcomes, not necessarily the proposed solution

The *Jobs to Be Done (JTBD)* approach asks: **In a specific situation, what "job" is a person trying to get done and what progress do they desire?**

Example:

> "When I return to my course after a busy day, I want to find the exact spot where I stopped without having to remember the lesson name, so I can start learning right away in my short spare time."

The "job" here is not just "click the Continue button." It includes:

- **Context:** returning after an interruption.
- **Goal:** resuming the exact content.
- **Obstacle:** having to relocate position, risking opening the wrong lesson.
- **Expected outcome:** starting to learn quickly and confidently.
- **Constraints:** valid access permissions, no lost progress, working on the appropriate device.

At this point the team can consider a Continue button, an "In Progress" list, an email link, or better search. **Which solution works best needs to be verified**, not decided by the JTBD template alone.

### 4.2. Distinguishing five elements

| Element | Question | Example |
| --- | --- | --- |
| **Context** | When and under what conditions? | Reopening a course at the end of the day on a phone |
| **Job to be done** | What is the user trying to do? | Resume from the most recent learning section |
| **Obstacle (*pain*)** | What slows down, causes errors, or raises risk? | Not remembering lesson name; course list too long |
| **Benefit (*gain*)** | What better state is worth reaching? | Start learning in seconds without fear of losing position |
| **Constraints** | What conditions must hold? | Cannot access revoked content; accurate progress |

If you only write "users want a progress-saving feature," the team has mixed **the proposed solution** with **the underlying need**.

### 4.3. Distinguishing what users say from what they do

In an interview, someone might say "I want more advanced charts," yet in practice they only check the "late orders" list each morning. Both pieces of information matter, yet differ in nature:

- **Statements of desire:** reveal the speaker's perception and language.
- **Observed behavior:** reveals how they currently get the job done in today's context.
- **Usage data:** shows the prevalence or frequency of a behavior if measured properly.
- **Results when trying a new solution:** show fit and side effects, though context still matters.

Do not conclude that users "don't know what they need." They **understand their own experience**, while the team is responsible for exploring the problem with them and evaluating viable solutions.

## 5. From feature idea to problem statement

An initial request is often a **solution proposal**:

> "We need to add daily learning reminder emails."

Before prioritizing, clarify:

1. **Who** is facing the problem?
2. **When** does the problem appear?
3. **What outcome** are they trying to reach?
4. What is the current **obstacle**?
5. Where does the **evidence** come from?
6. What is the **consequence** of not solving it?
7. What are the **limits** regarding privacy, consent, notifications, and accessibility?

A better problem statement:

> "A group of learners intend to study regularly but struggle to return after breaks because they forget which part they were on and lack a clear starting point. We need to verify which part of the returning experience causes the biggest friction before choosing a support mechanism."

This statement **does not lock in the email solution**. The team can test a Continue button, an "In Progress" section, a homepage prompt, or an opt-in reminder mechanism if evidence supports it.

### 5.1. Opportunity description template

```text
User/segment: [Who has the problem?]
Context: [When and where in the journey?]
Job to be done: [Desired outcome]
Current obstacle: [What is getting in the way]
Existing evidence: [Observation, interviews, product events, support]
Expected value: [What users will do better]
Open assumptions: [What is unverified]
Risks/constraints: [Security, data, accessibility, cost]
Next validation step: [Small experiment or observation]
```

This is a **conversation framework**, not a mandatory form for every Product Backlog Item. For small, clear items, a few lines may suffice; for high-risk changes, deeper research and validation are needed.

## 6. Discovering value by asking and observing

### 6.1. Interviews: ask about recent real cases

A value interview should encourage users to recount **what they actually did and real obstacles**.

Useful questions:

- "When was the last time you returned to an unfinished course?"
- "What did you do from opening the app until you started studying?"
- "Which step did you get stuck on? How did you work around it?"
- "What made you decide to stop or continue?"
- "When do you need to do this fastest?"
- "If that step failed, what happened next?"
- "Have you tried another way? Why didn't it fit?"
- "Could you show the actual workflow using non-sensitive data?"

Leading questions:

- "You'd like this new Continue button, right?"
- "If an AI reminded you to study, would you definitely study every day?"
- "Since this feature is so convenient, do you want it?"

Leading questions make answers reflect **a desire to please the interviewer or imagine the future**, which is insufficient as evidence of real behavior.

### 6.2. Observing users performing tasks

If feasible and with appropriate consent, observe a learner returning to a course:

1. Where do they open from: app, bookmark, or an email link?
2. Do they find the course name via filter or by scrolling the list?
3. When seeing many lessons, what cues do they rely on to choose?
4. How long does it take them to start again?
5. Do they give up, seek support, or pick the wrong lesson?
6. What do they say is hard, versus what does behavior show is hard?

Do not intervene too much so behavior does not become "following the researcher's instructions." If using screen recordings or logs, protect private data and disclose the purpose of collection.

### 6.3. Support feedback and workarounds

Support tickets, comments, search failures, or manual actions outside the product can reveal unmet value.

Examples:

- Learners emailing "cannot find my current lesson."
- Support agents manually looking up progress and sending back links.
- Administrators using spreadsheets to reconcile course results.
- Store managers screenshotting several reports and stitching them manually to know what to reorder.

Workarounds show that the job exists. **However, support ticket frequency does not fully reflect all users**: many who struggle never submit a ticket.

### 6.4. Product data analysis

Meaningful events can be tracked:

- Learner opens an in-progress course.
- Learner selects a lesson and starts studying.
- Learner returns after a gap.
- Learner tries to continue but hits an error.
- User edits address after system auto-selection.
- Manager completes a reorder decision after viewing a report.

Data must be carefully defined:

| Question | What must be defined |
| --- | --- |
| "Usage rate" | Who is eligible to use the feature? Is the denominator all users or only those who have studied? |
| "Task completion" | What do the start and end milestones mean? |
| "Execution time" | Are there intervals where users leave the screen, hit slow networks, or wait on background jobs? |
| "Errors" | Are errors logged from server, client, or user feedback? Are any errors missed? |
| "Value improvement" | Is there a baseline comparison, and did other conditions change at the same time? |

Event data can be huge yet still fail to answer **why**. Interviews and observation add context, while quantitative data helps assess scale.

### 6.5. Combining multiple sources of evidence

```mermaid
flowchart TD
    A["Question: What is the user trying to accomplish?"] --> B["Real-situation interviews"]
    A --> C["Task observation"]
    A --> D["Behavioral and error data"]
    A --> E["Support and stakeholder feedback"]
    B --> F["Synthesize problem, constraints, and assumptions"]
    C --> F
    D --> F
    E --> F
    F --> G["Value hypothesis and small test"]
    G --> H["Measure outcomes and side effects"]
    H --> I["Update backlog/solution"]
    I --> A
```

Not all four sources are needed for every change. **Choose an evidence level proportional to decision risk and cost**. For example, a reproduced authorization bug needs fixing immediately; you do not need dozens of interviews to prove it has value.

## 7. Journey mapping: value lies in the end-to-end experience

### 7.1. Users do not see the product by department structure

In a learning journey, learners do not care whether "the backend API is finished." They care about:

> "I open the app, find the course I was taking, resume the right lesson, understand the content, and don't lose progress."

A *user journey map* helps make this clear:

| Learner step | Goal | Possible obstacles | Evidence to look for |
| --- | --- | --- | --- |
| **Reopen app** | Return to learning activity | Forgot which course, home screen too cluttered | Observe navigation paths and where tasks start |
| **Find course** | Pick the right active course | Long list, unsuitable sorting | Search time, number of scrolls/searches |
| **Find lesson** | Resume exact stopping point | Unclear progress, similar lesson names | Mis-selection rate, time to find lesson |
| **Start studying** | Study content immediately | Slow load, access permission errors | Open success rate, waiting time, errors |
| **Record progress** | Not repeat completed parts | Wrong save, lost connection, sync conflict | Save errors, learner feedback |
| **Return next time** | Continue even more easily | Unclear starting point | Returning task completion rate and qualitative experience |

The table is a tool to **suggest what to verify**, not a conclusion that all problems exist in a product.

### 7.2. Finding the "moment of value"

In every journey, ask: **when does the user actually receive the result they need?**

For the "Continue" feature, it is not when the team merges code, not when the save API returns HTTP 200, and not when the user sees the button. Expected value occurs when **the learner returns and starts the right content faster, with confidence in their progress**.

This helps choose where to verify:

- Start measuring when the user returns to the course.
- End when they enter the right lesson and can study.
- Check failures or mis-selections.
- Maintain guardrails protecting access permissions and data.
- Observe whether learning actually continues better, rather than just counting clicks.

### 7.3. Value can mean removing a step

Lean often finds opportunities by **removing obstacles or unnecessary activities**, not necessarily adding features:

- Auto-fill information already authorized for use instead of making users re-enter it.
- Display a transparent total price instead of adding an explanation screen.
- Remove unnecessary double confirmations in a low-risk flow.
- Allow looking up a support ticket by ID instead of calling an agent.
- Cut waiting time when an action can be safely self-served.

**Simplification must protect mandatory requirements.** Do not remove transaction authentication, data consent, or authorization checks just because they add steps to the journey.

## 8. User value and value stream: two complementary perspectives

### 8.1. User journey differs from value stream

**User journey** shows the steps and feelings of the user when trying to achieve a result. **Value stream** looks at all organizational activities needed to create and deliver that value, including many internal steps users do not see.

Example with "Resume unfinished lesson":

```mermaid
flowchart LR
    A["Discover need"] --> B["Clarify behavior and risks"]
    B --> C["Slice work"]
    C --> D["Develop + test + integrate"]
    D --> E["Verify DoD"]
    E --> F["Deliver software to users"]
    F --> G["Observe results"]
    G --> A
```

Learners directly experience only **the software and the outcome**, yet internal steps affect the ability to deliver rightly and quickly. If an important idea spends weeks waiting for approval, the team can be very busy while users still receive no value.

### 8.2. Classifying activities in the value stream

A practical way to think:

| Activity type | Characteristics | Example |
| --- | --- | --- |
| **Directly value-adding** | Contributes to changing the experience or result the user needs | Making the resume-lesson flow work accurately and easily |
| **Necessary to assure value / reduce risk** | Users may not see it directly, yet cannot be dropped if the product is to be safe and sustainable | Authorization checks, integration tests, data retention compliance |
| **Potentially waste** | Consumes resources without commensurate outcome improvement or risk control | Waiting for unnecessary handoffs, entering same data multiple times, building unneeded features |
| **Learning activities** | Reduce uncertainty to avoid large misguided investments | Interviews, prototypes, timeboxed spikes |

Do not mechanically use this classification to call **all testing, security, or documentation waste** because "users don't directly pay for them." Quality, operability, and compliance are conditions that let value be created **safely, reliably, and sustainably**.

### 8.3. Common waste in software development

Lean Software Development typically encourages identifying:

- **Extra features:** building many things without evidence of value.
- **Waiting:** work blocked by reviews, decisions, environments, or partners.
- **Handoffs and lost context:** information passed across teams without preserving shared understanding.
- **Constant context switching:** too much open work, fragmented progress.
- **Rework:** misunderstood requirements, integration defects, or rules not discussed early.
- **Defects and incidents:** buggy or unsafe software costing users time and trust.
- **Partially done work:** many changes below quality standards, not yet in users' hands.
- **Unused knowledge:** people with information are not involved when decisions are made.

A step that looks "not directly value-adding" may still be mandatory. Ask: **Which risk control does it serve? Can it be made simpler or more automated while remaining safe?**

## 9. Output, outcome, and impact: do not confuse delivering work with creating value

### 9.1. Three levels of results

| Level | Question | Example |
| --- | --- | --- |
| **Output** | What did the team build/deliver? | "Continue" button, progress-saving API, logs, tests |
| **Outcome** | Can users do the job better? | Return to the right lesson faster, fewer wrong picks, less lost progress |
| **Impact** | What is the broader long-term result for users and the organization? | Learners sustain study habits better, course completion rises, support spends less effort |

These levels connect, yet **do not automatically imply one another**. An output may work correctly while users ignore it; an outcome may improve without yet proving long-term impact.

### 9.2. Examples of misleading metrics

- **Number of Done user stories:** shows work was completed per conventions, does not measure value.
- **Number of charts in a dashboard:** measures output, does not show better inventory decisions.
- **Number of "Continue" clicks:** shows activity, though users might be clicking repeatedly due to bugs.
- **Increased time on page:** could be engaging content or users being stuck.
- **Number of reminder emails sent:** does not prove learners were helped; may be an annoyance.
- **Velocity increase:** may be due to story-splitting changes, not increased outcomes.
- **Throughput increase:** may be due to smaller items or lowered quality.

To identify value, link metrics to **the job the user wants to accomplish**, paired with quality signals and side effects.

### 9.3. Products do not always need to increase usage frequency

A good "find invoice" feature may let a user find an invoice in one try and **not need to contact support**. A good alerting system may reduce how often operators open a dashboard because things are stable.

Value does not mean **keeping users in the app as long as possible**. Sometimes a great outcome is that the user **finishes the task quickly and leaves**.

## 10. Creating a testable value hypothesis

### 10.1. Separating what is known from what is believed

A statement like "the Continue button will increase course completion by 20%" is just an assumption without supporting data.

Express it clearly:

> **We believe that** learners returning to a course after a break struggle to find the right lesson. **If** we provide a way to resume from the saved position, **then** they can start studying faster and drop off less at the lesson-finding step. **We will verify this through** task observation, time from opening the course to starting the lesson, and rate of opening the right content, while monitoring authorization errors and progress loss.

This clarifies **the user, mechanism, expected change, and verification evidence**.

### 10.2. Writing hypotheses by component

| Component | Example |
| --- | --- |
| **User segment** | Learners who finished at least one lesson and return after a gap |
| **Problem** | Difficulty locating the right lesson, losing time and risking drop-off |
| **Proposed solution** | A clear "Continue" button using the saved position for the right account |
| **Primary outcome** | Shorten time to start the right lesson upon return |
| **Guardrail metrics** | No increase in opening wrong lesson, lost progress, or unauthorized access errors |
| **Experiment scope** | First version supports one device; does not assume offline sync is solved |
| **Pivot trigger** | Learners don't use it because the real issue is finding the course or lesson content |

**A good value hypothesis must be falsifiable by evidence.** If every outcome is treated as a success, the team is not truly learning.

### 10.3. Small tests reduce waste

Depending on risk and scope, the team can:

1. **Observe the current task** before building.
2. **Testable prototype** to see if users recognize where to continue.
3. **Small software slice** meeting quality standards, released in a controlled way.
4. **Compare user groups** when design and conditions allow, to reduce confounding from external factors.
5. **Post-experience interviews** to understand successes and failures.
6. **Measure and adjust the backlog** based on results.

Do not experiment in ways that harm users or bypass legal obligations, privacy, or quality requirements. "MVP" does not mean a buggy or unsafe product.

## 11. Selecting value metrics from real behavior

### 11.1. Start from questions instead of pre-made KPIs

For the need to "resume an unfinished lesson," ask:

- Can learners **start the right lesson**?
- How long does it take them to do so?
- Do they have to retry repeatedly or seek support?
- Do people under different network or accessibility conditions succeed?
- Does the feature cause progress errors or access to wrong content?
- Does this result help learners **keep studying** rather than just clicking a button?

### 11.2. Pairing an outcome metric with guardrails

| Value hypothesis | Possible outcome metric | Guardrail metrics |
| --- | --- | --- |
| Resume learning faster | Time from opening course to starting the right lesson | Progress loss errors, wrong-permission opens, failure-to-start rate |
| More transparent checkout | Rate of buyers completing with a clear understanding of total cost | Wrong-fee complaints, unusual refunds, duplicate payments |
| Inventory managers decide faster | Time to identify and process items needing reorder | Over/under-ordering rate, inaccurate stock data |
| Support agents resolve faster | Handling time for eligible tickets, accurate resolution rate | Wrong answers, data leaks, reopened tickets |
| Assistive-tech users gain access | Task completion rate and steps stuck | Keyboard errors, label-reading errors, accessibility feedback |

The metrics above are **suggestions**, not automatically right for every product. Collection methods and side effects must be defined before using them as targets.

### 11.3. Have a baseline before concluding improvement

Suppose a controlled observation exercise records:

- Before improvement, 20 people tried completing the task "return to the right lesson"; **12 completed** without assistance.
- After improvement on a comparable group, 20 people tried; **17 completed** without assistance.

Observed completion rates are **60%** and **85%**. The difference is **25 percentage points** across **two illustrative samples**.

One cannot conclude with certainty that the feature produces a 25-percentage-point effect for all users, because:

- Sample sizes are small and may differ in skill, device, or course.
- Users may have become familiar with the task after the first attempt.
- Network conditions, UI, or content may have changed concurrently.
- Success in a short trial does not prove long-term impact.

Use the result as a **signal for further testing**, combining observation, interviews, and appropriately scaled measurement. Never publish illustrative percentages as real product metrics when they are only hypothetical examples.

### 11.4. Be careful with sensitive data and side effects

To know whether learners resume the right lesson, the team **does not necessarily need to store all content they read or every personal behavior**. Measurement purpose, data minimization, access rights, retention duration, and compliance with relevant policies/laws must be defined.

An experience improvement has no sustainable value if it achieves high click rates through pressuring notifications, deceptive buttons, or exploiting user data beyond reasonable expectations. **Value must be balanced with autonomy, trust, and safety**.

## 12. End-to-end case study: online learning platform

This section builds a **completely hypothetical example** from initial idea to validation. The goal is to show the difference between **building features** and **solving the learner's job**.

### 12.1. Initial context

A Product Owner receives a request:

> "Add a progress dashboard with 12 charts, an activity calendar, and a leaderboard."

The development team could start writing user stories for the charts. Instead, they propose verifying first **which problem most affects** the learning experience.

Initial signals:

- Some learners say it is hard to find their latest lesson.
- Support agents receive tickets saying "I don't know where I left off."
- Signals show learners return to a course without starting to watch a lesson.
- There is no evidence that learners want to view 12 charts every day.

These are exercise assumptions, **not real research findings**.

### 12.2. Identifying the group and job

**Target user:** learners who have started a course and intend to continue after at least one interruption.

**Job to be done:** return to the exact lesson to resume quickly without losing progress.

**Constraints:** account-based access permissions, devices, lesson completion status, and progress data.

The team states the problem:

> "Learners returning to a course after a break must manually search for their learning position, delaying study start and easily picking the wrong lesson. We need to help them resume the right content with fewer actions, without increasing progress or access-permission errors."

### 12.3. Discovering via interviews and observation

An observation session might reveal:

| Illustrative observation | What to check next |
| --- | --- |
| Learners often start from the all-courses list page | Should active courses be prioritized? |
| Some pick the wrong lesson because names are similar | Are progress indicators and course context clear enough? |
| Mobile users scroll for quite a while | Should the continue action be placed at the top? |
| Learners lose connection then reopen the app | How is progress saved and handled offline? |
| Someone shares a computer with family members | Is progress properly isolated by account? |

The team also inspects product data if legitimately collected. They do not immediately conclude **all users** encounter every problem above.

### 12.4. Building the value hypothesis

> **Hypothesis:** For learners returning to an unfinished course, a way to open the exact most recent lesson will reduce time to find content and increase the rate of successfully starting a study session.
>
> **Validation:** Compare ability to find the right lesson, task execution time, and usage feedback; monitor access-permission errors and inaccurate progress.

This hypothesis **focuses on outcomes**, not using chart counts as a success measure.

### 12.5. Choosing the first vertical slice

A user story:

> As a learner who has started a course, I want to continue from the most recent lesson I still have access to so I can resume quickly without manual searching.

The first slice may include:

1. Clearly display the "Continue" action in an active course.
2. Save/read progress tied to the right account.
3. Choose the appropriate lesson by rule when the previous lesson is already completed.
4. Prevent using an old URL to access a course after losing access.
5. Verify the experience on target devices, error states, and quality requirements.

Capabilities such as **deep progress analytics, leaderboards, study reminders, or offline sync** can be considered later if evidence shows they address a real need.

### 12.6. Acceptance criteria are behavioral proof, not yet value proof

Given–When–Then style examples:

```gherkin
Feature: Resume unfinished lesson

  Scenario: Learner returns to course with valid access
    Given learner A is logged in and has access to course K
    And lesson B is the most recent eligible lesson for A's progress
    When A opens course K and selects "Continue"
    Then the system opens lesson B
    And A can start studying right away

  Scenario: Learner has lost access
    Given learner A no longer has access to course K
    When A opens an old continue link for course K
    Then the system denies access to course K content
    And displays appropriate guidance

  Scenario: No progress yet
    Given learner A has access to course K
    And A has not started any lesson in K
    When A selects the start learning action
    Then the system opens the starting lesson per course K's rules
```

These scenarios help the team **confirm the solution works per the rules**, yet do not prove users started learning faster. Outcomes must be measured once there is a quality-compliant Increment.

### 12.7. Bringing into Sprint or Kanban flow

If the team uses **Scrum**:

- The Product Owner considers PBIs against the Product Goal and evidence.
- Developers clarify examples, size, and risks to pick a completable slice.
- The Scrum Team establishes a Sprint Goal, e.g.: "Learners return to a course and start the exact in-progress lesson."
- The Increment must meet **Definition of Done**; access-control testing cannot be skipped to demo on time.
- Sprint Review inspects the Increment and feedback, updating the Product Backlog accordingly.
- Sprint Retrospective improves how the team works if testing or integration piled up late.

If the team uses **Kanban**, they can make workflow steps explicit, limit WIP, and see where items are waiting. Value is still verified via learner experience, **not solely by tickets moved to Done**.

### 12.8. Reviewing results and deciding next steps

Several possible outcomes:

| Observed result | What to consider |
| --- | --- |
| Learners start the right lesson faster, no error spike | Continue appropriate rollout and check longer-term impact |
| Button is clicked often, yet many open the wrong lesson | Re-examine progress logic and quality; do not declare success from clicks alone |
| Few use the button because they find courses via another channel | Re-examine placement, user group, or problem hypothesis |
| Learners still drop off because content is hard to understand | Shift priority toward content help or lesson structure rather than adding dashboards |
| Access-permission or progress-loss errors rise | Prioritize protecting users, fix bugs, and review release conditions |
| Corporate teams need separate compliance reporting | Split administrator reporting needs into a separate value opportunity |

**Lean does not require continuing to build every feature in the old plan.** If new evidence shows something else matters more, the team should adjust the backlog to spend resources on real value.

## 13. Second scenario: inventory reporting for store managers

To avoid misunderstanding value as applying only to consumer UI, let's look at a B2B case.

### 13.1. Initial request

> "Create an inventory dashboard with lots of charts for managers."

Store managers actually need to **decide which items must be reordered before running out**, yet currently have to export three reports and combine them in a spreadsheet.

From the user's perspective:

- **Job:** decide to reorder on time.
- **Obstacle:** scattered data, hard to see restock lead times and actual stock.
- **Outcome:** identify risky items faster and place orders with fewer mistakes.
- **Constraints:** stock data must be sufficiently fresh, purchase orders must not duplicate, appropriate access permissions.

### 13.2. Small test option

Instead of building 12 charts, the team tests an **attention-needed items list** showing stock on hand, recent consumption rate, expected restock time, and alert reason.

This choice is still a hypothesis. The team needs to verify whether managers:

- Spot the right items needing action?
- How long does it take to make a decision?
- Take appropriate reorder actions?
- Increase over-ordering or miss items?
- Understand why the system triggered an alert?

An alert list based on inaccurate data can **cause more harm than no alert at all**. Accuracy and explainability belong to product value, not merely behind-the-scenes technical details.

### 13.3. Multiple value groups coexist

Managers want fast decisions; warehouse staff want reliable data; the business wants fewer stockouts and lower costs; shoppers want products available. Therefore, both **direct user results and system effects** must be examined. Optimizing only the speed of clicking a reorder button can create bad purchase orders.

## 14. From value to Product Backlog and ordering

### 14.1. A good backlog is an ordered list of justified options

In Scrum, the **Product Backlog** is an emergent, ordered list of what is needed to improve the product; the **Product Owner** is accountable for effective backlog management and maximizing value. In other environments, a backlog can still manage ideas, opportunities, risk-reduction work, and needed changes.

A PBI should provide enough to discuss:

- **Who receives value?**
- **What is the problem or job?**
- **What is the expected outcome?**
- **What are the evidence and assumptions?**
- **What risks or mandatory requirements apply?**
- **What is the smallest slice worth testing?**
- **How will we recognize success or the need to pivot?**

Not every PBI must use the user story template. Security fixes, platform upgrades, or technical debt reduction can be described directly, linked to **risk or future value-creation capability**.

### 14.2. Prioritization is not just by requester count

An idea mentioned by many people may matter, yet more dimensions need examination:

| Consideration dimension | Question |
| --- | --- |
| **User value** | Which outcome improves and for which group? |
| **Problem severity** | Is it frequent, severe, or affecting a small but vulnerable group? |
| **Evidence** | Are observations, data, and feedback reliable? |
| **Urgency / cost of delay** | Does delaying lose opportunities or raise risk? |
| **Dependencies and feasibility** | Can a safe part be delivered for early feedback? |
| **Effort and uncertainty** | Is size hiding research work needed upfront? |
| **Mandatory constraints** | Do security, safety, legal, or accessibility requirements change the order? |
| **Side effects** | Could the solution annoy, mislead decisions, or erode trust? |

Do not assume a feature with the highest "value per story point" must always go first. **Points and value are often relative estimates or assumptions**, while safety requirements cannot be skipped just because they bring no direct revenue.

### 14.3. Slicing by end-to-end value

A request to "build a full personalized learning system" can be split into:

| Slice | Verifiable value | Deferrable parts |
| --- | --- | --- |
| **A — Resume most recent lesson** | Return to study without manual search | Deep analytics and reminders |
| **B — View basic progress** | Know which lessons are completed | Complex charts |
| **C — Cross-device sync** | Switch devices without losing spot | Complex offline support |
| **D — Optional study reminders** | Help users who want reminders return intentionally | Unverified automated personalization |

Each selected slice must have usable behavior, data, testing, and appropriate quality. **Do not defer access-control checks** from slice A to D under the excuse of optimizing delivery time.

### 14.4. When value is unclear, learn before building big

If it is unknown whether learners need study reminders, a structured interview or small prototype may be more useful than deploying a whole notification system. A technical **spike** can reduce integration uncertainty, yet **does not replace user research** when the main question is need.

## 15. Lean with Scrum, Kanban, and XP: complementary ways of working

### 15.1. Scrum helps inspect value at a cadence

In Scrum:

- **Product Goal** helps the team focus on long-term value.
- **Product Backlog** makes prioritized options transparent.
- **Sprint Planning** clarifies why the Sprint is valuable, what can be done, and how work will get done.
- **Increment** must be usable and meet the **Definition of Done**.
- **Sprint Review** is an opportunity to inspect the Increment and feedback with stakeholders to adapt the Product Backlog.
- **Sprint Retrospective** helps improve quality and effectiveness.

**Scrum does not mean every product has already identified the right value**. The team still needs to observe users, measure outcomes, and revisit questions when hypotheses fail.

### 15.2. Kanban helps reveal where the value stream is blocked

A Kanban board can expose waiting steps:

```text
Options -> Ready -> In Progress -> Review -> Verify -> Done
                       WIP 2       WIP 2
```

Columns and WIP limits are only **examples**, not a mandatory structure. The team can track:

- **WIP:** amount of items in progress.
- **Work item age:** how long an unfinished item has been in the flow.
- **Cycle time:** time an item takes from a defined start to finish.
- **Throughput:** number of completed items per period.

These metrics help **improve workflow speed**, not directly measure user value. If a team builds more features for the wrong need faster, Lean still considers that a serious problem.

### 15.3. XP supports value through technical quality

**Extreme Programming (XP)** practices such as TDD/test-first, pair programming, continuous integration, refactoring, simple design, and small releases help teams:

- Verify behavior early and reduce regressions.
- Change solutions safely as more is learned from users.
- Reduce integration cost and technical feedback wait time.
- Share knowledge, avoiding a single person becoming a bottleneck.
- Maintain a usable Increment to test value.

**Technical quality is a condition that protects value**. A Continue button that gets learners there faster while exposing unauthorized course content is not a good Lean outcome.

### 15.4. Connecting three feedback loops

```mermaid
flowchart TD
    A["Product loop: user problem"] --> B["Value hypothesis"]
    B --> C["Small, usable slice"]
    C --> D["User outcomes and feedback"]
    D --> A
    E["Execution loop: backlog and goals"] --> F["Create quality Increment"]
    F --> G["Workflow, defects, and waiting time"]
    G --> E
    C --- F
    D --- G
```

**The product learning loop** asks "are we building the right valuable thing?". **The ways-of-working loop** asks "are we creating and delivering value effectively and sustainably?". Both loops need each other.

## 16. When should you say "no" to a feature?

Evaluating value not only helps pick what to build, but also helps **avoid building what is not yet needed**.

Consider deferring, reducing scope, or dropping an idea when:

- No specific user group and job to be done can be identified.
- Existing evidence does not support the stated problem.
- The proposed solution is complex while a simpler option yields the same result.
- Maintenance cost exceeds expected benefit, or causes severe side effects.
- The item has lost connection to the Product Goal and new priorities.
- An unresolved security/compliance risk makes release unreasonable.
- A small experiment shows the initial hypothesis is wrong.

**Not building a feature** can be a value-creating decision if it lets the team focus on a more important need. Yet one should also not use "value not yet measured" as an excuse to drop legal, safety, operational, or user-protection obligations.

### 16.1. User feedback is not an absolute vote

If 60% of survey respondents want more notifications, that must be viewed in context:

- Who are those users? Is the sample representative?
- Was the question leading?
- Will they actually use it if given an option to turn off notifications?
- Will those who do not want them be annoyed?
- Is there a way to fulfill the core job without sending notifications?

The team needs to **listen to users and apply responsible professional judgment** to balance segment needs and product limits. Do not treat poll counts alone as a command to build.

## 17. Common mistakes when identifying value

| Misconception or anti-pattern | Why it falls short | Better approach |
| --- | --- | --- |
| "Value is the number of delivered features." | Output does not tell us outcome. | Observe which jobs users complete better. |
| "If a senior leader asks for it, it must have value." | Decision authority and evidence of need are two different things. | Ask about goals, users, outcomes, and risks of the decision. |
| "Interviewing one person proves all customers are the same." | Small sample, unrepresentative context. | Combine multiple sources and segment appropriately. |
| "Asking users which solution they prefer is value research." | Hypothetical desires differ from real behavior. | Ask about the last time they faced the problem; observe tasks. |
| "Increasing time spent in the app is good." | May reflect difficulty, addiction, or getting stuck. | Measure task completion and genuine satisfaction. |
| "Many clicks prove a feature succeeded." | Users may click repeatedly from confusion or bugs. | Measure post-click outcomes and guardrails. |
| "Only user-visible features create value." | Security, reliability, and operability protect value. | Evaluate activities that create, protect, and sustain value. |
| "Lean means dropping all documentation and testing." | Removing quality barriers raises bugs, rework, and risk. | Keep necessary controls, simplify redundant parts. |
| "Just ship an MVP even if unsafe." | A small product must never violate data or essential standards. | Reduce **scope**, not **mandatory quality**. |
| "Business value always equals end-user value." | Payers, users, and affected parties can differ. | Map stakeholder groups and trade-offs. |
| "All users need the exact same feature." | Contexts, devices, and accessibility differ. | Segment by behavior, needs, and real circumstances. |
| "If conversion rises, there are no side effects." | Could use dark patterns or raise refunds/complaints. | Maintain guardrails on trust, accuracy, and autonomy. |
| "A smooth green Kanban board means high value." | Good flow does not guarantee doing the right work. | Pair flow metrics with outcomes. |
| "A user story containing 'so that' means value is understood." | A template sentence can still contain invented or unverified benefits. | Use stories to open conversation and gather evidence. |
| "We already built a lot so we must keep going even if users don't need it." | Sunk cost does not prove a choice is right. | Prioritize on current evidence; stopping is valid. |

## 18. A practical process for identifying value in a discovery week

This is **one example discovery cadence**, not a mandatory Agile/Lean rule.

| Day/activity | Question | Desired output |
| --- | --- | --- |
| **1 — Frame the problem** | Who faces what obstacle, in which journey? | Problem statement without locking a solution |
| **2 — Gather existing evidence** | What behavioral, support, or incident data exists? | List of knowns and open assumptions |
| **3 — Short observation/interviews** | What do users really do, and what workarounds exist? | Real examples and notable edge cases |
| **4 — Design a small test** | Least costly way to reduce critical uncertainty? | Prototype, task test, or first-slice PBI |
| **5 — Discuss the decision** | Is evidence enough to build, test further, defer, or drop? | Value hypothesis, metrics, backlog ordering |

If the change touches safety, finance, sensitive data, or high risk, one week may **not be enough**; research, reviews, and testing must match requirements. Discovery speed must never be used to skip mandatory controls.

### 18.1. Checklist before prioritizing a feature

- [ ] Is it clear who the **users or beneficiaries** are?
- [ ] Is the **job they want to get done** identified?
- [ ] Are **context** and **real obstacles** described?
- [ ] Is a **solution request** distinguished from the **problem to solve**?
- [ ] Is there **evidence**, with remaining assumptions explicitly noted?
- [ ] Is there an **observable outcome** rather than just a feature list?
- [ ] Are there **guardrail metrics** for quality, privacy, safety, and correctness?
- [ ] Have easily overlooked user groups and accessibility needs been considered?
- [ ] Can it be split into a **small yet usable slice**?
- [ ] Have **post-release measurement** and conditions to revisit the decision been considered?
- [ ] Are there mandatory risks/activities even if users do not see them directly?
- [ ] If the hypothesis is wrong, can the team **pivot or stop investing**?

A good checklist is a **conversation prompt**, not a bureaucratic gate requiring every box to be filled to the same level of detail.

## 19. Practice exercises

### Exercise 1 — Finding the user's job

A stakeholder requests: "Build 20 analytics charts for sales managers."

Write:

1. Three questions about **decisions managers need to make**.
2. Two ways to gather evidence about current workflows.
3. One problem statement that does not mention "20 charts."
4. One initial slice that can verify value in real work.

### Exercise 2 — Distinguishing users and customers

An enterprise pays for an employee training platform. Employees must complete courses, managers need reports, and HR needs compliance proof.

Create a table listing **end users, buyers, decision-makers, and indirectly affected parties**. For each group, state the result they need and the risk if optimizing solely for that group's need.

### Exercise 3 — Outcome differs from output

A team completes three user stories: Continue button, study reminder notifications, and a progress statistics page. State:

- Three possible **output** metrics.
- Two **outcome** metrics tied to the learner's job.
- Two **guardrails** on privacy and progress accuracy.
- Why finishing all three stories does not suffice to prove value?

### Exercise 4 — Designing non-leading interviews

The team wants to know if users really need daily study reminder emails. Write **five open questions about past behavior**, avoiding asking "do you want to receive emails?" as the sole evidence.

### Exercise 5 — Identifying waste in the value stream

A PBI goes through: 2 days clarifying requirements, 4 days waiting for approval, 1 day coding, 3 days waiting for review, and 1 day integration testing. State:

1. Which steps might be **waiting time to examine**?
2. Which step, though invisible to users, may be **mandatory quality assurance**?
3. Two experiments to improve flow without dropping risk controls?
4. Why reducing flow time still must be paired with measuring outcomes?

### Exercise 6 — Evaluating a hypothesis with small data

In two illustrative test groups of 20 people each, group A has 12 people completing the task and group B has 17.

Calculate the rates and percentage-point difference. Then explain **why you cannot claim causality or effectiveness for all users**, and what additional information is needed.

### Exercise 7 — Slicing functionality while keeping value

A large idea includes: progress saving, leaderboards, study reminders, multi-device sync, and advanced analytics. Propose **three slices based on learner behavior**, noting what can be deferred and which security/quality aspects must not be deferred.

### Exercise 8 — Choosing what not to build

Interviewed users show little interest in leaderboards, yet management wants it in the plan because "competitors already have it." Propose a way to discuss based on **product goals, evidence, small experiments, opportunity cost, and risk** without turning the meeting into an argument over personal opinions.

## 20. Summary of core knowledge

**Lean starts by asking about value for the value recipient.** In software development, that means understanding **who is trying to finish what job, in what context, facing what obstacle, and which outcome truly matters**. Direct users may differ from buyers, payers, and affected groups; the product must balance needs alongside safety, operational, and sustainability constraints.

**Output is not automatically outcome.** Numbers of charts, user stories, clicks, or ticket-closing speed do not prove users were helped. Teams need interviews, observation, behavioral data, and support feedback to state a **testable value hypothesis**, deliver a small yet quality-complete slice, and observe results including **side effects**.

Identifying value helps **prioritize the Product Backlog better**, avoiding overbuilding what is not yet needed. **Value streams, flow metrics, and Scrum/Kanban/XP practices** help move that value to users efficiently, reliably, and adaptively. Lean is not just going faster; it is **learning the right problem, creating the right value, reducing waste, and continuously improving**.

## References

1. James P. Womack & Daniel T. Jones, *Lean Thinking: Banish Waste and Create Wealth in Your Corporation* (1996; revised 2003) — specifying value from the customer, value streams, flow, pull, and continuous improvement.
2. Mary & Tom Poppendieck, *Lean Software Development: An Agile Toolkit* (2003) — applying Lean thinking to software development, eliminating waste, and amplifying learning.
3. [Lean Enterprise Institute — Lean Lexicon](https://www.lean.org/lexicon-terms/) — Lean terminology on value, value streams, and flow.
4. Clayton M. Christensen, Taddy Hall, Karen Dillon & David S. Duncan, *Competing Against Luck: The Story of Innovation and Customer Choice* (2016) — Jobs to Be Done thinking and circumstances of use.
5. Jeff Patton & Peter Economy, *User Story Mapping: Discover the Whole Story, Build the Right Product* (2014) — mapping user tasks and slicing products by value.
6. Alexander Osterwalder, Yves Pigneur, Greg Bernarda & Alan Smith, *Value Proposition Design* (2014) — thinking about jobs, pains, gains, and value hypotheses.
7. [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — customer collaboration, frequent value delivery, and adapting via feedback.
8. [The Scrum Guide](https://scrumguides.org/scrum-guide.html), November 2020 edition — Product Goal, Product Backlog, Sprint Review, Increment, and Definition of Done.
9. [Kanban University — The Official Guide to the Kanban Method](https://kanban.university/kanban-guide/) — managing workflow, WIP, policies, feedback, and improvement.
10. [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/) — technical practices supporting small, verified software delivery and safe improvement.
