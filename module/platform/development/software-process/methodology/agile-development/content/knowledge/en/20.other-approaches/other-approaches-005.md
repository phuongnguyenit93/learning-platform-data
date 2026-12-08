# Feature-Driven Development and the Role of the Domain Model

> **Chapter:** Other Approaches  
> **Module:** **AGILE_DEVELOPMENT** — understand Agile values and principles for adaptive software development through early feedback, incremental product delivery, and continuous improvement; practice user stories, backlogs, Scrum, Kanban, XP, and flow measurement to choose a suitable way of working.

A team is asked to build a consultation-booking system. If they immediately split work into "create SQL tables," "build API," "write UI," and "send email," each specialty group might finish its part while customers still cannot book a valid appointment. Worse, the UI might treat "hold slot" differently from the backend, while the notification service treats a newly created booking as confirmed. Each piece looks fine, yet **the whole system is business-wrong**.

**Feature-Driven Development (FDD)** is a software development approach organized around small customer-valued features, grounded in a **domain model** to understand the business world, build a features list, and organize design-and-build feature by feature. FDD's key lesson is not merely "breaking work into small pieces," but **connecting domain understanding with software structure and verifiable, frequently completed functional slices**.

In this lesson, *domain* means the problem area the software serves—such as appointment booking, inventory management, or payments. A **domain model** is how the team expresses key concepts, relationships, rules, and behaviors of that area. A model can be represented in prose, examples, diagrams, or code; it is not synonymous with a database table diagram. FDD is often paired with object modeling, yet the core lesson value is **understanding the domain accurately to build the right features**.

## 1. Learning Outcomes

After this lesson, you can:

1. Describe what FDD is, its purpose, and the **five processes** commonly used in FDD.
2. Explain why an **overall domain model** gives the team a ubiquitous language, uncovers business boundaries and invariants, and supports meaningful feature splitting.
3. Distinguish an **FDD feature**, a user story, a technical task, an epic, and an architectural module.
4. Construct an example features list organized as **subject area → feature set → small feature**, linking features to business rules and verification criteria.
5. Describe **Design by Feature** and **Build by Feature**, feature team coordination, class ownership, and integration/quality concerns.
6. Evaluate when FDD fits, risks of over-modeling, and how to combine it with Scrum, Kanban, and XP for early feedback.

## 2. What Problem Does FDD Solve?

**FDD (Feature-Driven Development)** grew out of building large software systems, commonly associated with **Jeff De Luca and Peter Coad**. FDD focuses on:

- **Deep enough domain understanding:** An overall model helps developers and domain experts speak the same language.
- **Organizing work by small valuable features:** Each unit expresses an outcome received by a user or stakeholder rather than purely technical work.
- **Designing and building by feature:** A feature team collaborates across relevant model parts, finishing and integrating regularly.
- **Tracking progress by completed slices:** Making visible which features passed design, build, inspection, and integration instead of reporting "80% of code written."

FDD shines in contexts with **relatively complex business domains**, many rules, and many collaborators. However, using FDD does not guarantee success if the team rarely talks to domain experts, misunderstands the model, or treats the initial features list as an immutable contract.

### 2.1. Unlike Managing Projects by Technical Component Lists

| Component / Layer Split | Value-Oriented Feature Perspective |
| --- | --- |
| "Create Appointment and Slot tables." | "Prevent two clients from holding the same time slot." |
| "Write REST endpoint POST /appointments." | "Create a valid appointment for a client." |
| "Design date-picker screen." | "Display bookable time slots for a consultant." |
| "Integrate SMTP." | "Send booking confirmation notice after successful reservation." |
| "Refactor ReservationService class." | "Eliminate duplicate-booking bugs so clients receive reliable outcomes." |

Technical tasks are not useless. They **still belong inside design and build plans**, yet should serve a clearly understood functional, quality, or capability outcome. If every "feature" on the list just names tables and APIs, FDD collapses into traditional task management with a new label.

### 2.2. FDD Is Not Just Another Way to Write User Stories

A **user story** is typically written from the user's perspective and desired value, for example:

> "As a client needing consultation, I want to pick an open slot so I can book without calling support."

In FDD, a **feature** is a **small, client-valued function**, commonly phrased in an *action – result – object* pattern. For example:

> "Determine bookable time slots for a consultant."

The two forms complement each other: user stories help discuss **who, need, and context**, while FDD features express **concrete functional behavior** grounded in the domain model. Never force a strict one-to-one mapping: one story may require multiple small features; one feature may support multiple user stories.

### 2.3. Is FDD Scrum, Kanban, or XP?

FDD is **a distinct software development approach**, often grouped under Agile methods. It does not define Sprint Goals, Sprint Reviews, and Scrum accountabilities like Scrum; nor is it a WIP-based flow management method like Kanban, or an engineering practice suite like XP.

Their common ground lies in **delivering small outcomes, tracking real progress, collaborating, and learning from feedback**. A team may combine suitable practices, while keeping clear what belongs to FDD and what the team chose to add.

## 3. The Five Processes of Feature-Driven Development

Traditional FDD is described through **five interconnected processes**:

1. **Develop an Overall Model**
2. **Build a Features List**
3. **Plan by Feature**
4. **Design by Feature**
5. **Build by Feature**

The first three establish the big picture and sequencing; the last two **iterate over small feature sets** to produce working software.

~~~mermaid
flowchart TD
    A["Understand problem and domain experts"] --> B["1. Develop an Overall Model"]
    B --> C["2. Build a Features List"]
    C --> D["3. Plan by Feature"]
    D --> E["4. Design by Feature"]
    E --> F["5. Build by Feature"]
    F --> G["Integrate, verify, and deliver outcome"]
    G --> H["Feedback and new domain insight"]
    H -. "Update model, features, and priorities" .-> B
    H -. "Adjust upcoming plan" .-> D
    F -. "Next feature" .-> E
~~~

This diagram emphasizes **iteration and updating**. Never interpret "Develop an Overall Model" as spending months perfecting a model of the entire system before writing a line of code. The overall model needs to be **good enough to orient work**, then refined as the team learns.

### 3.1. The Five Processes Drive Different Decisions

| Process | Core Question | Typical Output | What to Avoid |
| --- | --- | --- | --- |
| **Develop an Overall Model** | What core concepts and rules exist in this domain? | Domain understanding, overall domain model, key assumptions. | Treating early diagrams as "unchangeable truth." |
| **Build a Features List** | Which small capabilities do users get from the model? | Features list structured by subject area and feature set. | Listing classes, APIs, or pure tech tasks as client features. |
| **Plan by Feature** | Which features first, what dependencies, and who coordinates? | Implementation sequence/groups, owners, forecasts, risks. | Locking all forecasts despite emerging evidence. |
| **Design by Feature** | Which objects, behaviors, and interactions must change? | Just-enough detailed design, walkthroughs, design inspection. | Designing every future feature before learning from running code. |
| **Build by Feature** | How do we implement, verify, and integrate this feature? | Code, tests, quality inspections, integrated feature. | Calling Done when code is written without meeting verification criteria. |

In traditional FDD, a feature is commonly **sized small enough to finish in roughly two weeks or less**; this is a common sizing heuristic, not a promise that every feature takes exactly two weeks. If larger, break it down; if tiny yet produces no useful outcome, rewrite it in business terms.

## 4. What Is a Domain Model and Why Does FDD Start There?

### 4.1. A Domain Model Is Structured Shared Understanding

A **domain model** expresses the key concepts, relationships, behaviors, rules, and invariants of the domain the software serves. For consultation booking, concepts might include:

- **Customer** — the person requesting a booking.
- **Consultant** — the expert providing the consultation session.
- **Availability Window** — periods when a consultant can accept appointments.
- **Appointment** — a specific agreement on participants, time, and status.
- **Booking Policy** — rules covering conflicts, minimum notice, or cancel/reschedule rights.
- **Booking Request** — a client's submission, which may require handling duplicates.

This is an **illustrative model**, not a mandatory data standard. In another domain, "availability window" may be computed dynamically rather than persisted, and an "appointment" may include multiple participants or approval states. Always ask domain experts before choosing representations.

### 4.2. A Domain Model Differs from a Database Schema

| Perspective | Question It Answers | Example |
| --- | --- | --- |
| **Domain model** | What are the business concepts, behaviors, and invariants? | "A consultant cannot hold two overlapping confirmed appointments if policy forbids it." |
| **Storage data model** | Which tables, keys, and indexes persist and query state? | `appointments` table keyed by consultant, UTC time, and status. |
| **API design** | What contract do external callers use to request or read outcomes? | POST to create booking, returning ID/status and retry semantics. |
| **UI design** | How do users view and interact? | Open-slot picker and pending/confirmed indicators. |

These models **relate without being identical**. Treating a domain model as a snapshot of SQL tables leaves conflict and state rules hidden. Conversely, a detailed class diagram alone does not keep data safe under concurrent requests; implementation design still needs proper constraints and transactions.

### 4.3. Concepts, Relationships, Behaviors, and Invariants

A useful model answers at least four questions:

1. **Concepts:** How does an "Appointment" differ from a "Booking Request"?
2. **Relationships:** Can one Customer hold many Appointments? Can one Appointment involve multiple Consultants?
3. **Behaviors:** When a customer books, what state transitions and events occur?
4. **Invariants:** What must always remain true so the system never breaks business rules?

An **invariant** is a condition the system must uphold at relevant points, such as "a single-seat slot cannot be sold twice." Upholding invariants in reality cannot rely solely on UI checks or reading before writing because of **race conditions**. The domain model must guide enforcement at the authoritative update point, such as transactions, database constraints, or appropriate consistency coordination.

### 4.4. Modeling Is Not Predicting Everything Up Front

FDD promotes an **overall model** to guide work, yet early assumptions are often incomplete. Treat the model as **a revisable current explanation** refined through observation and domain conversations.

For example, the team initially expects Appointment states of only **Confirmed** and **Cancelled**. After speaking with support, they learn partner response delays require **Pending**, plus **Expired** when a customer misses confirmation deadlines. That discovery affects:

- Booking creation and confirmation features.
- Slot-holding and anti-double-booking rules.
- Status display in the UI.
- Notifications and retry policies.
- Testing and booking conversion metrics.

Rather than patching scattered boolean flags everywhere, the team updates **domain language and rules**, then revisits affected features and designs.

## 5. Building an Overall Domain Model Through Dialogue and Examples

### 5.1. Starting from a Real Business Scenario

**Scenario:** A customer views open slots, picks one, and submits a request. The system confirms nobody else took the slot, creates the appointment, and reports the result. If two customers pick the same single-capacity slot, at most one succeeds.

Instead of asking "what tables do we need?", begin with:

- Who are the users and what task do they want to complete?
- How are "open slots" calculated: working schedules, holidays, existing bookings, time zones?
- When is a request considered **confirmed**?
- If the customer retries after a network timeout, should a second booking be created?
- If a partner system fails to respond, what status appears?
- What happens on reschedule/cancellation? Are there cutoffs or fees?
- Who can change statuses and which system is the source of truth?

These questions expose **invariants, states, and boundaries** to model before diving deep into code.

### 5.2. Sample Conceptual Diagram

~~~mermaid
classDiagram
    class Customer {
        +CustomerId id
        +requestBooking()
    }
    class Consultant {
        +ConsultantId id
        +workingCalendar
    }
    class Appointment {
        +AppointmentId id
        +timeRange
        +status
        +confirm()
        +cancel()
    }
    class BookingPolicy {
        +canBook(timeRange)
        +canCancel(appointment)
    }
    class BookingRequest {
        +requestId
        +idempotencyKey
        +requestedTime
    }
    Customer "1" --> "0..*" Appointment : books
    Consultant "1" --> "0..*" Appointment : hosts
    BookingRequest --> Appointment : may-create
    BookingPolicy ..> Appointment : validates
~~~

This diagram is **a domain model hypothesis**, not a final implementation design. It omits permissions, expiration, multi-consultant sessions, time zones, concurrency, and partner data. Reviewing and challenging the diagram with domain experts is what creates value.

### 5.3. Shared Glossary to Prevent Misalignment

| Term | Definition the Team Must Agree On | Open Questions |
| --- | --- | --- |
| **Open slot** | Time window currently eligible for booking requests per policy. | Does "open" exclude Pending requests? |
| **Booking request** | Customer-submitted intent; does not automatically mean confirmed booking. | How are retries of the same request identified? |
| **Confirmed appointment** | Outcome meeting business rules and accepted by the authoritative system. | If notification fails, is the appointment still valid? |
| **Cancellation** | Transitioning an appointment to inactive status per policy. | Do late cancellations receive refunds? |
| **Rescheduling** | Request to move an appointment's time. | In-place update or cancel-and-recreate for consistency? |

**Shared language** matters because "booked" might mean "request sent" in UI yet "transaction committed" in backend. FDD relies on the model so collaborators mean the same thing before building features.

### 5.4. From Overall Model to Design Boundaries

An overall model does not force one giant `BookingSystem` object knowing everything. Teams can separate conceptual areas:

- **Availability:** working hours, holidays, bookable slots.
- **Booking:** creating requests, confirming, double-booking prevention, state transitions.
- **Notification:** delivering outcomes and statuses to customers.
- **Billing:** payments/cancellation fees if in scope.

These boundaries are **design choices to verify**, not an automatic command to deploy four microservices. Conceptual boundaries organize feature themes and domain owners, while deployment architecture must weigh operations, data, consistency, and coordination cost.

## 6. From Domain Model to Features List

**Build a Features List** turns domain insight into **small, valuable, verifiable capabilities**. A typical hierarchy is:

1. **Subject Area** — Broad domain area.
2. **Feature Set** — Group of features serving a business activity.
3. **Feature** — A small behavior with a concrete result.

### 6.1. Decomposition Example for Booking

~~~text
Subject Area: CONSULTATION SCHEDULING MANAGEMENT
|
+-- Feature Set: Consultant Availability
|   +-- Determine bookable time slots of a consultant.
|   +-- Exclude already-occupied slots per policy.
|   +-- Display available slots in the customer's time zone.
|
+-- Feature Set: Booking
|   +-- Validate eligibility of a booking request.
|   +-- Create a confirmed appointment for a customer.
|   +-- Return consistent results when a customer retries the same request.
|
+-- Feature Set: Schedule Management
|   +-- Check cancellation eligibility per policy.
|   +-- Cancel an active appointment.
|   +-- Determine valid reschedule options for an existing appointment.
|
+-- Feature Set: Notifications
    +-- Send confirmation after an appointment is accepted.
    +-- Notify customer of appointment cancellation outcome.
~~~

These statements are **not yet implementation specs**; they are a model-based list of behaviors for progressive refinement. When a feature encompasses many broad branches, split by business variant or smaller outcome while keeping each slice useful.

### 6.2. Naming Syntax Keeps Focus on Behavior

A classic FDD convention phrases features as:

~~~text
<action> <result> <object>

Determine + bookable slots + of a consultant.
Calculate + refund amount + of a cancelled appointment.
Display   + confirmation status + of an appointment.
~~~

The formula is a **thinking aid**, not a rigid parser; natural phrasing may add connectors where helpful. What matters is expressing **a verifiable business behavior and result**, not generic technical verbs like "code," "create class," or "write unit tests."

### 6.3. Distinguishing Feature, Epic, User Story, and Task

| Concept | Core Question | Example | Completion Unit |
| --- | --- | --- | --- |
| **Product goal / initiative** | What broad outcome is needed? | Reduce support calls for booking appointments. | Product outcome and evidence. |
| **Epic** | Which large need requires slicing? | Self-service booking and management. | Broken into small deliverable slices. |
| **User story** | Who needs what and why? | As a client, I want to see open slots to pick a good time. | Accepted behavior with user feedback. |
| **FDD feature** | Which small domain-grounded capability adds value? | Determine bookable time slots for a consultant. | Behavior implemented, verified, and integrated. |
| **Technical task** | What implementation step enables the behavior? | Write conflict-safe transaction, add concurrent booking test. | Technical step passing local checks; does not prove end-to-end value alone. |

**Do not force a one-to-one mapping.** One booking user story may rely on multiple features (view availability, create booking, confirm, retry); one availability feature may serve multiple stories. Both concepts can coexist if the team keeps a single source of truth without duplicate tracking.

### 6.4. What Does "Small Enough Yet Valuable" Mean?

**Anti-pattern 1 — Too large:** "Build the whole booking, payment, reschedule, cancel, and notification system." Hard to forecast, test, or deliver incrementally.

**Anti-pattern 2 — Too technical:** "Create `booking_status` table." Users get zero business outcome from a table alone.

**Better example:** "Return the current confirmation status of an appointment." Clear behavior, verifiable across valid states, and prevents misleading UI messages on timeouts.

**Sizing guide:** Split features small enough to design, build, and verify quickly (traditional FDD targets roughly two weeks or less). Yet **short size never justifies meaningless ticket fragmentation**. If an item is only "new API" without producing useful behavior, clarify which feature it serves and when end-to-end verification happens.

## 7. Plan by Feature: Prioritizing Value, Risk, and Dependencies

Once the features list exists, **Plan by Feature** orders **sequence, implementation teams, technical ownership, and forecasts**. Traditional FDD uses a Chief Programmer, feature-set schedules, and class ownership; modern teams can adapt coordination mechanics without losing intent.

### 7.1. Order by More Than Diagram Sequence

Criteria to weigh:

- **User value:** Which feature lets clients complete a task or solve a real problem?
- **Domain risk:** Which invariants or rules cause severe harm if misunderstood?
- **Cost of delay:** Are there fixed dates or penalties for waiting?
- **Dependencies:** Which features require foundational behaviors, partner APIs, data, or domain decisions?
- **Evidence:** What is verified versus assumed?
- **Sliceability:** Can an early slice ship for learning without lowering quality?
- **Practical capacity:** Who understands affected classes/domains and can coordinate?

A high-risk feature like "return consistent result on retry" may belong early before scaling up. Easy cosmetic features do not automatically earn top priority simply because they close fast.

### 7.2. Illustrative Planning Table

| ID | Feature | Value / Risk | Dependencies | Initial Decision |
| --- | --- | --- | --- | --- |
| **F01** | Determine consultant's available slots | Core to booking task | Schedule rules and time zones | Build early; verify with domain examples. |
| **F02** | Create valid appointment | Direct value | F01 and consistent persistence | Small slice once invariants are clear. |
| **F03** | Return consistent result on retry | Prevents duplicate data | API/partner contract, transaction design | Explore risk early; build with booking flow. |
| **F04** | Display confirmation status | Cuts confusion on slow networks | F02/F03 and domain states | Deliver early with user trials. |
| **F05** | Send confirmation SMS | Added convenience | F02, notification provider | Consider after core flow stabilizes. |
| **F06** | Reschedule confirmed appointment | High value, complex rules | Cancel/reschedule policy, API limits | Timeboxed spike before large design commitment. |

This is a **hypothetical forecast**, not a live backlog. Revisit the plan whenever users, domain experts, or integration results disprove assumptions. Never turn "Plan by Feature" into a ban on reordering after assignment.

### 7.3. Feature Plans Differ from Individual Task Lists

A feature can touch UI, application logic, domain, storage, and testing. Planning by feature keeps everyone focused on **the shared outcome to finish**, instead of handing off separate layers with nobody owning end-to-end completion.

Coordinators must watch bottlenecks: if three features modify one class owned by a single owner, elapsed time is not simply summed coding hours. Account for **coordination schedules, reviews, integration, and class owner capacity** when forecasting.

### 7.4. Never Mistake "% Design Complete" for Value Delivered

FDD progress can be tracked across design, design inspection, code, code inspection, and promote-to-build milestones; these are **process signals**, not outcomes. A designed feature gives users zero new capability. Separate:

- **Technical step progress** — which engineering steps ran and passed?
- **Feature completion status** — how fully is behavior verified and integrated?
- **User outcome** — is it shipped and backed by evidence of value?

If reporting percentages or milestones, define them **explicitly**, never assuming "90% Done" means only 10% time remains when integration risks are untested.

## 8. Design by Feature: Designing a Slice from the Domain Model

**Design by Feature** focuses on a small group of features. People familiar with affected classes and rules clarify interactions, responsibilities, and how invariants stay protected. In traditional FDD, a **Chief Programmer** assembles a **feature team** typically comprising the **class owners** involved; the group conducts walkthroughs, interaction modeling, and a **design inspection** before coding.

The goal is not turning every change into lengthy diagram sign-offs. Design must be **clear enough to prevent domain misunderstandings and cut integration risk**, especially across system boundaries.

### 8.1. From Feature to Behavior and Collaborating Classes

Example feature **F02 — Create a valid appointment for a customer**.

**Input questions to ask:**

- Who is the Customer? Can someone book for another person?
- How are Consultant and slot identified?
- Is there a **Pending** state or only **Confirmed**?
- If two people pick the same slot concurrently, who wins?
- If a request is resent, is a second booking created?
- If notifications fail after booking creation, is the appointment still valid?

| Component | Business Responsibility | What to Avoid |
| --- | --- | --- |
| **BookingCommand / BookingRequest** | Represents customer intent and submission idempotency key. | Confusing booking intent with confirmed result. |
| **BookingPolicy** | Checks booking/cancel eligibility, time bounds, and permissions. | Checking only in UI without server-side enforcement. |
| **Appointment** | Represents the appointment, status, and valid state transitions. | Scattered boolean flags producing contradictory states. |
| **BookingApplication Service** | Orchestrates the request across required components. | Stuffing all domain rules into one giant function. |
| **Appointment Repository / Storage** | Persists and queries state consistently. | Naive "check availability then save" without concurrency safety. |
| **Notification adapter** | Sends notifications based on confirmed state. | Treating sent email as the sole proof an appointment is valid. |

Class names are illustrative; teams choose structures suited to their model and stack. FDD cares that **features produce outcomes and designs reflect the domain**, not copying sample class names.

### 8.2. Interaction Sequence Diagram for One Feature

~~~mermaid
sequenceDiagram
    actor C as Customer
    participant UI as UI
    participant A as Booking Application
    participant P as Booking Policy
    participant R as Appointment Repository
    participant N as Notification

    C->>UI: Pick slot and confirm booking
    UI->>A: Submit request with idempotency key
    A->>P: Validate booking rules
    P-->>A: Business validation result
    A->>R: Attempt consistent reserve/save
    alt Accepted
        R-->>A: Appointment ID and saved status
        A-->>UI: Confirmation result
        A-->>N: Enqueue notification after commit
    else Duplicate or invalid
        R-->>A: Rejection reason
        A-->>UI: Clear rejection result
    end
    UI-->>C: Display actual status
~~~

**Diagram limit:** "Attempt consistent reserve/save" is a behavior **that must actually be implemented** via suitable mechanisms (database constraints, transactions, or consistency protocols). An arrow does not solve a race condition. Using partner APIs requires checking contracts, retries, and timeout reconciliation. Post-commit notifications may need an **outbox or reliable messaging**, rather than assuming one database transaction spans external email delivery.

### 8.3. Turning Business Rules into Acceptance Tests

~~~gherkin
Feature: Valid consultation booking

  Scenario: Customer picks an available slot
    Given the consultant has a bookable time slot
    And no confirmed appointment conflicts with that slot
    When the customer submits a valid booking request
    Then the system returns a confirmed result
    And exactly one valid appointment exists for it

  Scenario: Two customers pick a single-capacity slot concurrently
    Given a time slot accepts at most one confirmed appointment
    When two customers submit competing requests concurrently
    Then at most one request is confirmed
    And the system never persists two conflicting confirmed appointments

  Scenario: Customer retries the same request after a timeout
    Given the system already accepted a request with key R1
    When the customer resubmits the equivalent request with key R1
    Then the system returns a result consistent with the processed request
    And does not create a second appointment
~~~

This is an **illustrative behavioral specification**, not live automated tests for a real project. It aligns domain experts and Developers on what must hold true. In practice, also consider permissions, expiration, time zones, indeterminate states, disconnects, and partner rules.

### 8.4. Risk-Based Design Review

A **design inspection** should check:

1. Do terms and features share identical meaning across the group?
2. Which component enforces each critical invariant?
3. Do interactions across classes/services introduce cycles or hard-to-test seams?
4. What happens on network errors, retries, timeouts, stale data, or concurrent access?
5. Can this slice be integrated and verified independently and safely?
6. Must the overall model change because a new rule surfaced?

No lengthy UML diagram is needed for every feature. Sometimes three business examples, an interaction sketch, and a few tests suffice; complex transactional features warrant deeper analysis.

## 9. Build by Feature: Implementing, Verifying, and Integrating Frequently

After just-enough design, **Build by Feature** turns a feature into working software. Traditional FDD lists **coding, code inspection, unit testing, and promote to build**; modern teams add CI, automated tests, safe deployment, and product observability.

### 9.1. Signs a Feature Is Truly Complete

- [ ] Behavior and acceptance cases agreed with domain experts.
- [ ] Necessary code across affected classes integrated.
- [ ] Design and code checks proportional to risk performed.
- [ ] Unit tests, integration tests, and core invariants passing.
- [ ] No new changes break existing working features.
- [ ] Demonstrable or verifiable in an appropriate environment.
- [ ] Work status and remaining risks reported honestly.

If a team uses Scrum, items contributing to an Increment must also satisfy **Definition of Done**. **DoD is Scrum's commitment for the Increment**, not a term defined identically by FDD itself. Pure FDD teams still need explicit quality standards for features and builds.

### 9.2. Pseudocode Example Enforcing an Invariant

~~~java
// Illustrative code expressing the idea, not a standalone runnable program.
BookingResult book(BookingCommand command) {
    validateIdentityAndPermission(command);
    BookingPolicy policy = policyFor(command.consultantId());
    policy.validateRequestedTime(command.timeRange());

    // Requires a consistency mechanism at the authoritative data store:
    // transaction, constraint, or appropriate coordination protocol.
    BookingResult saved = bookingRepository.reserveAtomically(
        command.idempotencyKey(),
        command.customerId(),
        command.consultantId(),
        command.timeRange()
    );

    // Dispatch notification post-commit with retry/reconciliation if needed.
    notificationDispatcher.enqueueAfterCommit(saved);
    return saved;
}
~~~

The lesson does not lie in the method name `reserveAtomically`. It lies in **enforcing the "no double booking" invariant at the truly authoritative processing boundary**, not merely via UI checks. In distributed systems, naming a function "atomically" does not guarantee atomicity across services; implementation needs real protocols and tests.

### 9.3. Frequent Integration and Fast Feedback

**Desired path:** A small feature is designed, coded, reviewed, tested, and promoted to build early enough for subsequent features to build on proven behavior.

If a team opens ten long-lived branches modifying the same domain model for weeks before merging, small-feature benefits vanish. **Continuous integration (CI)**, regression tests, API contracts, and small diffs surface conflicts early.

Yet **integration** is not **release**. A compliant, integrated feature is not automatically live to production users. Products with security and operational obligations must still follow release conditions and post-release monitoring.

### 9.4. Feature Done Yet Users Receive No Value

A team finishes "send booking confirmation" while customers get no email because production notifications are unconfigured. Internal completion alone has limited value. Track across layers:

| Layer | Question |
| --- | --- |
| **Feature completion** | Does the capability work, pass tests, and integrate per standard? |
| **Service delivery** | Is it safely released, monitored, and supported? |
| **Outcome** | Do users understand confirmations, need less support, and hit fewer errors? |

FDD excels at organizing **small functional outcomes and build progress**. Teams should pair it with **user outcome measurement** to avoid Done feature lists delivering little real value.

## 10. Feature Team, Chief Programmer, and Class Ownership

A hallmark of traditional FDD is organizing **dynamic feature teams** coordinated by a **Chief Programmer**, alongside **class owners** for model classes. The aim is maintaining deep class understanding while coordinating contributors to complete features.

### 10.1. Commonly Seen Roles

| Role | Typical Responsibility | Note |
| --- | --- | --- |
| **Domain Expert** | Explains real business concepts and rules; validates examples. | Not just final sign-off; must join early to cut misunderstandings. |
| **Chief Architect** | Preserves overall model and architectural consistency across feature sets. | Should not design every future detail up front. |
| **Development Manager** | Coordinates capacity, progress, and delivery impediments. | Never optimize personal busyness at the expense of value flow. |
| **Chief Programmer** | Coordinates design/build by feature and forms feature teams. | Must not replace product value decision-makers. |
| **Class Owner** | Understands deeply and owns quality/changes for assigned classes. | Can become a bottleneck if ownership is overly rigid. |
| **Feature Team** | Collaborators jointly designing, coding, and checking a group of features. | Composition shifts by feature and affected classes. |
| **Tester, Build/Release Engineer, and Support Roles** | Protects testing, integration, and safe product delivery. | Exact split varies by organization. |

Classic FDD defines even more specific roles. This table is not a mandatory org chart; what matters is **who safeguards model correctness, who coordinates features, who knows the business, and who owns the build**.

### 10.2. Feature Teams Form Around Feature Needs

For **"Determine consultant's bookable slots,"** the team needs people knowing `Consultant`, `Appointment`, `BookingPolicy`, and relevant testing. For **"Send confirmation notice,"** it needs people knowing `Appointment`, `Notification`, and reliable delivery.

~~~text
Feature F01: Determine bookable slots
  |-- Person who knows Consultant and working schedule
  |-- Person who knows Appointment and conflict rules
  |-- API/UI designer and relevant tester
  +-- Chief Programmer coordinating outcome and design/build inspection

Feature F04: Display confirmation status
  |-- Person who knows Appointment: Pending, Confirmed
  |-- Person who knows API and retry handling
  |-- UI/UX designer
  +-- Relevant tester, integrator, and release owner
~~~

Instead of UI building every screen and throwing it over to backend late, the feature team collaborates **around one behavior**. Never disband the feature team right after coding finishes if testing and integration remain undone.

### 10.3. Benefits and Risks of Class Ownership

**Individual class ownership** in traditional FDD can:

- Preserve deep expertise on a class and its invariants.
- Reduce conflicting edits when multiple features touch the same class.
- Provide a clear contact responsible for consistency and change inspection.
- Help the Chief Programmer assemble the right feature team.

Yet it carries trade-offs:

- One class owner can bottleneck reviews and edits.
- If that person is absent, dependent features stall.
- Knowledge concentrates in silos instead of spreading.
- Features touching shared classes create complex scheduling dependencies.

Class ownership should protect **quality and accountability**, not harden into a monopoly blocking value flow. Modern teams may designate a primary steward while practicing pairing, backup reviewers, and shared knowledge. When departing from classic FDD, state the ownership rules clearly so everyone knows how accountability works.

### 10.4. How FDD and XP Differ on Code Ownership

| Aspect | Traditional FDD | Common XP |
| --- | --- | --- |
| **Code ownership** | Usually assigns a class owner to specific classes. | **Collective code ownership**: many developers improve shared code responsibly. |
| **Coordination** | Temporary feature teams gathering relevant owners per feature. | Pair programming and frequent technical collaboration. |
| **Maintaining consistency** | Deep class experts, walkthroughs, inspections, builds. | TDD, CI, refactoring, coding standards, fast feedback. |
| **Risk** | Owner bottleneck and single-person dependency without backups. | Uninformed edits if tests, communication, and discipline are weak. |

Neither needs to be crowned **always better**. Complex domains benefit from deep stewards, while rigid edit locks slow delivery; pick mechanisms that **preserve expertise without blocking flow**.

### 10.5. Does a Small Team Need Every Role?

Not necessarily. A small group can let one person wear multiple hats as long as business clarification, model integrity, quality checks, and integration stay covered. **FDD should never create a role bureaucracy larger than the problem.**

## 11. End-to-End Scenario: When New Evidence Changes the Domain Model

The scenario below shows why the **domain model** is not just for day one—it helps teams adapt when assumptions break. This is an **educational example**, not real project data.

### 11.1. Initial Understanding

The team pictures booking like this:

~~~text
Customer picks slot
    -> System sees slot free
    -> Create appointment as Confirmed
    -> Send confirmation email
~~~

Initial features list has "Display open slots," "Create booking," and "Send confirmation." The team gets the happy path running on a sandbox.

### 11.2. New Evidence Emerges

During integration testing:

1. The partner API occasionally times out **after already accepting the request**.
2. Some sessions require partner approval, so they cannot immediately become **Confirmed**.
3. Users frequently hit resubmit when status is unclear.
4. Repeated submits can create duplicate bookings unless prevented properly.

Adding a UI spinner alone **does not** prevent storing duplicate bookings. The domain assumption "every successful request is immediately Confirmed" was wrong.

### 11.3. Updating the State Model

~~~mermaid
stateDiagram-v2
    [*] --> Pending : Request received
    Pending --> Confirmed : Confirmed successfully
    Pending --> Rejected : Eligibility failed
    Pending --> Expired : Wait timeout elapsed
    Confirmed --> Cancelled : Valid cancellation
    Rejected --> [*]
    Expired --> [*]
    Cancelled --> [*]
~~~

This diagram is a **model hypothesis**. Real cases may add refunds, manual acceptance, or retries. Transitions must be confirmed with domain experts and matched against API contracts. **Expired locally does not prove the partner did not create a booking**; reconciliation rules are required for indeterminate results.

**Invariants to revisit:** Does Pending hold the seat? How do pending requests affect availability? Can approval arrive after timeout? How long are idempotency keys kept and by whom? When canceling to reschedule, how do we avoid releasing the old slot before confirming the new one?

### 11.4. Features List Updated from the Model

| Previous Feature | New Insight | Updated Features / Criteria |
| --- | --- | --- |
| Create appointment | Approval step exists. | "Create booking request in Pending state" and "Confirm request on partner acceptance." |
| Return confirmation result | Timeouts leave uncertain outcomes. | "Display processing status" and "Reconcile request outcome." |
| Prevent double booking | Retries can create duplicates. | "Return consistent result on equivalent retry" with storage safeguards. |
| Send email | Never confirm while still Pending. | "Send confirmation only after booking is truly accepted." |

The team does not merely **log bug tickets**. They revise domain understanding, dependent features, verification criteria, and plans.

### 11.5. Redesigning and Rebuilding in Small Features

One possible sequence:

1. **One-day spike:** Test partner API timeouts, retries, and status polling.
2. **Feature F02a:** Persist Pending request with a consistent idempotency key.
3. **Feature F03a:** Handle repeated identical requests without duplicates.
4. **Feature F04a:** Clearly display Pending/Confirmed/Rejected to users.
5. **Feature F04b:** Tested post-timeout outcome reconciliation.
6. **Notification feature:** Send "confirmed" message only upon verified state.

Strict table order is unnecessary if risk or dependencies favor another order. What matters is **every slice having verified, correct behavior** rather than bundling a huge unverified fix.

### 11.6. Can the Model Change After Code Is Written?

**Yes, whenever evidence shows domain understanding must change.** Freezing the initial model strips FDD of adaptability. Still, model revisions require checking:

- Which already-built features are affected?
- Which invariants require regression testing?
- Must existing data be migrated?
- Which APIs and users depend on the old meaning?
- Who communicates the new understanding and updates the features list?

Used this way, the domain model becomes a **change-coordination mechanism**, not a sign-off artifact locked in a drawer.

## 12. Measuring FDD Progress Without Local Optimization

FDD traditionally tracks progress via feature counts and design/build milestones. This helps coordinate across groups, yet **technical progress does not automatically equal user value delivered**.

### 12.1. Three Measurement Layers

| Perspective | Metrics / Signals | Question |
| --- | --- | --- |
| **Feature completion** | Features meeting standard, design/build/test status, blocked items. | Which items are genuinely complete, and which carry risk? |
| **Work flow** | Lead time, cycle time, throughput, WIP, work item age, owner/review waits. | Where is value stalling, and how reliable are forecasts? |
| **Outcome / quality** | Booking success rate, duplicate defects, recovery time, user feedback. | Do features solve real needs reliably? |

If a team reports "40/50 features complete," ask: **are features comparable in size, are the last ten far harder, are items stuck awaiting integration or testing, and how far have user goals been met?**

### 12.2. Sample Progress Table

| ID | Feature | Status | Missing Evidence or Items to Watch |
| --- | --- | --- | --- |
| **F01** | Determine available slots | **Done** | Time-zone tests passed; continue monitoring live data. |
| **F02** | Create valid appointment | **Build/Integration** | Concurrent double-request test not yet passing. |
| **F03** | Consistent result on retry | **Design** | Awaiting partner API spike results. |
| **F04** | Clear confirmation display | **Ready** | Needs domain states aligned with F02/F03. |
| **F05** | Send SMS | **Backlog** | No evidence prioritizing over core booking reliability. |

This table is illustrative; statuses must reflect the real workflow. An unverified feature **is never Done** just because code is written or UI mocked. FDD mandates no fixed five-status list like the above.

### 12.3. Open Work Must Be Measured Too

Measuring cycle time only on **Done** features hides complex features stuck waiting for a class owner. Track **work item age** and blockers, especially for cross-class features or partner dependencies.

Never ask a class owner to skip invariant checks just to boost finished feature counts. Inspect **knowledge distribution, dependencies, WIP, and mutual help to finish work**.

### 12.4. Milestones Are Not Exact Percentage Interpolations

A feature passing design inspection without real-data testing may still carry massive risk. Instead of declaring "80% complete," report:

> "Design and unit tests are done. Blocked on concurrency tests and partner API contract; both must finish before confirming release readiness."

**Evidence-backed status** beats arbitrary percentages. If using FDD's classic milestone weights, explain clearly that they track **process progress**, not usable product outcomes.

## 13. When Does FDD Fit and When Must It Adapt?

### 13.1. Situations Where FDD Shines

- **Rule-heavy, concept-rich domains:** insurance, banking, logistics, or complex scheduling.
- **Many collaborators needing shared business language:** modeling cuts cross-team misalignment.
- **Need for clear feature structure and forecasting:** clean decomposition, planning, and completion tracking.
- **Object-oriented or modular design fit:** clear class responsibilities and feature teams.
- **Available domain experts to validate:** preventing engineers from guessing rules.

### 13.2. Contexts Requiring Caution

| Context | Risk of Mechanical FDD | Useful Adaptation |
| --- | --- | --- |
| **New product, uncertain demand** | Over-modeling needs that may change in days. | Discovery, prototypes, early learning slices; model only what is needed. |
| **Small, fast-moving team** | Rigid roles and inspections inflate overhead. | Keep shared model light; scale review to risk. |
| **Operations team handling random interrupts** | Feature lists fit incident streams poorly. | Add Kanban pull/WIP and expedite policy; use FDD for suitable features. |
| **Multi-service / external API systems** | Internal class diagrams miss distributed failures. | Model contracts, states, integration tests, and reconciliation. |
| **Overly concentrated class ownership** | Review bottlenecks and single-person risk. | Pairing, shared knowledge, backup owners, sensible WIP. |
| **Organization practicing full Scrum** | Overlapping commitment and status systems. | Use domain models/feature lists inside refinement; keep Sprint Goal and DoD. |

There is no rule saying "large projects must use FDD" or "small teams cannot use FDD." Look at **the problem, uncertainty, actual capability, and modeling payoff**.

### 13.3. Pre-Selection Questions

1. Do team members hold conflicting understandings of key domain rules?
2. Can requirements be split into small, valuable, verifiable behaviors?
3. Are domain experts available to review the model regularly?
4. Can design, testing, and integration stay aligned feature by feature?
5. Does class ownership protect consistency or create bottlenecks?
6. How light must the overall model stay so feedback is not delayed?
7. How will product and operational feedback flow back into the model and features list?

**You can adopt selected FDD practices without adopting the entire process.** Just make choices, accountabilities, and completion standards explicit.

## 14. FDD Compared with Scrum, Kanban, XP, and Domain-Driven Design

These names often appear together under Agile yet **operate at different conceptual layers**.

| Approach | Focus | Notable Concepts / Practices | Do Not Confuse With |
| --- | --- | --- | --- |
| **FDD** | Domain modeling and small-feature development. | Five processes, overall model, features list, design/build by feature, feature team, class owner. | Mandatory Sprints or Kanban WIP management. |
| **Scrum** | Empirical framework for complex product delivery. | Product Goal, Sprint Goal, Increment/DoD, three accountabilities, and events. | A class-design method or fixed features list. |
| **Kanban** | Defining and optimizing workflow. | Workflow, WIP, pull, cycle time, throughput, work item age, SLE. | Requiring Sprints or class ownership. |
| **XP** | Technical feedback and safe change quality. | TDD, CI, refactoring, pairing, small releases. | A mandatory overall object model. |
| **Domain-Driven Design (DDD)** | Understanding complex domains to guide software design. | Ubiquitous Language, bounded contexts, entities, value objects, aggregates when fitting. | FDD: DDD is not another name for FDD's five processes. |

### 14.1. How Modeling in FDD Differs from DDD

FDD promotes an **overall object model** to drive features lists and design. DDD also places domain understanding and expert collaboration at the center, yet defines **its own strategic and tactical design vocabulary**. **Bounded context** is a prominent DDD concept, not a mandatory step inside FDD.

Teams can borrow DDD's ubiquitous language and context boundaries while practicing FDD. Yet never conclude "using FDD requires designing microservices by bounded context"—that is a separate architectural decision requiring data and operational analysis.

### 14.2. Using FDD Models and Features Lists Inside Scrum

A Scrum Team can:

1. Use a **domain model** to clarify Product Backlog Items.
2. Use a **features list** to identify small behaviors and dependencies.
3. Craft a valuable **Sprint Goal** in Sprint Planning.
4. Use **Design by Feature** to jointly clarify key slices.
5. **Build by Feature** with tests/integration to produce a Done Increment.
6. Use **Sprint Review** to gather feedback and update the Product Backlog and model.

In this blend, the **Product Owner** remains accountable for maximizing value and managing the Product Backlog; **Developers** own the Sprint Backlog and quality. Never run a separate shadow features list overriding the Product Backlog or let a Chief Programmer unilaterally alter the Sprint Goal.

### 14.3. Using Kanban to Visualize Feature Flow

A workflow can read **Ready → Design → Build → Review/Test → Done**, with WIP limits, pull policies, and **cycle time / work item age** tracking. This reveals features stuck waiting for owners, reviews, or partners.

Never equate a merged feature with user value received. If Done means integrated code, also measure time to release and user outcomes.

### 14.4. XP Keeps Models Accurate Yet Safe to Change

The domain model and features list clarify **what must hold true**; XP protects **the ability to change**:

- **TDD:** turns domain examples into behavioral safeguards.
- **CI:** exposes conflicts when parallel features touch the same class.
- **Refactoring:** reshapes structure as domain insight matures.
- **Pair programming:** reduces reliance on one class owner.
- **Small releases:** gather early feedback once safety conditions pass.

Never use "we already drew a model" to delay testing, nor "we already use TDD" to skip talking with domain experts.

## 15. Misconceptions and Anti-Patterns When Applying FDD

| Misconception or Anti-Pattern | Consequence | Action to Try |
| --- | --- | --- |
| **"The overall model must be 100% complete before coding."** | Learning from working software arrives too late; model rests on guesses. | Build a model sufficient to guide work; tackle high-risk rules early; update with evidence. |
| **"The domain model is simply the ERD / database schema."** | Business rules, states, and invariants get buried in UI/services. | Discuss concepts and behavior first, reconcile, then design storage. |
| **"One feature equals one class, API, or table."** | Tracks technical chores instead of valuable results. | Name features by business behavior; nest tech tasks underneath. |
| **"An approved features list must never change."** | Builds outdated assumptions after needs shift. | Incorporate feedback; update model, features list, and order with clear ownership. |
| **"Smaller features are always better, even with no standalone outcome."** | Fragmented tickets; users receive zero value. | Keep slices small while preserving verifiable behavior and outcome. |
| **"The Chief Programmer decides all product priorities."** | Mixes business value authority with technical coordination. | Separate accountability for value, design, quality, and release. |
| **"Class owners are the sole people allowed to touch their classes forever."** | Review queues, zero backup, knowledge silos. | Keep stewards while using pairing, mentoring, and backup rights. |
| **"Design inspection means signing off every detailed diagram."** | Ceremony overhead exceeds review value. | Focus on invariants, risks, and tricky interactions; keep simple features light. |
| **"Build by Feature is done when code compiles."** | Integration or business bugs escape to users. | Verify acceptance criteria, regressions, integration, and quality bars. |
| **"100 Done features beats 60 Done features."** | Encourages artificial splitting and ignores outcomes. | Measure value, feature complexity, defects, flow, and blockers. |
| **"Every technical task must be disguised as a feature."** | Obscures tech debt, security, and discovery work. | Track quality/risk work transparently tied to product goals. |
| **"FDD equals DDD or microservices."** | Forces unnecessary terminology or architecture. | Distinguish development method, modeling technique, and deployment architecture. |
| **"FDD excludes Scrum, Kanban, and XP."** | Fuels label wars instead of solving bottlenecks. | Combine purposefully without conflicting accountabilities or backlogs. |
| **"Once we have a domain model, we don't need users."** | Gets old rules right while missing real user needs. | Continuously verify outcomes and learn from user feedback. |

### 15.1. Models Belong to Both Business Insight and Design

If an architect draws domain diagrams without domain experts, elegance on paper guarantees zero correctness. Conversely, copying a user's UI description skips states, permissions, and edge cases.

**The balance:** Domain experts supply examples and rules; Developers articulate the model, expose contradictions, test, and verify invariants; both evolve the shared language. Models are **collaboration tools**, not ivory-tower artifacts.

### 15.2. Quality Makes a Feature Meaningful

For example, "create a valid customer appointment" helps only if it prevents double-booking, protects personal data, and shows true status. Skipping concurrency tests to speed up Build by Feature makes dashboards look fast while causing real-world harm.

**Shipping a low-quality feature fast is not Agile improvement.** Trim low-value scope or improve engineering practices—never silently lower safety bars.

## 16. Domain Models Support Adaptive Needs Without Replacing Discovery

FDD begins from a domain model and features list, whereas new product ideas carry **unverified assumptions**. To keep models from turning into rigid plans, question value as soon as a new concept appears.

### 16.1. Three Kinds of Unknowns Require Different Remedies

| Uncertainty Type | Example | Way to Reduce Uncertainty |
| --- | --- | --- |
| **Demand / Value** | Do customers want self-rescheduling or prefer calling support? | Task observation, interviews, prototypes, behavioral metrics. |
| **Domain rules** | How late can customers cancel and when do fees refund? | Consult domain experts, examine real cases, build decision tables. |
| **Technical / integration** | Does the partner API support idempotency keys and return status after timeout? | Timeboxed spike, sandbox trials, contract checks, limit testing. |

A domain model reflects **how the team currently understands the business**; it proves neither that users want the upcoming feature nor that a partner API behaves as assumed. Pair modeling with **discovery and testing** matched to each unknown.

### 16.2. Timeboxed Spike Template When the Model Needs Evidence

~~~yaml
question: "How does the partner API distinguish retried requests?"
decision_blocked: "Appointment state machine and retry mechanism design"
assumption: "Same idempotency key never creates two appointments"
timebox: "Max 2 working days"
in_scope:
  - "Read API contract"
  - "Test retries, timeouts, and status queries on sandbox"
out_of_scope:
  - "Building full production rescheduling"
stop_when: "Enough evidence to choose direction or timebox expires"
deliverable: "Test findings, limits, remaining risks, model and feature decisions"
~~~

A timebox can conclude **"insufficient evidence yet"**; record remaining unknowns and decide whether to invest further or pivot. Never count an exploratory prototype as a finished production feature.

### 16.3. Workflow for Updating the Model and Features List

~~~mermaid
flowchart TD
    A["User feedback or new evidence"] --> B["Identify affected domain assumptions"]
    B --> C["Discuss with domain experts and owners"]
    C --> D["Update terms, rules, and model if needed"]
    D --> E["Review affected features and tests"]
    E --> F["Select next slice by value/risk"]
    F --> G["Design by Feature then Build by Feature"]
    G --> H["Integrate, verify, deliver, measure outcome"]
    H -. "Continue learning" .-> A
~~~

This diagram is a **coordination loop**, not a mandatory sign-off gate for renaming a variable. When altering a core concept like "confirmed," consult widely so teams do not diverge on meaning. Minor UI copy edits can stay lightweight.

### 16.4. Backlogs Contain More Than Features

Real products need bug fixes, debt reduction, security, observability, platform upgrades, and discovery. Never force every task into "display result of object" syntax merely to obey FDD phrasing.

Instead:

- Keep the **features list** for model-grounded user capabilities.
- Keep quality and technical enablement work **transparent**, stating the risk mitigated or value unlocked.
- In Scrum, order product improvement work in the Product Backlog.
- In Kanban, route all work types through explicit policies without hiding urgent load.

All work draws from the same **finite capacity**, so priority choices must expose opportunity costs and mandatory standards.

## 17. Case-Based Exercises with Solution Guidance

### Case A — Database Exists Without a Domain Model

A team built `Customer`, `Booking`, `Slot`, and `Payment` tables. Asked "when is a booking confirmed?", backend says "after INSERT," UI says "after clicking Book," and QA says "after email arrives."

**Questions:**

1. Is the real gap missing tables or missing shared language and rules?
2. Who should join to build the overall model?
3. Write one invariant and two acceptance examples to verify.

**Guidance:** The gap is missing business definitions for states and confirmation criteria. Involve domain experts, Developers, QA, and payment/partner contacts if relevant. Example invariant: "No two confirmed appointments overlap on a single-seat slot unless policy allows." Test scenarios: retry after timeout and status when email fails. Tables may need revision once the model aligns.

### Case B — A Features List Full of Technical Tasks

A team lists "Create Booking table," "Code REST API," "Build React component," "Write unit tests." A manager claims four FDD features are done.

**Questions:**

1. Are these client-valued features in the FDD sense?
2. Rewrite them as two or three business features.
3. Where do the original technical tasks belong?

**Guidance:** Mostly technical tasks. Better features: "Determine consultant's bookable slots," "Create valid appointment for customer," "Display appointment confirmation status." Database, API, UI, and tests become work inside those features. Count Done only when behavior is verified and integrated.

### Case C — One Class Owner Slows Four Features

F01, F02, F03, and F04 all modify `Appointment`, which only one person may edit. That person gets pulled into a three-day incident; all four features stall in Review.

**Questions:**

1. What value and risk does class ownership create here?
2. How can single-person dependency drop without losing consistency?
3. Which metrics confirm the change actually helped?

**Guidance:** Ownership preserves domain quality yet creates a bottleneck. Try pairing, backup reviewers, contract tests, and explicit invariants; finish top-priority features before starting more. Measure work item age, wait times, throughput, regressions, and teammate code familiarity—not the owner's commit count.

### Case D — Users Change Cancellation Rules

Initially, any future appointment could cancel freely. User testing and new policies introduce late-cancellation fees and expert approval for certain session types.

**Questions:**

1. Which model elements need review?
2. Which features are impacted?
3. How do you deliver a small slice without misstating cancellation fees?

**Guidance:** Revisit `BookingPolicy`, `Appointment` states, fee/cancellation concepts, approval rights, and cutoff timestamps. Split features such as "Determine cancel eligibility by session type and cutoff," "Calculate cancellation fee," and "Submit approval-required cancel request," with boundary-time acceptance tests. Never assume all session types share identical refund or confirmation flows.

### Case E — Nice Demo Yet Feature Lacks Real Value

An FDD team demos "Create booking" on mock data. Against the real API, timeouts occur after booking creation and customers retry. The team wants to mark Done because UI is complete.

**Questions:**

1. Why does running on mocks fail to prove completion?
2. What states or invariants are missing from the domain model?
3. What must Design by Feature and Build by Feature do next?

**Guidance:** Mocks do not prove partner contracts under failure. Add Pending/Confirmed/indeterminate states, idempotency, and reconciliation; align with domain experts, fix interaction design, add integration tests and completion gates. If data-loss risk remains, never call it Done or expand rollout prematurely.

### Case F — Choosing an Approach for an Interrupt-Driven Team

An eight-person team builds scheduling software and handles daily incidents. Domain rules are rich, yet 30% of capacity goes to urgent support. A manager wants FDD with a three-month locked features list and strict class owners.

**Questions:**

1. Which parts of FDD help right away?
2. Where do Kanban and Scrum/XP complement?
3. Why are a locked features list and rigid code-edit locks risky?

**Guidance:** Domain modeling and small features clarify complex behavior. Kanban exposes WIP, urgent bugs, and blockers; XP enables early tests and integration. If using Scrum, respect Sprint Goal, DoD, and Scrum accountabilities. Features lists must adapt to feedback, and class ownership needs backups so flow does not stall.

## 18. Workshop Exercise: From Business Domain to Verifiable Features

### 18.1. Prompt

A platform enables **online consultation booking**. Consultants have daily working hours, breaks, confirmed appointments, Pending requests, and customer reschedule/cancel rules. Users span time zones. The team is unsure whether the partner API supports safe retries.

In a 45–60 minute workshop:

1. **Write a one-sentence product goal** stating customer outcome.
2. **Create a glossary** with at least six concepts, relationships, and open questions.
3. **Draw a simple domain model:** objects/concepts, states, rules.
4. **State three invariants**, including one for concurrent requests.
5. **Create two feature sets** and at least six small action–result–object features.
6. **Flag one high-risk feature** and design a timeboxed spike to test assumptions before heavy building.
7. **Pick one feature for Design by Feature**, draw its interaction, and write two acceptance scenarios.
8. **List Build by Feature completion criteria** covering review, tests, integration, and critical failure cases.
9. **Draft an initial sequence plan** based on value, risk, dependencies, and real capacity.
10. **Choose two flow metrics and two outcome/quality signals** to inspect after delivery.

### 18.2. Capture Template

| Item | Team's Answer |
| --- | --- |
| **Product outcome** | ... |
| **Domain concepts & definitions** | ... |
| **Relationships & invariants** | ... |
| **Unverified assumptions** | ... |
| **Subject areas / feature sets** | ... |
| **Behavior-driven features list** | ... |
| **Dependencies & initial order** | ... |
| **Feature team / collaborators** | ... |
| **Design of one feature** | ... |
| **Acceptance criteria & tests** | ... |
| **Integration / completion conditions** | ... |
| **Flow, quality, outcome signals** | ... |
| **Model review trigger / date** | ... |

### 18.3. Concise Sample Answer

**Outcome:** "Customers independently book valid consultations, know their status, and never hit double bookings."

**Sample invariants:** No two confirmed bookings overlap for one single-capacity consultant; only authorized actors may cancel; identical retries never create a second booking.

**Availability feature set:** Determine open slots; exclude conflicting appointments; render slots in customer time zone.

**Booking feature set:** Validate request eligibility; create valid appointment; return consistent result on retry.

**Unknown:** Partner status behavior after timeout. Run a bounded sandbox spike testing retries and status polling, log reliability, and decide next steps.

**Signals:** Feature cycle time from start to ready-for-delivery; age of items awaiting API; customer booking success rate and duplicate/recovery defect count.

This answer is **one plausible model**. Teams must state assumptions and verification plans; a diagram earns no bonus points simply for having more classes.

## 19. Value-Driven FDD Practice Checklist

### Understanding Domain and Building Features List

- [ ] Overall model is sufficient and reviewed with domain experts.
- [ ] Terms like "requested," "confirmed," and "cancelled" have consistent definitions.
- [ ] Model captures behaviors, states, and invariants—not just storage tables.
- [ ] Key assumptions carry explicit confidence levels and verification plans.
- [ ] Features list is grouped by subject area/feature set and phrased around business outcomes.
- [ ] Features are small enough to design, implement, and verify in a short cycle.
- [ ] Purely technical tasks hold their proper supporting role rather than pretending to be finished user value.

### Designing and Building by Feature

- [ ] People who know relevant classes/rules participate on the feature team.
- [ ] Product decision authority and design/verification ownership remain distinct.
- [ ] Design by Feature focuses on key scenarios, invariants, and integration.
- [ ] Tests cover edge cases, retries, permissions, and network failures as warranted.
- [ ] Features are not called Done before meeting quality and integration standards.
- [ ] Class ownership does not turn into an unbacked single-person bottleneck.
- [ ] Model updates reach all affected features and tests.

### Learning and Continuous Improvement

- [ ] User feedback can reorder features or revise the model.
- [ ] Decisions lacking facts can use timeboxed spikes.
- [ ] Feature progress is cross-checked against WIP, cycle time, defects, and outcomes.
- [ ] Unfinished or blocked work is never hidden behind percentage reports.
- [ ] When combined with Scrum/Kanban/XP, accountabilities and ownership stay conflict-free.
- [ ] Every improvement aims at value and reliability across the **whole product**, not counts of classes, code, or tickets.

## 20. Key Takeaways

**Feature-Driven Development (FDD)** develops software from an **overall domain model** and **small client-valued features**. Its five processes form a structured cycle: **Develop an Overall Model → Build a Features List → Plan by Feature → Design by Feature → Build by Feature**. Modeling aligns concepts and invariants; the features list turns insight into behaviors ready to plan, verify, and integrate.

Three essentials to preserve:

1. **A domain model is not a frozen database diagram.** It is evolving understanding validated with domain experts, experiments, and working software.
2. **A feature is not a technical task.** A feature describes a valuable functional outcome; classes, APIs, UI, tests, and integration serve that outcome.
3. **Feature-by-feature work must reach verified value.** Design inspections, code inspections, unit tests, integration, and user feedback prevent glowing progress reports when the product is unusable or unsafe.

FDD helps greatly when domains are complex and collaborators need shared language. Avoid rigid class ownership, over-modeling, or freezing features lists despite change. Scrum can supply Sprint goals and inspect-and-adapt cadences; Kanban manages WIP and flow; XP enables safe testing and integration. **Select and combine practices to understand problems accurately, deliver incrementally, and learn fast from reality.**

### Foundational References

- Stephen R. Palmer and John M. Felsing, *A Practical Guide to Feature-Driven Development* (2002) — processes, features lists, roles, and FDD execution.
- Peter Coad, Eric Lefebvre, and Jeff De Luca, *Java Modeling in Color with UML* (1999) — object and domain modeling background related to FDD.
- Eric Evans, *Domain-Driven Design: Tackling Complexity in the Heart of Software* (2003) — further perspective on domain modeling and ubiquitous language; **DDD is not synonymous with FDD**.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — Agile values prioritizing working software, early feedback, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — early delivery, technical excellence, simplicity, and continuous improvement.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Sprint, Product Goal, Sprint Goal, Definition of Done, and Scrum Team accountabilities.
- [The Kanban Guide](https://kanbanguides.org/) — Definition of Workflow, WIP, throughput, cycle time, and work item age.
