# Recognizing a Breakthrough When a New Model Simplifies Multiple Rules

In Domain-Driven Design (DDD), a domain model is not just a collection of classes mirroring database tables. A good model expresses how the business understands and operates its domain: which concepts matter, how they relate, which behaviors are valid, and why a decision is made.

A **deep model** captures the essential insights beneath surface-level scenarios. When a team discovers a new way of modeling that makes previously scattered rules natural, easy to express, and easy to control, that can be a **model breakthrough**. A breakthrough does not have to be a new algorithm or a massive architecture. Sometimes all it takes is noticing a missed business concept, separating two previously conflated states, or replacing a set of boolean flags with a meaningful lifecycle.

The key point is that the new model must help domain experts explain the business better, help developers place rules in the right locations, and make many scenarios simpler. A model with many classes or complex terminology is not necessarily a deep model. Depth comes from insight and the ability to explain and predict business behavior.

## 1. What Are a Deep Model and a Model Breakthrough?

An initial model usually starts from what the team can see: screens, forms, data tables, current workflows, or written requirements. The first modeling attempt may handle the happy path, yet once exceptions, deadlines, permissions, and intermediate states are added, logic begins to scatter.

A deep model emerges when the team understands the essence of the business better and finds a structure that expresses that essence. Rather than adding another condition per case, the team uncovers a concept or relationship that explains multiple cases at once.

A **breakthrough model** is a new model that creates a significant shift in how the business is understood and implemented. It typically shows these signs:

- One new concept explains multiple previously scattered rules.
- Exception cases become clearly named state transitions or conditions.
- Rules sit close to the data and behavior they protect.
- Domain experts see that the model reflects how they think and can use it to explain new scenarios.
- Code requires less coordination across independent flags, statuses, and conditions.
- Tests can be expressed in business scenarios rather than mocking piles of technical details.

### 1.1. Deep Does Not Mean Complex

A model with dozens of interfaces, generic types, and nested abstractions may simply increase the number of concepts developers must understand. Conversely, a single well-named value object or intermediate state can make a whole set of conditions easy to follow.

Distinguish between:

| Shallow or Artificially Complex Model | Useful Deep Model |
|---|---|
| Mirrors database fields | Expresses business concepts and rules |
| Many booleans and scattered conditional branches | Meaningful states, behaviors, and transitions |
| Creates a class for every noun in documents | Creates abstractions only when responsibilities and semantics are clear |
| Adds a new `if` for every exception | Multiple cases are explained by the same overarching rule |
| Developers must remember method call order | Model constrains invalid operations via API and invariants |
| Hard to predict outcomes in new scenarios | Behavior can be deduced from defined concepts and rules |

### 1.2. A Breakthrough Is an Improvement in Understanding, Not Just a Refactor

Refactoring can make code more readable without changing how the team understands the business. A model breakthrough goes further: it reveals a new way of interpreting the domain.

For example, previously the team treated "holding a seat" as an `isReserved` flag on course registration. After talking with operations, the team realized holding a seat is a time-bounded commitment that can be confirmed, released, or expired. The `SeatReservation` concept explains deadlines, timeout handling, registration cancellation, double-hold prevention, and offering seats to people on a waitlist. This is a change in the business model, not just renaming a field.

## 2. Signs the Current Model Is Shallow

Not every `if` is a problem. Business rules can have legitimate exceptions. What deserves attention are signs that the team has not yet found the right concepts or boundaries.

### 2.1. The Same Rule Appears in Multiple Places

A controller checks whether a course has open seats, a batch job checks it differently, and a message consumer forgets to check registration status. A single business change forces hunting down and editing multiple code branches.

This can signal that the rule lacks a clear owner. Identify which aggregate owns the invariant, which policy makes the decision, and which use case coordinates the action.

### 2.2. Multiple Booleans Create Invalid State Combinations

An entity might have:

```java
boolean isReserved;
boolean isConfirmed;
boolean isCancelled;
boolean isExpired;
boolean isOnWaitlist;
```

Five boolean flags create 32 representable combinations, whereas the business allows only a few states. For instance, a registration could simultaneously have `isConfirmed = true` and `isExpired = true`, or `isCancelled = true` and `isReserved = true`.

If flags represent mutually exclusive states, a state machine or status enum may fit better. If they are genuinely independent dimensions, do not cram them all into a single enum; distinguish their true nature properly.

### 2.3. Field Names Fail to Express Semantics

Fields such as `active`, `valid`, `processed`, `done`, or `status = 2` usually leave unclear:

- Who performed the action?
- Which condition caused the state to change?
- Does the state have an expiration?
- Can it revert to a prior state?
- Does reaching a state create any commitment or entitlement?

If a domain expert has to explain what a field means every time a developer asks, the model may be missing a properly named concept.

### 2.4. An Operation Must Update Multiple Objects in an Easily Forgotten Order

For example, when cancelling a registration, the caller must:

1. Change `Enrollment.status` to cancelled.
2. Decrement used seat count.
3. Clear the reservation flag.
4. Update the expiration timestamp.
5. Pick the next person on the waitlist.

If a caller forgets step 2 or 5, data becomes inconsistent. The team may not yet have modeled `Reservation` as a concept with a lifecycle and may not have determined which aggregate owns capacity.

### 2.5. Every New Case Adds Another Exception

If code increasingly contains branches like `if (isCorporate && isPriority && !isTrial && hasManualApproval...)`, check which role, commitment type, policy, or state those conditions represent. Do not simply keep adding flags if the initial classification no longer reflects the business.

### 2.6. Domain Experts and Developers Use the Same Word with Different Meanings

Developers say "registered," while operations staff only call it "seat held," and the training team only considers someone "enrolled" after payment or approval. One word is being used for several distinct events. This signals a need to distinguish concepts and points in time in the model.

## 3. Signs a New Model May Be a Breakthrough

A new model is worth considering when it reduces the number of rules you must remember and explains real scenarios cleanly.

### 3.1. Multiple Rules Follow from One Concept

Previously, the team had to manually check hold deadlines across multiple use cases. After modeling `SeatReservation` with `expiresAt`, rules such as confirming before deadline, releasing after expiration, and disallowing confirmation of expired reservations become natural behaviors of an object with a lifecycle.

### 3.2. Rules Are Expressed in the Domain Expert's Language

A specialist can say "the reservation expired," "the seat was released," or "the student on the waitlist was invited to hold the seat." Those phrases can directly become event names, states, behaviors, and tests.

### 3.3. The Model Predicts Unseen Scenarios

A good model does not only explain known examples. When a domain expert asks "what if the student pays right as the reservation expires?", the team can determine the rule from already modeled states and timestamps rather than adding an unrelated branch.

### 3.4. Invariants and Ownership Become Clear

The model shows who is allowed to change state, who protects capacity, and when a seat counts as committed. Different use cases no longer need to coordinate a string of setters.

### 3.5. Special Cases Decrease

A good abstraction turns multiple cases into variations of the same workflow. For example, cancelling a reservation and letting a reservation expire both lead to releasing a seat, yet have different causes and events. The model can share the release mechanism while keeping distinct business reasons.

### 3.6. The Model Surfaces Missing Business Questions

When sketching the reservation lifecycle, the team realizes they do not yet know when the timer starts, whether extensions are permitted, who can extend, how late payments are handled, and how long waitlisted students have to respond. A good model exposes questions for domain experts to decide instead of hiding them under a boolean.

## 4. Process for Searching for a Breakthrough

Breakthroughs usually emerge from multiple cycles of discussion, prototyping models, and validation. There is no automatic formula for producing a deep model, yet discovery can be organized with discipline.

### Step 1: Collect Real Scenarios

Do not start with a list of classes. Collect scenarios that business staff actually handle:

- Normal flow.
- Rejected cases.
- Modification or cancellation cases.
- Late arrivals or expirations.
- Two people requesting the same resource.
- Missing data or manual decisions.
- Corrections needed after completion.

Ask domain experts about actions, goals, evidence, timing, and consequences. Avoid asking only "what fields are there?" because fields usually reflect current storage rather than business structure.

### Step 2: Find Repeated Rules and Exceptions

Write rules as clear sentences:

- Only an active reservation may be confirmed.
- One seat cannot be held for two people at the same time.
- A reservation must be confirmed before its deadline.
- When a reservation is released, the next person on the waitlist may be invited.
- A waitlist invitation also has its own deadline.

Mark rules appearing across multiple use cases and rules frequently forgotten. This is where a concept or owner may be missing.

### Step 3: Separate Conflated Concepts

Ask whether words being used are truly synonymous:

- Is a registration request the same as enrollment?
- Is holding a seat the same as confirming a seat?
- Does successful payment equal eligibility to attend?
- Is cancelling a registration the same as a reservation expiring?
- Does a waitlisted person already have a seat or only a right to be invited?

If the answers differ, do not use a single field or status to represent all of them.

### Step 4: Look for a Concept That Consolidates Multiple Rules

Look for a business noun or relationship with its own lifecycle. Examples:

- Reservation: a spot held for an actor during a time period.
- Entitlement: right to use a service or resource.
- Commitment: an accepted commitment with fulfillment conditions.
- Allocation: a portion of a resource assigned to a demand.
- Settlement: the process of reconciling and completing financial obligations.

These are only candidates. Domain experts must confirm whether the concept truly exists in the business or is just a name invented by developers.

### Step 5: Define Identity, State, and Lifecycle

For the new concept, clarify:

- Does it have its own identity?
- When is it created and by whom?
- Which states are meaningful?
- Which transitions are permitted and under what conditions?
- Is there a deadline or effective time?
- When does it end?
- Must history be retained?

Not every concept is an Entity. If it is defined solely by value and has no independent lifecycle, a Value Object may be more suitable.

### Step 6: Place Invariants in the Right Boundaries

Determine which invariants must hold within a single transaction. If course capacity must not be exceeded, identify which aggregate or persistence mechanism enforces that.

If a rule requires coordinating multiple aggregates or contexts, do not assume a single aggregate can protect everything. Analyze consistency boundaries, reservations, policies, or an appropriate process manager.

### Step 7: Test the Model on Both Familiar and Unusual Scenarios

Walk the new model through collected scenarios. Ask:

- Can every step be expressed with named behaviors?
- Are there unreachable or inescapable states?
- Must any rule still be duplicated across callers?
- Does an exception case need its own concept?
- Can outcomes be explained without relying on technical details?

If a model only works for the happy path, it cannot yet be considered a breakthrough.

### Step 8: Compare the Old and New Models

Do not judge solely by a feeling that the new code looks cleaner. Compare the number of duplicated rules, the number of invalid state combinations representable, the number of places needing edits when a policy changes, traceability, and test clarity.

### Step 9: Re-validate with Domain Experts

Present the model using examples, states, and behaviors. Ask experts to verify both normal and exception cases. If they do not recognize the terms or cannot use the model to explain their work, adjust the language and structure.

### Step 10: Refactor Incrementally and Observe

Change the model within manageable scopes. Update tests, data, mappings, and integrations. After deployment, observe whether new scenarios genuinely become simpler to handle or whether complexity merely shifted elsewhere.

## 5. End-to-End Example: From Registration Flags to Seat Reservation

A training platform runs classes with limited capacity. Students can request to join, pay, hold a seat, confirm enrollment, or wait on a priority list.

### 5.1. Initial Model

A simple implementation might store:

```java
class Enrollment {
    Long id;
    Long studentId;
    Long courseId;
    boolean reserved;
    boolean confirmed;
    boolean cancelled;
    boolean expired;
    boolean waitlisted;
    Instant reservedAt;
    Instant paidAt;
}
```

Use cases check and update fields directly:

```java
if (!enrollment.isCancelled()
        && !enrollment.isExpired()
        && !enrollment.isConfirmed()
        && course.getAvailableSeats() > 0) {
    enrollment.setReserved(true);
    enrollment.setReservedAt(clock.instant());
}
```

When payment succeeds, another handler checks `reserved`, `expired`, `cancelled` and sets `confirmed = true`. An expiration job checks `reservedAt`. The cancellation flow must release the seat and inspect the waitlist. Many places must remember the same set of conditions.

### 5.2. Discovering the Insight

Through discussions with operations staff, the team discovers:

- "Holding a seat" is a temporary commitment, not official enrollment.
- A seat is held for a student until a specific point in time.
- If not confirmed before the deadline, the seat is released.
- Cancelling a confirmed reservation differs from letting a reservation expire.
- Waitlisted individuals do not yet own a seat; they are only invited when a spot opens.
- A waitlist invitation has its own deadline and can lapse.

The insight is that **a reservation has its own identity and lifecycle**. It is not merely a flag on `Enrollment`. This concept explains deadlines, hold rights, confirmation, release, and invitations.

### 5.3. New Model

```mermaid
stateDiagram-v2
    [*] --> HELD: create reservation
    HELD --> CONFIRMED: confirm before expiry
    HELD --> RELEASED: cancel
    HELD --> EXPIRED: deadline reached
    EXPIRED --> [*]
    RELEASED --> [*]
    CONFIRMED --> CANCELLED: cancel if policy allows
    CANCELLED --> [*]
```

The waitlist is modeled separately:

```mermaid
stateDiagram-v2
    [*] --> WAITING: join waitlist
    WAITING --> INVITED: seat becomes available
    INVITED --> ACCEPTED: accept before deadline
    INVITED --> EXPIRED: invitation deadline reached
    WAITING --> WITHDRAWN: leave waitlist
    EXPIRED --> [*]
    ACCEPTED --> [*]
    WITHDRAWN --> [*]
```

These two lifecycles are related yet not identical. A waitlist invitation can lead to creating a new reservation; it does not automatically turn into a confirmed reservation.

### 5.4. Named Behaviors

```java
public final class SeatReservation {
    private final ReservationId id;
    private final StudentId studentId;
    private final CourseOfferingId offeringId;
    private final Instant expiresAt;
    private ReservationStatus status;

    private SeatReservation(
            ReservationId id,
            StudentId studentId,
            CourseOfferingId offeringId,
            Instant expiresAt) {
        this.id = Objects.requireNonNull(id);
        this.studentId = Objects.requireNonNull(studentId);
        this.offeringId = Objects.requireNonNull(offeringId);
        this.expiresAt = Objects.requireNonNull(expiresAt);
        this.status = ReservationStatus.HELD;
    }

    public static SeatReservation hold(
            ReservationId id,
            StudentId studentId,
            CourseOfferingId offeringId,
            Instant now,
            Duration holdDuration) {
        if (holdDuration.isZero() || holdDuration.isNegative()) {
            throw new InvalidHoldDurationException(holdDuration);
        }
        return new SeatReservation(
            id, studentId, offeringId, now.plus(holdDuration));
    }

    public void confirm(Instant now) {
        if (status != ReservationStatus.HELD) {
            throw new ReservationNotHeldException(id);
        }
        if (!now.isBefore(expiresAt)) {
            status = ReservationStatus.EXPIRED;
            throw new ReservationExpiredException(id);
        }
        status = ReservationStatus.CONFIRMED;
    }

    public void release() {
        if (status == ReservationStatus.RELEASED) {
            return;
        }
        if (status != ReservationStatus.HELD) {
            throw new ReservationCannotBeReleasedException(id, status);
        }
        status = ReservationStatus.RELEASED;
    }
}
```

This code illustrates the core behaviors and preconditions. A real implementation must decide how to record an event when transitioning to `EXPIRED` and throwing an error, how to handle time via `Clock`, and how transactions keep reservation status and seat count consistent. Callers should not mutate `status` directly.

### 5.5. Consolidated Rules

| Old Rule | How the New Model Expresses It |
|---|---|
| Do not confirm an expired reservation | `SeatReservation.confirm(now)` checks `expiresAt` and status |
| Do not confirm a cancelled reservation | Only `HELD` status can transition to `CONFIRMED` |
| Cancelling a hold must free the seat | `release()` behavior with use case coordinating capacity update |
| Job must find overdue unconfirmed records | Query for `HELD` reservations with `expiresAt <= now` |
| Do not process a reservation twice | State transitions and idempotency by `ReservationId` |
| Waitlisted person does not have a seat yet | `WaitlistEntry` has its own lifecycle, creating an invitation only when a spot opens |
| Waitlist invitation has a deadline | `WaitlistInvitation` has a deadline and accept/expire behavior |
| Cancelling confirmed enrollment has different policy | Post-confirmation cancellation behavior checks a separate policy |

The breakthrough is not turning five booleans into an enum. The insight lies in recognizing that a reservation is a temporary commitment with identity, deadline, and lifecycle; a waitlist invitation is a separate concept. From there, multiple rules gain clear owners and names.

### 5.6. Consistency Boundaries Must Be Analyzed

If `CourseOffering` owns capacity and `SeatReservation` is a child entity in the same aggregate, the aggregate can protect the seat count invariant in one transaction. If each reservation is its own aggregate to handle high load, the "do not exceed capacity" invariant spans multiple aggregates and requires atomic allocation, counters/versions, or appropriate database constraints.

Do not split an aggregate just because a class grew large, nor pack every reservation into a giant aggregate if contention is too high. A deep model must go hand in hand with feasible consistency boundaries.

## 6. Measuring Whether the New Model Truly Simplifies

A breakthrough is not confirmed merely because the team likes the new names. Use evidence from rules, code, tests, and feedback from business practitioners.

### 6.1. Compare Rule Dispersion

Note where each rule is currently implemented. After refactoring, check whether the rule has one clear owner or is still duplicated across controllers, jobs, and consumers.

### 6.2. Count Invalid State Combinations

With mutually exclusive booleans, a model can represent many invalid combinations. A state machine narrows down valid states and allowed transitions. However, do not force independent dimensions into one enum just to reduce state count.

### 6.3. Check Ability to Explain New Scenarios

Present a scenario not used during design, such as payment arriving right as a reservation expires or a student leaving the waitlist after being invited. Can domain experts and developers use the model to determine behavior? If unrelated exceptions must be added, the model may not yet be deep enough.

### 6.4. Evaluate Impact When Policies Change

If hold duration changes from 10 minutes to 15 minutes, can the policy or configuration be updated in one place? If a new rule requires changing states and lifecycles, can the model express it without breaking other use cases?

### 6.5. Track Where Complexity Moves

A new model can simplify an aggregate while pushing lots of logic into mappers, factories, or process managers. Look at the whole system, not just one class. The goal is to clarify and control complexity, not hide it in another layer.

### 6.6. Use an Evaluation Table

| Criterion | Before New Model | After New Model |
|---|---|---|
| Hold rules | Many branches across many use cases | Reservation behaviors and invariants |
| Expiration | Job updates multiple flags | State transition by deadline |
| Cancellation | Caller frees seat manually | Use case invokes controlled release behavior |
| Waitlist | Boolean on Enrollment | Separate concept and lifecycle |
| Traceability | Relies on current fields | Can record events and transition timestamps |
| Tests | Set up many flag combinations | Test named states and transitions |

No single numeric metric for "depth" is needed. The comparison table forces the team to state clearly what was simplified and what remains complex.

## 7. Role of Domain Experts and Ubiquitous Language

Developers cannot unilaterally decide that a new abstraction is a business concept just because it makes code look nice. Domain experts must confirm the wording, boundaries, and consequences of the concept.

During a model discovery session:

- Use real examples and ask experts to recount what happened.
- Ask why a decision was made, who had authority, and what evidence was used.
- Separate homonyms or terms currently used inconsistently.
- Propose a term and ask the expert to use it in another scenario.
- Check whether the new term brings clarity or forces them to learn unfamiliar technical jargon.
- Record unanswered questions rather than filling them in with assumptions.

A good sign is when domain experts begin using the new concept to explain scenarios that previously took a long sequence of steps to describe. Once a term enters natural conversation, it may have become part of that context's Ubiquitous Language.

### 7.1. Use Event Storming or Example Mapping

Event Storming helps teams see commands, domain events, actors, policies, and related systems along a timeline. Example Mapping separates stories, rules, examples, and questions. Both techniques aid discovery without automatically producing a deep model; insights still must be verified and turned into behavioral models.

### 7.2. Ask About Boundary Conditions and Exceptions

Useful questions:

- What makes the business consider a request accepted?
- When does a promise or entitlement take effect?
- What invalidates a commitment?
- Can an action be reversed? If so, until when?
- When two people request one resource, who takes priority?
- Who has exception authority, and how are exceptions recorded?
- If the system does not know the outcome of an operation, what evidence do staff check?

These questions often uncover concepts like reservation, entitlement, allocation, settlement, or approval instead of merely adding fields.

## 8. Deep Models Can Emerge from Different Kinds of Insights

Not every breakthrough is a new Entity. Some common forms of insight include:

### 8.1. Separating Two Previously Conflated Concepts

For example, `OrderPlaced` differs from `OrderAccepted`; `PaymentAuthorized` differs from `PaymentCaptured`; `Customer` differs from `Recipient`. Once separated, previously ambiguous rules can be attached to the right concept.

### 8.2. Recognizing a Hidden Lifecycle

A status with a duration or multi-step progression may need its own identity and lifecycle. Reservation, approval, claim, and subscription are examples that may have independent lifecycles.

### 8.3. Recognizing a Policy or Strategy

A set of decision conditions might actually be an `EligibilityPolicy`, `PricingPolicy`, or `AllocationPolicy`. Once named, the team can test, version, and discuss it with authorized stakeholders.

### 8.4. Recognizing Time as Part of the Domain

`expiresAt`, `effectiveFrom`, `gracePeriod`, `cutoffTime`, or `settlementDate` are not mere timestamps. They can determine rights, obligations, or states. An explicit time model often eliminates scattered "if past date..." checks.

### 8.5. Recognizing Relationships Instead of Fields

A `CustomerTier` might result from a time-bounded membership relationship; `ProductAvailability` might depend on allocation by warehouse and time. Once relationships are modeled, boolean flags can be replaced by rule-bearing concepts.

### 8.6. Recognizing Responsibility Boundaries

A model can become deeper when separating concepts belonging to different Bounded Contexts. For instance, Sales owns sales commitments, Inventory owns stock reservations, and Shipping owns shipments. Do not combine them into one aggregate just because they appear on the same screen.

## 9. Distinguishing Breakthroughs from Over-Modeling

Seeking a deep model does not mean creating abstractions for every detail.

### 9.1. Signs of Over-Modeling

- Every field is wrapped in a class despite having no distinct semantics or invariants.
- An interface has only one implementation and no substitutability need or boundary to protect.
- A technical concept is named like a business term even though domain experts do not use it.
- A state machine has many states that do not correspond to real decisions or entitlements.
- A rule-engine framework is introduced despite few, stable rules.
- The model is so generic that multiple flags must be passed to express concrete cases.

### 9.2. Do Not Abstract Prematurely

If only one case is known, record the hypothesis and keep observing. A simple calculation inside the aggregate may suffice. Extract a policy, entity, or service only when there is distinct meaning, real variations, or a clear boundary of change.

### 9.3. Do Not Force Every Rule into One Abstraction

Two rules that look similar in code may carry different meanings. For example, user-requested reservation cancellation and automatic expiration both free a seat, yet causes, notifications, audits, and restoration rights may differ. Technical mechanisms can be shared while keeping distinct events and business language.

## 10. From Insight to Code: Keeping the Model Expressive

Once an insight is confirmed, translate it into a readable domain API.

### 10.1. Use Methods That Express Behavior

Instead of:

```java
reservation.setStatus("CONFIRMED");
reservation.setConfirmedAt(now);
reservation.setExpired(false);
```

use:

```java
reservation.confirm(now);
```

The method can check current state, expiration, and confirmation preconditions. Callers express intent rather than configuring fields manually.

### 10.2. Use Value Objects for Value Rules

For example, `HoldDuration`, `ReservationId`, `CourseOfferingId`, or `SeatNumber` can carry their own validation and semantics. Do not let raw integers or free-form strings appear everywhere when they represent rule-bearing concepts.

### 10.3. Use Domain Events to Record Meaningful Occurrences

Events like `SeatReserved`, `ReservationConfirmed`, `ReservationExpired`, and `ReservationReleased` help auditing and integration. However, Domain Events do not replace aggregates or invariants. Events are recorded after the domain accepts an action and must be published using appropriate transaction mechanisms.

### 10.4. Keep Application Services in an Orchestration Role

The application service loads aggregates, gathers required data, invokes policies/domain behaviors, persists changes, and coordinates side effects. It should not hold all reservation rules or mutate internal fields directly.

## 11. Verifying the Model Through Tests

Tests turn insights into executable examples. Good tests should use the business language and focus on behavior.

For example:

```java
class SeatReservationTest {
    @Test
    void cannotConfirmAfterExpiry() {
        Instant now = Instant.parse("2026-05-01T10:00:00Z");
        SeatReservation reservation = SeatReservation.hold(
            ReservationId.newId(),
            StudentId.of("STU-10"),
            CourseOfferingId.of("JAVA-101"),
            now,
            Duration.ofMinutes(10)
        );

        assertThrows(ReservationExpiredException.class,
            () -> reservation.confirm(now.plus(Duration.ofMinutes(10))));
    }

    @Test
    void cannotReleaseConfirmedReservationThroughHoldReleaseOperation() {
        SeatReservation reservation = confirmedReservation();

        assertThrows(ReservationCannotBeReleasedException.class,
            reservation::release);
    }
}
```

Helpers in the example should be defined per project. Tests must also cover:

- Successful confirmation before deadline.
- Confirmation exactly at expiration according to agreed boundary rules.
- Cancelling a held reservation.
- Expiring and releasing the seat exactly once.
- Confirmed reservations not being treated like temporary holds.
- Waitlist invitations having their own deadline.
- Two concurrent requests not exceeding capacity.
- Replaying commands or jobs not producing duplicate side effects.

### 11.1. Testing by Business Examples

Instead of naming a test `testStatusUpdate2`, use a name such as `reservationExpiresWhenConfirmationDeadlineIsReached`. The test name states the rule and lets domain experts participate in review.

### 11.2. Testing Invariants at the Right Level

Aggregate unit tests check internal logic. Database integration tests check locking, unique constraints, and atomic allocation. Application service tests check orchestration order. Do not rely on unit tests to claim concurrency is solved without testing the persistence boundary.

## 12. Questions That Help Spot Insights

During workshops or modeling sessions, these questions can help:

- Is any word being used to refer to multiple distinct events?
- Is there a rule everyone must remember that no object or policy owns?
- Is any state valid only within a certain time window?
- Is any commitment or entitlement created, transferred, expired, or revoked?
- Is any field actually a concept with its own identity or lifecycle?
- Is any relationship being represented by multiple foreign keys or booleans without a name?
- Why does this exception occur? Is it a case of the same deeper rule?
- When a decision changes, who has authority and what history must be kept?
- If a new actor type or communication channel is added, which rules would be duplicated?
- Does the current model help predict outcomes for a new scenario?
- Can domain experts use the new terms without translating into technical language?
- Does the new model reduce special cases or merely move them to another class?

## 13. Checklist for Evaluating a Breakthrough Model

Before accepting a new model, check:

- Is there a concrete business insight behind the model?
- Have domain experts confirmed the terms and semantics?
- Does the new model explain more rules or scenarios than the old one?
- Have previously conflated concepts been properly separated?
- Are identity, lifecycle, deadlines, and ownership clear?
- Are invariants protected at the right aggregate/value object or consistency boundary?
- Can use cases be expressed via named behaviors?
- Have booleans and invalid state combinations been reduced?
- Have rules stopped being duplicated across controllers, jobs, and message consumers?
- Can new cases or exceptions be explained by the model?
- Does the model reduce overall complexity rather than shifting it elsewhere?
- Are there tests expressing business examples and boundary conditions?
- Is the model simple enough for newcomers to grasp and flexible enough for known changes?
- Is there any evidence of abstractions being created prematurely or too broadly?

## 14. Self-Check Questions

1. How does a Deep Model differ from a model with many classes and abstractions?
2. Why is a model breakthrough a shift in business understanding rather than just a refactor?
3. What signs indicate that rules are scattered because a model is still shallow?
4. Why can multiple booleans represent invalid state combinations?
5. How do you recognize when a field is actually a concept with its own identity or lifecycle?
6. In the course registration example, what insight led to modeling `SeatReservation`?
7. Why should `WaitlistInvitation` not be merged with `SeatReservation`?
8. How do you confirm a new model genuinely simplifies rather than moving complexity elsewhere?
9. What is the role of domain experts and Ubiquitous Language in confirming a breakthrough?
10. What criteria distinguish a breakthrough model from over-modeling?

## Conclusion

A model breakthrough occurs when a team sees a deeper business structure and uses it to explain previously disconnected rules. Key signs are a properly named new concept, identity or lifecycle where needed, clearly protected invariants, and both normal and exception scenarios becoming easy to express. To find such a model, start from real scenarios, talk with domain experts, separate conflated concepts, test models on boundary cases, and compare against the old approach. A deep model is not a more complex model; it is one that helps understand and control the business better while making rules natural rather than things to memorize individually.
