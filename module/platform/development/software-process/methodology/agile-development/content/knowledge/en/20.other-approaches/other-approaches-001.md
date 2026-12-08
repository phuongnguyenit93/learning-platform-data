# Crystal and Choosing Practices by Team Size and System Criticality

## 1. Why Is There No Single Agile Process Suitable for Every Team?

A **5-person** team experimenting with a course search interface and an organization with **multiple coordinating teams** operating a payment service do not face the same problem. Both need early feedback, value creation, and continuous improvement, yet their levels of coordination, decision traceability, testing, and risk management can differ significantly.

If you copy a multi-step approval process verbatim for a small team, work can slow down due to disproportionate ceremony. If you use the same informal verbal communication mechanism of a small team for a large product with severe risks, critical dependencies and decisions can be missed.

**Crystal** is a family of Agile software development methodologies associated with **Alistair Cockburn**, emphasizing that the way work is organized should adapt to **people, team size, and the severity of consequences if the system fails**, rather than forcing one uniform process onto every project.

The central idea is not picking a nice color and following templates one by one. A team needs to ask:

1. **How many people must coordinate** to produce working software?
2. **If the software is wrong or unusable, how severe are the real-world consequences?**
3. **What minimal practices** help the team deliver a reliable product, communicate effectively, and learn from feedback?
4. **What evidence** shows that the current way of working is still suitable, or needs adjustment?

In the **AGILE_DEVELOPMENT** module, Crystal adds another perspective alongside learning user stories, backlog, Scrum, Kanban, XP, and flow metrics: **choose not only what work to do, but also the coordination approach and level of control suited to the system's conditions**.

> **Key takeaway:** Crystal does not promote making a process as lightweight as possible at all costs. The goal is **light enough for fast feedback and rigorous enough to protect against real risks**.

## 2. Crystal Is a *Family of Methodologies*, Not a Single Formula

### 2.1. Why Are There Multiple Crystal Variants?

Crystal is often described as a **family of methodologies** with names such as **Crystal Clear, Crystal Yellow, Crystal Orange, Crystal Red**, and other variants. They are not software versions upgraded from lower to higher tiers. Each name suggests an approach suited to contexts with **different coordination demands and levels of criticality**.

Choosing a variant is not as simple as "the company has 30 employees so use color X." What matters is **the number of people directly coordinating for the product scope**, the nature of the risks, team structure, communication ability, technical capability, and verification obligations.

In the spirit of Crystal:

- **People and real interactions matter:** skills, trust, communication distance, and working environment affect how well a process works.
- **Frequent delivery of software:** runnable capability helps test assumptions and gather early feedback.
- **Reflective improvement:** the team periodically examines what needs to change in how it works.
- **Proportionality of ceremony and documentation:** systems with higher consequences may require tighter controls and stronger evidence.
- **Do not assume every project is the same:** the way of working must be designed for the context, not merely by renaming roles or meetings.

### 2.2. What Crystal Does Not Automatically Prescribe

Crystal does not mean that every team must:

- Run fixed two-week Sprints with a Product Owner and Scrum Master as defined by Scrum.
- Use the same set of Kanban columns or the same WIP limit.
- Write every requirement in the exact user story template.
- Use a specific tool, programming language, or testing framework.
- Avoid writing documentation, architecture notes, safety controls, or approval workflows.

A team can use practices from Scrum, Kanban, XP, or risk management techniques to **complement** its Crystal way of working. However, when combining them, it should make explicit what is used, for what purpose, and who is accountable; "Crystal flexibility" should not be used as an excuse to drop quality standards.

### 2.3. A Methodology Is Judged by Results, Not by Its Name

A team can call itself "Crystal Clear" and still:

- Deliver software only after many months before checking with users.
- Be unable to state who decides priorities.
- Have no way to detect integration defects.
- Be afraid to speak up when a capability does not meet completion conditions.

The methodology's name does not fix those problems. What needs to be observed is **whether the software is usable, whether risks are controlled, whether information reaches the right people, and whether the team improves based on feedback**.

## 3. Two Crucial Axes: Team Size and Criticality

### 3.1. The Size Axis: Number of People Who Must Coordinate

In common descriptions of Crystal, small teams are associated with "lighter" variants like Crystal Clear; as headcount grows, variants like Yellow, Orange, or Red reflect the need to organize tighter coordination.

| Coordination Scale | Typical Risks | Practices Whose Demand Usually Increases |
| --- | --- | --- |
| **Small team** | Information stays with a few individuals, personal dependencies, lack of testing. | Direct communication, shared understanding of goals, frequent software delivery, knowledge sharing. |
| **A few teams or one large team** | Divergent API contracts, handoffs, and priority conflicts. | Ownership boundaries, interface decisions, integration cadence, asynchronous communication practices. |
| **Many coordinating teams** | Cross-team dependencies, breaking changes, complex environments and releases. | Cross-team coordination, integration architecture, dependency management, verification evidence, and clear release mechanisms. |

Size should count **the people who must closely coordinate to complete the work**, not simply total company headcount. A 200-person organization with one product owned by a 6-person team still exhibits small-team characteristics; conversely, 8 people distributed across multiple organizations with hard dependencies may need additional coordination mechanisms.

### 3.2. The Criticality Axis: Consequences When the System Fails

In the classification associated with Crystal, one scale is commonly presented with the letters:

| Symbol | Illustrative Consequence of Failure | Example for Reflection |
| --- | --- | --- |
| **C — Comfort** | Loss of comfort or minor inconvenience; limited impact within the considered context. | A course filter loads slowly in a prototype with non-critical data. |
| **D — Discretionary money** | Loss of discretionary money or resources; damage does not threaten essential operations. | A recommendation experiment reduces the effectiveness of a small campaign. |
| **E — Essential money** | Loss of essential financial resources or threat to critical operations. | Incorrect payment/accounting causes severe business loss. |
| **L — Life** | Risk of harm to human life. | Software controlling a safety-critical function of a medical device. |

The labels above are a **classification model for discussion**, not a safety certification, legal scale, or exact measurement applicable to every organization. Classification must be based on **the plausible consequences if the system fails**, not on a gut feeling that "this feature is important."

For instance, a course screen may be very important for growth, yet a bug in a demo only causes inconvenience. An API few people see can still have severe impact if decisions involve payments or private data.

### 3.3. "Criticality" Is Different from "High Priority"

Three questions are easily confused:

- **Business value:** if completed, what value will it create or protect?
- **Urgency / Cost of Delay:** what happens if it is delayed by another week?
- **Criticality:** if the function fails in a plausible way, how severe is the damage?

For example, an admissions banner needed before tomorrow evening has **high urgency**, yet a display bug may cause only minor harm. A mechanism for storing financial records may **change infrequently**, yet an error carries severe consequences; it requires commensurate controls even when it is not the PBI prioritized for a new feature.

**Do not substitute backlog priority scores for failure-consequence assessment.** Nor should you use a Crystal label to declare on your own that security, privacy, or compliance obligations have already been controlled.

### 3.4. Consequences Depend on Usage Context

The same feature can carry different levels of consequence depending on the environment:

| Context | If a Failure Occurs | What Must Be Assessed |
| --- | --- | --- |
| Topic filter in a prototype with fake data | Test users pick the wrong filter. | Low impact; check experience and gather early feedback. |
| Real course enrollment | Learners may lose a seat or receive duplicate confirmations. | Data consistency, access permissions, error-handling mechanisms. |
| Tuition collection and refunds | Wrong amount, double-recorded payment, or inability to reconcile. | Financial loss, integration contracts, security, audit, and recovery. |
| Clinical decision support system | A wrong output could harm a patient. | Safety hazard analysis, independent verification, applicable domain regulations. |

Severity must be evaluated **by how the system is actually used**, deployment scope, and potential for harm—not by industry name alone. Educational systems still handle personal data and safety obligations; label C or D is no excuse to skip appropriate controls.

## 4. Understanding Crystal Colors Without Mechanical Application

### 4.1. Commonly Encountered Variant Names

Introductory materials often map colors to approximate coordination sizes as follows:

| Common Name | Illustrative Scale Often Mentioned | Mindset |
| --- | --- | --- |
| **Crystal Clear** | Small team, often around **6–8 people or fewer** in some descriptions. | Close communication, frequent product delivery, minimal ceremony while keeping technical controls. |
| **Crystal Yellow** | Larger group, often described around **a couple dozen people or fewer**. | Needs clearer coordination roles, information flow, and communication touchpoints. |
| **Crystal Orange** | Scale of **several dozen people** with multiple dependent workstreams. | Increased need for team coordination, architectural decisions, integration cadence, and communication. |
| **Crystal Red and larger variants** | Development organization with **more people/teams**. | Higher structure and dependency governance, while still needing early feedback and improvement. |

**Headcount ranges are only reference illustrations, not mandatory boundaries or an official formula required to use a Crystal name.** Different Crystal writings and implementations may describe different thresholds. Team size cannot determine a methodology without considering criticality, experience, geographic distribution, dependencies, and verification requirements.

A 7-person team building a life-critical device **should not choose a "lightweight process" merely because it is small enough to be called Clear**. Conversely, 30 people doing relatively independent work may not need to copy every ceremony of a tightly coupled large project.

### 4.2. Color Is Neither a Quality Scale Nor a Maturity Level

It is incorrect to conclude:

- "Red is more advanced than Clear, so a mature company must use Red."
- "Clear means no documentation and no testing."
- "The darker the color, the more meetings you must add."
- "A product with high financial risk only needs a darker color selected."

Variant names only help **design a methodology for the context**. A mature team may use a very light approach when consequences are low and interactions are effective; a small team still needs traceability records and strict verification when building a high-risk system.

### 4.3. Two-Axis Selection Model

~~~mermaid
flowchart TD
    A["Define product and team boundaries"] --> B["Assess coordination scale"]
    B --> C["Assess consequences of failure"]
    C --> D{"Current scale / criticality?"}
    D --> E["Small, low consequence: close communication, low ceremony"]
    D --> F["Large, low consequence: add coordination and contracts"]
    D --> G["Small, high consequence: add controls and evidence"]
    D --> H["Large, high consequence: both coordination and assurance"]
    E --> I["Trial a suitable set of practices"]
    F --> I
    G --> I
    H --> I
    I --> J["Deliver software, observe, improve"]
    J -. "Re-evaluate when context changes" .-> A
~~~

This is a **decision-making** diagram, not a color-assignment algorithm. Even after picking a Crystal name, the team must still specify **concrete processes and required evidence**.

## 5. Decision Matrix: What to Add When Scale or Consequence Increases?

A practical working matrix:

|  | **Relatively Low Failure Consequence** | **Relatively High Failure Consequence** |
| --- | --- | --- |
| **Small team** | Direct communication, sufficiently clear user stories, early demos/delivery, appropriate automated tests, short retros. | Still deliver early, but add risk analysis, verification criteria, specialist review, change traceability, and release controls per obligations. |
| **Many people/teams** | Clear ownership boundaries, integration contracts, backlog/dependency coordination, minimal searchable documentation, CI and integration cadence. | Combine cross-team coordination with risk governance, independent verification when needed, test evidence, configuration management and audit, controlled release/rollback. |

**Example:** a 5-person team exploring a course-search UI can work directly with learners, integrate daily, and update the backlog after small experiments. If that same team builds a tuition-collection feature with major financial impact, they must add reconciliation checks, access controls, audit trails, and an appropriate rollback procedure—**even though the headcount has not changed**.

### 5.1. What Scales with Team Size Is Not Just Meeting Count

When multiple teams build the same product, word-of-mouth easily becomes unreliable. Additional mechanisms may include:

- A shared, published place for the **Product Goal and priority order**.
- Owned API contracts, schemas, and compatibility policies.
- A way to announce changes affecting multiple teams.
- A shared Definition of Done and integration testing across related product areas.
- Commonly understood schedules/conditions for integration, release, and recovery.
- Rules for handling blockers and cross-team dependencies.
- Short architecture decision records for hard-to-reverse decisions.

If a meeting can be replaced by contract tests and clear announcements, do not keep the meeting just to prove "rigorous process." Conversely, a concise design document may be necessary if a decision affects multiple teams over a long period.

### 5.2. What Scales with Criticality Is the Confidence Level of Evidence

For serious risks, a team typically needs to raise confidence through:

- Analysis of consequences and failure scenarios.
- Verifiable acceptance criteria, including critical failure cases.
- Automated and manual testing matched to the risk type.
- Independent review or separation of duties when policy requires it.
- Version and configuration management, plus traceability from requirements/risks to evidence.
- Security, safety, privacy, and recovery checks.
- Release and monitoring procedures matched to impact level.

**No Agile method, including Crystal, automatically replaces safety standards, laws, or domain certification requirements.** For systems that can harm human life, teams must follow safety engineering processes and applicable standards, evaluated by qualified authorities.

## 6. Seven Properties Frequently Highlighted in Crystal Clear

Crystal Clear is the variant most clearly introduced in introductory texts. A set of **seven key properties** presented by Alistair Cockburn for a Crystal Clear environment includes: **frequent delivery, reflective improvement, osmotic communication, personal safety, focus, easy access to expert users, and a technical environment with automated tests, configuration management, and frequent integration**.

These should not be treated as a one-time checklist. Each property addresses a specific problem of learning speed, collaboration, or quality.

### 6.1. Frequent Delivery

The team puts usable software into the hands of people able to verify it **on a short, regular cadence**, instead of waiting months to connect components.

**Example:** first deliver an end-to-end free enrollment flow, without payment or SMS yet. Learners try using it; the team learns whether the "enrollment succeeded" state is easy to understand.

A "frequent" cadence must fit integration capability, risk, and user context; no fixed number of days is mandatory. **Delivery does not mean skipping testing.** For systems requiring release approval, teams can still produce verified Increments early and organize releases according to regulations.

### 6.2. Reflective Improvement

The team periodically looks back at:

1. What created value or reduced risk?
2. What caused waiting, rework, or misunderstandings?
3. What small change is likely to improve things?
4. How will we know whether that change helped?

**Example:** code review often takes four days because only one person has approval authority. The team tries adding a backup reviewer and agreeing on review conditions, tracking wait time and post-release defects.

The goal is **observable improvement**, not just holding a feedback meeting and leaving it at that.

### 6.3. Osmotic Communication

In a team sitting close together or sharing an appropriate collaboration space, members can **overhear and absorb relevant work context** without turning every piece of information into a separate meeting.

For example, a UI engineer overhears a discussion that an API changed how it reports full capacity and updates the notification before integration.

This concept **does not mean everyone must hear every conversation** or that work should be constantly interrupted. For distributed teams, equivalent mechanisms can be created: clear decision channels, pairing sessions, short demos, searchable change logs, just-enough design docs, and synchronous discussions when needed.

Sensitive information, user data, and access permissions must still be protected; not every detail should be broadcast widely.

### 6.4. Personal Safety

Members must be able to:

- Report that a plan is no longer feasible.
- Ask when they do not understand business rules or technical details.
- Raise security or quality risks.
- Take responsibility for mistakes and ask for help.
- Challenge high-impact opinions using evidence.

**Personal safety does not mean zero professional accountability.** The team must still adhere to DoD, security, and working agreements; however, people must not be humiliated or retaliated against for surfacing defects.

### 6.5. Focus

The team has the conditions to concentrate on **a few important outcomes**, limiting context switching and unfinished work. If managers constantly inject "urgent" requests, even a small team can lose its ability to deliver.

**Example:** when duplicate-enrollment testing fails, the team prioritizes fixing the bug and finishing the first slice instead of simultaneously starting advanced filters, a dashboard, and SMS.

Supporting practices include clear short-term goals, appropriate WIP limits, a policy for handling urgent work, and dedicated time for testing and integration.

### 6.6. Easy Access to Expert Users

The team needs a fast feedback channel from people who **truly understand the needs and related rules**, without forcing every question through too many handoff layers.

For instance, before deciding how to handle learners canceling past the registration deadline, Developers can speak with the Product Owner and course operations specialist to clarify examples, consequences, and who holds decision authority.

"Easy access" does not mean users must be online 24/7 or every engineer can request personal data arbitrarily. Teams can use scheduled clarification sessions, behavioral examples, test environments, and designated fast-response contacts.

### 6.7. Technical Environment

A lightweight way of working requires **reliable technical capability** so defects are not hidden:

- **Automated tests** verify critical behaviors.
- **Configuration management** tracks and reproduces versions and changes.
- **Frequent integration** surfaces conflicts and integration defects early.

These practices do not replace non-functional testing, security checks, or certification requirements when the system carries high risk. Yet without them, a team with great communication can still keep shipping broken software.

### 6.8. Summary of Effects

| Property | What Does It Protect? | Signs It Is Missing |
| --- | --- | --- |
| **Frequent delivery** | Early value feedback. | Only mocked demos; months with nothing runnable. |
| **Reflective improvement** | Ways of working improve through reality. | Recurring defects/waits with no actions after retrospectives. |
| **Osmotic communication** | Context shared at low cost. | Important API changes come as a surprise on integration day. |
| **Personal safety** | Risks surfaced on time. | People know about bugs but stay silent for fear of blame. |
| **Focus** | Ability to finish rather than start many things. | Many items in progress, very few Done. |
| **Access to expert users** | Accurate understanding of problems and business rules. | Decisions made on unverified assumptions. |
| **Technical environment** | Correctness, integration, and ability to change direction. | "Works on my machine"; regressions found late. |

## 7. Choosing Practices for a Small Team: Light Yet Accountable

Suppose **5 Developers and one Product Owner who also serves as business contact** build an internal prototype for searching courses. The consequence of an inaccurate filter is inconvenience; the prototype uses non-sensitive data.

The team can choose practices close to the spirit of **Crystal Clear**:

- Agree on one short-term value goal and one ordered backlog.
- Clarify behavior with examples; speak directly when questions arise.
- Co-review changes that affect multiple people.
- Integrate frequently and use appropriate automated tests.
- Deliver a usable slice to learn from test users.
- Update work status and impediments on a simple board.
- Periodically review quality, wait times, and user feedback.

**Not necessarily needed:** multiple intermediate approval boards, long minutes for every minor decision, lengthy daily sync meetings, or dozens of metrics nobody uses.

Still, the team needs:

- Version control and access permissions.
- Appropriate completion criteria / DoD.
- A way to handle failing tests.
- A clear decision-maker for priorities and business rules.
- Release and recovery conditions suited to the usage environment.

A small team is not exempt from mandatory standards simply because it chose a lightweight method.

## 8. When Multiple Teams Work on the Same Product: Adding Structure to Reduce Coordination Cost

Suppose the online learning platform grows to include **enrollment, payment, class management, notifications, and support services**, with around 30 people across several teams. The consequence of an unannounced API contract change can disrupt the entire user journey.

You cannot expect everyone to "overhear" each other's conversations. Teams must add **structured communication paths and evidence**:

### 8.1. Product Structure and Accountability

- One product direction and a conflict-free way to decide **cross-team priorities**.
- Owners of API contracts and architectural decisions affecting multiple teams.
- Points of contact to resolve blockers, incidents, and dependencies.
- Published integration schedules and scope.
- Quality policies applying to behavior spanning multiple services.

### 8.2. "Just-Enough" Documentation as Headcount Grows

Artifacts and records that commonly add value:

| What to Record | Problem Reduced |
| --- | --- |
| **API contracts, schemas, error codes** | Each team interpreting data and interactions differently. |
| **Short architecture decisions and rationale** | Key decisions forgotten as participants change. |
| **Dependency list and owners** | Blockers with no clear path to resolution. |
| **Integration scenarios, contract tests, regression suites** | Bugs appearing only at release time. |
| **Deployment, rollback, and incident policies** | Ad-hoc production changes or inconsistent incident response. |
| **Goals and value-slice delivery plans** | Each team optimizing its own feature while the overall journey remains unusable. |

Crystal does not demand "the longer the document, the better." **The cost of writing and maintaining documentation** should be proportional to the cost of misunderstanding, handoffs, or consequences of missing records. Outdated documentation is itself a source of risk.

### 8.3. How to Keep Coordination from Becoming Bureaucracy?

Teams can prioritize:

1. Machine-checkable contracts instead of repetitive manual check-in meetings.
2. Short architecture decisions with a link and an accountable owner.
3. Integrated slice demos on a sufficiently short cadence.
4. Clear blocker escalation paths instead of waiting through layers of management.
5. A small set of metrics tied to quality and value flow.

If growing from 5 to 30 people only increases meeting counts, integration defects may still happen; **added structure must produce better information or reduce risk, not merely create an activity trail**.

## 9. When Failure Consequences Are High: Never Use "Agility" to Drop Controls

### 9.1. From Consequence Descriptions to Verifiable Risks

Suppose the product includes tuition collection. Potential risks include:

- A payment is recorded as successful twice.
- A user is charged, but the system does not confirm enrollment.
- Retries create duplicate transactions.
- Payment details or personal data are accessed without authorization.
- Inability to reconcile or issue refunds per policy.

Saying "this is criticality E, write more documentation" is not enough. The team must identify **each failure scenario**, its impact, required controls, test evidence, and decision owner.

| Risk | Reference Control | Evidence to Inspect |
| --- | --- | --- |
| **Duplicate transactions** | Idempotency, data constraints, and proper retry rules. | Repeated-request tests, concurrency tests, reconciliation. |
| **Incorrect payment records** | Consistent transactions, state tracking, and recovery. | Integration tests, timeout scenarios, recovery drills. |
| **Unauthorized access** | Authentication, authorization, data isolation. | Security tests, permission reviews, appropriate access logs. |
| **Partner contract changes** | Versioning, contract tests, compatibility mechanisms. | Contract test suite and integration results. |
| **Post-deployment defects** | Observability, alerting, rollback, and incident response procedures. | Recovery drills/checks when required by risk. |

The techniques above are examples, not a guarantee of safety for every system; qualified specialists must choose controls commensurate with risks and applicable standards.

### 9.2. Life-Safety Systems Require Domain-Specific Engineering Approaches

At level **L — Life**, consequences can include injury or death. A team must apply **risk management processes, verification/validation, traceability, hazard analysis, and appropriate industry standards**, depending on the domain and applicable law.

**You cannot simply pick "Crystal Red" or "Crystal Clear with extra tests" and treat safety requirements as satisfied.** Strict requirements may demand independent assessment, formal evidence, change control, and sign-off. Crystal can supply collaborative mindset and short feedback loops **within** the required safety engineering framework, but it does not replace that framework.

### 9.3. More Evidence Does Not Mean Slowing Change Forever

A team can be both rigorous on quality and fast on feedback by:

- Splitting small yet meaningful pieces of behavior to verify.
- Automating tests and traceability where appropriate.
- Clarifying failure scenarios and risks early rather than waiting until project end.
- Checking cross-team contracts frequently.
- Using test environments and safe data to lower risk before release.
- Distinguishing a **verified Increment** from the **decision to open broad usage** when the organization requires release gates.

The goal is **reducing learning delay without dropping necessary safeguards**.

## 10. End-to-End Scenario: Choosing a Crystal Approach for an Online Learning Platform

### 10.1. Phase A — Five People Testing Course Search

**Hypothetical context:**

- 5 people directly building and testing the product.
- Learners use a trial version with non-sensitive data.
- Main functionality is searching and filtering the course catalog.
- If the filter fails, the consequence is mainly inconvenience and lost time during trials.
- Business experts can meet with the team weekly or when questions arise.

The team considers an approach close to **Crystal Clear**. They:

1. Choose the goal "test learners can find a suitable course using basic filters."
2. Record capabilities in a backlog, prioritizing small observable slices.
3. Set up CI and key tests for the filter.
4. Deliver a trial build early and observe how users interact.
5. Improve weekly based on real results and obstacles.

The team **does not need to invent titles like Scrum Master or Sprint** if it is not using Scrum. It still needs clear accountability for priority, quality, and outcomes.

### 10.2. Phase B — The Product Adds Real Enrollment Flow

The product expands: logged-in learners can self-enroll in free courses with open seats. If the feature malfunctions:

- Learners can receive duplicate confirmations.
- The system can overbook past capacity.
- Others may see unauthorized enrollment data.
- Support staff must fix data manually.

Team headcount **may still be just 5 people**, yet the consequence level is completely different from the demo. The way of working must add controls:

| What Sufficed for the Prototype | What Must Be Added for Real Enrollment |
| --- | --- |
| Observing filter interactions on fake data. | Testing permissions, capacity, network errors, duplicate enrollment, and data consistency. |
| Quick fixes if display is wrong. | A recovery policy when enrollment data becomes corrupted. |
| Verbal discussion of most rules. | Writing critical rules down as testable examples. |
| Low-risk prototype release. | Access control, review, and verification in a realistic environment per policy. |
| Mainly measuring course search capability. | Measuring enrollment completion rate, data errors, support handling time, and reliability. |

**Lesson:** you do not necessarily change colors just because team size stayed the same, yet **verification rigor and safety boundaries must change when consequences change**.

### 10.3. User Story and Risk Examples

**User story:**

> As a logged-in learner, I want to enroll in a free course with available seats so that I can join on my own without asking support staff.

The team must align on behavior with the business authority:

~~~gherkin
Feature: Free course enrollment

  Scenario: Successful enrollment when seats are available
    Given learner A is logged in and not yet enrolled in course X
    And course X has at least one available seat
    When A confirms enrollment in course X
    Then the system saves exactly one active enrollment for A
    And A sees a success confirmation

  Scenario: Resubmitting a request does not create duplicate enrollment
    Given A already has an active enrollment for course X
    When A resubmits an enrollment request for course X
    Then the system does not create a second active enrollment
    And A receives the current enrollment status

  Scenario: Two learners compete for the last seat
    Given course X has only one seat remaining
    When two eligible learners confirm enrollment concurrently
    Then at most one new enrollment is confirmed
    And the number of active enrollments does not exceed capacity

  Scenario: Unauthorized data access
    Given user B does not have permission to view A's enrollment
    When B requests to read A's enrollment details
    Then the system denies access
~~~

These scenarios are **behavioral examples**, not yet automated tests until wired to test code. Choosing a lightweight Crystal approach does not reduce the need for integration test evidence and permission checks when consequences can be serious.

### 10.4. Phase C — Multiple Teams and Payment Integration

After a growth phase, the product has around **30 people coordinating** across catalog, enrollment, payment, and support teams. A single cancellation feature may touch seat management, tuition reconciliation, refunds, and emails.

Teams must adjust **both axes**:

- **Increased scale:** API contracts, ownership, compatibility testing, release coordination, and dependency resolution must be clearer.
- **Increased consequences:** wrong payments or data loss can cause financial damage and legal/privacy exposure; controls and evidence must increase.

An approach to avoid:

> "Since we now have 30 people, from now on every change goes through four committees; no need to deliver small Increments anymore."

A more purposeful approach:

1. Agree on product boundaries, goals, and priority accountability.
2. Publish API contracts along with change policies and compatibility checks.
3. Deliver small, verifiable integrated slices.
4. Use regression/contract/security testing commensurate with risk.
5. Make dependencies and release conditions visible.
6. Inspect defect data, wait times, and user feedback to adapt.

### 10.5. What Changes and What Must Stay?

| Dimension | Phase A: Small Prototype | Phase B: Real Enrollment | Phase C: Multiple Teams + Payment |
| --- | --- | --- | --- |
| **Coordination scale** | Small. | Can remain small. | Larger, many dependencies. |
| **Failure consequence** | Mainly inconvenience. | Wrong data, lost seats, privacy. | Possible financial harm affecting many people. |
| **Communication** | Direct, continuous. | Direct + clear written record of key rules. | Searchable contracts/decision records, cross-team cadence. |
| **Verification** | Appropriate tests, trial observation. | Concurrency, permission, and integration tests. | Cross-service, reconciliation, security, recovery tests per risk. |
| **Delivery** | Frequent small prototypes. | Reliable enrollment Increments. | Integrated Increments, controlled releases when needed. |
| **Improvement** | Direct user feedback. | Feedback + data and operational defects. | Add cross-team flow metrics, end-to-end journey quality. |

What **does not change** are Agile values: collaboration, delivering working software, getting feedback, continuous improvement, and respecting users. What **must adapt** are the levels of coordination and control commensurate with scale and consequences.

## 11. Building a Minimal Practice Set for Your Situation

A team does not need to pick a methodology solely by color name. It can build a **practice decision table**:

| Need | Small Team / Low Consequence | When Scale or Consequence Increases |
| --- | --- | --- |
| **Goal and priority** | One short-term goal, ordered backlog, clear owner. | Align goals and dependencies across teams; transparent priority authority. |
| **Communication** | Direct conversation and short demos. | Record key decisions, contracts, and notification mechanisms. |
| **Requirement clarification** | Behavioral examples sufficient for the upcoming slice. | Add traceability of critical requirements/risks and verification criteria. |
| **Integration** | CI, code review, appropriate tests. | Cross-team contract tests and integration tests, release coordination. |
| **Quality** | Clear DoD / completion conditions. | Increase verification, review, and evidence commensurate with risk. |
| **Work tracking** | Simple board, low WIP, watch blocked items. | Visualize dependencies, work item age, and SLE across handoff chains. |
| **Release** | Safely put trial builds into use when ready. | Access controls, monitoring, rollback/audit plans when needed. |
| **Improvement** | Short retros, small changes. | Also evaluate cross-team bottlenecks and system incidents. |

### 11.1. Short Decision Template

~~~text
Product/Scope: Online course enrollment and management
Users: Logged-in learners and support staff
Coordination scale: 6 people directly, 1 external service
Notable failure consequences:
  - Enrollment exceeding capacity / duplicate records
  - Access permissions for learner information
  - Communication disruption with the course data service

Working approach:
  - Close communication and frequent demos like a small team
  - Capture business rules as verifiable examples
  - CI + concurrency integration tests + permission checks
  - API contract with the external service
  - An Increment is Done only when it meets agreed quality standards

Feedback policy:
  - Gather feedback from pilot learners after usable Increments
  - Review blockers, defects, and quality in periodic improvement sessions

Review triggers:
  - When team count grows, payments are added, risks change,
    or wait times/defects exceed acceptable levels
~~~

Do not turn this table into a multi-dozen-page document. **A single clear decision page** can be far more useful than a lengthy process manual nobody follows.

### 11.2. Defining Completion Conditions for Each Result Type

If a team uses Scrum, the **Definition of Done (DoD)** is the formal commitment for the Increment. If not using Scrum, the team should still maintain a **transparent completion policy** for work and product outputs.

An enrollment slice might require:

- [ ] Core behaviors and critical failure cases verified.
- [ ] UI, API, and data components work together.
- [ ] No duplicate enrollments or over-capacity bookings in mandatory test scenarios.
- [ ] Access permissions and personal data protected per policy.
- [ ] Required tests and reviews passed on the integrated build.
- [ ] Monitoring tools and affected API contracts/docs updated as needed.
- [ ] Evidence that the software is usable within the announced scope.

**Crystal creates no exception for quality.** If an important requirement is not met, be transparent and keep fixing it rather than flipping a status label to report completion.

## 12. Crystal, Scrum, Kanban, and XP: How Do They Differ and Complement Each Other?

| Perspective | Crystal | Scrum | Kanban | Extreme Programming (XP) |
| --- | --- | --- | --- | --- |
| **Central question** | What way of working to select and adapt by people, size, and criticality? | How to create value for complex problems via a framework of accountabilities, events, and artifacts? | How to define, manage, and improve flow? | How to develop software with fast technical feedback and high quality? |
| **Structure** | Family of methodologies; variants depend on context. | Scrum Team, Sprint, 5 events, 3 artifacts, and commitments. | Definition of Workflow, WIP management, flow metrics, and improvement. | Values, principles, and engineering practices. |
| **Feedback cadence** | Frequent delivery, reflective improvement. | Timeboxed Sprints plus Review/Retrospective. | Continuous flow and suitable feedback cadences. | Fast tests, integration, and frequent feedback. |
| **Scaling orientation** | Size and criticality are the two factors for choosing variants. | Does not use colors or a criticality matrix to classify variants. | Applies to many workflows; policies adapt to reality. | Focuses on software engineering capability; must adapt when scaling coordination. |
| **Quality control** | Increase verification rigor with consequences; choose suited techniques. | Formal DoD for the Increment. | Started/Finished policies and state transition conditions. | TDD, refactoring, CI, pairing, and related techniques. |

### 12.1. Can They Be Combined Without Ambiguity?

For instance, a 7-person Scrum Team can:

- Use **Scrum** for Product Goal, Sprint Goal, Sprint Planning, Review, and DoD.
- Use **Kanban** on the Sprint Backlog to limit WIP and see blocked items.
- Use **XP** for TDD, CI, pair programming, and refactoring.
- Use **Crystal thinking** to ask whether these practices fit current team scale and system consequences.

The team must make clear **which parts are required by the Scrum framework being applied** and which practices are optional additions. If claiming to use Scrum while arbitrarily dropping its accountabilities or artifacts, do not describe it as "full Scrum" merely because the combined name sounds reasonable.

### 12.2. No Methodology Replaces Understanding the Product

A set of ceremonies cannot tell a team what learners need if it never gets user feedback. A green test pipeline does not prove a solution is valuable if nobody uses the feature. Conversely, positive user feedback does not compensate for corrupted data or broken access controls.

**Choosing a methodology is a means** to create value, maintain quality, and learn under current conditions—not an end in itself.

## 13. Distributed Teams and Hard-to-Share Knowledge: How to Adapt Crystal?

A 6-person team across three time zones can face a very different **communication cost** from six people in the same room. Osmotic communication reminds us that good communication often happens naturally, yet you cannot rely on chance conversations when hours barely overlap.

### 13.1. Creating Alternatives to Osmotic Communication

| Risk | Lightweight Practice to Try |
| --- | --- |
| Technical decisions lost after a call | Record the decision and brief rationale in a shared searchable location. |
| API changes unknown to dependent teams | Use contract tests, changelogs, and channels notifying the right people. |
| New members struggle to understand the product | Maintain behavioral examples, run/test guides, and pairing. |
| People needed for answers are in another time zone | Publish expected response windows, backup contacts, and full-context questions. |
| Too many meetings disrupt focus | Distinguish topics needing synchronous discussion from async updates. |
| Security/privacy bugs posted to public channels | Define dedicated channels and access permissions for sensitive data. |

### 13.2. Not Every Problem Is Solved by Chat Tools

A chat channel full of messages without a final decision can be harder to follow than a brief document. For important and long-lived matters, **record conclusions in a searchable place**. For complex or sensitive discussions, hold a conversation with the relevant people, then summarize the decision and next steps.

How "lightweight" an approach is must be judged by **communication cost and real decision quality**, not by having the fewest documents.

## 14. Evaluating Whether the Chosen Method Still Fits

Crystal emphasizes **reflective improvement**, so choosing a way of working is never a one-time decision.

### 14.1. Tracking Results and Coordination Cost

| Signal | Question to Ask | Note |
| --- | --- | --- |
| **Increment / usability** | What actually working product behavior was delivered? | Do not count prototypes or unintegrated code as completed Increments. |
| **Time to feedback** | How long from idea to learning something important? | Fast feedback from the wrong audience can mislead. |
| **Cycle time / work item age** | Where are items blocked and waiting longest? | Agree on Started/Finished boundaries. |
| **WIP and throughput** | Is too much work half-done or too little finished? | Do not treat ticket count as value; depends on work splitting. |
| **Defects and rework** | Which discrepancies recur, and are they found early or late? | Avoid using defect counts to blame individuals. |
| **Cross-team wait time** | At which step do contracts, environments, and decisions stall? | Look for causes across the whole value chain, not only inside one team. |
| **Traceability and recovery** | Is there enough evidence to understand changes and recover from incidents? | Required rigor scales with criticality. |
| **User outcome** | Do users complete tasks better and are risks reduced? | Check baseline data and external factors. |
| **Team health** | Is there overload, constant interruption, or fear of speaking up? | Use such information respectfully and confidentially. |

### 14.2. Example of Analyzing Results Without Jumping to Causation

A small team has illustrative data:

- Before improvement, median cycle time for similar slices was **9 days**.
- After adopting contract tests and early review, median cycle time was **6 days**.
- Integration defects found after handoff also fell.

This may be a positive signal, yet you must check **whether work types/sizes, risk level, Definition of Done, and team size remained comparable**. If the later period contained mostly easier work, you cannot attribute all improvement to the method.

### 14.3. Signs It Is Time to Adjust the Method

- The product moves from prototype to processing transactions or critical data.
- The number of coordinating teams grows and API contracts become a main source of bugs.
- New verification, reporting, or certification obligations appear.
- The team shifts from co-located to distributed.
- Items frequently stall because decisions lack a clear owner.
- Post-release defects rise even as throughput increases.
- Users do not gain value even though the work board looks smooth.

Not every signal requires changing "Crystal colors." Sometimes **a single small improvement in testing, decision ownership, or integration policy** is enough.

## 15. Practical Process to Choose and Tune a Way of Working

### Step 1 — Clarify the Product and Desired Outcomes

State the users, product boundaries, value goals, and capabilities to deliver. Avoid starting with "we must use Crystal Orange" before understanding the problem.

### Step 2 — Count the **Actual Coordination Scale**

Who must communicate to build the right software? One team or multiple teams? Which decisions require shared understanding? Is the team distributed or dependent on external vendors?

### Step 3 — Assess Consequences of Failure Scenarios

List what could go wrong and affect users, money, data, operations, or life. Verify with business, security, safety, and legal authorities when needed. Do not equate feature "priority" or revenue alone with criticality.

### Step 4 — Establish the Core Practices

Preserve opportunities for early feedback, working software delivery, effective communication, safety to raise concerns, focus, and a technical environment supporting quality.

### Step 5 — Add Coordination and Verification Along Both Axes

As scale rises, add contracts, owners, and coordination mechanisms. As consequences rise, add risk management, testing, traceability, and controls. Additions must have **a reason, an owner, and evidence**.

### Step 6 — Trial the Method on a Deliverable Value Slice

Pick a small yet meaningful slice, apply quality policies, and deliver to appropriate validators. If the work is only an exploratory spike, state learning results honestly rather than calling it a functional Increment before it is usable.

### Step 7 — Inspect and Adapt

Rely on defects, feedback, wait times, WIP, dependencies, and input from the people doing the work. If an added meeting does not solve a coordination problem, replace or drop it. If current tests miss severe bugs, increase verification rather than keeping a practice merely for the color name.

~~~mermaid
flowchart LR
    A["Goals & users"] --> B["Coordination scale"]
    B --> C["Consequences of failure"]
    C --> D["Select practices & controls"]
    D --> E["Deliver verified slice"]
    E --> F["Measure value, flow, and quality"]
    F --> G["Reflective improvement"]
    G -. "Context and risks change" .-> B
~~~

## 16. Common Anti-Patterns When Applying Crystal

| Anti-Pattern | Consequence | Adjustment |
| --- | --- | --- |
| **Choosing a color solely by company headcount** | Fails to reflect actual team coordination scale. | Define product boundaries and directly dependent people. |
| **Mistaking darker colors for higher maturity** | Adds unnecessary overhead for small teams. | Choose structure level based on communication cost and risk. |
| **Small team needs no documentation or tests** | Knowledge lost, bugs hard to catch, operational risk rises. | Record essentials and apply commensurate verification. |
| **High failure consequences but still using demo-grade process** | Insufficient safety or quality evidence. | Manage risks, tighten checks, and follow domain standards. |
| **More people automatically means more meetings** | Context switching rises without reducing contract defects. | Use docs, contract tests, and clear decision channels. |
| **Treating user feedback as a substitute for technical review** | Liked features that are unreliable. | Combine outcomes, acceptance criteria, and quality testing. |
| **Counting story points or tickets as the sole metric** | Optimizing numbers without seeing value or bugs. | Measure Increments, outcomes, flow, and quality. |
| **No clear priority authority** | Conflicting stakeholder asks force constant context switches. | Designate an owner accountable for value and backlog order. |
| **Applying co-located habits unchanged to distributed teams** | Decisions missed, dependencies blocked. | Build async channels and record key decisions. |
| **Delivering only prototypes and claiming value delivered** | Users cannot really use it; integration risk arrives late. | Distinguish exploratory experiments from standard-compliant Increments. |
| **Changing everything after one defect** | Adds instability; impossible to tell which change worked. | Try small improvements, measure results, control risks. |
| **Avoiding risk management because "Agile must be light"** | Can cause financial, privacy, or safety harm. | Keep mandatory obligations intact; adapt how they are fulfilled. |
| **Copying Crystal Clear as a fixed recipe** | Ignores differences in criticality, team makeup, and dependencies. | Tailor based on evidence and review periodically. |

## 17. Practice Exercises

### Exercise 1 — Choosing an Approach Along Two Axes

Consider four situations:

| Situation | Coordination Scale | Consequence if Broken |
| --- | --- | --- |
| A — Course filter prototype with fake data | 5 people | Mainly inconvenience, easy recovery. |
| B — Real tuition collection system | 5 people | Can cause financial loss and data risk. |
| C — Course info pages across multiple editorial/engineering teams | 35 people | Mainly affects UX and operational efficiency. |
| D — Multi-team platform handling critical transactions | 35 people | Severe financial and privacy consequences. |

**Task:** for each situation, name minimal coordination and verification practices. Should a Crystal color be chosen by headcount alone?

**Suggested answer:**

- **A:** close communication, frequent small trial deliveries, basic tests, and user feedback.
- **B:** despite small size, increase review, transaction/reconciliation tests, security, traceability, and recovery per policy.
- **C:** clarify contracts/contacts, integration cadence, and communication paths; avoid unnecessary approvals.
- **D:** requires **both** cross-team coordination and strict quality/risk controls.

Method cannot be inferred from headcount alone; consequences, dependencies, and applicable requirements must also be evaluated.

### Exercise 2 — Distinguishing Criticality from Priority

A team has two tasks:

1. Deliver an admissions banner before tomorrow's event.
2. Fix a duplicate-payment recording risk in an infrequently changed feature where real risk exists.

**Questions:**

- Which item has high schedule urgency?
- Which item carries severe failure consequences?
- Can a feature value score alone determine verification rigor?
- If a payment incident is currently happening, who must be notified and which procedure applies?

**Hint:** the banner has a clear deadline but not automatically high criticality; a payment bug can cause major losses and needs commensurate controls and incident response. Priority and criticality are **two distinct decision dimensions**; real incidents must follow policy.

### Exercise 3 — Picking Crystal Clear Practices for a Small Team

A 6-person team builds an internal product with low failure consequences. However, they:

- Integrate only once a month.
- Have no automated tests.
- Let users see demos only after three months.
- Feel afraid to report when estimates were wrong.

**Task:** choose four changes tied to Crystal Clear properties and state evidence to check effectiveness.

**Hint:** increase frequent integration and automated tests, deliver small slices to users regularly, build safety to speak up, and run reflective improvement with concrete actions. Measure time to feedback, integration bugs, work item age, and usable Increments.

### Exercise 4 — Growing from One Team to Three Teams

A product grows from 7 people to three teams, ~27 people total. Problems emerge:

- APIs change without notice.
- Teams use different Definitions of Done.
- A feature is marked Done in backend while frontend still cannot use it.
- Shared releases stall due to the integration environment.

**Task:** propose five **purposeful** coordination mechanisms and identify which can be replaced by automation.

**Hint:** API contracts + contract tests; shared DoD for integrated flows; dependency owners; early integration and stable environments; change schedules/notifications; cross-team flow checks. Many tests and schema checks can be automated rather than adding meetings.

### Exercise 5 — Adjusting the Method When Consequences Change

A free trial app decides to add **payments and refunds**. The team remains 6 people and wants to stay fast and deliver incrementally.

**Questions:**

1. Which new failure scenarios must be considered?
2. Which controls can be added while keeping feedback loops short?
3. When are specialists or decisions outside team authority needed?
4. Why is "we are still Crystal Clear so no audit is needed" an invalid argument?

**Hint:** add duplicate-transaction, reconciliation, refund, personal data, and incident risks; apply appropriate tests/idempotency, review, observability, and rollback; consult security/finance owners as required. Small team size does not eliminate the consequences of errors.

### Exercise 6 — Analyzing a Process Selection Decision

Two options for a 10-person team building a learning platform:

- **Option X:** every change passes four committees, with integration testing at quarter end; lots of documentation overall, but late feedback.
- **Option Y:** API contracts tested automatically, risk-based review by impact, frequent CI, weekly demos, separate approval for sensitive changes.

Analyze:

- Which has mechanisms to reduce **coordination cost**?
- Which provides earlier feedback?
- Which mechanisms protect severe consequences?
- Might elements of both need combining depending on the domain?

**Hint:** Y typically balances better if applied controls are proven sufficient. Yet do not judge by option names alone; in strictly regulated systems, certain formal verifications or certifications may be mandatory and must be integrated into the workflow.

### Exercise 7 — Planning a Refinement After One Month

A team using a lightweight Crystal approach delivered four Increments. After one month:

- User feedback arrives earlier.
- Median cycle time decreased.
- Cross-team post-release defects increased.

Write a **small improvement experiment**, including hypothesis, action, metrics, and stop/adjust conditions. Do not assume higher speed means total process success.

**Hint:** hypothesize that defects stem from missing contract tests or uncommunicated API changes; trial adding contract tests and owned schema notifications. Track rework, production defects, review time, and cycle time. Keep mandatory security/quality policies intact.

## 18. Checklist When Choosing Crystal or Tailoring an Agile Approach

### Understanding Product and Team

- [ ] Product boundaries, users, and value goals defined.
- [ ] Actual coordination scale distinguished from company-wide headcount.
- [ ] Failure consequences evaluated using concrete scenarios.
- [ ] Criticality distinguished from business priority and deadlines.
- [ ] Mandatory legal, safety, security, and organizational constraints verified.
- [ ] Geographic distribution, skills, dependencies, and access to domain experts factored in.

### Selecting Practices

- [ ] A way to deliver working software and get feedback frequently enough exists.
- [ ] Mechanisms exist to make risks, blockers, and decision authority transparent.
- [ ] People doing the work can speak up and ask for help.
- [ ] The team focuses on finishing valuable slices rather than starting too much work.
- [ ] Technical environment includes appropriate tests, configuration management, and integration.
- [ ] At larger scale, contracts, coordination owners, and change announcements are clear.
- [ ] At high criticality, controls, reviews, traceability, and evidence match the risk.
- [ ] DoD/completion and release rules are commonly understood.
- [ ] Mandatory requirements are not dropped merely because a "light" method was chosen.

### Inspecting and Improving

- [ ] Usable Increments, feedback, and user outcomes are tracked.
- [ ] Wait times, dependencies, WIP, and quality defects are visible.
- [ ] A reflective improvement cadence exists with verifiable actions.
- [ ] Triggers exist to re-evaluate practices when scale, team makeup, or consequences change.
- [ ] Added formalities actually protect value or reduce coordination cost.

This checklist supports an evidence-based conversation, not a certificate of "having adopted Crystal." For domain-critical systems, reviews and verification by qualified authorities must be included.

## 19. Summary

**Crystal is a family of Agile methodologies** emphasizing choosing and adapting the way of working based on **the team size that must coordinate** and **the severity of consequences if the system fails**, while valuing people, communication, frequent product delivery, a reliable technical environment, and continuous improvement.

**Crystal Clear** highlights properties for small teams: frequent delivery, reflective improvement, osmotic communication, personal safety, focus, easy access to expert users, and an environment with automated tests, configuration management, and frequent integration. As headcount grows, clarity on coordination and contracts becomes essential. As criticality rises, verification rigor, traceability, and quality safeguards must increase—**even when the team remains small**.

Color names are simply aids to think about context, **not maturity ranks or safety certifications**. A fitting method is one that helps a team **deliver verifiable value, contain risks, coordinate effectively, and adapt based on feedback**.

### Key Terms

| Term | Brief Meaning |
| --- | --- |
| **Crystal** | Agile software development methodology family associated with Alistair Cockburn, emphasizing adaptation to scale and failure consequences. |
| **Crystal Clear / Yellow / Orange / Red** | Crystal variant names suggesting different coordination and structural levels for varied contexts. |
| **Team size** | Number of people who actually need to coordinate to deliver the product within chosen boundaries. |
| **Criticality** | Severity of consequences when the system fails in its usage context. |
| **C / D / E / L** | Illustrative consequence labels: Comfort, Discretionary money, Essential money, Life. |
| **Frequent delivery** | Regularly delivering usable software to obtain feedback and reduce risk. |
| **Reflective improvement** | Periodically reviewing and adjusting how the team works based on observed outcomes. |
| **Osmotic communication** | Sharing context via close, natural interaction; requires adaptation for distributed teams. |
| **Personal safety** | Ability to speak up, ask questions, and report risks without fear of humiliation or retaliation. |
| **Focus** | Concentrating on key goals and work items, reducing context switching. |
| **Expert users** | People who understand user needs or domain rules and can clarify and provide early feedback. |
| **Configuration management** | Managing versions and configuration state so changes are traceable and reproducible. |
| **Frequent integration / CI** | Integrating and checking changes frequently to detect defects early. |
| **Contract test** | Testing an interface/communication contract between components or services. |
| **Increment** | An integrated, usable product increment meeting appropriate completion standards. |
| **Definition of Done (DoD)** | Quality commitment for the Increment in Scrum; also guides completion transparency for other teams. |
| **WIP / cycle time** | Metrics of work in progress and elapsed time from start to finish within defined boundaries. |
| **Tailoring** | Tuning methodology, practices, and controls to real context. |
| **Assurance** | Activities/evidence increasing confidence that critical risks and requirements are controlled. |
