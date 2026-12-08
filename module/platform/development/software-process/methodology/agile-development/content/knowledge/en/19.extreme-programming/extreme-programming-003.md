# Frequent Customer Involvement and Priority Trade-offs

A team building an online learning platform receives a request: **"Add a course enrollment feature for learners before the intake opens."** A manager hands a document to the team and schedules a review four weeks later. During implementation, Developers run into unanswered questions: can learners enroll in a free course without verifying email, does a pending payment grant learning access yet, and if a transaction is duplicated, which order is kept? Nobody is authorized to answer. The team makes assumptions to avoid slipping behind schedule.

On demo day, the UI looks polished, yet many learners cannot open the first lesson, payment statuses confuse users, and an advanced reporting feature consumed most of the time. The sponsor says: "That wasn't what we needed prioritized!" Developers reply: "The initial document didn't mention those cases."

**Extreme Programming (XP)** aims to close that gap through **frequent involvement of a customer who can clarify needs and negotiate priorities with the technical team**. Rather than treating requirements as a frozen contract "thrown over the wall," XP creates a continuous loop: discuss value → choose small work → build and test → inspect real running software → adjust decisions.

The customer in XP does not merely show up at the final sign-off meeting. An appropriate representative needs to be **close enough to answer business questions promptly**, **empowered to choose priorities**, and **informed enough to accept or adjust delivered behaviors**. Yet that participation does not replace Developers' technical responsibility, does not authorize skipping security, and does not mean the customer must sit beside every programmer all day.

This lesson belongs to the **Extreme Programming** chapter of the **AGILE_DEVELOPMENT** module. Its content aligns with understanding Agile values and principles through early feedback, incremental delivery, and continuous improvement; practicing user stories, backlogs, Scrum, Kanban, XP, and measuring workflow to choose suitable collaboration models.

## Learning Objectives

After this lesson, you can:

1. Explain the meaning of **On-Site Customer**, **Whole Team**, and **Planning Game** in XP, while avoiding reading "on-site" solely as sharing one office.
2. Distinguish decisions about **value, scope, priority, and acceptance** from decisions about **estimation, implementation approach, testing, and technical quality**.
3. Organize brief, continuous conversations to turn customer needs into user stories and verifiable examples.
4. Collaborate with the customer to pick the highest-value work within capacity, risk, and dependency limits; explain trade-offs when adding or changing priorities.
5. Connect customer feedback with acceptance criteria, acceptance tests, small releases, and live usage results.
6. Handle situations where the customer is busy, multiple stakeholders hold conflicting priorities, requirements change abruptly, or the customer wants to trade away quality to hit a date.
7. Apply an end-to-end scenario, question set, decision-log template, and feedback metrics to build more effective collaboration.

## 1. Why Does XP Treat Customer Interaction as a Core Practice?

XP is an Agile approach emphasizing **fast feedback, small and frequent releases, direct communication, simplicity, and technical quality**. Practices commonly associated with XP include the Planning Game, close customer involvement, small releases, test-first or continuous testing, continuous integration, refactoring, pair programming, collective code ownership, and sustainable pace. These practices support one another rather than acting as isolated procedures.

If the customer states requirements only once at kickoff:

- The team may misunderstand a feature's purpose.
- Business edge cases surface only after much code has been written.
- Priorities reflect stale assumptions instead of fresh data.
- Product owners fail to see the technical cost and risks of options.
- Developers lack someone to answer critical questions, causing waits or guesswork.
- Feedback arrives too late, when changing a decision becomes expensive.

Conversely, when a customer representative can engage quickly, both sides share clarity on **what problem needs solving**, **what must be delivered first**, and **what evidence will show the solution is good enough**.

### 1.1. Customer Proximity Is a Feedback-Latency Reduction Mechanism

Suppose a Developer needs to decide whether a pending-payment order grants course access:

| Collaboration Mode | Typical Behavior | Risk |
|---|---|---|
| Question routed through three management layers; answer in one week | Developer waits, switches tasks, or assumes | WIP rises, rework occurs, wrong access may be granted |
| Knowledgeable representative empowered to answer within the work cadence | Developer gives example, customer confirms rule, test records it | Discrepancies caught early; rule verified before release |

Frequent involvement does not guarantee every decision is right. It **shortens the time from question to grounded decision**, which is then tested further through software and real feedback.

### 1.2. The Goal Is Not Building Whatever the Customer Just Thought Of

The customer holds authority to choose product priorities under agreed governance, yet may:

- Not understand an integration or security constraint.
- Propose a solution rather than describe the problem.
- Face pressure from a vocal stakeholder.
- Lack data confirming users truly need the feature.

XP does not require Developers to agree to every instant request. **The technical team must speak honestly about cost, uncertainty, and risk**, while proposing smaller, safer, or experiment-first options. Customer and Developers negotiate scope together rather than turning business priorities into technical commands.

### 1.3. XP and the Agile Values

This collaboration directly reflects the values of the Agile Manifesto:

- **Individuals and interactions** matter more than treating a requirements-tracking tool as the entire conversation.
- **Working software** lets both sides test assumptions instead of merely signing documents.
- **Customer collaboration** continues throughout development rather than ending after initial scope negotiation.
- **Responding to change** allows reordering priorities upon learning, instead of defending an old plan at all costs.

This does not mean contracts, documents, or plans are useless. They remain necessary at an appropriate level; simply **they do not replace shared understanding and evidence from software**.

## 2. Who Is the "Customer" in XP?

In XP, the *customer* is the role bringing **the perspective of business value and domain requirements** to the team. This person helps decide what the software must do, what comes first, and when behavior meets expectations. The concept does not strictly refer to a single end payer or a specific end user.

### 2.1. Distinguishing Voices

| Participant | What Can They Contribute? | Boundaries to Clarify |
|---|---|---|
| **End users** | Real experience, friction points, behaviors, language, and use cases | May lack authority over budget or whole-product priority |
| **Buying / sponsoring customer** | Business goals, expected value, budget, and contractual obligations | May not use the product daily |
| **Product / domain representative** | Synthesizes feedback, clarifies policies, negotiates order and scope | Must hold enough authority or a fast escalation path |
| **Domain specialist** | Complex rules on payments, admissions, certificates, reporting | Does not automatically hold final priority authority |
| **Support / operations** | Common defects, manual workarounds, deployability, incident handling | May see part of the journey clearly without representing all users |
| **Legal, security, accessibility** | Mandatory conditions, risks, and quality standards | Should not turn specialist control into arbitrary feature prioritization |

In a small team, one person may represent several perspectives. In a large product, multiple people participate, yet **the final priority decision mechanism must be clear**, otherwise Developers receive conflicting directives.

### 2.2. "On-Site Customer" Does Not Mean Constant Physical Presence

In classic XP descriptions, **On-Site Customer** emphasizes having a customer working closely with the team to answer questions and make feature decisions. For distributed teams, that intent can be achieved via:

- Agreed daily response windows or communication channels.
- Live sessions when rules are complex or easily misunderstood.
- Business examples, decisions, and questions logged where everyone can look them up.
- Tryable software builds or real demo environments.
- Fast escalation paths for decisions needing extra authority.
- User observation and outcome evaluation after each small release.

**Being online 24/7 is not a mandatory XP requirement.** The goal is feedback fast enough for the development cadence and decision severity, not forcing one person to answer every message instantly.

### 2.3. The Customer Representative Must Hold Real Authority

A common failure pattern: the "customer representative" attends every meeting, yet every decision must be sent to another committee and nobody knows when an answer will arrive.

Before working together, the team should agree:

1. Which routine business rules can the representative decide directly?
2. Within what limits can they reorder, modify, or drop stories?
3. When buyers and end users conflict, who resolves it?
4. When legal, security, or contractual constraints are affected, who has sign-off authority?
5. If the representative is absent, who is the empowered backup?
6. How long does it take to get an answer for a blocking question?

Do not assign someone the responsibility of "being the XP customer" without giving them decision authority or needed information. That is an **organizational issue** that cannot be fixed by adding another meeting.

## 3. Decision Rights: Business Chooses Value, Engineering Determines How

In XP, the **Planning Game** commonly distinguishes two perspectives:

- **Business / customer perspective:** what is valuable, priority order, acceptable outcomes, and scope choices.
- **Technical / Developers perspective:** estimated size or cost, dependencies, risks, design approach, and feasibility with required quality.

Both sides plan together; neither holds enough information to make every decision alone.

### 3.1. Practical Responsibility Matrix

| Decision | Primary Responsible Perspective | Who Contributes? | Warning |
|---|---|---|---|
| Define user problem and desired outcome | Customer / product representative with users | Developers, support, research | Avoid treating a feature request as proof of need |
| Order stories by value | Product priority authority | Developers provide cost, risk, and options | Do not force Developers to guess business priorities |
| Estimate size / delivery capacity | Developers | Customer clarifies scope and slicing | Do not dictate a number to fit a calendar |
| Decide implementation, architecture, engineering | Developers within agreed boundaries | Architects, operations, security | Customer can state real constraints without dictating individual functions |
| Define business acceptance examples | Customer and team clarify together | Testers/Developers and appropriate users | One happy example does not cover every risk |
| Define technical quality standards | Technical team and authorized roles | Customer stays informed on consequences | Never turn security/DoD into "optional" to fit more stories |
| Decide scope vs. date trade-offs | Product/contract authority, based on technical data | Developers, operations, stakeholders | Never promise scope, date, and quality when data is insufficient |
| Decide controlled release | Authorized product/organizational roles | Developers, operations, security | Passing acceptance tests does not replace all operational checks |

This breakdown is a **reference working model**, not a mandatory XP list of job titles. Each organization should map real roles to clear decision authority.

### 3.2. Example of a Well-Bounded Negotiation

> **Customer:** "We need credit cards, e-wallets, and bank transfers in the first enrollment opening."
>
> **Developer:** "We have verified one method in sandbox. The other two lack test environments and refund-handling rules. Keeping all three leaves us no basis to forecast safe on-time completion."
>
> **Customer:** "The goal is learners being able to buy their first course. Current data shows most learners try method A. Let's prioritize A for the limited launch; we'll keep clarifying the other two."
>
> **Tester:** "For method A, we need examples for success, pending, failure, callback retries, and unauthorized access."
>
> **Team:** "We'll pick one verifiable end-to-end flow, log remaining open risks, and revisit priorities after real feedback."

The result is not engineering "saying no to the customer"; it is **evidence-based negotiation between value and feasibility**.

### 3.3. The Customer Cannot Buy Schedule Speed by Dropping Mandatory Quality

If a payment story lacks duplicate-handling protection or authorization checks, concluding "the customer accepts it temporarily, mark it Done" is not enough to ship.

- The customer can **reduce scope**: support one payment method, open to one eligible group, defer non-essential conveniences.
- Developers can **change technical approach** to meet standards at reasonable effort.
- The organization can require **controls, approvals, or delay** based on risk.
- Never **hide missing evidence or lower safety standards** to protect a progress chart.

If the team uses Scrum alongside XP practices, the Increment must satisfy the **Definition of Done**. A passing business acceptance test alone does not prove the Increment meets the full DoD.

## 4. Planning Game: Two Types of Information to Select Stories

The **Planning Game** is a classic XP practice where the customer and Developers jointly review stories, discuss value, estimate effort, and select scope for the upcoming development cycle. How it is run can vary by team; **it is not a mandatory scoring formula**.

### 4.1. Customer-Side Questions

- Who will use this capability, and how severe is the current problem?
- How does it contribute to product goals or business outcomes?
- If deferred beyond the next cycle, how are users affected?
- Are there hard contractual, policy, or semester-intake deadlines?
- Which high-value stories can deliver a smaller piece first?
- Which features are merely hypotheses needing user validation?

### 4.2. Developer-Side Questions

- Is the story clear enough to estimate and implement?
- What UI, API, data, or integration changes are required?
- What technical, security, performance, accessibility, or operational risks exist?
- Are there dependencies on other teams, partners, or test environments?
- Can it be split into smaller slices that still provide accurate, verifiable behavior?
- Given current capacity and quality standards, how much can reasonably be completed?

### 4.3. A Practical Planning Game Loop

~~~mermaid
flowchart TD
    A["User goals and feedback information"] --> B["Customer proposes stories and value"]
    B --> C["Developers ask questions, slice, raise risks, and estimate"]
    C --> D{"Clear enough to choose?"}
    D -->|"Not yet"| E["Discuss examples, research, or spike"]
    E --> C
    D -->|"Yes"| F["Customer negotiates order and scope trade-offs"]
    F --> G["Select story set matching capacity and quality"]
    G --> H["Build, test, integrate, and deliver small increment"]
    H --> I["Customer inspects; users give feedback"]
    I -. "Update value and priorities" .-> A
~~~

The loop repeats as new information arrives. A plan is not written once and left untouched until project end.

### 4.4. Release Planning and Iteration Planning

In traditional XP practice, the Planning Game typically distinguishes:

| Planning Horizon | Primary Question | Appropriate Detail Level |
|---|---|---|
| **Release planning** | Which capabilities belong in a release wave or product phase? | Goal direction, story groups, value, risks, capacity, check-in points |
| **Iteration planning** | With near-term capacity, which small stories are chosen and how will they finish? | Clear stories, key business examples, effort/estimates, suitable technical plan |
| **During execution** | Does new information change choices, conditions, or risks? | Quick alignment, adjustments within current goal and agreements |

Avoid detailing every story six months out while much about the product remains unknown. **Near-term work is refined more than distant work**; as teams learn from small releases, both planning levels are updated.

### 4.5. Who Picks Scope and Who States Feasibility?

A practical Planning Game principle is **business decides what is worth doing; Developers provide estimates and technical limits**. Useful plans emerge when value choices **match real capacity and quality standards**.

For instance, the customer prioritizes A, B, C, D. Developers assess that only A and B can finish in the upcoming iteration at required quality. Instead of forcing A–D into a promise, both sides can:

1. Select A and B for the immediate cycle.
2. Split C to deliver its core value piece earlier.
3. Trim a variant of B if appropriate.
4. Run a brief spike to reduce uncertainty on D.
5. Update forecasts and selection criteria once results arrive.

**This does not mean the customer dictates how many days Developers must take**, nor does it mean Developers unilaterally reorder business value because they prefer a certain technology.

## 5. A User Story Is the Starting Point of Conversation

A common description format:

> **As a** [user], **I want** [behavior/capability], **so that** [benefit/purpose].

Example:

> **As a** learner who has paid, **I want** to know whether my order is confirmed and when I can enter the course, **so that** I do not have to contact support.

This story does not yet answer:

- If a transaction is "pending," should it display "paid"?
- When is learning access granted?
- Which authoritative source provides status data?
- If a partner sends duplicate or late events, how does the system handle them?
- Can user A query user B's orders?
- Which devices or channels are supported?

**Do not mistake following a template for understanding the requirement.** In XP, stories help **coordinate conversations**; they are not expected to replace business dialogue or technical design.

### 5.1. The Three Cs of a User Story

A popular heuristic is **Card – Conversation – Confirmation**:

| Element | Role | Illustration |
|---|---|---|
| **Card** | Concise note of intent for memory and prioritization | "Learner checks order status to know when study access starts" |
| **Conversation** | Domain experts and Developers discuss rules, examples, risks, scope | How does "pending" differ from "succeeded"? Who can view it? |
| **Confirmation** | Identify examples or criteria to verify behavior | Test that pending orders do not grant access; customer checks messaging |

Paper cards are not required; backlog tools work fine. Yet keeping only the Card while skipping Conversation and Confirmation turns user stories into gap-filled "mini-specifications."

### 5.2. Small Slices Give the Customer Real Choices

A story saying "Implement full payments, invoices, refunds, promo codes, and transaction admin" gives the customer few useful trade-offs. When Developers propose slices:

1. One supported payment method, trustworthy status confirmation, accurate access grant.
2. Clear display and guidance for pending or failed statuses.
3. Handling transaction variants according to policy.
4. Second payment method if data shows need.
5. Admin reporting and refunds once constraints are clarified.

The customer sees **what delivers value first**, decides what is not yet needed, and gets feedback after each slice. Essential safety checks must live inside the relevant slice; never slice by deferring authorization or miscalculating money.

### 5.3. When Research Is Needed Before Estimating

If neither customer nor Developers know a partner API's capabilities or whether users truly need a feature, choose:

- **User hypothesis testing:** small prototype, task observation, interviews, or existing data.
- **Timeboxed technical spike:** test sandbox integration, measure a performance or data-consistency risk.
- **Policy clarification:** consult the authority on business rules, security, or contractual obligations.

The output must be **evidence, boundaries, and a next decision**, not an open-ended "research" story without specific questions. A spike or prototype is also **not automatically a finished production feature**.

## 6. Negotiating Priorities: Value First, Without Ignoring Risk

Prioritization is not just picking whichever feature got the loudest requests. A useful backlog reflects **user value, business impact, cost of delay, risk, dependencies, and small-delivery feasibility**.

### 6.1. Factors to Discuss Transparently

| Factor | Question for Customer and Team | Example |
|---|---|---|
| **User value** | Does the item help users complete an important task? | Fixing inability to enter a purchased course |
| **Business impact** | Does it affect product goals, revenue, support cost, or trust? | Reducing abandoned orders from ambiguous status |
| **Cost of delay** | What damage occurs if delayed by one or several weeks? | Hard deadline before intake opening |
| **Risk / quality** | Left unresolved, could the system lose data, breach permissions, or misprocess transactions? | One user viewing another's orders |
| **Dependencies** | Does it unblock or get blocked by other work or partners? | Waiting for partner callback verification |
| **Size and uncertainty** | Can a smaller slice be delivered first? | One verified payment method |
| **Learning value** | What must be tested to avoid misinvestment? | Observing whether learners need e-wallets or bank transfers |

These factors can be discussed qualitatively. An organization might use a value–effort matrix or models like Cost of Delay, yet **scores do not turn assumptions into solid facts**. Keep information sources, open questions, and decision owners visible.

### 6.2. Illustrative Prioritization Table

Suppose a team has five items (all hypothetical examples):

| Code | Story / Issue | Value and Risk | Technical Situation | Priority Direction |
|---|---|---|---|---|
| **ST-01** | Paid learner cannot open first lesson | Very high impact on core function; possible access-control risk | Reproducible bug; needs regression check | Handle very early given severity |
| **ST-02** | Pending transaction displays as succeeded | Causes confusion and support tickets; affects correctness | Need to clarify authoritative status source | Prioritize clarifying and fixing core flow |
| **ST-03** | AI course recommendations | Value is still a hypothesis | Size and data uncertain | Research demand before broad build |
| **ST-04** | Add payment method B | Could boost conversion, but lacks strong data yet | Partner sandbox unavailable | Reduce integration risk; revisit timing |
| **ST-05** | Redesign homepage layout for campaign | Has marketing date but uncertain onboarding impact | Fairly clear and small | Check true cost of delay; don't prioritize merely because it's easy |

The table does not claim **ST-01 always tops every context**. If the organization spots an active safety incident or an imminent contractual obligation elsewhere, order can shift. What stays constant is **grounding decisions in evidence**, not the requester's job title.

### 6.3. Right to Order Work vs. Right to Decline Unfeasible Commitments

The customer should be able to say: "The top priority is fixing buyer login." Developers hold the duty to say: "To do that right, we need to verify authorization, data sources, and failure cases; at current capacity we should split it into these parts."

If business asks for every top item to finish in one week, Developers must not invent estimates to keep peace. Both sides must **choose suitable scope, change approach, or surface risks openly**.

### 6.4. Fixed Dates Do Not Mean All Scope Is Fixed

An intake start date cannot move. Customer and Developers can categorize:

- **Mandatory:** valid registration flow, proper permissions, trustworthy status, required safety controls.
- **Negotiable:** extra payment methods, advanced recommendations, custom reporting pages.
- **Verify upfront:** integration readiness, data migration, approval or operational requirements.
- **Contingency options:** limit audience or rollout channels when suitable, without exposing unsafe features.

**Never sacrifice mandatory quality or obligations** to cram extra stories onto a fixed date. When date, budget, and full scope are all locked under high uncertainty, surface the limits and ask empowered leaders to pick feasible options.

## 7. Examples and Acceptance Tests Connect Expectations to Running Software

Customers often use words like "fast," "friendly," "successful registration," or "easy to manage." Such terms can hide multiple interpretations. XP encourages confirming expectations with **concrete examples and acceptance tests**.

### 7.1. Separating Customer Need, Criteria, and Evidence

| Layer | Question | Example |
|---|---|---|
| Need / goal | What does the learner need to do and why? | Know when they can start a purchased course |
| User story | What capability is proposed? | View order status and access permissions |
| Acceptance criteria | What conditions must hold to accept behavior? | Pending orders must not show as paid |
| Acceptance test | What scenario checks the condition? | Simulate pending transaction and open order details |
| Verification evidence | Actual result on which build/environment? | Integration test records accurate status, with run link and test data |
| Outcome | Do users actually understand status and self-serve? | Fewer support inquiries asking about pending orders |

**A written acceptance criterion is not proof a test ran.** Passing a test also does not prove every risk or user value was verified.

### 7.2. Co-Writing Acceptance Criteria for a Story

**Story ST-02:** As a learner making a payment, I want to see clear transaction status so I know whether I have study access or need to wait.

| ID | Illustrative Acceptance Criterion |
|---|---|
| **AC-01** | When the provider has not confirmed success, the system displays an in-progress status per agreed rules and never claims paid. |
| **AC-02** | Only upon valid confirmation per policy does the system mark the transaction successful and grant corresponding course access. |
| **AC-03** | Duplicate payment events must not create erroneous duplicate records or access grants. |
| **AC-04** | When a transaction fails, the system shows appropriate details, grants no improper access, and states next steps if available. |
| **AC-05** | Learner A cannot view or modify learner B's order status via UI/API. |
| **AC-06** | When a dependent service fails, the UI never fakes success; sensitive data stays protected per policy. |

These criteria are **learning examples**, not a complete payment specification. Real systems also need refund rules, timeouts, reconciliation, consistency guarantees, performance thresholds, and related obligations.

### 7.3. Given–When–Then to Reduce Misunderstandings

When a customer says "payment succeeds," Developers and testers might ask if merely clicking a button suffices. Concrete examples immediately align understanding:

~~~gherkin
Feature: Display course registration status

  Scenario: Payment is still pending
    Given learner A submitted payment for order D
    And the trusted status source has not confirmed success
    When A opens details for order D
    Then the system displays an in-progress status
    And the system has not granted paid learning access

  Scenario: Valid payment confirmation
    Given order D belonging to learner A is pending
    When the system receives and validates a payment success event
    Then order D transitions to the appropriate status
    And learning access is granted per agreed rules

  Scenario: Duplicate event
    Given order D is already confirmed successful
    When the system receives the same confirmation event again
    Then no duplicate payment or erroneous access record is created

  Scenario: Cannot read another account's order
    Given learner B is signed in
    And order D belongs to account A
    When B requests to read order D
    Then the system denies access per access policy
    And leaks no private data of A
~~~

This is **specification by example**, not an executable test on its own. When using BDD tools like Cucumber, working step definitions and an appropriate test environment are required to produce evidence. Never claim a feature is secure solely because a Gherkin file contains a scenario named "Cannot read another account's order."

### 7.4. Domain Experts, Developers, and Testers Participating Together

A brief three-perspective conversation, often called **Three Amigos**, can help:

- **Business / customer:** which statuses make sense to learners and which rules are mandatory?
- **Development:** which data sources, integrations, and failure modes determine behavior?
- **Testing / quality:** how can we stage data, verify permissions, and observe results?

The name does not require literally three people. For payments, the team needs security and operations specialists. For assistive-technology users, accessibility matters. The goal is **shared understanding of what is right and what remains unknown**, not maximizing title counts in attendance.

### 7.5. Acceptance Tests and Definition of Done Complement Each Other

Acceptance tests answer: **Does specific business behavior satisfy agreed requirements?**

Definition of Done (if the team uses Scrum or an equivalent quality standard) answers: **Does the Increment meet overall quality conditions to be considered complete?**

For instance, an order status page might pass acceptance tests yet still lack full integration, required security checks, or harbor a serious regression bug. In that case it **does not meet Done under relevant standards**, even if the customer sees the UI they wanted.

XP treats technical quality as the precondition for small deliveries and fast feedback. The customer helps choose **value**, while the team must never mistake **approval of business content** for permission to skip safety standards.

## 8. Customer Interaction Cadence: Continuous Yet Focused

An effective collaboration rhythm does not require "a two-hour meeting with the customer every day." What matters is that **important questions get answered on time** and **changed decisions can be verified through software frequently**.

### 8.1. Moments Requiring Interaction

| Timing | Question to Resolve | Potentially Suitable Format |
|---|---|---|
| Proposing a new story | Who has what problem, with what evidence, and what expected value? | Short chat, interview, task observation |
| Preparing to select stories | Smallest scope, priority order, and key edge cases? | Planning Game, refinement, small-group sync |
| Questions arising while coding | Which rule applies; impact on current story? | Quick direct ask or async note with logged decision |
| When a runnable slice exists | Does behavior match expectations; anything confusing? | Integrated software demo, acceptance tests, hands-on tryout |
| Preparing a release | Is scope useful, safe, and aligned with coordination dates? | Joint decision with empowered roles and technical data |
| After user exposure | Did the feature solve the problem; what to prioritize next? | Observation, interviews, product analytics, support feedback |

**Not every question needs a customer decision.** Choosing function structure, variable names, or libraries is usually an engineering matter. Routing every technical detail to the customer slows feedback loops and blurs accountability.

### 8.2. Feedback-Latency Agreements Must Be Realistic

A working agreement might state:

> "For questions currently blocking a selected story, the business representative will aim to respond within the same business day; if outside their authority, they name the decision-maker and expected response time. Non-urgent questions on distant stories may be batched into the next backlog refinement session."

This is merely an **example team policy**, not an XP time standard. Latency must suit time zones, criticality, capacity, and policies. What helps is knowing **when to actively unblock**, rather than silently waiting for days.

### 8.3. Customers Can Give Asynchronous Feedback

A concise question template:

~~~text
STORY: ST-02 — Payment status

QUESTION:
  When the partner has not yet confirmed success, may the learner open lessons?

EXAMPLE:
  Order D submitted payment; partner status = PENDING.

OPTIONS:
  A: Grant no access; display processing.
  B: Grant conditional temporary access.

RISKS / CONSEQUENCES:
  A: Learner must wait if partner callback is slow.
  B: Requires revocation rules when transactions fail.

NEEDED DECISION:
  Business rule and authorized confirmer.

DEADLINE:
  Before the team completes the story's acceptance tests.

CONCLUSION:
  [Decision, rationale, conditions, confirmer, timestamp.]
~~~

Such a record clarifies exchanges across time zones and avoids re-asking from scratch later. When a question is too complex, a brief live call with concrete examples can beat ten rounds of messaging.

### 8.4. Do Not Equate One Person's Feedback with All Users

A customer or product representative may grasp business goals without knowing every learner friction point. Combine:

- Priority decisions from empowered authorities.
- Input from end users and support staff.
- Quantitative or qualitative evidence from real usage journeys.
- Technical and compliance risk verification.

**The customer plays a vital decision role, yet is not the sole source of truth on real user experience.**

## 9. Changing Priorities Mid-Development: Transparent Trade-offs

One XP strength is absorbing new insights in short loops. However, if "frequent customer involvement" is misread as **constantly injecting new work without dropping old work**, the team gets high WIP, half-done stories, and falling quality.

### 9.1. Process for Handling Change Requests

When the customer wants to move a new story ahead:

1. **Confirm what emerged:** user need, incident, mandatory obligation, or mere preference shift?
2. **Clarify minimal scope and urgency:** what is the minimum required case?
3. **Developers assess impact:** size, dependencies, open work, testing, and risk.
4. **Present options:** reorder for next cycle, swap out an unstarted story, reslice, or trigger an emergency policy.
5. **Empowered customer chooses the trade-off:** which story gets deferred, altered, or stopped?
6. **Update decisions and forecasts:** who needs to know about date, scope, cost, or conditions?
7. **Protect quality:** never label an unverified story Done just to free capacity.

### 9.2. Example: Adding a Request at Full Capacity

In a one-week iteration, the team plans to complete:

- ST-01: Fix post-payment access-grant bug.
- ST-02: Display pending transaction status accurately.
- ST-06: Improve enrollment error messages.

On day three, the customer asks to add **ST-07: export all orders to Excel** because a manager wants to view data.

Reasonable exchange:

> **Developer:** "ST-01 is undergoing authorization verification and ST-02 is integrating the status source. Adding a sizable ST-07 puts completing the active flow this week at risk."
>
> **Customer:** "I'll check whether the Excel export is mandatory before Friday. If not, keep access and status fixes first; ST-07 goes to next cycle once we clarify who reads the report."

If ST-07 were a genuine immediate legal obligation, the decision might differ—still checking authority, risk, and minimal safe scope. **The key is not turning every new request into free extra work.**

### 9.3. Avoiding "Tear Down and Redo" Churn on In-Flight Work

New evidence can render an in-progress story valueless. Teams should not finish it merely because they started; equally, they should not constantly thrash without weighing cost.

Ask:

- Which part of the story remains useful and can finish as its own slice?
- Is work already done safely preserved or cleanly removed?
- Does changing scope affect tests and data?
- Who holds authority to stop or alter a story?
- Do stakeholders know of changes to release timing or scope?

**A grounded stop decision can save vast effort**, yet requires more transparency than "the customer changed their mind" without rationale.

### 9.4. Combining XP with Scrum Without Confusing Accountabilities

Many teams use XP practices inside Scrum:

| XP Emphasizes | Scrum Provides | How They Align |
|---|---|---|
| Frequent customer involvement, Planning Game | Product Owner, Product Backlog, Sprint Planning | Product Owner clarifies value and order; Developers size and select work in Sprint Planning |
| User stories and acceptance tests | Product Backlog Items, Increment, DoD | Align requirements, verify behavior, protect quality |
| Small releases and fast feedback | Sprint, Sprint Review, Product Goal | Inspect real Increments; can release before Sprint Review when criteria are met |
| TDD, CI, refactoring, pair programming | Scrum leaves technical practices open | Choose practices to produce DoD-compliant Increments consistently and safely |
| Reprioritizing from learning | Product Backlog refinement | Adjust backlog on new info while protecting Sprint Goal and quality inside the Sprint |

**An XP customer is not terminologically identical to Scrum's Product Owner**, though a Product Owner often performs many customer-representative duties. When combining them, keep Scrum accountabilities clear: the Product Owner manages the Product Backlog effectively; Developers own PBI sizing and execution; the Sprint Goal must not be endangered by ad-hoc mid-Sprint interruptions.

## 10. Customer Participation Only Works with Technical Feedback Capability

If the customer gives feedback daily yet code waits two weeks for testing, integrates monthly, or lacks small-release capability, the feedback loop stays slow. XP pairs **close interaction** with **engineering practices** so requirement changes can be executed safely.

### 10.1. Test-Driven Development (TDD)

TDD generally follows the **Red → Green → Refactor** cycle:

1. Write a small test for unimplemented behavior (Red).
2. Add minimal code to pass the test (Green).
3. Improve code structure while preserving behavior (Refactor).

For instance, logic like "never grant duplicate learning access on duplicate callbacks" can be verified with unit tests. Yet unit tests do not replace checking **APIs, persistence, authorization, and user behavior**. The customer defines desired rules; Developers choose implementation and testing across needed layers.

### 10.2. Continuous Integration (CI)

Frequent integration with automated builds and suitable tests catches changes that break other features early. A new acceptance test or changed business rule must run against the **integrated build**, not only on a personal laptop.

A "green" pipeline alone does not prove the whole product is right: tests may be skipped, over-mocked, or blind to authorization flaws. Record evidence, limits, and open risks clearly.

### 10.3. Refactoring and Simple Design

If every new customer decision forces Developers to edit dozens of modules, adaptability drops. Refactoring, simple design, and trustworthy tests maintain a **reasonable cost of change**. Yet "simple" never means omitting security or critical error handling.

### 10.4. Pair Programming, Collective Ownership, and Sustainable Pace

Pair programming or collaborative code review spreads understanding of tricky business rules. Collective code ownership, responsibly organized, prevents only one person from being able to edit a component. A sustainable pace keeps the team capable of responding over many cycles rather than burning out after one rush.

No single technique is a silver bullet for every team. Pick techniques for real problems and evaluate their effects. **Frequent customer involvement and dependable engineering capability reinforce each other**: the customer supplies useful feedback, and Developers respond with working software.

### 10.5. Kanban Adds Workflow Visibility

While the customer continually updates order, the team still needs to know **when to start more work**. Kanban helps limit **Work in Progress (WIP)** and track:

- **Throughput:** items finished per time period.
- **Cycle time:** elapsed time from start to completion for Done items.
- **Work item age:** elapsed time since an unfinished item started.
- **WIP:** number of items currently in the system unfinished.

These metrics support capacity and risk conversations with the customer. For example, an item at the top of the backlog should not automatically be pulled when WIP is full; often **finishing or unblocking active items** creates more value than starting new ones.

## 11. End-to-End Scenario: Learner Self-Enrollment

> **All stories, estimates, timelines, and outcomes in this scenario are hypothetical for learning**, not live operational data of a real product or XP benchmarks.

A team of four Developers, a testing specialist, and a customer representative is tasked with improving the course enrollment journey. The representative holds authority to prioritize routine changes within an agreed budget, while decisions affecting payment regulations require sign-off from designated authorities.

### 11.1. Starting with Problems Rather Than a Feature Wishlist

The customer initially asks:

> "Build a new checkout, support three e-wallets, send five email types, and create a reporting dashboard."

In conversation, Developers ask: "What problem are learners hitting right now? Lacking payment methods or not knowing if their order was confirmed?"

Reviewing support feedback and observing several tasks, the team forms a **hypothesis**: many learners abandon orders because they misunderstand transaction statuses and do not know when they gain course access. Data does not yet prove this holds for all learners, yet it justifies a small useful experiment.

**Product goal for this phase:** enable eligible learners to complete registration and enter the first lesson with clear status, accurate permissions, and minimal support.

### 11.2. Keeping the Story List Just Detailed Enough

| Code | User Story / Capability | Expected Effect | Risks or Dependencies |
|---|---|---|---|
| **ENR-01** | Learner enrolls in valid free course and opens lesson 1 | Verify end-to-end registration independent of payment | Account permissions and course data |
| **ENR-02** | Learner sees accurate status for paid orders | Reduce confusion and support tickets | Authoritative status source and transition rules |
| **ENR-03** | Learner receives access upon valid payment confirmation | Prevent wrong access and reduce waits | Partner API, security, data, testing |
| **ENR-04** | System handles duplicate or late callbacks | Protect transaction correctness | Idempotency, consistency, integration checks |
| **ENR-05** | Add payment method B | Expand learner options | Sandbox not yet ready |
| **ENR-06** | Advanced admin reporting | Optimize internal work later | Uncertain whether top bottleneck |
| **ENR-07** | Learner self-handles expired email verification links | Cut support load and help users start learning | Token policy, abuse prevention |

The team avoids writing full acceptance criteria for all five-plus items upfront; they focus on clarifying near-term, high-value, or risk-bearing stories.

### 11.3. Developers Estimate; Customer Chooses and Negotiates

Suppose the team uses relative points **purely for internal discussion**, not hours or KPIs. After initial clarification:

| Story | Hypothetical Relative Estimate | Customer Value / Priority | Selection Likelihood |
|---|---:|---|---|
| ENR-01 | 3 | Useful for full flow, though free-user volume needs verification | Selectable if target audience fits |
| ENR-02 | 3 | Very high since it addresses observed confusion | Near-term candidate |
| ENR-03 | 5 | Essential for paid flow correctness | Needs dependency checks |
| ENR-04 | 3 | Mandatory for payment correctness | Must pair with ENR-03 |
| ENR-05 | Not reliably estimable yet | Potential value; no sandbox yet | Spike before committing build |
| ENR-06 | 5 | Not primary bottleneck yet | Defer |
| ENR-07 | 2 | Prioritizable if verification data shows friction | Clarify policy first |

Never **sum 3 + 3 + 5 + 3** and treat that as completion days. Relative estimates only make sense inside the team using them, given proper assumptions and capacity data. Moreover, requirements vital to **correctness of the same flow** may need to stay together; never split ENR-03 from duplicate-handling safeguards if doing so creates hazardous results.

### 11.4. Picking a First Slice Fitting Real Need

If data shows most users buy **paid courses**, prioritizing ENR-01 merely because it is easier may yield little value. Customer and Developers can agree:

> "The immediate slice shows accurate transaction status for pending and confirmed orders on one supported method while protecting access control. Only declare done once critical failure cases are verified."

Depending on dependencies, the team might build ENR-02 first to fix **existing status visibility**, or spike ENR-03/04 if lacking a reliable confirmation source. Decisions rest on **value, risk, and ability to produce evidence**, not story labels.

### 11.5. Quick Conversations During Implementation

On day one, a Developer asks:

> "If the partner returns PENDING and the learner refreshes the page, what do we display?"

After confirming rules, the customer replies:

> "Show 'Processing' and explain learning access isn't granted yet; never report completed."

The tester drafts Given–When–Then examples; Developers update UI/API logic; integration tests verify statuses. The decision is logged alongside the story so later contributors understand **why**.

Next day, Developers discover callbacks can arrive twice. This is a critical technical risk; the team discusses adding correctness criteria, runs verification, and assesses scope impact. **The customer need not pick the database solution**, yet must know if new conditions alter forecasts or UX.

### 11.6. Delivering Small Software and Gathering Feedback

Once the Increment meets applicable quality standards, the team lets a suitable learner group try the status flow. Hypothetical feedback:

- "Processing" displays accurately, yet learners do not know when to check back.
- Some learners look for status on the course page instead of order history.
- Support receives fewer "Did I pay?" tickets from the pilot group, yet still gets "What do I do next?"

The team distinguishes:

| Observed Result | What Can Be Concluded | What Cannot Yet Be Concluded |
|---|---|---|
| Acceptance tests pass on tested build | AC behavior holds under test conditions | All integration or UX issues are solved |
| Pilot learners understand status better | Signs solution helps this group | Every learner everywhere will see identical results |
| Fewer support tickets of one question type | Signal worth studying further | This change alone caused the entire drop amid other factors |

**Verification** (building right against conditions) and **validation** (solving the right need) complement each other. Customer and team use both to adjust order.

### 11.7. Customer Updates Priorities After Feedback

After the trial, the representative chooses to prioritize:

1. Clarifying status messages and entry points to order status.
2. Completing missing error/duplicate-callback handling.
3. Re-evaluating ENR-07 demand via support data.
4. Holding ENR-05 until a suitable sandbox exists.
5. Deferring ENR-06 absent urgent obligation.

This is not **a failure because day-one plans changed**. When changes are backed by data while protecting quality, the team is using feedback to cut unnecessary work.

### 11.8. Reporting Priorities in Understandable Language

> **Goal:** learners register and understand accurate status to enter courses safely.  
> **Verified:** status flow for method A on integrated build, with stated test limitations.  
> **Learned:** learners need next-step guidance and a more visible path to status.  
> **Current priority:** refine messaging and transaction correctness before advanced dashboards.  
> **Risks:** method B integration lacks sandbox; needs experimentation before forecasting.  
> **Decision needed from authority:** initial release scope and rollout-expansion criteria.  
> **Review point:** after integration test evidence and next learner group feedback.

This report centers on behavior and decisions, rather than merely claiming "80% of tasks completed."

## 12. When Frequent Customer Participation Faces Obstacles

### 12.1. Busy Customer Not Answering Questions

**Signs:** stories wait days for business rules; Developers end up choosing options themselves.

**Response:**

1. Separate truly blocking questions from those that can wait.
2. Write concrete examples and options with consequences instead of vague "please review" pings.
3. Agree on realistic response windows with a designated backup.
4. For decisions exceeding authority, establish an escalation path.
5. Make blocked items visible on the board; never quietly push them to Done.
6. If a decision cannot arrive, revisit priority order or pick another item fitting capacity and risk.

**Do not** force representatives into perpetual overtime to compensate for missing delegation or understaffed product roles.

### 12.2. Multiple Customers with Conflicting Priorities

For example, sales leads want revenue dashboards, support wants notification fixes, security demands authorization fixes, and learners want faster lesson navigation.

**Response:** document goals and mandatory obligations, gather evidence, expose cost of delay, and clarify who holds ordering authority. A single Product Owner or product representative with real authority may be needed, **without excluding input from specialists or other users**.

### 12.3. Customer Changes Mind Daily

Neither dismiss new feedback nor accept every shift as free extra scope.

**Response:** separate vital discoveries from whim changes, inspect impact on in-flight work, prioritize items threatening quality or goals, negotiate deferrals/drops, and record decisions. Short iterations help absorb changes at less disruptive boundaries.

### 12.4. Customer Wants "Fast First, Test Later"

With money or user data, missing tests or authorization can cause severe harm. The team must state risks and non-negotiable conditions clearly, then propose a **smaller yet still accurate and safe slice**.

Accepting narrow scope differs from accepting sub-standard quality. If an exception must ever be weighed, it goes through organizational risk governance; never treat a customer request as proof the software is right.

### 12.5. Representative Understands Value Strategy Yet Lacks User Data

**Response:** add user research, task observation, product analytics, and support feedback. A compelling stakeholder story can still be an untested hypothesis rather than truth about all customers.

### 12.6. Customer Demands Technical Design Details

Customers may mandate security, performance, partner protocols, or required compatibility. Yet framework picks, class structure, and implementation usually belong to Developers' expertise.

**Response:** shift discussion from "must use library X" to **constraints and required outcomes** if the library was just a suggestion. When a technology is a true contractual obligation or standard, respect and verify it.

### 12.7. Team Working Across Multiple Time Zones

Physical co-location in one room is not required. Teams can establish:

- Overlapping hours for discussion-heavy decisions.
- Concise question and decision templates.
- Shared test environments with version-linked test evidence.
- Designated backups when representatives are away.
- Rules for updating priorities and broadcasting changes.

Holding more meetings alone does not shorten wait times. Measure **elapsed time from when a blocking question appears until it is resolved**.

### 12.8. Heavily Regulated Environments

In legal, audit, healthcare, or financial products, a customer representative may lack authority to alter everything. XP remains useful when domain specialists participate **early and frequently**, yet mandatory constraints must be documented and verified under proper authority.

Never invoke "individuals and interactions" to bypass required evidence, documentation, or sign-offs. Instead, streamline evidence capture, continuous checks, and standard practices to avoid end-of-cycle bottlenecks.

## 13. Measuring Collaboration Effectiveness with Meaningful Signals

Do not judge good customer participation merely by **meeting count**, **message count**, **signed-off stories**, or **story points completed**.

### 13.1. Metric Groups to Observe

| Signal | What It Helps Answer | Limitations |
|---|---|---|
| **Response time for key business questions** | Is the team waiting too long to move stories forward? | Do not force instant answers to every question, especially those needing expert check |
| **Time items spend blocked on decisions** | Are delegation and communication creating bottlenecks? | May stem from organizational policies beyond the representative's control |
| **Rework rounds due to misunderstood rules** | Are examples/AC discussed early enough? | Changes from learning new needs are not necessarily waste |
| **Cycle time and work item age** | Which items move slowly or get stuck in flow? | Requires consistent start/finish definitions and item types |
| **Increments meeting completion standards** | Is the team delivering accurate, usable software? | Not enough to conclude users gained benefit |
| **Late / post-release defects** | Did business and technical examples miss vital cases? | Must weigh severity, risk, and system changes |
| **Time to useful user feedback** | Did the team learn early enough to adjust priorities? | Distinguish representative opinion from real user data |
| **Outcomes against product goals** | Can users actually perform tasks more easily? | Other factors affect outcomes; avoid hasty causality claims |

Metrics are **system-investigation tools**, not instruments to punish staff or compare individuals across different roles.

### 13.2. Example Decision-Latency Calculation

Suppose a team logs four key business questions during a week, answered in **2, 4, 1, and 5 working hours**. Illustrative average latency:

\[
\frac{2+4+1+5}{4}=3\ \text{working hours}
\]

This figure is **not a target benchmark**. If a 5-hour answer required consulting a security expert and prevented a major risk, that time may be completely reasonable. If a tiny recurring question waits three days, the team should examine delegation or decision documentation.

Latency indicators should be read alongside **question criticality, blocked work volume, and decision quality**.

### 13.3. Comparing Before–After Without Hasty Attribution

Suppose after assigning an engaged customer representative:

- Wait time for business rules drops.
- Items returned for misunderstood AC decrease.
- Time to integrated demos shortens.
- More users complete the registration flow.

The team must check for concurrent changes like CI updates, story splitting, or user traffic shifts. Never claim **meeting frequency alone caused all improvement**. A practical evaluation asks whether **changes consistently produce positive signals**, then keeps adjusting.

## 14. 90-Minute Workshop: Customer and Developers Co-Prioritize

A group exercise can be structured as follows (timings are illustrative, not mandatory XP rituals):

| Time | Activity | Expected Output |
|---|---|---|
| **0–10 min** | Introduce product goal and hypothetical user data | Shared problem grasp; avoid jumping straight to solutions |
| **10–25 min** | Role-play customer, Developer, tester, support; surface questions and assumptions | List of unknowns and needed decision-makers |
| **25–40 min** | Write user stories and several acceptance examples | Key behaviors, edge cases, and conditions |
| **40–55 min** | Developers slice, assess size/risk; customer explains value | Comparable options without fake precision |
| **55–70 min** | Play Planning Game: select stories within hypothetical capacity | Reasoned near-term scope, deferred items, dependencies |
| **70–80 min** | Inject new event: duplicate callback or authorization bug | Team negotiates changes while protecting quality |
| **80–90 min** | Debrief and feedback | Decisions, verification plan, one collaboration improvement |

### 14.1. Scenario Card for the Customer Role

> "I want learners able to register before intake opens. I'm unsure if they need three payment methods. I know there are many support tickets due to unclear order status. I can prioritize features within budget, though rules on money and data need specialist sign-off."

### 14.2. Scenario Card for Developers

> "We can deliver a small order-status slice, but haven't verified duplicate callbacks yet. Propose two options, give relative size estimates, and state evidence required before calling Done. Don't just say 'impossible.'"

### 14.3. Scenario Card for Testers

> "Ask the customer to clarify success, pending, and failure statuses. Ask about other accounts, duplicate data, and dependent service errors. Treat tests as evidence only when backed by actual execution results."

### 14.4. Workshop Observation Criteria

- Did the customer state **goals and priority rationale**?
- Did Developers supply **risks and options**, rather than only hour counts?
- Did testers clarify key behaviors before stories were selected?
- When a new story arrived, did the team **adjust scope with reasoning**, rather than adding endlessly?
- Could participants distinguish **prototypes/spikes** from **Done-eligible** items?
- Were decisions recorded clearly enough for someone absent to understand why?

## 15. Ready-to-Use Working Templates

### 15.1. Customer Story Discussion Template

~~~text
STORY / ID:

USER / PROBLEM:
  Who is facing what difficulty?

DESIRED VALUE:
  Which behavior or outcome needs improvement?
  What initial evidence exists?

SCOPE UNDER CONSIDERATION:
  In scope:
  Out of scope:

EXAMPLES / ACCEPTANCE CRITERIA:
  AC-01:
  AC-02:
  AC-03:

DEVELOPER PERSPECTIVE:
  Estimate / size:
  Dependencies:
  Technical risks:
  Slicing options:

MANDATORY QUALITY:
  Security / data / DoD / operations:

PRIORITY DECISION:
  Select / defer / needs research:
  Rationale and authorized owner:

EVIDENCE TO GATHER:
  Tests / demo / user observation:

REVIEW POINT:
  When / after which event?
~~~

This template supports dialogue; not every story needs every field filled. Small clear bugs may need just a few lines and tests. Money or sensitive-data flows warrant detail proportional to risk.

### 15.2. Priority Decision Log Template

| Date / Milestone | New Learning | Options Considered | Decision and Authority | Scope / Verification Impact | Review Point |
|---|---|---|---|---|---|
| Example: post payment-flow trial | Learners misread PENDING status | Fix message or add dashboard | Prioritize messaging; product rep confirmed | Defer dashboard; verify status and usability | After next trial build |
| Example: post API sandbox test | Callbacks can repeat | Design idempotent handling and re-test | Developers choose tech approach; customer accepts scope impact | Add idempotency checks before release | After integration testing |

A log explains **why** the backlog shifted rather than locking past decisions forever. Avoid duplicating info across multiple tables if existing tools already link cleanly.

### 15.3. Short Post-Slice Delivery Report Template

~~~text
GOAL:
  [What do users need to accomplish?]

COMPLETED:
  [Behavior actually integrated and meeting quality standards]

EVIDENCE:
  [Tests, build, environment, demo, limitations]

FEEDBACK:
  [What did users/customer observe?]

UNKNOWNS:
  [Assumptions, dependencies, risks]

NEXT PRIORITIES:
  [Order, rationale, deferred options]

DECISIONS NEEDED:
  [Authorized owner, response deadline]
~~~

A useful report highlights **delivered capability and next decisions**, not merely "% of tasks done."

## 16. Practice Exercises

### Exercise A — Separating Decision Authority

In the Planning Game, the customer says "Top priority is fixing post-payment access grants." They then demand "Developers must use framework X and finish in one day flat; skip testing because the customer will accept it personally."

**Task:** Which parts belong to customer value decisions, and which belong to Developers? How should the team respond?

<details>
<summary>Suggested Answer</summary>

The customer is responsible for determining priority and product value within their authority. Developers assess effort, risk, implementation approach, and testing. They can ask whether framework X is a true constraint or merely a suggestion. The team must state mandatory quality requirements and propose a completable slice with evidence. They cannot falsely accept one day as feasible or drop verification just because the customer asks.

</details>

### Exercise B — Choosing Three Stories Under Limited Capacity

Suppose a team can complete **roughly 6 relative points** in the next cycle, based on its own historical data:

| Story | Illustrative Size | Context |
|---|---:|---|
| A — Fix pending status display | 3 | Users currently misunderstand transactions |
| B — Add instructor filter | 2 | Useful but not urgent |
| C — Fix order authorization bug | 3 | Risk of data exposure |
| D — Custom admin dashboard | 5 | Lacks clear value evidence |

**Task:** Propose a selection and explain who decides what. What happens if C proves more complex than initially estimated?

<details>
<summary>Suggested Answer</summary>

A sensible option prioritizes C and A for correctness, safety, and observed friction, totaling an assumed 6 points. The customer/priority owner selects based on value and risk; Developers confirm size, dependencies, and quality feasibility. If C grows larger than expected, the team stays transparent, clarifies or reslices without dropping safety requirements, negotiates remaining scope, and updates forecasts. Points are not guaranteed hours.

</details>

### Exercise C — A Vague User Story

Story: "As a user, I want fast and convenient payment." The customer says "Just make the button work."

**Task:** Write at least five business questions and three observable acceptance criteria.

<details>
<summary>Suggested Answer</summary>

Ask who pays, which methods are supported, where success status comes from, when access is granted, how errors/pending states work, how duplicate callbacks are handled, and what privacy and transaction-expiry rules apply. AC may include: show success only after trusted confirmation; grant no wrong access while pending; duplicate events create no duplicate transactions or permissions; other accounts cannot view the order. If "fast" is required, define threshold, environment, and measurement method in context.

</details>

### Exercise D — Absent Customer

The business representative only attends a monthly kickoff; every question waits 7–10 days for an answer. Developers start inventing business rules to stay on schedule.

**Task:** Propose a workable alternative for a distributed team, covering decision rights, question triage, and how to track improvement.

<details>
<summary>Suggested Answer</summary>

Agree on an empowered representative for routine scope plus a backup; set response windows for blocking questions, question templates with examples and options, and an escalation path for out-of-scope decisions. Log decisions next to stories for lookup. Track time from critical question to resolution, blocked work item age, and rework from misunderstandings—not meeting hours.

</details>

### Exercise E — Mid-Flight Interrupt When Nearly Done

The team is verifying two high-priority stories for a small release. The customer asks to add a new non-urgent report, saying "it's just a small change."

**Task:** Outline a responsible negotiation that avoids turning customer feedback into conflict.

<details>
<summary>Suggested Answer</summary>

Ask for the goal, report users, and urgency. Developers clarify size, dependencies, and impact on items currently under verification. Offer options: place the report in the next cycle, slice a smaller piece, or if genuinely urgent, swap out another item with rationale. The customer determines priority within authority; the team protects quality and updates forecasts openly. Do not silently add scope without dropping anything else.

</details>

### Exercise F — Passing Acceptance Tests While Users Still Struggle

The team has tests confirming "Processing" displays properly before callbacks arrive. Yet users still file many tickets asking whether to wait or contact support.

**Task:** Distinguish verification and validation conclusions; propose one adjustment and how to gather evidence.

<details>
<summary>Suggested Answer</summary>

Verification confirms technical status matches AC under test conditions. Validation shows the experience may still fail the user's need to know next steps. Customer and team can trial messaging explaining what to do and where to recheck status, test with representative users, and measure completion rates alongside support ticket counts. Keep status and access checks intact.

</details>

### Exercise G — Multiple Stakeholders with Conflicting Priorities

Marketing wants a new campaign, support wants registration bug fixes, security found wrong access permissions, and the buying customer wants a reporting dashboard. Developers receive four "Priority #1" orders.

**Task:** Describe how to establish decision authority, evaluation order, and needed inputs before the Planning Game.

<details>
<summary>Suggested Answer</summary>

First identify mandatory safety obligations and the severity of the authorization bug; route under appropriate authority. The empowered priority representative or Product Owner synthesizes value/cost of delay, user feedback, and timing constraints. Developers provide size, risk, and slicing options. Final decisions need one clear mechanism rather than letting stakeholders issue conflicting direct orders to individual Developers.

</details>

### Exercise H — Combining XP, Scrum, and Kanban

A Scrum Team has a clear Sprint Goal, uses the Planning Game to clarify user stories, TDD and CI to build the Increment, and sets a WIP limit = 2 in Development. Mid-Sprint, the Product Owner receives an urgent request.

**Task:** Which elements belong to XP, which to Scrum, and how does the WIP limit guide decisions?

<details>
<summary>Suggested Answer</summary>

Planning Game, TDD, and CI are XP-associated practices; Sprint Goal, Product Owner/Developer accountabilities, Sprint Planning, and DoD belong to Scrum; WIP limits and flow metrics can come from Kanban. The team checks whether the urgent item threatens the Sprint Goal and quality; Developers negotiate scope with the Product Owner when needed rather than pulling extra items while WIP is full. Frameworks and practices complement each other when roles and policies are clear.

</details>

## 17. Self-Assessment Checklist for Customer Participation in XP

Try answering with concrete cases rather than merely checking whether meetings were scheduled:

1. Does the team clearly know who the **customer/representative** is in the current context?
2. Does the representative hold enough authority to order items within agreed scope?
3. Do end users, support, and specialists have channels feeding evidence into priorities?
4. Are blocking business questions answered fast enough?
5. Is there a backup and escalation path when the representative is absent or lacks authority?
6. Does each upcoming story have a clear user goal and expected value?
7. Do Developers participate in clarifying, slicing, and sizing rather than just receiving tasks?
8. Does the customer prioritize by value/risk rather than just the loudest requester?
9. Are success, failure, boundary, and constraint cases discussed before building?
10. Do stories have matching acceptance criteria and verifiable examples?
11. Can the customer inspect a real Increment, not just mockups or % code reports?
12. Is test evidence tied to specific versions, environments, and conditions?
13. Does the team distinguish business acceptance, technical quality/DoD, and user outcomes?
14. When a new request arrives, do both sides state clearly **what gets deferred or dropped**?
15. Are security, data, legal, and safety limits respected even under delivery-date pressure?
16. Does key feedback alter backlog order or product hypotheses when warranted?
17. Does the team deliver small, integrated, verifiable pieces frequently?
18. Are too many work items open or blocked waiting on decisions?
19. Is time-to-feedback measured and improved rather than customer meeting hours?
20. Is there a brief way to record decisions and rationale for absent teammates?
21. Does leadership protect product decision rights and help clear organizational dependencies?
22. If multiple customers exist, are priority conflicts resolved clearly instead of Developers choosing?
23. Are necessary technical investments explained via risk and delivery capability rather than dismissed as "no value"?
24. When new data contradicts old hypotheses, is the team open enough to stop or pivot?

Do not turn every question into a mandatory form. Pick **one weakness currently delaying feedback**—such as missing rule owners, conflicting priorities, or demos lacking a real Increment—and try one observable improvement over a few cycles.

## 18. Takeaways

- **Frequent customer involvement is a core XP practice**, shrinking the distance between needs, decisions, and running software. On-Site Customer emphasizes feedback proximity and authority, not mandatory physical co-location every hour.
- **The Planning Game is a dialogue between value and feasibility.** The customer/product representative states priorities and desired outcomes; Developers state size, options, and risks. Useful plans only arise when both views are shared honestly.
- **User stories need conversation and confirmation.** A short story template does not replace business examples, acceptance criteria, and verification evidence.
- **Priorities can change upon learning**, yet trade-offs in scope, capacity, and timing must be explicit. Never treat every new idea as free extra work.
- **The customer must not override quality accountability.** Unnecessary variants can be cut, yet mandatory controls must never be skipped or unverified software marked Done.
- **XP pairs interaction with technical capabilities** like TDD, CI, refactoring, small releases, and sustainable pace so teams can respond to feedback safely and quickly.
- **Scrum and Kanban can complement XP:** Scrum supplies Product Owner, Sprint Goal, DoD, and inspection cadence; Kanban supplies WIP management and flow data, while XP contributes engineering rigor and customer feedback loops.
- **Never measure collaboration by meeting hours.** Track decision latency, blocked work, Increment quality, time to feedback, and actual user outcomes.

When a customer raises a new request, instead of immediately asking **"When will we finish coding?"**, ask: **"What user problem needs solving? Compared to other work, how valuable is this? What small, safe, verifiable slice can we deliver first? Once delivered, what evidence will tell us to keep or change course?"** That dialogue is the heart of frequent customer involvement in XP.

## Further Reading

- **Kent Beck & Cynthia Andres, _Extreme Programming Explained: Embrace Change_ (2nd ed.)**: XP values, principles, and practices, role of feedback, and whole-team customer involvement.
- [Extreme Programming — Introduction and Practices](http://www.extremeprogramming.org/): foundational material on XP practices like the Planning Game, On-Site Customer, small releases, and testing; adapt to context before applying.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/): customer collaboration, working software, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html): early software delivery, frequent business–Developer collaboration, and technical excellence.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html): Product Owner, Product Backlog, Sprint Goal, Increment, and Definition of Done when pairing XP with Scrum.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/): Definition of Workflow, WIP, throughput, work item age, cycle time, and flow management.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/): writing Given–When–Then behavioral examples, distinguishing specifications from executable tests.
