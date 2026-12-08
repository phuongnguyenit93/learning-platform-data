# Trying Multiple Models for the Same Set of Business Scenarios

In Domain-Driven Design (DDD), a domain model is how a team expresses and solves part of business reality through concepts, relationships, behaviors, and rules. The first model usually reflects only what the team understood at the start. When examining edge cases, exceptions, changes over time, or concurrent operations, that model can expose weaknesses.

**Trying multiple models for the same set of business scenarios** is a way to discover a deeper model: keep the scenarios to be solved constant, create a few different domain representations, and test each one against the exact same set of scenarios. The comparison reveals which model expresses rules more naturally, places invariants in the right location, handles change cleanly, and carries an appropriate level of complexity.

The goal is not to create many classes or find the most abstract model. The goal is to choose a model that explains the business, helps the development team reason accurately, and evolves in a controlled manner.

## 1. A Domain Model Is a Testable Hypothesis

A domain model is not a copy of the real world. It is a selective set of concepts and rules chosen to solve specific problems within a Bounded Context.

A model typically includes:

- **Concepts:** what the business cares about, such as appointments, time slots, holds/reservations, patients, or limits.
- **Identity and relationships:** which objects have identity, which are Value Objects, and which reference others by ID.
- **Behaviors:** valid actions an object can perform.
- **Invariants:** conditions that must always hold after every accepted change.
- **Lifecycle:** states and transitions with business meaning.
- **Consistency boundaries:** which data must be modified as a unit to protect invariants.

When a team says "an appointment can be temporarily held before confirmation," that is a hypothesis about how the business operates. It could be represented as an appointment status, a separate reservation object, or a time-slot capacity model. Each choice has different consequences for expiration, cancellation, double booking, and coordination.

A good model must be tested with concrete scenarios. If a team only debates class names without simulating behavior, the model easily ends up reflecting developer thinking rather than how the business actually works.

## 2. Why Try Multiple Models?

The first model is usually shaped by the easiest example. It may solve the happy path while failing to expose hidden rules.

Trying alternative models helps:

- Spot an important concept currently crammed into a status field or boolean.
- Discover invariants that no object is responsible for protecting.
- See relationships forcing too many objects to change together.
- Distinguish business state from technical state or process state.
- Check whether the model expresses effective times, temporary holds, expiration, and compensation.
- Avoid choosing an Aggregate Boundary solely due to existing table structure or ORM relationships.
- Weigh the benefits of a deep model against the operational cost and complexity it introduces.

Two models may both handle the normal case, yet diverge sharply when two people request the last slot simultaneously or when a reschedule fails midway. Those scenarios reveal differences in how each model protects rules.

## 3. Keeping the Same Set of Scenarios When Comparing

To compare fairly, keep the set of business scenarios fixed. If each model is tested with a different set of examples, the team may unintentionally pick their preferred model by presenting only the cases it handles well.

A scenario suite should cover multiple categories:

| Scenario Type | Question to Clarify |
| --- | --- |
| Normal flow | When a user performs a common action, what happens? |
| Boundary | What happens right at quantity, time, or limit thresholds? |
| Business exception | When conditions are not met, how does the model represent the outcome? |
| Concurrency | When two people request the last resource simultaneously, who is accepted? |
| Time | When do holds expire, and when do reschedule or cancellation policies take effect? |
| Change | If the business adds a new rule or service type, how does the model adapt? |
| Integration | When another context or external system responds slowly, what happens? |
| Recovery | If one step succeeds and the next fails, how is it handled? |

Write scenarios in the domain expert's language. Avoid starting with tables, endpoints, or classes. For example, "Two patients simultaneously request a time slot with only one spot left" expresses the business problem more clearly than "need a row lock on update."

## 4. End-to-End Example: Time-Slot Appointment Booking

Suppose a clinic allows patients to book appointments with doctors by time slot. Each time slot has a certain capacity. Users can place a short hold while completing their details, confirm the appointment, cancel, or reschedule.

After talking with experts, the team records a shared set of scenarios:

1. A patient books an available slot and the appointment is confirmed.
2. Two patients simultaneously request the last spot in the same slot.
3. A patient holds a spot but does not confirm before the hold expires.
4. A patient cancels before the allowed deadline; the spot is freed and someone on the waitlist can be invited.
5. A patient reschedules to another slot; if the new slot is full, the old appointment must remain intact.
6. The clinic reduces capacity or a doctor blocks a slot that already has bookings.
7. A patient fails to show up; the system must record a no-show and apply corresponding rules.
8. A command or message is delivered twice; the system must not create two bookings for the same intent.

Rules requiring further confirmation with the business:

- Is capacity measured by number of patients, consultation minutes, or another capacity unit?
- Can one patient book two overlapping appointments in two different specialties?
- Does a hold consume capacity, and when exactly does a hold expire?
- Do cancellations before and after the deadline produce different outcomes?
- When is an appointment considered confirmed?
- When a doctor blocks an already booked slot, does the clinic reschedule, cancel, or assign staff to handle it?

Unconfirmed questions must be recorded as assumptions needing clarification rather than turned into model rules on your own.

## 5. Candidate Model A: Time Slot with Booking Status

The simplest initial model treats each time slot as an object with status `AVAILABLE` or `BOOKED`. When booked, the system updates the status and stores the booking patient.

~~~text
AppointmentSlot
-------------------------
slotId
providerId
startAt
endAt
status: AVAILABLE | BOOKED
patientId
~~~

Behaviors could be:

- `book(patientId)`: if the slot is open, transition to `BOOKED`.
- `cancel()`: transition back to `AVAILABLE`.
- `reschedule(targetSlot)`: move the appointment to another slot.

This model is easy to understand and can fit very well if the business truly has one spot per slot, no temporary holds, few states, and simple cancel/reschedule rules.

However, when tested against the same scenario suite:

- Scenario 1 is handled naturally.
- Scenario 2 needs locking or versioning to prevent two requests from booking the same spot.
- Scenario 3 forces adding a `HOLD` status and expiration timestamp.
- Scenario 4 needs to know who is waiting and under what condition a spot is released.
- Scenario 5 needs coordination across two slots; if updating the new slot fails, the old booking must not be lost.
- Scenario 6 is awkward if the slot is already `BOOKED` and the clinic needs to reduce capacity or block the slot.
- Scenario 7 needs a `NO_SHOW` status or a separate outcome record.

The model can still be stretched, yet statuses and data fields start piling up. If a slot has capacity for more than one patient, a simple status can no longer represent enough information.

**What Model A does well:** simple, easy to understand for a one-spot-per-slot problem.

**Points to consider:** when holds, multiple spots, waitlists, and complex booking lifecycles enter, the concept of "whether a slot is booked" is no longer deep enough.

## 6. Candidate Model B: Appointment with Its Own Lifecycle

The second model treats `Appointment` as the central object. An appointment has its own identity, patient, provider, time range, and status.

~~~text
Appointment
-------------------------
appointmentId
patientId
providerId
timeRange
status:
  REQUESTED
  HELD
  CONFIRMED
  CANCELLED
  COMPLETED
  NO_SHOW
~~~

Behaviors may include:

- `request()`
- `hold(until)`
- `confirm()`
- `cancel(reason)`
- `reschedule(newTimeRange)`
- `markNoShow()`
- `complete()`

This model expresses an appointment's lifecycle more clearly. It can store history, cancellation reasons, consultation outcomes, and appointment-specific rules. It fits when an appointment is a business concept with independent identity and lifecycle.

Yet when testing Scenario 2, we must ask: which `Appointment` Aggregate is responsible for preventing two bookings from taking the last spot? Two requests can create two distinct `Appointment`s; each Aggregate is individually valid. Querying "is there space?" before saving does not inherently protect against race conditions.

A `Schedule` or `Capacity` service could be added to check capacity. However, merely querying the current count of appointments and then creating an `Appointment` still lets two requests pass the check together. A consistency mechanism is needed, such as a conditional update, an appropriate unique/exclusion constraint, or an Aggregate owning capacity.

Model B clarifies the appointment lifecycle yet does not on its own answer who owns the capacity invariant. Putting every appointment and every slot into one giant Aggregate to solve it could push lock scope and contention too high.

**What Model B does well:** represents an appointment as a concept with its own identity, state, and behavior.

**Points to consider:** where does the "do not exceed capacity" invariant live, and how is it enforced atomically?

## 7. Candidate Model C: Capacity and Reservations as First-Class Concepts

The third model starts from the business question: "How many bookings can a time window serve, and which bookings are currently occupying that capacity?"

Instead of just storing `BOOKED`, the model has:

- `CapacitySlot`: a time window with capacity and occupying reservations.
- `Reservation`: a hold or booking, with identity and lifecycle.
- `PatientId`: patient identifier, without holding the entire Patient object.
- `WaitlistEntry`: a waitlist entry, if required by the business.

~~~text
CapacitySlot (Aggregate Root)
--------------------------------
slotId
providerId
timeRange
capacity
reservations

Reservation (Entity inside Aggregate)
--------------------------------
reservationId
patientId
status: HELD | CONFIRMED | RELEASED | EXPIRED
expiresAt
~~~

The Aggregate Root is responsible for protecting the invariant:

~~~text
Number of occupying reservations <= capacity
~~~

In the simple example, an unexpired `HOLD` and a `CONFIRMED` reservation each occupy one unit of capacity. `RELEASED` and `EXPIRED` do not occupy capacity. If the business has appointment types requiring multiple capacity units or different durations, the model can replace reservation count with corresponding capacity units.

Behaviors could be:

- `hold(patientId, now, duration)`: create a temporary hold if capacity remains.
- `confirm(reservationId, now)`: confirm an active hold.
- `release(reservationId, reason)`: free capacity.
- `expireHolds(now)`: transition expired holds to `EXPIRED`.
- `changeCapacity(newCapacity)`: accept the change only if it does not violate capacity rules.

In this model, "holding a spot" is no longer a secondary flag on an appointment. It is a concept with identity, expiration, and lifecycle. That helps the model express payment-waiting, expiration, and spot-release scenarios more clearly.

## 8. Testing the Same Scenario Suite on Model C

**Scenario 1 — normal booking**

The Aggregate receives a hold request, creates a `Reservation`, and confirms once required conditions complete. If the business does not need a hold step, a direct booking behavior can exist. The model does not force every flow to use `HOLD`; it provides the concept when the business needs it.

**Scenario 2 — two patients competing for the last spot**

Two requests may both read remaining capacity of one. When appending the change, optimistic locking on `CapacitySlot` or a conditional update protects capacity consumption. Only one request is accepted; the other must reload and receive a slot-full outcome if no capacity remains.

**Scenario 3 — hold expires**

`Reservation` has `expiresAt` and a status. When confirming, the Aggregate checks the current time against the expiration. If expired, the hold transitions to `EXPIRED` and cannot be confirmed. A background process can issue expiration commands to update state and emit corresponding events.

**Scenario 4 — cancellation and waitlist**

Cancelling transitions the `Reservation` to `RELEASED`, freeing capacity. The system can emit `ReservationReleased`; a process manager or waitlist coordinator selects the next person and sends a hold invitation. An invitation does not mean a confirmed appointment.

**Scenario 5 — rescheduling**

Rescheduling involves two `CapacitySlot`s. If the new slot has no space, the old booking must remain intact. You can hold the new slot first, then release the old slot. If releasing fails, the workflow must retry or compensate the new hold according to defined rules. This is a multi-Aggregate workflow; do not assume one method call can atomically update both slots.

**Scenario 6 — capacity change**

`changeCapacity()` checks currently occupied spots. If the new capacity is lower than active `HOLD`s plus `CONFIRMED` reservations, the Aggregate rejects the change or triggers a separate schedule adjustment process. Never silently delete `Reservation`s to match the new number.

**Scenario 7 — patient no-show**

The appointment can be recorded as `NO_SHOW`. Depending on the business, past capacity is not treated as resellable inventory. `Reservation`/`Appointment` stores the outcome for reporting and applying relevant policies.

**Scenario 8 — duplicate command**

The command carries a `commandId` or idempotency key. The Aggregate or application layer recognizes the already-processed request so it does not create two `Reservation`s. Consumers must also deduplicate events if messages are redelivered.

Model C expresses more scenarios directly, yet comes with costs: managing reservation lifecycles, concurrency, expiration, process managers, and projections. If the actual business is strictly one slot, one booking, this model may be overkill.

## 9. Comparing Three Models on the Same Scenarios

| Scenario | A — Slot with Status | B — Appointment with Lifecycle | C — Capacity and Reservation |
| --- | --- | --- | --- |
| Book an open spot | Natural | Natural | Natural |
| Two people compete for last spot | Needs lock/version | Needs capacity mechanism outside Appointment | Invariant sits on CapacitySlot |
| Temporary hold and expiry | Must extend status | Can be modeled in Appointment | Reservation has its own lifecycle |
| Cancel and invite waitlist | Needs extra mechanism | Appointment emits cancel event | Release capacity then coordinate waitlist |
| Safe reschedule | Hard to coordinate two slots | Clear behavior, still needs capacity protection | Hold new slot, then release old slot |
| Reduce capacity | Hard if slot is booked | Must check related Appointments | CapacitySlot protects occupied count |
| No-show | Needs extra status | Very natural | Combines Reservation with Appointment outcome |
| Duplicate prevention | Needs idempotency | Needs idempotency | Can attach command ID to Reservation |

No single column "wins" every problem. Model A may be the best choice for a small product with capacity of one. Model B fits when the appointment lifecycle is central and capacity is protected by a separate mechanism. Model C is useful when holds, capacity, expiration, and resource contention are core parts of the business.

## 10. Evaluating Models by Criteria, Not Class Count

After simulating, compare the models using the same set of criteria:

| Criterion | Evaluation Question |
| --- | --- |
| Business language | Do experts recognize and use these concepts? |
| Expressiveness | Can rules be written as clear behaviors rather than explained via scattered conditions? |
| Invariant ownership | Can you point to which object/boundary protects each invariant? |
| Lifecycle | Do states and transitions accurately reflect the business? |
| Concurrency | Can two concurrent requests break a rule? |
| Changeability | Does adding a new rule force unrelated parts to change? |
| Consistency | Which parts require immediate consistency and which can update asynchronously? |
| Complexity | Does the model add genuinely needed concepts or mere abstractions? |
| Testability | Can scenarios be tested directly through behaviors and outcomes? |

Qualitative ratings such as Good, Acceptable, and Weak with explanations can be used. If using numeric scores, align weights with the business; do not pretend a score sum is an exact scientific result.

## 11. Finding Invariants Before Choosing Aggregate Boundaries

A helpful way to compare models is to list invariants and ask where each model protects them.

In the booking example:

1. The number of spots occupying capacity must not exceed capacity.
2. A `Reservation` may only be confirmed while still valid.
3. A `RELEASED` or `EXPIRED` `Reservation` cannot be confirmed again.
4. A failed reschedule must not lose the existing booking.
5. A duplicate command must not create an additional hold.

For each invariant, ask:

- What data must be read to verify it?
- What data must change together?
- Can the rule reside in a single Aggregate?
- If multiple Aggregates are required, what is the coordination and compensation workflow?
- Which persistence/concurrency mechanism protects the write operation?

Aggregate Boundaries should be determined by invariants and business consistency needs, not solely by "contains" relationships or table counts. If a rule spans multiple Aggregates, consider a model that owns the rule appropriately, atomic persistence operations, or an eventual-consistency coordination process.

## 12. Deep Models Clarify Hidden Concepts

A model may initially have only `Appointment` with a status. Upon deeper discussion, the team discovers:

- `HOLD` differs from `CONFIRMED` because `HOLD` has an expiration.
- `Reservation` differs from `Appointment` because a reservation occupies capacity, whereas an appointment holds consultation details and clinical outcomes.
- Capacity differs from the count of created appointments because active temporary holds must also be counted.
- `WaitlistEntry` differs from `Reservation` because a waitlisted person does not yet own a spot.
- No-show is an appointment outcome, not a status that releases past capacity.

These are signs the model is getting deeper: it creates concepts that explain rules previously hidden in booleans, queries, or `if` conditions.

However, not every noun needs to become a class. A concept should only be modeled separately when it has distinct meaning, identity, lifecycle, rules, or role in the ubiquitous language.

## 13. Simulating with Examples and Event Timelines

Beyond state tables, timelines can be used to test a model.

Example of two patients competing for the last spot:

~~~text
09:00:00  CapacitySlot has 1 unit left
09:00:01  Request A requests HOLD
09:00:01  Request B requests HOLD
09:00:02  A appends reservation with version 12 -> succeeds
09:00:02  B appends with expected version 12 -> conflict
09:00:03  B reloads state: capacity is exhausted
09:00:03  B receives SLOT_FULL outcome
~~~

Timelines help the team verify:

- Is there any moment where both requests are treated as successful?
- Where is the version checked?
- What outcome does the failed request receive?
- Are any events emitted before the write succeeds?
- On retry, does the system reload state?

Write similar timelines for alternative models. If the team cannot clearly describe a step because it is unclear which object is responsible, that signals the model is not yet clear enough.

## 14. Using Ubiquitous Language to Evaluate the Model

A deep model does not only help programmers. Domain experts should be able to use the model's terms to describe real cases.

Try asking:

- Do experts distinguish holding a spot from confirming an appointment?
- Do they say "release the reservation" or just "change status to available"?
- Do they distinguish someone on the waitlist from someone holding a spot?
- Do they use the same meaning for "cancel," "expire," and "no-show"?
- Are there terms in the code that cause experts to misunderstand the workflow?

If the model forces experts to constantly translate from their language into technical names, it may not reflect how they think about the business. EventStorming, Example Mapping, or a model storming session may be needed to explore further.

## 15. When Should You Try Two, Three, or More Models?

Usually only a few models that differ in concept organization or rule ownership are needed. Three purposeful models are often enough to clarify the trade-offs.

Create alternative models when:

- There are multiple reasonable ways to draw Aggregate Boundaries.
- It is unclear who owns an important rule.
- A central concept has a complex lifecycle.
- The current model needs many flags and conditions to handle new scenarios.
- There is friction between business requirements and current storage design.
- A small change forces multiple objects or contexts to update together.

Do not create dozens of models just to prove you explored thoroughly. When new models merely rename classes without changing how rules, relationships, or consistency boundaries are expressed, they add no extra insight.

## 16. Process for Trying Multiple Models

Follow these steps:

1. **Choose a business scope:** keep the question narrow enough for detailed simulation, such as time-slot appointment booking.
2. **Collect scenarios:** record normal flows, exceptions, boundaries, concurrency, timing, and change.
3. **Extract rules and invariants:** state clearly what must be true and what is allowed to happen.
4. **Build the first candidate model:** express concepts, relationships, behaviors, and boundaries.
5. **Create one or two alternative models:** vary how concepts are organized or who owns invariants, not just names.
6. **Simulate the same scenario suite:** trace each step, state, outcome, and event in each model.
7. **Find breaking points:** identify which scenarios force a model into extra flags, circular queries, multi-Aggregate edits, or hidden assumptions.
8. **Compare against criteria:** language, behavior, invariants, concurrency, change, consistency, and cost.
9. **Validate with experts:** check terminology and rules using real examples.
10. **Select and document the decision:** state the chosen model, trade-offs, and reasons for rejecting alternatives.
11. **Verify in code:** write scenario tests; prototype only parts with technical risk or unclear business behavior.
12. **Keep learning:** when new scenarios expose wrong assumptions, return to discovery and adjust the model.

## 17. Using Scenario Tests as Executable Examples

After choosing a model, scenarios can become acceptance tests or domain tests. This keeps the model alive beyond diagrams.

Example test table:

| Given | When | Then |
| --- | --- | --- |
| Slot has one spot left | Two concurrent hold requests | Only one reservation is accepted |
| Active reservation | Patient confirms | Reservation transitions to CONFIRMED |
| Expired reservation | Patient confirms | Cannot confirm; spot can be offered to another |
| Existing confirmed appointment | Reschedule to a full new slot | Existing appointment remains valid |
| Released reservation | Consumer receives cancel event again | Does not release a second time |
| Capacity currently has 5 occupied spots | Reduce capacity to 4 | Change is rejected or routed to adjustment workflow |

Tests do not replace talking with experts. They preserve confirmed examples to verify the model and code over time.

## 18. Common Mistakes When Trying Models

**Testing only the happy path.** Models often look identical on simple cases. Add contention, expiration, cancellation, change, and recovery.

**Changing class names while keeping the same mindset.** Renaming `Slot` to `BookingSlot` creates no new model if rule ownership and behavior stay the same. Alternative models must differ in how they explain the business.

**Choosing a model based on the current database.** The schema may be an artifact of legacy design or technical limits. Start from business rules, then choose persistence.

**Stuffing everything into one large Aggregate.** That may make one invariant easy to enforce while creating contention and limiting scalability. Look at what data truly must be consistent together.

**Splitting Aggregates too small without a coordination mechanism.** A rule spanning multiple pieces of data can break if each piece changes independently. Define the transaction, conditional update, or process manager.

**Using queries as a substitute for invariants.** Checking "is there space?" before inserting does not protect against concurrent requests. An atomic mechanism at the write boundary is required.

**Adding abstractions before understanding the business.** An interface or generic rule engine does not deepen a model if it fails to express a real concept.

**Ignoring operational costs.** Events, reservations, process managers, and projections clarify workflows yet require retries, idempotency, monitoring, and recovery.

**Failing to document assumptions.** When assumptions are treated as facts, a model may be built on rules never confirmed by experts.

## 19. Recording the Modeling Decision

After comparing, write a brief summary:

- Scenario set used for evaluation.
- Candidate models and key differences.
- Critical invariants and where each model protects them.
- Selected model and rationale.
- Accepted trade-offs.
- Assumptions still awaiting confirmation.
- Conditions that would trigger revisiting the decision.

Example:

~~~text
Decision: Use CapacitySlot as the Aggregate Root for a time slot's capacity.

Reason:
- The rule against exceeding capacity is protected at a single boundary.
- Reservation has a HOLD/CONFIRMED/RELEASED/EXPIRED lifecycle.
- Rescheduling can be coordinated across two reservations.

Trade-offs:
- Must manage concurrency and expiration.
- Popular slots can become hotspots.
- Clinical details remain in a separate Appointment model.

Revisit when:
- The business shifts from fixed capacity to duration/service-type-based resource allocation.
~~~

This is not a lengthy architecture document. It helps future readers understand why the model looks the way it does and what could cause the decision to change.

## 20. Checklist for Evaluating Candidate Models

- Has the exact same set of scenarios been used to test every model?
- Does the scenario suite include normal flows, exceptions, concurrency, and timing?
- Does each model have clear concepts, behaviors, and relationships?
- Are invariants assigned to specific owners?
- Does any scenario force modifying multiple objects without a consistency boundary?
- Does the model express expiration, cancellation, retries, and compensation when needed?
- Do domain experts understand and use the terminology?
- Is the model mirroring a schema or ORM instead of the business?
- Does added complexity deliver real expressiveness or rule protection?
- Have assumptions and trade-offs been documented?
- Are there scenario tests preserving confirmed examples?

## 21. Key Principles to Remember

Trying multiple models is a discovery technique, not a contest to design the most classes. Keep one set of business scenarios constant, create a few models that genuinely differ in concepts, behaviors, or boundaries, and simulate every scenario on each model.

The model worth choosing is the one that uses clear business language, places invariants where they can be protected, handles confirmed scenarios, and carries complexity proportional to the value it delivers. When experts and the development team can both use the model to explain real cases, the model has become a shared thinking tool rather than mere code structure.
