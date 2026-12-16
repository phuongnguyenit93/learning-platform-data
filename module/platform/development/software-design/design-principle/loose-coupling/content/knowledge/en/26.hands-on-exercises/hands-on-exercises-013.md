# Documenting Design Decisions and the Coupling That Must Remain

**Chapter:** Hands-on Exercises  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Loose coupling does not mean eliminating every dependency between components. A system still needs intentional connections: Checkout must know the inventory reservation outcome before confirming the next step; a consumer must understand the semantics of events it processes; components jointly upholding a business rule must obey the same invariants. The design goal is to reduce accidental dependencies that cause implementation changes to spread, while keeping the contracts and relationships required for the system to behave correctly.

This hands-on exercise asks you to document an architectural decision using an **Architecture Decision Record (ADR)**. You will describe the context and coupling risks, compare options, decide which dependencies to reduce or move behind boundaries, explicitly identify which connections must remain, and explain why. Then you will define consequences, guardrails, tests, and signals that trigger revisiting the decision.

The working scenario is an order confirmation flow involving Inventory, Payment, and Notification steps. Direct calls currently force Checkout to know provider details and expose requests to notification latency. Still, Inventory and Payment produce business outcomes the workflow needs to decide the next step. You must make an evidence-based decision rather than applying blanket rules like "everything must have an interface" or "all communication must use events."

## 1. Learning Outcomes

Upon completing this exercise, you should be able to:

1. Describe a coupling problem using evidence from changes, consumers, runtime behavior, or incidents.
2. Distinguish accidental dependencies to reduce from intentional business coupling to retain.
3. Compare design options and state trade-offs clearly.
4. Write an ADR containing context, decision, consequences, alternatives, and status.
5. Explicitly record remaining coupling, its owner, and why it is accepted.
6. Set guardrails and tests proving the decision is enforced properly.
7. Identify signals or conditions requiring the ADR to be revisited.

## 2. Scenario: Order Confirmation Flow

An e-commerce application has a `CheckoutService` orchestrating order confirmation. The current implementation calls concrete classes and SDKs directly:

~~~java
public class CheckoutService {
    private final JpaInventoryService inventory;
    private final StripeClient stripe;
    private final JavaMailSender mailSender;
    private final OrderJpaRepository orders;

    public CheckoutService(
        JpaInventoryService inventory,
        StripeClient stripe,
        JavaMailSender mailSender,
        OrderJpaRepository orders
    ) {
        this.inventory = inventory;
        this.stripe = stripe;
        this.mailSender = mailSender;
        this.orders = orders;
    }

    public CheckoutResult confirm(CheckoutCommand command) {
        var entity = inventory.reserve(command.lines());
        var payment = stripe.paymentIntents().create(
            buildStripeRequest(command)
        );
        entity.setPaymentReference(payment.getId());
        entity.setStatus("CONFIRMED");
        orders.save(entity);
        mailSender.send(buildConfirmationEmail(entity));
        return CheckoutResult.confirmed(entity.getId());
    }
}
~~~

This is a simplified example, not a complete production implementation. It illustrates mixed dependency types:

- Checkout knows `JpaInventoryService` and persistence entities.
- Checkout knows `StripeClient`, request/response types, and how to call the payment SDK.
- Checkout knows `JavaMailSender` and email structure.
- Checkout knows `OrderJpaRepository` and how entities are saved.
- Order confirmation is blocked by email delivery, even though email can be processed later.
- Behavior when reservation fails, payment is declined, timeouts leave outcomes unknown, or order persistence fails is not clearly modeled.

Not every relationship in the example needs removal. The workflow still needs reservation and payment outcomes to decide whether to confirm an order. Orders and payments may need to share certain contract-level identifiers or statuses. Notification can run independently once the order is confirmed.

### 2.1. Hypothetical Evidence for Analysis

Assume the team gathered the following facts:

| Observation | Evidence | Impact |
|---|---|---|
| Upgrading Stripe SDK forces Checkout edits | Last two upgrades changed request/exception handling in application package | Provider coupling leaks into use case |
| Changing Inventory entity forces Checkout recompilation and mapping fixes | Checkout reads JPA entity fields | Persistence model exposed across boundary |
| Slow email provider increases checkout request latency | Traces show email send sits on the critical path | Unnecessary availability coupling |
| Payment and Inventory outcomes required before confirming order | Business flow and overselling prevention rules | Intentional business coupling to retain |
| Notification only needs to know order was confirmed | Consumer returns no decision affecting checkout | Can be processed asynchronously |
| Orders and events must stay consistent | Past incident showed event lost after database commit | Requires transactional outbox or equivalent |

These facts are exercise assumptions. In a real project, replace them with pull requests, dependency graphs, traces, incidents, or owner confirmations.

## 3. Distinguish Coupling to Reduce from Coupling to Retain

Before choosing an option, classify each relationship. Do not treat all dependencies alike.

| Relationship | Initial Classification | Decision to Consider |
|---|---|---|
| Checkout → Stripe SDK types | Implementation/provider dependency | Reduce via payment port and adapter |
| Checkout → JPA Inventory entity | Persistence model dependency | Reduce via request/result contract |
| Checkout → `JavaMailSender` | Unnecessary transport/framework and availability coupling | Move notification off the critical path |
| Checkout workflow → reservation outcome | Business coupling | Retain via explicit contract |
| Checkout workflow → payment outcome | Business coupling | Retain `authorized`/`declined`/`pending`/`unknown` semantics |
| Order ID → Payment reference | Required data correlation | Retain identifiers per contract with clear ownership |
| `OrderConfirmed` → Notification consumer | Event contract | Retain business fact without coupling producer to consumer implementation |
| Order database commit → event publication | Data/event consistency | Retain atomic relationship via outbox |

### 3.1. Questions to spot accidental coupling

- Does the consumer know classes, entities, SDK types, or frameworks it does not need?
- Does an implementation change force the consumer to change even when business needs stay constant?
- Are dependencies created or looked up internally instead of declared via constructors/contracts?
- Can a secondary task slow down or break the core outcome?
- Do multiple consumers depend on an internal schema without an owner or version policy?

### 3.2. Questions to spot coupling that must remain

- Does the caller need the outcome to decide the next step?
- Is there a business invariant that must be enforced across a boundary?
- Must components share an identifier, version, or status defined by contract?
- Are ordering, consistency, or idempotency requirements part of the semantics?
- If this connection is removed, would the system lose clarity on who is accountable or which state is authoritative?

A dependency can be retained while changing its form. For example, Checkout still needs to know the payment outcome, yet it can depend on `PaymentPort` with `PaymentOutcome` instead of `StripeClient` and `PaymentIntent`.

## 4. Part A — Write the Problem Statement and Decision Goals

Write a three-part problem statement:

1. **Current state:** which component depends on which details?
2. **Impact:** what problems have changes or failures caused?
3. **Goal:** which changeability or operational attributes must improve?

Template:

> Currently ________ depends directly on ________. When ________ changes, ________ must also be modified/released. Additionally, ________ causes ________ to be affected. We need to ________ while retaining ________ because ________.

Reference example:

> Currently Checkout depends directly on the Stripe SDK, JPA Inventory entities, and Spring Mail. When the provider or persistence model changes, the application layer must change accordingly. Synchronous email sending also couples order confirmation requests to mail provider availability. We need to isolate provider and persistence details and move notification to post-commit processing, while retaining the workflow receiving reservation and payment outcomes before confirming an order because those are required business preconditions.

### 4.1. Write verifiable goals

Avoid vague goals like "reduce coupling" or "add interfaces." Describe concrete outcomes:

- Stripe SDK types appear only inside the payment adapter.
- Checkout does not import JPA entities or Spring Data repositories.
- The email provider does not sit on the order confirmation critical path.
- An order transitions to `CONFIRMED` only after contract-defined reservation/payment conditions hold.
- `OrderConfirmed` is published consistently with the database commit.
- Consumers can swap adapter implementations without editing use-case tests.

Select goals genuinely relevant to the problem; not all apply to every decision.

## 5. Part B — Compare Options

For the scenario above, compare at least three options.

### Option 1: Keep direct dependencies

Pros:

- Fewer classes and configurations.
- Current call flow is easy to trace in one file.
- No extra contract mapping needed.

Cons:

- Application depends on SDKs, ORM, and Spring Mail.
- Switching providers can cascade edits across multiple classes.
- Email increases availability/latency coupling.
- Hard to test the use case without dragging in implementations/infrastructure.

### Option 2: Add interfaces for every dependency while keeping synchronous calls

Pros:

- Fakes or other implementations can be injected.
- Dependencies become explicit.
- Some provider types can be decoupled if contracts are designed well.

Cons:

- If interfaces merely wrap raw SDK/ORM types, dependency leakage persists.
- Risk of creating many abstractions with no real need for replacement.
- Email stays on the critical path if still invoked synchronously.
- Does not solve consistency between database commits and events if published separately.

### Option 3: Ports/adapters for providers, keep core workflow synchronous, make notification event-driven

Pros:

- Checkout depends on application-owned contracts.
- SDK and persistence details stay inside adapters.
- Workflow still receives reservation/payment outcomes to decide state.
- Notification runs independently after order commit.
- Use case and adapters can be tested at separate boundaries.

Cons:

- Adds request/result mapping and adapter tests.
- Must manage event delivery, duplicates, retries, and DLQs for notifications.
- Outbox requires operations and cleanup.
- Some business dependencies remain because they are workflow preconditions.

### Option 4: Convert the entire workflow to event choreography

Pros:

- Services can process independently and asynchronously.
- Can reduce runtime coupling between participants.
- Suits long-running workflows where steps can finish later.

Cons:

- Business flow and state become distributed.
- Requires correlation, state tracking, retries, idempotency, ordering, and compensation.
- Hard to return an immediate confirmation result to callers.
- Increases operational and incident-debugging overhead.

### 5.1. Option Evaluation Matrix

Fill in the table using your evidence:

| Criterion | O1: Keep as-is | O2: Interfaces everywhere | O3: Ports/adapters + secondary event | O4: Event choreography |
|---|---|---|---|---|
| SDK/ORM isolation | Low | Depends on contract quality | High | Potentially high |
| Workflow clarity | High in current code | High if still sync | High in core path | Risk of fragmentation |
| Notification impact on request | Yes | Yes if still sync | Lower | Lower, though fully async flow |
| Eventual consistency | Minimal in current flow | Minimal | Only in secondary consumers | Higher |
| Implementation/ops cost | Low upfront | Medium | Medium | High |
| Provider replaceability | Low | Depends on contract | Higher | Depends on contracts and workflow |
| Workflow debuggability | Via call stack | Via call stack | Call stack + event traces | Needs strong workflow observability |

Do not fill scores merely to justify your preferred option. State reasons for each rating, and acknowledge where the chosen option carries higher cost or risk.

## 6. Part C — Define the Decision and Retained Coupling

Suppose the team chooses Option 3. A post-change architecture might look like:

~~~mermaid
flowchart TD
    CLIENT["Client"] --> API["Checkout API"]
    API --> WF["Checkout workflow"]
    WF --> INVPORT["InventoryReservationPort"]
    INVPORT --> INVADAPTER["Inventory adapter"]
    INVADAPTER --> INV["Inventory implementation"]
    WF --> PAYPORT["PaymentPort"]
    PAYPORT --> PAYADAPTER["Payment adapter"]
    PAYADAPTER --> PROVIDER["Payment provider SDK/API"]
    WF --> TX["Order transaction"]
    TX --> DB["Order database"]
    TX --> OUTBOX["Outbox record"]
    OUTBOX --> PUBLISHER["Outbox publisher"]
    PUBLISHER --> BROKER["Event broker"]
    BROKER --> NOTIFY["Notification consumer"]
~~~

### 6.1. Coupling reduced

- Checkout does not depend on Stripe requests/responses/exceptions.
- Checkout does not depend on Inventory JPA entities and repositories.
- Notification provider is no longer called on the synchronous confirmation path.
- Producer does not need to know notification consumers' implementations or count.

### 6.2. Coupling intentionally retained

- Checkout workflow still needs reservation outcomes to decide whether to continue.
- Checkout workflow still needs payment outcome semantics to distinguish `authorized`, `declined`, `pending`, and `unknown`.
- Payment adapter still depends on the SDK/provider because it is the provider integration point.
- Inventory adapter still depends on Inventory APIs or implementations to perform reservations.
- Order and events share identifiers and `OrderConfirmed` semantics.
- Outbox publisher depends on the outbox schema and broker contract.
- Notification consumer depends on the `OrderConfirmed` event schema and semantics.

Remaining dependencies are not necessarily defects. They represent essential contracts or responsibilities. Manage them with ownership, versioning, tests, and observability.

### 6.3. Document the rationale for retaining each connection

| Remaining Connection | Why Must It Remain? | Residual Risk | Control Mechanism |
|---|---|---|---|
| Workflow → Inventory result | Must know reservation succeeded before proceeding | Timeouts can leave outcome unknown | Idempotency, status query, error contract |
| Workflow → Payment result | Must decide order state from payment outcome | Providers have pending/unknown statuses | Payment port, mapping, and reconciliation |
| Adapter → Provider SDK | Adapter must talk to the current provider | SDK can change or break | Pin versions, adapter tests, upgrade plan |
| Producer/consumer → event schema | Both sides must understand the same business fact | Schema/semantics can evolve | Event owner, compatibility tests, version policy |
| Order DB → Outbox | Must publish events consistently with commits | Publisher may deliver duplicates | Transactional outbox and idempotent consumers |

## 7. Part D — Write the Architecture Decision Record

An ADR is a concise record of a significant architectural decision. It is not a document describing every implementation detail. A good ADR helps future readers understand the context, options considered, chosen decision, trade-offs, and conditions for revisiting.

An ADR typically includes:

1. **Title/ID:** decision identifier.
2. **Status:** proposed, accepted, superseded, or rejected.
3. **Date/Owners:** timestamp and responsible person/team.
4. **Context:** problem, constraints, and evidence.
5. **Decision drivers:** key criteria guiding selection.
6. **Options considered:** options and reasons accepted/rejected.
7. **Decision:** chosen approach, scope, and application.
8. **Consequences:** benefits, costs, risks, and operations.
9. **Intentional remaining coupling:** dependencies retained, owners, and rationale.
10. **Guardrails/Verification:** tests, metrics, and success criteria.
11. **Revisit triggers:** signals prompting the team to re-evaluate.
12. **Related decisions:** related ADRs or contracts.

### 7.1. ADR Template to Complete

~~~markdown
# ADR-0XX: [Decision Title]

- Status: Proposed / Accepted / Superseded / Rejected
- Date: YYYY-MM-DD
- Owners: [Team/role]

## Context
[Current state, evidence, constraints, consumers, and impact.]

## Decision drivers
- [Criterion 1]
- [Criterion 2]

## Options considered
### Option A: [Name]
- Benefits:
- Costs/risks:
- Reason accepted/rejected:

### Option B: [Name]
- Benefits:
- Costs/risks:
- Reason accepted/rejected:

## Decision
[What is chosen, where it applies, who owns contracts and implementations.]

## Coupling to reduce
- [Dependency]
- [Impact to reduce]

## Intentional coupling to retain
- [Dependency/contract]
- [Why it must remain]
- [Owner]
- [Risk control]

## Consequences
### Positive
- ...
### Negative / trade-offs
- ...
### Operational consequences
- ...

## Guardrails and verification
- [Architecture/contract/integration tests]
- [Runtime metrics]
- [Compatibility/rollback]

## Revisit triggers
- [Events or thresholds requiring re-evaluation]
~~~

## 8. Completed Sample ADR

The following example illustrates an appropriate level of detail. In a real project, replace owners, dates, evidence, and contract names with verified facts.

~~~markdown
# ADR-014: Isolate Providers in Checkout and Process Notifications After Commit

- Status: Accepted
- Date: 2026-12-11
- Owners: Checkout team, Payment integration owner

## Context
Checkout currently imports Stripe SDK types, Inventory JPA entities,
Spring Data repositories and Spring Mail. Provider upgrades have caused
changes in application code. Email latency is also part of the synchronous
checkout path. The workflow must still know whether inventory is reserved
and payment is authorized before confirming an order.

## Decision drivers
- Keep order/payment state transitions correct and explicit.
- Limit provider and persistence changes to adapters.
- Remove non-critical notification delivery from the checkout request.
- Preserve traceability and recoverability when publishing events.

## Options considered
### Keep current direct dependencies
- Benefits: smallest immediate change.
- Costs: provider and persistence details remain in application code;
  email availability affects checkout.
- Reason: rejected because the observed change and runtime risks remain.

### Add interfaces around every dependency
- Benefits: dependencies become injectable.
- Costs: contracts may still expose SDK/entity types; email remains
  synchronous unless its workflow changes.
- Reason: rejected as a blanket rule; use abstractions only at boundaries.

### Ports/adapters for Inventory and Payment; async Notification
- Benefits: application-owned contracts; provider mapping is isolated;
  notification no longer blocks order confirmation.
- Costs: adapters, mapping, outbox, retry and event monitoring are required.
- Reason: accepted because it addresses the observed risks while keeping
  required workflow decisions explicit.

### Convert the entire workflow to event choreography
- Benefits: participants can process independently.
- Costs: workflow state, compensation and eventual consistency become
  distributed; caller cannot receive immediate final status.
- Reason: rejected for the current workflow requirements.

## Decision
Checkout will depend on InventoryReservationPort and PaymentPort, with
application-owned request/result/error types. Provider SDK and persistence
types remain inside adapters. The checkout workflow remains responsible for
the required reservation/payment decisions. After order confirmation is
committed, an OrderConfirmed event is written to the transactional outbox.
Notification consumers process that event asynchronously.

## Coupling to reduce
- Checkout to Stripe SDK request/response/exception types.
- Checkout to Inventory JPA entity and Spring Data repository.
- Checkout request to the availability and latency of the email provider.

## Intentional coupling to retain
- Workflow to reservation outcome: required before payment/confirmation.
- Workflow to payment outcome: required to choose the correct order state.
- Payment adapter to the selected provider SDK: necessary integration;
  isolated behind PaymentPort.
- Event consumers to OrderConfirmed schema and semantics: required contract;
  governed by the event owner and compatibility policy.
- Order commit to outbox record: required consistency boundary.

## Consequences
### Positive
- Provider and persistence implementation changes are localized.
- Email delivery failures do not reverse a confirmed order.
- The core workflow remains visible and testable.

### Negative / trade-offs
- Mapping and adapter tests must be maintained.
- Notification is eventually consistent and may be delayed.
- Outbox publisher and consumer retry/DLQ need operational ownership.

## Guardrails and verification
- Architecture tests forbid Stripe SDK and JPA entity dependencies in
  Checkout application/domain packages.
- Contract tests cover reservation and payment outcomes.
- Integration tests verify outbox persistence and duplicate-safe consumer.
- Checkout does not report CONFIRMED before required outcomes are known.
- Dashboards track outbox age, consumer lag and notification failures.

## Revisit triggers
- Inventory or Payment becomes a long-running workflow that cannot fit
  the current synchronous deadline.
- Provider changes repeatedly force changes outside the adapter.
- Event consumers need a new compatibility/version strategy.
- Notification becomes a prerequisite for a legally required workflow.
~~~

### 8.1. Why must an ADR record remaining coupling too?

If an ADR states only "isolate Payment behind an interface and use events," readers may mistakenly assume all dependencies were eliminated. In reality, the workflow still depends on reservation and payment semantics; adapters still depend on providers; consumers still depend on event schemas. Explicitly recording these dependencies helps the team:

- distinguish intentional decisions from unaddressed items;
- assign an owner to each contract;
- know which tests must protect each connection;
- prevent future refactorings from breaking required invariants or states;
- evaluate trade-offs when context changes.

## 9. Part E — Define Guardrails and Completion Evidence

The ADR must specify how to verify the decision was implemented correctly. Choose guardrails matching both the coupling to reduce and the coupling to retain.

### 9.1. Architecture tests

Example rules preventing provider types from leaking into the application layer:

~~~java
@AnalyzeClasses(packages = "com.example")
class CheckoutArchitectureTest {
    @ArchTest
    static final ArchRule checkout_application_does_not_depend_on_stripe =
        noClasses()
            .that().resideInAPackage("com.example.checkout.application..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.stripe..");

    @ArchTest
    static final ArchRule checkout_does_not_depend_on_inventory_persistence =
        noClasses()
            .that().resideInAPackage("com.example.checkout..")
            .should().dependOnClassesThat()
            .resideInAPackage("com.example.inventory.persistence..");
}
~~~

This is an illustrative ArchUnit skeleton; adjust packages and dependencies to your project. Rules must protect decided boundaries without banning legitimate dependencies like `UUID`, `Instant`, or permitted contract types.

### 9.2. Contract tests

Test `PaymentPort` against the outcomes the workflow must distinguish:

- `authorized`;
- `captured` if the contract defines this state;
- `declined`;
- `pending`;
- `outcome unknown`;
- `provider temporarily unavailable`.

Test `InventoryReservationPort` with `reserved`, `rejected`, `timeout/unknown`, and idempotent retry. If multiple adapters exist, run the same contract suite across every implementation.

### 9.3. Integration tests

Test the transaction writing the order and outbox together. Simulate publisher restarts or temporary broker unavailability; verify events are eventually delivered and consumers handle duplicates safely. Verify notification failures do not alter the status of a confirmed order.

### 9.4. Runtime guardrails

Monitor:

- checkout latency and error rate;
- payment/inventory timeouts and unknown outcomes;
- outbox record age and publish retry counts;
- consumer lag and DLQ volume;
- time from `OrderConfirmed` to notification delivered;
- workflows stuck in `pending` past deadlines.

An architectural decision is not complete merely because code compiles or CBO drops. It must prove target risks decreased and retained connections behave reliably.

## 10. Part F — Document Remaining Coupling by Owner and Contract

Complete the following table for your proposed architecture:

| Retained Dependency | Business/Technical Reason | Contract Owner | Test/Evidence | Residual Risk |
|---|---|---|---|---|
| Workflow → Inventory outcome | ________ | ________ | ________ | ________ |
| Workflow → Payment outcome | ________ | ________ | ________ | ________ |
| Adapter → Provider SDK | ________ | ________ | ________ | ________ |
| Producer/consumer → Event schema | ________ | ________ | ________ | ________ |
| Order transaction → Outbox | ________ | ________ | ________ | ________ |

Never write "no coupling left" in any row if contracts, schemas, protocols, or runtime dependencies still exist. Describe accurately what is retained and how it is controlled.

### 10.1. Criteria for accepting residual coupling

A remaining dependency is acceptable when:

- it has a clear justification tied to a business need or invariant;
- the contract has explicit semantics and an owner;
- callers depend only on the required subset of the contract;
- failure behavior is defined;
- appropriate tests or monitoring exist;
- risks and trade-offs are recorded;
- revisit triggers exist if context changes.

If any of these elements is missing, record it as an action item or risk rather than presenting it as a controlled decision.

## 11. Part G — Revisit Triggers and ADR Status

An ADR is not an immutable document. A decision appropriate today may stop fitting as traffic, providers, business rules, or organizational boundaries evolve.

### 11.1. Example revisit triggers

- Payment provider changes contracts so extensively that adapters can no longer isolate semantics.
- Inventory switches to asynchronous reservations and can no longer meet current synchronous deadlines.
- Consumer count on `OrderConfirmed` grows, requiring new schema versioning or event ownership strategies.
- Notification becomes a mandatory step before an order is legally considered complete under new rules.
- Outbox lag breaches SLOs or the publisher requires operational scaling changes.
- A retained dependency causes recurring incidents or unexpected lockstep releases.
- Contract tests fail repeatedly due to unaligned semantics.

### 11.2. ADR Statuses

| Status | Meaning |
|---|---|
| Proposed | Under discussion, not yet accepted |
| Accepted | Approved by authorized owners |
| Rejected | Evaluated and not selected |
| Superseded | Replaced by a newer ADR |

Never edit an old ADR to erase decision history. When a decision changes significantly, create a new ADR and link back to the previous one. Implementation notes or status transitions may be appended per project convention.

## 12. Self-Directed Exercises

Select a system or module you know, or use the Checkout–Inventory–Payment–Notification scenario above.

### Task 1: Map Dependencies

List at least six dependencies. For each dependency, document:

- consumer and provider;
- coupling type: compile-time, runtime, data/schema, semantic, temporal, or availability;
- owner of the contract/implementation;
- recent changes or observed risks;
- impact if the dependency changes or fails.

### Task 2: Classify

Select at least two dependencies to reduce and two dependencies to retain. For each selection, write a rationale grounded in consumer needs, invariants, change history, or runtime evidence.

### Task 3: Compare Options

Propose at least three options, including keeping the status quo. Compare benefits, costs, failure modes, operational burden, and consumer change levels.

### Task 4: Write the ADR

Use the template in Section 7.1. The ADR must contain:

- context and evidence;
- decision drivers;
- alternatives considered;
- decision and scope;
- coupling to reduce;
- intentional coupling to retain;
- consequences and trade-offs;
- guardrails/verification;
- revisit triggers.

### Task 5: Draw Before and After Diagrams

Diagrams must show:

- callers/use cases;
- ports or contracts;
- adapters/providers;
- events/messages if applicable;
- data ownership or outbox if applicable;
- remaining dependencies the workflow still requires.

Do not draw a diagram showing only interfaces while omitting business relationships. Readers need to see both technical boundaries and decision flows.

### Task 6: Define Verification Criteria

Select at least:

- two architecture/contract tests;
- two integration or failure tests if I/O boundaries exist;
- two runtime metrics or operational signals;
- one provider-change scenario proving edit scope narrowed.

## 13. Condensed Reference Answer

A reasonable decision for the sample scenario could be:

**Reduce:**

- Checkout → Stripe SDK: move behind `PaymentPort` and adapter.
- Checkout → Inventory JPA entity: move to request/result contract.
- Checkout → Spring Mail: remove from critical path, emit `OrderConfirmed` after commit.

**Retain:**

- Workflow → reservation outcome: needed to decide whether to proceed.
- Workflow → payment outcome: needed to choose the accurate order status.
- Adapter → provider SDK: needed for integration, contained inside the adapter.
- Producer/consumer → event schema: needed to interpret the `OrderConfirmed` fact.
- Database transaction → outbox record: needed to ensure data and events are persisted consistently.

**Accepted trade-offs:**

- Eventual consistency for notifications; emails may arrive with slight delay.
- Outbox publisher and consumers require retries, idempotency, DLQs, and monitoring.
- Adapters add mapping code and contract tests.
- Payment/Inventory still affect workflow outcomes; timeouts need `pending`/`unknown` semantics and reconciliation.

**Completion evidence:**

- Architecture tests prevent SDK/JPA types from entering Checkout `application`/`domain`.
- Contract tests protect payment and reservation outcomes.
- Integration tests verify outbox and duplicate-safe consumers.
- Traces confirm email is off the synchronous critical path.
- An SDK upgrade modifies only the payment adapter/configuration if the contract stays unchanged.

This is one acceptable option, not the sole architecture. If business requirements differ, the decision may differ. What matters is that the ADR explains why one dependency is reduced, why another is retained, and who owns those contracts.

## 14. Self-Assessment Rubric

| Level | Description |
|---|---|
| Unsatisfactory | Lists only interfaces/events; lacks evidence, alternatives, or dependencies to retain |
| Partially satisfactory | Has context and decision yet omits trade-offs, owners, or verification methods |
| Satisfactory | ADR includes context, options, decision, reduced/retained dependencies, and basic tests |
| Good | Includes change/runtime evidence, owned residual coupling, guardrails, and revisit triggers |
| Excellent | Decision balances correctness, change impact, and operational cost; includes migration/rollback plan and measurable outcomes |

## 15. ADR Review Checklist

- [ ] Coupling problem is described with concrete evidence.
- [ ] Consumers and business needs are identified.
- [ ] Implementation dependencies are distinguished from contracts to retain.
- [ ] At least one status-quo option is included for comparison.
- [ ] Options are evaluated on both benefits and costs.
- [ ] Decision states scope and owners.
- [ ] Coupling to reduce is described clearly.
- [ ] Coupling to retain has rationale, owners, and controls.
- [ ] Failure behavior, consistency, and ordering are addressed where relevant.
- [ ] Appropriate architecture/contract/integration tests exist.
- [ ] Runtime/operational signals exist for verification.
- [ ] Revisit triggers and ADR status are present.
- [ ] Does not claim "zero coupling" or treat a single metric as sole proof of success.

## 16. Conclusion

A strong design decision documents both the dependencies reduced and the connections that must remain. Ports, adapters, events, and module boundaries isolate implementations, yet workflows still need contracts for outcomes, state, identifiers, consistency, and ownership. Remaining dependencies should be treated as intentional decisions with clear semantics, owners, tests, and failure handling.

An ADR helps the team explain why an option was chosen, which trade-offs were accepted, which evidence proves the outcome, and which conditions require revisiting the decision. The goal of loose coupling is controlling change scope and ripple effects, not eliminating every relationship between components.
