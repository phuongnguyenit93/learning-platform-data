# Shared Kernel: Sharing a Bounded Part of a Model

In Domain-Driven Design (DDD), a **Shared Kernel** is a small portion of a domain model agreed upon and used jointly by two or more bounded contexts. Teams share concepts that carry identical meaning, rules, and interpretation, while sharing responsibility when that model portion changes.

Shared Kernel avoids having multiple contexts independently build near-identical definitions for the same concept that genuinely needs consistency. In return, teams must coordinate more closely: a change in the shared part can impact every context using it. Therefore, Shared Kernel is only suitable for small, stable model parts that deliver clear value when shared.

## 1. What Is a Shared Kernel?

A bounded context has its own model and language. A concept in one context may differ in meaning or rules from a similarly named concept in another context. However, sometimes two contexts share a set of concepts that are genuinely identical and need to maintain a unified understanding.

A Shared Kernel is the intersection intentionally chosen by the teams. This part may include:

- Certain domain concepts sharing the same definition across contexts.
- Identifier types or value objects with identical meaning and invariants.
- A small set of rules or model structures that teams commit to maintaining together.
- Source code implementing the shared model part, if teams choose to share code.

For example, Order Management and Fulfillment may both need to identify an order and each order line item. Both contexts can agree to use `OrderId`, `OrderLineId`, and `Sku` with identical definitions. This is a small model part suitable for sharing. However, the entire `Order` aggregate should not be shared automatically: Order Management cares about confirmation, cancellation, and purchasing terms; Fulfillment cares about allocation, picking, packing, and shipping.

Shared Kernel does not erase bounded context boundaries. Each context still owns its distinct model and rules outside the agreed intersection.

## 2. Why Share Part of a Model?

When contexts have similar concepts, each team could define them independently. That approach preserves team autonomy, yet if two definitions must carry the exact same meaning, they may gradually drift apart.

For example, Order Management calls an order ID `OrderId`, whereas Fulfillment calls it `ShipmentOrderKey` and translates it across multiple layers. If both names actually represent the exact same identifier with no semantic difference, maintaining two definitions can add mapping, testing, and error risks.

A Shared Kernel can bring the following benefits:

- **Reduce meaningful duplication:** avoid maintaining multiple definitions for the same domain concept.
- **Keep shared invariants consistent:** agreed-upon rules only need to be defined and validated within the shared model part.
- **Clarify contracts between teams:** teams visibly see the concepts they jointly commit to using.
- **Reduce unnecessary translation:** limit mapping between data types that truly share the same meaning.

These benefits only materialize when the shared concepts are genuinely identical. If two teams use a similar word with different rules, forcing them into a single shared class only hides the difference and makes the model harder to understand.

## 3. What Should Be Placed in a Shared Kernel?

Do not start by asking "Is there any library both teams can use?". Start by finding domain concepts that both contexts need to understand and protect identically.

A suitable model part typically has these traits:

1. **Identical meaning across contexts.** Teams can explain the concept using the same definition and examples.
2. **Identical rules and invariants.** Neither team needs to alter the concept's meaning to serve its own workflow.
3. **Small and identifiable scope.** Teams can explicitly point out which types, rules, and code belong to the Shared Kernel.
4. **Relatively stable.** The concept does not constantly change based on one context's internal policy.
5. **Benefits outweigh coordination costs.** Sharing reduces divergence or maintenance effort more than the dependency it introduces.

Example in a commerce system:

| Concept | Should Share? | Reason |
| --- | --- | --- |
| `OrderId` | Possibly | If both contexts use it to identify the exact same order |
| `OrderLineId` | Possibly | If line item identifiers share identical meaning and lifecycle |
| `Sku` | Possibly | If both follow a single definition for item identification code |
| `Order` aggregate | Usually not | Each context has distinct behaviors and rules for orders |
| `Quantity` | Needs review | Ordered quantity, pickable quantity, and delivered quantity may differ in meaning |
| `OrderStatus` | Usually not | Fulfillment has its own execution lifecycle, not necessarily matching order status |

There is no default list of data types that automatically belong in a Shared Kernel. Even a `Money` type should only be shared if contexts genuinely agree on representation, currency, arithmetic operations, and rounding rules. If tax policies or pricing rules differ, keep them in the owning context.

## 4. Example: Order Management and Fulfillment

Suppose a commerce system has two bounded contexts:

- **Order Management:** manages orders, validates purchasing terms, confirms or cancels orders.
- **Fulfillment:** executes confirmed orders, allocates stock, picks, packs, and ships goods.

Both contexts need to reference orders and order lines. The teams agree on a small Shared Kernel containing `OrderId`, `OrderLineId`, and `Sku`. Each context retains its own model for its processes.

```mermaid
flowchart TB
    subgraph Order["Order Management context"]
        O["Order aggregate\nConfirm, cancel, purchase terms"]
    end
    subgraph Kernel["Shared Kernel"]
        K["OrderId\nOrderLineId\nSku"]
    end
    subgraph Fulfillment["Fulfillment context"]
        F["FulfillmentOrder\nAllocate, pick, ship"]
    end
    O --- K
    K --- F
```

Example of a shared data type in Java:

```java
package com.example.sharedkernel.order;

import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        if (value == null) {
            throw new IllegalArgumentException("OrderId is required");
        }
    }
}
```

This is the content of `OrderId.java`; `OrderLineId` and `Sku` can be defined similarly in separate files if teams agree on their meanings and invariants. Only place normalization rules into shared types when every consuming context accepts those rules.

Order Management can use `OrderId` in the `Order` aggregate; Fulfillment uses the same identifier in `FulfillmentOrder`. However, Fulfillment does not need to share `OrderStatus` or Order Management's `confirm()` and `cancel()` behaviors. That context can have statuses `PENDING_PICKING`, `PICKING`, `PACKED`, and `SHIPPED` aligned with the fulfillment lifecycle.

What is shared is an agreed portion of language and model. Remaining business responsibilities stay with each context.

## 5. Shared Kernel Requires Joint Ownership and Change Mechanisms

Because multiple contexts depend on the same model portion, no team should arbitrarily change the Shared Kernel without evaluating impact on the other teams.

Before using it, teams must align on:

- **Scope:** which concepts, rules, and files belong to the Shared Kernel.
- **Definitions:** meaning, valid examples, invariants, and edge cases of each concept.
- **Change authority:** who can propose, who must review, and how disagreements are resolved.
- **Testing:** which test suite protects shared behavior and which teams must verify changes.
- **Release:** versioning, backward compatibility, and when contexts upgrade.
- **Notification:** how impactful changes are announced early and how to handle a context not yet ready to upgrade.

A change process might consist of these steps:

1. The proposing team states the business reason and examples for the change.
2. Teams using the Shared Kernel jointly review the impact on models and contracts.
3. Update definitions, source code, and shared tests.
4. Run Shared Kernel tests and integration tests of affected contexts.
5. Release an appropriate version and coordinate upgrades.
6. Confirm contexts still interpret the concept with the exact same meaning.

If teams cannot agree or one context needs to change rules frequently, that is a signal to shrink the Shared Kernel or let each context own its separate model.

## 6. Implementing Shared Kernel in Source Code

A Shared Kernel can be organized as a shared package or module, a versioned internal library, or a piece of source code managed in the same repository. The choice depends on build structure, release practices, and team independence.

Example module structure:

```text
commerce/
├── shared-kernel/
│   └── src/main/java/.../sharedkernel/
│       ├── OrderId.java
│       ├── OrderLineId.java
│       └── Sku.java
├── order-management/
│   └── src/main/java/.../order/
│       ├── Order.java
│       └── OrderRepository.java
└── fulfillment/
    └── src/main/java/.../fulfillment/
        ├── FulfillmentOrder.java
        └── FulfillmentService.java
```

Implementation guidelines:

- Shared Kernel only contains agreed model parts; avoid turning it into a `common` module holding every handy utility.
- Do not put controllers, database repositories, infrastructure configs, or non-domain utilities into Shared Kernel just because multiple modules need them.
- Keep dependencies unidirectional: contexts use the shared part, while Shared Kernel does not depend back on specific contexts.
- Do not let one context directly modify another context's internal data merely because they share data types.
- If using a versioned library, manage compatibility and avoid publishing unexpected breaking changes.

In a modular monolith, modules can reference the same Shared Kernel module. In a multi-service system, Shared Kernel can be packaged as a library consumed by services. However, sharing a library does not mean sharing a database or letting services co-own an aggregate.

## 7. Distinguishing Shared Kernel from Other Context Map Relationships

Shared Kernel is one option in context mapping. It differs from other common relationships:

| Relationship | Collaboration Approach | Difference from Shared Kernel |
| --- | --- | --- |
| Customer-Supplier | Upstream provides capabilities or data; downstream states needs | Both sides coordinate via contracts without necessarily sharing internal models |
| Conformist | Downstream accepts upstream's model | Downstream follows an external model instead of co-defining part of a model |
| Anti-Corruption Layer | A context translates an external model into its own model | Goal is protecting the internal model from unsuitable external influence |
| Partnership | Teams coordinate closely to synchronize changes | Collaborative relationship does not require sharing code or models |
| Shared Kernel | Teams jointly maintain a small model portion | Direct sharing and dependency on changes to the shared portion |

A context can use different relationship types with different contexts. For example, Order Management might use a Shared Kernel with Fulfillment for certain identifiers, while using a Customer-Supplier relationship with Pricing to receive quotes. Choose relationships based on how teams actually collaborate and the degree of model sharing required.

## 8. Risks When Shared Kernel Expands Too Far

Shared Kernel increases coupling between teams. If its scope is left unchecked, the following issues can emerge:

- **The shared model becomes a dumping ground.** Data types, enums, and utilities get added for convenience even when they lack identical domain meaning.
- **Small changes require multi-team approval.** Teams lose independent changeability and coordination time grows.
- **One context's rules get imposed onto another.** A shared data type carries conditions valid only in a single workflow.
- **Library versions cause release lock-in.** One context cannot upgrade because another context is not ready.
- **Boundaries blur.** Contexts begin accessing each other's classes, repositories, or internal data.
- **Unclear accountability.** When bugs happen, teams argue over who owns the change or who must fix it.

When a Shared Kernel sees too many changes or holds divergent concepts, consider splitting those parts back into individual contexts. A small integration contract, mapping, or event publication can be maintained instead of sharing internal models.

## 9. Decision Checklist for Using a Shared Kernel

Before putting a concept into a Shared Kernel, teams can check:

- Do both contexts use this concept with the exact same business meaning?
- Are the rules and invariants identical across both contexts?
- If the definition changes, are all teams willing to coordinate and test?
- Is the shared part small enough to clearly define scope and accountability?
- Does the benefit of reducing duplication and divergence outweigh dependency costs?
- Can a smaller identifier or contract be shared instead of sharing an entire model?

If these questions cannot be answered clearly, keep separate models in each context. Duplicating a small amount of translation code is sometimes cheaper than the coordination overhead and long-term coupling created by a Shared Kernel.

## 10. Principles to Remember

A Shared Kernel should only contain a small model part that multiple bounded contexts genuinely understand, use, and share responsibility for maintaining identically. It can reduce divergence and duplication, yet simultaneously creates direct coupling between teams. To use it effectively, agree on scope, definitions, change authority, testing, and releases from the start.

Keep distinct models for rules and lifecycles specific to each context. Share only the meaningful intersection, and shrink or remove the Shared Kernel when coordination costs exceed the value it delivers.