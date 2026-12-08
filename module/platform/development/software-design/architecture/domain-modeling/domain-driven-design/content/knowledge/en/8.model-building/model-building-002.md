# Domain Model and Analysis Model: Relationship to Running Code

In software development, teams often create multiple ways to describe a problem: requirements, use cases, analysis diagrams, conceptual models, class diagrams, and source code. These descriptions can support one another, but if they use different terminology or fail to reflect the same rules, they quickly diverge into disconnected versions of understanding.

Domain-Driven Design (DDD) places the **domain model** at the center of the design process. The model is shaped from business understanding, expressed in a shared language, and embodied in source code so that the software enforces critical rules. The **analysis model** helps the team understand and structure the problem; the domain model dives into the concepts, behaviors, and invariants that software must protect; and the source code realizes the model in an executable design.

These three perspectives can overlap and evolve together. The goal is not to produce as many diagrams as possible, but to keep business understanding, design models, and runtime behavior consistent with one another.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between an analysis model, a domain model, and executable source code.
- Explain how a domain model translates business understanding into software design.
- Recognize when analysis diagrams are helpful and when rules must be expressed through a behavioral model.
- Relate the model to Entity, Value Object, Aggregate, Repository, Domain Service, and Domain Event.
- Evaluate the level of consistency between business language, model, and source code.
- Use examples and tests to keep the model meaningful as software changes.

## 1. Three Perspectives: Analysis, Domain, and Source Code

### Analysis Model: Understanding the Problem and Expected Behavior

An analysis model describes the problem to solve and how the system is expected to support users or workflows. It is typically formed from requirements, use cases, business flows, conceptual models, and interactions between roles.

For example, for the “confirm order” use case, an analysis model might capture:

- A sales representative selects an order currently in draft status.
- The system checks that the order has at least one order line.
- The system checks the required conditions for confirmation.
- If valid, the order transitions to confirmed status.
- If invalid, the system explains why and leaves the status unchanged.

The analysis model helps clarify scope, actors, main flows, alternative flows, and expected outcomes. It may use activity diagrams, sequence diagrams, conceptual models, or textual descriptions. At this stage, some implementation details do not need to be decided yet.

### Domain Model: Expressing Concepts and Business Rules

A domain model is a deliberate abstraction of part of a business domain within a specific scope. It describes the meaningful concepts, relationships, states, behaviors, and rules needed to solve the problem.

In the order example, the domain model may contain:

- **Order:** an order with an identity, order lines, and a status.
- **OrderLine:** an item along with its quantity and accepted unit price.
- **Money:** a monetary value consisting of an amount and a currency.
- **OrderStatus:** a status in the order lifecycle.
- Behavior **confirm()**: confirms the order if business conditions are satisfied.

A domain model does not merely record that an order's status can change. It clarifies who has the authority to change it, when it may change, and which conditions must always remain true. These rules help the software prevent invalid states.

### Running Code: Realizing and Verifying the Model

Source code is a design expressed in a programming language that can be executed. When applying DDD, critical source code should express the concepts and behaviors of the domain model.

For example, instead of letting multiple controllers update a status column directly, the code can call **order.confirm()**. This method checks conditions and performs the state transition. A repository is responsible for loading and saving the Aggregate; an application service orchestrates the use case and external interactions.

Source code is not a literal copy of a diagram. It adds details about data types, transactions, error handling, persistence, communication, and performance. Even so, those details should support the model and preserve its business meaning.

| Perspective | Core Question | Common Outputs |
| --- | --- | --- |
| Analysis model | What is the problem and what behavior must the system support? | Use cases, business flows, conceptual models, interaction diagrams |
| Domain model | Which concepts and rules explain and protect the business? | Entities, Value Objects, Aggregates, behaviors, Domain Events |
| Running code | How is the model executed and integrated? | Classes, methods, modules, repository implementations, adapters, tests |

The three perspectives can share some terminology and diagrams. The difference lies in their purpose and level of detail—not a requirement that each perspective live in a separate set of documents.

## 2. From Business Understanding to Model

A domain model should not be created simply by reading a requirements list and turning every noun into a class. The development team needs to explore real-world scenarios with domain experts to uncover meaningful concepts, behaviors, states, and rules.

A discovery process can start with questions such as:

- Who is performing the work and what outcome do they want to achieve?
- Which objects are created, modified, or tracked?
- Which actions change state?
- Which conditions make an action valid or cause it to be rejected?
- Are there exceptions that alter how things are processed?
- Does a term mean the same thing across the entire scope under consideration?

For example, the requirement “allow cancelling an order” is not enough to design a model. You need to clarify in which statuses a customer can cancel, whether staff can cancel after confirmation, how an order already handed over to shipping is handled, whether payment needs to be refunded, and whether reserved inventory should be released.

Those answers may reveal multiple concepts and responsibilities: **Order** manages the order lifecycle, **Payment** manages financial transactions, **StockReservation** manages inventory holds, and **Shipment** manages delivery. They may belong to different Aggregates or Bounded Contexts. The model must reflect the true relationships among them instead of dumping everything into an **OrderManager** class.

### Use Use Cases to Find Behavior, Not as an Automatic Class Diagram

Use cases help discover the actions users or other systems request. Verbs in use cases are hints for discovering domain behavior, though not every verb becomes a method on an Entity.

For example:

- “Search orders” may be a query serving a screen, not necessarily a state-changing behavior on Order.
- “Confirm order” is a behavior that may belong to Order or a domain service coordinating related policies.
- “Send confirmation email” is typically the responsibility of a notification component reacting after the confirmation event occurs, not a core responsibility of Order.

The team should ask which business fact the action changes and who has authority to change it. Where responsibilities belong becomes clearer once you understand the nature of the behavior.

### Keep the Ubiquitous Language Consistent

Terms agreed upon by domain experts and the development team should appear in both the model and the source code. If the business distinguishes between “placing an order,” “receiving an order,” and “confirming an order,” do not collapse all three into a single **process()** method just because all three operate on the same record.

The Ubiquitous Language is scoped to a Bounded Context. One word may carry a different meaning in another context; in that case, each context's model and code should preserve its local definition. Integration should translate across explicit contracts.

## 3. A Domain Model Needs Behavior and Rule Protection

A model consisting only of data classes with getters/setters can work for certain types of systems, but it often fails to express complex business rules adequately. In DDD, a domain model becomes meaningful when critical behaviors and invariants are placed where they belong.

### Entity and Value Object

An Entity has an identity that persists across its lifecycle. An order remains the same order even if its status, shipping address, or other details change. Therefore, **Order** is usually an Entity.

A Value Object is defined by the values of its attributes and needs no separate identity. **Money** consists of an amount and a currency; two monetary values are equal if their meaningful components are equal. Value Objects are usually immutable to reduce the risk of unintended changes.

### Aggregate and Invariants

An Aggregate defines the consistency boundary of a group of objects. The Aggregate Root serves as the entry point for modifying state inside the Aggregate and protects invariants that must be maintained.

If **Order** is an Aggregate Root, adding an order line or confirming the order should go through Order so status and conditions are checked. External objects should not arbitrarily mutate the line list or internal state.

### Repository, Domain Service, and Domain Event

- **Repository** provides a way to retrieve and save Aggregates from the domain's perspective. It should not become the home for all business rules.
- **Domain Service** represents a domain rule or behavior that does not naturally belong to a single Entity or Value Object.
- **Domain Event** records a meaningful business occurrence that has happened, such as **OrderConfirmed**, so other parts of the system can react.

These patterns are not a checklist to force onto every class. Use them only when they help express the model and responsibilities more clearly.

## 4. Model and Source Code Must Evolve Together

In DDD's Model-Driven Design, the domain model is not just a reference document written before coding. It is the foundation of the design and must be reflected in the code. When the model changes, the code must be adjusted; when implementation reveals a misunderstood rule, the model must be revisited.

This loop can be visualized as follows:

```mermaid
flowchart TD
    A["Explore business domain<br/>Collaborate with experts"] --> B["Analysis model<br/>Use cases, flows, exceptions"]
    B --> C["Domain model<br/>Concepts, behaviors, invariants"]
    C --> D["Design and running source code"]
    D --> E["Testing and operational feedback"]
    E -->|New insights or discrepancies| A
    E -->|Model confirmed| C
```

This loop has no fixed endpoint. Every time an exception, policy change, or terminology misunderstanding surfaces, the team may need to update the model. Source code and tests must keep pace so two different definitions of the same behavior never coexist.

### When Diagrams and Source Code Conflict

Suppose an analysis diagram states that an order can only be confirmed when it has at least one order line, yet the code allows confirming an empty order. This is a discrepancy that must be resolved. The team must verify the rule with domain experts, update the model if understanding has changed, and then fix the source code and tests.

Never assume diagrams are always right or code is always right. Diagrams may be outdated; code may contain bugs; both may rest on an unverified assumption. The ultimate source of truth is the business understanding agreed upon within the relevant scope, backed by evidence from real behavior.

### Source Code Makes the Model Testable

A model in a document may look reasonable on paper yet fail in execution due to missing rules, contradictions, or mismatches with real-world constraints. When the model is expressed in code, the team can test behavior, verify invariants, and observe the consequences of changes.

Tests should express business examples in the shared language. Test names such as **cannotConfirmAnEmptyOrder()** or **confirmedOrderCannotBeCancelledAfterDispatch()** connect business examples with executable behavior. A test that only checks getters and setters does not prove the model protects any rules.

## 5. Example: An Order Model Expressed in Java Code

Suppose the business specifies:

- A new order starts in draft status.
- Order lines can only be added to a draft order.
- An order line's quantity must be greater than 0.
- An order can only be confirmed when it has at least one line.
- A confirmed order cannot be confirmed a second time.

The analysis model describes the “Confirm Order” use case with actors, preconditions, main flow, and error flows. The domain model expresses **Order**, **OrderLine**, **Money**, **OrderStatus**, and the **confirm()** behavior. The following Java code implements those core rules:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Currency;
import java.util.List;
import java.util.Objects;

record OrderId(String value) {
    OrderId {
        Objects.requireNonNull(value);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Order id is required");
        }
    }
}

record ProductId(String value) {
    ProductId {
        Objects.requireNonNull(value);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Product id is required");
        }
    }
}

record Money(BigDecimal amount, Currency currency) {
    Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }

    Money multiply(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("Quantity cannot be negative");
        }
        return new Money(amount.multiply(BigDecimal.valueOf(quantity)), currency);
    }

    Money add(Money other) {
        Objects.requireNonNull(other);
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency must match");
        }
        return new Money(amount.add(other.amount), currency);
    }
}

record OrderLine(ProductId productId, int quantity, Money unitPrice) {
    OrderLine {
        Objects.requireNonNull(productId);
        Objects.requireNonNull(unitPrice);
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }

    Money subtotal() {
        return unitPrice.multiply(quantity);
    }
}

enum OrderStatus {
    DRAFT, CONFIRMED, CANCELLED
}

final class Order {
    private final OrderId id;
    private final Currency currency;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    Order(OrderId id, Currency currency) {
        this.id = Objects.requireNonNull(id);
        this.currency = Objects.requireNonNull(currency);
    }

    void addItem(ProductId productId, int quantity, Money unitPrice) {
        ensureDraft();
        if (!currency.equals(unitPrice.currency())) {
            throw new IllegalArgumentException(
                "Order lines must use the order currency"
            );
        }
        lines.add(new OrderLine(productId, quantity, unitPrice));
    }

    void confirm() {
        ensureDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "An order must contain at least one line"
            );
        }
        status = OrderStatus.CONFIRMED;
    }

    Money totalAmount() {
        if (lines.isEmpty()) {
            return new Money(BigDecimal.ZERO, currency);
        }
        Money total = lines.get(0).subtotal();
        for (int i = 1; i < lines.size(); i++) {
            total = total.add(lines.get(i).subtotal());
        }
        return total;
    }

    List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    OrderStatus status() {
        return status;
    }

    OrderId id() {
        return id;
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be changed"
            );
        }
    }
}
```

This snippet illustrates several modeling decisions:

- **OrderId** and **ProductId** express strongly typed identifiers, reducing the chance of passing strings in the wrong order.
- **Money** is a Value Object that enforces non-negative amounts and prevents adding two different currencies.
- **OrderLine** protects the positive-quantity rule.
- **Order** is the Aggregate Root, controlling line additions and order confirmation.
- **lines()** returns an unmodifiable copy so the internal list cannot be mutated from outside.

This example intentionally keeps the scope small. In a real system, currency policies, rounding, discounts, taxes, and empty orders must be defined by the business. Confirming an order may require interacting with inventory or payment; those interactions are typically orchestrated in an application service or across Bounded Contexts, rather than assuming Order directly accesses every system.

### Application Service Orchestrates the Use Case

An Application Service coordinates an application operation: it loads the Aggregate, invokes domain behavior, saves changes, and orchestrates required interactions. It does not replace the domain model by becoming the place where all rules live.

```java
public final class ConfirmOrderService {
    private final OrderRepository orders;

    public ConfirmOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public void confirm(OrderId orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        order.confirm();
        orders.save(order);
    }
}

interface OrderRepository {
    java.util.Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

In a real application, this operation typically runs within an appropriate transaction boundary. If Domain Events must be published, the system must ensure events are persisted consistently with data changes, such as via a transactional outbox. That detail belongs to infrastructure design; the domain meaning remains “the order has been confirmed.”

## 6. Distinguishing Domain Models from Data Models and View Models

These three types of models are often confused because they all contain information about orders, customers, or products.

| Model Type | Purpose | Example |
| --- | --- | --- |
| Domain Model | Expresses business meaning, behavior, and rules | **Order.confirm()** checks that the order has lines |
| Data Model | Organizes data for storage and querying | Tables **orders**, **order_lines**, foreign keys |
| Presentation/View Model | Supplies data tailored for a screen or API | **OrderSummaryView** with order ID, total amount, display status |

An **OrderSummaryView** may contain customer name, line count, total amount, and display status label. It does not need to be the Order Aggregate. Similarly, an **orders** table may contain a status column and confirmation timestamp, yet the table schema alone does not describe state transition rules.

Do not force all model types into the same class just to reduce the number of types. When purposes differ, separate models keep each component focused on only the information it needs. At the same time, do not create unnecessary mapper classes for trivial cases; base the decision on differences in responsibility and lifecycle.

## 7. How to Keep the Model and Source Code Consistent?

### Use the Same Terminology in Discussions and Code

When domain experts say “confirm order,” the method name should express that behavior if it belongs to the object's responsibility. Avoid having documentation say “Confirm Order,” diagrams say “Process Request,” and source code call **updateFlag()** for the exact same concept.

### Place Rules Where They Can Be Protected

If Order has invariants covering its status and lines, place the related behaviors on the Aggregate Root. If a policy spans multiple Aggregates or requires coordinating contexts, consider an appropriate Domain Service or Application Service. Avoid putting every rule into a controller or a catch-all service.

### Use Tests as Living Examples of the Model

Test names and test data should express business scenarios:

```java
@Test
void cannotConfirmAnEmptyOrder() {
    Order order = new Order(
        new OrderId("ORD-100"),
        Currency.getInstance("VND")
    );

    assertThrows(IllegalStateException.class, order::confirm);
}

@Test
void confirmedOrderCannotAcceptAnotherItem() {
    Order order = new Order(
        new OrderId("ORD-101"),
        Currency.getInstance("VND")
    );
    order.addItem(
        new ProductId("SKU-01"),
        1,
        new Money(
            new BigDecimal("100000"),
            Currency.getInstance("VND")
        )
    );
    order.confirm();

    assertThrows(
        IllegalStateException.class,
        () -> order.addItem(
            new ProductId("SKU-02"),
            1,
            new Money(
                new BigDecimal("50000"),
                Currency.getInstance("VND")
            )
        )
    );
}
```

These tests illustrate two rules. In a real project, you will also want tests for state transitions, monetary calculations, cancellation policies, and cross-context coordination cases. Unit tests verify Aggregate behavior; integration tests verify repositories, transactions, and external contracts.

### Refactor the Model When Understanding Evolves

When domain experts clarify a term or rule, update the glossary, model, source code, and relevant tests. Never leave diagrams describing one behavior, code executing another, and API documentation using a third name.

A good model is not one that never changes. It is one that can be refined in a controlled way as the team learns more about the business.

## 8. Common Mistakes

- **Turning every noun in requirements into an Entity:** some nouns are merely attributes, Value Objects, roles, or reporting concepts.
- **Treating an analysis diagram as a complete design:** diagrams may not yet express invariants, ownership, or detailed behaviors.
- **Treating the domain model as a static class diagram:** the model must express behavior, state, and rules, not just attributes.
- **Letting source code drift from business language:** table names, raw status codes, and generic methods obscure the model.
- **Putting all rules in Application Services:** Aggregates lose the ability to protect their invariants when invoked from multiple entry points.
- **Equating Domain Models with Data Models:** storage changes should not automatically dictate the meaning of the model.
- **Trying to model the entire real world:** the model should keep only what is needed for the problem and Bounded Context at hand.
- **Letting documentation and code diverge:** outdated diagrams mislead readers; untested code may enforce the wrong rules.

## 9. Practical Workflow from Analysis to Source Code

When starting a business feature, you can follow these steps:

1. **Understand the scenario and goal.** Talk with domain experts, identify actors, expected outcomes, and exceptions.
2. **Create a just-enough analysis model.** Describe use cases, main flows, alternative flows, and terms needing clarification.
3. **Discover the domain model.** Identify Entities, Value Objects, behaviors, states, invariants, and events.
4. **Define boundaries.** Clarify Bounded Contexts, responsibilities, and authoritative data.
5. **Design a behavioral model.** Place rules on the appropriate Aggregates or domain services.
6. **Implement in source code.** Organize modules, repositories, application services, and adapters along the boundaries.
7. **Write tests from business examples.** Test valid behaviors, invalid behaviors, and edge cases.
8. **Reconcile and adjust.** When code or operations expose new insights, update the model and Ubiquitous Language.

Not every project needs detailed analysis diagrams for every change. For a small, well-understood change, a brief discussion and tests may suffice. For workflows involving multiple roles, many exceptions, or multiple Bounded Contexts, explicit modeling helps uncover contradictions before implementation.

## 10. Checklist for Reviewing Model and Source Code

When reviewing a DDD design, verify:

- [ ] Does the analysis model accurately describe the business goal and scenarios?
- [ ] Are terms in the model and source code consistent with the Ubiquitous Language?
- [ ] Does the Domain Model express key behaviors and invariants?
- [ ] Are Entities and Value Objects distinguished by meaning rather than merely by how data is stored?
- [ ] Does the Aggregate Root protect changes that must remain consistent together?
- [ ] Do repositories and services have clear responsibilities?
- [ ] Have rules belonging to other contexts been kept out of the current model?
- [ ] Does the source code reflect the agreed-upon model?
- [ ] Do tests express business examples and exception cases?
- [ ] Are documentation, the glossary, and integration contracts updated when the model changes?

## Conclusion

The analysis model helps the team understand the problem, roles, flows, and expected outcomes. The domain model organizes meaningful concepts, behaviors, and rules within a Bounded Context. Running source code realizes the model and allows it to be verified through testing and operations.

In DDD, the domain model must genuinely shape the design and code. When Ubiquitous Language, behaviors, invariants, and responsibilities are expressed consistently, software becomes easier to read, rules become easier to verify, and the team can adapt the model as business understanding evolves.
