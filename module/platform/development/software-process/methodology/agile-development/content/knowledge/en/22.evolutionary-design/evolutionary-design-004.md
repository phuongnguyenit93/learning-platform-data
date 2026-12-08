# Modular Design to Reduce Dependencies and Limit Change Impact

> **Chapter:** Evolutionary Design  
> **Module:** **AGILE_DEVELOPMENT** — applying Agile values and principles to develop adaptive software through early feedback, incremental product delivery, and continuous improvement; practicing user stories, backlogs, Scrum, Kanban, XP, and workflow measurement to select effective ways of collaborating.

A consultation booking system is running steadily. The Product Owner receives feedback that on weak networks, clients resend booking requests and sometimes receive two appointments. Developers plan to fix the deduplication logic. Yet instead of editing one clear area, they must modify screens, HTTP controllers, multiple business services, persistence layers, notification senders, and dozens of tests coupled to internal structure. Every change introduces unexpected bugs.

This is a problem of **uncontrolled dependencies** and **change impact** (or *blast radius*). In Agile, new requirements, experiment outcomes, and user feedback continually shift plans. When software structure causes a small edit to ripple across many places, the team struggles to ship small Increments, loses predictability, and begins fearing change.

**Modular design** divides a system into parts with **clear responsibilities, high internal cohesion, reasonable external dependencies, and sufficiently stable interaction contracts**. As a result, when a rule changes, the team knows **where to edit**, **what must not break**, and **how to verify impact**. This is the foundation of **evolutionary design**: architecture adjusts step by step based on evidence, neither freezing prematurely nor accepting chaotic structure.

Modularization does not mean "splitting into as many microservices as possible" or "giving every class an interface." Good design **establishes the right boundaries for important reasons to change**, while avoiding unnecessary abstraction and operational costs.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain **cohesion**, **coupling**, **information hiding**, **encapsulation**, and **change impact** with software examples.
2. Distinguish business modules from packages, classes, libraries, deployable services, and build-tool modules; recognize why folder splits alone do not create real boundaries.
3. Identify boundaries based on **responsibilities and reasons to change**, draw dependency diagrams, and spot circular dependencies or cross-boundary access.
4. Design **communication contracts** hiding implementation details, apply **Dependency Inversion** when beneficial, and control data and temporal coupling.
5. Propose how to split a booking system into modules with clear responsibilities, handling deduplication rules and partner API integrations without unreasonable change propagation.
6. Execute incremental refactoring backed by behavior-protecting tests, contract tests, and impact measurement instead of full rewrites.
7. Evaluate trade-offs among **modular monolith**, shared libraries, and microservices; connect modularization practices with Scrum, Kanban, XP, and early feedback.

## 2. Optimizing for Change, Not Just Pretty Diagrams

### 2.1. Why Does Limiting Change Impact Matter?

Suppose a system has three areas:

- **Booking:** create, hold, confirm, reschedule, and cancel appointments.
- **Notification:** send emails/SMS and track notifications.
- **Availability:** compute bookable time slots.

Customers request an email template change. With a clear design, edits stay primarily in Notification; Booking merely supplies facts or a meaningful event. If Booking directly builds HTML, knows SMTP settings, and queries the email template table, a simple presentation change touches core booking logic.

Conversely, if the Product Owner changes the rule **"a consultant cannot have two overlapping confirmed appointments,"** that change belongs to Booking and may affect Availability at a **defined business contract**. Necessary impact should never be hidden: changing a key rule must be checked everywhere it truly applies. Modularization separates **legitimate impact due to changed business meaning** from **accidental impact due to poor dependency structure**.

### 2.2. Three Types of Change to Distinguish

| Change type | Example | How good modular design helps |
| --- | --- | --- |
| **Business policy change** | Disallow rescheduling within two hours before a session. | Place the rule in the responsible module; update related behavioral tests and contracts. |
| **Infrastructure/technical change** | Switch SMS provider, swap HTTP client library. | Keep business logic decoupled from provider-specific SDKs, configs, or payloads. |
| **User interaction change** | Add a mobile app alongside the web UI. | Reuse business behavior via clean APIs/use cases instead of duplicating rules in each UI. |

The goal is not changing a single line of code in every situation. A new rule affecting multiple behaviors may legitimately require edits in several places. The goal is **predictable, justified, and verifiable impact**, not random sprawl.

### 2.3. What Is Change Impact?

**Change impact** can be understood across multiple dimensions:

1. **Source code:** How many classes, packages, and modules must change?
2. **Tests:** How many tests break due to changed behavior versus coupling to internal details?
3. **Deployment:** How many components must be built, released, or synchronized?
4. **Data and contracts:** Must data migrate, APIs change, or consumers update?
5. **People:** How many teams must coordinate, wait for reviews, or approve?
6. **Operations:** Does it affect monitoring, rollback, permissions, and recoverability?

**A low count of edited files** does not automatically prove good design: one giant file running the whole system requires editing one place yet is hard to understand and error-prone. Evaluation must examine **responsibility scope, actual propagation, quality, and coordination cost**.

## 3. Core Principles of Modular Design

### 3.1. Cohesion — Strong Internal Focus Within a Module

**Cohesion** answers: *Do the responsibilities inside this module genuinely belong to the same purpose?*

The **Booking** module can include booking requests, confirmation policies, deduplication handling, and Appointment lifecycle because these concepts collaborate to ensure valid appointments. If Booking also manages marketing newsletters, payroll invoices, and UI themes, its boundary is far too broad.

**Poor example:**

~~~text
utils/
  BookingUtil
  PriceUtil
  EmailUtil
  SecurityUtil
  CalendarUtil
~~~

The name **utils** says very little about ownership or reason to change. A few small stateless helpers may live in a shared library when truly stable, yet dumping all business rules into "utils" blurs boundaries.

**More intentional example:**

~~~text
booking/
  BookingPolicy
  Appointment
  BookingApplicationService

availability/
  AvailabilityService
  WorkingCalendar

notification/
  NotificationService
  MessageTemplate
~~~

This is still only an illustrative layout: module quality depends on **who is allowed to call what and where rules live**, not folder names.

### 3.2. Coupling — Dependencies Between Modules

**Coupling** is the degree to which one part of a system must know or rely on details of another. A useful system cannot have **zero dependencies**; modules must collaborate to deliver features. What must be reduced are **unnecessary dependencies, dependencies on volatile details, and circular dependencies**.

| Structure | Assessment |
| --- | --- |
| Booking calls an Availability contract returning slot bookability. | Purposeful, controllable dependency. |
| Booking imports internal types from the SMS SDK. | Dependency for the wrong reason: changing providers forces edits in Booking. |
| Notification directly reads/writes the Appointment table to decide status. | Leaks data ownership and business rules. |
| Booking calls Notification; Notification calls Booking back to finish a transaction. | Risk of circular dependency and unclear execution order. |
| One shared library holds every entity and business rule across the entire company. | Small changes can force cascading builds and releases. |

### 3.3. Encapsulation and Information Hiding

**Encapsulation** groups related state and behavior together and exposes valid operations. **Information hiding** deliberately **conceals implementation decisions likely to change** so external modules do not depend on them.

For instance, Booking can expose **requestBooking(...)** with a clear outcome, while SQL tables, idempotency keys, and internal transactions remain details that controllers or Notification never manipulate directly. When storage structures change, the business contract has a chance to stay intact.

**Limit:** Hiding details does not mean hiding **business meaning**. If a client can receive a Pending status, the return contract must expose it openly; you cannot name an operation Confirmed while silently hiding that it is still waiting.

### 3.4. Separation of Concerns

Rules for booking confirmation, UI rendering, sending notifications, persistence, and error observability change for different reasons. Separating them by **concern** keeps specialized modules from needing to understand every detail.

Yet purely technical layering like **controllers/services/repositories** spread across the entire product does not automatically ensure good business separation. If every use case passes through a **CommonService** aware of every domain entity, coupling remains dense.

### 3.5. Single Responsibility at the Module Level

One way to apply the **Single Responsibility Principle** is to ask: *How many independent groups of reasons can force this module to change?*

For example:

- Policies on "how far in advance cancellations are allowed" change via booking business rules.
- Email copy changes via communications teams.
- Email transport libraries change via providers.

If all three force edits to the same shared module, revisit the boundary. Still, do not split **every method** into its own module: excessive thin boundaries create needless coordination and debugging overhead.

### 3.6. Evolutionary Design Principles

Evolutionary design does not require predicting every change for the next ten years. The team:

1. Starts with a **simple design meeting known requirements**.
2. Places clear boundaries where **reasons to change differ or risks are high**.
3. Uses **testing and continuous integration** to enable safe structural edits.
4. Gathers feedback and spots real pain points.
5. **Refactors** when evidence shows current structure impedes change.

One module may need splitting after a few iterations; another may deserve merging because an old boundary causes excessive chatter. **Ability to revise design** is as vital a quality as the initial design diagram.

## 4. Choosing Module Boundaries by Reasons to Change

### 4.1. Start from the Business Language

For a booking system, ask domain experts and product owners:

- How does an "available slot" differ from a "hold" and a "confirmed appointment"?
- Who decides whether an Appointment is valid?
- If we switch notification providers, should booking rules change?
- If cancellation policies change, what information do payment and notification systems need?
- Which invariants must be protected inside the same transaction?

The answers sketch **responsibility boundaries**, after which you decide how to organize packages, build modules, or deployable services.

### 4.2. Example Boundary Layout for a Booking System

| Module | Primary responsibility | What it should hide | Contract other modules need to know |
| --- | --- | --- | --- |
| **Booking** | Accept requests, validate and create/cancel/reschedule bookings, protect anti-overlap invariants. | Transaction mechanics, booking storage schema, retry handling algorithms. | Booking creation outcomes, states, and public domain events. |
| **Availability** | Calculate bookable slots from schedules and relevant conditions. | How work calendars, holidays, and raw inputs are aggregated. | Availability queries with clear semantics. |
| **Notification** | Compose and deliver notifications based on business outcomes. | SMTP/SMS SDKs, notification retries, template rendering. | Notification requests with type and required data. |
| **Identity/Authorization** | Authenticate and authorize actions. | Identity provider, specific tokens/configs. | Subject identity and justified permission decisions. |
| **Partner Integration** | Translate contracts between application and partner systems. | Partner-specific payloads, error codes, SDKs, retry/timeout policies. | Gateway ports and result types expressed in internal semantics. |

This is a **suggested decomposition**, not a mandatory standard architecture. In a small system, Availability and Booking can reside in the same module if they change together and splitting introduces complex chatter. In specialized domains, Notification may carry its own business obligations rather than being purely a technical adapter.

### 4.3. Do Not Confuse Bounded Context with Microservice

A **bounded context** in Domain-Driven Design (DDD) is a boundary within which a model/terminology has consistent meaning. It helps identify module candidates, yet **does not mean every bounded context must be a microservice**. A cleanly structured monolith (*modular monolith*) can contain multiple domain language regions.

For example, "Customer" in Booking may mean booking identity and permissions, whereas in Billing it means a payment subject. Never force both areas to share one object carrying dozens of fields merely because the name matches. Contracts across regions need minimal data with **clear semantics**, not shared internal models.

### 4.4. Analyzing Reasons to Change with a Matrix

Suppose expected changes include:

| Change | Booking | Availability | Notification | Partner Integration |
| --- | --- | --- | --- | --- |
| Update email template | No edit needed | No edit needed | **Edit** | No edit needed |
| Change holiday calculation algorithm | May affect contract if meaning shifts | **Edit** | No edit needed | No edit needed |
| Swap partner calendar SDK | No edit if contract holds | No edit if contract holds | No edit needed | **Edit** |
| Add Pending state to booking flow | **Edit** | May adjust hold rules | May add suitable notification | May update mapping |
| Add duplicate-creation guard on retries | **Edit and verify invariant** | May need integration tests | Should not change email logic | May need idempotency support |

The "May" cells represent **intentional impacts to evaluate**, not proof of flawed design. When a change **purely to email layout** forces edits to Booking and the Appointment database, that is the signal of unreasonable coupling.

## 5. Seeing Dependencies as a Network, Not Just Code Imports

### 5.1. Types of Coupling to Recognize

| Coupling type | Example | Danger | Intentional mitigation |
| --- | --- | --- | --- |
| **Compile-time/code** | Booking imports SMS SDK classes. | Library swap forces rebuild/edits across modules. | Use domain contracts or boundary adapters. |
| **Data/schema** | Notification directly updates the Appointment table. | Schema edits break other modules and violate data ownership. | Use APIs/query projections/events suited to the need. |
| **Temporal** | Booking only succeeds if SMS responds immediately. | Notification outage blocks bookings. | Consider async notifications if domain allows; use retry/outbox when needed. |
| **Behavioral/semantic** | Two modules interpret Pending differently. | Contracts compile yet misbehave. | Business examples, contract tests, versioning, and shared language. |
| **Deployment** | Editing an email template forces deploying multiple services together. | Hard to release and roll back independently. | Minimize volatile shared libraries; maintain contract compatibility. |
| **Organizational** | Only one person may edit any Booking class. | Review queues and knowledge bottlenecks. | Pairing, backup owners, reasonable review policies. |
| **Operational** | Every UI request synchronously chains across five services. | High latency, many failure points, hard to trace. | Shorten synchronous chains; align boundaries with real flows. |

**No single technique eliminates every form of coupling.** An interface reduces SDK coupling, yet cannot fix inconsistent definitions of Pending or a shared database edited by every team.

### 5.2. Dependency Direction Diagram

~~~mermaid
flowchart LR
    UI["Web/Mobile UI"] --> APP["Booking Application"]
    APP --> CORE["Booking Domain"]
    APP --> AVAIL["Availability Contract"]
    APP --> OUT["Notification Port"]
    APP --> PARTNER["Partner Gateway Port"]
    AVIMPL["Availability Module"] -. "implements" .-> AVAIL
    NOTIF["Notification Adapter"] -. "implements" .-> OUT
    EXTERNAL["Partner Adapter"] -. "implements" .-> PARTNER
    EXTERNAL --> API["External Partner API"]
    APP --> REPO["Booking Repository Port"]
    STORE["Booking Persistence Adapter"] -. "implements" .-> REPO
~~~

The diagram separates **how Booking states its needs** from **how adapters satisfy those needs**. Interfaces/ports sit at appropriate boundaries so business logic avoids importing partner SDKs. The diagram does not mean creating an interface for every method or turning each box into a microservice.

### 5.3. Circular Dependencies Spread Changes Widely

**Bad example:**

~~~text
booking -> notification -> customer -> booking
~~~

When Booking updates the Customer concept, circular imports or responsibility loops appear; building, testing, and reuse become entangled. A module dependency graph should follow intentional **abstraction layers and responsibilities**.

**One way to decouple:**

~~~text
booking -> notification-contract
notification -> notification-contract

booking -> customer-identity-contract
customer-identity-adapter -> customer-identity-contract
~~~

However, shared contract libraries also carry costs: versioning, domain semantics, and ownership. **Do not create a giant common-contract** where changing one enum forces rebuilding every app. Contracts should stay **narrow, consumer-stable, and versioned**.

### 5.4. Diagrams Cannot Replace Verification

A diagram without cyclic arrows **does not prove** the system has no runtime cycles. For instance, Booking publishes an event, Notification handles it and synchronously calls Booking back to "finalize confirmation," creating a behavioral cycle. The team must check:

- Import/build relationships (static).
- Synchronous or asynchronous call flows (runtime).
- Schema/state ownership.
- Events and failure-handling chains.
- Deployment, configuration, and operational dependencies.

## 6. Module Contracts: Stable in Meaning, Flexible in Implementation

### 6.1. Contracts Must Clarify Behavior, Not Only Signatures

An interface like **book(request): AppointmentId** does not state:

- If no slots remain, what happens?
- If the client resends the same request after timeout, is a duplicate created?
- If the appointment is Pending, is an unconfirmed AppointmentId returned?
- Who is authorized to book on someone else's behalf?
- Does notification failure affect appointment validity?

Good contracts specify **inputs, outcome semantics, errors, invariants, and timing conditions**. A Java interface checks signatures, yet **does not prove business compatibility**.

### 6.2. A Narrow Port Model

Suppose Booking needs to check a consultant's schedule. The port can be expressed in business terms:

~~~java
// Illustrative Java pseudocode, omitting concrete type definitions.
public interface AvailabilityReader {
    AvailabilityDecision checkBookable(
        ConsultantId consultantId,
        TimeRange desiredRange
    );
}

public record AvailabilityDecision(
    boolean bookable,
    String reasonCode
) {}
~~~

This is a **discussion-level** contract; in a real product consider timing policies, timezones, system failures, and the fact that two concurrent requests may pass the check before saving. **checkBookable** only provides information; Booking must still enforce invariants authoritatively when recording the appointment.

Poor design passes **VendorCalendarSdkResponse** carrying vendor-specific error codes, HTTP metadata, custom date types, and partner tokens into Booking. When the provider changes, all business code must change.

### 6.3. Dependency Inversion Principle (DIP)

**DIP** suggests high-level policy modules should not depend directly on low-level implementation details; both should depend on suitable abstractions. Abstractions should reflect **the caller's needs** rather than merely wrapping a vendor interface verbatim.

**Before inverting dependencies:**

~~~java
public final class BookingService {
    private final VendorCalendarClient client =
        new VendorCalendarClient("provider-specific-config");

    public void book(BookingCommand command) {
        VendorSlotResponse result =
            client.reserveSlot(command.toVendorPayload());
        // Domain logic coupled to SDK, payloads, and specific error codes.
    }
}
~~~

**After clarifying boundaries:**

~~~java
public interface PartnerReservationPort {
    PartnerReservationResult reserve(ReservationRequest request);
}

public final class BookingService {
    private final PartnerReservationPort reservationPort;

    public BookingService(PartnerReservationPort reservationPort) {
        this.reservationPort = reservationPort;
    }

    public BookingOutcome book(BookingCommand command) {
        // Check permissions and business invariants at the appropriate layer.
        PartnerReservationResult result =
            reservationPort.reserve(command.toReservationRequest());
        return mapBusinessOutcome(result);
    }
}

// Edge adapter: translates provider payloads and errors.
public final class VendorReservationAdapter
        implements PartnerReservationPort {
    private final VendorCalendarClient vendor;

    public VendorReservationAdapter(VendorCalendarClient vendor) {
        this.vendor = vendor;
    }

    @Override
    public PartnerReservationResult reserve(ReservationRequest request) {
        // Tested mapping: timeout, retry, rejection, unknown state.
        return mapVendorResponse(vendor.reserve(request));
    }
}
~~~

This is **conceptual illustrative code, not complete enough to compile or run in production**: types, permissions, error handling, and consistency mechanisms are omitted. The lesson is that Booking **never instantiates specific SDKs and never uses partner payloads as domain language**.

### 6.4. Dependency Injection Differs from Dependency Inversion

**Dependency Injection (DI)** is a technique supplying dependencies from outside, such as passing an adapter into a constructor. **Dependency Inversion (DIP)** is a principle about **dependency direction and abstraction level**.

A class receiving a **VendorCalendarClient** directly via DI remains tightly coupled to the SDK if domain logic uses vendor error codes and data types. DI aids runtime substitution and testing; it does not automatically create the right contract.

### 6.5. Reasonable Abstraction vs. Overengineering

If a system has a single simple, stable pricing formula with no independent reason to change, creating **PricingStrategyFactoryProviderRegistry** with seven interfaces makes the design harder to grasp. Ask:

- Is there **at least one real reason to change or testing need** requiring this boundary?
- Does the contract hide a **genuinely volatile** detail?
- Do callers need to understand less than before?
- When adding a variant, how many places must be edited?
- Do reading, debugging, and configuration costs outweigh the benefits?

**Evolutionary design prioritizes boundaries needed today and the ability to add boundaries tomorrow**, rather than inventing every speculative abstraction upfront.

## 7. Separating Data Dependencies: Who Owns Information and Rules?

Many systems have tidy packages yet stay tightly coupled because **every module reads and writes the same set of tables**. Changing one column breaks reporting, notifications, appointments, and partner integrations together. Code boundaries are not yet real data boundaries.

### 7.1. Data Ownership Does Not Require Separate Databases

**Data ownership** means one module holds **responsibility for interpreting and protecting the meaning/state** of data within its scope. Other modules interact through agreed contracts.

In a **modular monolith**, modules can share **the same database server** and even the same physical database while ensuring:

- Booking owns Appointment creation, confirmation, cancellation, and anti-overlap invariants.
- Notification never directly updates Appointment status.
- Reporting receives semantically clear projections/queries or suitable read replicas.
- Schema migrations are checked with consumers before changes.

You do not need separate physical databases merely to demonstrate modularity. Conversely, with microservices, separate physical databases **do not guarantee** independence if services synchronously cross-call each other to read every internal field.

### 7.2. Harm of Cross-Boundary Data Access

**Before improvement:**

~~~sql
-- Example: Notification module querying Booking's internal table directly:
SELECT customer_email, start_time, status
FROM appointments
WHERE appointment_id = :id;
~~~

Suppose Booking restructures its table, moves `customer_email` elsewhere, or adds a **Pending** status. Notification can misbehave silently without the compiler noticing.

**Alternative direction:** Booking publishes a **BookingConfirmed** event or provides an **AppointmentSummary** with sufficient fields and semantics:

~~~json
{
  "eventType": "BookingConfirmed",
  "eventId": "evt-123",
  "appointmentId": "apt-456",
  "customerId": "customer-789",
  "confirmedAt": "2026-05-12T09:00:00Z",
  "schemaVersion": 1
}
~~~

Payload is illustrative only. Do not dump full customer profiles or tokens into events just to "avoid an API call." Notification must obtain or format recipient addresses legitimately under privacy and access policies. **Events describe business facts that happened**, not secret commands for Notification to mutate Appointment.

### 7.3. Event-Driven Design Reduces Coupling Yet Adds Complexity

If Booking calls SMS synchronously inside a transaction, SMS network failures can block bookings. Emitting an event after booking confirmation and sending notifications asynchronously can reduce **temporal coupling** when business rules permit.

Yet this introduces new questions:

- Events may be delivered **at least once**; do consumers handle duplicates safely?
- Does the system prevent lost events if the DB commits successfully and the process crashes before publishing?
- When does consumer state update, and what lag is acceptable?
- If messages arrive out of order or with new schemas, how do consumers react?
- If notification fails, should the booking be cancelled?

**Transactional outbox** is a common way to record business changes and event-publishing intent in the same data transaction, then dispatch reliably. It does not grant free "end-to-end exactly-once": event IDs, idempotent consumers, monitoring, and suitable retries are still needed.

### 7.4. Choose Strong Consistency for True Invariants

The **invariant prohibiting two appointments for one slot** may require strong consistency control where booking state is owned. Do not accidentally split "check availability" and "save booking" across two asynchronously communicating services without proper reservation/coordination mechanisms.

You can use transactions and constraints within one module, or explicit reservation, idempotency, and reconciliation protocols in distributed systems. **No modularization principle permits sacrificing correctness just to reduce code coupling.**

### 7.5. Mechanisms to Avoid Spreading Schema Changes

When transitioning from a string **status** field to a versioned state model, use **expand–migrate–contract**:

1. **Expand:** add new structures while continuing to support legacy consumers.
2. **Migrate:** convert data and move consumers to the new usage; measure errors and coverage.
3. **Contract:** drop old structures only once confident zero consumers depend on them.

In multi-service systems, account for consumers that do not deploy simultaneously. If a shared table exists unavoidably, define clearly who owns compatibility and the deprecation timeline rather than assuming column renames are safe.

## 8. Modules vs. Runtime Boundaries: Modular Monolith or Microservices?

A **module** is a boundary of responsibility and dependencies. A **microservice** is a separate deployment and operational boundary. The two concepts are not synonymous.

### 8.1. Modular Monolith

A **modular monolith** is an application deployed as one primary unit yet organized into modules with clear APIs and data/internal boundaries. It benefits from local transactions, IDE refactoring, simpler integration testing, and fewer operational moving parts.

**Strengths:**

- Easy to evolve code structure and models inside one repository/process.
- Avoids network overhead for internal calls.
- Protects key invariants using clear local transactions.
- Easy to start small and split gradually when real reasons emerge.

**Limitations:** Shared deployment can couple release timing across modules; code may get called directly across boundaries if not guarded by architecture rules, package visibility, module tests, or build checks. A "monolith" packed with circular dependencies **does not become a modular monolith** simply by renaming folders.

### 8.2. Microservices

Independently deployable services are helpful when there are:

- Genuinely distinct deployment/change cadences across parts.
- Strong organizational, operational, and distributed monitoring capabilities.
- Relatively stable business/data boundaries.
- Significant independent scaling, security, or lifecycle needs.

**Costs to account for:** networking and timeouts, cross-service observability, distributed data, contract versioning, multi-unit deployments, secure inter-service communication, retries, error handling, and consistency. **Splitting microservices along the wrong boundaries** forces small changes to coordinate multiple teams and deploy multiple services—precisely what modularization aimed to avoid.

### 8.3. Purpose-Based Comparison

| Question | Modular monolith | Microservices |
| --- | --- | --- |
| Can clear business modules be organized? | **Yes.** | **Yes**, though not automatically. |
| Independent deployment per module? | Usually no: primarily one deploy unit. | Possible, if contracts and data are truly independent. |
| Cross-boundary transactions? | Easier to manage within same process/DB under sound ownership rules. | Requires distributed consistency design or workflow redesign. |
| Operational overhead? | Typically lower at small/medium scale. | Higher due to networking, observability, and many moving parts. |
| Coupling hazards? | Direct imports, shared tables, common classes. | Synchronous call chains, shared schemas, API versioning, lockstep deploys. |
| When worth choosing? | Need learning speed, consistency, low overhead. | Clear independence needs and capability to run distributed systems. |

**The optimal choice cannot be deduced mechanically from repository size or Developer headcount.** A small product with strict consistency rules may belong in a monolith; a large organization may need multiple services—yet both still need solid modular design.

### 8.4. Do Not Optimize Independent Deployment at All Costs

If every "book appointment" user story requires editing Booking, Availability, Notification, and Customer APIs and deploying four services on the same day, the system has many microservices yet **low independent changeability**. When evaluating architectural quality, ask **how often a typical change requires synchronizing multiple components**, rather than counting services.

## 9. End-to-End Scenario: Swapping Calendar Providers Without Editing Business Logic

Suppose Booking currently integrates an external API to hold consultation slots. The current provider changes pricing policies, and the Product Owner wants to trial another provider. Meanwhile, customers are reporting confirmation bugs after timeouts.

### 9.1. Before Architecture: SDK Coupling Spreads Across the System

~~~mermaid
flowchart LR
    UI["Booking UI"] --> CTRL["Booking Controller"]
    CTRL --> SVC["BookingService"]
    SVC --> VENDOR["VendorCalendarSDK"]
    CTRL --> VENDOR
    NOTIF["NotificationService"] --> VENDOR
    TEST["Integration Tests"] --> VENDOR
    VENDOR --> API["Vendor API"]
~~~

Problems:

- Both Controller and Notification use SDK response types.
- Vendor-specific error codes are interpreted in multiple layers.
- Timeout/retry logic is duplicated.
- Testing a new provider requires changing UI, service, and tests.
- The business rule "no double booking" lacks a clear single owner.

**When swapping providers, the large blast radius comes not from changed business rules, but from technical decisions leaking everywhere.**

### 9.2. Step One: Write Behavior-Protecting Tests

Before restructuring, the team captures existing behavior with **characterization tests** and defines **desired** behavior:

- Submitting a valid request yields one accurate booking outcome.
- Two competing requests do not create two confirmed bookings for the same slot.
- Resending the same identifier does not create extra bookings.
- Timeout after server processing returns **unknown or reconciliation status**, never assuming failure.
- Vendor rejection of an occupied slot maps to a clear business outcome.
- Notification never sends a Confirmed message while the booking is Pending.

**Distinction:** Characterization tests show **how the system currently behaves**, without certifying that behavior as correct. When uncovering existing bugs, add new tests describing **correct behavior** before or during the fix.

### 9.3. Step Two: Create a Port with Internal Semantics

~~~java
// Illustrative interface; types express intent only.
public interface ReservationGateway {
    ReservationResult submit(ReservationAttempt attempt);
    ReservationStatus query(ReservationReference reference);
}

public sealed interface ReservationResult
        permits Accepted, Rejected, Pending, Unknown {
}

public record Accepted(ReservationReference reference)
        implements ReservationResult {}
public record Rejected(String businessReason)
        implements ReservationResult {}
public record Pending(ReservationReference reference)
        implements ReservationResult {}
public record Unknown(String correlationId)
        implements ReservationResult {}
~~~

This snippet illustrates Java versions supporting sealed interfaces/records; it is not complete production code. It expresses **outcomes meaningful to Booking**, rather than forcing Booking to handle dozens of vendor-specific HTTP codes and payloads.

**Key point:** If a vendor cannot query outcomes after a timeout, the interface must not pretend to offer certainty. Model the **Unknown** state and suitable reconciliation/recovery policies.

### 9.4. Step Three: Translate via an Adapter

The current provider's adapter maps vendor-specific states, errors, and payloads into the internal contract. The team writes **contract tests** verifying:

| Scenario | Expected internal port result |
| --- | --- |
| Vendor confirms success | **Accepted(reference)**. |
| Vendor reports waiting needed | **Pending(reference)**. |
| Vendor rejects per rule | **Rejected(reason)**. |
| Timeout with unknown processing outcome | **Unknown(correlationId)**, never defaulting to Rejected. |
| Resend same idempotency key with idempotent vendor | Result compatible with prior attempt; no extra booking created on partner side. |

Mock tests only prove the adapter matches simulated responses. To know whether the vendor **truly** behaves that way, run sandbox/real contract tests with appropriate data and evaluate environment limits.

### 9.5. Step Four: Migrate Callers, Measure, and Remove Legacy Dependencies

The team migrates `BookingService` to `ReservationGateway`, then updates controllers and Notification so they no longer import SDK types. This can happen **slice by slice**, without rewriting everything at once.

~~~text
Before:
UI -> Controller -> BookingService -> Vendor SDK
       \---------------------------> Vendor SDK
Notification ----------------------> Vendor SDK

After:
UI -> Booking API -> Booking Application -> ReservationGateway
                                                  ^
                                                  |
                                          Vendor Adapter -> Vendor API
Booking (Confirmed event) -> Notification
~~~

Once consumers migrate and tests pass, remove unused imports/libraries. You can trial the new adapter behind a feature flag and controlled rollout **if the system permits**; never use a feature flag to silently execute real duplicate bookings across two providers without overlap protection.

### 9.6. Verifying the Benefits

To confirm modularization helped, check:

- Do SDK changes still force edits to Booking domain and UI?
- Did the number of edited areas and coordinating teams drop for typical integration changes?
- Do contract tests for both adapters share identical business meaning?
- Did the lead time from requesting a retry fix to safe delivery decrease?
- Did duplicate data bugs, unresolved timeouts, or wrong notifications rise?

Never conclude "class count grew by 12, so architecture improved." Some new classes isolate responsibilities; too many pointless pass-through wrappers increase reading and debugging costs.

## 10. Boundary Testing: Verify the Right Things Without Locking Internal Details

Modularization works best when **tests specify contracts and invariants** instead of mirroring implementation structure. If renaming a private helper breaks hundreds of tests even though behavior is unchanged, the test suite increases coupling.

### 10.1. A Balanced Testing Strategy

| Test layer | What to prove | Example |
| --- | --- | --- |
| **Domain unit tests** | Core rules, states, and calculations are right. | Reject cancellation past deadline; logical anti-overlap checks. |
| **Module/service tests** | Booking public API behaves across scenarios. | **requestBooking** returns Accepted/Pending/Rejected cleanly without leaking SDKs. |
| **Contract tests** | Provider and consumer align on shape and **semantics**. | Adapter maps timeouts, retries, and business errors. |
| **Integration tests** | Real DB, queues, APIs, and transactions work together. | Two concurrent requests do not persist conflicting bookings. |
| **Selective end-to-end tests** | Critical slice from UI to usable state. | Customer books and receives accurate status through real steps. |
| **Production observability** | Real operational behavior stays within assumptions. | Duplicate rate, latency, Unknown rate, retry counts. |

Do not write thousands of E2E tests for every tiny branch. Business conditions can be proven at the **lowest layer with sufficient context**, supplemented by targeted integration/end-to-end tests for real boundaries.

### 10.2. Contract Testing Differs from Mocked Testing

Suppose Booking unit tests use a **fake ReservationGateway** returning Accepted. That proves Booking handles Accepted as desired. It **does not prove** `VendorReservationAdapter` always returns the right result on vendor timeouts.

Verify at least:

1. Which outcomes does `ReservationGateway`'s contract define?
2. Does the real adapter map received situations accurately?
3. Does the vendor uphold the assumptions the adapter relies on?
4. When contracts change versions, do legacy consumers keep working?

**Contract tests do not replace** security testing, cross-transaction invariant enforcement, or user outcome tracking.

### 10.3. Guarding Boundaries with Automated Checks

In Java systems, teams can use:

- **Package visibility / Java modules** where helpful to limit exposed APIs.
- **Build-level dependency rules**, allowing modules to import only permitted modules.
- **Architecture tests** (such as ArchUnit) verifying no package/module cycles and that domain never depends on adapters.
- **CI** ensuring refactorings do not break contracts or cause regressions.
- **Code reviews** watching for data/SDK leaks, circular dependencies, and semantic shifts.

**Architecture rules should not be overly rigid.** When an exception is justified by a reasoned design decision, document the rationale, owner, and review plan; never disable all tests as a shortcut to "make it green."

### 10.4. Conceptual Architecture Rules Example

~~~text
Rule A: booking.domain MUST NOT import notification.*, vendor.sdk.*, web.*
Rule B: booking.application ONLY accesses booking.domain and explicit ports.
Rule C: adapters may depend on ports, but ports do not depend on adapters.
Rule D: No dependency cycles among high-level modules.
Rule E: Only the data-owning module directly modifies its tables/state.
~~~

These are illustrative rules to adapt to the real architecture. For example, if a core value-type library is shared widely, the team may permit that shared dependency. What matters is **understood, verifiable rationale**, rather than an aspirational diagram.

## 11. Incremental Module Refactoring While Delivering Value

**Refactoring** changes code structure while **preserving observable behavior** within a defined scope. Changing booking policy from "immediate Confirmed" to "Pending" is a **behavior change**—it may accompany refactoring yet needs explicit requirements and tests; never label everything a refactor to skip business discussions.

### 11.1. Sequence for Decoupling a Tightly Coupled Module

1. **Pick a justified slice:** a recent request that hit many places, a recurring bug, or a delivery bottleneck.
2. **Map actual dependencies:** imports, runtime calls, shared schemas, shared deployment units, review bottlenecks.
3. **Specify behavior to preserve:** write characterization tests for current behavior, plus tests for correct behavior if bugs appear.
4. **Define a narrow contract:** consumer-oriented API/port including errors and key invariants.
5. **Separate adapters or logic by responsibility:** move parts across the new boundary incrementally.
6. **Migrate consumers progressively:** one call path or use case first; keep backward compatibility as needed.
7. **Verify CI, contracts, integration, and data:** look beyond unit tests alone.
8. **Remove old dependencies:** once all call paths have migrated and been verified.
9. **Measure results:** change lead time, impacted tests, bugs, work item age, and Developer feedback.

### 11.2. Strangler Pattern and Anti-Corruption Layer

When a large system cannot change all at once, the team can apply the **strangler pattern**: place a routing seam, build new functionality behind a clear boundary, migrate features gradually, and eventually retire the legacy code.

An **anti-corruption layer (ACL)** translates between the new model and legacy/partner models so external terms or technical quirks do not infect the domain. An ACL can be a narrow adapter/mapper, not necessarily an independent service.

~~~text
Booking Domain (internal language)
       |
       v
Reservation Port
       |
       v
Anti-Corruption / Vendor Adapter
       |
       v
Legacy / Partner API (external language)
~~~

**Warning:** If the translation layer starts accumulating all Booking business logic and product decisions, you merely moved the "god module" elsewhere. Keep the ACL focused on **contract translation, blast-radius containment, and communication**, not knowing everything.

### 11.3. Keep Changes Small and Reversible

A twelve-week modularization branch merged only on the final day carries high risk. Prefer:

- Creating one port and adapter for one key use case first.
- Getting protective tests into CI before shifting dependencies.
- Avoiding changing schemas and public contracts simultaneously unless required.
- Using **expand–migrate–contract** when legacy consumers exist.
- Using feature flags/canaries where transaction safety allows, with rollback plans.
- Reviewing the model from feedback instead of waiting for an entire refactoring program to end.

**Not every change reverses easily:** data migrations, committed transactions, sent notifications, and public APIs leave lasting effects. Evaluate rollback feasibility upfront rather than assuming flipping a flag suffices.

### 11.4. When Not to Split Modules Immediately

Not every long class or cross-package import must be fixed in the current Sprint. Defer or trial narrowly when:

- No evidence shows current boundaries cause notable bugs or costs.
- Software is very early-stage and the domain model has not settled.
- A proposed split cannot be verified safely with current team capabilities.
- Splitting boundaries introduces network chains, distributed transactions, and new costs exceeding benefits.

**Never act solely to chase "clean architecture" on a diagram.** Yet also do not wait until change becomes nearly impossible before investing. Revisit **change frequency, propagation, and risk** periodically.

## 12. Change Impact Analysis Through a Concrete Exercise

Suppose the Product Owner proposes:

> "Customers can reschedule at least two hours before consultation start; rescheduling must ensure no two confirmed appointments overlap."

### 12.1. Define Behavior and Conditions

**First, ask business questions:**

- Is "at least two hours" measured by server time, customer timezone, or Consultant timezone?
- Is the exact **120-minute** boundary included?
- Can a **Pending** appointment be rescheduled?
- Does rescheduling preserve the old slot if the new slot fails to reserve?
- Are fees or notifications triggered upon rescheduling?
- If two reschedule requests arrive concurrently, what is the final state?

These questions can **expand the business contract**. Modularization cannot substitute for unclarified policy decisions.

### 12.2. Module Impact Map

| Module | What may need to change? | What should not spontaneously need changes? |
| --- | --- | --- |
| **Booking** | Reschedule policy, concurrency control, transactions, and outcome states. | SMTP config and email rendering. |
| **Availability** | Look up alternative slots; update contract if hold rules change. | SMS provider. |
| **Notification** | Add reschedule confirmation template after success. | Anti-overlap invariants and direct Appointment writes. |
| **Partner Integration** | Map reschedule/hold operations, timeouts, and reconciliation if API requires. | UI color display rules. |
| **UI / API** | New slot selection flow, status display, and clear error messages. | Internal transactions, Booking schema queries. |
| **Tests/observability** | Boundary tests, contract tests, concurrent integration, error tracking. | Private helpers not affecting contracts. |

Do not use this table to insist "only Booking may change." An **end-to-end** change has legitimate touchpoints. The goal is **bounding edits to real responsibilities**, not denying changes in modules that consume outcomes.

### 12.3. Boundary Case Test Matrix

| Condition | Expectation to align on |
| --- | --- |
| Reschedule at 121 minutes remaining | Allowed if other rules pass. |
| Reschedule at exactly 120 minutes | Allowed under "at least two hours"; needs exact time convention. |
| Reschedule at 119 minutes | Rejected with clear reason. |
| New slot just taken by another customer | No conflicting booking created; old booking kept or cancelled per chosen contract. |
| Retry after timeout | Does not reschedule twice accidentally; offers reconciliation state. |
| Notification delivery fails | Does not corrupt committed reschedule result; handled with suitable retries. |
| Another user attempts to reschedule someone else's appointment | Rejected without leaking sensitive info. |

**Note:** Testing exact time boundaries requires controlling clocks in tests and using proper time types; comparing date strings can fail across timezones or DST. Access control and consistency rules must be enforced server-side, not just in UI.

### 12.4. What Does a Good Outcome Look Like?

After a Sprint or small delivery cycle, the team can demonstrate:

- The two-hour reschedule rule is enforced consistently across entry points.
- Deduplication and reconciliation have concurrency/timeout tests.
- Notification never mutates Booking directly, and vendor SDKs never leak into the domain.
- Unrelated modules needed no edits.
- The Increment or feature meets quality criteria and receives real usage feedback.

If software runs accurately yet changing one time policy requires editing the entire system, structure needs adjustment. If structure looks neat yet **fails to protect invariants**, it is still not a good design.

## 13. Measuring Adaptability and Establishing Architecture Fitness Functions

A neat module diagram does not prove structure will help the team six months from now. Observe **actual changes** and, where feasible, automate boundary checks with **architecture fitness functions**—checks/observations verifying whether the architecture still upholds desired properties.

### 13.1. Balanced Metric Groups

| Perspective | Suggested signal | What it helps detect | Limitation |
| --- | --- | --- | --- |
| **Change impact** | Number of modules edited for a single-responsibility change. | Abnormal propagation and wrong coupling. | Legitimate end-to-end features may touch multiple modules. |
| **Dependency health** | Dependency cycles, internal imports, build coupling. | Breached boundaries or inverted dependency directions. | Does not fully measure data/runtime coupling. |
| **Contract stability** | Consumers forced to change simultaneously on an API edit. | Brittle public contracts or missing compatibility. | Stable contracts can still carry wrong business rules. |
| **Delivery flow** | Cycle time, WIP, throughput, work item age, review/owner waits. | Whether architecture slows change delivery. | Affected by work type, team, and priorities. |
| **Quality** | Regressions, data errors, incidents, invariant verification depth. | Whether modularization preserves correctness. | Must inspect severity and detection methods. |
| **Outcome** | Task completion rate, user feedback, time to value. | Whether improvements make the product more useful. | Outcome shifts alone do not prove architectural causation. |
| **Developer experience** | Time to locate edit points, coordination steps, onboarding speed. | Cognitive load, people bottlenecks. | Qualitative signals require broad sampling. |

Do not set a goal that "every pull request edits only one module." Adding a **Pending** state legitimately touches Booking, API, and UI. What matters is **explainable propagation that leaves unrelated modules intact**.

### 13.2. Illustrative Fitness Functions

~~~text
FF-01: No direct dependency cycles among business modules.
FF-02: booking.domain never imports vendor.sdk, notification.adapter, or web.
FF-03: Only booking.persistence directly writes Appointment state.
FF-04: Every ReservationGateway adapter passes the shared contract test suite.
FF-05: Concurrent requests never create two overlapping confirmed bookings.
FF-06: Adding an email template never requires editing or redeploying Booking domain.
FF-07: Swapping vendors never exposes vendor-specific error codes in public API/domain.
~~~

Checks can take several forms:

- **Static:** import analysis, dependency graphs, package visibility, and public API checks.
- **Dynamic:** contract tests, concurrency tests, fault injection in safe environments.
- **Operational:** rollout checks, error rates, latency, and post-change behavior.
- **Periodic empirical checks:** take a typical change, record edit locations and lead time from clarification to delivery.

Do not pick fitness functions solely because they are easy to automate. A **zero import cycles** rule is useful, yet does not rule out runtime event/call cycles. Combine multiple sources of evidence.

### 13.3. Trial Example: "Swap SMS Provider"

The team runs a simulated change:

> "Switch from SMS provider A to B while keeping booking rules and notification copy identical."

**Architectural expectation:** Edits stay largely in Notification adapter/config/tests; Booking knows nothing about provider payloads or SDKs. If Appointment, BookingPolicy, and UI pages must change even though **business meaning is unchanged**, details have leaked.

**Note:** A new SMS provider might introduce new capabilities, limits, or obligations, meaning internal contracts might **genuinely need changes**. The goal is not hiding important differences, but stopping needless technical details from spilling over.

### 13.4. Do Not Turn Architectural Metrics into Gameable Targets

Rewarding **interface counts** leads Developers to build pointless wrappers. Penalizing **modules edited per PR** pushes teams to merge everything into one giant module. Measuring **green test counts** while skipping integration tests leaves concurrency bugs undetected.

Use metrics as **diagnostic and learning tools**, never as individual leaderboards or the sole definition of "clean architecture."

## 14. The Evolutionary Design Loop in an Agile Cadence

Modular design pays off when embedded inside the **product and engineering loop**, rather than run as an isolated architecture project detached from real feedback.

~~~mermaid
flowchart TD
    A["New need / bug / feedback"] --> B["Clarify behavior and invariants"]
    B --> C["Map impact and current dependencies"]
    C --> D{"Is structure adequate to change safely?"}
    D -->|Yes| E["Implement small slice"]
    D -->|No| F["Add protective tests and refactor boundaries"]
    F --> E
    E --> G["Unit + contract + integration tests"]
    G --> H["Controlled delivery and observation"]
    H --> I["Measure outcomes, flow, bugs, and change cost"]
    I --> J["Update backlog and architectural understanding"]
    J -. "Next iteration" .-> A
~~~

### 14.1. Changes Driven by User Feedback

Suppose customers want to **reschedule** and the team realizes Appointment logic is scattered across controllers, notification handlers, and database triggers. Instead of duplicating the rule in a new UI, the team:

1. Clarifies reschedule policy with the Product Owner and domain experts.
2. Marks every place currently enforcing the rule.
3. Writes tests proving accurate states.
4. Centralizes the rule inside Booking cleanly.
5. Exposes clear APIs/use cases for old and new UIs.
6. Ships a small slice and monitors bugs and user feedback.

The team may include **feature-enabling refactoring**. Never dismiss all quality work as "non-value-adding" simply because users cannot see a new class; reducing defects and increasing adaptability is part of value.

### 14.2. When Are Architecture-Only Changes Justified?

Not every technical improvement must ride alongside a feature today. When a build bottleneck, schema flaw, or code coupling repeatedly slows Sprints, a standalone architectural item may be justified. Articulate:

- **Current problem:** e.g., every SMS change forces Booking rebuilds.
- **Evidenced cost:** cascading edit counts, defects, or wait time.
- **Smallest option:** extract one adapter/contract first.
- **Expected benefit:** swap vendors without touching business logic; test adapters independently.
- **Verification:** trial provider swap or inspect dependency graphs and contract tests.

Avoid "rewrite everything to be cleaner" without clear boundaries, success criteria, or rollback plans.

### 14.3. Scrum: Limiting Change Impact to Protect the Sprint Goal

In Scrum:

- **Product Owner** is accountable for maximizing value and effective Product Backlog management.
- **Developers** select Sprint work, create the Sprint Backlog, maintain quality, and build the Increment.
- **Scrum Master** helps the team apply Scrum and improve effectiveness.

A requirement change may prompt Developers to revisit module structure, negotiate scope with the Product Owner as understanding grows, and **never lower the Definition of Done**. Refactoring and tests enable useful Increments without modifying the whole system every time the Sprint Backlog shifts.

The **Sprint Goal** provides focus; it does not freeze initial backlog items into an immutable list. Bounded structural improvements protecting correctness can serve the goal far better than marking buggy tickets Done.

### 14.4. Kanban: Exposing Coordination Costs of Dependencies

Kanban can visualize work waiting on **class owner review**, **cross-module testing**, **schema changes**, or **partner approvals**. Limiting WIP and pulling work based on completion capacity prevent starting new features while existing changes remain blocked.

If work item age spikes at the review step of a shared module, it may signal **organizational/architectural coupling**. Inspect ownership, knowledge sharing, and module boundaries rather than merely scheduling more meetings.

### 14.5. XP: Safe Architectural Changeability

Extreme Programming's **TDD, CI, refactoring, and pair programming** reinforce evolutionary design:

- TDD for clear rules builds a safety net for structural changes.
- CI surfaces cross-module integration bugs early.
- Continuous refactoring prevents structural debt from accumulating until project end.
- Pairing and knowledge sharing reduce single-owner module bottlenecks.
- Small slices provide feedback before design direction hardens too far.

**TDD alone does not prove architecture right**, yet quality tests are essential for improving boundaries without gambling with user data.

## 15. Anti-Patterns That Commonly Sabotage Modularization

| Anti-pattern | Symptom | Consequence | Adjustment |
| --- | --- | --- | --- |
| **God module / God service** | One place handles booking, email, payments, reporting. | Every edit touches the same spot; hard to understand and test. | Identify distinct responsibilities and reasons to change; extract tested slices. |
| **Bloated shared kernel** | Every module shares and edits a giant Customer/Appointment model. | Adding one field triggers mass rebuilds/deploys. | Split into small, stable contracts or map per consumer. |
| **Scattered anemic domain** | Business rules duplicated across controllers, UI, triggers, adapters. | Invariants diverge when one path changes. | Assign clear domain ownership; APIs serve behavior. |
| **Interface for every class** | Many classes are one-line pass-throughs with no variants or boundaries. | Harder reading and debugging; higher design cost. | Abstract dependencies only with clear justification. |
| **Premature microservices** | One feature requires calling/deploying multiple small services together. | Network coupling, distributed transactions, high ops cost. | Consider modular monolith and data boundaries first. |
| **Cross-module table access** | Notification directly updates Appointment. | Exposes schema, breaks invariants, complicates migrations. | Clear API/event/projection contracts and data ownership. |
| **Events lacking stable semantics** | Generic EventChanged names dumping internal objects. | Consumers couple to internal structure and ordering. | Events state business facts with versioning and minimal schemas. |
| **Ignoring unknown states** | Timeouts assumed to be definite failures. | Retries create duplicate transactions or corrupted data. | Model Unknown/Pending, idempotency, and reconciliation. |
| **Tests locked to private details** | Renaming helpers breaks hundreds of tests. | Blocks refactoring even when behavior is intact. | Test contracts/behaviors; keep internal tests proportionate. |
| **Static dependency cycles** | Booking → Notification → Booking. | Hard to build or assign responsibility independently. | Invert dependencies, use ports/adapters, or split responsibilities. |
| **Runtime dependency cycles** | Event handlers synchronously call back to finish initial transactions. | Hard to trace, timeouts, cascading failures. | Clarify workflow owner; shorten synchronous chains where suitable. |
| **Org-chart modules** | Packages named TeamA/TeamB instead of domain/change drivers. | Reorgs force software restructuring. | Design around durable responsibilities and meaningful communication. |
| **Uniform cookie-cutter modules** | Every module has exactly three files and one interface. | Cosmetic boundaries ignore real complexity. | Size modules by cohesive responsibility. |
| **Big-bang rewrite** | Months of rewriting, few Increments, hard rollback. | High risk and lost feedback. | Incremental refactoring/strangler, CI, and clear measurements. |
| **Measuring only edited file counts** | Architecture scores rise by cramming everything into one file. | Masks integration risks and complexity. | Measure change impact alongside behavior, flow, and quality. |

### 15.1. Quick Warning Sign: Editing One Thing Breaks Tests Elsewhere

Suppose changing SMS delivery breaks `BookingPolicy` unit tests because it imported an SDK DTO. That signals Booking coupled to Notification internals. Trace the **actual dependency path**, rather than just moving the DTO into a package named **common**.

Conversely, if changing cancellation policy updates both Booking tests and cancellation-notice tests, that may be a **meaningful business impact**. Classifying accurately prevents "restructuring" merely to hide necessary domain relationships.

### 15.2. Consequences of "Putting Everything in Common"

Shared libraries reduce duplication **when concepts are genuinely stable**, like numeric value types or standardized serialization helpers. Placing all Customer, Appointment, NotificationMessage, VendorResponse, BusinessRule classes, and enums into one common module forces every team onto lockstep version upgrades.

**Duplicating a small, simple structure across a boundary** is sometimes cheaper than a brittle shared semantic model. Choose based on **cost of change and compatibility**, not duplicated line counts alone.

### 15.3. Do Not Invert Dependencies Merely to Hide a Cycle

If Booking and Notification call each other because workflow ownership is unresolved, adding two interfaces might make the **import cycle vanish** while the **runtime cycle remains**. Answer:

- Who owns the final state?
- What is the primary business action?
- Which component merely reacts to outcomes?
- What may be eventual versus requiring strong consistency?
- When a step fails, who decides retries, compensating cancellations, or reconciliation?

Only after clarifying the flow should you choose interfaces, events, or transactions.

## 16. Making Boundary Decisions Using a Trade-Off Matrix

No "least-coupled" design fits every situation. Direct coupling is sensible when two parts always change together and need simple transactions. Other boundaries justify coordination overhead for security or independent team lifecycles.

| Option | Benefits | Costs/risks | When worth trying |
| --- | --- | --- | --- |
| **Keep two pieces in one cohesive module** | Low overhead, easy transactions, simple debugging. | Boundary may broaden if change drivers diverge later. | Closely tied concepts changing together. |
| **Split two modules in the same app** | Clear APIs, controlled imports, easy refactoring/integration. | Requires managing communication and visibility. | Two responsibilities with distinct reasons to change. |
| **Use port + adapter** | Hides providers/infra details, flexible testing. | Extra types, mapping, and abstraction. | High volatility or critical external boundary. |
| **Use async events** | Reduces synchronous waiting, decouples execution timing. | Eventual consistency, retries, idempotency, harder tracing. | Consumers react after business facts; lag acceptable. |
| **Split into independently deployed service** | Independent deploy/scale/lifecycle if designed well. | Network, ops, data, and contract complexity. | Clear independence need and strong ops readiness. |
| **Merge overly chatty modules** | Shortens call chains, simplifies invariants and ownership. | May trade off partial release independence. | Current boundary slices across one shared responsibility. |

### 16.1. Six Questions Before Splitting

1. Do the two parts **change for the same reason**?
2. Is there an **invariant forcing atomic consistency** at one point in time?
3. Does the caller truly need to know the provider's **internal details**?
4. Will the resulting module have a **small, clear contract**?
5. If split, how much do **calls, mappings, retries, ops, and coordinating teams** grow?
6. Can we **trial one slice** with tests and evaluate empirically instead of committing to a rewrite?

### 16.2. Pragmatic Rule: Defer Abstraction, Never Defer Correctness

When a part has no clear need to split, keeping the design simple makes sense. Yet **never defer access controls, data invariants, or quality standards** claiming "we'll add architecture later."

A practical strategy is **leaving a seam** at risky boundaries (like partner SDKs) with a small adapter, without building a generic plugin framework for ten nonexistent providers.

## 17. Case Studies and Guided Solutions

### Case A — Changing Email Forces Booking Edits

A team wants to add Vietnamese and English confirmation emails. They have to edit `BookingService` because it constructs HTML, stores SMTP settings, and calls the booking API.

**Questions:**

1. Which responsibilities are mixed inside `BookingService`?
2. How can the contract between Booking and Notification be separated?
3. What tests guarantee no "confirmed" email sends while an appointment is Pending?

**Guidance:** Booking owns appointment state; Notification owns rendering and delivery. Booking can publish **BookingConfirmed** after state commits; Notification handles templates/languages and retries. Tests must verify notifications align with committed state rather than letting a controller fire emails on button click.

### Case B — Circular Dependency Across Three Modules

The dependency graph has:

~~~text
booking -> notification
notification -> customer
customer -> booking
~~~

**Questions:**

1. Why do circular dependencies make changes harder?
2. If calls move behind shared interfaces while business flow still loops, is the problem solved?
3. Which module should own booking outcomes, and what facts does Notification need?

**Guidance:** Static and runtime cycles need separate analysis. Booking must own appointment state; Notification receives confirmed outcomes via contracts/events. Customer/Identity supplies identity facts as needed rather than returning full internal objects. Interfaces only help when altering **real dependency directions and responsibilities**, not masking business loops.

### Case C — Splitting Microservices to "Reduce Coupling"

A monolith has Booking and Availability modules. A manager wants to split them into two microservices immediately. However, creating an appointment requires atomic availability checks and slot holds on the same table within a transaction. The team lacks distributed tracing and contract rollout pipelines.

**Questions:**

1. What new coupling/risks does splitting services introduce now?
2. Can modules improve inside the same application first?
3. What evidence would justify independent deployment later?

**Guidance:** Splitting prematurely introduces distributed transactions, network failures, awkward data ownership splits, and lockstep deploys. Clarify domain ownership and invariant tests inside a modular monolith first. Revisit separate services when clear scaling/lifecycle/security independence and observability/contract readiness exist.

### Case D — Massive Test Breakage After a Behavior-Preserving Refactor

Developers rename a private method in `BookingService` for clarity. Two hundred unit tests fail because they mocked private helpers directly and asserted helper call order. No user behavior changed.

**Questions:**

1. What were the tests coupled to?
2. Which tests should stay and which should be rewritten?
3. How do we still prove anti-overlap booking and concurrency correctness?

**Guidance:** Tests locked onto implementation details. Refocus tests on APIs/use cases, domain rules, and observable contracts, keeping internal unit tests only where complex algorithms benefit. Add integration tests for transactions and concurrent bookings; never simply delete failing tests to get a green build.

### Case E — Vendor Codes Leaking into the Domain

A calendar vendor returns codes **E17, E23, E99**, and `BookingPolicy` checks them directly to decide status. A new vendor uses different codes with identical business meanings.

**Questions:**

1. Why is this contract/semantic coupling?
2. How should an abstraction avoid losing important details?
3. Which cases require testing against a real adapter?

**Guidance:** Translate vendor error codes into meaningful domain outcomes like Accepted, Rejected, Pending, Unknown inside the adapter; preserve details safely for reconciliation/logging. Write mapping contract tests, test timeouts/retries/idempotency in an appropriate sandbox, and track unknown outcomes. Never map all errors to "Rejected," which triggers retries and duplicate bookings.

### Case F — Adding a Two-Hour Cancellation Policy

New rule: customers can cancel at least two hours before session start; unconfirmed bookings follow different rules. Currently UI and a cron job enforce cancellation checks while Booking only saves state.

**Questions:**

1. Where should the business rule live?
2. Which boundary timestamps need testing?
3. If mobile and web UIs share an API, what design keeps them from diverging?

**Guidance:** Move the policy into the authoritative domain/module and expose clear check/cancel behavior to entry points. Test 119/120/121 minutes, permissions, timezones, Pending states, and concurrent races. UI may display helpful guidance, yet the server must enforce the rule itself.

### Case G — One Shared Library Change Ripples Across the Organization

All products share a **shared-model** module containing hundreds of DTOs and enums. Adding one Appointment status forces over ten teams to bump dependencies, rebuild, and sometimes adjust parsers despite not using Booking.

**Questions:**

1. Which types of coupling are occurring?
2. Should all DTOs move into a shared service instead?
3. How should contracts be split by consumer and transitioned incrementally?

**Guidance:** Overbroad shared models cause build, semantic, and release coupling. Separate contracts with clear ownership exposing only needed types; use versioning/adapters and compatibility windows while migrating consumers. Moving everything to one shared service merely shifts coupling to runtime without fixing root causes.

### Propagation and Coordination Cost Exercise

Changing **SMS providers** in the legacy system required editing **6 modules**, reviews from **4 teams**, and **8 working days** from start to verification. After introducing a Notification boundary, an equivalent provider swap required editing **2 modules**, **2 teams**, and **4 days**.

1. By what percentage did affected modules decrease?
2. By what percentage did change duration decrease?
3. Why can we not claim the new boundary alone caused 100% of the improvement?
4. Which quality and outcome signals should be cross-checked?

**Reference answers:** (1) \((6-2)/6\times100\%\approx66{,}7\%\); (2) \((8-4)/8\times100\%=50\%\); (3) change type, team skill, complexity, environment, and vendor differences may vary; (4) contract tests, notification failures, delivery accuracy, data privacy, recovery time, and user outcomes.

## 18. Workshop: Decomposing Modules from a User Story

### 18.1. Prompt

A team of five Developers and a Product Owner are building a booking system. Currently:

- **BookingService** handles bookings, cancellations, HTML email creation, and partner SDK calls.
- **CalendarUtil** holds both slot availability calculations and timezone conversions.
- **NotificationService** directly reads and writes the Appointment table.
- The controller queries the database for open slots, then calls `BookingService` to save.
- One single class owner is permitted to edit `BookingService`.

New requirement:

> "Customers can reschedule at least two hours before start time, while duplicate requests and partner API timeouts must not create duplicate bookings."

### 18.2. 60–75 Minute Practice Steps

| Suggested time | Team activity | Output |
| --- | --- | --- |
| 0–10 min | Write user outcomes, rules, and unclear cases. | Clear goal and assumptions/invariants list. |
| 10–25 min | Map current code, runtime, and data dependencies. | Dependency map, cycles, and leaked details. |
| 25–40 min | Propose boundaries by responsibility and reason to change. | Module table, owned data, public APIs. |
| 40–50 min | Design one port/adapter and define timeout outcomes. | Input/output contracts, errors, and unknown states. |
| 50–60 min | Design protective tests, impact map, and first refactor step. | Test cases and a safe actionable slice. |
| 60–75 min (optional) | Stress-test assumptions and critique the model. | Decisions to keep/revise boundaries and metrics. |

### 18.3. Technical Decision Sheet

| Item | Team notes |
| --- | --- |
| Which user outcome is required? | ... |
| Which business invariants must be protected? | ... |
| Expected changes and reasons to change? | ... |
| Current modules and bad dependencies? | ... |
| Proposed modules and owners? | ... |
| Public APIs/ports, inputs/outputs, and errors? | ... |
| Who may read/write which data? | ... |
| Synchronous or asynchronous, and why? | ... |
| Which behavior/contract/integration tests are needed? | ... |
| New costs/hazards introduced by splitting modules? | ... |
| First reversible refactoring step? | ... |
| Signals proving reduced impact? | ... |

### 18.4. One Reference Solution

1. **Booking** owns Appointment, permissions, reschedule policy, and anti-overlap transactions.
2. **Availability** exposes valid slot queries; boundaries clarify when checks are advisory versus requiring atomic holds.
3. **Partner Integration** translates vendor SDKs into `ReservationGateway`, covering Accepted/Pending/Rejected/Unknown.
4. **Notification** receives send triggers from committed outcomes without editing Booking tables.
5. **UI** uses booking/reschedule APIs with meaningful errors rather than deciding final validity itself.
6. **Tests** protect permissions, time boundaries, retries, concurrency, and timeouts; architecture checks block SDKs from entering domain packages.

Before deploying separate services, the team can implement these boundaries inside one application and evaluate complexity and cost. **Other answers can be valid** if invariants, responsibilities, contracts, and trade-offs are well justified.

## 19. Checklist for Controlled Change

### When Defining Boundaries

- [ ] We know which **user/domain** outcomes are needed and which rules must always hold.
- [ ] Modules are grouped by responsibility and reason to change, not only technical layers.
- [ ] Someone owns clarifying the semantics of each contract and dataset.
- [ ] Key static, runtime, data, and deployment dependencies have been examined.
- [ ] No unintended circular dependencies exist; unavoidable loops are understood and managed.
- [ ] Abstraction decisions have concrete rationale rather than padding interface counts.
- [ ] Modular monolith was weighed before accepting distributed system costs.

### When Designing and Implementing

- [ ] Contracts state behavior, outcomes, error cases, permissions, and unknown states.
- [ ] Domain avoids importing external SDK payloads and types unnecessarily.
- [ ] Key invariants are enforced authoritatively, not only in the UI.
- [ ] Internal data cannot be mutated arbitrarily by other modules.
- [ ] If using events, redelivery, idempotency, reconciliation, permissions, and monitoring policies exist.
- [ ] Behavior-protecting tests exist before refactoring, alongside contract and integration tests at boundaries.
- [ ] Changes are sliced small with consumer/schema transition and rollback plans.
- [ ] Quality bars are never lowered to make schedules or diagrams look good.

### When Validating Value

- [ ] Do typical changes require fewer coordinating modules/teams?
- [ ] Is remaining impact explainable by business reasons?
- [ ] Has time from request to safe Increment/release improved?
- [ ] Are regressions, data defects, security risks, and ops costs monitored?
- [ ] Can Developers locate edit points and test more easily?
- [ ] Are key architectural rules checked automatically in CI?
- [ ] Can the team revise boundaries as understanding grows instead of treating initial diagrams as immutable?

## 20. Core Takeaways

**Modular design to reduce dependencies** does not mean splitting software into as many tiny pieces as possible. It means **putting the right responsibilities in the right places, shielding volatile details behind clear contracts, and controlling where parts must collaborate**.

Remember five questions:

1. **What is this module responsible for?** Do its internals share the same reason to change?
2. **What does it depend on?** Essential domain semantics or volatile technology details?
3. **Which state and invariants does it own?** Can other modules mutate them directly?
4. **If one rule changes, how far does impact spread?** Can accidental propagation be separated while preserving needed business interactions?
5. **How do we prove the new design is better?** Behavioral, contract, and integration tests, flow data, defect rates, and outcomes—rather than counting packages or interfaces.

**Evolutionary design** repeats the cycle **understand needs → set boundaries → ship small slices → verify → refactor with evidence**. High-cohesion modules, meaningful contracts, sound dependency directions, and sturdy test nets let teams welcome new requirements **without cascading edits or gambling with quality**.

Scrum sets **goals and inspect-and-adapt cadence**; Kanban exposes **bottlenecks, WIP, and time to value**; XP provides **safe testing, integration, and refactoring**. Modular design lays the groundwork for all three approaches to deliver software incrementally, learn from users, and continuously improve.

### Further Reading

- David L. Parnas (1972), *On the Criteria To Be Used in Decomposing Systems into Modules* — modularization based on hiding design decisions likely to change.
- Robert C. Martin, *Clean Architecture* (2017) — dependency direction, boundaries, and separating policy from details.
- Martin Fowler, *Refactoring: Improving the Design of Existing Code*, 2nd edition (2018) — small structural changes protected by tests.
- Eric Evans, *Domain-Driven Design: Tackling Complexity in the Heart of Software* (2003) — domain modeling, ubiquitous language, and semantic boundaries.
- Neal Ford, Rebecca Parsons, and Patrick Kua, *Building Evolutionary Architectures* — architecture fitness functions and adaptive architecture methods.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Increment, Definition of Done, Sprint Goal, and empiricism in Scrum.
- [The Kanban Guide](https://kanbanguides.org/) — Definition of Workflow, WIP, cycle time, throughput, and work item age.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Principles](https://agilemanifesto.org/principles.html) — working software, technical excellence, simplicity, and responding to change.
