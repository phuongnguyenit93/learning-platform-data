# Building a Domain Learning Roadmap and Continuous Model Improvement

Domain-Driven Design (DDD) treats software development as a process of learning about the business domain. A domain model does not appear fully formed from day one; it takes shape through discussions with domain experts, gets verified with examples, enters code, and continues evolving whenever the team discovers where its understanding fell short.

Therefore, a DDD learning roadmap needs two parallel tracks. One track helps the team understand the domain: discovering the domain, identifying subdomains, bounded contexts, ubiquitous language, and business rules. The other track turns that understanding into an executable model: entities, value objects, aggregates, repositories, domain services, domain events, application services, and tests protecting the rules.

This document shows how to build a domain learning roadmap, record what the team has learned, and organize an improvement loop so the model stays grounded in reality. The goal is not generating massive documentation. The goal is enabling everyone to clearly answer three questions:

1. How do we currently understand the business?
2. Which parts of that understanding are already reflected in the model and code?
3. What evidence shows the current model still holds or needs to change?

## 1. A DDD Roadmap Starts with Learning, Not Package Structures

A common mistake is starting by creating `Entity`, `Service`, and `Repository` classes and then hunting for business logic to place inside them. That lets technical structure drive the model instead of letting the model reflect the business.

A sound roadmap starts with a hypothesis about a business problem and the group of people who need to understand it together. After each discovery cycle, the team adds new evidence, refines terms, shifts boundaries, or clarifies rules.

The learning loop can be pictured as follows:

~~~mermaid
flowchart LR
    A[Observe business] --> B[Ask questions]
    B --> C[Collect examples]
    C --> D[Propose model]
    D --> E[Implement in code and tests]
    E --> F[Put into use]
    F --> G[Observe feedback]
    G --> A
~~~

Each cycle does not require huge changes. A small terminology tweak or a newly uncovered rule is valid input for the next learning cycle.

## 2. Scope Learning Before Building a Backlog

DDD spans a wide area. Trying to understand the whole domain at once often leads a team to build a large model without enough knowledge to justify its design decisions.

Before building a learning backlog, determine:

| Question | Output to Record |
|---|---|
| What goal are users or the organization trying to reach? | Business outcome |
| Which process creates or protects value? | Business capability/process |
| Who understands that process most deeply? | Domain experts |
| Which decisions carry high cost if wrong? | Critical business rules |
| Which area triggers the most debate or errors? | Discovery hotspot |
| Which area should be modeled first? | Learning scope |

Learning scope should be small enough to complete a discovery and validation cycle within a bounded timeframe. As new evidence arrives, scope can expand.

For example, in an e-commerce system, a team might start with the order-placement flow instead of modeling all of e-commerce. During discovery, they may realize inventory reservation, payment, and shipping have distinct rules. Those findings become data for defining subsequent boundaries.

## 3. Organizing the Roadmap into Learning Layers

A pragmatic DDD roadmap can progress through these layers:

| Layer | Core Question | Typical Artifact |
|---|---|---|
| Domain discovery | What does the business actually do? | Event Storming, use cases, examples |
| Domain classification | What creates core value vs. what supports it? | Core/supporting/generic subdomains |
| Context discovery | Which terms and models share meaning? | Bounded Contexts, Context Map |
| Shared language | What words does the team use for things and actions? | Ubiquitous Language |
| Tactical modeling | Where do rules live? | Entities, Value Objects, Aggregates |
| Application flow | How do use cases coordinate? | Commands, Application Services |
| Integration | What do contexts exchange? | Domain Events, Integration Events, ACL |
| Verification | Does the model protect the right rules? | Unit, contract, acceptance tests |
| Documentation | How are decisions and knowledge preserved? | Model docs, ADRs, examples |
| Continuous learning | What changed in the domain? | Review logs, model changes |

Do not treat these layers as a one-pass curriculum to finish and close. A team can return from tactical modeling to domain discovery whenever code exposes a poorly understood concept.

## 4. Set Learning Goals as Verifiable Questions

A goal like “understand bounded contexts” is too broad to evaluate. A better goal is a question tied to a concrete situation:

> When an order is cancelled after payment, which context decides the refund and which contexts only react to that outcome?

A good question prompts collecting examples. After the session, the team should be able to answer using specific terms and rules.

A learning backlog template can look like this:

~~~text
Learning item:
  Question:
  Business situation:
  Domain expert:
  Examples needed:
  Hypothesis:
  Evidence:
  Model affected:
  Code/test affected:
  Open questions:
  Next review:
~~~

Evidence matters because it separates what the team knows from what it is guessing. An unverified hypothesis should be labeled clearly as a hypothesis rather than written in docs as fact.

## 5. Using Event Storming as Common Ground for Discovery

Event Storming helps teams examine a domain through business events that have already occurred. Instead of starting with database tables or class diagrams, the team asks:

- What happened?
- Who or what made it happen?
- Which conditions had to hold beforehand?
- Who cares about the outcome?
- Which policies are triggered?

Events should be named in business language, usually in past tense: `OrderPlaced`, `PaymentAuthorized`, `ReservationExpired`.

Once the event timeline exists, the group identifies commands, actors, policies, read models, and rules. Heavily debated spots are valuable discovery hotspots. Do not force every debate to settle at the board. Record the question and move it into the learning backlog if more evidence is needed.

## 6. Moving from Discovery to Ubiquitous Language

Ubiquitous Language is the shared language used in conversations, documentation, tests, and code inside a bounded context. It is not a static glossary written once.

A glossary entry should include:

| Component | Content |
|---|---|
| Term | Agreed name |
| Meaning | Meaning inside the context |
| Example | One or more real situations |
| Rules | Related rules |
| Related terms | Neighboring concepts |
| Avoid | Easily confused synonyms |
| Owner/context | Context where this meaning holds |

For example, `Customer` in Sales may be the party placing orders; in Support, `Customer` may be the profile of someone receiving support. If two concepts have different behaviors and lifecycles, forcing them into one model just because the name matches creates unnecessary coupling.

When a term changes, the team must check code, tests, APIs, messages, and docs for old terminology. This is a form of domain model refactoring.

## 7. Identifying Subdomains to Prioritize Learning Time

Not every part of a domain deserves equal investment.

| Type | Characteristics | Approach |
|---|---|---|
| Core subdomain | Creates competitive edge or primary value | Invest heavily in discovery and modeling |
| Supporting subdomain | Needed for operations, not a key differentiator | Model just enough |
| Generic subdomain | Common capability, little differentiation | Buy or use standard solutions |

This classification is a strategic hypothesis. When business strategy shifts, classification can shift too.

For instance, a company that previously treated pricing optimization as generic might later turn pricing into a competitive differentiator. Pricing then becomes a core subdomain requiring deeper learning cycles.

## 8. Identifying Bounded Contexts from Model Differences

A Bounded Context sets the boundary where one model and one Ubiquitous Language hold consistent meaning. Boundaries should not be decided solely by team charts or microservices.

Signs a boundary may need splitting:

- One word carries different meanings across two business groups.
- One rule changes independently from rules in another area.
- Two groups enforce different invariants.
- Two models evolve at different speeds.
- Sharing a model forces one side to depend on another side’s decisions.
- Contexts can communicate via explicit contracts rather than sharing internal structure.

The Context Map then describes relationships among contexts: upstream/downstream, customer-supplier, conformist, anti-corruption layer, shared kernel, or whatever fits the real system.

~~~mermaid
flowchart LR
    Catalog[Catalog Context] -->|ProductPublished| Sales[Sales Context]
    Sales -->|OrderPlaced| Fulfillment[Fulfillment Context]
    Sales -->|PaymentRequest| Payment[Payment Context]
    Payment -->|PaymentAuthorized| Sales
~~~

What matters is documenting the meaning of relationships and contracts rather than merely drawing arrows.

## 9. Recording Model Decisions with ADRs

An Architecture Decision Record (ADR) is useful when a team chooses among multiple alternatives. A good ADR records the context at decision time so future readers understand why the model has its current shape.

~~~markdown
# ADR-012: Separate Pricing from Sales Order

## Context
Pricing rules change independently of the order lifecycle.

## Decision
Pricing is a separate bounded context that provides quotes to Sales.

## Consequences
- Sales does not own pricing algorithms.
- Quote contracts must be versioned.
- Some read models experience eventual consistency.

## Evidence
- Three business units use distinct pricing rules.
- Pricing changes weekly while Order changes on a different release cadence.
~~~

An ADR does not replace the model. It explains an important model decision. When superseded, mark the old ADR superseded and link to the new decision.

## 10. Documenting the Model with Examples Instead of Definitions Alone

A business rule is usually easier to grasp through examples.

Instead of writing only:

> An order cannot transition to Confirmed if payment has not been verified.

add examples:

| Order Status | Payment Status | Action | Outcome |
|---|---|---|---|
| Draft | Pending | Confirm order | Rejected |
| Draft | Authorized | Confirm order | Confirmed |
| Confirmed | Authorized | Cancel order | Create refund request |
| Confirmed | Captured | Cancel order | Apply refund policy |

These examples can become acceptance tests or executable specifications. When tests and documentation share the same examples, the gap between “what is said” and “what is coded” shrinks.

## 11. Connecting the Model to Tactical Design

After discovery, tactical design turns business concepts into code structures. Never create classes merely to showcase DDD jargon. Every building block should protect a rule or express a meaningful concept.

| Concept | Question |
|---|---|
| Entity | Which object needs a stable identity tracked over time? |
| Value Object | Which value is defined by its attributes and can be immutable? |
| Aggregate | Which invariants must be protected within one transaction boundary? |
| Repository | Which aggregate needs to be loaded/saved as a unit? |
| Domain Service | Which rule does not naturally belong to a single entity/value object? |
| Domain Event | Which business occurrence must be expressed to other parts of the domain? |

Example:

~~~java
public final class Order {
    private final OrderId id;
    private OrderStatus status;

    public void confirm(PaymentStatus paymentStatus) {
        if (paymentStatus != PaymentStatus.AUTHORIZED) {
            throw new DomainRuleViolation("Payment must be authorized");
        }
        status = OrderStatus.CONFIRMED;
    }
}
~~~

What matters in this example is that the invariant sits right where it is enforced. Names like `confirm` and `PaymentStatus.AUTHORIZED` must also match the language domain experts use in that context.

## 12. Using Tests as Executable Model Documentation

Tests become part of documentation when they describe business behavior in clear language.

~~~java
@Test
void cannot_confirm_order_when_payment_is_pending() {
    Order order = anOrderInDraft();

    assertThatThrownBy(() -> order.confirm(PaymentStatus.PENDING))
        .isInstanceOf(DomainRuleViolation.class);
}
~~~

A good model test answers:

1. What is the initial state?
2. Which business action occurs?
3. Which rule applies?
4. What is the observable outcome?

If a test name refers only to implementation like `shouldSetStatus2`, executable documentation loses its meaning. When refactoring a model, preserve the test’s business meaning and change only necessary technical details.

## 13. Prioritizing the Learning Backlog by Uncertainty

The learning backlog should prioritize questions capable of reshaping the model. A simple way is scoring each item by:

~~~text
Impact = severity if misunderstood
Uncertainty = current level of doubt
Cost = effort to gather more evidence
~~~

High-priority items typically have high Impact and Uncertainty without prohibitive Cost.

Example:

| Learning Item | Impact | Uncertainty | Action |
|---|---:|---:|---|
| When is a refund permitted? | High | High | Workshop with experts |
| Audit log field names | Low | Low | Note later |
| Who owns shipment status? | High | High | Event Storming + Context Mapping |
| UI button color | Low | Low | UI backlog |

This keeps teams from spending most of their time on details that do not affect the domain model.

## 14. Establishing a Regular Collaboration Cadence

DDD requires continuous collaboration. A pragmatic schedule may include:

| Cadence | Purpose | Participants | Output |
|---|---|---|---|
| Daily | Clarify small questions | Developer + domain practitioner | Model/test updates |
| Weekly | Review learning backlog | Developer + domain expert | Priority decisions |
| Per feature | Discovery workshop | Cross-functional | Examples, events, rules |
| Per release | Model review | Team + stakeholders | Model changes |
| Quarterly or on strategy shift | Strategic review | Business + architecture | Subdomain/context review |

Not every meeting needs a crowd. The goal is bringing the right people at the right time—especially those with decision authority or hands-on process experience.

## 15. Creating a Model Review Loop

A Model Review should inspect four layers:

~~~text
Business reality
      ↓
Ubiquitous Language
      ↓
Domain Model
      ↓
Code + Tests
~~~

At each layer, ask:

- Are there real-world cases the model cannot yet explain?
- Do any terms used in meetings differ from terms in code?
- Are any invariants sitting outside aggregates?
- Are any tests guarding a rule that is no longer true?
- Do any APIs or events expose a context’s internal model?

A Model Review is not an audit grading developers. It is a mechanism to detect model drift before drift becomes costly.

## 16. Detecting Model Drift

Model drift happens when the model and business reality gradually diverge. Warning signs include:

- Domain experts use one word while code uses another.
- An important rule exists only in docs or in one person’s head.
- Developers cannot explain why an aggregate holds its current invariant.
- Multiple application services repeat the same rule checks.
- Integration events carry internal database structures.
- Tests pass while users describe a different workflow.

When drift appears, do not just patch documentation. Find the root cause: business processes changed, the old model was not updated, or teams are speaking two different languages.

## 17. Managing Model Changes as Business Changes

A domain model change should follow a traceable chain:

~~~text
Business change
    ↓
New/changed example
    ↓
Language change
    ↓
Model decision
    ↓
Code + test
    ↓
Integration contract
    ↓
Documentation update
~~~

For example, the business changes the policy “delivered orders cannot be refunded.” The team must determine:

1. What does `Delivered` mean?
2. Which context owns delivery status?
3. Which context decides refunds?
4. Which aggregate enforces the rule?
5. Which event notifies status?
6. Are existing consumers affected?
7. Which acceptance tests must change?

That way, a business change is never reduced to a ticket saying “edit one `if`” in code.

## 18. Documentation Should Have Multiple Layers

A DDD system usually needs several document types, each answering a different question:

| Document | Answers |
|---|---|
| Context Map | How do contexts relate to each other? |
| Ubiquitous Language | What does this word mean inside the context? |
| Use Case | How does a user or actor reach a goal? |
| Model example | How does the rule work in a concrete case? |
| ADR | Why did the team choose this design? |
| Code | How is the rule enforced? |
| Test | Which behavior must always hold? |
| Integration contract | What data and semantics do contexts exchange? |
| Review log | What was learned and changed? |

Never dump everything into a single document. An oversized document becomes hard to maintain and hard to tell which parts remain accurate.

## 19. Keep Documentation Close to Where Changes Happen

If a model change requires editing code, tests, and docs across three unrelated systems, docs are likely to be forgotten.

Establish a rule like:

~~~text
Model change checklist
  [ ] Ubiquitous Language
  [ ] Example / use case
  [ ] Domain model
  [ ] Unit / acceptance test
  [ ] ADR if architectural decision
  [ ] Integration contract if cross-context change
  [ ] Context Map if boundary or relationship changed
  [ ] Operational documentation if observable behavior changed
~~~

Not every change checks every box. The checklist ensures the team asks the right questions before closing a change.

## 20. Designing Goal-Oriented Workshops

An effective workshop never starts with “let’s draw a class diagram.” Start with a business scenario.

Sample 90-minute agenda:

| Duration | Activity |
|---:|---|
| 10 min | Identify scenario and outcome |
| 20 min | List events and commands |
| 15 min | Find rules, policies, and exceptions |
| 15 min | Spot disputed terms |
| 15 min | Sketch contexts/boundaries |
| 10 min | Pick several examples to verify |
| 5 min | Record open questions and owners |

The facilitator must protect the learning goal. If discussion shifts prematurely into framework or database details, log technical questions in the backlog and return to business behavior.

## 21. Record Disagreements Instead of Hiding Them

In complex domains, two experts describing the same process differently is valuable data. Never pick one interpretation simply because someone speaks louder.

Record it like this:

~~~text
Open question:
  "Order can be cancelled after shipment?"

View A:
  Customer Support: yes, support can request cancellation.

View B:
  Fulfillment: no, shipment is irreversible.

Evidence needed:
  - current policy
  - two recent real cases
  - owner of cancellation policy

Decision owner:
  Operations
~~~

Once decided, update the model and record the evidence source. While undecided, keep it open to avoid turning an assumption into a business rule.

## 22. From Model Canvas to Implementation Slice

Once enough understanding exists for a capability, pick a small vertical slice to test the model.

~~~mermaid
flowchart TB
    U[Use case] --> L[Language]
    L --> R[Business rules]
    R --> M[Domain model]
    M --> A[Application flow]
    A --> I[Integration]
    I --> T[Tests]
    T --> F[Feedback]
    F --> L
~~~

A good slice cuts straight from a business scenario to code and tests. It lets the team catch early if an aggregate, event, or context boundary is misplaced.

For instance, instead of building the entire Order context, pick the slice:

> “A customer confirms an order when payment has been authorized.”

This slice is small enough to validate the term `authorize`, Order states, confirmation invariants, and the `OrderConfirmed` event.

## 23. Review Context Maps as the Organization Changes

A Context Map does not only reflect runtime architecture. It also reflects how teams organize work and share information.

When team ownership changes, ask:

- Are upstream/downstream relationships still accurate?
- Has any context become a bottleneck?
- Is a shared model slowing down deployments?
- Is any contract no longer suitable?
- Is any context gradually becoming a core capability?

This avoids keeping a context boundary merely because it appeared on an old diagram.

## 24. Using Event Storming and Context Maps Together

The two tools answer different questions:

| Tool | Question |
|---|---|
| Event Storming | How does domain behavior unfold? |
| Context Map | How do models and team boundaries relate? |

You can transition from Event Storming to Context Mapping by marking where a term or rule changes meaning. Those spots are prime candidates for investigating bounded contexts.

Never conclude that every event cluster equals a microservice. Domain model boundaries must follow semantics and consistency requirements; deployment topology is a subsequent architectural decision.

## 25. Measure Progress with Evidence Instead of Document Volume

A team does not improve simply by drawing more diagrams.

More meaningful signals include:

| Signal | Meaning |
|---|---|
| Domain experts correct terms early | Collaboration is generating learning |
| Rules are expressed as tests | Model has executable feedback |
| Fewer boundary debates | Context semantics are clearer |
| Business changes have clear traces | Documentation provides value |
| Less domain logic inside controllers | Model holds proper behavior |
| Clear integration contracts | Context coupling is controlled |
| Team catches wrong assumptions before production | Feedback loop is effective |

Metrics should help the team learn better, not turn into targets optimized for appearances.

## 26. Definition of Done for a Learning Item

A learning item can be considered done when:

~~~text
[ ] Business question is answered or explicitly marked unanswerable yet.
[ ] Real examples have been recorded.
[ ] Relevant terms are agreed within the context.
[ ] Critical rules are clearly expressed.
[ ] Model is updated if needed.
[ ] Tests or other evidence protect learned behavior.
[ ] Key decisions have an ADR or corresponding note.
[ ] Remaining open questions have owners.
[ ] Next review is scheduled where needed.
~~~

This gives “learning complete” concrete meaning. If a question lacks evidence, do not mark it done merely because a workshop occurred.

## 27. Definition of Done for a Model Change

A model change should be reviewed across these layers:

1. Business behavior is confirmed.
2. Ubiquitous Language is updated.
3. Model and invariants are adjusted.
4. Tests describe the new behavior.
5. Integration contracts are checked if affected.
6. ADRs or decision logs are updated for significant decisions.
7. Context Map is updated if boundaries or relationships changed.
8. Domain owner confirmed the meaning.

Not every change needs a big workshop. Collaboration effort should match uncertainty and change impact.

## 28. Complete Example of an Improvement Cycle

Suppose the team initially models:

~~~text
Order
  status: CONFIRMED
  confirm()
~~~

After talking with operations, the team learns `Confirmed` only means commercially confirmed; fulfillment has a separate status.

The improvement cycle unfolds like this:

~~~text
Discovery:
  "Confirmed" has two interpretations.

Language:
  Sales uses OrderConfirmed.
  Fulfillment uses FulfillmentAccepted.

Context:
  Sales Order and Fulfillment Model maintain two separate state machines.

Integration:
  Sales publishes OrderConfirmed.
  Fulfillment decides whether it can accept processing.

Model:
  Do not share one Order aggregate between both contexts.

Tests:
  Sales tests order confirmation invariants.
  Fulfillment tests fulfillment acceptance rules.

Documentation:
  Context Map + contracts + ADR updated.
~~~

The key is that the team learned something new and let that knowledge reshape the model. That is the heart of continuous modeling.

## 29. When to Refactor the Model

Refactor the model when:

- A new term expresses a business concept more accurately.
- An aggregate holds too many invariants outside one consistency boundary.
- A domain service exists solely because behavior sits in the wrong place.
- One context must understand too many internal details of another context.
- An event no longer reflects a business fact.
- Code and documentation describe two different models.

Refactoring does not require changing the database immediately. You can update the domain model first, then use application/infrastructure mechanisms to migrate data and contracts incrementally.

## 30. When Not to Expand the Model

Not every requirement justifies a new abstraction.

If a concept:

- lacks distinct behavior or rules yet,
- does not clarify business language,
- exists solely to satisfy a framework,
- or merely makes code “look more DDD,”

then there is insufficient reason to promote it into its own building block.

A good model has enough concepts to express the domain while remaining easy to change. A learning roadmap tells the team when it has enough evidence to introduce a concept.

## 31. Model Learning Log Template

Teams can use a short template to record learning cycles:

~~~markdown
## Model Learning Log

Date:
Scenario:
Participants:

### What we believed
- ...

### What we learned
- ...

### Language changes
- Old:
- New:

### Model changes
- ...

### Evidence
- Example:
- Policy:
- Test:

### Open questions
- ...

### Decisions
- ...

### Follow-up
- Owner:
- Review date:
~~~

This template is most valuable when recording only truly significant changes. If the log turns into lengthy administrative paperwork, the team will stop updating it.

## 32. Sample Learning Roadmap for a Capability

A roadmap can be initialized like this:

~~~text
Capability: Order Management

Phase 1 — Discovery
  - Identify business outcome
  - Run event storming
  - Collect real examples

Phase 2 — Language
  - Define key terms
  - Resolve synonyms
  - Record unresolved meanings

Phase 3 — Strategic design
  - Identify subdomain type
  - Propose bounded context
  - Map upstream/downstream relationships

Phase 4 — Tactical model
  - Identify aggregates
  - Define invariants
  - Model value objects and domain services

Phase 5 — Verification
  - Write behavior-focused tests
  - Validate application flow
  - Check integration contracts

Phase 6 — Production feedback
  - Observe real behavior
  - Review incidents and support cases
  - Update model and learning backlog
~~~

This roadmap is not a rigid linear pipeline. Production feedback can send the team back to any phase.

## 33. Roles of Domain Experts and Developers

Domain experts supply knowledge of business behavior, constraints, exceptions, and goals. Developers turn that knowledge into executable, testable, and integratable models.

Do not split into “business people” and “code people” tossing documents over a wall. Collaboration works better when both sides inspect a scenario together and refine language jointly.

A developer’s question like “what conditions make this transaction invalid?” can help domain experts surface an unstated rule. Conversely, a domain expert correcting an event name can help developers notice the model was describing implementation instead of a business fact.

## 34. Organizing Knowledge Ownership

Never let a single individual become the “living database” of the domain. When a rule lives only in one person’s memory, the team faces high bus-factor risk and difficult reviews.

Distribute knowledge across:

- Ubiquitous Language.
- Examples and acceptance tests.
- ADRs.
- Context Maps.
- Domain models in code.
- Curated workshop notes.

Domain experts remain vital sources of confirmation, yet recorded knowledge must be clear enough for newcomers to ask questions and continue learning.

## 35. Onboarding New Members into the Domain

DDD onboarding should start with behavior, not package trees.

A useful sequence:

1. Read the context’s domain glossary.
2. Read a few core use cases.
3. Review the related Context Map.
4. Read examples and acceptance tests.
5. Trace a small scenario through code.
6. Join a session with a domain expert.
7. Re-explain a rule in the context’s own language.
8. Pick up a small learning item and update the model.

The “re-explain” step is critical. It turns onboarding into an understanding-verification loop rather than passive reading.

## 36. Continuous Modeling in Practice

Continuous modeling does not mean endlessly redrawing diagrams. It means the team stays ready to update the model whenever new evidence emerges.

A realistic cycle looks like:

~~~mermaid
flowchart LR
    A[Business change] --> B[Discovery]
    B --> C[Examples]
    C --> D[Language]
    D --> E[Model]
    E --> F[Code and tests]
    F --> G[Deploy]
    G --> H[Production feedback]
    H --> B
~~~

When this cycle runs steadily, documentation, models, and code tend to evolve together. If any link is skipped, drift accumulates.

## 37. End-of-Cycle Learning Checklist

~~~text
Domain
  [ ] Business outcome clear
  [ ] Real scenarios chosen
  [ ] Appropriate domain experts involved
  [ ] Rules and exceptions confirmed

Language
  [ ] Terms agreed
  [ ] Synonyms/conflicts resolved
  [ ] Context for each meaning clear

Strategic design
  [ ] Subdomain classification justified
  [ ] Bounded Context boundaries clear
  [ ] Context relationships have clear contracts/meanings

Tactical design
  [ ] Entities/Value Objects justified
  [ ] Aggregates protect invariants
  [ ] Repositories serve aggregate boundaries
  [ ] Domain Services used only when behavior does not naturally fit an object

Verification
  [ ] Examples converted to tests where appropriate
  [ ] Cross-context contracts verified
  [ ] Regression suite updated

Documentation
  [ ] Ubiquitous Language updated
  [ ] ADRs updated if needed
  [ ] Open questions have owners
  [ ] Learning log captures key insights

Feedback
  [ ] Ways to observe real behavior exist
  [ ] Next review scheduled
~~~

## 38. Principles for Keeping a Learning Roadmap Useful

A DDD roadmap can stay lean through a few principles:

1. Learn from concrete business scenarios.
2. Record evidence; do not turn assumptions into facts.
3. Maintain a consistent language inside each bounded context.
4. Let the model reflect behavior and invariants.
5. Use code and tests to verify the model.
6. Record key decisions to explain model history.
7. Review context boundaries when the domain or organization changes.
8. Prioritize high-impact, high-uncertainty questions.
9. Keep docs short, close to changes, and clearly owned.
10. Treat production feedback as part of learning.

Applying these principles integrates documentation directly into the DDD learning loop. Event Storming discovers behavior, Ubiquitous Language unifies terminology, the Context Map clarifies boundaries and relationships, tactical models protect rules in code, and tests plus production feedback provide evidence for the next cycle of improvement.
