# Distinguishing Requirements Clarification from Scope Expansion

## 1. Why Distinguishing These Two Matters

In Agile software development, teams often start from a partially described need. While talking with users, analyzing data, or running early software, the team uncovers additional rules, edge cases, and usage patterns that were never spelled out. Some discoveries **clarify what the team already intended to build**; others propose **adding something new to scope**.

If every new question is labeled “scope change,” the team grows afraid to learn and ships features that miss real needs. If every new proposal is labeled “just clarification,” work swells endlessly while time, capacity, and goals stay fixed. Both failures erode predictability and value delivery.

**Distinguishing requirements clarification from scope expansion** helps a team:

- Keep shared understanding of goals, behavior, and acceptance standards.
- Welcome new insights without implicitly committing to build everything extra.
- Make impacts on effort, risk, dependencies, and delivery timing transparent.
- Proactively collaborate with the Product Owner and stakeholders to reorder the backlog.
- Deliver software incrementally, gather early feedback, and adapt by value.

This is a core capability of **AGILE_DEVELOPMENT**: requirements adapt through conversation and feedback, while impactful changes are still recognized, prioritized, and managed explicitly.

> **Core idea:** “Newly spoken” does not automatically mean “scope expansion”; conversely, “users say that’s what they always meant” does not automatically turn a new capability into an agreed requirement.

## 2. Definitions: Clarification, Expansion, and Scope Change

### 2.1. Requirement Clarification

**Requirement clarification** adds precision to a need or behavior **already within the agreed goal and work boundaries**. The team clarifies terms, rules, data, edge cases, error behaviors, or acceptance criteria so everyone knows what complete looks like.

For example, an agreed item says “logged-in learners enroll in a course with open spots.” In discussion, the team needs to know **what happens if the Enroll button is clicked twice**. If the goal from the start was creating one valid enrollment, confirming “never create two active records for the same learner” clarifies the correctness of already-agreed behavior.

Clarification is not necessarily small or free. A seemingly simple data concurrency case may require database transaction changes, new tests, and design adjustments. **Not expanding functional value does not mean zero added implementation effort.**

### 2.2. Scope Expansion

**Scope expansion** happens when the team adds a new outcome, capability, user group, workflow, channel, integrated system, or constraint **beyond the agreed boundaries** of the product, release, Sprint, or specific item.

For example, starting from “learners enroll in an open course,” someone proposes “send SMS class reminders 24 hours ahead.” That may deliver real value, yet it **creates a different capability**: collecting/using phone numbers, integrating an SMS provider, managing send schedules, error handling, and opt-in consent.

Scope expansion **is not inherently bad**. Agile encourages responding to valuable change. Problems start when additions enter **without assessing impact, reprioritizing, or adjusting commitments**. That silent, continuous growth is commonly called *scope creep*.

### 2.3. Scope Change Is Broader Than “Doing More”

Not every change is expansion:

| Change Type | Meaning | Example |
| --- | --- | --- |
| **Clarification** | Explaining existing behavior, reducing ambiguity. | Defining “successful enrollment” and handling repeated clicks. |
| **Expansion** | Adding capabilities or user scope outside current commitment. | Adding online tuition payments to a free enrollment flow. |
| **Reduction** | Dropping or deferring part of planned capability. | Supporting only one course type in the first release. |
| **Replacement / pivot** | Swapping solution or priority based on new evidence. | Replacing manual class-code entry with picking from open classes. |
| **Defect fix** | Restoring behavior to agreed criteria and quality bars. | Fixing a bug where enrollment says success without saving data. |
| **Technical discovery** | Additional analysis, experiments, or design work to meet the goal. | Running a spike to test concurrency-handling mechanisms. |

Replacing or trimming scope can make more sense than expanding when time is tight and the main goal must hold. What matters is stating clearly **what changed**, **why**, and **who must agree**.

## 3. Before Classifying: Know Which Scope Level Is Under Discussion

A requirement might belong inside **long-term product scope** while sitting **outside the current Sprint**. Without naming the reference boundary, two people can argue “is this in scope or not” while talking about two completely different levels.

| Scope Level | Guiding Question | Example |
| --- | --- | --- |
| **Product scope** | Which problems and user groups does the product aim to serve? | Platform supporting course enrollment and tracking. |
| **Release / milestone scope** | Which capabilities does this release target? | Version one supports free course enrollment, no payments yet. |
| **Sprint scope** (if using Scrum) | What does the team plan to finish to achieve the Sprint Goal? | Complete availability check and enrollment confirmation flow. |
| **Backlog item / user story scope** | What behavior and bounds does this specific item commit to? | A logged-in learner enrolls in an open course without duplicates. |
| **Acceptance / quality boundary** | What are the acceptance conditions and quality bars? | Handle duplicate submissions, check authorization, pass required tests. |

For instance, sending post-enrollment emails might sit in the **Product Backlog** from day one without being selected for the Sprint. When someone asks to add emails to the user story currently in progress, that is still **scope expansion for the item or Sprint**, even if it does not expand the overall product vision.

Conversely, a team might realize preventing duplicate enrollments is implicitly tied to the correctness of the current flow. Even if the backlog card omitted those words, the team inspects context and adds proper acceptance criteria. You cannot skip essential behavior merely because “it wasn’t typed out.”

### 3.1. What Shapes a Boundary?

A boundary can be established by:

- Product goals, target user segments, and desired outcomes.
- User stories, item descriptions, business examples, and acceptance criteria.
- Business rules confirmed during discussions.
- Work types or user groups **explicitly excluded**.
- API contracts, integration requirements, and applicable quality standards.
- Sprint Goal, release objectives, dependencies, and expected capacity.

You do not need to freeze a giant spec, yet should keep **clear enough decision evidence** to reference when questions arise.

### 3.2. Separating Need, Solution, and Implementation Work

Three layers get mixed up often:

1. **Need / outcome:** “Learners enroll in open courses without needing support staff.”
2. **Product behavior / capability:** “Learners view open spots, confirm enrollment, see status.”
3. **Implementation work:** “Create API, add DB constraint, write integration tests.”

Switching implementation from API A to API B changes engineering tasks **without adding product capability**. Conversely, adding “enroll on behalf of a family member” clearly changes user groups and behavior, even if an engineer says it is only a few lines of code.

Therefore, **never classify scope by lines of code or small/large estimates**. Look at which outcomes and boundaries changed.

## 4. Six Questions to Separate Clarification from Expansion

When an additional request arrives, the team and Product Owner or authorized owner can walk through six questions:

1. **What is the reference boundary?** Are we looking at product, release, Sprint, or user story? What was already agreed?
2. **Do goals and users change?** Does it serve the same need, same users, and same outcome, or introduce a new objective?
3. **Does it clarify mandatory behavior or add optional capability?** Without it, does the current feature still meet acceptance criteria and Definition of Done?
4. **Does it introduce new flows, systems, data, or responsibilities?** E.g., new user roles, notification channels, integrations, operational modes.
5. **What is the practical impact?** Do complexity, estimates, testing, security, dependencies, deadlines, or quality shift noticeably?
6. **Who needs to decide?** Can the team clarify within agreed scope, or must the Product Owner and stakeholders negotiate value, priority, and scope?

Diagram supporting the discussion:

~~~mermaid
flowchart TD
    A["New request / info arrives"] --> B["Identify agreed goal and boundaries"]
    B --> C{"Without it, is committed behavior still correct?"}
    C -- "No" --> D["Clarify behavior or fix bug / meet quality"]
    C -- "Yes" --> E{"Does it add a new capability, user, channel, or outcome?"}
    E -- "Yes" --> F["Propose scope change / expansion"]
    E -- "Unclear" --> G["Explore further with examples and evidence"]
    E -- "No" --> G
    G --> B
    D --> H["Assess impact and adjust plan"]
    F --> I["Weigh value, cost, and priority with owner"]
    I --> J["Choose do now, swap, split, or backlog"]
    H --> K["Update criteria and verify"]
    J --> K
~~~

This flowchart is a **thinking tool**, not an absolute sorting machine. One suggestion can expose both a defect in old boundaries and a fresh product idea. In that case, **separate mandatory fixes from optional additions** to keep decisions transparent.

### 4.1. Signs of Requirements Clarification

- Defining ambiguous terms: “confirmed,” “full,” “completed,” “eligible user.”
- Confirming business rules needed for chosen behavior to work rightly in common cases.
- Clarifying inputs, outputs, error states, and access boundaries.
- Adding examples or acceptance criteria to verify existing behavior.
- Fixing drift between actual software and agreed behavior/quality bars.

However, a massive “edge case” can reveal that the initial need was under-defined. When it alters the domain model or adds substantial workflow, **reassess scope** rather than stuffing it silently into the active item.

### 4.2. Signs of Scope Expansion

- Adding a user group, role, or special policy outside initial targets.
- Adding a goal or benefit distinct from the prioritized outcome.
- Adding standalone functionality deferrable while still achieving the prior goal.
- Expanding supported channels: web to native mobile app, email to SMS.
- Integrating additional providers, systems, or an entirely new journey.
- Adding uncommitted data coverage, regions, languages, reports, or operational workflows.

These are **cues to probe further**, not automatic verdicts. If the product committed upfront to multilingual or multi-role support, covering those roles may be clarification within current commitments.

## 5. End-to-End Example: Online Course Enrollment

Suppose a team is tasked with **piloting a free-course enrollment flow** for logged-in learners. Desired value is learners self-enrolling without staff help.

### 5.1. Initial Item Agreement

**User story:**

> As a logged-in learner, I want to enroll in a course with open spots so that I can start studying without contacting support.

**Goal:** complete a valid enrollment, return clear status, and persist accurately.

**Initial acceptance criteria:**

1. Eligible learners enroll successfully when spots remain.
2. When full, the system does not confirm enrollment and shows clear status.
3. One learner cannot hold two duplicate active enrollments for the same course.
4. Persisted state and displayed messaging stay consistent.
5. Unauthorized users cannot modify someone else’s enrollment.

**Out of scope for this delivery:** payments, unenrollment, SMS reminders, waitlists, and proxy enrollment.

These boundaries are illustrative examples. In real projects, business owners and the team must agree on them explicitly rather than guessing from a short story.

### 5.2. Classifying Incoming Suggestions

| Incoming Suggestion | Reference Classification | Rationale and Handling |
| --- | --- | --- |
| “Successful enrollment” means creating one record and showing a confirmation ID. | **Clarification** | Explains committed outcome; confirm which fields are truly required. |
| Clicking Enroll twice creates no duplicate enrollment. | **Clarification / quality** | Directly serves agreed anti-duplication rule; add tests. |
| Two learners grabbing the last spot never exceed capacity. | **Clarification / quality** | Essential for “spots remain” to hold true; may substantially increase concurrency work. |
| Show an understandable message when the course is full. | **Clarification** | Part of existing failure behavior; align copy and status. |
| Send an SMS reminder 24 hours before start time. | **Expansion** | Adds channel, timing, data, and integration; outside delivery scope. |
| Allow canceling enrollment and freeing the spot. | **Expansion** | Adds a new business flow; becomes a separate user story. |
| Add e-wallet payment. | **Expansion** | Changes transaction type and adds security, integration, reconciliation needs. |
| Fix UI bug showing “success” when saving fails. | **Bug fix** | Restores committed behavior; never mark Done while this persists. |
| Must alter DB transaction design to stop seat races. | **Implementation change** | Adds no user feature yet alters estimates, design, and risk. |
| Use this flow for corporate bulk employee enrollment. | **Expansion** | Adds roles, data, and workflows beyond individual learners. |
| Mobile browser users want readable buttons. | **Boundary-dependent** | Clarification/quality if responsive web & accessibility were committed; expansion if adding a native mobile app. |
| Must protect personal data per applicable policy. | **Quality obligation** | Cannot be treated as an optional feature cut to save time. |

A case like **handling two concurrent requests** might go unnoticed during planning. Business-wise, it belongs to accurate enrollment; engineering-wise, it may require redesigning persistence. The team must surface **both facts**: it is mandatory for committed behavior, and remaining effort/time forecasts must update.

### 5.3. Illustrating Clarification with Verifiable Examples

Teams can write scenarios in near-Gherkin syntax:

~~~gherkin
Feature: Free course enrollment

  Scenario: Valid enrollment when spots are available
    Given learner A is logged in and not enrolled in course X
    And course X has at least one spot remaining
    When learner A confirms enrollment in course X
    Then the system saves exactly one active enrollment for A
    And A sees a successful confirmation outcome

  Scenario: Repeated enroll click
    Given learner A already has an active enrollment in course X
    When A resubmits an enrollment request for course X
    Then the system does not create a second active enrollment
    And A receives the existing enrollment status

  Scenario: Two learners compete for the last spot
    Given course X has only one spot remaining
    When two eligible learners confirm enrollment in X simultaneously
    Then at most one new enrollment is confirmed
    And the system does not exceed capacity for course X
~~~

These scenarios **describe behavior**; they do not automatically become runnable tests. Engineering can implement automated tests at appropriate layers to verify storage, UI, and integrations. Newly written acceptance criteria aid clarification, yet whether they fit initial scope still checks against **agreed goals and boundaries**.

### 5.4. What If a New Proposal Has Very High Value?

Suppose learner feedback shows they frequently need to **cancel enrollment**. That may be a very high-value need. The team should still log it as **a scope change** and evaluate with the Product Owner:

- Should cancellation outrank planned admin reports?
- Can we deliver a simple cancellation Increment before supporting fee refunds?
- Which rules on deadlines, spot return, and notifications must be clarified first?
- What gets dropped from the current release to free up capacity?

**Correctly naming something as scope expansion does not mean rejecting change.** It lets the organization decide deliberately and transparently.

## 6. Clarifying Requirements Effectively with Conversation and Examples

Agile does not demand finishing every detail on day one. Teams usually clarify requirements **just enough, close to implementation** through backlog refinement, user conversations, and software verification.

### 6.1. Start from Value and Usage Situations

Before debating UI details or APIs, the team should know:

- **Who** uses it and what pain they face?
- **Why** does this item matter right now?
- **What minimum outcome** proves the need is solved?
- **What invariants** must never break, e.g., authorization or capacity limits?
- **What exclusions** must be stated upfront to stop guesswork?

A user story opens conversation, **not a contract holding every detail**. Simply copying “As a…, I want…, so that…” without discussing examples leads to disagreements after code is written.

### 6.2. Using Three Amigos or Multi-Perspective Discussions

A team can bring together **business/product**, **development**, and **testing/quality** perspectives to inspect core scenarios. Often called *Three Amigos*, this practice does not strictly require three individuals or three titles.

Each perspective brings distinct questions:

| Perspective | Useful Questions |
| --- | --- |
| **Business / Product Owner** | What outcome do users need? Which rules and exceptions actually matter? |
| **Engineering / Developers** | What data is needed? What dependencies, design choices, and risks need testing? |
| **Testing / Quality** | What counts as right or wrong? What boundary cases, permissions, or error handling remain unspecified? |

Turn answers into **observable examples**. Instead of “the system handles duplicate enrollments well,” write “when the same learner submits two enrollment requests for one course, the system holds only one active enrollment.”

### 6.3. Logging Open Questions

For unclear items, record:

| Field | Example |
| --- | --- |
| **Question** | Can a learner enroll in the same course from two devices simultaneously? |
| **Impact if unclear** | Unclear deduplication rule; risks flawed transaction design. |
| **Temporary assumption** | At most one active enrollment per learner. |
| **Confirmation owner** | Product Owner or business rule owner. |
| **Verification method** | Approved concurrency example and matching integration test. |
| **Status** | Awaiting clarification; do not treat assumption as final decision. |

Assumptions must be **marked as assumptions**. For major rules, teams should never quietly turn assumptions into policy by coding them and hoping the Product Owner goes along.

### 6.4. “Definition of Ready” Can Help, Yet Is Not Mandatory

A team may define a few criteria to judge if an item is **clear enough to start**, such as clear value, core acceptance conditions, key dependencies, and open questions. Often called *Definition of Ready (DoR)*.

DoR is **not a mandatory element of the Scrum Guide** and should never harden into a bureaucratic gate blocking experimentation. Likewise, a “ready” item may still require further clarification during development.

**Definition of Done (DoD)** is different: it sets the quality standards an Increment must meet to count as complete. Never alter or relax DoD simply because clarification revealed more work than expected.

## 7. Handling Change Timely in Scrum

In Scrum, the Product Backlog is an emergent, ordered list to improve the product. The Product Owner is accountable for maximizing value and effective Product Backlog management; Developers are accountable for creating an Increment meeting DoD and technical planning to achieve the Sprint Goal.

### 7.1. Before the Sprint: Refinement and Sprint Planning

During **backlog refinement**, the team clarifies descriptions, ordering, sizing, and open questions on Product Backlog Items. Large items split into smaller slices with acceptance criteria, boundaries, and dependencies recorded.

During **Sprint Planning**, the Scrum Team crafts a Sprint Goal and selects items advancing that goal. Developers plan how to deliver them. The plan is not a prophecy that every detail is known; Scrum runs on inspection and adaptation.

**Example:** Sprint Goal is “Learners can successfully self-enroll in a free course.” Clarifying duplicate-enrollment prevention protects this goal, while adding SMS reminders can go to the Product Backlog for ordering at the right time.

### 7.2. During the Sprint: Clarifying and Negotiating Scope

The Scrum Guide states that **scope may be clarified and renegotiated with the Product Owner as more is learned**, provided changes do not endanger the Sprint Goal and quality does not decrease. Thus “once inside a Sprint, absolutely nothing changes” is false.

A practical handling flow:

1. **Identify new info** and check against Sprint Goal, active items, and criteria.
2. **Separate what is needed to fulfill committed behavior** from optional new capabilities.
3. **Have Developers assess remaining work**, dependencies, risks, and slicing options.
4. **Collaborate with the Product Owner on priority/scope adjustments**, especially if Sprint Goal attainment is affected.
5. **Update Sprint Backlog or Product Backlog transparently**, agreeing what happens now, what waits, what swaps, or what splits.
6. **Keep quality standards intact**; mark Done only when DoD is met.

When a Sprint Goal becomes obsolete due to shifting context, Scrum provides **Sprint cancellation**, solely under the Product Owner’s authority. That is an exceptional measure, not a default response to every extra request.

### 7.3. Example Mid-Sprint Decisions

| Situation | Appropriate Action |
| --- | --- |
| Clarifying “successful enrollment” requires persisting data and consistent results. | Add needed criteria/tests; Developers update plan and flag impact. |
| Anti-duplication is required yet concurrency proves harder than estimated. | Keep correctness standard; analyze options, negotiate other scope if needed. |
| Stakeholder asks for SMS reminders mid-Sprint. | Put request in backlog for Product Owner review; pull into Sprint only if fitting and negotiated without harming Sprint Goal/DoD. |
| A planned advanced flow turns out unneeded for the Sprint Goal. | Negotiate splitting/deferring it to protect the core goal; announce transparently. |
| Severe new security flaw discovered. | Follow proper security process; adapt plan and communicate fast—never wave it away as “out of scope.” |

### 7.4. Preventing “Scope Creep” in a Sprint While Remaining Adaptive

Never make private promises to stakeholders and quietly slip extra work into the Sprint Backlog. Valuable but non-urgent requests belong in the Product Backlog, weighed and ordered against existing work. If urgent enough to pull now, explicitly show **what gets replaced or adjusted** and the new expected outcome.

**Adding work needed to meet DoD** cannot be treated as an optional item to defer. If an Increment turns out unsafe or incorrect, the team must resolve it per agreed standards or transparently keep it not Done.

## 8. Handling New Requests in Kanban and Continuous Flow

Kanban focuses on visualizing work and improving flow without mandating fixed Sprints. Here, the critical boundaries are **commitment points, intake policies, and current capacity**.

A team can publish explicit policies:

1. New requests state clear goal and beneficiary.
2. Expansion proposals enter a queue prioritized by value, risk, and urgency.
3. Active items update when necessary clarifications emerge.
4. If a proposal adds new capability, create a separate item when appropriate to avoid inflating active work.
5. Pull new work only when capacity opens under WIP limits, barring agreed exceptions.
6. Monitor cycle time, item age, throughput, quality, and user outcome impact.

For instance, while an “Enroll in course” card sits in “Testing,” a stakeholder asks to add invoice downloads. Rather than morphing the card into “Enrollment + Invoices” and keeping it active for days longer, log **“Download invoice”** as a new item to evaluate and prioritize independently.

Conversely, if duplicate enrollments break agreed behavior, fixing and verifying the bug belongs with current feature quality. **Never rename or split cards merely to make cycle-time metrics look prettier.**

Kanban makes **the flow cost of scope expansion visible**. When many active items swell mid-flight, work item age and cycle time climb; the team should inspect intake policies, slicing practices, and sources of emerging requests.

### 8.1. Role of XP and Testing

Extreme Programming practices—close collaboration with domain experts, automated tests, continuous integration, pairing, and refactoring—help teams validate requirement understanding.

For example, a test asserting “duplicate enrollment creates no second record” gives fast feedback during code changes. Still, a test never decides on its own **whether that is the right business rule**. First confirm expectations with authorized owners, then use tests to protect agreed behavior.

## 9. Assessing Impact When Scope Changes

An expansion request should include **an impact check deep enough to decide**, without demanding a heavy dossier. For small changes, a brief chat and backlog update suffice; big or high-risk changes warrant deeper analysis.

| Impact Dimension | Questions to Ask | Example: Adding SMS Reminders |
| --- | --- | --- |
| **User value** | What outcome does it bring? What evidence of need exists? | Learners forget fewer sessions; needs validation. |
| **Behavioral scope** | Does it add channels, roles, states, or flows? | Opt-in registration, consent management, scheduling, retries. |
| **Effort & capacity** | What extra work is needed, and how does it affect active items? | UI, backend, provider setup, testing, operations. |
| **Quality & risk** | Any data, security, wrong-recipient, or failure risks? | Messaging consent, phone-number privacy handling. |
| **Dependencies** | Which people, systems, or approvals are needed? | SMS vendor, data-policy owner. |
| **Timing & priority** | If added now, what gets deferred or replaced? | Defer lower-value analytics reports. |
| **Measurement** | Post-delivery, how do we tell it helped? | Reminder opt-in rate, session attendance rate. |

No rule says every requirement needs a “precise upfront estimate” before review. Agile matches estimation and evidence **proportionately to the decision at hand**. When uncertain, run a timeboxed spike or small experiment to reduce risk.

### 9.1. Negotiating Through Trade-Off Options

Instead of snapping “no additions” or “sure, we’ll add it,” present clear choices:

| Option | Meaning | Trade-Off to Weigh |
| --- | --- | --- |
| **Keep current scope** | Deliver complete enrollment flow first, then review SMS. | Feedback on reminders arrives later. |
| **Swap out a lower-value item** | Prioritize SMS over a previously planned feature. | Requires aligning goals and updating plans. |
| **Split SMS need smaller** | Test minimal notifications for one suitable user group. | Still requires mandatory privacy/data and quality checks. |
| **Defer for discovery** | Interview learners, test non-automated reminders, or analyze data. | Gather evidence before investing in integration. |

**Transparent trade-offs** separate deliberate adaptation from scope creep.

## 10. Practice Template: Clarification & Scope Change Log

A compact table can live straight inside your backlog tool:

| Field | Meaning |
| --- | --- |
| **Emerging request** | Describe new behavior or question clearly, avoiding vague phrasing. |
| **Source / evidence** | Who raised it? Related usage data, feedback, or bug? |
| **Reference boundary** | Which item, Sprint, release, or product goal? |
| **Tentative classification** | Clarification, bug fix, expansion, reduction, replacement, or needs discovery. |
| **Value & impact** | Needed behavior, estimated effort/risk/dependencies, urgency. |
| **Decision & owner** | Do now, swap, split to backlog, or defer; who approved within authority. |
| **Verification conditions** | Acceptance criteria, tests, or success evidence. |
| **Status** | Awaiting clarity, agreed, in progress, verified, or deferred. |

**Example record:**

~~~text
ID: REQ-024
Source: Feedback from 8 pilot learners
Reference boundary: Free course enrollment user story, current Sprint
Proposal: Send SMS reminders 24 hours before class
Classification: Item and Sprint scope expansion
Expected value: Reduce forgotten classes; not yet backed by quantitative data
Impact: Adds SMS integration, consent management, send scheduler, tests
Decision: Create separate Product Backlog Item for Product Owner prioritization
Next action: Clarify need and risks with learner representatives
Verification conditions: To be defined when item undergoes refinement
~~~

This table is a **transparency aid**, not a mandate forcing every small chat into a separate form. For wording edits that leave behavior intact, updating acceptance criteria and aligning within the team suffices.

### 10.1. Short Communication Scripts When New Scope Surfaces

> “The team agreed on the free enrollment flow for this delivery. Sending SMS adds a new capability with new integrations and data rules. We logged the proposal in the backlog. We suggest finishing the current enrollment flow to hit the goal first; the Product Owner can prioritize SMS by swapping or reordering items after reviewing value and impact.”

For clarification:

> “The original requirement says one learner cannot hold duplicate enrollments. Checking two near-simultaneous requests is necessary to uphold that rule. We will add criteria and tests, update remaining effort estimates, and discuss immediately if it affects the delivery goal.”

Both phrasings help stakeholders understand **why the team made its call** and what remains to be done.

## 11. Common Confusions

| Confusion | Why Incorrect? | How to Handle |
| --- | --- | --- |
| “If it wasn’t written in the user story, it’s definitely out of scope.” | User stories start conversation; required behavior can be clarified later. | Check against goals, business rules, and DoD. |
| “A user just asked for it, so add it immediately.” | Value must be weighed against effort, risk, and competing priorities. | Product Owner reviews backlog; negotiate scope appropriately. |
| “It only takes an hour so it doesn’t count as scope change.” | Scope is about capability/outcome, not hour count. | Note if it adds behavior; assess proportional impact. |
| “Clarification doesn’t require updating estimates.” | Edge cases or hidden quality needs can demand major effort. | Update forecasts and dependencies transparently. |
| “Agile allows changing anything anytime without management.” | Unprioritized changes drive up WIP, scatter focus, and raise risk. | Maintain intake policies and negotiate goals/priorities. |
| “The Sprint started so we cannot clarify requirements.” | Scrum runs on learning; scope can be clarified and negotiated mid-Sprint. | Protect Sprint Goal and DoD; update Sprint Backlog. |
| “Just lower quality criteria to hit the deadline.” | Increments failing DoD are not Done and carry severe risk. | Trade optional scope, never cut mandatory obligations. |
| “Splitting tickets solves scope creep.” | If every request gets done regardless of priority, total scope still grows. | Manage value, capacity, and decisions; splitting tickets only aids visibility. |
| “Only the Product Owner may ask clarifying questions.” | Developers, testers, and stakeholders must actively spot ambiguity. | Discuss across perspectives; authorized owners confirm business rules. |
| “Call a bug a new feature to push it to next Sprint.” | If committed behavior is broken, marking it Done misrepresents reality. | Classify defect and DoD impact; surface incomplete status honestly when needed. |

### 11.1. Do Not Turn Classification into Semantic Battles

Two people may disagree whether something is “clarification” or “expansion” because the initial commitment was too vague. In that moment, arguing over labels rarely helps. Instead:

1. Reconfirm agreed goals and evidence.
2. Write out the specific behavior needed and newly proposed parts.
3. Assess real effort, risk, and value.
4. Decide openly whether to build now or move to the backlog.
5. Improve how boundaries are phrased on future items.

**Labels serve decisions**, never tools to pin blame on either requesters or builders.

## 12. Measuring Adaptive Requirements Management

Success should not be measured by “having the fewest requirement changes.” Teams close to users who learn fast often record many valuable adjustments. Look simultaneously at **value**, **delivery capability**, **quality**, and **transparency**.

| Signal | Question | Interpretation |
| --- | --- | --- |
| **Product outcome** | Do new requirements help users achieve better results? | Inspect enrollment completion, task time, real feedback. |
| **Clarification time** | How long from raising a key question to getting a decision? | Long waits often signal coordination bottlenecks. |
| **Mid-flight item change rate** | Are many new capabilities added after work starts? | Inspect root cause: useful learning, unclear backlog, or scattered priorities? |
| **Work item age / cycle time** | Do items drag out due to continuous expansion? | Use consistent measurement bounds; avoid blaming requesters reflexively. |
| **WIP and throughput** | Is too much work in progress while little reaches Done? | Supports tightening intake policies and slicing smaller. |
| **Defects and rework** | Are behaviors misunderstood, missing criteria, or reworked repeatedly? | Improve example discussions and early feedback. |
| **Idea-to-feedback time** | Does the team validate hypotheses in time? | Ship appropriate small slices instead of waiting for huge feature sets. |

For example, a team routinely expanded “course enrollment” into enrollment + payment + notifications + reporting, leaving items open for 30 days. The team tried splitting capabilities into valuable slices while testing mandatory edge cases per slice. If cycle time drops, software gets verified earlier, and quality holds steady, that signals meaningful improvement.

Never use “change request” counts or story points to **rank individuals**. Numbers skew easily by how work is split and discourage people from surfacing new facts.

## 13. Classification and Decision Exercises

### Exercise 1 — Classifying Individual Proposals

Current item: **“Logged-in customers book an available consultation slot and receive confirmation on the web”**. Agreed rules: no double-booking, data persisted accurately, UI usable across supported web viewports. Excluded: rescheduling/canceling, payments, SMS, native mobile apps.

Classify the following proposals into **clarification**, **expansion**, **bug fix/quality**, or **needs further inquiry**:

1. When two customers click the last open slot simultaneously, only one booking confirms.
2. Allow customers to reschedule up to 24 hours before the appointment.
3. A customer clicks Confirm twice and sees two identical bookings in records.
4. Staff want to book on behalf of walk-in customers without accounts.
5. Error message must state clearly that the slot was just taken by someone else.
6. Product needs a dedicated iOS app for the same flow.
7. Database schema design must change to preserve transaction consistency.

**Suggested answers:**

| Case | Reasonable Classification | Explanation |
| --- | --- | --- |
| 1 | Clarification / quality | Upholds committed no-double-booking constraint. |
| 2 | Expansion | Adds appointment-change flow outside current scope. |
| 3 | Bug fix | System breaks existing constraint; fails completion bar. |
| 4 | Expansion | Adds new role and registration mechanism. |
| 5 | Clarification, needs copy confirmation | Details failure-state phrasing within existing flow. |
| 6 | Expansion | Adds uncommitted channel and deployment platform. |
| 7 | Implementation work change | Requires impact review yet adds no user capability itself. |

### Exercise 2 — Negotiating Scope Mid-Sprint

**Context:** the team’s Sprint Goal is “users complete a free course enrollment.” Mid-Sprint, business asks to add payments and automated emails. Meanwhile QA finds two concurrent enrollment requests can exceed seat capacity.

Draft a discussion plan with the Product Owner covering:

1. Which work is required for the Sprint Goal and DoD?
2. Which requests are additions to prioritize later?
3. What technical impacts must Developers evaluate?
4. If effort grows, which parts of the Sprint Backlog can be negotiated?
5. Which evidence must be shared to avoid falsely reporting Done?

**Reference direction:** preventing overbooking is mandatory for valid enrollment and must be clarified and verified. Payments and email are new capabilities, best split and ordered by value rather than auto-added to the Sprint. If concurrency fixes cost more than estimated, collaborate with the Product Owner to adjust scope while preserving the Sprint Goal and DoD. Sprint Review should demo completed behavior alongside disclosed boundaries.

### Exercise 3 — Writing Boundaries for a User Story

Pick the user story **“Learners browse a list of suitable courses”** and write:

- One verifiable user outcome.
- Three acceptance criteria (including at least one error or empty-data case).
- Two capabilities explicitly **out of scope** for this item.
- One open question for Product Owner confirmation.
- One signal showing an incoming request is **expansion** rather than just clarification.

Then discuss **adding a language filter**: if initial goals and criteria already committed to language filtering, it may be clarification; if only basic list display was committed, it may be a new capability. Conclusions must rest on **specific commitments and context**.

### Exercise 4 — Designing a Change-Intake Policy in Kanban

Design a short policy for a team with columns **Ready → In Development → Testing → Done**:

1. Who receives new requests and captures their value?
2. When are active item criteria updated?
3. When is a new item created for added capabilities?
4. What happens if WIP is already at its limit?
5. How do you ensure blockers or defects failing DoD never slide into Done?

**Hint:** define classification rules, prioritization owner, clear WIP limits, explicit criteria for expedited work, and Done conditions rooted in verified software.

## 14. Checklist When a New Requirement Surfaces

Before accepting work or altering plans, verify:

- [ ] **Scope reference level** identified: product, release, Sprint, or item.
- [ ] Reviewed **user goal** and agreed outcomes.
- [ ] Described new behavior with verifiable examples or criteria.
- [ ] Separated **what is mandatory for correctness/DoD** from **optional new capabilities**.
- [ ] Checked impact on effort, dependencies, quality, and schedule.
- [ ] If scope changed, aligned with authorized owners on priority and trade-offs.
- [ ] Updated Product Backlog / Sprint Backlog or workflow accordingly.
- [ ] Communicated clearly what happens now, what waits, and what stays excluded.
- [ ] Defined evidence showing the change achieves the desired outcome.
- [ ] Mandatory security, authorization, and quality requirements remain intact.

Checklists never replace direct conversation. For tiny changes, a few questions suffice; for big or risky changes, record decisions, owners, and verification plans clearly.

## 15. Takeaways

**Requirements clarification** helps teams understand and verify agreed behavior accurately. **Scope expansion** adds new capabilities, users, outcomes, or boundaries. **Implementation work changes** can add effort even without expanding features. **Fixing bugs and meeting Definition of Done** are quality duties, never optional items trimmed to polish progress reports.

In Agile, the goal is not blocking all change—it is **welcoming change with grounded evidence and transparent decisions**: keep user value central, clarify with examples, manage the backlog by priority, protect quality, and ship small Increments to learn fast.

### Key Terms

| Term | Meaning |
| --- | --- |
| **Requirement clarification** | Clarifying behavior, rules, or criteria of a need already within agreed boundaries. |
| **Scope expansion** | Adding capabilities, users, flows, or outcomes beyond agreed boundaries at a given scope level. |
| **Scope creep** | Unmanaged scope growth without transparent adjustments to priority, cost, or commitments. |
| **Product Backlog** | An emergent, ordered list of work needed to improve the product. |
| **Sprint Goal** | The single overarching objective for a Sprint, guiding Scrum Team selection and adaptation. |
| **Acceptance criteria** | Item-specific conditions verifying expected behavior. |
| **Definition of Done (DoD)** | Shared quality standards defining when an Increment is complete. |
| **Backlog refinement** | Ongoing activity to clarify, break down, and add detail to Product Backlog Items. |
| **Vertical slice** | A product-capability slice spanning necessary layers to create usable behavior. |
| **WIP (Work in Progress)** | Count of items started but not yet finished. |
| **Cycle time** | Elapsed time from starting work to completion per team measurement conventions. |
| **Spike** | A scope- or time-bounded discovery/verification activity to cut uncertainty before deciding. |
